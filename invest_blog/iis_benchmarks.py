"""Public market closes for the local IIS chart. Never send account data."""
from __future__ import annotations

import csv
import logging
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from math import isfinite
from threading import Lock
from time import monotonic
from xml.etree import ElementTree

import requests

from .performance import evaluate, load_history

FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv'
ISS_URL = 'https://iss.moex.com/iss/history/engines/stock/markets/index/securities'
CBR_URL = 'https://www.cbr.ru/scripts/XML_dynamic.asp'
BENCHMARKS = (
    ('sp500', 'S&P 500', 'USD', 'https://fred.stlouisfed.org/series/SP500'),
    ('rtsi', 'РТС', 'USD', 'https://www.moex.com/ru/index/RTSI'),
    ('imoex', 'Индекс МосБиржи', 'RUB', 'https://www.moex.com/ru/index/IMOEX'),
)
PERIODS = {30, 90, 365}
MAX_AGE = 7  # Never fill a long provider outage with a flat line.


def _get(url, params):
    response = requests.get(url, params=params, timeout=(3, 5))
    response.raise_for_status()
    return response


def _positive(raw):
    try:
        value = float(raw)
    except (ValueError, TypeError):
        return None
    return value if isfinite(value) and value > 0 else None


def _fred(start, end):
    rows = csv.DictReader(_get(FRED_URL, {'id': 'SP500', 'cosd': start.isoformat(), 'coed': end.isoformat()}).text.splitlines())
    return {date.fromisoformat(r['observation_date']): val for r in rows if (val := _positive(r['SP500'])) is not None}


def _iss(key, start, end):
    result = {}
    offset = 0
    for _ in range(24):  # Bounded pagination, more than enough for the supported period.
        body = _get(f'{ISS_URL}/{key.upper()}.json', {
            'from': start.isoformat(), 'till': end.isoformat(), 'start': offset,
            'iss.only': 'history,history.cursor', 'history.columns': 'TRADEDATE,BOARDID,CLOSE',
        }).json()
        history = body['history']
        columns = history['columns']
        rows = history['data']
        for fields in rows:
            row = dict(zip(columns, fields))
            close = _positive(row['CLOSE'])
            if close is not None:
                day = date.fromisoformat(row['TRADEDATE'])
                if day in result and result[day] != close:
                    raise ValueError('Conflicting exchange closes')
                result[day] = close
        cursor = dict(zip(body['history.cursor']['columns'], body['history.cursor']['data'][0]))
        if cursor['INDEX'] != offset:
            raise ValueError('Unexpected exchange cursor')
        offset += cursor['PAGESIZE']
        if offset >= cursor['TOTAL']:
            return result
        if not rows or cursor['PAGESIZE'] <= 0:
            break
    raise ValueError('Incomplete exchange history')


def _cbr(start, end):
    payload = _get(CBR_URL, {
        'date_req1': start.strftime('%d/%m/%Y'), 'date_req2': end.strftime('%d/%m/%Y'),
        'VAL_NM_RQ': 'R01235',
    }).content
    result = {}
    for row in ElementTree.fromstring(payload).findall('Record'):
        amount = _positive(row.findtext('Value', '').replace(',', '.'))
        nominal = _positive(row.findtext('Nominal'))
        if amount is not None and nominal is not None:
            result[datetime.strptime(row.attrib['Date'], '%d.%m.%Y').date()] = amount / nominal
    return result


class MarketData:
    """Short-lived cache keyed only by public, calendar-aligned market windows."""
    def __init__(self):
        self._data = {}
        self._lock = Lock()

    def _series(self, key, start, end):
        cache_key = (key, start, end)
        with self._lock:
            cached = self._data.get(cache_key)
            if cached and cached[0] > monotonic():
                return cached[1]
        try:
            if key == 'sp500':
                values = _fred(start, end)
            elif key == 'usd_rub':
                values = _cbr(start, end)
            else:
                values = _iss(key, start, end)
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError, ElementTree.ParseError) as exc:
            logging.getLogger(__name__).info('IIS market data unavailable: %s (%s)', key, type(exc).__name__)
            values = {}
        with self._lock:
            now = monotonic()
            self._data = {k: v for k, v in self._data.items() if v[0] > now}
            self._data[cache_key] = (now + (3600 if values else 45), values)
        return values

    def get(self, start, end):
        # Use full calendar months, never a request per broker snapshot.
        first = (start - timedelta(days=MAX_AGE + 1)).replace(day=1)
        next_month = (end.replace(day=28) + timedelta(days=4)).replace(day=1)
        last = next_month - timedelta(days=1)
        keys = [b[0] for b in BENCHMARKS] + ['usd_rub']
        with ThreadPoolExecutor(max_workers=len(keys)) as executor:
            return dict(zip(keys, executor.map(lambda key: self._series(key, first, last), keys)))


def _asof(series):
    days = sorted(series)

    def value(day):
        index = bisect_right(days, day) - 1
        if index < 0 or (day - days[index]).days > MAX_AGE:
            return None
        return series[days[index]]

    return value


def comparison(store, account_id, days, market):
    history = load_history(store, account_id=account_id)
    all_days = sorted(history.valuations)
    empty = {'from': None, 'to': None, 'dates': [], 'series': [], 'approximate': False, 'reason': ''}
    if not all_days:
        return dict(empty, reason='Для этого счёта ещё нет сохранённых снимков.')
    end = all_days[-1]
    dates = [d for d in all_days if d >= end - timedelta(days=days)]
    start = dates[0]
    empty.update({'from': start.isoformat(), 'to': end.isoformat()})
    result = evaluate(history, start, end, include_curve=True)
    if result['status'] != 'ok':
        return dict(empty, reason=result['reason'])
    market_data = market.get(start, end)
    fx_at = _asof(market_data.get('usd_rub', {}))
    curves = [{
        'key': 'iis', 'label': 'Мой ИИС', 'source': None, 'reason': '',
        'values': [point['return_pct'] for point in result['curve']],
    }]
    for key, label, currency, source in BENCHMARKS:
        values = market_data.get(key, {})
        index_at = _asof(values)
        levels = []
        for day in dates:
            # There is no intraday index series: never use a same-day close
            # that could occur after the broker snapshot. FX is an effective
            # daily official rate, not a close, so use the snapshot date.
            index = index_at(day - timedelta(days=1))
            fx = fx_at(day) if currency == 'USD' else 1.0
            levels.append(index * fx if index is not None and fx is not None else None)
        base = levels[0]
        if not values:
            reason = 'Источник индекса недоступен'
        elif currency == 'USD' and not market_data.get('usd_rub'):
            reason = 'Нет курсов USD/RUB Банка России'
        elif base is None:
            reason = 'Нет котировки или курса на начало периода'
        elif levels[-1] is None:
            reason = 'Нет котировки или курса на конец периода'
        elif any(v is None for v in levels):
            reason = 'Есть пропуски в истории'
        else:
            reason = ''
        curves.append({
            'key': key, 'label': label, 'source': source, 'reason': reason,
            'values': [round((v / base - 1) * 100, 4) if base is not None and v is not None else None for v in levels],
        })
    return dict(empty, dates=[d.isoformat() for d in dates], series=curves, approximate=not result['exact_twr'])
