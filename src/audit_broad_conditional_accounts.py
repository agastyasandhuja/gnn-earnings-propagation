"""Independent share-based reconstruction; does not import strategy engine."""
import collections,csv,hashlib,json,math,pathlib,datetime
O=pathlib.Path('output/broad_earnings_conditional_diagnostic_v2');P=pathlib.Path('data/acquired/broad_earnings_20261119');prep=json.load(open('output/broad_earnings_prepared/prepared.json'));pxrows=list(csv.DictReader(open(P/'prices_blind/prices.csv')));px={(r['date'],r['ticker']):float(r['adj_close']) for r in pxrows};raw={(r['date'],r['ticker']):float(r['close']) for r in pxrows};dates=[r['date'] for r in csv.DictReader(open('data/acquired/etf_history_20261119/calendar_dates.csv')) if '2024-09-30'<=r['date']<='2026-11-19'];queue=collections.defaultdict(dict)
for e in prep['events']:queue[e['entry_date']][e['ticker']]=e
fee=.0025;checks={};streams={};settlements=[]
def rebalance(s,b,w):
 nav=s+b;lo=0.;hi=nav
 for _ in range(100):
  mid=(lo+hi)/2;traded=abs(mid*w-s)+abs(mid*(1-w)-b)
  if mid+fee*traded>nav:hi=mid
  else:lo=mid
 new=(lo+hi)/2;traded=abs(new*w-s)+abs(new*(1-w)-b)
 return new*w,new*(1-w),fee*traded,traded
for mode in ['signal','bil','spy']:
 # Actual shares of the adjusted-price-index unit, plus locked dollar claims.
 states={t:{'s':0.,'b':.01/(1+fee)/px[(dates[0],'BIL')],'claim':0.,'expiry':None} for t in prep['universe']}
 if mode=='spy':
  for s in states.values():s['s']=.01/(1+fee)/px[(dates[0],'SPY')];s['b']=0.
 out=[]
 for i,d in enumerate(dates):
  cost=1-1/(1+fee) if i==0 else 0.;turn=1/(1+fee) if i==0 else 0.
  for t,s in states.items():
   asset='SPY' if mode=='spy' else t
   if mode=='signal' and s['s'] and t in prep['identity_ends'] and d>=prep['identity_ends'][t]:
    assert t=='BZH','unexpected held mandatory action '+t
    prev=dates[i-1];marked=s['s']*px[(prev,t)];claim=marked/raw[(prev,t)]*33.5;s.update(s=0.,claim=claim);settlements.append({'ticker':t,'date':d,'last_raw_quote_date':prev,'claim':claim,'receipt':'unknown; locked, no BIL reinvestment'})
   e=queue[d].get(t) if mode=='signal' else None;expired=s['expiry'] is not None and i>=s['expiry']
   if e or expired:
    w=1. if e and e['buy'] else 0.;sv=s['s']*px[(d,asset)] if s['s'] else 0.;bv=s['b']*px[(d,'BIL')]
    ns,nb,c,tr=rebalance(sv,bv,w);s['s']=ns/px[(d,t)] if ns else 0.;s['b']=nb/px[(d,'BIL')];s['expiry']=i+60 if e and w else None;cost+=c;turn+=tr
  stock=sum(s['s']*px[(d,'SPY' if mode=='spy' else t)] for t,s in states.items() if s['s']);bil=sum(s['b']*px[(d,'BIL')] for s in states.values());claim=sum(s['claim'] for s in states.values());out.append({'date':d,'nav':stock+bil+claim,'cost':cost,'turnover':turn,'stock_exposure':stock/(stock+bil+claim),'claim':claim})
 reference=list(csv.DictReader(open(O/(mode+'_25_daily.csv'))));diff={k:max(abs(a[k]-float(b[k])) for a,b in zip(out,reference)) for k in ['nav','cost','turnover','stock_exposure']};assert len(out)==len(reference);start=next(i for i,r in enumerate(out) if r['date']>='2025-01-01');total=out[-1]['nav']/out[start-1]['nav']-1;evalcost=sum(r['cost'] for r in out[start:]);checks[mode]={'max_daily_absolute_differences':diff,'evaluation_return':total,'evaluation_fees_initial_capital_units':evalcost,'full_period_fees_initial_capital_units':sum(r['cost'] for r in out),'evaluation_mean_stock_exposure':sum(r['stock_exposure'] for r in out[start:])/len(out[start:]),'evaluation_start_nav':out[start-1]['nav']};streams[mode]=out
assert len(settlements)==1
claim=settlements[0]['claim'];effective=settlements[0]['date'];growth=1.
for prev,d in zip(dates,dates[1:]):
 if d>=effective:growth*=max(1.,px[(d,'BIL')]/px[(prev,'BIL')])
added=claim*(growth-1)/checks['signal']['evaluation_start_nav'];upper=checks['signal']['evaluation_return']+added;bound=json.load(open(O/'cash_receipt_upper_bound.json'));boundcheck={'claim':claim,'positive_day_growth_factor':growth,'added_evaluation_return':added,'primary_upper_return':upper,'bil_return':checks['bil']['evaluation_return'],'gap_to_bil':checks['bil']['evaluation_return']-upper,'matches_recorded_bound':abs(upper-bound['primary_optimistic_upper_total_return'])<1e-12,'interpretation':'Optimistic nuisance-parameter bound only: all positive BIL days, no negative days or entry fees; does not assert spendable cash.'}
hashes=json.load(open(O/'input_hashes.json'));hashbad=[p for p,h in hashes.items() if hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()!=h]
result={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'method':'Independent adjusted-index share holdings, bisection self-financing turnover fees, direct BZH original-share cash claim; no engine imports.','accounts':checks,'settlements':settlements,'cash_receipt_upper_bound':boundcheck,'input_hash_mismatches':hashbad,'limitations':['Exposure comparator fails unresolved ARIS delivery; no completed comparator or full-account trading-edge claim.','BZH cash receipt unverified; value is a locked par receivable.','Gross total-return indices are reinvestment proxies; not literal tax/custody accounting.']};(O/'independent_account_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
