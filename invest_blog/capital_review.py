"""Market exposure from the values already used in consolidated capital."""
from collections import defaultdict
from decimal import Decimal

from .capital_live import CRYPTO_IDS
from .model import fmt_money

MARKETS = {
    'russia': 'Российский рынок',
    'international': 'Зарубежные акции и фонды',
    'crypto': 'Криптовалюта',
    'gold': 'Золото',
    'cash': 'Деньги и стейблкоины',
    'savings': 'Долгосрочные сбережения',
    'deposit': 'Вклад',
    'reserve': 'Резерв · денежный рынок',
    'foreign_reserve': 'Резерв для Walt',
    'unclassified': 'Без разбивки по рынкам',
}
STABLECOINS = {'USDT', 'USDC', 'DAI', 'USD'}


def market_symbol(row):
    symbol = row.get('quote_symbol') or row['name'].upper().partition(' · ')[0].strip()
    return symbol if symbol in CRYPTO_IDS else None


def manual_market(row):
    if row['source'] == 'deposit':
        return 'deposit'
    name = row['name'].strip().upper()
    symbol = row.get('quote_symbol') or name.partition(' · ')[0]
    if row['source'] == 'cash' or symbol in STABLECOINS:
        return 'cash'
    if symbol == 'XAUT':
        return 'gold'
    source = row['source']
    if source == 'walt_other' or symbol == 'NVDA-RM':
        return 'international'
    if source in ('walt_crypto', 'cifra', 'binance') or (
        source == 'bybit' and (symbol in CRYPTO_IDS or name.startswith('КРИПТО'))
    ):
        return 'crypto'
    if source == 'sber' and 'ПДС' in name:
        return 'savings'
    return 'unclassified'


def review_balance(allocation, total, locked):
    market_totals = defaultdict(Decimal)
    unknown = set()
    repeated = defaultdict(set)
    for row in allocation:
        market = row['market']
        value = row.get('value_rub')
        if value is None:
            unknown.add(market)
        else:
            market_totals[market] += Decimal(value)
        if market == 'crypto' and row.get('symbol'):
            repeated[row['symbol']].add(row['source'])

    facts = []
    if total is None or total <= 0:
        return [{'title': 'Оценка баланса', 'text': 'Для сравнения долей нужна полная положительная оценка портфеля.'}]
    exposed = {market: value for market, value in market_totals.items()
               if market != 'unclassified' and market not in unknown and value > 0}
    if exposed:
        top, value = max(exposed.items(), key=lambda item: item[1])
        share = format(value / total * 100, '.1f').replace('.', ',')
        facts.append({'title': 'Крупнейшая известная доля',
                      'text': f'«{MARKETS[top]}» — {share}% общего капитала.'})
    cash = market_totals.get('cash', Decimal(0))
    if cash > 0:
        share = format(cash / total * 100, '.1f').replace('.', ',')
        facts.append({'title': 'Деньги и стейблкоины',
                      'text': f'Отдельно видно {fmt_money(cash, "RUB")} ({share}% капитала).'})
    savings = market_totals.get('savings', Decimal(0))
    if locked or savings:
        pieces = []
        if locked:
            pieces.append(f'{fmt_money(locked, "RUB")} в заблокированных позициях')
        if savings:
            pieces.append(f'{fmt_money(savings, "RUB")} в долгосрочных сбережениях')
        facts.append({'title': 'Доступность средств',
                      'text': 'В общей оценке учтены ' + ' и '.join(pieces) + '.'})
    overlap = sorted(symbol for symbol, sources in repeated.items() if len(sources) > 1)
    if overlap:
        facts.append({'title': 'Криптоактивы на разных площадках',
                      'text': ', '.join(overlap) + ' встречаются на нескольких площадках. Их рыночный риск остаётся общим.'})
    unclassified = market_totals.get('unclassified', Decimal(0))
    if unclassified:
        facts.append({'title': 'Данные требуют детализации',
                      'text': f'{fmt_money(unclassified, "RUB")} без надёжной разбивки по рынку.'})
    return facts
