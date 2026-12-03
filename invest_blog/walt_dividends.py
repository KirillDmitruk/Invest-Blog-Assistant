"""Public dividend events for the xStocks saved in the Walt portfolio."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal, DecimalException, localcontext

import requests

from .model import iso_dt

PUBLIC_API = 'https://api.xstocks.fi/api/v2/public'


def _pages(get, path, params, *, first_page=1):
    for page in range(first_page, first_page + 5):
        response = get(f'{PUBLIC_API}/{path}', params={**params, 'page': page, 'pageSize': 100},
                       timeout=(3, 7))
        response.raise_for_status()
        document = response.json(parse_float=Decimal)
        rows, has_next = document['nodes'], document['page']['hasNextPage']
        if not isinstance(rows, list) or type(has_next) is not bool:
            raise ValueError('Некорректный ответ xStocks')
        yield from rows
        if not has_next:
            return
    raise ValueError('Получена только часть событий xStocks')


def _upcoming(get, symbol, now):
    latest = {}
    for row in _pages(get, 'corporate-actions/upcoming', {'symbol': symbol}):
        if row['xstockSymbol'].casefold() != symbol.casefold() or row['caType'] != 'CashDividend':
            continue
        previous = latest.get(row['eventId'])
        if previous is None or row['version'] > previous['version']:
            latest[row['eventId']] = row
    for row in latest.values():
        if row['status'] != 'Scheduled':
            continue
        when = iso_dt(row['effectiveTimeUtc']).astimezone(now.tzinfo)
        if now <= when <= now + timedelta(days=90):
            net = row.get('netCashflowUsd')
            per_unit = Decimal(str(net)) if net is not None else None
            event = {'symbol': symbol, 'at': when.isoformat()}
            if per_unit is not None and per_unit.is_finite() and per_unit > 0:
                event.update(event_id=row['eventId'], net_per_unit_usd=str(per_unit))
            yield event


def _applied(get, symbol, now):
    seen = set()
    for row in _pages(get, f'assets/{symbol}/multiplier/history', {'network': 'Ton'}, first_page=0):
        if row['reason'] != 'Dividend' or row['id'] in seen:
            continue
        seen.add(row['id'])
        when = iso_dt(row['activationDateTime']).astimezone(now.tzinfo)
        if not now - timedelta(days=90) <= when <= now:
            continue
        prior, current = Decimal(str(row['previousMultiplier'])), Decimal(str(row['multiplier']))
        if not (prior.is_finite() and current.is_finite() and 0 < prior < current):
            continue
        with localcontext() as context:
            context.prec = 32
            change = (current / prior - 1) * 100
        yield {'symbol': symbol, 'at': when.isoformat(), 'units_change_pct': str(change)}


def walt_dividends(positions, now, get=None):
    if not positions:
        return {'status': 'empty'}
    get = get or requests.get

    def read(position):
        symbol, name = position
        result = {}
        for key, fetch in (('upcoming', _upcoming), ('applied', _applied)):
            try:
                result[key] = [dict(row, name=name) for row in fetch(get, symbol, now)]
            except (requests.RequestException, AttributeError, KeyError, ValueError, TypeError, DecimalException):
                result[key] = None
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(read, positions))
    report = {'status': 'ok', 'total': len(positions), 'checked_at': now.isoformat()}
    for key in ('upcoming', 'applied'):
        report[key + '_checked'] = sum(result[key] is not None for result in results)
        rows = [event for result in results for event in result[key] or []]
        report[key] = sorted(rows, key=lambda event: (event['at'], event['symbol']),
                             reverse=key == 'applied')
    return report
