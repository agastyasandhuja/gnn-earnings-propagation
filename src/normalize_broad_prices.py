"""Blind mechanical price normalization. Never extends terminated securities.

Legacy raw closes are unadjusted (NLY control). Cash distributions reinvest at
ex-date close. No splits occur in acquired legacy window; unknown action basis
is rejected rather than guessed. Merger proceeds are NOT price observations.
"""
import argparse,csv,datetime as dt,hashlib,json,pathlib,math
P=pathlib.Path('data/acquired/broad_earnings_20261119/prices_blind')
def read(p):
 with pathlib.Path(p).open() as f:return list(csv.DictReader(f))
def write(p,rows,fields):
 with p.open('w') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--action-validation',required=True,help='JSON rows ticker,verified,source_urls; all eight legacy issuers required.');a=ap.parse_args()
 validation_path=pathlib.Path(a.action_validation);validation=json.load(open(validation_path));validation=validation.get('rows',validation) if isinstance(validation,dict) else validation
 valid={r['ticker']:r for r in validation if r.get('verified') is True and r.get('source_urls')}
 raw=read(P/'legacy_raw_ohlcv.csv');tickers={r['act_symbol'] for r in raw}
 if tickers-set(valid):raise ValueError('Unverified action completeness: '+','.join(sorted(tickers-set(valid))))
 if read(P/'legacy_split.csv'):raise ValueError('Legacy split action needs explicit per-share dividend basis verification before normalization')
 dividends={(r['act_symbol'],r['ex_date']):float(r['amount']) for r in read(P/'legacy_dividend.csv')}
 output=read(P/'prices_available.csv');count=0
 for r in output:
  if any(not r[k] or not math.isfinite(float(r[k])) or float(r[k])<=0 for k in ['adj_close','close']):
   raise ValueError('Missing or invalid acquired price: '+r['ticker']+' '+r['date'])
 for t in sorted(tickers):
  rows=sorted((r for r in raw if r['act_symbol']==t),key=lambda r:r['date']);index=100.;prev=None
  for r in rows:
   c=float(r['close']);div=dividends.get((t,r['date']),0.)
   if c<=0 or div<0:raise ValueError('Invalid close/distribution')
   if prev is not None:index*= (c+div)/prev
   output.append({'date':r['date'],'ticker':t,'adj_close':format(index,'.15g'),'close':r['close'],'volume':r['volume']});prev=c;count+=1
 path=P/'prices.csv';write(path,sorted(output,key=lambda r:(r['date'],r['ticker'])),['date','ticker','adj_close','close','volume'])
 inputs=[P/'prices_available.csv',P/'legacy_raw_ohlcv.csv',P/'legacy_dividend.csv',P/'legacy_split.csv',validation_path,pathlib.Path(__file__)]
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 manifest={'recorded_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'performance_embargo':True,'sha256':{str(path):sha(path)},'input_sha256':{str(p):sha(p) for p in inputs},'assumptions':['Yahoo adjusted closes for 92 original-identity live histories plus existing SPY/BIL.','Eight legacy original-issuer raw closes converted to ex-date-close reinvested cash-dividend indices after source completeness verification.','No legacy splits in the acquired window.','Legacy indices stop on genuine final quoted session. No merger consideration, forward fill, or successor substitution.'],'unavailable_fields':['ARIS elected/prorated merger consideration','GOCO bankruptcy per-share recovery pending exact denominator'],'legacy_rows':count}
 (P/'price_manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps({'normalized_quote_rows':len(output),'legacy_rows':count,'manifest':str(P/'price_manifest.json')}))
if __name__=='__main__':main()
