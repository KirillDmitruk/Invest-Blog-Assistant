"""Historical market benchmarks and Berkshire disclosure data."""
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
import json
import math
import os
import re
from statistics import stdev
from time import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from .performance import evaluate, load_history, _months_before

SEC = 'https://data.sec.gov'
ARCHIVE = 'https://www.sec.gov/Archives/edgar/data/1067983'
CIK = 'CIK0001067983'
MARKETS = {
    'BRK.B': ('Berkshire Hathaway · BRK.B', 'USD', 'https://finance.yahoo.com/quote/BRK-B/history/'),
    'SPY': ('S&P 500 · SPY с выплатами', 'USD', 'https://finance.yahoo.com/quote/SPY/history/'),
    'IMOEX': ('Индекс Мосбиржи', 'RUB', 'https://www.moex.com/en/index/IMOEX'),
    'MCFTR': ('Мосбиржа · полная доходность', 'RUB', 'https://www.moex.com/en/index/MCFTR'),
    'RTSI': ('РТС', 'USD', 'https://www.moex.com/en/index/RTSI'),
}
PERIODS = {'1m':1,'3m':3,'6m':6,'1y':12,'3y':36,'5y':60,'max':None}


@dataclass(frozen=True)
class Response:
    content: bytes

    def json(self):
        return json.loads(self.content)

    @property
    def text(self):
        return self.content.decode('utf-8')


def get(url, params=None, *, sec=False):
    agent = os.getenv('SEC_EDGAR_USER_AGENT', 'Invest-Blog-Assistant github.com/KirillDmitruk/Invest-Blog-Assistant')
    if params:
        url += '?' + urlencode(params)
    request = Request(url, headers={'User-Agent': agent if sec else 'Mozilla/5.0'})
    with urlopen(request, timeout=8) as response:
        return Response(response.read())


def positive(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


@lru_cache(maxsize=32)
def market_series(symbol, start, end, cache_hour):
    if symbol in ('BRK.B', 'SPY'):
        ticker = 'BRK-B' if symbol == 'BRK.B' else symbol
        params = {'period1': int(datetime.combine(start, datetime.min.time(), timezone.utc).timestamp()),
                  'period2': int(datetime.combine(end + timedelta(days=1), datetime.min.time(), timezone.utc).timestamp()),
                  'interval': '1d'}
        for host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
            try:
                result = get(f'https://{host}/v8/finance/chart/{ticker}', params).json()['chart']['result'][0]
                prices = result['indicators']['adjclose'][0]['adjclose']
                return {datetime.fromtimestamp(t, timezone.utc).date(): v
                        for t, v in zip(result['timestamp'], prices, strict=True) if positive(v)}
            except (OSError, ValueError, TypeError, KeyError, IndexError):
                continue
        raise ValueError('Yahoo Finance unavailable')
    rows = {}
    url = f'https://iss.moex.com/iss/history/engines/stock/markets/index/securities/{symbol}.json'
    offset = 0
    for _ in range(100):
        data = get(url, {'from':start.isoformat(), 'till':end.isoformat(), 'start':offset,
                         'iss.only':'history,history.cursor'}).json()
        table = data['history']
        for values in table['data']:
            row = dict(zip(table['columns'], values))
            if positive(row['CLOSE']):
                rows[date.fromisoformat(row['TRADEDATE'])] = row['CLOSE']
        cursor = data['history.cursor']['data']
        if not cursor or not table['data']:
            return rows
        index, total, page = cursor[0]
        if index + page >= total:
            return rows
        offset = index + page
    raise ValueError('MOEX pagination incomplete')


@lru_cache(maxsize=16)
def fx_series(start, end, cache_hour):
    doc = ElementTree.fromstring(get('https://www.cbr.ru/scripts/XML_dynamic.asp', {
        'date_req1':(start-timedelta(days=14)).strftime('%d/%m/%Y'),
        'date_req2':end.strftime('%d/%m/%Y'), 'VAL_NM_RQ':'R01235'}).content)
    rates = {datetime.strptime(r.attrib['Date'], '%d.%m.%Y').date():
             Decimal(r.findtext('Value').replace(',', '.')) / Decimal(r.findtext('Nominal'))
             for r in doc.findall('Record')}
    if not rates or any(not v.is_finite() or v <= 0 for v in rates.values()):
        raise ValueError('FX unavailable')
    return rates


def asof(series, dates, day, *, max_age=7):
    n = bisect_right(dates, day)
    if n and (day - dates[n-1]).days <= max_age:
        return series[dates[n-1]]
    return None


def metrics(points, daily=False):
    peak = points[0][1]
    drawdown = 0
    changes = []
    for index, (_, value) in enumerate(points):
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
        if index:
            changes.append(value / points[index-1][1] - 1)
    days = (points[-1][0] - points[0][0]).days
    ratio = points[-1][1] / points[0][1]
    return {'return_pct': (ratio - 1)*100, 'drawdown_pct':drawdown*100,
            'cagr_pct': (ratio**(365.2425/days)-1)*100 if days >= 365 else None,
            'volatility_pct': stdev(changes)*math.sqrt(252)*100 if daily and len(changes) >= 20 else None}


def market_result(points, *, daily=False):
    base = points[0][1]
    return {'points':[[d.isoformat(), round((v/base-1)*100, 5)] for d,v in points], **metrics(points,daily)}


def portfolio_history(history, start, end, rate):
    values = {d:v/rate(d) for d,v in history.valuations.items() if start <= d <= end}
    flows = [f._replace(value=f.value/rate(f.day)) for f in history.flows if start <= f.day <= end]
    return replace(history, valuations=values, flows=flows)


def compare(store, period, currency, *, berkshire=False, price_index=False):
    now = datetime.now(timezone.utc)
    end = now.date()
    history = None if berkshire else load_history(store)
    if history and history.valuations:
        end = min(end, max(history.valuations))
    if berkshire and period == 'max':
        start = date(1996, 5, 9)
    elif PERIODS[period]:
        start = _months_before(end, PERIODS[period])
    else:
        start = min(history.valuations, default=end-timedelta(days=365))
    symbols = ('BRK.B','SPY') if berkshire else ('SPY','IMOEX' if price_index else 'MCFTR','RTSI')
    hour = int(time() // 3600)
    market_start = start-timedelta(days=7)
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {symbol:pool.submit(market_series,symbol,market_start,end,hour) for symbol in symbols}
        fx_future = pool.submit(fx_series,market_start,end,hour) if not berkshire else None
        market = {}
        for symbol,future in futures.items():
            try:
                market[symbol] = future.result()
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                market[symbol] = {}
        try:
            fx = fx_future.result() if fx_future else {}
        except (OSError, ValueError, ElementTree.ParseError, ArithmeticError):
            fx = {}
    fx_days = sorted(fx)

    def rate(day):
        value = asof(fx, fx_days, day, max_age=14)
        if value is None:
            raise ValueError('Нет курса ЦБ на нужную дату')
        return value

    converted = {}
    for symbol in symbols:
        native = MARKETS[symbol][1]
        values = market[symbol]
        if native != currency:
            adjusted = {}
            for day, value in values.items():
                try:
                    fx_value = float(rate(day))
                except ValueError:
                    continue
                adjusted[day] = value * fx_value if currency == 'RUB' else value / fx_value
            values = adjusted
        if values:
            converted[symbol] = values
    first = max([start] + [min(values) for values in converted.values()])
    last = min([end] + [max(values) for values in converted.values()])
    broker_days = sorted(d for d in history.valuations if first <= d <= last) if history else []
    if len(broker_days) > 1:
        first, last = broker_days[0], broker_days[-1]
    elif converted:
        first = max(min(d for d in values if d >= first)
                    for values in converted.values() if max(values) >= first)
    lines = []
    for symbol in symbols:
        label, _, url = MARKETS[symbol]
        values = converted.get(symbol, {})
        days = sorted(values)
        boundaries = [asof(values, days, day) for day in (first,last)]
        line = {'id':symbol, 'label':label, 'url':url}
        if first < last and all(boundaries):
            points = [(first,boundaries[0])] + [(d,values[d]) for d in days if first < d < last] + [(last,boundaries[1])]
            line.update(market_result(points,daily=True))
        lines.append(line)
    personal = None
    if history:
        try:
            selected = history if currency == 'RUB' else portfolio_history(history,first,last,rate)
            personal = evaluate(selected, first, last, detailed=True)
        except ValueError as exc:
            personal = {'status':'unavailable', 'reason':str(exc)}
        if personal['status'] == 'ok':
            points = [(date.fromisoformat(d),v) for d,v in personal.pop('return_series')]
            lines.insert(0, {'id':'portfolio','label':'Мой портфель · Т-Инвестиции', **market_result(points)})
    baseline = next((line['return_pct'] for line in lines if line['id'] in ('portfolio','BRK.B') and 'return_pct' in line),None)
    if baseline is not None:
        for line in lines:
            if line['id'] not in ('portfolio','BRK.B') and 'return_pct' in line:
                line['excess_pp'] = baseline-line['return_pct']
    return {'currency':currency,'from':first.isoformat(),'to':last.isoformat(),
            'lines':lines,'personal':personal,'has_fx':bool(fx)}

def filing_url(accession):
    if not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
        raise ValueError('Invalid SEC accession')
    return f'{ARCHIVE}/{accession.replace("-", "")}/{accession}-index.htm'


def parse_holdings(xml, filed):
    holdings = {}
    multiplier = 1000 if filed < '2023-01-03' else 1
    for row in ElementTree.fromstring(xml).findall('.//{*}infoTable'):
        if (row.findtext('{*}putCall') or '').strip():
            continue
        if row.findtext('{*}shrsOrPrnAmt/{*}sshPrnamtType') != 'SH':
            continue
        cusip = row.findtext('{*}cusip').strip()
        item = holdings.setdefault(cusip, {'cusip':cusip, 'name':row.findtext('{*}nameOfIssuer'),
                                            'shares':0, 'value_usd':0})
        item['shares'] += int(row.findtext('{*}shrsOrPrnAmt/{*}sshPrnamt'))
        item['value_usd'] += int(row.findtext('{*}value')) * multiplier
    if not holdings:
        raise ValueError('SEC information table is empty')
    return sorted(holdings.values(), key=lambda row: -row['value_usd'])


def report_holdings(filing):
    url = filing['url']
    index = get(url, sec=True).text
    folder = url.rsplit('/',1)[0]
    hrefs = re.findall(r'href="([^"]+\.xml)"', index, flags=re.I)
    prefix = '/' + folder.split('/',3)[3] + '/'
    for href in dict.fromkeys(hrefs):
        if not href.startswith(prefix):
            continue
        name = href.rsplit('/',1)[-1]
        if name == 'primary_doc.xml' or not re.fullmatch(r'[\w.-]+\.xml', name, re.ASCII):
            continue
        try:
            return parse_holdings(get(folder+'/'+name, sec=True).content, filing['filed'])
        except (ElementTree.ParseError, ValueError):
            continue
    raise ValueError('SEC information table unavailable')


@lru_cache(maxsize=2)
def disclosures(cache_hour):
    recent = get(f'{SEC}/submissions/{CIK}.json', sec=True).json()['filings']['recent']
    filings = [{'form':form,'period':period,'filed':filed,'url':filing_url(accession)}
               for form,period,filed,accession in zip(
                   recent['form'],recent['reportDate'],recent['filingDate'],recent['accessionNumber'],strict=True)]
    quarterly = {}
    for item in filings:
        if item['form'] == '13F-HR' and item['period']:
            quarterly.setdefault(item['period'], item)
    quarters = []
    for period in sorted(quarterly, reverse=True)[:8]:
        filing = quarterly[period]
        try:
            rows = report_holdings(filing)
        except (OSError, ValueError, TypeError, AttributeError):
            rows = []
        total = sum(row['value_usd'] for row in rows)
        quarters.append({**filing,'value_usd':total or None,'holdings':rows})
    latest = quarters[0] if quarters else None
    if latest and latest['value_usd']:
        for row in latest['holdings']:
            row['weight_pct'] = row['value_usd'] / latest['value_usd'] * 100
    changes = []
    if len(quarters) >= 2 and all(q['holdings'] for q in quarters[:2]):
        current, previous = ({row['cusip']:row for row in q['holdings']} for q in quarters[:2])
        for cusip in current.keys() | previous.keys():
            after, before = current.get(cusip), previous.get(cusip)
            amount = (after or {}).get('shares',0) - (before or {}).get('shares',0)
            if amount:
                changes.append({'name':(after or before)['name'], 'cusip':cusip, 'change':amount,
                                'kind':'new' if not before else 'closed' if not after else 'increased' if amount>0 else 'reduced'})
        changes.sort(key=lambda row: (row['kind'],row['name'],row['cusip']))
    cash = None
    try:
        facts = get(f'{SEC}/api/xbrl/companyfacts/{CIK}.json', sec=True).json()
        values = facts['facts']['us-gaap']['CashAndCashEquivalentsAtCarryingValue']['units']['USD']
        point = max((v for v in values if v.get('form') in ('10-K','10-Q') and not v.get('start')),
                    key=lambda v:(v['end'],v['filed']))
        cash = {'date':point['end'],'value_usd':point['val'],'url':filing_url(point['accn'])}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {'latest':latest,'quarters':[{k:v for k,v in q.items() if k!='holdings'} for q in quarters],
            'changes':changes,'cash':cash,
            'reports':[r for r in filings if r['form'] in ('10-K','10-Q','13F-HR','13F-HR/A')][:12],
            'events':[r for r in filings if r['form'] in ('8-K','8-K/A')][:8]}
