"""Regression coverage for safe calendar completion and resilient dashboard boot."""
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from invest_blog.bond_analytics import recent_payouts
from invest_blog.dashboard import create_app
from invest_blog.dividend_calendar import upcoming_dividends
from invest_blog.model import Draft
from invest_blog.portfolio_income import WaltIncome
from invest_blog.portfolio_store import PortfolioStore
from invest_blog.storage import DraftStore
from invest_blog.tinvest import TInvestError
from invest_blog.walt_portfolio import WaltPortfolio
from invest_blog.walt_dividends import walt_dividends


def test_calendar_done_endpoint_preserves_draft(tmp_path):
    path = tmp_path / "dashboard.db"
    drafts = DraftStore(path)
    day = date.today() + timedelta(days=(4 - date.today().weekday()) % 7)
    period = (day - timedelta(days=day.weekday())).isoformat()
    draft_id, _ = drafts.insert(Draft("glossary", period, "Мой готовый пост"), scheduled=True)
    with TestClient(create_app(path)) as client:
        token = client.get("/api/editor-token").json()["token"]
        response = client.post(
            "/api/editor/calendar-status",
            headers={"X-CSRF-Token": token},
            json={"day": day.isoformat(), "kind": "glossary", "status": "done"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "done"
        assert drafts.get(draft_id)["body"] == "Мой готовый пост"
        assert not any(
            row["kind"] == "glossary" and row["day"] == day.isoformat()
            for row in client.get("/api/content-plan").json()["schedule"]
        )


def test_dashboard_boot_keeps_independent_sections_on_api_failure():
    html = (Path(__file__).resolve().parents[1]
            / "invest_blog" / "web_static" / "index.html").read_text(encoding="utf-8")
    assert "Promise.allSettled(endpoints.map" in html
    assert "if(state.risk)renderRisk()" in html
    assert "if(state.goals)renderGoals()" in html
    assert "if(state.performance)renderPerformance()" in html
    assert "Повторить загрузку" in html
    assert "Контент-план пока не загружен'));return}" not in html
    assert "Черновик будет полностью удалён" not in html


def test_capital_history_keeps_last_complete_point_on_each_day(tmp_path):
    store = WaltPortfolio(tmp_path / 'dashboard.db')
    with store.connect() as db:
        db.execute("""UPDATE portfolio_report_preferences
            SET baseline_rub='239500',baseline_period='2026-03'""")
        for stamp, value, complete in (
            ('2025-12-31T12:00:00+03:00', '100', True),
            ('2026-11-01T10:00:00+03:00', '200', True),
            ('2026-11-01T13:00:00+03:00', '300', True),
            ('2026-11-01T17:00:00+03:00', None, False),
        ):
            db.execute('INSERT INTO asset_valuation_history(captured_at,event,payload) VALUES(?,?,?)',
                       (stamp, 'manual_snapshot', json.dumps({'combined': {'complete': complete, 'total_rub': value}})))
        db.execute('INSERT INTO full_portfolio_months VALUES(?,?,?)', (
            '2026-10', '2026-10-31T12:00:00+03:00', json.dumps({'as_of': '2026-10-31', 'capital_rub': '180'})))
    report = store.analytics((), date(2026, 11, 30))
    assert (report['from'], report['to']) == ('2026-01-01', '2026-12-31')
    assert report['baseline'] == {'day': '2026-03-01', 'total': '239500'}
    assert report['history'] == [{'day': '2026-10-31', 'total': '180'}, {'day': '2026-11-01', 'total': '300'}]


def test_dividends_keep_future_payments_after_a_past_record_date():
    class Broker:
        tz = ZoneInfo('Europe/Moscow')

        def dividends(self, uid, start, end):
            assert start < date(2026, 11, 28) < date(2026, 11, 30) < end
            if uid == 'unavailable':
                raise TInvestError('calendar unavailable')
            declared = {'recordDate': '2026-11-28T00:00:00Z', 'paymentDate': '2026-12-12T00:00:00Z',
                        'lastBuyDate': '2026-11-27T00:00:00Z', 'dividendNet': {'units': '10', 'currency': 'rub'}}
            return [declared, declared, {**declared, 'paymentDate': '2026-11-29T00:00:00Z'},
                    {**declared, 'dividendType': 'Cancelled', 'paymentDate': '2026-12-01T00:00:00Z'},
                    {'recordDate': '2026-12-21T00:00:00Z'}]

    positions = [{'id': name, 'name': name, 'ticker': name} for name in ('active', 'unavailable')]
    report = upcoming_dividends(Broker(), positions, date(2026, 11, 30))
    assert (report['checked'], report['total']) == (1, 2)
    assert [e['payment_date'] for e in report['events']] == ['2026-12-12', None]
    assert report['events'][0]['last_buy_date'] == '2026-11-27'
    assert report['events'][0]['currency'] == 'RUB'
    assert report['events'][1]['record_date'] == '2026-12-21'


def test_walt_dividends_exclude_splits_and_cancelled_events():
    class Response:
        def __init__(self, rows):
            self.rows = rows

        def raise_for_status(self):
            pass

        def json(self, **kwargs):
            return {'nodes': self.rows, 'page': {'hasNextPage': False}}

    def get(url, *, params, timeout):
        if url.endswith('/upcoming'):
            assert params['page'] == 1
            if params['symbol'] != 'AAPLx':
                return Response([])
            future = {'xstockSymbol': 'AAPLx', 'caType': 'CashDividend', 'version': 1,
                      'eventId': 'confirmed', 'status': 'Scheduled', 'effectiveTimeUtc': '2026-12-03T01:30:00Z'}
            return Response([future, {**future, 'eventId': 'cancelled'},
                             {**future, 'eventId': 'cancelled', 'version': 2, 'status': 'Cancelled'},
                             {**future, 'eventId': 'other', 'xstockSymbol': 'NVDAx'}])
        assert params['page'] == 0 and params['network'] == 'Ton'
        if '/NVDAx/' in url:
            return Response([])
        dividend = {'reason': 'Dividend', 'id': 'recent', 'multiplier': '1.005',
                    'previousMultiplier': '1.000', 'activationDateTime': '2026-11-12T01:30:00Z'}
        return Response([dividend, dividend, {**dividend, 'id': 'split', 'reason': 'Split', 'multiplier': '4'},
                         {**dividend, 'id': 'future', 'activationDateTime': '2026-12-03T01:30:00Z'}])

    now = datetime(2026, 11, 30, 20, tzinfo=ZoneInfo('Europe/Moscow'))
    report = walt_dividends((('AAPLx', 'Apple'), ('NVDAx', 'Nvidia')), now, get=get)
    assert report['upcoming_checked'] == report['applied_checked'] == report['total'] == 2
    assert report['upcoming'] == [{'symbol': 'AAPLx', 'name': 'Apple', 'at': '2026-12-03T04:30:00+03:00'}]
    assert len(report['applied']) == 1
    assert Decimal(report['applied'][0]['units_change_pct']) == Decimal('0.5')


def test_recent_payouts_keep_every_booked_coupon_and_separate_principal(tmp_path):
    store = PortfolioStore(tmp_path / 'dashboard.db')
    store.save_detail('bond', 'Эмитент', 'BOND', None)
    now = datetime(2026, 11, 30, 21, tzinfo=ZoneInfo('Europe/Moscow'))
    day = now.date()
    operations = [
        {'id': str(i), 'type': 'OPERATION_TYPE_' + kind, 'instrumentUid': 'bond', 'date': stamp,
         'payment': {'units': str(units), 'nano': nano, 'currency': 'rub'}}
        for i, (kind, stamp, units, nano) in enumerate([
            ('COUPON', '2026-11-30T17:53:00+03:00', 22, 20_000_000),
            ('COUPON', '2026-11-30T17:32:00+03:00', 10, 740_000_000),
            ('COUPON', '2026-11-30T17:26:00+03:00', 38, 220_000_000),
            ('COUPON', '2026-11-30T17:22:00+03:00', 14, 180_000_000),
            ('BOND_REPAYMENT', '2026-11-30T17:34:00+03:00', 84, 670_000_000),
            ('COUPON', '2026-11-29T13:00:00+03:00', 10, 0),
            ('INPUT', '2026-11-30T13:00:00+03:00', 50, 0),
        ])
    ]
    store.save_batch(day, [], [('account', op) for op in operations], [])

    class Broker:
        def operations(self, aid, start, end):
            assert (aid, start, end) == ('account', date(2026, 11, 24), day)
            return operations

    live = recent_payouts(store, ('account',), now, Broker())
    saved = recent_payouts(store, ('account',), now)
    assert (live['status'], saved['status']) == ('live', 'saved')
    assert live['events'] == saved['events']
    assert live['today_totals'] == {'coupons': {'RUB': 85.16}, 'dividends': {}, 'repayments': {'RUB': 84.67}}
    assert len([event for event in live['events'] if event['at'].startswith('2026-11-30')]) == 5
    assert live['events'][0]['name'] == 'Эмитент'


def test_income_chart_includes_walt_and_replaces_overlapping_broker_operations(tmp_path):
    day = date(2026, 11, 30)
    store = PortfolioStore(tmp_path / 'dashboard.db')
    earlier = {'id': 'early', 'date': '2026-11-01T10:00:00+03:00', 'type': 'OPERATION_TYPE_COUPON',
               'payment': {'units': '10', 'currency': 'rub'}}
    duplicate = {**earlier, 'id': 'imported', 'date': '2026-11-30T14:00:00+03:00'}
    store.save_batch(day, [], [('account', earlier), ('account', duplicate)], [],
                     coverage_ranges=[('account', date(2026, 11, 1), day)])
    live = {'status': 'live', 'from': '2026-11-24', 'events': [
        {'at': duplicate['date'], 'kind': 'OPERATION_TYPE_COUPON', 'currency': 'RUB',
         'amount': 10, 'instrument_id': 'bond'},
        {'at': duplicate['date'], 'kind': 'OPERATION_TYPE_DIVIDEND', 'currency': 'RUB',
         'amount': 5, 'instrument_id': 'share'},
        {'at': duplicate['date'], 'kind': 'OPERATION_TYPE_BOND_REPAYMENT', 'currency': 'RUB',
         'amount': 100, 'instrument_id': 'bond'},
    ]}
    income = WaltIncome(store)
    fx = {'rate': '80', 'date': '2026-11-30'}
    income.save(day, 'AAPLX', Decimal('0.1'), fx)
    income.save(day, 'AAPLX', Decimal('0.2'), fx)
    report = income.chart(day, ('account',), live)

    assert len(report['walt_receipts']) == 1
    assert report['months'][-1] == {'month': '2026-11', 'broker_status': 'complete', 'coupons_rub': 20,
                                    'dividends_rub': 5, 'walt_rub': 16, 'total_rub': 41}
    assert report['months'][-2]['total_rub'] is None
    assert income.delete(day, 'AAPLX')
    assert income.chart(day, ('account',), live)['months'][-1]['walt_rub'] is None


def test_walt_income_requires_editor_and_converts_at_accrual_date(tmp_path, monkeypatch):
    import invest_blog.dashboard as dashboard

    monkeypatch.setenv('TINVEST_ACCOUNT_IDS', '')
    receipt_day = date.today()
    checked = []

    def rates(day):
        checked.append(day)
        return {'date': day.isoformat(), 'rate': '75.5'}

    monkeypatch.setattr(dashboard, 'fetch_cbr_usd', rates)
    with TestClient(create_app(tmp_path / 'dashboard.db')) as client:
        body = {'day': receipt_day.isoformat(), 'symbol': 'AAPLx', 'usd': '0.2'}
        assert client.put('/api/analytics/walt-income', json=body).status_code == 403
        token = client.get('/api/editor-token').json()['token']
        headers = {'X-CSRF-Token': token}
        assert client.put('/api/analytics/walt-income', headers=headers, json=body).status_code == 200
        result = client.get('/api/analytics/income').json()
        assert result['months'][-1]['walt_rub'] == 15.1
        assert result['months'][-1]['total_rub'] == 15.1
        assert checked == [receipt_day]


def test_walt_dividend_forecast_records_once_after_issuer_rebase(tmp_path):
    from datetime import datetime, timezone
    from contextlib import closing

    store = PortfolioStore(tmp_path / 'dividends.db')
    income = WaltIncome(store)
    event = {'symbol':'AAPLx', 'event_id':'apple-q4',
             'at':'2026-12-10T01:30:00+00:00', 'net_per_unit_usd':'0.20'}
    fetch_fx = lambda day: {'rate':'80','date':day.isoformat()}
    income.sync_dividends({'upcoming':[event]}, {'AAPLX':Decimal('2')},
                          datetime(2026,12,8,tzinfo=timezone.utc), fetch_fx)
    with closing(store.connect()) as db:
        assert db.execute('SELECT COUNT(*) FROM walt_dividend_receipts').fetchone()[0] == 0
    for _ in range(2):
        income.sync_dividends({'applied':[event]}, {'AAPLX':Decimal('3')},
                              datetime(2026,12,10,2,tzinfo=timezone.utc), fetch_fx)
    with closing(store.connect()) as db:
        assert [tuple(row) for row in db.execute('SELECT usd,source FROM walt_dividend_receipts')] == [('0.40','estimated')]
    income.save(date(2026,12,10), 'AAPLX', Decimal('0.39'), fetch_fx(date(2026,12,10)))
    with closing(store.connect()) as db:
        assert [tuple(row) for row in db.execute('SELECT usd,source FROM walt_dividend_receipts')] == [('0.39','manual')]
