"""Compact Telegram summaries built exclusively from persisted virtual ledgers."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation

MSK = timezone(timedelta(hours=3))

def number(value):
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except (InvalidOperation, TypeError, ValueError):
        return None

def amount(value, signed=False):
    value = number(value)
    if value is None:
        return 'нет данных'
    return format(value, '+,.2f' if signed else ',.2f').replace(',', '\u202f').replace('.', ',')

def price(value):
    value = number(value)
    if value is None:
        return '—'
    return format(value, '.6f').rstrip('0').rstrip('.').replace('.', ',')

def result(value, basis, unit):
    value, basis = number(value), number(basis)
    if value is None:
        return 'результат не подтверждён'
    pct = amount(value / basis * 100, True) + '%' if basis is not None and basis > 0 else '% нет данных'
    return f'{amount(value, True)} {unit} ({pct})'

def stamp(value):
    try:
        dt = datetime.fromtimestamp(float(value), timezone.utc) if number(value) is not None else datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt.astimezone(MSK).strftime('%d.%m · %H:%M МСК')
    except (ValueError, TypeError, OSError, OverflowError):
        return 'время снимка не подтверждено'

def side(value):
    return '↗ Лонг' if value == 'long' else '↘ Шорт'

def walt_closed_stats(state):
    if state.get('closed_stats') is not None:
        return state['closed_stats']
    trades = state.get('closed', [])
    return {'wins': sum((number(p.get('net_pnl')) or Decimal(0)) > 0 for p in trades),
            'total': len(trades)}


def open_positions_header(lines, positions):
    title = f'Открытые позиции · {len(positions)}' if positions else 'Открытых позиций нет.'
    lines.extend(('', '📂 ' + title))


def performance_line(trades, unit):
    results = [number(trade.get('net_pnl')) for trade in trades]
    if not results or any(pnl is None for pnl in results):
        return '📈 Эффективность · пока мало данных по закрытиям.'
    net = sum(results)
    return f'📈 Последние {len(results)} · чистый результат {amount(net, True)} {unit}'


def walt_summary(state, changes=()):
    unit = '$'
    positions = state['positions']
    opened = {(e['symbol'], e['side']) for e in changes if e['kind'] == 'open'}
    stats = walt_closed_stats(state)
    wins, total = stats['wins'], stats['total']
    rate = amount(Decimal(wins) * 100 / total) + '%' if total else '—'
    equity, initial = state['equity'], state['initial_balance']
    change = number(equity) - number(initial)
    lines = ['🧪 Walt · ДЕМО', stamp(state.get('last_cycle')), '',
             f'💼 Стоимость: {amount(equity)} $', f'📊 От старта: {result(change, initial, unit)}',
             f'🎯 Прибыльные сделки: {rate} ({wins} из {total})']
    open_positions_header(lines, positions)
    for p in positions.values():
        direction = 1 if p['side'] == 'long' else -1
        gross = (number(p['mark']) - number(p['entry'])) * number(p['quantity']) * direction
        pnl = gross - number(p['entry_fee']) - number(p['funding_paid'])
        is_new = (p['symbol'], p['side']) in opened
        prefix = '🟦 Открыта · ' if is_new else ''
        lines.extend((f'{prefix}{p["symbol"]} · {side(p["side"])} · {p["leverage"]}×',
                      f'   {result(pnl, p["margin"], unit)} · маржа {amount(p["margin"])} {unit}'))
        if is_new:
            lines.append(f'   Вход {price(p["entry"])} · Стоп {price(p["stop"])} · тейк {price(p["take"])}')
    lines.extend(('', 'Последние закрытые сделки'))
    recent = sorted(reversed(state['closed']), key=lambda p: p['closed_at'], reverse=True)[:3]
    reasons = {'stop':'стоп','stop_quote':'стоп','take':'тейк','take_quote':'тейк',
               'liquidation_model':'ликвидация в модели'}
    for p in recent:
        net = number(p.get('net_pnl')) or Decimal(0)
        icon = '🟢' if net > 0 else '🔴' if net < 0 else '⚪'
        reason = reasons.get(p['reason'], p['reason'])
        lines.append(f'{icon} {p["symbol"]} · {side(p["side"])} · {result(p.get("net_pnl"), p.get("margin"), unit)}')
        peak = number(p.get('observed_peak_r'))
        excursion = f' · пик до закрытия {amount(peak)}R' if peak is not None else ''
        lines.append(f'   {stamp(p["closed_at"])} · {reason}{excursion}')
    if not recent:
        lines.append('Закрытых сделок пока нет.')
    status = 'новые входы на паузе' if state.get('paused') else 'наблюдение за рынком'
    lines.extend(('', performance_line(recent, unit), f'⚙️ Сейчас · {status}',
                  '🔧 Обновление · фильтр входов BTC и замер пика прибыли до выхода.'))
    return '\n'.join(lines)


def futures_summary(after, changes=()):
    state = after['state']
    equity, initial = after['account']['equity'], state['budget']
    stats = after['closed_stats']
    wins, total = stats['wins'], stats['total']
    rate = amount(Decimal(wins) * 100 / total) + '%' if total else '—'
    lines = ['🧪 Т‑Инвестиции · ДЕМО', stamp(state.get('last_cycle')), '',
             f'💼 Стоимость: {amount(equity)} ₽',
             f'📊 От старта: {result(number(equity)-number(initial), initial, "₽")}',
             f'🎯 Прибыльные сделки: {rate} ({wins} из {total})']
    if stats['unmatched']:
        lines.append(f'Результат не подтверждён: {stats["unmatched"]} закрытий.')
    positions = state['positions']
    opened = {trade['uid'] for trade in changes if trade['action'] in ('open_long', 'open_short')}
    open_positions_header(lines, positions)
    for uid, p in positions.items():
        gross, fee = number(p.get('accrued_pnl')), number(p.get('entry_fee'))
        pnl = gross - fee if gross is not None and fee is not None else None
        prefix = '🟦 Открыта · ' if uid in opened else ''
        lines.extend((f'{prefix}{p["ticker"]} · {side(p["side"])} · {p["contracts"]} контр.',
                      f'   {result(pnl, p["reserved_margin"], "₽")} · ГО {amount(p["reserved_margin"])} ₽'))
        if uid in opened:
            lines.append(f'   Вход {price(p["entry"])} · Стоп {price(p["stop"])} · тейк {price(p["target"])}')
    lines.extend(('', 'Последние закрытые сделки'))
    for trade in after['recent_closed']:
        pnl = number(trade['net_pnl'])
        icon = '🟢' if pnl is not None and pnl > 0 else '🔴' if pnl is not None and pnl < 0 else '⚪'
        direction = side(trade['side']) if trade['side'] in ('long','short') else 'направление неизвестно'
        peak = number(trade.get('observed_peak_r'))
        excursion = f' · пик до закрытия {amount(peak)}R' if peak is not None else ''
        lines.extend((f'{icon} {trade["symbol"]} · {direction} · {result(pnl, trade["margin"], "₽")}',
                      f'   {stamp(trade["closed_at"])} · {str(trade["reason"])[:160]}{excursion}'))
    if not after['recent_closed']:
        lines.append('Закрытых сделок пока нет.')
    status = 'новые входы на паузе' if state.get('auto_pause_reason') or state.get('enabled') is False else 'наблюдение за рынком'
    lines.extend(('', performance_line(after['recent_closed'], '₽'), f'⚙️ Сейчас · {status}',
                  '🔧 Обновление · ротация фьючерсов и замер пика прибыли до выхода.'))
    return '\n'.join(lines)
