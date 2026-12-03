"""Reinvested Walt dividends and the consolidated income chart."""
from collections import defaultdict
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
from httpx import HTTPError

from .bond_analytics import add_months, month_floor, monthly_cashflows


class WaltIncome:
    def __init__(self, portfolio):
        self.portfolio = portfolio
        with closing(portfolio.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS walt_dividend_receipts (
                paid_on TEXT NOT NULL, symbol TEXT NOT NULL, usd TEXT NOT NULL, usd_rub TEXT NOT NULL,
                rate_on TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'manual', PRIMARY KEY (paid_on, symbol)
            )''')
            columns = {row['name'] for row in db.execute('PRAGMA table_info(walt_dividend_receipts)')}
            if 'source' not in columns:
                db.execute("ALTER TABLE walt_dividend_receipts ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")

    def sync_dividends(self, report, holdings, now, fetch_fx, *, valuation_bases=None):
        """Freeze a forecast before ex-date, then record it when the issuer applies the rebase."""
        from datetime import date, datetime, timedelta, timezone

        with closing(self.portfolio.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS walt_dividend_forecasts (
                event_id TEXT PRIMARY KEY, symbol TEXT NOT NULL, activated_at TEXT NOT NULL,
                usd TEXT NOT NULL, recorded INTEGER NOT NULL DEFAULT 0
            )""")
            for event in report.get('upcoming', []):
                quantity = holdings.get(event['symbol'].upper())
                unit = event.get('net_per_unit_usd')
                if quantity is None or not unit:
                    continue
                estimate = quantity * Decimal(unit)
                activation = datetime.fromisoformat(event['at'])
                cutoff = activation.astimezone(timezone.utc).date() - timedelta(days=1)
                if now.astimezone(timezone.utc).date() >= cutoff:
                    continue
                db.execute("""INSERT INTO walt_dividend_forecasts(event_id,symbol,activated_at,usd)
                    VALUES(?,?,?,?) ON CONFLICT(event_id) DO UPDATE SET
                    activated_at=excluded.activated_at,usd=excluded.usd WHERE recorded=0""",
                    (event['event_id'], event['symbol'].upper(), event['at'], str(estimate)))
            confirmed = {(event['symbol'].upper(), event['at']) for event in report.get('applied', [])}
            if valuation_bases:
                known = {(row['symbol'],row['activated_at']) for row in db.execute(
                    'SELECT symbol,activated_at FROM walt_dividend_forecasts')}
                for event in report.get('applied', []):
                    symbol, activated_at = event['symbol'].upper(), event['at']
                    base = valuation_bases.get(symbol)
                    if base is None or (symbol, activated_at) in known:
                        continue
                    day = date.fromisoformat(activated_at[:10])
                    valued_on, value = base
                    if not 1 <= (day - valued_on).days <= 7 or value <= 0:
                        continue
                    estimate = value * Decimal(event['units_change_pct']) / 100
                    if estimate <= 0:
                        continue
                    db.execute("""INSERT OR IGNORE INTO walt_dividend_forecasts
                        (event_id,symbol,activated_at,usd) VALUES(?,?,?,?)""",
                        (f'history:{symbol}:{activated_at}', symbol, activated_at, str(estimate)))
            pending = [dict(row) for row in db.execute(
                'SELECT * FROM walt_dividend_forecasts WHERE recorded=0')
                if (row['symbol'],row['activated_at']) in confirmed]
        rates = {}
        for row in pending:
            day = date.fromisoformat(row['activated_at'][:10])
            if day not in rates:
                try:
                    rates[day] = fetch_fx(day)
                except (OSError, HTTPError, ValueError):
                    rates[day] = None
            fx = rates[day]
            if fx is None:
                continue
            with closing(self.portfolio.connect()) as db, db:
                db.execute('BEGIN IMMEDIATE')
                result = db.execute('UPDATE walt_dividend_forecasts SET recorded=1 WHERE event_id=? AND recorded=0',
                                    (row['event_id'],))
                if result.rowcount:
                    db.execute("""INSERT INTO walt_dividend_receipts VALUES (?,?,?,?,?,'estimated')
                        ON CONFLICT(paid_on,symbol) DO NOTHING""",
                        (day.isoformat(), row['symbol'], row['usd'], fx['rate'], fx['date']))

    def save(self, day, symbol, usd, fx):
        with closing(self.portfolio.connect()) as db, db:
            db.execute('''INSERT INTO walt_dividend_receipts VALUES (?,?,?,?,?,'manual')
                ON CONFLICT(paid_on,symbol) DO UPDATE SET
                    usd=excluded.usd, usd_rub=excluded.usd_rub, rate_on=excluded.rate_on, source=excluded.source''',
                (day.isoformat(), symbol, str(usd), fx['rate'], fx['date']))

    def delete(self, day, symbol):
        with closing(self.portfolio.connect()) as db, db:
            return bool(db.execute('DELETE FROM walt_dividend_receipts WHERE paid_on=? AND symbol=?',
                                   (day.isoformat(), symbol)).rowcount)

    def chart(self, today, account_ids, live):
        broker = monthly_cashflows(self.portfolio, today, account_ids=account_ids, live=live)
        first = add_months(month_floor(today), -11)
        with closing(self.portfolio.connect()) as db:
            rows = db.execute('''SELECT paid_on, symbol, usd, usd_rub, rate_on, source
                FROM walt_dividend_receipts WHERE paid_on BETWEEN ? AND ?
                ORDER BY paid_on DESC,symbol''', (first.isoformat(), today.isoformat())).fetchall()
        totals = defaultdict(Decimal)
        receipts = []
        for row in rows:
            value = Decimal(row['usd']) * Decimal(row['usd_rub'])
            totals[row['paid_on'][:7]] += value
            receipts.append({**dict(row), 'value_rub': str(value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP))})

        months = []
        for row in broker['months']:
            month = row['month']
            default = 0 if row['status'] != 'no_coverage' else None
            coupons, dividends = row['coupons'].get('RUB', default), row['dividends'].get('RUB', default)
            walt = totals.get(month)
            total = sum(Decimal(str(value)) for value in (coupons, dividends, walt) if value is not None)
            months.append({'month': month, 'broker_status': row['status'], 'coupons_rub': coupons,
                           'dividends_rub': dividends, 'walt_rub': None if walt is None else float(walt),
                           'total_rub': float(total) if any(value is not None for value in
                                                           (coupons, dividends, walt)) else None})
        return {'months': months, 'walt_receipts': receipts}
