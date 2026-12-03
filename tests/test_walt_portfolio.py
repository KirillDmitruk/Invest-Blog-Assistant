"""Manual holdings must not fabricate values or alter brokerage history."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import uuid

from fastapi.testclient import TestClient
import pytest

from invest_blog.dashboard import create_app
from invest_blog import bybit_portfolio, capital_live
from invest_blog.tinvest import TInvestError
from invest_blog.walt_portfolio import WaltPortfolio, now


@pytest.fixture
def context(tmp_path, monkeypatch):
    monkeypatch.setenv('TINVEST_ACCOUNT_IDS', '')
    path = tmp_path / 'app.db'
    with TestClient(create_app(path)) as client:
        headers = {'X-CSRF-Token': client.get('/api/editor-token').json()['token']}
        yield client, headers, WaltPortfolio(path)


def position(**fields):
    return dict(symbol='BTC', name='Bitcoin', kind='crypto', quantity='0.1',
                unit_price_usd='60000', valued_on=now().date().isoformat(), **fields)


def add(client, headers, **overrides):
    payload = position()
    payload.update(overrides)
    response = client.post('/api/assets/walt', headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def seed_broker(store, account='a', day='2026-11-10', total='10000'):
    with store.connect() as db:
        db.execute('''INSERT INTO portfolio_snapshots
            (account_id,day,total_rub,bonds_rub,shares_rub,etf_rub,cash_rub,other_rub,captured_at)
            VALUES(?,?,?,?,'0','0','0','0',?)''', (account, day, total, total, day+'T12:00:00+00:00'))


def set_fx(client, headers, rate='100', revision=0):
    return client.put('/api/assets/fx', headers=headers,
                      json={'rate': rate, 'as_of': now().date().isoformat(), 'revision': revision})


def test_empty_and_missing_values_do_not_look_like_complete_zero(context):
    client, headers, store = context
    result = client.get('/api/assets/overview').json()
    assert result['combined']['total_rub'] is None
    assert result['walt']['total_usd'] is None
    assert result['broker']['total_rub'] is None
    assert client.get('/api/assets/history').json() == []
    add(client, headers, unit_price_usd=None)
    result = client.get('/api/assets/overview').json()
    assert result['walt']['missing_prices'] == ['BTC']
    assert result['walt']['total_usd'] is None
    assert result['combined']['complete'] is False
    assert result['return_pct'] is None


def test_combines_latest_snapshot_of_each_account_without_double_counting(context):
    client, headers, store = context
    seed_broker(store, 'a', '2026-11-10', '10000')
    seed_broker(store, 'a', '2026-11-11', '12000')
    seed_broker(store, 'b', '2026-11-10', '3000')
    add(client, headers)
    assert set_fx(client, headers).status_code == 200
    result = client.get('/api/assets/overview').json()
    assert result['broker']['total_rub'] == '15000.00'
    assert result['walt']['total_usd'] == '6000.00'
    assert result['combined']['total_rub'] == '615000.00'
    assert result['combined']['total_usd'] == '6150.00'
    assert len(result['broker']['accounts']) == 2
    assert any('разные даты' in text for text in result['warnings'])
    assert sum(Decimal(x['value_rub']) for x in result['allocation']) == Decimal('615000')
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM portfolio_snapshots').fetchone()[0] == 3


def test_configured_accounts_exclude_old_accounts_and_report_missing(context, monkeypatch):
    client, headers, store = context
    seed_broker(store, 'a')
    seed_broker(store, 'old', total='100000000')
    monkeypatch.setenv('TINVEST_ACCOUNT_IDS', 'a,missing')
    result = client.get('/api/assets/overview').json()
    assert result['broker']['known_total_rub'] == '10000.00'
    assert result['broker']['missing_accounts'] == ['missing']
    assert result['broker']['total_rub'] is None


def test_zero_price_is_explicit_and_usdt_is_not_assumed_equal_to_usd(context):
    client, headers, store = context
    add(client, headers, symbol='USDT', kind='stablecoin', quantity='100', unit_price_usd='0.98')
    add(client, headers, symbol='OLD', quantity='1', unit_price_usd='0')
    result = client.get('/api/assets/overview').json()
    assert result['walt']['total_usd'] == '98.00'
    assert result['walt']['missing_prices'] == []
    assert result['combined']['total_rub'] is None


def test_token_ticker_is_preserved_and_duplicate_is_rejected(context):
    client, headers, store = context
    record = add(client, headers, symbol='SPYx', kind='tokenized_etf')
    assert record['symbol'] == 'SPYx'
    assert client.post('/api/assets/walt', headers=headers,
                       json={**position(), 'symbol':'spyX'}).status_code == 409
    add(client, headers, symbol='SPY', kind='other')
    assert len(client.get('/api/assets/overview').json()['positions']) == 2


def test_revisions_and_immutable_history_survive_update_delete_recreate(context):
    client, headers, store = context
    record = add(client, headers)
    endpoint = '/api/assets/walt/'+str(record['id'])
    fields = {**position(), 'quantity':'0.2', 'revision':record['revision']}
    assert client.put(endpoint, headers=headers, json=fields).status_code == 200
    assert client.put(endpoint, headers=headers, json=fields).status_code == 409
    assert client.request('DELETE', endpoint, headers=headers, json={'revision':1}).status_code == 409
    history = client.get('/api/assets/history').json()
    assert len(history) == 2
    assert history[-1]['walt']['total_usd'] == '6000.00'
    assert history[0]['walt']['total_usd'] == '12000.00'
    assert client.request('DELETE', endpoint, headers=headers, json={'revision':2}).status_code == 204
    assert client.get('/api/assets/overview').json()['positions'] == []
    replacement = add(client, headers)
    assert replacement['id'] != record['id']
    assert len(client.get('/api/assets/history').json()) == 4


@pytest.mark.parametrize('overrides', [
    {'quantity':'0'}, {'quantity':'-1'}, {'quantity':'NaN'}, {'quantity':'Infinity'},
    {'quantity':'1000000000001'}, {'quantity':'0.0000000000000000001'},
    {'unit_price_usd':'-1'}, {'unit_price_usd':'NaN'}, {'cost_usd':'-1'},
    {'kind':'stock'}, {'symbol':'<script>'}, {'symbol':' '}, {'name':' '},
])
def test_invalid_positions_are_rejected_without_history(context, overrides):
    client, headers, store = context
    assert client.post('/api/assets/walt', headers=headers, json={**position(), **overrides}).status_code == 422
    assert store.history() == []


def test_future_date_is_rejected(context):
    client, headers, store = context
    future = (now().date()+timedelta(days=1)).isoformat()
    assert client.post('/api/assets/walt', headers=headers, json={**position(),'valued_on':future}).status_code == 422
    assert client.put('/api/assets/fx', headers=headers, json={'rate':'100','as_of':future,'revision':0}).status_code == 422


def test_decimal_precision_and_fx_revision(context):
    client, headers, store = context
    add(client, headers, quantity='0.123456789123456789', unit_price_usd='123.456789123456789')
    assert set_fx(client, headers, '90.1234567890').status_code == 200
    assert set_fx(client, headers, '100', revision=0).status_code == 409
    result = client.get('/api/assets/overview').json()
    assert result['positions'][0]['quantity'] == '0.123456789123456789'
    assert result['fx']['usd_rub'] == '90.1234567890'
    assert result['walt']['total_usd'] == '15.24'


def test_writes_require_csrf_and_same_origin(context):
    client, headers, store = context
    for path, method, payload in [('/walt','POST',position()),('/fx','PUT',{'rate':'100','as_of':now().date().isoformat(),'revision':0}),
                                   ('/fx/cbr','POST',{'revision':0}),('/snapshot','POST',{})]:
        assert client.request(method, '/api/assets'+path, json=payload).status_code == 403
        assert client.request(method, '/api/assets'+path, headers={**headers,'Origin':'https://evil.example'},json=payload).status_code == 403
    assert store.history() == []


def test_cbr_failure_keeps_previous_rate_and_reading_never_refreshes_it(context, monkeypatch):
    client, headers, store = context
    assert set_fx(client, headers).status_code == 200
    calls = []
    def unavailable():
        calls.append(1)
        raise ConnectionError('offline')
    monkeypatch.setattr('invest_blog.walt_routes.fetch_cbr_usd', unavailable)
    assert client.get('/api/assets/overview').status_code == 200
    assert calls == []
    assert client.post('/api/assets/fx/cbr', headers=headers, json={'revision':1}).status_code == 503
    assert calls == [1]
    assert store.summary()['fx']['usd_rub'] == '100'
    assert len(store.history()) == 1


def test_cbr_explicit_update_and_manual_snapshot(context, monkeypatch):
    client, headers, store = context
    monkeypatch.setattr('invest_blog.walt_routes.fetch_cbr_usd',
                        lambda: {'rate':'95.5','date':now().date().isoformat()})
    assert client.post('/api/assets/fx/cbr', headers=headers, json={'revision':0}).status_code == 200
    assert store.summary()['fx']['source'] == 'cbr'
    assert client.post('/api/assets/snapshot', headers=headers, json={}).status_code == 201
    assert len(store.history()) == 2
    assert client.get('/static/assets.js').status_code == 200


def test_manual_capital_with_dated_broker_estimate_and_blocked_assets(context):
    client, headers, store = context
    today = now().date()
    date_string = today.isoformat()
    seed_broker(store, day=(today-timedelta(days=1)).isoformat(), total='13500')
    assert set_fx(client, headers, rate='100').status_code == 200
    for source, name, currency, value in [
        ('sber', 'Брокерский счёт', 'RUB', '9000'),
        ('tinvest', 'Т-Инвестиции', 'RUB', '15000'),
        ('walt_crypto', 'Крипта Walt', 'USD', '30'),
        ('walt_other', 'Прочие активы Walt', 'USD', '40'),
        ('bybit', 'Bybit', 'USD', '5'),
        ('cifra', 'Cifra', 'USD', '15'),
        ('other', 'Заблокированные акции', 'RUB', '3000'),
    ]:
        response = client.post('/api/assets/manual', headers=headers, json=dict(
            source=source, name=name, currency=currency, value=value, valued_on=date_string,
            locked=source=='other'))
        assert response.status_code == 201, response.text
    result = client.get('/api/assets/overview').json()
    assert result['combined'] == {
        'complete': True, 'total_rub': '36000.00', 'total_usd': '360.00',
        'locked_rub': '3000.00', 'available_rub': '33000.00', 'available_usd': '330.00',
    }
    assert result['broker']['manual_date'] == date_string
    assert result['walt']['total_usd'] == '70.00'
    add(client, headers, unit_price_usd=None)
    result = client.get('/api/assets/overview').json()
    assert result['positions'][0]['included'] is False
    assert result['combined']['total_rub'] == '36000.00'
    assert len(result['allocation']) == 7
    seed_broker(store, day=date_string, total='17000')
    result = client.get('/api/assets/overview').json()
    assert result['broker']['manual_date'] is None
    assert next(row for row in result['manual'] if row['source']=='tinvest')['included'] is False
    assert result['combined']['total_rub'] == '38000.00'
    assert client.get('/api/assets/history').json()[1]['combined']['total_rub'] == '36000.00'


def test_manual_pnl_without_purchase_price_and_revisions(context):
    client, headers, _ = context
    endpoint = '/api/assets/manual'
    payload = dict(source='bybit', name='Bitcoin', currency='USD', value='90',
                   valued_on=now().date().isoformat(), pnl_pct='-10')
    assert client.post(endpoint, json=payload).status_code == 403
    first = client.post(endpoint, headers=headers, json=payload)
    assert first.status_code == 201
    row, = client.get('/api/assets/overview').json()['manual']
    assert (row['estimated_cost'], row['display_pnl_amount']) == ('100.00', '-10.00')
    assert client.get('/api/assets/overview').json()['combined']['total_rub'] is None
    endpoint += f"/{row['id']}"
    revision = row['revision']
    response = client.put(endpoint, headers=headers, json={
        **payload, 'pnl_pct': None, 'pnl_amount': '15', 'revision': revision})
    assert response.status_code == 200
    row, = client.get('/api/assets/overview').json()['manual']
    assert (row['estimated_cost'], row['display_pnl_amount']) == ('75.00', '15.00')
    assert client.request('DELETE', endpoint, headers=headers, json={'revision':revision}).status_code == 409
    assert client.request('DELETE', endpoint, headers=headers, json={'revision':row['revision']}).status_code == 204
    assert client.get('/api/assets/overview').json()['manual'] == []
    for pnl in ({'pnl_pct': '-101'}, {'pnl_pct': '-100'}, {'pnl_pct': None, 'pnl_amount': '91'},
                {'pnl_amount': '2'}):
        assert client.post('/api/assets/manual', headers=headers,
                           json={**payload, **pnl}).status_code == 422


def test_multi_asset_wallet_groups_and_native_usdt(context):
    client, headers, _ = context
    add(client, headers, unit_price_usd=None)
    assert set_fx(client, headers).status_code == 200
    day = now().date().isoformat()
    for source, name, currency, value in [
        ('walt_crypto', 'BTC', 'USD', '10'),
        ('walt_crypto', 'ETH', 'USD', '20'),
        ('walt_other', 'SPYx', 'USD', '35'),
        ('cifra', 'BTC', 'USDT', '40'),
    ]:
        response = client.post('/api/assets/manual', headers=headers, json={
            'source': source, 'name': name, 'currency': currency, 'value': value,
            'pnl_amount': '-2', 'valued_on': day,
        })
        assert response.status_code == 201
    result = client.get('/api/assets/overview').json()
    assert result['positions'][0]['included'] is False
    assert result['walt']['total_usd'] == '65.00'
    assert result['combined']['total_rub'] == '10500.00'
    cifra = next(row for row in result['allocation'] if row['group']=='cifra')
    assert (cifra['currency'], cifra['value_native'], cifra['pnl_amount']) == ('USDT','40.00','-2.00')
    assert not any('1 USDT' in warning for warning in result['warnings'])


def test_bybit_signed_refresh_replaces_manual_total_and_keeps_last_success(context, monkeypatch, tmp_path):
    client, headers, _ = context
    url = '/api/assets/bybit/refresh'
    assert client.post(url).status_code == 403
    env_file = tmp_path / '.env'
    monkeypatch.setattr(bybit_portfolio, 'ENV_FILE', env_file)
    monkeypatch.delenv('BYBIT_API_KEY', raising=False)
    assert client.post(url, headers=headers).status_code == 409
    env_file.write_text('BYBIT_API_KEY=unit-key\nBYBIT_API_SECRET=unit-secret\n', encoding='utf-8')
    assert set_fx(client, headers).status_code == 200
    fallback = client.post('/api/assets/manual', headers=headers, json={
        'source':'bybit','name':'Ручной ввод','currency':'USD','value':'15',
        'valued_on':now().date().isoformat()})
    assert fallback.status_code == 201
    calls = []
    read_only = 0

    class Response:
        status_code = 200
        def __init__(self, result):
            self.result = result
        def json(self):
            return {'retCode':0,'result':self.result}

    def fake_get(endpoint, *, headers, timeout, allow_redirects):
        calls.append(endpoint)
        query = endpoint.partition('?')[2]
        signed = headers['X-BAPI-TIMESTAMP']+'unit-key'+headers['X-BAPI-RECV-WINDOW']+query
        expected = hmac.new(b'unit-secret', signed.encode(), hashlib.sha256).hexdigest()
        assert headers['X-BAPI-SIGN'] == expected and not allow_redirects
        if endpoint.endswith('/v5/user/query-api'):
            return Response({'readOnly':read_only})
        assert endpoint == 'https://api.bybit.com/v5/asset/asset-overview?valuationCurrency=USD'
        return Response({'totalEquity':'21.55','list':[{
            'accountType':'FundingAccount','valuationCurrency':'USD','totalEquity':'21.55'}]})

    monkeypatch.setattr(bybit_portfolio.requests, 'get', fake_get)
    assert client.post(url, headers=headers).status_code == 503
    assert len(calls) == 1
    assert client.get('/api/assets/overview').json()['combined']['total_usd'] == '15.00'
    read_only = 1
    assert client.post(url, headers=headers).status_code == 200
    result = client.get('/api/assets/overview').json()
    assert len(calls) == 3
    assert result['combined']['total_usd'] == '21.55'
    assert result['manual'][0]['included'] is False
    assert result['bybit']['accounts'][0]['name'] == 'FundingAccount'
    assert 'unit-key' not in str(result) and 'unit-secret' not in str(result)
    read_only = 0
    assert client.post(url, headers=headers).status_code == 503
    assert client.get('/api/assets/overview').json()['combined']['total_usd'] == '21.55'


def test_live_walt_quotes_reprice_position_without_changing_cost(context, monkeypatch):
    client, headers, store = context
    at = now().replace(microsecond=0)
    response = client.post('/api/assets/manual', headers=headers, json={
        'source': 'walt_crypto', 'name': 'BTC', 'currency': 'USD',
        'value': '90', 'pnl_amount': '-10', 'valued_on': at.date().isoformat(),
        'quote_symbol': 'btc', 'anchor_price_usd': '180',
    })
    assert response.status_code == 201
    before = client.get('/api/assets/overview').json()
    assert before['manual'][0]['estimated_cost'] == '100.00'
    stale = {'price_usd': '10', 'as_of': (at-timedelta(days=2)).isoformat()}
    store.save_walt_quotes({'BTC': stale})
    assert client.get('/api/assets/overview').json()['walt']['total_usd'] == '90.00'
    seen = []
    def quotes(symbols):
        seen.extend(symbols)
        return {'BTC': {'price_usd':'240', 'as_of':at.isoformat()}}
    monkeypatch.setattr(capital_live, 'market_quotes', quotes)
    endpoint = '/api/assets/walt/quotes/refresh'
    assert client.post(endpoint).status_code == 403
    assert client.post(endpoint, headers=headers).status_code == 200
    assert client.post(endpoint, headers=headers).json()['status'] == 'cached'
    assert seen == list(capital_live.WALT_PURCHASE_SYMBOLS)
    store.save_walt_quotes({'BTC': stale})
    updated = client.get('/api/assets/overview').json()
    row = updated['manual'][0]
    assert row['value'] == '90' and row['estimated_cost'] == '100.00'
    assert row['average_cost_usd'] == '200.000000'
    assert row['display_pnl_amount'] == '20.00' and row['display_pnl_pct'] == '20.00'
    assert row['quote']['price_usd'] == '240'
    assert updated['walt']['total_usd'] == '120.00' and updated['walt']['fresh_quotes'] == 1


def test_broker_uses_configured_accounts_and_never_substitutes_manual_amount(context, monkeypatch):
    client, headers, store = context
    endpoint = '/api/assets/tinvest/refresh'
    today = now()
    assert client.post('/api/assets/manual', headers=headers, json={
        'source':'tinvest','name':'Ручная оценка','currency':'RUB','value':'7000',
        'valued_on':today.date().isoformat()}).status_code == 201
    seed_broker(store, 'a', (today.date()-timedelta(days=1)).isoformat(), total='8000')
    monkeypatch.setenv('TINVEST_ACCOUNT_IDS', 'a')
    monkeypatch.setenv('TINVEST_TOKEN', 'local-test-token')
    assert client.post(endpoint).status_code == 403
    assert client.get('/api/assets/overview').json()['broker']['total_rub'] == '8000.00'
    def read(*args):
        raise TInvestError('local-test-token')
    monkeypatch.setattr(capital_live,'broker_snapshot',read)
    response = client.post(endpoint, headers=headers)
    assert response.status_code == 503 and 'local-test-token' not in response.text
    monkeypatch.setattr('invest_blog.walt_routes.monotonic', lambda: 10**12)
    def good(token, ids, local_tz):
        assert token == 'local-test-token' and ids == ('a',)
        return [{'account_id':'a','total_rub':'8999','bonds_rub':'8999','shares_rub':'0','etf_rub':'0',
                 'cash_rub':'0','day':today.date().isoformat(),'captured_at':today.isoformat()}]
    monkeypatch.setattr(capital_live,'broker_snapshot',good)
    assert client.post(endpoint, headers=headers).status_code == 200
    result = client.get('/api/assets/overview').json()
    assert result['broker']['total_rub'] == '8999.00'
    assert result['broker']['accounts'][0]['source'] == 'api'
    assert result['manual'][0]['included'] is False
    with store.connect() as db:
        assert db.execute('SELECT total_rub FROM portfolio_snapshots').fetchone()[0] == '8000'


def test_market_references_use_exact_ids_and_provider_time():
    at = datetime(2026,11,30,12,tzinfo=timezone.utc)
    class Reply:
        def raise_for_status(self):
            pass
        def json(self):
            return {'the-open-network':{'usd':'1.2','last_updated_at':int(at.timestamp())},
                    'spacex-xstocks':{'usd':'33','last_updated_at':int(at.timestamp())},
                    'lighter':{'usd':'7','last_updated_at':int(at.timestamp())+3600}}
    def get(url, *, params, timeout):
        assert params['ids']=='lighter,spacex-xstocks,the-open-network'
        return Reply()
    result = capital_live.market_quotes(['GRAM','SPCXX','LIT','UNKNOWN'],get=get,clock=at)
    assert result == {'GRAM':{'price_usd':'1.2','as_of':at.isoformat()},
                      'SPCXX':{'price_usd':'33','as_of':at.isoformat()}}


def test_walt_cash_changes_portfolio_once_and_can_be_allocated(context):
    client, headers, store = context
    endpoint = '/api/assets/walt/movements'
    at = now().date()
    assert set_fx(client, headers).status_code == 200
    add(client, headers, symbol='BTC', quantity='1', unit_price_usd='100')
    before = client.get('/api/assets/overview').json()
    assert before['walt']['total_usd'] == '100.00'

    def post(kind, amount, **fields):
        payload = {'request_id':str(uuid.uuid4()), 'kind':kind, 'amount_usdt':amount,
                   'occurred_on':at.isoformat(), **fields}
        return client.post(endpoint,headers=headers,json=payload)

    operation = dict(request_id=str(uuid.uuid4()), kind='deposit', amount_usdt='70',
                     occurred_on=at.isoformat(), note='На счёт')
    assert client.post(endpoint,json=operation).status_code == 403
    first = client.post(endpoint,headers=headers,json=operation)
    assert first.status_code == 201
    deposit_id = first.json()['id']
    capital = client.get('/api/analytics/capital').json()
    assert capital['total_rub'] == '17000.00'
    assert capital['composition']['cash'] == '7000.00'
    assert capital['history'][-1] == {'day': at.isoformat(), 'total': '17000.00'}
    assert store.report_points()[at.strftime('%Y-%m')]['capital_rub'] == '17000.00'
    retry = client.post(endpoint,headers=headers,json=operation)
    assert retry.json()['id'] == deposit_id
    assert client.post(endpoint,headers=headers,json={**operation,'amount_usdt':'71'}).status_code == 409

    assert post('deposit','90',reflected=True).status_code == 201
    assert post('withdrawal','71').status_code == 409
    buy = post('purchase','30')
    assert buy.status_code == 201
    assert post('withdrawal','10',occurred_on=(at-timedelta(days=1)).isoformat()).status_code == 409
    view = client.get('/api/assets/overview').json()
    assert view['walt']['total_usd'] == '140.00'
    assert view['combined']['total_rub'] == '14000.00'
    assert view['walt']['cash']['balance_usdt'] == '40.00'
    assert view['walt']['cash']['deposits_usdt'] == '160.00'
    assert len(view['walt']['cash']['movements']) == 3
    cash = next(row for row in view['allocation'] if row['group']=='walt_cash')
    assert (cash['market'],cash['value_rub']) == ('cash','4000.00')
    assert client.delete(f'{endpoint}/{deposit_id}',headers=headers).status_code == 409
    assert client.delete(f"{endpoint}/{buy.json()['id']}",headers=headers).status_code == 204
    assert client.delete(f'{endpoint}/{deposit_id}',headers=headers).status_code == 204
    assert client.post(endpoint,headers=headers,json=operation).status_code == 409
    assert client.get('/api/assets/overview').json()['walt']['total_usd'] == '100.00'
    assert post('deposit','0.001').status_code == 422

    assert post('deposit', '2').status_code == 201
    assert post('balance', '8.32').status_code == 201
    assert post('purchase', '3').status_code == 201
    assert post('purchase', '5.33').status_code == 409
    view = client.get('/api/assets/overview').json()
    assert view['walt']['cash']['balance_usdt'] == '5.32'
    assert view['walt']['cash']['deposits_usdt'] == '92.00'
    assert view['walt']['total_usd'] == '105.32'


def test_exchange_tracking_reprices_rubles_and_replaces_the_bybit_total(context, monkeypatch):
    client, headers, store = context
    clock = now()
    assert set_fx(client, headers, '100').status_code == 200
    day = clock.date().isoformat()
    endpoint = '/api/assets/manual'
    for fields in (
        {'source':'binance', 'name':'BNB', 'currency':'RUB', 'value':'1000', 'quantity':'0.02',
         'quote_symbol':'BNB', 'pnl_amount':'250'},
        {'source':'bybit', 'name':'Криптовалюта Bybit', 'currency':'USD', 'value':'27'},
        {'source':'bybit', 'name':'PYTH', 'currency':'USD', 'value':'5', 'quantity':'10', 'quote_symbol':'PYTH'},
    ):
        response = client.post(endpoint, headers=headers, json={**fields, 'valued_on':day})
        assert response.status_code == 201, response.text
    store.save_bybit({'captured_at':clock.isoformat(), 'total_usd':'80', 'accounts':[]})
    before = client.get('/api/assets/overview').json()
    assert before['combined']['total_rub'] == '1500.00'
    assert before['bybit'] is None
    assert next(row for row in before['manual'] if row['name']=='Криптовалюта Bybit')['included'] is False

    def quotes(symbols):
        assert set(symbols) == {'PYTH', *capital_live.WALT_PURCHASE_SYMBOLS}
        return {'BNB':{'price_usd':'600', 'as_of':clock.isoformat()},
                'PYTH':{'price_usd':'0.6', 'as_of':clock.isoformat()}}

    monkeypatch.setattr(capital_live, 'market_quotes', quotes)
    assert client.post('/api/assets/quotes/refresh', headers=headers).status_code == 200
    view = client.get('/api/assets/overview').json()
    assert view['combined']['total_rub'] == '1800.00'
    assert view['walt']['tracked'] == 0
    positions = {row['symbol']:row for row in view['allocation']}
    bnb = positions['BNB']
    assert (bnb['group'], bnb['market'], bnb['value_native'], bnb['pnl_amount']) == ('binance', 'crypto', '1200.00', '450.00')
    assert Decimal(bnb['average_cost_rub']) == Decimal('37500')
    assert Decimal(bnb['quote']['price_rub']) == Decimal('60000')
    assert positions['PYTH']['pnl_amount'] is None
    assert positions['PYTH']['change_from_snapshot_pct'] == '20.00'


def test_same_holdings_roll_up_to_markets_and_readable_review(context):
    client, headers, store = context
    seed_broker(store, account='a', total='5000')
    assert set_fx(client, headers).status_code == 200
    for source, name, currency, value, locked, symbol in [
        ('sber','Сбер · ПДС','RUB','3000',False,None),
        ('other','NVDA-RM · Nvidia','RUB','2000',True,None),
        ('walt_other','SPYx','USD','20',False,None),
        ('walt_crypto','XAUT · золото','USD','10',False,'XAUT'),
        ('walt_crypto','BTC','USD','5',False,'BTC'),
        ('cifra','BTC','USDT','10',False,None),
    ]:
        response = client.post('/api/assets/manual', headers=headers, json={
            'source':source, 'name':name, 'currency':currency,'value':value,'locked':locked,
            'valued_on':now().date().isoformat(),'quote_symbol':symbol,
            'quantity':'0.5' if symbol else None,
        })
        assert response.status_code == 201
    result = client.get('/api/assets/overview').json()
    assert {row['market'] for row in result['allocation']} == {
        'russia', 'international', 'crypto', 'gold', 'savings'}
    assert sum(Decimal(row['value_rub']) for row in result['allocation']) == Decimal(result['combined']['total_rub'])
    review = [row['text'] for row in result['balance_review']]
    assert any('BTC' in text for text in review)
    assert any('заблокированных' in text and 'долгосрочных' in text for text in review)


def test_tgld_is_gold_in_saved_and_live_valuations_without_double_counting(context, monkeypatch):
    client, headers, store = context
    today = now()
    day = (today.date()-timedelta(days=1)).isoformat()
    seed_broker(store, 'a', day, total='1500')
    with store.connect() as db:
        db.execute("UPDATE portfolio_snapshots SET bonds_rub='500',etf_rub='1000' WHERE account_id='a'")
        db.execute('INSERT INTO position_snapshots VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (day,'a','fund-a','Золото','TGLD@','etf','10','60','RUB',None,None))
    assert set_fx(client, headers).status_code == 200
    add(client, headers, symbol='XAUT', quantity='0.01', unit_price_usd='100')

    def amounts():
        view = client.get('/api/assets/overview').json()
        rows = view['allocation']
        return {row['asset_class']: row['value_rub'] for row in rows if row['source']=='tinvest'}, view

    components, view = amounts()
    assert components == {'bonds':'500.00','etf':'400.00','gold':'600.00'}
    assert sum(Decimal(r['value_rub']) for r in view['allocation'] if r['market']=='gold') == Decimal('700.00')
    assert view['combined']['total_rub'] == '1600.00'

    def rub(value):
        return {'units':str(value), 'currency':'rub'}

    class Api:
        session = type('Session', (), {'close':lambda self: None})()
        def __init__(self, token, local_tz):
            pass
        def portfolio(self, account_id):
            return {'totalAmountPortfolio':rub(1600),'totalAmountBonds':rub(500),'totalAmountEtf':rub(1100),
                    'positions':[{'instrumentType':'etf','instrumentUid':capital_live.GOLD_ETF_UID,
                                  'quantity':{'units':'10'},'currentPrice':rub(70)},
                                 {'instrumentType':'etf','ticker':'TMON@',
                                  'quantity':{'units':'4'},'currentPrice':rub(100)}]}

    monkeypatch.setattr(capital_live, 'TInvest', Api)
    store.save_live_broker(capital_live.broker_snapshot('test',('a',),today.tzinfo))
    components, view = amounts()
    assert components == {'bonds':'500.00','etf':'400.00','gold':'700.00'}
    assert view['combined']['total_rub'] == '1700.00'
    assert sum(Decimal(r['value_rub']) for r in view['allocation']) == Decimal('1700.00')
