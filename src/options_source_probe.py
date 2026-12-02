"""Bounded quote-source QA, not a trading strategy or performance evaluation."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import ssl
import urllib.parse
import urllib.request

HEAD = '0d5k0a6m5v3g5ck9hoqmbvv8p4i0tme2'
ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/acquired/options_feasibility_20261119'
DATES = ('2024-01-03', '2024-01-05', '2024-01-08')


def complete_rows(response):
    if response.get('query_execution_status') != 'Success':
        raise ValueError('Source query incomplete: ' + str(response.get('query_execution_status')))
    rows = response.get('rows')
    if not isinstance(rows, list):
        raise ValueError('Missing row list')
    return rows


def fetch_quotes():
    # Fixed public endpoint and analyst-written literals only; no credentials or user SQL.
    query = (f"SELECT * FROM option_chain AS OF '{HEAD}' WHERE "
             "date IN ('2024-01-03','2024-01-05','2024-01-08') AND act_symbol='SPY'")
    url = 'https://www.dolthub.com/api/v1alpha1/post-no-preference/options/master?' + urllib.parse.urlencode({'q': query})
    target = DEST / 'alignment_quotes_spy.json'
    if target.exists():
        cached = json.loads(target.read_text())
        if cached['url'] != url:
            raise ValueError('Cached query differs')
        complete_rows(cached['response'])
        return target
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    request = urllib.request.Request(url, headers={'User-Agent': 'QuantResearch/1.0'})
    with urllib.request.urlopen(request, context=context, timeout=55) as result:
        raw = result.read(5_000_001)
    if len(raw) > 5_000_000:
        raise ValueError('Oversized response')
    response = json.loads(raw)
    complete_rows(response)
    cached = {'url': url, 'head': HEAD, 'retrieved_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'http_body_sha256': hashlib.sha256(raw).hexdigest(), 'response': response}
    with target.open('x') as out:
        json.dump(cached, out, indent=2)
    return target


def audit(path):
    rows = complete_rows(json.loads(path.read_text())['response'])
    raw_stock = ROOT / 'data/acquired/etf_history_20261119/SPY.json'
    stock = json.loads(raw_stock.read_text())['chart']['result'][0]
    close = {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): c
             for t, c in zip(stock['timestamp'], stock['indicators']['quote'][0]['close'])}
    pairs = {}
    for row in rows:
        key = (row['date'], row['expiration'], row['strike'])
        if row['date'] not in DATES or row['act_symbol'] != 'SPY':
            raise ValueError('Unexpected source key')
        if row['call_put'] not in ('Call', 'Put'):
            raise ValueError('Unknown option type')
        if row['call_put'] in pairs.setdefault(key, {}):
            raise ValueError('Duplicate contract key')
        pairs[key][row['call_put']] = row
    output = []
    # Use three nearest paired strikes in the nearest 20-40-day expiry per control date.
    # Bounds are deliberately permissive American-option sanity checks: 0-6% rates,
    # <=$3 PV dividends, not an exact parity equality or a proof of quote timestamps.
    for date in DATES:
        spot = close[date]
        eligible = [(k, v) for k, v in pairs.items() if k[0] == date and set(v) == {'Call', 'Put'}
                    and 20 <= (dt.date.fromisoformat(k[1])-dt.date.fromisoformat(date)).days <= 40]
        if not eligible:
            raise ValueError('Missing control date/expiry')
        expiry = min(k[1] for k, _ in eligible)
        selected = sorted(((k, v) for k, v in eligible if k[1] == expiry),
                          key=lambda kv: (abs(float(kv[0][2])-spot), float(kv[0][2])))[:3]
        for key, legs in selected:
            cb, ca = (float(legs['Call'][x]) for x in ('bid', 'ask'))
            pb, pa = (float(legs['Put'][x]) for x in ('bid', 'ask'))
            if not all(math.isfinite(x) and x >= 0 for x in (cb, ca, pb, pa)) or ca < cb or pa < pb:
                raise ValueError('Invalid control quote')
            strike = float(key[2]); years = (dt.date.fromisoformat(expiry)-dt.date.fromisoformat(date)).days/365
            # American bounds: S-PV(D)-K <= C-P <= S-K*exp(-rT).
            implied_spot_interval = [cb-pa+strike*math.exp(-.06*years), ca-pb+strike+3]
            output.append({'date': date, 'expiration': expiry, 'strike': strike,
                           'yahoo_unadjusted_close': spot, 'call_bid_ask': [cb, ca], 'put_bid_ask': [pb, pa],
                           'american_sanity_spot_interval': implied_spot_interval,
                           'same_date_close_within_permissive_bounds': implied_spot_interval[0] <= spot <= implied_spot_interval[1]})
    return {'purpose': 'source alignment QA only; no option P&L', 'head': HEAD, 'rows': len(rows),
            'source_hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (path, raw_stock)},
            'controls': output,
            'limitation': 'Permissive American bounds cannot establish exact quote time, tradability, deliverable or vendor provenance.'}


if __name__ == '__main__':
    path = fetch_quotes()
    result = audit(path)
    out = DEST / 'alignment_audit_spy.json'
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
