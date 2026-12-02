import concurrent.futures,csv,datetime as dt,hashlib,json,pathlib,urllib.parse,urllib.request
p=pathlib.Path('data/acquired/broad_earnings_20261119/prices_blind');d=p/'dolt_legacy';ends={'AXNX':'2024-11-15','ARIS':'2025-10-15','FYBR':'2026-01-20','SPNS':'2025-12-17','SHCO':'2026-01-29','VRE':'2026-05-27','BZH':'2026-10-20','GOCO':'2026-06-16'}
base={r['ticker']:r for r in json.load(open(p/'legacy_identity_manifest.json'))};cal=sorted({r['date'] for r in csv.DictReader(open('data/acquired/etf_history_20261119/prices.csv')) if r['ticker']=='SPY'})
def q(sql):
 f=d/(hashlib.sha256(sql.encode()).hexdigest()+'.json');u='https://www.dolthub.com/api/v1alpha1/post-no-preference/stocks/master?q='+urllib.parse.quote(sql)
 if not f.exists():
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Academic research'}),timeout=25) as h:x=json.load(h)
  f.write_text(json.dumps({'sql':sql,'url':u,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'response':x},indent=2))
 return json.load(open(f))['response'].get('rows',[])
def work(item):
 t,end=item;cut=(dt.date.fromisoformat(end)+dt.timedelta(days=2)).isoformat();last=max(x for x in cal if x<end)
 try:
  log=q("SELECT commit_hash,date,message FROM dolt_log WHERE date<'"+cut+"' LIMIT 1")[0];h=log['commit_hash'];ident=q("SELECT * FROM symbol AS OF '"+h+"' WHERE act_symbol='"+t+"'")
  if not ident or ident[0]['security_name']!=base[t]['identity']['security_name']:return {'ticker':t,'status':'identity_rejected'}
  rows=q("SELECT * FROM ohlcv AS OF '"+h+"' WHERE date='"+last+"' AND act_symbol='"+t+"'")
  return {'ticker':t,'commit':log,'identity':ident,'date':last,'quote_rows':rows,'status':'original_identity_verified'}
 except Exception as e:return {'ticker':t,'status':type(e).__name__}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:r=list(ex.map(work,ends.items()))
(p/'legacy_final_quote_patch.json').write_text(json.dumps(r,indent=2));print(json.dumps([{'ticker':x['ticker'],'status':x['status'],'date':x.get('date'),'rows':len(x.get('quote_rows',[]))} for x in r]))
