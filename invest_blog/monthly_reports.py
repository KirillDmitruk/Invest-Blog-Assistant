"""Dated, compact snapshots for monthly reports across all accounts."""
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, DecimalException
import json
import re

from .model import Draft, fmt_money
from .posts import previous_month
from .report_templates import percent, progress_line

CLASSES = ('shares', 'bonds', 'gold', 'crypto', 'cash', 'other')
MONTHS = ('январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь')
MONTHS_GENITIVE = ('января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря')


def prepare(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS portfolio_report_preferences (
            id INTEGER PRIMARY KEY CHECK(id=1), baseline_rub TEXT, baseline_period TEXT,
            pulse_followers INTEGER, blog_started INTEGER, observed_on TEXT
        );
        INSERT OR IGNORE INTO portfolio_report_preferences(id) VALUES(1);
        CREATE TABLE IF NOT EXISTS full_portfolio_months (
            month TEXT PRIMARY KEY, captured_at TEXT NOT NULL, payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS full_portfolio_days (
            day TEXT PRIMARY KEY, captured_at TEXT NOT NULL, capital_rub TEXT NOT NULL
        );
    ''')


def preferences(db):
    return dict(db.execute('SELECT * FROM portfolio_report_preferences WHERE id=1').fetchone())


def portfolio_weights(summary):
    """Separate the investor's T-Invest targets from the all-platform allocation."""
    weights = defaultdict(Decimal)
    broker = defaultdict(Decimal)
    for row in summary['allocation']:
        if row['value_rub'] is None:
            continue
        amount = Decimal(row['value_rub'])
        asset_class = row.get('asset_class')
        if row['source'] == 'tinvest' and asset_class in ('shares','bonds','gold'):
            broker[asset_class] += amount
        if asset_class == 'shares' or row['market'] == 'international':
            weights['shares'] += amount
        elif asset_class == 'bonds':
            weights['bonds'] += amount
        elif row['market'] in ('gold','crypto','cash'):
            weights[row['market']] += amount
    total = summary['combined']['total_rub']
    if total is not None:
        weights['other'] = Decimal(total) - sum(weights.values())
    broker_total = summary['broker']['total_rub'] if not summary['broker']['manual_date'] else None
    return weights, broker, broker_total


def share(value, total):
    return format(Decimal(value) / Decimal(total) * 100, '.2f') if total and Decimal(total) > 0 else None


def observe(db, summary, stamp):
    if not summary['combined']['complete']:
        return
    total = summary['combined']['total_rub']
    as_of = stamp.date().isoformat()
    captured_at = stamp.astimezone(timezone.utc).isoformat()
    config = preferences(db)
    weights, broker, broker_total = portfolio_weights(summary)
    goal_types = ('total_capital', 'pulse_followers', 'broker_shares', 'broker_bonds', 'broker_gold')
    targets = {}
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='financial_goals'").fetchone():
        for row in db.execute('SELECT kind,target FROM financial_goals ORDER BY id'):
            if row['kind'] in goal_types:
                targets[row['kind']] = row['target']
    point = {
        'as_of': as_of, 'capital_rub': total,
        'allocation': {key: share(weights[key], total) for key in CLASSES},
        'broker': {key: share(broker[key], broker_total) for key in ('shares','bonds','gold')},
        'targets': targets, 'baseline_rub': config['baseline_rub'],
        'baseline_period': config['baseline_period'], 'pulse_followers': config['pulse_followers'],
        'blog_started': None if config['blog_started'] is None else bool(config['blog_started']),
        'observed_on': config['observed_on'],
    }
    db.execute('''INSERT INTO full_portfolio_months(month,captured_at,payload) VALUES(?,?,?)
        ON CONFLICT(month) DO UPDATE SET captured_at=excluded.captured_at,payload=excluded.payload
        WHERE excluded.captured_at >= full_portfolio_months.captured_at''',
        (as_of[:7], captured_at, json.dumps(point,ensure_ascii=False)))
    db.execute('''INSERT INTO full_portfolio_days(day,captured_at,capital_rub) VALUES(?,?,?)
        ON CONFLICT(day) DO UPDATE SET captured_at=excluded.captured_at,capital_rub=excluded.capital_rub
        WHERE excluded.captured_at >= full_portfolio_days.captured_at''', (as_of, captured_at, total))


def recent_points(db):
    return {row['month']:json.loads(row['payload']) for row in db.execute(
        'SELECT month,payload FROM full_portfolio_months ORDER BY month DESC LIMIT 4')}


def _rub(value):
    return fmt_money(Decimal(value), 'RUB')


def render_month(month, points):
    point = points.get(month)
    if not point or not re.fullmatch(r'\d{4}-\d{2}', month):
        raise ValueError('Нет сводного снимка за этот месяц. Открой «Все активы» и проверь оценки.')
    as_of = date.fromisoformat(point['as_of'])
    if as_of.strftime('%Y-%m') != month:
        raise ValueError('Дата снимка не относится к месяцу отчёта.')
    capital = Decimal(point['capital_rub'])
    if not capital.is_finite() or capital < 0:
        raise ValueError('Некорректная стоимость портфеля.')
    previous_period = previous_month(as_of)[0].strftime('%Y-%m')
    previous = points.get(previous_period)
    base = Decimal(previous['capital_rub']) if previous else Decimal(point['baseline_rub'] or 0)
    month_name = MONTHS[as_of.month-1].capitalize()
    lines = [f'📅 Итоги месяца · {month_name} {as_of.year}', '']
    targets = point['targets']
    target_capital = Decimal(targets.get('total_capital','0'))
    if target_capital > 0:
        lines.append(progress_line('Весь капитал',capital,target_capital,_rub,current_label=f'на {as_of:%d.%m}'))
        if target_capital > capital:
            lines.append('До цели · '+_rub(target_capital-capital))
    else:
        lines.append(f'💼 Весь портфель на {as_of:%d.%m} · {_rub(capital)}')
    if base > 0:
        change = capital - base
        sign = '+' if change > 0 else ''
        label = 'С прошлого снимка' if previous else 'От исходной оценки'
        if not previous and point['baseline_period']:
            start = date.fromisoformat(point['baseline_period']+'-01')
            label = 'С начала '+MONTHS_GENITIVE[start.month-1]
        lines += [f'📈 {label} · {sign}{_rub(change)} ({sign}{percent(share(change,base))}) с учётом пополнений.']
    if point.get('external_flow_rub') is not None:
        flow = Decimal(point['external_flow_rub'])
        sign = '+' if flow > 0 else ''
        lines.append(f'↔️ Внешние пополнения за вычетом выводов по {as_of:%d.%m} · {sign}{_rub(flow)}')
    allocation = point['allocation']
    group_names = ('акции и акционные фонды','облигации','золото','крипта','деньги','прочее')
    mix = [name+' '+percent(allocation[key]) for key,name in zip(CLASSES,group_names) if allocation[key] is not None]
    if mix:
        lines += ['', '🧭 Весь портфель · '+', '.join(mix)+'.']
    broker = point['broker']
    if all(value is not None for value in broker.values()) and all('broker_'+key in targets for key in broker):
        mix = [name+' '+percent(broker[key])+' из целевых '+percent(targets['broker_'+key])
               for key,name in [('shares','акции'),('bonds','облигации'),('gold','золото')]]
        lines += ['Т‑Инвестиции отдельно · '+', '.join(mix)+'.']
    followers = point['pulse_followers']
    if point['blog_started'] or followers is not None:
        lines.append('')
        if point['blog_started']:
            lines.append('✅ Блог об инвестициях запущен.')
        if followers is not None:
            target = Decimal(targets.get('pulse_followers','0'))
            stamp = date.fromisoformat(point['observed_on']).strftime('%d.%m') if point['observed_on'] else None
            if target > 0:
                lines.append(progress_line('Подписчики в Пульсе',Decimal(followers),target,lambda value:f'{value:f}',
                                           current_label=f'на {stamp}' if stamp else 'сейчас'))
            else:
                lines.append(f'✍️ Пульс · {followers} подписчиков'+(f' на {stamp}' if stamp else ''))
    if target_capital > capital:
        lines += ['', '♻️ Пополняю портфель, реинвестирую выплаты и сверяю доли раз в квартал.']
    return Draft('monthly',month,'\n'.join(lines))


def load_draft(day, points):
    month = previous_month(day)[0].strftime('%Y-%m')
    try:
        return render_month(month, points)
    except (KeyError, TypeError, DecimalException):
        raise ValueError('Сводный снимок для месячного отчёта неполный.') from None
