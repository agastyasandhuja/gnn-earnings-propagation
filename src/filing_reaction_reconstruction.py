"""Qualified research conversion/receivable accounts; preserve strict accounts."""
import math

from filing_reaction_accounts import COST, quote_error
from wrds_customer_momentum_accounts_recovered import rebalance


def return_error(row, last_date, last_price):
    """A spanning return must start at the actual last validated observation."""
    error = quote_error(row)
    if error:
        return error
    if row['delisting_flag'] != 'N':
        return 'unreviewed_terminal_return'
    if row['ret'] is None or not math.isfinite(row['ret']) or row['ret'] < -1:
        return 'invalid_total_return'
    if row['missing_flag'] != 'NA':
        return 'missing_total_return'
    if row['duration_flag'] not in ('D1', 'D2', 'D3', 'D4', 'DU', 'P1'):
        return 'unsupported_return_duration'
    if row['previous_date'] != last_date or row['previous_priceflag'] != 'TR':
        return 'return_does_not_span_last_validated_date'
    value = row['previous_price']
    if value is None or not math.isfinite(value) or not math.isclose(value, last_price, rel_tol=1e-8, abs_tol=5e-6):
        return 'return_previous_price_conflict'
    # D* records cannot bridge a missing trading session; P1 explicitly can.
    if row.get('spans_missing_session', False) and row['duration_flag'] != 'P1':
        return 'unverified_multi_session_return'
    return None


def simulate(indices, dates, factors, targets, prices, events, mode, lag=5,
             dell_dividend=True, emit=lambda row: None):
    if lag not in (0, 5, 10):
        raise ValueError('Unfrozen payment-lag scenario')
    sleeves = [dict(cash=20000., assets={}, last={}, claims=[], rights=[]) for _ in range(5)]
    records = []; unfilled = []; unresolved = []; filled = set(); quarters = set()
    fees = 0.; orders = 0; allocations = 0; failed = False; previous = 100000.
    last_known = previous; conversion_count = 0; bridges = []; unknown_marks = []
    for index in indices:
        date = dates[index]
        if failed:
            records.append(dict(session_index=index, date=date, nav=None, daily_return=None))
            continue
        missing = []; fatal = []; day_fee = 0.; traded = 0.
        for number, sleeve in enumerate(sleeves):
            before = sleeve['cash']; sleeve['cash'] *= factors[index]
            emit(dict(kind='cash_accrual', session_index=index, sleeve=number,
                      before=before, after=sleeve['cash']))
            incoming = []
            for stock in sorted(list(sleeve['assets'])):
                value = sleeve['assets'][stock]; last_date, last_price = sleeve['last'][stock]
                event = events.get(stock)
                if event and index >= event['index']:
                    if index != event['index'] or last_date != dates[index-1]:
                        fatal.append(dict(permno=stock, sleeve=number, reason='conversion_previous_session_unverified'))
                        continue
                    quantity = value / last_price
                    amount = quantity * (event['cash'] + (.13 if event['case_index'] == 2 and dell_dividend else 0.))
                    if amount:
                        sleeve['claims'].append(dict(amount=amount, release=index+lag,
                                                     case_index=event['case_index']))
                    successor = event['successor']
                    if successor is not None:
                        row = prices.get((successor, index)); error = quote_error(row)
                        if error:
                            fatal.append(dict(permno=stock, sleeve=number, reason='successor_conversion_'+error))
                            continue
                        incoming.append((successor, quantity*event['shares']*row['price'], row['price']))
                    if event['rights']:
                        sleeve['rights'].append(dict(case_index=event['case_index'], quantity=quantity*event['rights'],
                                                     value=None, liquidated=False))
                    emit(dict(kind='conversion', session_index=index, sleeve=number, old_permno=stock,
                              old_value=value, old_price=last_price, old_quantity=quantity,
                              cash_claim=amount, release=index+lag, successor=successor,
                              successor_units=quantity*event['shares'], rights_units=quantity*event['rights']))
                    del sleeve['assets'][stock]; del sleeve['last'][stock]
                    conversion_count += 1
                    continue
                row = prices.get((stock, index))
                checked = dict(row, spans_missing_session=(last_date != dates[index-1])) if row else None
                error = return_error(checked, last_date, last_price)
                if error:
                    missing.append(dict(session_index=index, date=date, sleeve=number, permno=stock, reason=error))
                    continue
                after = value*(1+row['ret'])
                emit(dict(kind='held_return', session_index=index, sleeve=number, permno=stock,
                          before=value, ret=row['ret'], after=after, previous_date=last_date,
                          source_duration=row['duration_flag']))
                if last_date != dates[index-1]:
                    bridges.append(dict(permno=stock, session_index=index, sleeve=number,
                                        previous_date=last_date, ret=row['ret']))
                if after:
                    sleeve['assets'][stock] = after; sleeve['last'][stock] = (date, row['price'])
                else:
                    del sleeve['assets'][stock]; del sleeve['last'][stock]
            # Existing successor holdings earn today's return before new shares arrive.
            for successor, value, price in incoming:
                if successor in sleeve['assets'] and sleeve['last'][successor][0] != date:
                    fatal.append(dict(permno=successor, sleeve=number, reason='incoming_stock_aggregated_with_unpriced_position'))
                    continue
                sleeve['assets'][successor] = sleeve['assets'].get(successor, 0.)+value
                sleeve['last'][successor] = (date, price)
        number = index % 5; sleeve = sleeves[number]
        due_missing = [r for r in missing if r['sleeve'] == number]
        if fatal or due_missing:
            unresolved.extend(dict(session_index=index, date=date, **r) for r in fatal)
            unresolved.extend(due_missing); failed = True
            records.append(dict(session_index=index, date=date, nav=None, daily_return=None))
            continue
        valid = {}
        for stock, weight in sorted(targets.get(index, {}).items()):
            if weight <= 0:
                continue
            if index+5 > indices[-1]:
                raise ValueError('Entry exceeds fixed phase maturity')
            event = events.get(stock)
            error = ('old_security_legal_conversion_at_or_before_entry' if event and index >= event['index']
                     else quote_error(prices.get((stock, index))))
            if error:
                unfilled.append(dict(session_index=index, date=date, sleeve=number, permno=stock,
                                     target_weight=weight, reason=error))
            else:
                valid[stock] = weight
        before_assets = sleeve['assets']; cash_before = sleeve['cash']
        if not before_assets and cash_before == 0.:
            for stock, weight in valid.items():
                unfilled.append(dict(session_index=index, date=date, sleeve=number, permno=stock,
                                     target_weight=weight, reason='no_liquid_capital_unpaid_claims_excluded'))
            valid = {}; after_assets = {}; cash_after = 0.; fee = 0.
        else:
            after_assets, cash_after, fee, _ = rebalance(before_assets, cash_before, valid, COST)
        filled.update(valid)
        traded = math.fsum(abs(after_assets.get(p, 0.)-before_assets.get(p, 0.)) for p in before_assets.keys() | after_assets.keys())
        orders += sum(abs(after_assets.get(p, 0.)-before_assets.get(p, 0.)) > 1e-8 for p in before_assets.keys() | after_assets.keys())
        if traded > 1e-8 and after_assets:
            quarters.add(int(date[:4])*4+(int(date[5:7])-1)//3)
        allocations += len(valid); day_fee = fee; fees += fee
        emit(dict(kind='rebalance', session_index=index, sleeve=number, assets_before=before_assets,
                  assets_after=after_assets, cash_before=cash_before, cash_after=cash_after,
                  filled_weights=valid, fee=fee, traded_notional=traded))
        sleeve.update(assets=after_assets, cash=cash_after,
                      last={p: (date, prices[p, index]['price']) for p in after_assets})
        for j, s in enumerate(sleeves):
            pending = []
            for claim in s['claims']:
                if claim['release'] <= index:
                    s['cash'] += claim['amount']
                    emit(dict(kind='cash_claim_release', session_index=index, sleeve=j, **claim))
                else:
                    pending.append(claim)
            s['claims'] = pending
        equity = math.fsum(math.fsum(s['assets'].values()) for s in sleeves)
        cash = math.fsum(s['cash'] for s in sleeves)
        receivables = math.fsum(c['amount'] for s in sleeves for c in s['claims'])
        nav = equity+cash+receivables if not missing else None
        if nav is not None and (not math.isfinite(nav) or nav <= 0 or cash < -1e-7):
            raise ValueError('Invalid reconstructed account')
        if index == indices[-1] and any(s['assets'] for s in sleeves):
            raise ValueError('Original five-session maturity did not clear all stocks')
        unknown_marks.extend(missing)
        records.append(dict(session_index=index, date=date, nav=nav,
                            daily_return=nav/previous-1 if nav is not None and previous is not None else None,
                            equity=equity if nav is not None else None, cash=cash, receivables=receivables,
                            gross_equity_exposure=equity/nav if nav is not None else None,
                            fees=day_fee, traded_notional=traded))
        previous = nav
        if nav is not None:
            last_known = nav
    return dict(mode=mode, daily=records, unfilled=unfilled, unresolved=unresolved,
                complete_account=not failed, fees=fees, filled_stocks=sorted(filled),
                filled_allocations=allocations, orders_with_positive_notional=orders,
                populated_trading_quarters=sorted(quarters),
                final_nav=records[-1]['nav'] if not failed else None, last_known_nav=last_known,
                conversions=conversion_count, spanning_returns=bridges, unknown_daily_marks=unknown_marks,
                residual_unpriced_rights=[dict(sleeve=j, **r) for j,s in enumerate(sleeves) for r in s['rights']],
                unpaid_claims=[dict(sleeve=j, **c) for j,s in enumerate(sleeves) for c in s['claims']],
                scenario=dict(payment_lag_sessions=lag, dell_special_dividend_included=dell_dividend),
                qualified_research_model=True, broker_receipt_verified=False)
