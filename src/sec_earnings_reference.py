"""Independent SQL/Decimal reconstruction of original reported-earnings pairs.

No production earnings parser, identity helper or feature engine is imported.
This oracle checks semantic usability and source evidence, not portfolio returns.
"""
import datetime as dt
import re
import sqlite3
from decimal import Decimal, InvalidOperation

CONCEPTS = ('EarningsPerShareDiluted','EarningsPerShareBasicAndDiluted')


def day(value):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError,ValueError):
        return None


def numeric(value):
    if isinstance(value,bool) or not isinstance(value,(int,float,str)):
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def decimal_key(value):
    """Numeric identity is independent of trailing zeros or exponent spelling."""
    value = numeric(value)
    return None if value is None else format(value.normalize(),'f')


def accession_evidence(db,accession,end,filed):
    last = db.execute('SELECT max(finish) FROM facts WHERE accession=?',(accession,)).fetchone()[0]
    if last is None:
        return {'usable':False,'why':'no_direct_quarter_facts'}
    if last!=end or not 0<=(day(filed)-day(end)).days<=120:
        return {'usable':False,'why':'report_period_or_lag'}
    for tag in CONCEPTS:
        current = db.execute('''SELECT DISTINCT begin,finish,value FROM facts
            WHERE accession=? AND concept=? AND finish=?''',(accession,tag,end)).fetchall()
        if not current:
            continue
        publications = db.execute('''SELECT DISTINCT publication FROM facts
            WHERE accession=? AND concept=? AND finish=?''',(accession,tag,end)).fetchall()
        if publications!=[(filed,)]:
            return {'usable':False,'why':'current_publication_conflict'}
        if len(current)!=1 or current[0][2] is None:
            return {'usable':False,'why':'current_pair_conflict'}
        start,finish,value = current[0]
        duration = (day(finish)-day(start)).days+1
        prior = db.execute('''SELECT DISTINCT begin,finish,value,publication FROM facts
            WHERE accession=? AND concept=? AND julianday(?)-julianday(finish) BETWEEN 351 AND 379
            AND abs((julianday(finish)-julianday(begin)+1)-?)<=14''',(accession,tag,end,duration)).fetchall()
        if not prior:
            continue
        if {r[3] for r in prior}!={filed}:
            return {'usable':False,'why':'comparative_publication_conflict'}
        prior = {(r[0],r[1],r[2]) for r in prior}
        if len(prior)!=1 or next(iter(prior))[2] is None:
            return {'usable':False,'why':'comparative_pair_conflict'}
        pstart,pend,pvalue = next(iter(prior))
        a,b = Decimal(value),Decimal(pvalue)
        scale = abs(a)+abs(b)
        if scale==0:
            return {'usable':False,'why':'zero_denominator'}
        return {'usable':True,'concept':tag,'current_start':start,'current_end':finish,
                'current_eps':value,'prior_start':pstart,'prior_end':pend,'prior_eps':pvalue,
                'growth':float((a-b)/scale)}
    return {'usable':False,'why':'no_same_filing_pair'}


def reference_reports(cik,documents,filings,sessions):
    if set(documents)!=set(CONCEPTS) or sessions!=sorted(set(sessions)):
        raise ValueError('Reference needs both resolved concepts and sorted unique sessions')
    with sqlite3.connect(':memory:') as db:
        db.execute('''CREATE TABLE facts(concept TEXT,accession TEXT,begin TEXT,finish TEXT,
                    publication TEXT,value TEXT)''')
        values = []
        for tag in CONCEPTS:
            document = documents[tag]
            if document is None:
                continue
            if (int(document['cik'])!=int(cik) or document['tag']!=tag or document['taxonomy']!='us-gaap'):
                raise ValueError('Reference concept source identity mismatch')
            for fact in document.get('units',{}).get('USD/shares',[]):
                start,end,filed = (day(fact.get(key)) for key in ('start','end','filed'))
                accession = fact.get('accn','')
                if (fact.get('form')=='10-Q' and start is not None and end is not None and filed is not None
                        and re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}',accession)
                        and 60<=(end-start).days+1<=120):
                    values.append((tag,accession,start.isoformat(),end.isoformat(),filed.isoformat(),decimal_key(fact.get('val'))))
        db.executemany('INSERT INTO facts VALUES (?,?,?,?,?,?)',values)
        db.execute('CREATE INDEX accession_facts ON facts(accession,concept,finish)')
        db.execute('CREATE TABLE intended(finish TEXT,publication TEXT,accession TEXT)')
        output = []

        def available(filed):
            later = [session for session in sessions if session>filed]
            return later[1] if len(later)>1 else None

        for filing in filings:
            filed = day(filing.get('filed'))
            if filing.get('form')!='10-Q' or filed is None or not dt.date(2009,1,1)<=filed<=dt.date(2025,12,31):
                continue
            accession = filing.get('accession',''); end = day(filing.get('report_date'))
            if end is None or end>filed or not re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}',accession):
                output.append(dict(cik=cik,period_end=None,filed=filed.isoformat(),available_date=available(filed.isoformat()),
                                   accessions=[accession],usable=False,why='unknown_intended_period'))
            else:
                db.execute('INSERT INTO intended VALUES (?,?,?)',(end.isoformat(),filed.isoformat(),accession))
        periods = db.execute('SELECT finish,min(publication) FROM intended GROUP BY finish ORDER BY finish').fetchall()
        for end,filed in periods:
            accessions = [r[0] for r in db.execute('''SELECT DISTINCT accession FROM intended
                WHERE finish=? AND publication=? ORDER BY accession''',(end,filed)).fetchall()]
            results = [accession_evidence(db,accession,end,filed) for accession in accessions]
            usable_results = [r for r in results if r['usable']]
            if len(usable_results)==len(results) and all(r==results[0] for r in results):
                evidence = results[0]
            else:
                evidence = {'usable':False,'why':'unsupported_or_conflicting_earliest_original'}
            output.append(dict(cik=cik,period_end=end,filed=filed,available_date=available(filed),
                               accessions=accessions,**evidence))
    return sorted(output,key=lambda r:(r['filed'],r['period_end'] or '',r['accessions']))


def compare_report_rows(expected,actual):
    """Check every intended report and exact source evidence for usable pairs."""
    key = lambda r:(r['cik'],r['period_end'],r['filed'],tuple(r['accessions']))
    if [key(r) for r in expected]!=[key(r) for r in actual]:
        raise ValueError('Intended report dates/accessions differ from independent reconstruction')
    for reference,produced in zip(expected,actual):
        if reference['available_date']!=produced['available_date']:
            raise ValueError('Independent report availability disagrees')
        if reference['usable']!=(produced['status']=='usable'):
            raise ValueError('Independent report usability disagrees')
        if reference['usable']:
            for field in ('concept','current_start','current_end','prior_start','prior_end'):
                if reference[field]!=produced[field]:
                    raise ValueError('Independent EPS period/concept evidence disagrees')
            for field in ('current_eps','prior_eps'):
                if numeric(reference[field])!=numeric(produced[field]):
                    raise ValueError('Independent original EPS value disagrees')
            if abs(reference['growth']-produced['growth'])>5e-16:
                raise ValueError('Independent reported growth disagrees')
