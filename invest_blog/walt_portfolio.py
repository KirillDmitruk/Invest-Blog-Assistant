"""Consolidated valuation with manual holdings and saved broker balances."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
import json
from pathlib import Path
import re
import sqlite3
from zoneinfo import ZoneInfo

from .capital_live import PRICE_FRESHNESS, REFERENCE_SYMBOLS, WALT_PURCHASE_SYMBOLS, XSTOCK_IDS, gold_position_rub, is_gold_etf
from .capital_review import MARKETS, manual_market, market_symbol, review_balance
from . import monthly_reports

KINDS = {'crypto': 'Криптовалюта', 'stablecoin': 'Стейблкоины',
         'tokenized_stock': 'Токенизированные акции', 'tokenized_etf': 'Токенизированные фонды',
         'other': 'Другие активы Walt'}

def special_broker_accounts():
    import os

    categories = {
        'TINVEST_RESERVE_ACCOUNT_ID': ('reserve', 'Резерв · денежный рынок'),
        'TINVEST_CREDIT_ACCOUNT_ID': ('credit', 'Кредитные средства'),
        'TINVEST_FOREIGN_RESERVE_ACCOUNT_ID': ('foreign_reserve', 'Резерв для Walt'),
    }
    return {account: category for variable, category in categories.items()
            if (account := os.getenv(variable, '').strip())}


MANUAL_SOURCES = {
    'sber': 'Сбер', 'tinvest': 'Т-Инвестиции · ручная оценка',
    'walt_crypto': 'Walt · криптовалюта', 'walt_other': 'Walt · акции и фонды',
    'binance': 'Binance', 'bybit': 'Bybit', 'cifra': 'Cifra', 'deposit': 'Вклад', 'cash': 'Наличные', 'other': 'Другая площадка',
}
WALT_TOTALS = {'walt_crypto', 'walt_other'}
MANUAL_FIELDS = ('source', 'name', 'currency', 'value', 'valued_on',
                 'pnl_amount', 'pnl_pct', 'locked', 'quote_symbol', 'anchor_price_usd', 'quantity')
WALT_CASH_SIGNS = {'deposit': 1, 'withdrawal': -1, 'purchase': -1, 'sale': 1}


def now():
    return datetime.now(ZoneInfo('Europe/Moscow'))


def amount(value):
    if value is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 80
        return format(value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP), 'f')


class Conflict(ValueError):
    pass


class WaltPortfolio:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS walt_positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL,
                    name TEXT NOT NULL, kind TEXT NOT NULL, quantity TEXT NOT NULL,
                    unit_price_usd TEXT, cost_usd TEXT, valued_on TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 1,
                    deleted INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS walt_active_symbol
                    ON walt_positions(lower(symbol)) WHERE deleted=0;
                CREATE TABLE IF NOT EXISTS asset_fx (
                    id INTEGER PRIMARY KEY CHECK(id=1), usd_rub TEXT,
                    as_of TEXT, source TEXT, revision INTEGER NOT NULL DEFAULT 0
                );
                INSERT OR IGNORE INTO asset_fx(id) VALUES(1);
                CREATE TABLE IF NOT EXISTS asset_valuation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, captured_at TEXT NOT NULL,
                    event TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS manual_valuations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL, name TEXT NOT NULL, currency TEXT NOT NULL,
                    value TEXT NOT NULL, valued_on TEXT NOT NULL,
                    pnl_amount TEXT, pnl_pct TEXT, locked INTEGER NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );
                CREATE UNIQUE INDEX IF NOT EXISTS manual_valuations_name
                    ON manual_valuations(source, lower(name));
                CREATE UNIQUE INDEX IF NOT EXISTS manual_broker_total
                    ON manual_valuations(source) WHERE source='tinvest';
                DROP INDEX IF EXISTS manual_valuations_totals;
                CREATE TABLE IF NOT EXISTS bybit_valuation (
                    id INTEGER PRIMARY KEY CHECK (id=1), captured_at TEXT NOT NULL,
                    total_usd TEXT NOT NULL, accounts_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS live_broker_valuation (
                    account_id TEXT PRIMARY KEY, captured_at TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS walt_market_quotes (
                    symbol TEXT PRIMARY KEY, price_usd TEXT NOT NULL, as_of TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS confirmed_monthly_flows (
                    month TEXT PRIMARY KEY, through_day TEXT NOT NULL, net_rub TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS manual_portfolio_operations (
                    source TEXT NOT NULL, reference TEXT NOT NULL, day TEXT NOT NULL,
                    kind TEXT NOT NULL, amount TEXT NOT NULL, currency TEXT NOT NULL,
                    detail TEXT NOT NULL, PRIMARY KEY(source, reference)
                );
                CREATE TABLE IF NOT EXISTS walt_cash_movements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL, cents INTEGER NOT NULL CHECK(cents>0), occurred_on TEXT NOT NULL,
                    note TEXT NOT NULL, reflected INTEGER NOT NULL, voided INTEGER NOT NULL DEFAULT 0
                );
            ''')
            manual_columns = {row['name'] for row in db.execute('PRAGMA table_info(manual_valuations)')}
            for column in ('quote_symbol', 'anchor_price_usd', 'quantity'):
                if column not in manual_columns:
                    db.execute(f'ALTER TABLE manual_valuations ADD COLUMN {column} TEXT')
            columns = {row['name'] for row in db.execute('PRAGMA table_info(walt_cash_movements)')}
            if 'purchase_symbol' not in columns:
                db.execute('ALTER TABLE walt_cash_movements ADD COLUMN purchase_symbol TEXT')
            monthly_reports.prepare(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, fields, position_id=None, revision=None, account_ids=()):
        fields = dict(fields)
        for key in ('quantity', 'unit_price_usd', 'cost_usd'):
            fields[key] = format(Decimal(str(fields[key])), 'f') if fields.get(key) is not None else None
        fields['valued_on'] = str(fields['valued_on'])
        values = tuple(fields[key] for key in ('symbol', 'name', 'kind', 'quantity',
                                               'unit_price_usd', 'cost_usd', 'valued_on', 'notes'))
        try:
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if position_id is None:
                    cursor = db.execute('''INSERT INTO walt_positions
                        (symbol,name,kind,quantity,unit_price_usd,cost_usd,valued_on,notes,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?)''', (*values, now().isoformat()))
                    position_id = cursor.lastrowid
                else:
                    result = db.execute('''UPDATE walt_positions SET symbol=?,name=?,kind=?,quantity=?,
                        unit_price_usd=?,cost_usd=?,valued_on=?,notes=?,updated_at=?,revision=revision+1
                        WHERE id=? AND revision=? AND deleted=0''', (*values, now().isoformat(), position_id, revision))
                    if result.rowcount != 1:
                        raise Conflict('Позиция изменена или удалена. Обнови список.')
                self._capture(db, 'position_saved', account_ids)
                return dict(db.execute('SELECT * FROM walt_positions WHERE id=?', (position_id,)).fetchone())
        except sqlite3.IntegrityError as exc:
            raise Conflict('Такой тикер уже есть в Walt. Отредактируй существующую позицию.') from exc

    def delete(self, position_id, revision, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            result = db.execute('UPDATE walt_positions SET deleted=1,revision=revision+1,updated_at=? '
                                'WHERE id=? AND revision=? AND deleted=0', (now().isoformat(), position_id, revision))
            if result.rowcount != 1:
                raise Conflict('Позиция изменена или удалена. Обнови список.')
            self._capture(db, 'position_removed', account_ids)

    def set_fx(self, rate, as_of, source, revision, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            result = db.execute('UPDATE asset_fx SET usd_rub=?,as_of=?,source=?,revision=revision+1 '
                                'WHERE id=1 AND revision=?', (format(Decimal(str(rate)), 'f'), str(as_of), source, revision))
            if result.rowcount != 1:
                raise Conflict('Курс уже изменён. Обнови страницу.')
            self._capture(db, 'fx_updated', account_ids)
            return dict(db.execute('SELECT * FROM asset_fx WHERE id=1').fetchone())

    def summary(self, account_ids=()):
        with self.connect() as db, localcontext() as ctx:
            ctx.prec = 80
            return self._summary(db, account_ids)

    def save_manual(self, fields, valuation_id=None, revision=None, account_ids=()):
        params = tuple(str(value) if isinstance(value, (Decimal, date)) else value
                       for value in (fields.get(key) for key in MANUAL_FIELDS))
        try:
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if valuation_id is None:
                    cursor = db.execute('''INSERT INTO manual_valuations
                        (source,name,currency,value,valued_on,pnl_amount,pnl_pct,locked,quote_symbol,anchor_price_usd,quantity)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)''', params)
                    valuation_id = cursor.lastrowid
                else:
                    updated = db.execute('''UPDATE manual_valuations
                        SET source=?,name=?,currency=?,value=?,valued_on=?,pnl_amount=?,pnl_pct=?,locked=?,
                            quote_symbol=?,anchor_price_usd=?,quantity=?,
                            revision=revision+1
                        WHERE id=? AND revision=?''', (*params, valuation_id, revision))
                    if updated.rowcount != 1:
                        raise Conflict('Оценка уже изменилась. Обнови список.')
                self._capture(db, 'manual_saved', account_ids)
                return dict(db.execute('SELECT * FROM manual_valuations WHERE id=?', (valuation_id,)).fetchone())
        except sqlite3.IntegrityError as exc:
            raise Conflict('Такая оценка уже есть. Измени существующую запись.') from exc

    def delete_manual(self, valuation_id, revision, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('DELETE FROM manual_valuations WHERE id=? AND revision=?',
                          (valuation_id, revision)).rowcount != 1:
                raise Conflict('Оценка уже изменена или удалена. Обнови список.')
            self._capture(db, 'manual_removed', account_ids)

    def save_bybit(self, snapshot, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            result = db.execute('''INSERT INTO bybit_valuation(id,captured_at,total_usd,accounts_json)
                VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET captured_at=excluded.captured_at,
                total_usd=excluded.total_usd,accounts_json=excluded.accounts_json
                WHERE excluded.captured_at > bybit_valuation.captured_at''',
                (snapshot['captured_at'], snapshot['total_usd'], json.dumps(snapshot['accounts'])))
            if result.rowcount:
                self._capture(db, 'bybit_refreshed', account_ids)

    def save_live_broker(self, accounts):
        with self.connect() as db:
            db.executemany('''INSERT INTO live_broker_valuation VALUES (?,?,?)
                ON CONFLICT(account_id) DO UPDATE SET captured_at=excluded.captured_at,payload=excluded.payload
                WHERE julianday(excluded.captured_at) > julianday(live_broker_valuation.captured_at)''',
                [(row['account_id'], row['captured_at'], json.dumps(row)) for row in accounts])

    def has_live_broker_on(self, account_ids, day, timezone):
        with self.connect() as db:
            rows = {r['account_id']: r['captured_at'] for r in db.execute(
                'SELECT account_id, captured_at FROM live_broker_valuation')}
        return all(account in rows and datetime.fromisoformat(rows[account]).astimezone(timezone).date() == day
                   for account in account_ids)

    def walt_quote_symbols(self):
        with self.connect() as db:
            return tuple(row['quote_symbol'] for row in db.execute('''SELECT DISTINCT quote_symbol
                FROM manual_valuations WHERE quote_symbol IS NOT NULL
                AND (anchor_price_usd IS NOT NULL OR quantity IS NOT NULL)'''))

    def save_walt_quotes(self, quotes):
        with self.connect() as db:
            db.executemany('''INSERT INTO walt_market_quotes VALUES (?,?,?)
                ON CONFLICT(symbol) DO UPDATE SET price_usd=excluded.price_usd,as_of=excluded.as_of
                WHERE excluded.as_of >= walt_market_quotes.as_of''',
                [(symbol, quote['price_usd'], quote['as_of']) for symbol, quote in quotes.items()])

    def add_walt_cash_movement(self, fields, account_ids=(), quote=None):
        if fields['kind'] == 'balance' and fields['reflected']:
            raise Conflict('Запись остатка должна обновлять свободные USDT.')
        symbol = fields.get('purchase_symbol')
        cents = int(fields['amount_usdt'] * 100)
        request_id = str(fields['request_id'])
        values = (fields['kind'], cents, fields['occurred_on'].isoformat(), fields['note'], int(fields['reflected']))
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT * FROM walt_cash_movements WHERE request_id=?', (request_id,)).fetchone()
            if existing:
                before = tuple(existing[key] for key in ('kind','cents','occurred_on','note','reflected'))
                if existing['voided'] or before != values or existing['purchase_symbol'] != symbol:
                    raise Conflict('Эта запись уже обработана. Обнови форму.')
                return existing['id']
            result = db.execute('''INSERT INTO walt_cash_movements
                (request_id,kind,cents,occurred_on,note,reflected,purchase_symbol) VALUES (?,?,?,?,?,?,?)''',
                (request_id, *values, symbol))
            self._walt_cash(db)
            if symbol:
                self._apply_asset_purchase(db, symbol, fields['amount_usdt'], fields['occurred_on'], quote)
            self._capture(db, 'walt_cash_recorded', account_ids)
            return result.lastrowid

    def _apply_asset_purchase(self, db, symbol, spent, day, quote):
        cached = db.execute('SELECT * FROM walt_market_quotes WHERE symbol=?', (symbol,)).fetchone()
        quote = quote or cached
        if not quote or abs(now() - datetime.fromisoformat(quote['as_of'])) > PRICE_FRESHNESS:
            raise Conflict('Свежая котировка недоступна. Покупка не записана.')
        db.execute("""INSERT INTO walt_market_quotes (symbol,price_usd,as_of) VALUES (?,?,?)
                      ON CONFLICT(symbol) DO UPDATE SET price_usd=excluded.price_usd, as_of=excluded.as_of
                      WHERE excluded.as_of >= walt_market_quotes.as_of""",
                   (symbol, quote['price_usd'], quote['as_of']))
        price = Decimal(quote['price_usd'])
        added = spent / price
        source = 'walt_other' if symbol in XSTOCK_IDS else 'walt_crypto'
        position = db.execute('SELECT * FROM walt_positions WHERE lower(symbol)=lower(?) AND deleted=0',
                              (symbol,)).fetchone()
        rows = db.execute("""SELECT * FROM manual_valuations WHERE source=?
                             AND (quote_symbol=? OR lower(name)=lower(?))""", (source, symbol, symbol)).fetchall()
        if len(rows) + bool(position) > 1:
            raise Conflict('У этого актива несколько записей Walt. Объедини их перед покупкой.')
        if position:
            cost = Decimal(position['cost_usd']) + spent if position['cost_usd'] else None
            db.execute("""UPDATE walt_positions SET quantity=?, unit_price_usd=?, cost_usd=?,
                          valued_on=?, updated_at=?, revision=revision+1 WHERE id=?""",
                       (str(Decimal(position['quantity']) + added), str(price), str(cost) if cost is not None else None,
                        day.isoformat(), now().isoformat(), position['id']))
        elif rows:
            row = rows[0]
            if row['currency'] != 'USD' or row['locked']:
                raise Conflict('Для покупки нужна незаблокированная позиция с оценкой в USD.')
            original = Decimal(row['value'])
            if row['quantity']:
                quantity = Decimal(row['quantity'])
            elif row['anchor_price_usd']:
                quantity = original / Decimal(row['anchor_price_usd'])
            elif original == 0:
                quantity = Decimal(0)
            else:
                raise Conflict('У существующей позиции нет количества или цены для оценки.')
            value = (quantity + added) * price
            cost = cost_basis(row, original)
            pnl = value - cost - spent if cost is not None else None
            db.execute("""UPDATE manual_valuations SET value=?, valued_on=?, pnl_amount=?, pnl_pct=NULL,
                          quote_symbol=?, anchor_price_usd=?, quantity=?, revision=revision+1 WHERE id=?""",
                       (str(value), day.isoformat(), str(pnl) if pnl is not None else None,
                        symbol, str(price), str(quantity + added), row['id']))
        else:
            db.execute("""INSERT INTO manual_valuations
                          (source,name,currency,value,valued_on,locked,quote_symbol,anchor_price_usd,quantity,pnl_amount)
                          VALUES (?,?,'USD',?,?,0,?,?,?,'0')""",
                       (source, symbol, str(spent), day.isoformat(), symbol, str(price), str(added)))

    def undo_walt_cash_movement(self, movement_id, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            purchase = db.execute('SELECT purchase_symbol FROM walt_cash_movements WHERE id=? AND voided=0',
                                  (movement_id,)).fetchone()
            if purchase and purchase['purchase_symbol']:
                raise Conflict('Покупка изменила и остаток, и позицию. Исправь обе записи в портфеле.')
            result = db.execute('UPDATE walt_cash_movements SET voided=1 WHERE id=? AND voided=0', (movement_id,))
            if not result.rowcount:
                return
            self._walt_cash(db)
            self._capture(db, 'walt_cash_undone', account_ids)

    def _walt_cash(self, db):
        rows = db.execute('SELECT * FROM walt_cash_movements WHERE voided=0 ORDER BY occurred_on,id').fetchall()
        balance = 0
        deposits = 0
        withdrawals = 0
        recent = []
        for i, row in enumerate(rows):
            kind = row['kind']
            if kind == 'balance':
                balance = row['cents']
            elif not row['reflected']:
                balance += WALT_CASH_SIGNS[kind] * row['cents']
            if balance < 0:
                raise Conflict('На эту дату свободного остатка из журнала недостаточно.')
            if kind == 'deposit':
                deposits += row['cents']
            elif kind == 'withdrawal':
                withdrawals += row['cents']
            if i >= len(rows) - 30:
                recent.append({'id': row['id'], 'kind': kind, 'amount_usdt': amount(Decimal(row['cents'])/100),
                               'occurred_on': row['occurred_on'], 'note': row['note'], 'purchase_symbol': row['purchase_symbol'], 'reflected': bool(row['reflected'])})
        return {'has_records': bool(rows), 'balance_usdt': amount(Decimal(balance)/100),
                'deposits_usdt': amount(Decimal(deposits)/100), 'withdrawals_usdt': amount(Decimal(withdrawals)/100),
                'movements': recent[::-1], 'last_on': rows[-1]['occurred_on'] if rows else None}

    def _broker_rows(self, db, account_ids):
        ids = tuple(account_ids)
        where = 'WHERE s.account_id IN (' + ','.join('?' for _ in ids) + ')' if ids else ''
        rows = {}
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='portfolio_snapshots'").fetchone():
            rows = {r['account_id']: dict(r, source='snapshot') for r in db.execute('''SELECT s.*
                FROM portfolio_snapshots s JOIN
                (SELECT account_id,MAX(day) day FROM portfolio_snapshots GROUP BY account_id) latest
                ON s.account_id=latest.account_id AND s.day=latest.day ''' + where, ids)}
        for item in db.execute('SELECT payload FROM live_broker_valuation AS s ' + where, ids):
            row = json.loads(item['payload'])
            previous = rows.get(row['account_id'])
            if previous is None or datetime.fromisoformat(row['captured_at']) >= datetime.fromisoformat(previous['captured_at']):
                rows[row['account_id']] = dict(row, source='api')
        for row in rows.values():
            if row['source'] == 'snapshot':
                positions = db.execute('''SELECT kind,ticker,instrument_id,quantity,price,currency
                    FROM position_snapshots WHERE account_id=? AND day=? AND lower(kind) IN ('etf','instrument_type_etf')''',
                    (row['account_id'], row['day'])).fetchall()
                row['gold_rub'] = str(sum((gold_position_rub(p['quantity'],p['price'],p['currency'])
                    for p in positions if is_gold_etf(p['kind'],ticker=p['ticker'],instrument_id=p['instrument_id'])), Decimal(0)))
        return [rows[key] for key in sorted(rows)]

    def _summary(self, db, account_ids):
        current = now()
        walt_cash = self._walt_cash(db)
        cash_usdt = Decimal(walt_cash['balance_usdt'])
        positions = [dict(r) for r in db.execute('SELECT * FROM walt_positions WHERE deleted=0 ORDER BY kind,symbol')]
        manual = [dict(r) for r in db.execute('SELECT * FROM manual_valuations ORDER BY id')]
        quotes = {row['symbol']: dict(row) for row in db.execute('SELECT * FROM walt_market_quotes')}
        estimates = {r['source']: r for r in manual}
        walt_totals = WALT_TOTALS & estimates.keys()
        manual_assets = {group: set() for group in WALT_TOTALS}
        aggregate_groups = set()
        for row in manual:
            group = row['source']
            if group not in manual_assets:
                continue
            symbol = row['quote_symbol'] or row['name'].partition(' · ')[0].strip().upper()
            if row['quote_symbol'] or symbol in REFERENCE_SYMBOLS[group] or symbol in ('USDT','USDC','USD','DAI'):
                manual_assets[group].add(symbol)
            else:
                aggregate_groups.add(group)
        bybit_detailed = any(row['source'] == 'bybit' and row['quote_symbol'] for row in manual)
        bybit_row = None if bybit_detailed else db.execute('SELECT * FROM bybit_valuation WHERE id=1').fetchone()
        bybit = {'captured_at': bybit_row['captured_at'],
                 'total_usd': amount(Decimal(bybit_row['total_usd'])),
                 'accounts': json.loads(bybit_row['accounts_json'])} if bybit_row else None
        fx = dict(db.execute('SELECT * FROM asset_fx WHERE id=1').fetchone())
        rate = Decimal(fx['usd_rub']) if fx['usd_rub'] else None
        classes = {}
        walt_known = Decimal(0)
        missing = []
        included_positions = []
        for p in positions:
            value = Decimal(p['quantity']) * Decimal(p['unit_price_usd']) if p['unit_price_usd'] is not None else None
            p['value_usd'] = amount(value)
            p['price_source'] = 'manual_walt'
            quote = quotes.get(p['symbol'].upper()) if p['kind'] in ('crypto', 'tokenized_stock', 'tokenized_etf') else None
            if quote and datetime.fromisoformat(quote['as_of']).astimezone(current.tzinfo).date().isoformat() >= p['valued_on']:
                value = Decimal(p['quantity']) * Decimal(quote['price_usd'])
                p['value_usd'] = amount(value)
                p['price_source'] = 'market_quote'
            group = 'walt_crypto' if p['kind'] in ('crypto', 'stablecoin') else 'walt_other'
            p['included'] = group not in aggregate_groups and p['symbol'].strip().upper() not in manual_assets[group]
            if not p['included']:
                continue
            included_positions.append(p)
            if value is None:
                missing.append(p['symbol'])
            else:
                walt_known += value
                market = 'gold' if p['symbol'].upper() == 'XAUT' else (
                    'cash' if p['kind'] == 'stablecoin' else
                    'international' if p['kind'] in ('tokenized_stock', 'tokenized_etf') else
                    'crypto' if p['kind'] == 'crypto' else 'unclassified')
                key = (p['kind'], market)
                classes[key] = classes.get(key, Decimal(0)) + value
        special = special_broker_accounts()
        ordinary_ids = tuple(account for account in account_ids if account not in special)
        all_broker = self._broker_rows(db, (*ordinary_ids, *special))
        broker = [row for row in all_broker if row['account_id'] not in special]
        special_rows = {row['account_id']: row for row in all_broker if row['account_id'] in special}
        special_accounts = [
            {'category': category, 'label': label, 'value_rub': special_rows.get(account, {}).get('total_rub')}
            for account, (category, label) in special.items()
        ]
        owned_reserves = [row for row in special_accounts if row['category'] != 'credit']
        account_ids = ordinary_ids
        missing_accounts = sorted(set(account_ids) - {r['account_id'] for r in broker})
        broker_known = sum((Decimal(r['total_rub']) for r in broker), Decimal(0))
        broker_total = broker_known if broker and not missing_accounts else None
        broker_manual = estimates.get('tinvest')
        use_broker_manual = bool(broker_manual and not account_ids and (broker_total is None or
            broker_manual['valued_on'] > min(r['day'] for r in broker)))
        if use_broker_manual:
            broker_total = Decimal(broker_manual['value'])
        allocation = [
            {'label': row['label'], 'source': row['category'], 'market': row['category'],
             'asset_class': 'cash', 'value_rub': row['value_rub']}
            for row in owned_reserves if row['value_rub'] is not None
        ]
        broker_gold = Decimal(0)
        for account in broker:
            gold = Decimal(account.get('gold_rub', '0'))
            if 0 < gold <= Decimal(account['etf_rub']):
                broker_gold += gold
        broker_classes = [('bonds_rub', 'Облигации · Т-Инвестиции'), ('shares_rub', 'Акции · Т-Инвестиции'),
                          ('etf_rub', 'Фонды · Т-Инвестиции'), ('cash_rub', 'Деньги · Т-Инвестиции')]
        component_total = Decimal(0)
        for key, label in broker_classes:
            value = sum((Decimal(r[key]) for r in broker), Decimal(0))
            component_total += value
            if key == 'etf_rub' and broker_gold:
                value -= broker_gold
                label = 'Прочие фонды · Т-Инвестиции'
            if value and not use_broker_manual:
                allocation.append({'label': label, 'source': 'tinvest', 'value_rub': amount(value),
                                   'asset_class': key.removesuffix('_rub'),
                                   'market': 'cash' if key == 'cash_rub' else 'russia'})
        if broker_gold and not use_broker_manual:
            allocation.append({'label': 'TGLD@ · Т-Инвестиции', 'source': 'tinvest',
                               'asset_class': 'gold', 'market': 'gold', 'value_rub': amount(broker_gold)})
        if not use_broker_manual and broker_known != component_total:
            allocation.append({'label': 'Прочее / разница · Т-Инвестиции', 'source': 'tinvest',
                               'market': 'unclassified', 'value_rub': amount(broker_known - component_total)})
        for (key, market), value in classes.items():
            allocation.append({'label': KINDS[key] + ' · Walt', 'source': 'walt',
                               'group': 'walt_crypto' if key in ('crypto', 'stablecoin') else 'walt_other',
                               'market': market,
                               'value_usd': amount(value), 'value_rub': amount(value * rate) if rate else None})
        if cash_usdt:
            allocation.append({'label': 'USDT · свободный остаток Walt', 'source': 'walt', 'group': 'walt_cash',
                               'market': 'cash', 'currency': 'USDT', 'value_native': amount(cash_usdt),
                               'value_rub': amount(cash_usdt * rate) if rate else None})
            walt_known += cash_usdt
        manual_rub = Decimal(0)
        manual_usd = Decimal(0)
        locked = {'RUB': Decimal(0), 'USD': Decimal(0)}
        for row in manual:
            source = row['source']
            value = valuation_with_quote(row, quotes.get(row['quote_symbol']), current, rate)
            row['included'] = source != 'tinvest' or use_broker_manual
            if source == 'bybit':
                row['included'] = bool(row['quote_symbol']) if bybit_detailed else bybit is None
            row['source_label'] = MANUAL_SOURCES[source]
            if not row['included']:
                continue
            rubles = value if row['currency'] == 'RUB' else value * rate if rate else None
            allocation.append({'label': row['name'], 'source': 'walt' if source in WALT_TOTALS else source,
                               'group': 'locked' if row['locked'] else source,
                               'market': manual_market(row),
                               'symbol': market_symbol(row),
                               'manual_id': row['id'], 'currency': row['currency'],
                               'quantity': row['quantity'],
                               'value_native': amount(value), 'pnl_amount': row['display_pnl_amount'],
                               'pnl_pct': row['display_pnl_pct'], 'quote': row['quote'],
                               'average_cost_usd': row['average_cost_usd'],
                               'average_cost_rub': row['average_cost_rub'],
                               'change_from_snapshot_pct': row['change_from_snapshot_pct'],
                               'value_rub': amount(rubles),
                               'value_usd': amount(value) if row['currency'] == 'USD' else None})
            if source in WALT_TOTALS:
                walt_known += value
            elif source != 'tinvest':
                if row['currency'] == 'RUB':
                    manual_rub += value
                else:
                    manual_usd += value
                if row['locked']:
                    locked['RUB' if row['currency'] == 'RUB' else 'USD'] += value
        if bybit_row:
            value = Decimal(bybit_row['total_usd'])
            manual_usd += value
            allocation.append({'label': 'Активы Bybit · API', 'source': 'bybit',
                               'market': 'unclassified',
                               'value_usd': amount(value), 'value_rub': amount(value * rate) if rate else None})
        walt_has_data = bool(positions or walt_totals or cash_usdt)
        walt_total = walt_known if walt_has_data and not missing else None
        usd_total = walt_known + manual_usd
        known = (broker_total if broker_total is not None else broker_known) + manual_rub
        known += sum((Decimal(row['value_rub']) for row in owned_reserves if row['value_rub'] is not None), Decimal(0))
        if rate:
            known += usd_total * rate
        complete = bool((broker or walt_has_data or manual or bybit) and not missing
                        and (broker_total is not None or not account_ids)
                        and (rate or not any(row['value_rub'] is None for row in allocation))
                        and (manual or bybit or cash_usdt or (walt_has_data and broker)))
        combined = known if complete else None
        locked_rub = locked['RUB']
        if locked['USD']:
            locked_rub = locked_rub + locked['USD'] * rate if rate else None
        available = combined - locked_rub if combined is not None and locked_rub is not None else None

        warnings = []
        if not walt_has_data and not manual:
            warnings.append('Оценки Walt ещё не внесены.')
        if missing:
            warnings.append('Нет цены: ' + ', '.join(missing) + '. Эти позиции не включены в известную сумму.')
        if not broker and not use_broker_manual and (account_ids or not manual):
            warnings.append('Нет сохранённого снимка Т-Инвестиций.')
        if missing_accounts and not use_broker_manual:
            warnings.append('Нет снимков части настроенных счетов Т-Инвестиций.')
        if not rate:
            warnings.append('Укажи курс USD/RUB для общей оценки.')
        if any(not p['included'] for p in positions):
            warnings.append('В Walt есть пересечения ручных записей. Для этих остатков в общей сумме учтена одна оценка.')
        broker_days = set() if use_broker_manual else {r['day'] for r in broker}
        stamps = sorted({p['valued_on'] for p in included_positions} | broker_days |
                        {r['valued_on'] for r in manual if r['included']} |
                        ({walt_cash['last_on']} if cash_usdt else set()) |
                        ({bybit['captured_at'][:10]} if bybit else set()) |
                        ({fx['as_of']} if fx['as_of'] and (usd_total or positions) else set()))
        if len(stamps) > 1:
            warnings.append('Источники оценены на разные даты. Общая сумма объединяет последние доступные оценки.')
        today = current.date().isoformat()
        if stamps and stamps[0] < today:
            warnings.append('Есть оценки за прошлые даты. Проверь актуальность цен, количества и курса.')
        return {'positions': positions, 'fx': fx, 'kinds': KINDS, 'warnings': warnings,
                'manual': manual, 'manual_sources': MANUAL_SOURCES, 'bybit': bybit,
                'broker': {'accounts': broker, 'special_accounts': special_accounts, 'total_rub': amount(broker_total), 'known_total_rub': amount(broker_known),
                           'manual_date': broker_manual['valued_on'] if use_broker_manual else None,
                           'missing_accounts': missing_accounts},
                'walt': {'has_data': walt_has_data, 'total_usd': amount(walt_total), 'known_total_usd': amount(walt_known),
                         'cash': walt_cash,
                         'market_quotes': {symbol: quotes[symbol] for symbol in WALT_PURCHASE_SYMBOLS if symbol in quotes},
                         'missing_prices': missing,
                         'tracked': sum(bool(row['quote_symbol']) for row in manual if row['source'] in WALT_TOTALS),
                         'fresh_quotes': sum(bool(row['quote'] and not row['quote']['stale'])
                                             for row in manual if row['source'] in WALT_TOTALS)},
                'combined': {'complete': combined is not None, 'total_rub': amount(combined),
                             'total_usd': amount(combined / rate) if combined is not None and rate else None,
                             'locked_rub': amount(locked_rub), 'available_rub': amount(available),
                             'available_usd': amount(available / rate) if available is not None and rate else None},
                'allocation': allocation, 'markets': MARKETS,
                'balance_review': review_balance(allocation, combined, locked_rub), 'return_pct': None}

    def _capture(self, db, event, account_ids):
        with localcontext() as ctx:
            ctx.prec = 80
            payload = self._summary(db, account_ids)
            stamp = now()
            monthly_reports.observe(db, payload, stamp)
        db.execute('INSERT INTO asset_valuation_history(captured_at,event,payload) VALUES(?,?,?)',
                   (stamp.isoformat(), event, json.dumps(payload, ensure_ascii=False)))

    def report_points(self, account_ids=(), *, capture=False):
        with self.connect() as db, localcontext() as ctx:
            ctx.prec = 80
            if capture:
                db.execute('BEGIN IMMEDIATE')
                monthly_reports.observe(db, self._summary(db, account_ids), now())
            points = monthly_reports.recent_points(db)
            for row in db.execute('SELECT * FROM confirmed_monthly_flows'):
                point = points.get(row['month'])
                if point and point['as_of'] == row['through_day']:
                    point['external_flow_rub'] = row['net_rub']
            return points

    def capture(self, account_ids=()):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._capture(db, 'manual_snapshot', account_ids)

    def history(self):
        with self.connect() as db:
            rows = db.execute('SELECT * FROM asset_valuation_history ORDER BY id DESC LIMIT 30').fetchall()
            return [{'id': r['id'], 'captured_at': r['captured_at'], 'event': r['event'],
                     **{k: json.loads(r['payload'])[k] for k in ('walt', 'combined')}} for r in rows]

    def xstock_valuation_bases(self):
        summary = self.summary()
        bases = {}
        for row in summary['manual']:
            if row['source'] == 'walt_other' and row['included'] and row['currency'] == 'USD' and row['quote_symbol']:
                bases[row['quote_symbol'].upper()] = (date.fromisoformat(row['valued_on']), Decimal(row['value']))
        for row in summary['positions']:
            if row['included'] and row['kind'] in ('tokenized_stock','tokenized_etf') and row['unit_price_usd']:
                bases[row['symbol'].upper()] = (
                    date.fromisoformat(row['valued_on']), Decimal(row['quantity']) * Decimal(row['unit_price_usd']))
        return bases

    def xstock_quantities(self):
        summary = self.summary()
        quantities = {}
        for row in summary['positions']:
            if row['included'] and row['kind'] in ('tokenized_stock','tokenized_etf'):
                quantities[row['symbol'].upper()] = Decimal(row['quantity'])
        for row in summary['manual']:
            if row['source'] != 'walt_other' or not row['included']:
                continue
            symbol = row.get('quote_symbol')
            if not symbol:
                continue
            if row['quantity']:
                quantities[symbol] = Decimal(row['quantity'])
            elif row['anchor_price_usd'] and row['currency'] == 'USD':
                quantities[symbol] = Decimal(row['value']) / Decimal(row['anchor_price_usd'])
        return quantities

    def xstock_positions(self):
        with self.connect() as db:
            holdings = db.execute("""SELECT symbol, name FROM walt_positions
                WHERE deleted=0 AND CAST(quantity AS REAL)>0 AND kind IN ('tokenized_stock','tokenized_etf')
                UNION ALL
                SELECT COALESCE(quote_symbol,name) AS symbol, name FROM manual_valuations
                WHERE source='walt_other' AND CAST(value AS REAL)>0""").fetchall()
        positions = {}
        for row in holdings:
            symbol = row['symbol'].partition(' · ')[0].strip().upper()
            if re.fullmatch(r'[A-Z][A-Z0-9]{0,9}X', symbol):
                positions[symbol[:-1] + 'x'] = row['name']
        return tuple(sorted(positions.items()))

    @staticmethod
    def mark_cash_transfers(rows):
        debits, credits = {}, {}
        for index, row in enumerate(rows):
            if row['kind'] not in ('deposit', 'withdrawal'):
                continue
            value = Decimal(row['amount'])
            if value:
                bucket = credits if value > 0 else debits
                bucket.setdefault((row['currency'], abs(value)), []).append(index)
        pairs = {}
        for key, outgoing in debits.items():
            for debit in outgoing:
                for credit in credits.get(key, []):
                    source, target = rows[debit], rows[credit]
                    if source['account'] == target['account']:
                        continue
                    delay = (date.fromisoformat(target['day']) - date.fromisoformat(source['day'])).days
                    if 0 <= delay <= 1:
                        pairs.setdefault(debit, []).append(credit)
                        pairs.setdefault(credit, []).append(debit)
        for index, row in enumerate(rows):
            row.pop('account')
            matches = pairs.get(index, [])
            row['transfer_status'] = 'ambiguous' if matches else 'unclassified'
            if len(matches) == 1 and len(pairs[matches[0]]) == 1:
                other = rows[matches[0]]
                row['transfer_status'] = 'matched'
                row['counterparty'] = {'day':other['day'], 'source':other['source']}

    def add_journal_operations(self, rows):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            added = 0
            for row in rows:
                values = (row.source, row.reference, row.day.isoformat(), row.kind,
                          format(row.amount.normalize(), 'f'), row.currency, row.detail)
                existing = db.execute('''SELECT day,kind,amount,currency,detail
                    FROM manual_portfolio_operations WHERE source=? AND reference=?''', values[:2]).fetchone()
                if existing:
                    if tuple(existing) != values[2:]:
                        raise Conflict('Этот ID уже использован для операции с другими данными.')
                    continue
                db.execute('INSERT INTO manual_portfolio_operations VALUES (?,?,?,?,?,?,?)', values)
                added += 1
            return added

    def confirm_monthly_flow(self, through_day, net_rub):
        day = through_day.isoformat()
        with self.connect() as db:
            db.execute('''INSERT INTO confirmed_monthly_flows VALUES (?,?,?)
                ON CONFLICT(month) DO UPDATE SET through_day=excluded.through_day,net_rub=excluded.net_rub''',
                (day[:7], day, amount(net_rub)))

    def cash_journal(self, db, account_ids, first, today):
        special = special_broker_accounts()
        owned = tuple(sorted(set(account_ids).union(
            account for account, (kind, _) in special.items() if kind != 'credit'
        ).difference(account for account, (kind, _) in special.items() if kind == 'credit')))
        movements, coverage = [], []
        tz = ZoneInfo('Europe/Moscow')
        kinds = {
            'OPERATION_TYPE_INPUT': 'deposit', 'OPERATION_TYPE_INP_MULTI': 'deposit',
            'OPERATION_TYPE_INPUT_ACQUIRING': 'deposit', 'OPERATION_TYPE_INPUT_SWIFT': 'deposit',
            'OPERATION_TYPE_OUTPUT': 'withdrawal', 'OPERATION_TYPE_OUT_MULTI': 'withdrawal',
        }
        if owned and db.execute("SELECT 1 FROM sqlite_master WHERE name='broker_operations'").fetchone():
            ids = ','.join('?' for _ in owned)
            for row in db.execute(f'''SELECT account_id, executed_at, kind, amount, currency, raw_json
                    FROM broker_operations WHERE account_id IN ({ids})
                    AND executed_at >= ? AND executed_at < ?''',
                    (*owned, (first-timedelta(days=1)).isoformat(),
                     (today+timedelta(days=1)).isoformat())):
                stamp = datetime.fromisoformat(row['executed_at'].replace('Z', '+00:00'))
                day = stamp.astimezone(tz).date() if stamp.tzinfo else stamp.date()
                if first <= day <= today:
                    operation = json.loads(row['raw_json'])
                    code = row['kind'].removeprefix('OPERATION_TYPE_')
                    kind = kinds.get(row['kind'])
                    if kind is None:
                        if code.startswith(('BUY', 'SELL')):
                            kind = 'conversion' if operation.get('instrumentType','').lower() == 'currency' else (
                                'purchase' if code.startswith('BUY') else 'sale')
                        elif 'FEE' in code:
                            kind = 'fee'
                        elif code == 'COUPON':
                            kind = 'coupon'
                        elif code in ('DIVIDEND', 'DIV_EXT'):
                            kind = 'dividend'
                        else:
                            kind = 'other'
                    value = Decimal(row['amount'])
                    if kind in ('deposit', 'withdrawal'):
                        value = abs(value) * WALT_CASH_SIGNS[kind]
                    movements.append({'day':day.isoformat(), 'source':'Т-Инвестиции · •'+row['account_id'][-4:],
                                      'kind':kind, 'detail':operation.get('name') or code,
                                      'amount':str(value), 'currency':row['currency'].upper(), 'account':row['account_id']})
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='operation_import_ranges'").fetchone():
                coverage = [dict(row) for row in db.execute(f'''SELECT
                    substr(account_id,-4) AS account, max(first_day,?) AS first_day,
                    min(last_day,?) AS last_day FROM operation_import_ranges
                    WHERE account_id IN ({ids}) AND last_day >= ? AND first_day <= ?
                    ORDER BY first_day''', (first.isoformat(), today.isoformat(), *owned, first.isoformat(), today.isoformat()))]
        for row in db.execute('''SELECT occurred_on, kind, cents, purchase_symbol FROM walt_cash_movements
                WHERE voided=0 AND kind IN ('deposit','withdrawal','purchase','sale') AND occurred_on BETWEEN ? AND ?''',
                (first.isoformat(), today.isoformat())):
            value = Decimal(row['cents']) / 100 * WALT_CASH_SIGNS[row['kind']]
            movements.append({'day':row['occurred_on'], 'source':'Walt', 'amount':amount(value), 'currency':'USDT', 'account':'walt',
                              'kind':row['kind'], 'detail':row['purchase_symbol'] or ''})
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='walt_dividend_receipts'").fetchone():
            for row in db.execute('''SELECT paid_on, symbol, usd, source FROM walt_dividend_receipts
                    WHERE paid_on BETWEEN ? AND ?''', (first.isoformat(), today.isoformat())):
                movements.append({'day':row['paid_on'], 'source':'Walt', 'kind':'dividend',
                                  'amount':row['usd'], 'currency':'USD', 'account':'walt',
                                  'detail':row['symbol'], 'estimated':row['source']=='estimated'})
        for row in db.execute('''SELECT * FROM manual_portfolio_operations
                WHERE day BETWEEN ? AND ?''', (first.isoformat(), today.isoformat())):
            movements.append({'day':row['day'], 'source':MANUAL_SOURCES[row['source']],
                              'kind':row['kind'], 'detail':row['detail'], 'amount':row['amount'],
                              'currency':row['currency'], 'account':'manual:'+row['source']})
        self.mark_cash_transfers(movements)
        return {'movements':sorted(movements,key=lambda row:row['day'],reverse=True), 'broker_coverage':coverage}

    def analytics(self, account_ids, today):
        first, last = today.replace(month=1, day=1), today.replace(month=12, day=31)
        summary = self.summary(account_ids)
        weights, _, _ = monthly_reports.portfolio_weights(summary)
        with self.connect() as db:
            config = monthly_reports.preferences(db)
            journal = self.cash_journal(db, account_ids, first, today)
            flows = {row['month']: {'through_day':row['through_day'], 'net_rub':row['net_rub']}
                     for row in db.execute('SELECT * FROM confirmed_monthly_flows WHERE month LIKE ?',
                                           (f'{today.year}-%',))}
            daily_rows = db.execute('''SELECT day,capital_rub FROM full_portfolio_days
                WHERE day BETWEEN ? AND ?''', (first.isoformat(), today.isoformat())).fetchall()
            rows = db.execute('''SELECT captured_at, payload FROM asset_valuation_history
                WHERE captured_at >= ? AND captured_at < ? ORDER BY captured_at, id''',
                (first.isoformat(), first.replace(year=first.year + 1).isoformat())).fetchall()
            monthly_rows = db.execute('''SELECT payload FROM full_portfolio_months
                WHERE month BETWEEN ? AND ? ORDER BY month''',
                (first.isoformat()[:7], today.isoformat()[:7])).fetchall()
            fx_row = db.execute('SELECT usd_rub FROM asset_fx WHERE id=1').fetchone()
        history = {}
        source_history = {}
        for row in rows:
            stamp = datetime.fromisoformat(row['captured_at'])
            day = stamp.astimezone(ZoneInfo('Europe/Moscow')).date()
            if not first <= day <= today:
                continue
            payload = json.loads(row['payload'])
            combined = payload['combined']
            groups = {}
            for asset in payload.get('allocation', []):
                source = asset.get('source')
                if source:
                    groups.setdefault(source, []).append(asset.get('value_rub'))
            for source, values in groups.items():
                if all(value is not None for value in values):
                    total = sum((Decimal(value) for value in values), Decimal(0))
                    source_history.setdefault(source, {})[day.isoformat()] = amount(total)
            if first <= day <= today and combined['complete'] and combined['total_rub'] is not None:
                history[day.isoformat()] = combined['total_rub']
        for row in monthly_rows:
            point = json.loads(row['payload'])
            history.setdefault(point['as_of'], point['capital_rub'])
        history.update({row['day']: row['capital_rub'] for row in daily_rows})
        # Count only external money entering the portfolio. Matched transfers
        # between owned accounts are excluded to avoid counting the same cash twice.
        fx = Decimal(fx_row['usd_rub']) if fx_row and fx_row['usd_rub'] else None
        contribution_totals = {f'{today.year}-{month:02d}': Decimal(0)
                               for month in range(1, today.month + 1)}
        contribution_count = 0
        unconverted_count = 0
        ambiguous_count = 0
        for movement in journal['cash_journal']['movements']:
            if movement['kind'] != 'deposit':
                continue
            if movement.get('transfer_status') == 'matched':
                continue
            if movement.get('transfer_status') == 'ambiguous':
                ambiguous_count += 1
                continue
            value = Decimal(movement['amount'])
            currency = movement['currency'].upper()
            if currency in ('USD', 'USDT', 'USDC'):
                if fx is None:
                    unconverted_count += 1
                    continue
                value *= fx
            elif currency not in ('RUB', 'RUR'):
                unconverted_count += 1
                continue
            month = movement['day'][:7]
            if month in contribution_totals:
                contribution_totals[month] += value
                contribution_count += 1
        contributions = {
            'year': today.year,
            'total_rub': amount(sum(contribution_totals.values(), Decimal(0))),
            'months': [{'month': month, 'amount_rub': amount(value)}
                       for month, value in contribution_totals.items()],
            'operations_count': contribution_count,
            'unconverted_count': unconverted_count,
            'ambiguous_count': ambiguous_count,
            'fx_usd_rub': str(fx) if fx else None,
        }
        baseline = config['baseline_period']
        baseline = {'day': baseline + '-01', 'total': config['baseline_rub']} if (
            baseline and baseline.startswith(f'{today.year}-') and baseline <= today.isoformat()[:7]
            and config['baseline_rub'] is not None) else None
        return {
            'from': first.isoformat(), 'to': last.isoformat(), 'as_of': today.isoformat(),
            'total_rub': summary['combined']['total_rub'], 'broker_rub': summary['broker']['total_rub'],
            'composition': {key: str(weights[key]) for key in monthly_reports.CLASSES},
            'history': [{'day': day, 'total': value} for day, value in sorted(history.items())],
            'source_history': {
                source: [{'day': day, 'total': value} for day, value in sorted(points.items())]
                for source, points in source_history.items()
            },
            'baseline': baseline, 'warnings': summary['warnings'], 'cash_journal': journal,
            'contributions': contributions, 'confirmed_flows': flows,
        }


def cost_basis(row, value):
    if row['pnl_amount'] is not None:
        pnl = Decimal(row['pnl_amount'])
        return value - pnl
    if row['pnl_pct'] is not None:
        denominator = 1 + Decimal(row['pnl_pct']) / 100
        if denominator:
            return value / denominator
    return None


def valuation_with_quote(row, quote, current, rate=None):
    original = Decimal(row['value'])
    cost = cost_basis(row, original)
    value = original
    quantity = Decimal(row['quantity']) if row['quantity'] else None
    rubles = row['currency'] == 'RUB'
    if quantity is None and row['anchor_price_usd'] and original and not rubles:
        quantity = original / Decimal(row['anchor_price_usd'])
    as_of = datetime.fromisoformat(quote['as_of']) if quote else None
    row['quote'] = None
    if quantity and as_of and (rate or not rubles) and as_of.astimezone(current.tzinfo).date().isoformat() >= row['valued_on']:
        price = Decimal(quote['price_usd']) * (rate if rubles else 1)
        value = quantity * price
        row['quote'] = {**quote, 'stale': current - as_of > PRICE_FRESHNESS}
        if rubles:
            row['quote']['price_rub'] = str(price)
    row['estimated_cost'] = amount(cost)
    average_cost = (
        format((cost / quantity).quantize(Decimal('.000001'), rounding=ROUND_HALF_UP), 'f')
        if cost is not None and quantity else None
    )
    row['average_cost_usd'] = None if rubles else average_cost
    row['average_cost_rub'] = average_cost if rubles else None
    row['change_from_snapshot_pct'] = (
        amount((value - original) / original * 100) if row['quote'] and original else None
    )
    row['display_value'] = amount(value)
    row['display_pnl_amount'] = amount(value - cost) if cost is not None else None
    row['display_pnl_pct'] = amount((value - cost) / cost * 100) if cost else row['pnl_pct']
    return value
