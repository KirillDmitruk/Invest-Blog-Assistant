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


def walt_summary(state, changes=()):
    unit = '$'
    events = []
    for e in changes:
        if e['kind']=='open':
            p=next((p for p in state['positions'].values() if p['symbol']==e['symbol'] and p['side']==e['side']),None)
            if p:
                events.append(f'🟦 Открыта · {p["symbol"]} · {side(p["side"])} {p["leverage"]}×\n'
                              f'Маржа {amount(p["margin"])} {unit} · вход {price(p["entry"])}\n'
                              f'Стоп {price(p["stop"])} · тейк {price(p["take"])}')
    stats = walt_closed_stats(state)
    wins, total = stats['wins'], stats['total']
    rate = amount(Decimal(wins) * 100 / total) + '%' if total else '—'
    equity, initial = state['equity'], state['initial_balance']
    change = number(equity) - number(initial)
    lines = ['🧪 Walt · ДЕМО', stamp(state.get('last_cycle')), '',
             f'💼 Стоимость: {amount(equity)} $', f'📊 От старта: {result(change, initial, unit)}',
             f'🎯 Прибыльные сделки: {rate} ({wins} из {total})']
    for event in events:
        lines.extend(('', event))
    lines.extend(('', 'Последние закрытые сделки'))
    recent = sorted(reversed(state['closed']), key=lambda p: p['closed_at'], reverse=True)[:3]
    reasons = {'stop':'стоп','stop_quote':'стоп','take':'тейк','take_quote':'тейк',
               'liquidation_model':'ликвидация в модели'}
    for p in recent:
        net = number(p.get('net_pnl')) or Decimal(0)
        icon = '🟢' if net > 0 else '🔴' if net < 0 else '⚪'
        reason = reasons.get(p['reason'], p['reason'])
        lines.append(f'{icon} {p["symbol"]} · {side(p["side"])} · {result(p.get("net_pnl"), p.get("margin"), unit)}')
        lines.append(f'   {stamp(p["closed_at"])} · {reason}')
    if not recent:
        lines.append('Закрытых сделок пока нет.')
    warnings = list(state.get('warnings', []))
    if state.get('paused'):
        warnings.insert(0, 'Новые входы приостановлены: '+state.get('reason', ''))
    if warnings:
        lines.extend(('', '⚠️ ' + ' · '.join(str(w)[:200] for w in warnings[:2])))
    lines.extend(('', 'Демо. Итог счёта включает открытый PnL.',
                  'Итог закрытий — после комиссий и фандинга. % сделки — к марже.'))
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
    for trade in sorted(changes,key=lambda trade:trade['id']):
        if trade['action'] not in ('open_long','open_short'):
            continue
        d = trade['detail']
        p = state['positions'].get(trade['uid'],{})
        direction = d.get('side') or trade['action'].removeprefix('open_')
        lines.extend(('', f'🟦 Открыта · {trade["ticker"]} · {side(direction)} · {d["contracts"]} контр.',
                      f'ГО {amount(d.get("entry_margin"))} ₽ · вход {price(d["price"])}',
                      f'Стоп {price(p.get("stop"))} · тейк {price(p.get("target"))}'))
    lines.extend(('', 'Последние закрытые сделки'))
    for trade in after['recent_closed']:
        pnl = number(trade['net_pnl'])
        icon = '🟢' if pnl is not None and pnl > 0 else '🔴' if pnl is not None and pnl < 0 else '⚪'
        direction = side(trade['side']) if trade['side'] in ('long','short') else 'направление неизвестно'
        lines.extend((f'{icon} {trade["symbol"]} · {direction} · {result(pnl, trade["margin"], "₽")}',
                      f'   {stamp(trade["closed_at"])} · {str(trade["reason"])[:160]}'))
    if not after['recent_closed']:
        lines.append('Закрытых сделок пока нет.')
    if state.get('auto_pause_reason'):
        lines.extend(('', '⚠️ ' + state['auto_pause_reason']))
    lines.extend(('', 'Демо. Итог счёта включает открытый PnL.',
                  'Итог закрытий — после комиссий. % сделки — к ГО на входе.'))
    return '\n'.join(lines)
