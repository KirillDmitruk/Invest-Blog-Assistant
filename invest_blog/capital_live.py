"""Read-only broker totals and public USD quotes for tracked assets."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, DecimalException
from pathlib import Path

import requests

from .model import money, quotation
from .tinvest import TInvest

CRYPTO_IDS = {
    'BTC': 'bitcoin', 'ETH': 'ethereum', 'SOL': 'solana', 'BNB': 'binancecoin',
    'XRP': 'ripple', 'HYPE': 'hyperliquid',
    'TRX': 'tron', 'XAUT': 'tether-gold', 'GRAM': 'the-open-network', 'LIT': 'lighter',
    'PYTH': 'pyth-network', 'ASTER': 'aster-2', 'USDT': 'tether', 'USDC': 'usd-coin',
}
XSTOCK_IDS = {
    'SPYX': 'sp500-xstock', 'SPCXX': 'spacex-xstocks', 'MRVLX': 'marvell-xstock',
    'IEMGX': 'core-msci-emerging-markets-xstock', 'SCHFX': 'schwab-international-equity-xstock',
    'NVDAX': 'nvidia-xstock', 'INTCX': 'intel-xstock', 'AAPLX': 'apple-xstock',
    'TSLAX': 'tesla-xstock', 'KOX': 'coca-cola-xstock', 'JNJX': 'johnson-johnson-xstock',
    'XOMX': 'exxon-mobil-xstock', 'ANTX': 'anthropic-xstock',
}
WALT_CRYPTO_TARGETS = {
    'BTC': 48.75, 'ETH': 19.5, 'BNB': 9.75,
    'SOL': 4.875, 'TRX': 4.875, 'XRP': 4.875, 'HYPE': 4.875,
    'GRAM': 2.5,
}
WALT_PURCHASE_SYMBOLS = (*WALT_CRYPTO_TARGETS, *XSTOCK_IDS, 'XAUT')
MARKET_QUOTE_IDS = {**CRYPTO_IDS, **XSTOCK_IDS}
REFERENCE_SYMBOLS = {source: tuple(CRYPTO_IDS) for source in ('walt_crypto', 'binance', 'bybit')}
REFERENCE_SYMBOLS['walt_other'] = tuple(XSTOCK_IDS)
BROKER_FIELDS = {
    'total_rub': 'totalAmountPortfolio', 'bonds_rub': 'totalAmountBonds',
    'shares_rub': 'totalAmountShares', 'etf_rub': 'totalAmountEtf',
    'cash_rub': 'totalAmountCurrencies',
}
PRICE_FRESHNESS = timedelta(minutes=10)
GOLD_ETF_ISIN = 'RU000A101X50'
GOLD_ETF_UID = 'de82be66-3b9b-4612-9572-61e3c6039013'
GOLD_ETF_FIGI = 'TCS80A101X50'


def is_gold_etf(kind, *, ticker=None, isin=None, instrument_id=None, figi=None):
    return (str(kind).lower() in ('etf', 'instrument_type_etf') and (
        str(ticker).strip().upper().rstrip('@') == 'TGLD' or isin == GOLD_ETF_ISIN
        or instrument_id in (GOLD_ETF_UID, GOLD_ETF_FIGI) or figi == GOLD_ETF_FIGI
    ))


def gold_position_rub(quantity, price, currency):
    try:
        quantity = Decimal(str(quantity))
        price = Decimal(str(price))
        if str(currency).upper() == 'RUB' and quantity.is_finite() and price.is_finite() and quantity > 0 and price > 0:
            return quantity * price
    except DecimalException:
        pass
    return Decimal(0)


def live_gold_rub(positions):
    gold = Decimal(0)
    for position in positions:
        if not is_gold_etf(position.get('instrumentType'), ticker=position.get('ticker'),
                           isin=position.get('isin'), instrument_id=position.get('instrumentUid'),
                           figi=position.get('figi')):
            continue
        quote = position.get('currentPrice')
        try:
            if isinstance(quote, dict):
                gold += gold_position_rub(quotation(position.get('quantity')), quotation(quote), quote.get('currency'))
        except (DecimalException, AttributeError, TypeError):
            continue
    return gold


def broker_snapshot(token, account_ids, local_tz):
    api = TInvest(token, local_tz)
    api.session.verify = str(Path(__file__).resolve().parents[1] / 'deploy/tbank-ca.pem')
    captured_at = datetime.now(timezone.utc)
    day = captured_at.astimezone(local_tz).date().isoformat()
    accounts = []
    try:
        for account_id in dict.fromkeys(account_ids):
            doc = api.portfolio(account_id)
            total = doc.get('totalAmountPortfolio')
            if (not isinstance(total, dict) or total.get('currency', '').upper() != 'RUB'
                or not ({'units', 'nano'} & total.keys())):
                raise ValueError('В GetPortfolio нет итоговой стоимости в рублях.')
            parts = {}
            for key, field in BROKER_FIELDS.items():
                value, currency = money(doc.get(field))
                if not value.is_finite() or (currency != 'RUB' and value):
                    raise ValueError('Некорректная стоимость в GetPortfolio.')
                parts[key] = value
            parts['other_rub'] = parts['total_rub'] - sum(v for k, v in parts.items() if k != 'total_rub')
            parts['gold_rub'] = live_gold_rub(doc.get('positions') or [])
            accounts.append({'account_id': account_id, 'day': day, 'captured_at': captured_at.isoformat(),
                             **{key: str(value) for key, value in parts.items()}})
    finally:
        api.session.close()
    return accounts


def market_quotes(symbols, *, get=None, clock=None):
    instruments = {symbol: MARKET_QUOTE_IDS[symbol] for symbol in set(symbols) & MARKET_QUOTE_IDS.keys()}
    if not instruments:
        return {}
    get = get or requests.get
    response = get('https://api.coingecko.com/api/v3/simple/price',
                   params={'ids': ','.join(sorted(instruments.values())), 'vs_currencies': 'usd',
                           'include_last_updated_at': 'true'},
                   timeout=(4, 9))
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError('Неизвестный формат котировок CoinGecko.')
    current = clock or datetime.now(timezone.utc)
    quotes = {}
    for symbol, coin_id in instruments.items():
        row = payload.get(coin_id)
        if not isinstance(row, dict) or type(row.get('last_updated_at')) is not int:
            continue
        try:
            value = Decimal(str(row['usd']))
            as_of = datetime.fromtimestamp(row['last_updated_at'], timezone.utc)
        except (DecimalException, KeyError, OverflowError, OSError, ValueError):
            continue
        if value.is_finite() and 0 < value <= Decimal('1000000000000') and as_of <= current + timedelta(minutes=2):
            quotes[symbol] = {'price_usd': str(value), 'as_of': as_of.isoformat()}
    if not quotes:
        raise ValueError('CoinGecko не вернул цены с временем котировки.')
    return quotes
