"""Read the global Bybit account's equity through signed V5 GET requests."""
from __future__ import annotations

from decimal import Decimal
import hashlib
import hmac
import os
from pathlib import Path
import time
from urllib.parse import urlencode

import requests
from dotenv import dotenv_values

from .walt_portfolio import now

BASE_URL = 'https://api.bybit.com'
RECV_WINDOW = '5000'
ENV_FILE = Path(__file__).resolve().parents[1] / '.env'
KEY_NAMES = ('BYBIT_API_KEY', 'BYBIT_API_SECRET')


class BybitError(ValueError):
    pass


def configured():
    return all(credentials())


def credentials():
    local = dotenv_values(ENV_FILE, interpolate=False)
    source = local if any(key in local for key in KEY_NAMES) else os.environ
    return tuple((source.get(key) or '').strip() for key in KEY_NAMES)


def fetch_portfolio(get=None):
    api_key, secret = credentials()
    if not api_key or not secret:
        raise BybitError('Заполни BYBIT_API_KEY и BYBIT_API_SECRET в локальном .env.')
    get = get or requests.get

    def read(endpoint, params=()):
        query = urlencode(params)
        stamp = str(int(time.time() * 1000))
        message = stamp + api_key + RECV_WINDOW + query
        headers = {
            'X-BAPI-API-KEY': api_key,
            'X-BAPI-TIMESTAMP': stamp,
            'X-BAPI-RECV-WINDOW': RECV_WINDOW,
            'X-BAPI-SIGN': hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest(),
        }
        try:
            response = get(BASE_URL + endpoint + ('?' + query if query else ''),
                           headers=headers, timeout=(4, 10), allow_redirects=False)
            if response.status_code == 403:
                raise BybitError('Bybit отклонил запрос. Проверь ограничения доступа и IP ключа.')
            if response.status_code != 200:
                raise BybitError('Bybit временно не вернул данные.')
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            if isinstance(exc, BybitError):
                raise
            raise BybitError('Не удалось получить ответ от Bybit.') from None
        if not isinstance(payload, dict):
            raise BybitError('Неизвестный формат ответа Bybit.')
        code = payload.get('retCode')
        if type(code) is not int or code != 0:
            errors = {
                10002: 'Bybit отклонил время запроса. Синхронизируй часы Windows.',
                10003: 'Bybit не принял ключ. Проверь ключ и тип аккаунта.',
                10004: 'Bybit не принял подпись. Проверь API Secret.',
                10005: 'У ключа Bybit нет доступа к просмотру активов.',
                10010: 'Текущий публичный IP не совпадает с IP в настройках ключа Bybit.',
            }
            raise BybitError(errors.get(code, 'Bybit не вернул баланс для этого аккаунта.')
                             if type(code) is int else 'Неизвестный формат ответа Bybit.')
        result = payload.get('result')
        if not isinstance(result, dict):
            raise BybitError('Bybit вернул неполные данные.')
        return result

    checked = read('/v5/user/query-api')
    if type(checked.get('readOnly')) is not int or checked['readOnly'] != 1:
        raise BybitError('Для портфеля нужен ключ Bybit с режимом Read-Only.')
    captured_at = now().isoformat()
    overview = read('/v5/asset/asset-overview', (('valuationCurrency', 'USD'),))
    try:
        items = overview['list']
        if not isinstance(items, list):
            raise ValueError()
        accounts = []
        for account in items:
            name = account['accountType']
            if account.get('valuationCurrency') != 'USD' or not isinstance(name, str) or not name:
                raise ValueError()
            accounts.append({'name': name[:80], 'value_usd': usd_value(account['totalEquity'])})
        total_usd = usd_value(overview['totalEquity'])
        if not accounts and Decimal(total_usd):
            raise ValueError()
    except (ArithmeticError, ValueError, KeyError, TypeError, AttributeError):
        raise BybitError('Bybit не подтвердил полную оценку активов в USD.') from None
    return {'captured_at': captured_at, 'total_usd': total_usd, 'accounts': accounts}


def usd_value(raw):
    value = Decimal(str(raw))
    if not value.is_finite() or abs(value) > Decimal('1000000000000'):
        raise ValueError()
    return str(value)
