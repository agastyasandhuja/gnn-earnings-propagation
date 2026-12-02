import pathlib,json,re,hashlib,collections,datetime
P=pathlib.Path('data/acquired/broad_earnings_20261119');groups={}
for f in (P/'responses').glob('*.json'):
 x=json.load(open(f));sql=x['sql_query'];kind=None
 if 'FROM dolt_commit_diff_eps_history ' in sql:
  z=re.search(r"from_commit='([^']+)' AND to_commit='([^']+)'",sql);kind='system'
 elif 'FROM DOLT_DIFF(' in sql:
  z=re.search(r"DOLT_DIFF\('([^']+)','([^']+)','eps_history'\)",sql);kind='function'
 else:continue
 if not z or x['response'].get('query_execution_status')!='Success':continue
 # Same exact paged query appears once per immutable cache filename.
 groups.setdefault((z[1],z[2]),{}).setdefault(kind,[]).extend(x['response'].get('rows',[]))
logs=json.load(open(P/'commit_log_merged.json'))['rows'];times={r['commit_hash']:r['date'] for r in logs};alias={r['alias']:r['baseline_symbol'] for r in json.load(open(P/'issuer_aliases.json'))['rows']}
base=json.load(open(P/'baseline_history.json'))['rows'];seen={(alias.get(r['act_symbol'],r['act_symbol']),r['period_end_date']) for r in base if r.get('reported') is not None and r.get('estimate') is not None};events=[];removed=0;renamed=0;sources=collections.Counter();overlap=[]
for pair,bykind in sorted(groups.items(),key=lambda x:(times[x[0][1]],x[0][1])):
 kind='system' if 'system' in bykind else 'function';sources[kind]+=1
 if len(bykind)==2:
  a={json.dumps(r,sort_keys=True) for r in bykind['system'] if r['diff_type']!='removed'};b={json.dumps(r,sort_keys=True) for r in bykind['function']};overlap.append({'to_commit':pair[1],'equivalent':a==b})
 for r in bykind[kind]:
  if r['diff_type']=='removed':removed+=1;continue
  raw=r['to_act_symbol'];t=alias.get(raw,raw);period=r['to_period_end_date'];key=t,period
  if r.get('to_reported') is None or r.get('to_estimate') is None or key in seen:continue
  seen.add(key);renamed+=raw!=t;events.append({'act_symbol':t,'source_symbol':raw,'period_end_date':period,'reported':r['to_reported'],'estimate':r['to_estimate'],'observed_utc':times[pair[1]],'commit':pair[1],'diff_type':r['diff_type']})
frozen=json.load(open(P/'first_seen_quarters.json'))['rows'];key=lambda r:(r['commit'],r['act_symbol'],r['period_end_date']);a={key(r):r for r in events};b={key(r):r for r in frozen};diff=[k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)]
out={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'method':'Independent cached-query reconstruction; retains completed canonical issuer/period keys permanently, ignores removals, uses first non-null actual+estimate observation. No prices read.','successive_versions':len(groups),'query_modes':dict(sources),'reconstructed_events':len(events),'frozen_events':len(frozen),'exact_mismatches':len(diff),'removed_rows_ignored':removed,'alias_events':renamed,'overlapping_query_comparisons':overlap,'first_seen_sha256':hashlib.sha256((P/'first_seen_quarters.json').read_bytes()).hexdigest()};(P/'independent_first_seen_audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
