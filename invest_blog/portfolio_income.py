"""Reinvested Walt dividends and the consolidated income chart."""
from collections import defaultdict
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP

from .bond_analytics import add_months, month_floor, monthly_cashflows


class WaltIncome:
    def __init__(self, portfolio):
        self.portfolio = portfolio
        with closing(portfolio.connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS walt_dividend_receipts (
                paid_on TEXT NOT NULL, symbol TEXT NOT NULL, usd TEXT NOT NULL, usd_rub TEXT NOT NULL,
                rate_on TEXT NOT NULL, PRIMARY KEY (paid_on, symbol)
            )''')

    def save(self, day, symbol, usd, fx):
        with closing(self.portfolio.connect()) as db, db:
            db.execute('''INSERT INTO walt_dividend_receipts VALUES (?,?,?,?,?)
                ON CONFLICT(paid_on,symbol) DO UPDATE SET
                    usd=excluded.usd, usd_rub=excluded.usd_rub, rate_on=excluded.rate_on''',
                (day.isoformat(), symbol, str(usd), fx['rate'], fx['date']))

    def delete(self, day, symbol):
        with closing(self.portfolio.connect()) as db, db:
            return bool(db.execute('DELETE FROM walt_dividend_receipts WHERE paid_on=? AND symbol=?',
                                   (day.isoformat(), symbol)).rowcount)

    def chart(self, today, account_ids, live):
        broker = monthly_cashflows(self.portfolio, today, account_ids=account_ids, live=live)
        first = add_months(month_floor(today), -11)
        with closing(self.portfolio.connect()) as db:
            rows = db.execute('''SELECT paid_on, symbol, usd, usd_rub, rate_on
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
