"""Independent cash/long/short ledger for the fixed published Ivc screen."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from statistics import fmean

import numpy as np


def main():
    data=Path('data/acquired/inventory_change_replication_20261128')
    factor_file=Path('data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv')
    output=Path('output/inventory_change_replication_fixed')
    expected=json.loads((output/'results.json').read_text())
    rows=list(csv.DictReader((output/'monthly_scenarios.csv').open()))
    source={}
    for r in csv.DictReader((data/'ivc_monthly.csv').open()):
        if int(r['rank_IVC']) in (1,10):
            source[(int(r['year']),int(r['month']),int(r['rank_IVC']))]=float(r['ret_vw'])/100
    factors={}
    for r in csv.DictReader((factor_file).open()):
        factors[f"{int(r['year'])}-{int(r['month']):02}"]=[float(r[k])/100 for k in ('R_F','R_MKT','R_ME','R_IA','R_ROE','R_EG')]
    for r in rows:
        y,m=map(int,r['month'].split('-'))
        assert abs(float(r['long_low_ivc'])-source[(y,m,1)])<1e-14
        assert abs(float(r['short_high_ivc'])-source[(y,m,10)])<1e-14
        assert abs(float(r['rf'])-factors[r['month']][0])<1e-14
    checks={}
    for name,costs in expected['scenarios'].items():
        fee=costs['fee'];fraction=costs['replacement'];borrow=costs['borrow']
        equity=1/(1+fee)
        rebuilt=[]
        for i,r in enumerate(rows):
            prior=1.0 if i==0 else equity
            cash=equity
            long_open=equity*.5
            short_open=equity*.5
            long_close=long_open*(1+float(r['long_low_ivc']))
            short_close=short_open*(1+float(r['short_high_ivc']))
            cash-=borrow*(short_open+short_close)/2/12
            marked=cash+long_close-short_close
            # Solve after-fee equity against old and after-cost new exposure,
            # rather than calling the evaluation's closed-form factor helper.
            lo,hi=0.0,marked
            if hi<=0:raise ValueError('ruined audit account')
            for _ in range(100):
                mid=(lo+hi)/2
                required=mid+fee*fraction*(long_close+short_close+mid)
                if required>marked:hi=mid
                else:lo=mid
            equity=(lo+hi)/2
            ret=equity/prior-1
            assert abs(ret-float(r[name]))<1e-12
            rebuilt.append(ret)
        panels={}
        for panel,(start,end) in expected['periods'].items():
            selected=[i for i,r in enumerate(rows) if start<=r['month']<=end]
            values=np.array([rebuilt[i] for i in selected])
            benchmark=np.array([factors[rows[i]['month']][0] for i in selected])
            total=float(np.prod(1+values)-1)
            cagr=float((1+total)**(12/len(values))-1)
            excess=float(12*fmean(values-benchmark))
            report=expected['models'][name][panel]
            assert abs(cagr-report['cagr'])<1e-12
            assert abs(total-report['total_return'])<1e-12
            assert abs(excess-report['annualized_arithmetic_excess'])<1e-12
            x=np.array([[1]+factors[rows[i]['month']][1:] for i in selected])
            coefficient=np.linalg.solve(x.T@x,x.T@(values-benchmark))
            alpha=float(12*coefficient[0])
            assert abs(alpha-report['inference']['q5_alpha_annualized'])<1e-10
            panels[panel]={'total_return':total,'cagr':cagr,
                           'annualized_excess':excess,'q5_alpha_annualized':alpha}
        checks[name]={'months_reproduced':len(rows),'panels':panels}
    record={'verified_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'method':'Independent source-column/unit checks, explicit cash/long/short marking and bisection cost funding; normal-equation factor attribution. No evaluation-module imports.',
            'status':'pass','scenarios':checks,
            'limits':'Reproduces the conditional model, not actual turnover, borrow access, original holdings or executable profits.',
            'hashes':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                      [data/'ivc_monthly.csv',factor_file,output/'results.json',Path(__file__)]}}
    destination=output/'independent_audit.json'
    with destination.open('x') as stream:json.dump(record,stream,indent=2)
    print('Independent audit PASS: 270 months, three friction scenarios, nine panel/regression checks.')


if __name__=='__main__':
    main()
