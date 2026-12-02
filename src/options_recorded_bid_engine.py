"""Protocol-compliance correction: require recorded positive bids at exit.

Copied from the frozen pilot engine; this is not an independent audit. Original
entry checks, fees, sizing and financing are unchanged. Crossed/missing asks are
retained as execution caveats. Missing exit bids still fail. Prior runs remain.
"""
import statistics
from volatility_options_pilot import START, COST, FEE, quantity, positive, valid_quote

def simulate_recorded_bids(prepared, quotes, bil, mode):
    dates = prepared['dates']
    units = START/((1+COST)*bil[dates[0]])
    held, trades, daily, misses = {}, [], [], []
    fees = START-units*bil[dates[0]]
    premium = 0.
    for day in dates:
        price = bil[day]
        today = quotes[day]
        for key, position in list(held.items()):
            event = position['event']; n = position['quantity']
            if day != event['exit']:
                continue
            legs = [today.get(c) for c in event['contracts']]
            if not all(r and positive(r.get('bid')) for r in legs):
                raise ValueError('Unresolved held-contract exit ' + str(event))
            gross = 100*n*sum(float(r['bid']) for r in legs)
            opt_fee = 2*n*FEE
            proceeds = gross-opt_fee
            if proceeds >= 0:
                units += proceeds/((1+COST)*price)
                bil_fee = proceeds*COST/(1+COST)
            else:
                units += proceeds/((1-COST)*price)
                bil_fee = -proceeds*COST/(1-COST)
            fees += opt_fee+bil_fee
            trades.append({**event, 'quantity': n, 'entry_premium': position['premium'],
                           'exit_value': gross, 'option_fees': position['option_fees']+opt_fee,
                           'option_pnl_after_option_fees': gross-position['premium']-position['option_fees']-opt_fee,
                           'entry_bil_fee': position['bil_fee'], 'exit_bil_fee': bil_fee,
                           'exit_ask_missing_or_crossed': any(not valid_quote(r) for r in legs),
                           'exit_displayed_size_shortfall': any(not positive(r['bid_size']) or n > int(r['bid_size']) for r in legs)})
            del held[key]

        def mark():
            total = 0.
            for p in held.values():
                legs = [today.get(c) for c in p['event']['contracts']]
                if not all(r and positive(r['bid']) for r in legs):
                    return None
                total += p['quantity']*100*sum(float(r['bid']) for r in legs)
            return total

        entries = [e for e in prepared['events'] if e['entry'] == day and e['status'] == 'selected'
                   and (mode == 'always' or mode == 'signal' and e['signal'])]
        for event in entries:
            value = mark()
            if value is None:
                raise ValueError('Cannot size trade with unknown current NAV')
            legs = [today.get(c) for c in event['contracts']]
            if not all(valid_quote(r) and positive(r['ask_size']) for r in legs):
                misses.append({**event, 'reason': 'entry_quote_or_size_missing'})
                continue
            asks = [float(r['ask']) for r in legs]
            n = quantity(units*price+value, asks, [r['ask_size'] for r in legs])
            if n == 0:
                misses.append({**event, 'reason': 'whole_straddle_exceeds_budget_or_size'})
                continue
            cost = n*(100*sum(asks)+2*FEE)
            sale = cost/(1-COST)
            if sale > units*price+1e-8:
                raise ValueError('Hidden borrowing')
            units -= sale/price
            bil_fee = sale-cost
            option_fee = n*2*FEE
            fees += option_fee+bil_fee
            premium += n*100*sum(asks)
            held[(event['selection'], event['symbol'])] = {'event': event, 'quantity': n,
                'premium': n*100*sum(asks), 'option_fees': option_fee, 'bil_fee': bil_fee}
        value = mark()
        if value is None:
            misses.append({'date': day, 'reason': 'held_bid_mark_missing'})
        nav = None if value is None else units*price+value
        daily.append({'date': day, 'nav': nav, 'bil_value': units*price,
                      'option_bid_value': value, 'open_straddles': sum(p['quantity'] for p in held.values())})
    if held:
        raise ValueError('Options still held at end')
    known = all(r['nav'] is not None for r in daily)
    peak = START; mdd = 0.
    for row in daily:
        if row['nav'] is not None:
            peak = max(peak, row['nav']); mdd = min(mdd, row['nav']/peak-1)
    return {'mode': mode, 'total_return': daily[-1]['nav']/START-1, 'final_nav': daily[-1]['nav'],
            'fees_dollars': fees, 'premium_invested_dollars': premium, 'completed_trades': trades,
            'missing_or_unfilled': misses, 'daily': daily,
            'daily_max_drawdown': mdd if known else None, 'all_daily_marks_known': known,
            'average_option_bid_value_fraction': statistics.mean(r['option_bid_value']/r['nav'] for r in daily) if known else None}
