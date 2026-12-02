"""Independent SQLite/raw-source reconstruction; imports no bridge evaluator."""
from collections import Counter
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sqlite3

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/common_calibration_eps_source_bridge_20261128'
OUT=ROOT/'output/common_calibration_eps_source_agreement'
TAGS=('EarningsPerShareDiluted','EarningsPerShareBasicAndDiluted')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value):
    if isinstance(value,bool):
        return None
    try:
        result=Decimal(str(value))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def main():
    freeze=json.loads((DATA/'inventory_freeze.json').read_text())
    for name,expected in freeze['sha256'].items():
        path=(ROOT/name).resolve();assert path.is_relative_to(ROOT)
        assert sha(path)==expected
    plan=json.loads((DATA/'source_plan.json').read_text())
    acquisition=[json.loads(line) for line in (DATA/'acquisition_journal.jsonl').read_text().splitlines()]
    receipt=json.loads((DATA/'acquisition_receipt.json').read_text())
    assert receipt['state']=='completed' and receipt['completed']==34 and receipt['unattempted']==[]
    assert {(r['cik'],r['tag'],r['url']) for r in acquisition} == {(r['cik'],r['tag'],r['url']) for r in plan['missing_jobs']}
    assert len(acquisition)==34 and Counter(r['status'] for r in acquisition)=={'acquired':24,'concept_absent':10}
    originals=json.loads((ROOT/'output/broad_archive_calibration/predictions.json').read_text())['primary']
    periodic=json.loads((ROOT/'output/common_calibration_periodic_clock_inventory/all_records.json').read_text())
    evaluated=json.loads((OUT/'all_targets.json').read_text())
    assert len(originals)==len(periodic)==len(plan['targets'])==len(evaluated)==591
    records={}
    for row in plan['existing_sources']+acquisition:
        key=row['cik'],row['tag'];assert key not in records
        records[key]=row
        assert row['status']=='acquired' or (row['status']=='concept_absent' and row['http_status']==404)
    assert set(records)=={(r['cik'],tag) for r in plan['targets'] for tag in TAGS}
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE facts(cik TEXT,concept TEXT,unit TEXT,acc TEXT,pub TEXT,form TEXT,begin TEXT,finish TEXT,val TEXT)')
        count=0
        for (cik,tag),record in records.items():
            if record['status']=='concept_absent':
                continue
            path=(ROOT/record['path']).resolve();assert path.is_relative_to(ROOT)
            assert path.stat().st_size<=2*1024**2 and sha(path)==record['sha256']
            doc=json.loads(path.read_text())
            assert str(int(doc['cik'])).zfill(10)==cik and doc['tag']==tag and doc['taxonomy']=='us-gaap'
            values=[]
            for unit,facts in doc['units'].items():
                assert isinstance(facts,list)
                for fact in facts:
                    numeric=number(fact.get('val'))
                    values.append((cik,tag,unit,fact.get('accn'),fact.get('filed'),fact.get('form'),
                                   fact.get('start'),fact.get('end'),str(numeric) if numeric is not None else None))
            db.executemany('INSERT INTO facts VALUES(?,?,?,?,?,?,?,?,?)',values);count+=len(values)
        db.execute('CREATE INDEX match_filing ON facts(cik,acc,pub,form,finish,unit)')
        statuses=Counter()
        for source,filing_row,target,saved in zip(originals,periodic,plan['targets'],evaluated):
            assert (source['ticker'],source['period_end'])==(target['ticker'],target['vendor_period_end'])
            assert source['actual_eps']==target['archive_actual_eps']
            assert target['original_periodic']==filing_row['candidates'][0]
            metadata=json.loads((ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f"{source['ticker']}_submissions.json").read_text())
            assert int(target['cik'])==int(metadata['cik'])
            assert all(saved[key]==value for key,value in target.items())
            filing=target['original_periodic']
            raw=db.execute('SELECT concept,begin,finish,val FROM facts WHERE cik=? AND acc=? AND pub=? AND form=? AND finish=? AND unit=?',
                           (target['cik'],filing['accession'],filing['filing_date'],filing['form'],filing['report_date'],'USD/shares')).fetchall()
            evidence=[];invalid=False
            for tag,begin,finish,value in raw:
                try:
                    start=dt.date.fromisoformat(begin)
                except (ValueError,TypeError):
                    invalid=True;continue
                days=(dt.date.fromisoformat(finish)-start).days+1
                if days<60 or days>120:
                    continue
                if value is None:
                    invalid=True;continue
                evidence.append((tag,begin,finish,Decimal(value),filing['accession'],filing['filing_date']))
            contexts={(a,b,v) for tag,a,b,v,acc,pub in evidence}
            if invalid:
                status='invalid_matching_source_fact'
            elif not contexts:
                status='annual_without_direct_quarter_eps' if filing['form']=='10-K' else 'no_direct_current_quarter_eps'
            elif len(contexts)>1:
                status='conflicting_quarter_context_or_value'
            else:
                value=next(iter(contexts))[2]
                status='numeric_agreement_only' if value==Decimal(str(source['actual_eps'])) else 'numeric_disagreement_basis_unresolved'
                assert Decimal(saved['source_quarter_eps'])==value
            actual_evidence=[(r['concept'],r['start'],r['end'],Decimal(r['value']),r['accession'],r['filed']) for r in saved['fact_evidence']]
            assert Counter(evidence)==Counter(actual_evidence)
            assert saved['status']==status
            assert not saved['consensus_eps_basis_approved'] and not saved['exhaustive_first_release_approved']
            assert not saved['forecast_or_score_changed']
            statuses[status]+=1
    summary=json.loads((OUT/'summary.json').read_text())
    assert dict(statuses)==summary['source_classification_counts'] and sum(statuses.values())==591
    assert summary['companies']==len({r['ticker'] for r in evaluated})==84
    assert not summary['new_forecasts_or_scores'] and not summary['goal_achieved'] and summary['eps_basis_approvals']==0
    result={'passed':True,'target_records_checked':591,'companies':84,'source_lookups_resolved':len(records),
            'new_public_requests_replayed':34,'raw_facts_loaded':count,'classification_counts':dict(statuses),
            'method':'Independent SQLite source filtering, raw context/evidence multiset reconstruction and exact Decimal comparisons; no evaluator imports.',
            'consensus_or_vendor_basis_certified':False,'goal_achieved':False,
            'summary_sha256':sha(OUT/'summary.json'),'records_sha256':sha(OUT/'all_targets.json')}
    path=OUT/'independent_audit.json'
    if path.exists():
        assert json.loads(path.read_text())==result
    else:
        path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
