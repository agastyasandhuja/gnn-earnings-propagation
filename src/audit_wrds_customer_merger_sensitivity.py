"""Original CSV + Decimal audit; no sensitivity/account engine import."""
import csv
import datetime as dt
import gzip
import json
from collections import defaultdict
from decimal import Decimal as D

from audit_wrds_customer_accounts import ROOT, sha, number, near, trade_error, independent_budget, FEE


def main():
    form = ROOT / 'output/wrds_customer_momentum_identity_v2'
    out = form / 'merger_sensitivity_v1'
    result_path = out / 'results.json'
    report_path = out / 'independent_audit.json'
    if report_path.exists(): raise ValueError('Preserve the first independent audit')
    result = json.loads(result_path.read_text())
    freeze_path = out / 'diagnostic_freeze.json'
    freeze = json.loads(freeze_path.read_text())
    assert result['diagnostic_freeze_sha256'] == sha(freeze_path)
    for name, digest in freeze['hashes'].items(): assert sha(ROOT / name) == digest
    import duckdb
    weights = defaultdict(dict); needed = set()
    with duckdb.connect(str(form / 'panel.duckdb'), read_only=True) as db:
        for h, p, w in db.execute('SELECT holding_period,permno,customer_weight FROM formation_targets WHERE holding_period>=24228 AND customer_weight>0').fetchall():
            weights[h][p] = D(str(w)); needed.update(((p, h - 1), (p, h)))
    quotes = defaultdict(set); returns = defaultdict(set); sessions = {}; successor = set(); rows = 0
    raw = ROOT / 'data/acquired/wrds_customer_momentum_20261125/crsp_monthly_ciz.csv.gz'
    with gzip.open(raw, 'rt', newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            rows += 1
            date = dt.date.fromisoformat(r['MthCalDt']); h = date.year * 12 + date.month - 1
            p = int(r['PERMNO']); key = p, h
            if p == 84398: sessions[h] = r['MthPrcDt']
            if p == 25044 and h == 2024 * 12 + 4:
                successor.add((r['CUSIP'], r['SecurityNm'], r['MthPrc'], r['MthPrcFlg'], r['MthPrcDt'], r['TradingStatusFlg'], r['ConditionalType']))
            if key not in needed: continue
            quotes[key].add((number(r['MthPrc']), r['MthPrcFlg'], r['MthPrcDt'] or None, r['TradingStatusFlg'], r['ConditionalType']))
            returns[key].add((number(r['MthRet']), r['MthRetFlg'], r['MthDelFlg']))
    assert rows == 2133140
    assert successor == {('45720N10', 'INHIBRX BIOSCIENCES INC; COM NONE; CONS', '16.250000', 'TR', '2024-05-31', 'A', 'RW')}
    recovery = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'
    for r in json.loads((recovery / 'endpoint_recovery_ledger.json').read_text())['return_overrides']:
        returns[r['permno'], r['period']] = {(D(r['decimal_return']), 'EP', 'N')}
    rf = {}
    with (ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream): rf[int(r['year']) * 12 + int(r['month']) - 1] = D(r['R_F']) / 100
    reports = {}
    for name, mirati, inhi in [('no_contingent_payment', D(58), D(30)), ('maximum_contingent_payment', D(70), D(35))]:
        credits = {(14054, 2024 * 12): mirati, (19639, 2024 * 12 + 4): inhi + D('.25') * D('16.25') * (1 - FEE)}
        book = result['scenarios'][name]['account']
        assert book['complete_account'] and not book['unresolved']
        cash = D(100000); assets = {}; fees = D(0); previous = cash
        unfilled = []; terminals = []; hypothetical = []; endpoint = []; maximum_error = 0.
        for i, h in enumerate(range(2019 * 12, 2026 * 12)):
            ref = book['monthly'][i]; assert ref['period'] == h and ref['nav'] is not None
            assert all(trade_error(quotes, (p, h - 1), sessions) is None for p, v in assets.items() if v > D('1e-8'))
            fill = {}
            for p, w in weights[h].items():
                err = trade_error(quotes, (p, h - 1), sessions)
                if err: unfilled.append((h, p, err))
                else: fill[p] = w
            assets, cash, fee = independent_budget(assets, cash, fill); fees += fee
            cash *= 1 + rf[h]; retained = {}
            for p, value in assets.items():
                assert len(returns[p, h]) == 1
                ret, flag, deletion = next(iter(returns[p, h]))
                if (p, h) in credits:
                    assert (flag, deletion) == ('DE', 'V') and len(quotes[p, h - 1]) == 1
                    entry = next(iter(quotes[p, h - 1]))[0]
                    credit = value / entry * credits[p, h]; cash += credit
                    hypothetical.append((h, p, value, entry, credits[p, h], credit))
                else:
                    assert ret is not None and ret >= -1 and flag in ('CR', 'DE', 'EP')
                    assert flag != 'DE' or deletion in ('A', 'P')
                    end = value * (1 + ret)
                    if flag == 'DE': cash += end; terminals.append((h, p))
                    elif end > 0: retained[p] = end
                    if flag == 'EP': endpoint.append((h, p))
            assets = retained
            if h == 2025 * 12 + 11:
                assert all(trade_error(quotes, (p, h), sessions) is None for p in assets)
                fee = FEE * sum(assets.values()); fees += fee
                cash += sum(assets.values()) - fee; assets = {}
            nav = cash + sum(assets.values())
            near(nav, ref['nav']); near(nav / previous - 1, ref['monthly_return'])
            maximum_error = max(maximum_error, abs(float(nav) - ref['nav'])); previous = nav
        near(fees, book['fees']); near(cash, book['final_nav'])
        assert unfilled == [(r['period'], r['permno'], r['reason']) for r in book['unfilled']]
        assert terminals == [(r['period'], r['permno']) for r in book['terminal_events']]
        assert len(hypothetical) == len(book['hypothetical_merger_events']) == 2
        for check, r in zip(hypothetical, book['hypothetical_merger_events']):
            assert check[:2] == (r['period'], r['permno'])
            for x, key in zip(check[2:], ('starting_dollars', 'entry_price', 'hypothetical_credit_per_original_share', 'hypothetical_cash_credited')): near(x, r[key])
        cagr = (float(cash) / 100000) ** (1 / 7) - 1
        near(D(str(cagr)), result['scenarios'][name]['summary']['cagr'])
        reports[name] = {'months_verified': 84, 'maximum_nav_difference': maximum_error,
                         'hypothetical_credits_verified': 2, 'endpoint_recovered_events_actually_used': endpoint,
                         'market_proxy_final_wealth_gap': float(cash) - result['market_proxy']['final_nav']}
    audit = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'passed': True, 'source_csv_rows': rows,
             'results_sha256': sha(result_path), 'scenarios': reports, 'working_trading_edge_verified': False,
             'executable_accounts_or_wealth_bounds_verified': False,
             'scope': 'All 168 hypothetical account-month NAVs and returns, fees, final wealth, unfilled orders, ordinary modeled delistings and both assumed merger credits independently reconstructed from original monthly CSV and Decimal cash budgeting. No strategy-engine import.',
             'journal_limitation': 'The scenario summary defaults endpoint_recovered_holding_events to zero because its journal omits that field. One previously audited endpoint return is actually used in each scenario; the audit lists it. This does not affect NAV or return calculations.'}
    report_path.write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__': main()
