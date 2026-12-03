from datetime import datetime, time, timedelta, timezone
from decimal import Decimal

from invest_blog import benchmarks
from invest_blog.performance import Flow, History


def test_benchmarks_use_matching_dates_and_convert_cashflows(monkeypatch):
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start, deposit_day = end - timedelta(days=10), end - timedelta(days=5)
    def stamp(day):
        return datetime.combine(day, time(18), timezone.utc)
    history = History(
        {'account'}, {start: Decimal(10000), end: Decimal(26000)},
        [Flow(deposit_day, Decimal(5000), 'deposit', stamp(deposit_day))],
        {'account': [(start, end)]}, [], set(), {d: (stamp(d), stamp(d)) for d in (start, end)},
    )
    monkeypatch.setattr(benchmarks, 'load_history', lambda store: history)
    monkeypatch.setattr(benchmarks, 'market_series', lambda *args: {start: 100, end: 100})
    monkeypatch.setattr(benchmarks, 'fx_series', lambda *args: {
        start: Decimal(100), deposit_day: Decimal(100), end: Decimal(200),
    })

    result = benchmarks.compare(None, '1m', 'USD')
    assert result['from'] == start.isoformat()
    assert result['to'] == end.isoformat()
    assert [row['id'] for row in result['lines']] == ['portfolio', 'SPY', 'MCFTR', 'RTSI']
    assert all(row['points'][0] == [start.isoformat(), 0] for row in result['lines'])
    assert result['personal']['profit_rub'] == -20  # 130 - 100 - 50, all in USD.
    assert result['personal']['net_contributions_rub'] == 50
    assert result['personal']['twr_pct'] == -16
    assert not result['personal']['exact_twr']
    assert result['lines'][2]['return_pct'] == -50


def test_sec_aggregates_equity_rows_by_cusip_and_excludes_options():
    row = """<infoTable><nameOfIssuer>Example</nameOfIssuer><cusip>123456789</cusip>
    <value>2500</value><shrsOrPrnAmt><sshPrnamt>10</sshPrnamt>
    <sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>{}</infoTable>"""
    xml = '<informationTable xmlns="https://www.sec.gov">' + row.format('') * 2 + row.format('<putCall>Call</putCall>') + '</informationTable>'
    assert benchmarks.parse_holdings(xml, '2026-09-30') == [
        {'cusip':'123456789','name':'Example','shares':20,'value_usd':5000},
    ]
    assert benchmarks.parse_holdings(xml, '2022-12-31')[0]['value_usd'] == 5000000
