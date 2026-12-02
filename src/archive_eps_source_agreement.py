"""All-target source agreement, with no calibration fitting or EPS-error scoring."""
import argparse
from collections import Counter, defaultdict
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
import ssl
import time
from pathlib import Path
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/common_calibration_eps_source_bridge_20261128'
OUT = ROOT/'output/common_calibration_eps_source_agreement'
TAGS = ('EarningsPerShareDiluted','EarningsPerShareBasicAndDiluted')
LIMIT = 2*1024**2


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verified_path(name):
    path = (ROOT/name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('source path outside project')
    return path


def verify(frozen):
    for name, expected in frozen.items():
        if sha(verified_path(name)) != expected:
            raise ValueError('changed frozen input: '+name)


def prepare():
    DATA.mkdir(exist_ok=False)
    prediction = ROOT/'output/broad_archive_calibration/predictions.json'
    periodic = ROOT/'output/common_calibration_periodic_clock_inventory/all_records.json'
    originals = json.loads(prediction.read_text())['primary']
    candidates = json.loads(periodic.read_text())
    assert len(originals) == len(candidates) == 591
    files = [Path(__file__).resolve(), ROOT/'docs/protocol-archive-eps-source-agreement.md',prediction,periodic]
    by_key = defaultdict(list)
    for folder in ('sec_graph_earnings_20261126','sec_earnings_industry_controls_20261126'):
        journal = ROOT/'data/acquired'/folder/'acquisition_journal.jsonl'
        files.append(journal)
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            by_key[str(int(row['cik'])).zfill(10),row['tag']].append(row)
    issuers = {}
    targets = []
    for original, source in zip(originals,candidates):
        ticker = original['ticker']
        assert re.fullmatch('[A-Z]{1,5}', ticker)
        assert (ticker,original['period_end']) == (source['ticker'],source['vendor_period_end'])
        path = ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f'{ticker}_submissions.json'
        if ticker not in issuers:
            files.append(path)
            issuers[ticker] = str(int(json.loads(path.read_text())['cik'])).zfill(10)
        assert source['candidates'] and not source['ambiguous_distinct_report_dates']
        targets.append({'ticker':ticker,'cik':issuers[ticker],'vendor_period_end':original['period_end'],
                        'archive_actual_eps':original['actual_eps'],'original_periodic':source['candidates'][0]})
    existing = []; missing = []
    for cik in sorted(set(issuers.values())):
        for tag in TAGS:
            found = by_key.get((cik,tag),[])
            if not found:
                missing.append({'cik':cik,'tag':tag,
                                'url':f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json'})
                continue
            signatures = {(r['status'],r.get('sha256'),r.get('http_status')) for r in found}
            if len(signatures) != 1:
                raise ValueError('conflicting cached source states')
            record = found[0]
            if record['status'] == 'acquired':
                path = verified_path(record['path'])
                if path.stat().st_size > LIMIT or sha(path) != record['sha256']:
                    raise ValueError('invalid cached concept bytes/hash')
                files.append(path)
            elif not (record['status'] == 'concept_absent' and record.get('http_status') == 404):
                raise ValueError('unresolved cached source state')
            existing.append(record)
    assert len(issuers) == 84 and len(missing) == 34
    plan = {'created_at':dt.datetime.now(dt.timezone.utc).isoformat(),
            'stage':'source agreement only; no new model or scores', 'targets':targets,
            'existing_sources':existing,'missing_jobs':missing,'issuer_count':len(issuers),
            'sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
    save_new(DATA/'source_plan.json',plan)
    print(json.dumps({'targets':591,'issuers':84,'missing_concept_jobs':len(missing)},indent=2))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('public source redirects are not followed')


def acquire():
    plan = json.loads((DATA/'source_plan.json').read_text()); verify(plan['sha256'])
    journal = DATA/'acquisition_journal.jsonl'
    if journal.exists():
        raise FileExistsError('inspect prior execution and receipt before any explicit recovery')
    folder = DATA/'concepts'; folder.mkdir()
    context = ssl.create_default_context(); context.minimum_version = ssl.TLSVersion.TLSv1_3
    opener = urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=context))
    records = []; state = 'running'; errors = 0; previous = 0.
    try:
        with journal.open('x') as stream:
            for job in plan['missing_jobs']:
                time.sleep(max(0, previous+.55-time.monotonic())); previous=time.monotonic()
                row = {**job,'at_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
                try:
                    request = urllib.request.Request(job['url'],headers={
                        'User-Agent':'gnn-earnings-propagation/1.0 academic research source-quality pilot',
                        'Accept':'application/json'})
                    with opener.open(request,timeout=25) as response:
                        if 'json' not in response.headers.get('Content-Type',''):
                            raise ValueError('unexpected media type')
                        raw = response.read(LIMIT+1)
                    if len(raw)>LIMIT:
                        raise ValueError('oversized response')
                    doc = json.loads(raw)
                    if int(doc.get('cik',-1)) != int(job['cik']) or doc.get('tag') != job['tag'] or doc.get('taxonomy') != 'us-gaap' or not isinstance(doc.get('units'),dict):
                        raise ValueError('source identity/schema mismatch')
                    path = folder/f"CIK{job['cik']}_{job['tag']}.json"
                    with path.open('xb') as dest:
                        dest.write(raw)
                    row.update(status='acquired',path=str(path.relative_to(ROOT)),sha256=sha(path),bytes=len(raw))
                    errors = 0
                except urllib.error.HTTPError as exc:
                    row.update(status='concept_absent' if exc.code==404 else 'source_error',http_status=exc.code)
                    if exc.code in (403,429):
                        state='stopped_access_denial_or_rate_limit'
                    elif exc.code != 404:
                        errors += 1
                    else:
                        errors = 0
                except (urllib.error.URLError,TimeoutError,ValueError) as exc:
                    row.update(status='source_error',error_type=type(exc).__name__,detail=str(exc));errors += 1
                records.append(row);stream.write(json.dumps(row,allow_nan=False)+'\n');stream.flush()
                if errors>=3:
                    state='stopped_repeated_source_errors'
                if len(records)%5==0 or state!='running':
                    print(json.dumps({'state':state,'completed':len(records),'scheduled':34}),flush=True)
                if state!='running':
                    break
        if state=='running':
            state='completed'
    finally:
        save_new(DATA/'acquisition_receipt.json',{'state':state,'scheduled':34,'completed':len(records),
                   'status_counts':dict(Counter(r['status'] for r in records)),
                   'journal_sha256':sha(journal) if journal.exists() else None,
                   'unattempted':plan['missing_jobs'][len(records):], 'goal_achieved':False})
    print(json.dumps({'state':state,'completed':len(records),'counts':dict(Counter(r['status'] for r in records))}),flush=True)


def classify(target, states, documents):
    result = {**target,'fact_evidence':[], 'consensus_eps_basis_approved':False,
              'exhaustive_first_release_approved':False,'forecast_or_score_changed':False}
    if any(states.get(tag) not in ('acquired','concept_absent') for tag in TAGS):
        return {**result,'status':'unresolved_concept_lookup'}
    filing = target['original_periodic']; invalid = False
    for tag in TAGS:
        if states[tag]=='concept_absent':
            continue
        doc = documents[tag]
        for fact in doc.get('units',{}).get('USD/shares',[]):
            if (fact.get('accn') != filing['accession'] or fact.get('filed') != filing['filing_date']
                    or fact.get('form') != filing['form'] or fact.get('end') != filing['report_date']):
                continue
            try:
                start = dt.date.fromisoformat(fact.get('start',''))
                finish = dt.date.fromisoformat(fact['end'])
                if not 60 <= (finish-start).days+1 <= 120:
                    continue
                if isinstance(fact.get('val'),bool):
                    raise ValueError('boolean EPS')
                value = Decimal(str(fact.get('val')))
                if not value.is_finite():
                    raise ValueError('nonfinite EPS')
            except (ValueError,TypeError,InvalidOperation):
                invalid = True;continue
            result['fact_evidence'].append({'concept':tag,'start':str(start),'end':str(finish),
                                           'value':str(value),'accession':fact['accn'],'filed':fact['filed']})
    if invalid:
        return {**result,'status':'invalid_matching_source_fact'}
    contexts = {(r['start'],r['end'],Decimal(r['value'])) for r in result['fact_evidence']}
    if not contexts:
        return {**result,'status':'annual_without_direct_quarter_eps' if filing['form']=='10-K' else 'no_direct_current_quarter_eps'}
    if len(contexts)!=1:
        return {**result,'status':'conflicting_quarter_context_or_value'}
    value = next(iter(contexts))[2]
    actual = Decimal(str(target['archive_actual_eps']))
    if not actual.is_finite():
        raise ValueError('invalid frozen archive actual')
    return {**result,'source_quarter_eps':str(value),
            'status':'numeric_agreement_only' if value==actual else 'numeric_disagreement_basis_unresolved'}


def inventory():
    if OUT.exists():
        raise FileExistsError('preserve existing inventory')
    plan = json.loads((DATA/'source_plan.json').read_text()); verify(plan['sha256'])
    extra = [json.loads(line) for line in (DATA/'acquisition_journal.jsonl').read_text().splitlines()]
    expected = {(r['cik'],r['tag']) for r in plan['missing_jobs']}
    assert len({(r['cik'],r['tag']) for r in extra}) == len(extra)
    assert all((r['cik'],r['tag']) in expected for r in extra)
    records = {(r['cik'],r['tag']):r for r in plan['existing_sources']+extra}
    hashes = dict(plan['sha256'])
    for path in (DATA/'source_plan.json',DATA/'acquisition_journal.jsonl',DATA/'acquisition_receipt.json'):
        hashes[str(path.relative_to(ROOT))] = sha(path)
    for r in extra:
        if r['status']=='acquired':
            path=verified_path(r['path'])
            if path.stat().st_size>LIMIT or sha(path)!=r['sha256']:
                raise ValueError('changed new source')
            hashes[r['path']]=r['sha256']
    save_new(DATA/'inventory_freeze.json',{'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'sha256':hashes})
    documents = {}
    for key,r in records.items():
        if r['status']!='acquired':
            continue
        doc=json.loads(verified_path(r['path']).read_text())
        if int(doc.get('cik',-1)) != int(key[0]) or doc.get('tag') != key[1] or doc.get('taxonomy') != 'us-gaap':
            raise ValueError('concept source identity mismatch')
        documents[key]=doc
    rows=[]
    for target in plan['targets']:
        cik=target['cik']; states={tag:records.get((cik,tag),{}).get('status') for tag in TAGS}
        rows.append(classify(target,states,{tag:documents.get((cik,tag)) for tag in TAGS}))
    summary={'targets':len(rows),'companies':len({r['ticker'] for r in rows}),
             'source_classification_counts':dict(Counter(r['status'] for r in rows)),
             'eps_basis_approvals':0,'new_forecasts_or_scores':False,'goal_achieved':False,
             'note':'Numeric source agreement is not proof of vendor EPS definition, analyst comparability or forecasting success.'}
    OUT.mkdir();save_new(OUT/'all_targets.json',rows);save_new(OUT/'summary.json',summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prepare','acquire','inventory'])
    args=parser.parse_args();{'prepare':prepare,'acquire':acquire,'inventory':inventory}[args.stage]()
