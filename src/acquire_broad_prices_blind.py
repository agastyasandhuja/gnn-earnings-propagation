"""Blind quote/action cache only. Never computes security or strategy returns."""
import concurrent.futures as cf
import csv,datetime as dt,hashlib,json,pathlib,threading,urllib.parse,urllib.request,urllib.error
P=pathlib.Path('data/acquired/broad_earnings_20261119'); O=P/'prices_blind'; O.mkdir(exist_ok=True)
UTC=dt.timezone.utc
stop=threading.Event()
def now(): return dt.datetime.now(UTC).isoformat()
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
 t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(x,indent=2));t.replace(p)
freeze=pathlib.Path('output/broad_earnings_pre_return/threshold_freeze_v2.json')
release=O/'acquisition_release.json'
if not release.exists():save(release,{'recorded_utc':now(),'authorization':'Root explicit blind acquisition release; no performance inspection until separate evaluation release.','threshold_freeze_sha256':sha(freeze),'blocked_current_symbols':['ARIS','AXNX','SHCO','VRE','BZH','FYBR','GOCO','SPNS'],'scope':'Raw Yahoo quotes/actions, metadata coverage only; immutable original-issuer legacy Dolt snapshots separate. No returns, rankings or P&L.'})
legacy={'AXNX','ARIS'}
rows=json.load(open(P/'universe.json'))['rows']
start=int(dt.datetime(2024,9,1,tzinfo=UTC).timestamp());end=int(dt.datetime(2026,11,20,tzinfo=UTC).timestamp())
def fetch(r):
 ticker=r['act_symbol'];symbol='EMBJ' if ticker=='ERJ' else ticker
 if ticker in legacy:return {'ticker':ticker,'status':'legacy_current_symbol_blocked'}
 p=O/(ticker+'_yahoo.json')
 url='https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+'?'+urllib.parse.urlencode({'period1':start,'period2':end,'interval':'1d','events':'div,splits,capitalGains'})
 try:
  if not p.exists():
   if stop.is_set():return {'ticker':ticker,'status':'not_requested_after_rate_limit'}
   req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (academic research)'})
   with urllib.request.urlopen(req,timeout=25) as f:raw=f.read()
   data=json.loads(raw);save(p,{'url':url,'retrieved_utc':now(),'response':data})
  obj=json.load(open(p));result=obj['response']['chart']['result'][0];meta=result['meta'];ts=result.get('timestamp',[])
  dates=[dt.datetime.fromtimestamp(t,UTC).date().isoformat() for t in ts]
  adj=result.get('indicators',{}).get('adjclose',[{}])[0].get('adjclose',[])
  return {'ticker':ticker,'query_symbol':symbol,'status':'cached_pending_identity_acceptance','provider_name':meta.get('longName',meta.get('shortName')),'currency':meta.get('currency'),'exchange':meta.get('exchangeName'),'interval':meta.get('dataGranularity'),'rows':len(ts),'adjusted_rows':sum(x is not None for x in adj),'first_date':min(dates) if dates else None,'last_date':max(dates) if dates else None,'dividend_events':len(result.get('events',{}).get('dividends',{})),'split_events':len(result.get('events',{}).get('splits',{})),'path':str(p),'sha256':sha(p)}
 except urllib.error.HTTPError as e:
  if e.code==429:stop.set()
  return {'ticker':ticker,'status':'http_error','code':e.code}
 except Exception as e:return {'ticker':ticker,'status':'error','error':type(e).__name__}
with cf.ThreadPoolExecutor(max_workers=3) as ex:
 results=list(ex.map(fetch,rows))
save(O/'coverage_manifest.json',{'recorded_utc':now(),'performance_embargo':True,'rows':results,'source_code_sha256':sha(pathlib.Path(__file__))})
from collections import Counter
print(json.dumps({'coverage_status':dict(Counter(x['status'] for x in results)),'manifest':str(O/'coverage_manifest.json')}))
