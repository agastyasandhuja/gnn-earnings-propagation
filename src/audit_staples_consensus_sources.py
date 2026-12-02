"""Independent local reconstruction of external-display sensitivity and date erratum."""
import csv
import datetime as dt
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
from collections import defaultdict,Counter
from statistics import fmean

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119'
OUTPUT=ROOT/'output/staples_independent_consensus_audit'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a,b):
    assert math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-12),(a,b)


def main():
    result=read(OUTPUT/'results.json');frozen=read(DATA/'freeze.json')
    original_file=ROOT/'output/fresh_bias_external12_confirmation/results.json'
    assert frozen['original_predictions_sha256']==sha(original_file)==result['original_predictions_sha256']
    assert frozen['protocol_sha256']==sha(ROOT/'docs/protocol-staples-independent-consensus-audit.md')
    original=read(original_file)['primary']['predictions']
    assert [(r['ticker'],r['period_end']) for r in original]==[(r['ticker'],r['period_end']) for r in result['rows']]
    assert len(result['rows'])==42 and len({r['ticker'] for r in result['rows']})==12 and result['unresolved']==[]
    assert result['time_matched_replication_pass'] is False and result['verified_trading_edge'] is False
    errors=defaultdict(list);dollars=defaultdict(list)
    for row,old in zip(result['rows'],original):
        file=DATA/(row['ticker']+'_marketbeat.json');assert sha(file)==result['external_source_sha256'][file.name]
        page=read(file);assert row['display']['evidence'] in page['response']
        line=row['display']['evidence'];cells=[s.strip() for s in re.sub(r'^L\d+:\s*','',line).split('|')]
        assert dt.datetime.strptime(cells[0],'%m/%d/%Y').date().isoformat()==row['display']['display_date']
        assert cells[1]==row['display']['display_quarter']
        consensus=Decimal(cells[2].replace('$','').replace(',',''))
        actual=Decimal(cells[3].replace('$','').replace(',',''))
        assert consensus==Decimal(row['display']['consensus']) and actual==Decimal(row['display']['actual'])
        assert actual.quantize(Decimal('.01'))==Decimal(old['actual_eps']).quantize(Decimal('.01'))
        close(float(consensus),row['external_consensus']);close(float(actual),row['actual_eps'])
        expected=old['input_eps_consensus']*(1+old['trailing8_median']) if old['input_eps_consensus']>=0 else old['input_eps_consensus']+abs(old['input_eps_consensus'])*old['trailing8_median']
        close(expected,row['fixed_eps_prediction']);close(row['archived_consensus'],old['input_eps_consensus'])
        assert row['pre_release_vintage_verified'] is False
        if row['display']['display_date']!=old['reported_date']:
            bridge=row['date_bridge'];assert row['display']['display_date']==bridge['expected_display_date']
            assert cells[1].startswith(bridge['expected_quarter'])
            assert sha(ROOT/bridge['cache_file'])==bridge['cache_sha256']
            releases=read(ROOT/bridge['cache_file'])['releases']
            primary=next(r for r in releases if r['source_url']==bridge['primary_source_url'])['text']
            assert bridge['primary_date_evidence'] in primary
        for name,forecast in [('fixed_model',expected),('external_consensus',float(consensus)),('archived_consensus',old['input_eps_consensus'])]:
            error=abs(float(actual)-forecast);errors[name].append((row['ticker'],error/abs(float(consensus))));dollars[name].append(error)
    for name,values in errors.items():
        groups=defaultdict(list)
        for t,value in values:groups[t].append(value)
        close(fmean(fmean(v) for v in groups.values()),result['metrics'][name]['issuer_equal_relative_mae'])
        close(fmean(dollars[name]),result['metrics'][name]['dollar_eps_mae'])
    original_csv=ROOT/'data/ecosystems/staples/bias_confirmation/fresh_own_release/forecasts.csv'
    corrected_csv=DATA/'fresh_history_date_corrected.csv';erratum=read(DATA/'release_date_errata.json')
    assert sha(original_csv)==erratum['original_sha256'] and sha(corrected_csv)==erratum['corrected_sha256']
    a=list(csv.DictReader(original_csv.open()));b=list(csv.DictReader(corrected_csv.open()));assert len(a)==len(b)
    changed=[]
    for old,new in zip(a,b):
        if old==new:continue
        assert old['ticker']==new['ticker']=='CL' and old['period_end']==new['period_end']=='2026-03'
        assert old['reported_date']=='2026-04-30' and new['reported_date']=='2026-05-01'
        assert {k for k in old if old[k]!=new[k]}=={'reported_date','cutoff_date','snapshot_age_days'}
        changed.append(new)
    assert len(changed)==2 and {r['cutoff_days'] for r in changed}=={'1','7'}
    corrected=read(ROOT/'output/fresh_bias_external12_date_corrected/results.json')
    old_result=read(original_file)
    for panel in ['primary','fresh7_sensitivity']:
        old_rows={(r['ticker'],r['period_end']):r for r in old_result[panel]['predictions']}
        new_rows={(r['ticker'],r['period_end']):r for r in corrected[panel]['predictions']}
        assert set(old_rows)==set(new_rows)
        for key,old in old_rows.items():
            new=new_rows[key]
            for field in ['trailing8_median','longrun_mean','half_median','input_eps_consensus','target']:
                close(float(old[field]),float(new[field]))
        for model in ['consensus','trailing8_median','longrun_mean','half_median']:
            for field,value in old_result[panel]['metrics'][model].items():
                close(float(value),float(corrected[panel]['metrics'][model][field]))
    ledger=read(DATA/'pre_release_source_ledger.json');assert len(ledger['rows'])==12
    assert [(r['ticker'],r['period_end']) for r in ledger['rows']]==[(r['ticker'],r['period_end']) for r in frozen['pre_release_source_sample']]
    for row in ledger['rows']:
        if row['status']!='dated_pre_release_numeric_index_excerpt':continue
        cache=DATA/row['source_cache'];assert sha(cache)==row['source_sha256']
        assert row['evidence'] in read(cache)['response'] and row['source_url'] in read(cache)['response']
        assert row['publication_date']<row['release_date']
        assert row['underlying_analyst_independence_verified'] is False
    summary={'status':'passed','paired_displays':42,'companies':12,'original_forecasts_unchanged':True,
             'date_bridges':len(read(DATA/'quarter_date_bridges.json')['rows']),'corrected_events':1,'corrected_horizon_rows':2,
             'original_and_date_corrected_forecast_values_and_metrics_match':True,
             'fixed_pre_release_sample_statuses':dict(Counter(r['status'] for r in ledger['rows'])),
             'time_matched_independent_replication_verified':False,'verified_trading_edge':False,
             'result_sha256':sha(OUTPUT/'results.json'),'corrected_result_sha256':sha(ROOT/'output/fresh_bias_external12_date_corrected/results.json')}
    (OUTPUT/'independent_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
