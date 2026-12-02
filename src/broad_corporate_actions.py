"""Conservative verified mandatory consideration; never invent availability dates."""
import math


class SettlementError(ValueError):
    """Cannot value or transact the mandatory consideration with verified evidence."""


def truth(value):
    return value is True or str(value).strip().lower()=='true'


def number(value,label,*,zero=False):
    try:x=float(value)
    except (ValueError,TypeError):raise SettlementError(f'missing or invalid {label}') from None
    if not math.isfinite(x) or x<0 or (not zero and x==0):raise SettlementError(f'missing or invalid {label}')
    return x


def settle_position(*,ticker,stock_value,last_original_raw_close,day,action,successor_raw_close=None,scheduled_exit=None):
    """Value verified mandatory consideration from a genuine last nominal quote.

    Dollar stock value already reflects total-return-index dividend reinvestment;
    dividing by the last nominal close gives synthetic original shares. This is
    not literal tax-lot custody. No ordinary dividend is added a second time.
    """
    if action.get('baseline_ticker')!=ticker or not truth(action.get('entitlement_verified')) or not truth(action.get('consideration_verified')) or not action.get('source_urls'):
        raise SettlementError(f'unverified corporate action for {ticker}')
    if day<action.get('effective_date','9999-12-31'):
        raise SettlementError(f'corporate action not yet effective for {ticker}')
    shares=number(stock_value,'marked position')/number(last_original_raw_close,'last original raw close')
    kind=action.get('kind','');cash=number(action.get('cash_per_original_share'),'cash consideration per share',zero=True)
    if kind not in ('cash_merger','stock_cash_merger','cancellation_recovery'):
        raise SettlementError(f'unsupported or unresolved mandatory consideration for {ticker}')
    receipt=action.get('cash_receipt_date') or ''
    if receipt and (not truth(action.get('receipt_verified')) or receipt<action['effective_date']):
        raise SettlementError(f'unverified or invalid cash receipt date for {ticker}')
    result={'shares':shares,'cash_receivable':shares*cash,'cash_receipt_date':receipt,'source_urls':action['source_urls'],'stock_delivery':None}
    if kind=='stock_cash_merger':
        deliveries=action.get('stock_deliveries') or []
        if len(deliveries)!=1 or not truth(action.get('delivery_verified')) or not action.get('stock_delivery_date') or not action.get('liquidation_date') or not truth(action.get('liquidation_verified')):
            raise SettlementError(f'unverified successor delivery or liquidation for {ticker}')
        if action.get('liquidation_date_kind')!='earliest_verified_tradable':
            raise SettlementError(f'liquidation date is not verified as a capability date for {ticker}')
        if not (action['effective_date']<=action['stock_delivery_date']<=action['liquidation_date']):
            raise SettlementError(f'invalid successor delivery/tradability date order for {ticker}')
        if action['stock_delivery_date']>day or (scheduled_exit and action['liquidation_date']>scheduled_exit):
            raise SettlementError(f'successor not demonstrably tradable by required time for {ticker}')
        delivery=deliveries[0];successor=delivery.get('ticker','')
        if not successor or delivery.get('same_issuer') is not False:raise SettlementError(f'invalid successor identity for {ticker}')
        units=shares*number(delivery.get('shares_per_original_share'),'exchange ratio')
        result['stock_delivery']={'ticker':successor,'units':units,'value':units*number(successor_raw_close,'successor raw close'),
                                  'liquidation_date':action['liquidation_date']}
    elif cash<=0 and not (kind=='cancellation_recovery' and truth(action.get('zero_recovery_verified'))):
        raise SettlementError(f'missing verified cash consideration for {ticker}')
    return result
