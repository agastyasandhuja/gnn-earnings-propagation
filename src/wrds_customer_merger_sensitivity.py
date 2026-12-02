"""Explicit, post-result hypothetical cash valuations; never vendor overrides."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import duckdb

from wrds_customer_momentum_accounts_recovered import rebalance, quote_error, summary

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'output/wrds_customer_momentum_identity_v2'
RECOVERY = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'
OUT = SOURCE / 'merger_sensitivity_v1'
PROTOCOL = ROOT / 'docs/protocol-wrds-customer-merger-sensitivity.md'
COST = .0025


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def account(targets, quotes, returns, sessions, rf, credits):
    values = {}; cash = 100000.; previous = cash
    records = []; unfilled = []; unresolved = []; terminals = []; assumptions = []
    fees = 0.; turnover = 0.; failed = False
    for h in range(2019 * 12, 2026 * 12):
        if failed:
            records.append({'period': h, 'nav': None, 'monthly_return': None})
            continue
        bad = [(p, quote_error(quotes, p, h - 1, sessions)) for p in values if values[p] > 1e-8]
        bad = [(p, reason) for p, reason in bad if reason]
        if bad:
            unresolved += [{'period': h, 'permno': p, 'kind': 'rebalance_existing', 'reason': r} for p, r in bad]
            failed = True
            records.append({'period': h, 'nav': None, 'monthly_return': None})
            continue
        filled = {}
        for p, w in targets[h].items():
            error = quote_error(quotes, p, h - 1, sessions)
            if error:
                unfilled.append({'period': h, 'permno': p, 'reason': error, 'target_weight': w})
            else:
                filled[p] = w
        values, cash, fee, traded = rebalance(values, cash, filled, COST)
        fees += fee; turnover += traded
        for p in values:
            ret, flag, deletion, variants = returns.get((p, h), (None, None, None, 0))
            if (p, h) in credits:
                if (flag, deletion, variants) != ('DE', 'V', 1):
                    raise ValueError('Scenario does not match the frozen partial delisting')
                continue
            reason = None
            if variants != 1: reason = 'missing_or_ambiguous_return'
            elif ret is None or not math.isfinite(ret) or ret < -1: reason = 'invalid_return'
            elif flag not in ('CR', 'DE', 'EP'): reason = 'unverified_return_flag_' + str(flag)
            elif flag == 'DE' and deletion not in ('A', 'P'): reason = 'unverified_delisting_return_' + str(deletion)
            if reason: unresolved.append({'period': h, 'permno': p, 'kind': 'held_outcome', 'reason': reason})
        if unresolved:
            failed = True
            records.append({'period': h, 'nav': None, 'monthly_return': None})
            continue
        cash *= 1 + rf[h]
        retained = {}
        for p, value in values.items():
            if (p, h) in credits:
                price = quotes[p, h - 1][0]
                end = value / price * credits[p, h]
                cash += end
                assumptions.append({'period': h, 'permno': p, 'starting_dollars': value,
                                    'entry_price': price, 'hypothetical_credit_per_original_share': credits[p, h],
                                    'hypothetical_cash_credited': end, 'executable_or_receipt_verified': False})
                continue
            ret, flag, deletion, _ = returns[p, h]
            end = value * (1 + ret)
            if flag == 'DE':
                cash += end
                terminals.append({'period': h, 'permno': p, 'end_value_credited_to_cash': end})
            elif end > 0:
                retained[p] = end
        values = retained
        final_fee = 0.
        if h == 2025 * 12 + 11 and values:
            bad = [(p, quote_error(quotes, p, h, sessions)) for p in values]
            bad = [(p, r) for p, r in bad if r]
            if bad:
                unresolved += [{'period': h, 'permno': p, 'kind': 'final_liquidation', 'reason': r} for p, r in bad]
                failed = True
                records.append({'period': h, 'nav': None, 'monthly_return': None})
                continue
            final_fee = COST * math.fsum(values.values()); fees += final_fee
            cash += math.fsum(values.values()) - final_fee; values = {}
        nav = cash + math.fsum(values.values())
        records.append({'period': h, 'nav': nav, 'monthly_return': nav / previous - 1, 'fees': fee + final_fee})
        previous = nav
    return {'mode': 'hypothetical_customer_cash_sensitivity', 'monthly': records, 'fees': fees,
            'turnover': turnover, 'unfilled': unfilled, 'unresolved': unresolved, 'terminal_events': terminals,
            'hypothetical_merger_events': assumptions, 'complete_account': not failed,
            'final_nav': records[-1]['nav'] if not failed else None, 'executable_account': False}


def main():
    OUT.mkdir(exist_ok=True)
    freeze_path = OUT / 'diagnostic_freeze.json'
    result_path = OUT / 'results.json'
    if freeze_path.exists() or result_path.exists():
        raise ValueError('Preserve the first diagnostic freeze and result')
    files = [Path(__file__), PROTOCOL, SOURCE / 'panel.duckdb', SOURCE / 'formation_freeze.json',
             SOURCE / 'accounts_endpoint_v3/evaluation_accounts.json',
             ROOT / 'src/wrds_customer_momentum_accounts_recovered.py',
             RECOVERY / 'endpoint_recovery_ledger.json', RECOVERY / 'endpoint_independent_audit.json',
             RECOVERY / 'corporate_action_primary_source_notes_20261126.json',
             ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv']
    freeze = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'new_scenario_payoffs_scored': False,
              'post_result_diagnostic': True, 'hashes': {str(p.relative_to(ROOT)): digest(p) for p in files}}
    freeze_path.write_text(json.dumps(freeze, indent=2) + '\n')
    formation = json.loads((SOURCE / 'formation_freeze.json').read_text())
    if digest(SOURCE / 'panel.duckdb') != formation['database_sha256']:
        raise ValueError('Frozen database changed')
    with duckdb.connect(str(SOURCE / 'panel.duckdb'), read_only=True) as db:
        targets = {}
        for h, p, w in db.execute('SELECT holding_period,permno,customer_weight FROM formation_targets WHERE holding_period>=24228 AND customer_weight>0').fetchall():
            targets.setdefault(h, {})[p] = w
        returns = {(p, h): (r, flag, deletion, n) for p, h, r, flag, deletion, n in db.execute('SELECT * FROM monthly_returns').fetchall()}
        quotes = {(p, h): (pr, flag, day.isoformat() if day else None, status, condition, n)
                  for p, h, pr, flag, day, status, condition, n in db.execute('SELECT * FROM monthly_quotes').fetchall()}
        sessions = {h: day.isoformat() for h, day in db.execute('SELECT period,last_session FROM calendar').fetchall()}
        successor = db.execute("SELECT DISTINCT PERMNO,PERMCO,CUSIP,SecurityNm,MthCalDt,MthPrc,MthPrcFlg,MthPrcDt,TradingStatusFlg,ConditionalType FROM crsp_raw WHERE PERMNO='25044' AND MthCalDt='2024-05-31'").fetchall()
    assert successor == [('25044', '59866', '45720N10', 'INHIBRX BIOSCIENCES INC; COM NONE; CONS', '2024-05-31', '16.250000', 'TR', '2024-05-31', 'A', 'RW')]
    audit = json.loads((RECOVERY / 'endpoint_independent_audit.json').read_text())
    assert audit['passed'] and audit['ledger_sha256'] == digest(RECOVERY / 'endpoint_recovery_ledger.json')
    for row in json.loads((RECOVERY / 'endpoint_recovery_ledger.json').read_text())['return_overrides']:
        returns[row['permno'], row['period']] = (row['return'], 'EP', 'N', 1)
    rf = {}
    with files[-1].open(newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream): rf[int(r['year']) * 12 + int(r['month']) - 1] = float(r['R_F']) / 100
    original = json.loads((SOURCE / 'accounts_endpoint_v3/evaluation_accounts.json').read_text())
    scenarios = {}; prefix_errors = {}
    for name, mirati, inhi in [('no_contingent_payment', 58., 30.), ('maximum_contingent_payment', 70., 35.)]:
        credits = {(14054, 2024 * 12): mirati, (19639, 2024 * 12 + 4): inhi + .25 * 16.25 * (1 - COST)}
        a = account(targets, quotes, returns, sessions, rf, credits)
        errors = [abs(x['nav'] - y['nav']) for x, y in zip(a['monthly'], original['customer']['monthly']) if y['nav'] is not None]
        assert len(errors) == 60 and max(errors) < 1e-7
        prefix_errors[name] = max(errors)
        scenarios[name] = {'summary': summary(a), 'account': a}
    result = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'diagnostic_freeze_sha256': digest(freeze_path),
              'post_result_diagnostic': True, 'rigorous_wealth_bounds': False, 'executable_accounts': False,
              'original_first_60_nav_max_errors': prefix_errors, 'scenarios': scenarios,
              'market_proxy': summary(original['market']), 'cash_proxy': summary(original['cash']),
              'original_primary_test_complete': False, 'profitable_edge_verified': False}
    result_path.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({k: v['summary'] for k, v in scenarios.items()}, indent=2))


if __name__ == '__main__':
    main()
