"""Source-sensitivity audit of fixed EPS forecasts; no time-matched replication claim."""
from collections import defaultdict
import datetime as dt
from decimal import Decimal
import hashlib
import json
import re
from pathlib import Path
from statistics import fmean

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119'
ORIGINAL=ROOT/'output/fresh_bias_external12_confirmation/results.json'
OUTPUT=ROOT/'output/staples_independent_consensus_audit'


def read(file):
    return json.loads(file.read_text())


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def money(raw):
    raw=raw.strip().replace('$','').replace(',','')
    if raw.startswith('(') and raw.endswith(')'):
        raw='-'+raw[1:-1]
    return Decimal(raw)


def parse_table(response):
    result=[]
    for line in response.splitlines():
        match=re.match(r'^L\d+:\s*(\d{1,2}/\d{1,2}/\d{4})\s*\|\s*(Q[1-4]\s+\d{4}[^|]*)\|(.+)$',line)
        if not match:
            continue
        values=[v.strip() for v in match[3].split('|')]
        if len(values)<3:
            raise ValueError('Incomplete earnings table row')
        try:
            consensus=money(values[0]);actual=money(values[1])
        except Exception:
            # Missing forecast/actual cells are retained, never imputed.
            consensus=actual=None
        result.append({'display_date':dt.datetime.strptime(match[1],'%m/%d/%Y').date().isoformat(),
                       'display_quarter':match[2].strip(),'consensus':str(consensus) if consensus is not None else None,
                       'actual':str(actual) if actual is not None else None,'evidence':line})
    return result


def run():
    frozen=read(DATA/'freeze.json')
    if frozen['original_predictions_sha256']!=sha(ORIGINAL):
        raise ValueError('Original prediction file changed')
    if frozen['protocol_sha256']!=sha(ROOT/'docs/protocol-staples-independent-consensus-audit.md'):
        raise ValueError('Frozen protocol changed')
    original=read(ORIGINAL)['primary']['predictions']
    bridges={(r['ticker'],r['period_end']):r for r in read(DATA/'quarter_date_bridges.json')['rows']}
    pages={};tables={};hashes={}
    for ticker in frozen['tickers']:
        file=DATA/(ticker+'_marketbeat.json');page=read(file);pages[ticker]=page;hashes[file.name]=sha(file)
        if 'response' not in page:
            tables[ticker]=[];continue
        # Keep upstream identification attached; distributors need not have
        # independent analyst populations.
        if not re.search(r'Earnings data.*sourced.*Fiscal\.ai',page['response'],re.I):
            raise ValueError('External feed attribution not established')
        tables[ticker]=parse_table(page['response'])
    paired=[];unresolved=[]
    for row in original:
        ticker=row['ticker'];bridge=bridges.get((ticker,row['period_end']))
        date=bridge['expected_display_date'] if bridge else row['reported_date']
        found=[r for r in tables[ticker] if r['display_date']==date]
        record={'ticker':ticker,'period_end':row['period_end'],'original_report_date':row['reported_date'],
                'source_url':pages[ticker].get('url'),'pre_release_vintage_verified':False}
        if bridge:
            if sha(ROOT/bridge['cache_file'])!=bridge['cache_sha256']:
                raise ValueError('Issuer bridge evidence changed')
            found=[r for r in found if r['display_quarter'].startswith(bridge['expected_quarter'])]
            record['date_bridge']=bridge
        if len(found)!=1 or found[0]['consensus'] is None or found[0]['actual'] is None:
            unresolved.append({**record,'status':'missing_or_ambiguous_display','candidates':found});continue
        actual=Decimal(row['actual_eps']);external_actual=Decimal(found[0]['actual']);external=Decimal(found[0]['consensus'])
        if actual.quantize(Decimal('.01'))!=external_actual.quantize(Decimal('.01')) or abs(external)<Decimal('.01'):
            unresolved.append({**record,'status':'actual_basis_or_invalid_consensus','candidate':found[0]});continue
        baseline=float(row['input_eps_consensus']);prediction=baseline+abs(baseline)*row['trailing8_median']
        record.update(status='paired_retrospective_display',display=found[0],actual_eps=float(actual),
                      archived_consensus=baseline,fixed_eps_prediction=prediction,external_consensus=float(external),
                      external_surprise_sign=(actual>external)-(actual<external),
                      archived_surprise_sign=(float(actual)>baseline)-(float(actual)<baseline))
        paired.append(record)
    metrics={}
    for name,field in [('fixed_model','fixed_eps_prediction'),('external_consensus','external_consensus'),('archived_consensus','archived_consensus')]:
        firms=defaultdict(list);dollars=[]
        for r in paired:
            error=abs(r['actual_eps']-r[field]);firms[r['ticker']].append(error/abs(r['external_consensus']));dollars.append(error)
        metrics[name]={'issuer_equal_relative_mae':fmean(fmean(v) for v in firms.values()) if firms else None,
                       'dollar_eps_mae':fmean(dollars) if dollars else None}
    result={'purpose':'Retrospective external-display sensitivity; not time-matched independent forecast replication',
            'original_predictions_sha256':sha(ORIGINAL),'external_source_sha256':hashes,
            'date_bridges_sha256':sha(DATA/'quarter_date_bridges.json'),'paired_reports':len(paired),
            'paired_companies':len({r['ticker'] for r in paired}),'unresolved_reports':len(unresolved),
            'changed_surprise_classifications':sum(r['external_surprise_sign']!=r['archived_surprise_sign'] for r in paired),
            'external_positive_surprises':sum(r['external_surprise_sign']>0 for r in paired),
            'metrics':metrics,'rows':paired,'unresolved':unresolved,
            'time_matched_replication_pass':False,'verified_trading_edge':False,
            'limitations':['Retrospective external consensus versions are not independently timestamped before release.',
                           'Underlying analysts/upstream sources can overlap.',
                           'Original forecast training histories still use the original archived feed.',
                           'One original event-date label requires a separate issuer-date erratum.']}
    OUTPUT.mkdir(parents=True,exist_ok=True)
    file=OUTPUT/'results.json';payload=json.dumps(result,indent=2)+'\n'
    if file.exists() and file.read_text()!=payload:
        raise ValueError('Refusing to overwrite different audit output')
    file.write_text(payload)
    print(json.dumps({k:result[k] for k in ['paired_reports','paired_companies','unresolved_reports','changed_surprise_classifications','metrics','time_matched_replication_pass']},indent=2))


if __name__=='__main__':
    run()
