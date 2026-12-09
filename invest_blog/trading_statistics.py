"""Closed-trade daily results; entry and exit fees are recognized on close day."""
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
import json

def closed_trade_report(db):
    pending, days, recent = {}, {}, []
    tz = ZoneInfo('Europe/Moscow')
    for row in db.execute('SELECT uid,action,at,payload,ticker FROM lab_trades ORDER BY id'):
        uid, action, at, payload, ticker = row
        detail = json.loads(payload)
        if action in ('open_long', 'open_short'):
            pending[uid] = (action, detail)
            continue
        if action != 'close':
            continue
        opened, entry = pending.pop(uid, (None, {}))
        entry_fee = detail.get('entry_fee')
        if entry_fee is None:
            entry_fee = entry.get('fee')
        pnl = Decimal(detail['pnl_before_exit_fee']) - Decimal(detail['fee']) - Decimal(entry_fee) if entry_fee is not None else None
        timestamp = datetime.fromisoformat(at.replace('Z', '+00:00'))
        day_key = timestamp.astimezone(tz).date().isoformat()
        day = days.setdefault(day_key, {'date':day_key,'net_pnl':Decimal(0),'closed':0,'wins':0,'losses':0,'flat':0,'unmatched':0})
        day['closed'] += 1
        if pnl is None:
            day['unmatched'] += 1
        else:
            day['net_pnl'] += pnl
            day['wins' if pnl > 0 else 'losses' if pnl < 0 else 'flat'] += 1
        recent.append((timestamp, {'symbol':ticker,'side':detail.get('side') or (opened.removeprefix('open_') if opened else None),
                                  'net_pnl':str(pnl) if pnl is not None else None,
                                  'margin':detail.get('entry_margin') or entry.get('entry_margin'),
                                  'closed_at':at,'reason':detail.get('reason') or 'закрытие',
                                  'observed_peak_r':detail.get('observed_peak_r')}))
        recent.sort(key=lambda item:item[0], reverse=True)
        del recent[3:]
    daily = [{**day, 'net_pnl':None if day['unmatched'] else format(day['net_pnl'].quantize(Decimal('.01')), 'f')}
             for _,day in sorted(days.items())]
    stats = {'wins':sum(day['wins'] for day in daily), 'total':sum(day['closed'] for day in daily),
             'unmatched':sum(day['unmatched'] for day in daily)}
    return daily, stats, [trade for _,trade in recent]


def daily_results(db):
    return closed_trade_report(db)[0]
