"""Announced dividend events for securities in the broker snapshot."""
from datetime import timedelta
from decimal import DecimalException

from .model import iso_day, money
from .tinvest import TInvestError


def upcoming_dividends(api, positions, today):
    end = today + timedelta(days=90)
    events = []
    unavailable = 0
    for position in positions:
        try:
            # The API filters by record date. A near-term payment can have a past record date.
            rows = api.dividends(position['id'], today - timedelta(days=90), end)
        except TInvestError:
            unavailable += 1
            continue
        position_events = set()
        invalid = False
        for row in rows:
            try:
                if str(row.get('dividendType', '')).strip().casefold() == 'cancelled':
                    continue
                payment = iso_day(row.get('paymentDate'), api.tz)
                record = iso_day(row.get('recordDate'), api.tz)
                buying = iso_day(row.get('lastBuyDate'), api.tz)
                if not payment and not record:
                    invalid = True
                    continue
                if not today <= (payment or record) <= end:
                    continue
                raw = row.get('dividendNet') or {}
                per_share, currency = money(raw) if raw.get('currency') else (None, None)
                position_events.add((payment, record, buying, per_share, currency))
            except (AttributeError, ValueError, TypeError, DecimalException):
                invalid = True
        unavailable += invalid
        for payment, record, buying, per_share, currency in position_events:
            events.append({
                'name': position['name'], 'ticker': position['ticker'],
                'payment_date': payment.isoformat() if payment else None,
                'record_date': record.isoformat() if record else None,
                'last_buy_date': buying.isoformat() if buying else None,
                'per_share': str(per_share) if per_share is not None else None,
                'currency': currency,
            })
    events.sort(key=lambda event: (not event['payment_date'], event['payment_date'] or event['record_date'],
                                   event['name'], event['ticker'], event['last_buy_date'] or '',
                                   event['currency'] or '', event['per_share'] or ''))
    return {'events': events, 'checked': len(positions) - unavailable, 'total': len(positions),
            'through': end.isoformat()}
