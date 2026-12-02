import json,pathlib,urllib.request,urllib.parse,hashlib,datetime,concurrent.futures
P=pathlib.Path('data/acquired/broad_earnings_20261119/prices_blind');D=P/'dolt_legacy';D.mkdir(exist_ok=True)
base='https://www.dolthub.com/api/v1alpha1/post-no-preference/stocks/master?q='
def q(sql):
 p=D/(hashlib.sha256(sql.encode()).hexdigest()+'.json')
 if p.exists():return json.load(open(p))
 url=base+urllib.parse.quote(sql)
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Academic research'}),timeout=35) as f:x=json.load(f)
 out={'sql':sql,'url':url,'retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'response':x};p.write_text(json.dumps(out,indent=2));return out
def rows(x):return x['response'].get('rows',[])
# Immutable original-company snapshot before each termination, never successor identity.
ends={'AXNX':'2024-11-15','ARIS':'2025-10-15','FYBR':'2026-01-20','SPNS':'2025-12-17','SHCO':'2026-01-29','VRE':'2026-05-27','BZH':'2026-10-20','GOCO':'2026-06-16'}
def work(item):
 t,end=item
 try:
  log=rows(q("SELECT commit_hash,date,message FROM dolt_log WHERE date < '"+end+" 00:00:00' LIMIT 1"));h=log[0]['commit_hash']
  identity=rows(q("SELECT * FROM symbol AS OF '"+h+"' WHERE act_symbol='"+t+"'"))
  outputs={}
  for table,col in [('ohlcv','date'),('dividend','ex_date'),('split','ex_date')]:
   sql="SELECT * FROM "+table+" AS OF '"+h+"' WHERE act_symbol='"+t+"' AND "+col+">='2024-09-01' ORDER BY "+col
   x=q(sql); outputs[table]={'rows':len(rows(x)),'query_sha256':hashlib.sha256(sql.encode()).hexdigest()}
  return {'ticker':t,'end_exclusive':end,'commit':log[0],'identity':identity,'coverage':outputs,'adjustment_status':'unresolved_do_not_construct_returns'}
 except Exception as e:return {'ticker':t,'status':'error','error':str(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:out=list(ex.map(work,ends.items()))
(P/'legacy_manifest.json').write_text(json.dumps(out,indent=2));print(json.dumps([{'ticker':x['ticker'],'coverage':x.get('coverage'),'error':x.get('error')} for x in out]))
# Metadata-only GOCO/GOCOQ investigation.
for cutoff in ['2026-06-15','2026-07-22']:
 try:
  log=rows(q("SELECT commit_hash,date,message FROM dolt_log WHERE date<'"+cutoff+"' LIMIT 1"));h=log[0]['commit_hash']
  x=q("SELECT * FROM symbol AS OF '"+h+"' WHERE act_symbol IN ('GOCO','GOCOQ')")
  (P/('goco_identity_'+cutoff+'.json')).write_text(json.dumps({'commit':log,'identity':rows(x)},indent=2))
 except Exception as e:print('metadata_error',type(e).__name__)
