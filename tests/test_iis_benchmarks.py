from datetime import date
from types import SimpleNamespace

import pytest
import requests
from fastapi.testclient import TestClient

from invest_blog import iis_benchmarks as chart
from invest_blog.dashboard import create_app
from invest_blog.portfolio_store import PortfolioStore


def seed(store):
    with store.connect() as db:
        db.executemany('INSERT INTO portfolio_snapshots VALUES (?,?,?,?,?,?,?,?,?)', [
            (day, account, total, '0', '0', '0', total, '0', f'{day}T18:00:00+00:00')
            for day, account, total in [
                ('2026-03-02', 'iis', '100'),
                ('2026-03-03', 'iis', '150'),
                ('2026-03-04', 'iis', '165'),
                ('2026-03-02', 'other', '900'),
                ('2026-03-04', 'other', '600'),
            ]
        ])
        db.execute('INSERT INTO operation_import_ranges VALUES (?,?,?)', ('iis', '2026-03-02', '2026-03-04'))
        db.executemany('INSERT INTO broker_operations VALUES (?,?,?,?,?,?,?,?,?)', [
            (aid, '1', '2026-03-03T10:00:00+00:00', 'OPERATION_TYPE_INPUT', '50', currency, None, '{}', '2026-03-04')
            for aid, currency in [('iis', 'RUB'), ('other', 'USD')]
        ])


def public_data(start, end):
    d = date.fromisoformat
    return {
        'sp500': {d('2026-02-27'): 100, d('2026-03-02'): 105, d('2026-03-03'): 110, d('2026-03-04'): 900},
        'rtsi': {d('2026-02-27'): 200, d('2026-03-03'): 220},
        'imoex': {d('2026-02-27'): 300, d('2026-03-03'): 330},
        'usd_rub': {d('2026-02-28'): 80, d('2026-03-04'): 88},
    }


def test_comparison_uses_selected_account_cash_flows_and_previous_close(tmp_path):
    store = PortfolioStore(tmp_path / 'fixture.db')
    seed(store)
    report = chart.comparison(store, 'iis', 30, SimpleNamespace(get=public_data))
    assert report['dates'] == ['2026-03-02', '2026-03-03', '2026-03-04']
    by_key = {line['key']: line['values'] for line in report['series']}
    assert by_key == {
        'iis': [0, 0, 10], 'sp500': [0, 5, 21],
        'rtsi': [0, 0, 21], 'imoex': [0, 0, 10],
    }
    assert report['approximate']


def test_missing_operations_do_not_produce_chart_or_market_request(tmp_path):
    store = PortfolioStore(tmp_path / 'fixture.db')
    seed(store)
    with store.connect() as db:
        db.execute('DELETE FROM operation_import_ranges')
    def unexpected(*args):
        pytest.fail('market service called without a valid portfolio curve')
    report = chart.comparison(store, 'iis', 90, SimpleNamespace(get=unexpected))
    assert not report['series']
    assert 'История операций' in report['reason']


def test_missing_provider_and_stale_points_never_become_zero(tmp_path):
    store = PortfolioStore(tmp_path / 'fixture.db')
    seed(store)
    data = public_data(None, None)
    data['rtsi'] = {}
    data['imoex'] = {date(2026, 2, 23): 300}
    data['sp500'] = {date(2026, 3, 3): 110}  # cannot rebase at the end
    report = chart.comparison(store, 'iis', 90, SimpleNamespace(get=lambda *_: data))
    lines = {line['key']: line for line in report['series']}
    assert lines['iis']['values'][-1] == 10
    assert lines['rtsi']['values'] == [None] * 3 and lines['rtsi']['reason']
    assert lines['sp500']['values'] == [None] * 3 and lines['sp500']['reason']
    assert lines['imoex']['values'] == [0, 0, None] and lines['imoex']['reason']


def test_provider_formats_pagination_and_failure_isolation(monkeypatch):
    def get(url, params):
        if url == chart.FRED_URL:
            raise requests.Timeout
        if url == chart.CBR_URL:
            return SimpleNamespace(content=b'<ValCurs><Record Date="02.03.2026"><Nominal>10</Nominal><Value>800,5</Value></Record></ValCurs>')
        offset = params['start']
        columns = ['CLOSE', 'TRADEDATE', 'BOARDID']
        data = [[100 + offset, f'2026-03-0{offset+2}', 'SNDX']]
        return SimpleNamespace(json=lambda: {
            'history': {'columns': columns, 'data': data},
            'history.cursor': {'columns': ['INDEX', 'TOTAL', 'PAGESIZE'], 'data': [[offset, 2, 1]]},
        })
    monkeypatch.setattr(chart, '_get', get)
    data = chart.MarketData().get(date(2026, 3, 2), date(2026, 3, 4))
    assert not data['sp500']
    assert data['imoex'] == data['rtsi'] == {date(2026, 3, 2): 100, date(2026, 3, 3): 101}
    assert data['usd_rub'][date(2026, 3, 2)] == 80.05


def test_dashboard_entry_and_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv('TINVEST_ACCOUNT_IDS', 'iis,other')
    monkeypatch.setattr(chart.MarketData, 'get', lambda _, start, end: public_data(start, end))
    path = tmp_path / 'fixture.db'
    seed(PortfolioStore(path))
    with TestClient(create_app(path)) as client:
        page = client.get('/iis')
        assert page.status_code == 200 and 'benchmarkTitle' in page.text
        assert client.get('/static/iis-benchmarks.js').status_code == 200
        endpoint = '/api/iis-review/benchmarks'
        assert client.get(endpoint, params={'account_id': 'invalid'}).status_code == 422
        assert client.get(endpoint, params={'account_id': 'iis', 'days': 31}).status_code == 422
        response = client.get(endpoint, params={'account_id': 'iis', 'days': 30})
        assert response.status_code == 200
        assert response.json()['series'][0]['values'] == [0, 0, 10]
