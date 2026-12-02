"""Blind exact-primary-key recovery for immutable original-issuer histories."""
import concurrent.futures as cf,csv,datetime as dt,hashlib,json,pathlib,urllib.request,urllib.parse
P=pathlib.Path('data/acquired/broad_earnings_20261119/prices_blind');D=P/'dolt_legacy';ident=json.load(open(P/'legacy_identity_manifest.json'))
ends={'AXNX':'2024-11-15','ARIS':'2025-10-15','FYBR':'2026-01-20','SPNS':'2025-12-17','SHCO':'2026-01-29','VRE':'2026-05-27','BZH':'2026-10-20','GOCO':'2026-06-16'}
dates=sorted({r['date'] for r in csv.DictReader(open('data/acquired/etf_history_20261119/prices.csv')) if r['ticker']=='SPY' and r['date']>='2024-09-01'})
jobs=[]
for x in ident:
 t=x['ticker'];h=x['immutable_commit'];ds=[d for d in dates if d<ends[t]]
 for start in range(0,len(ds),35):
  chunk=ds[start:start+35];keys=','.join("('"+d+"','"+t+"')" for d in chunk)
  jobs.append((t,'ohlcv',"SELECT * FROM ohlcv AS OF '"+h+"' WHERE (date,act_symbol) IN ("+keys+")",len(chunk)))
 for table in ['dividend','split']:
  jobs.append((t,table,"SELECT * FROM "+table+" AS OF '"+h+"' WHERE act_symbol='"+t+"' AND ex_date>='2024-09-01'",None))
def fetch(job):
 t,table,sql,n=job;p=D/(hashlib.sha256(sql.encode()).hexdigest()+'.json')
 try:
  if not p.exists():
   u='https://www.dolthub.com/api/v1alpha1/post-no-preference/stocks/master?q='+urllib.parse.quote(sql)
   with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Academic research'}),timeout=30) as f:x=json.load(f)
   tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps({'sql':sql,'url':u,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'response':x},indent=2));tmp.replace(p)
  x=json.load(open(p));return {'ticker':t,'table':table,'expected_dates':n,'rows':len(x['response'].get('rows',[])),'status':x['response'].get('query_execution_status'),'cache':str(p)}
 except Exception as e:return {'ticker':t,'table':table,'status':'error','error':type(e).__name__}
with cf.ThreadPoolExecutor(max_workers=3) as ex:result=list(ex.map(fetch,jobs))
(P/'legacy_point_coverage.json').write_text(json.dumps({'performance_embargo':True,'source_code_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'queries':result},indent=2))
from collections import Counter
print(json.dumps({'queries':len(result),'statuses':dict(Counter(r['status'] for r in result)),'quote_rows':sum(r.get('rows',0) for r in result if r['table']=='ohlcv')}))
