"""Read the public Berkshire portfolio and quarterly activity tables."""
from datetime import datetime, timezone
from functools import lru_cache
from html import unescape
import re
from urllib.request import Request, urlopen

HOLDINGS = 'https://www.dataroma.com/m/holdings.php?m=BRK'
ACTIVITY = 'https://www.dataroma.com/m/m_activity.php?m=BRK'


def fetch(url):
    request = Request(url, headers={'User-Agent':'Invest-Blog-Assistant/1.0', 'Accept':'text/html'})
    with urlopen(request, timeout=8) as response:
        return response.read(500_001).decode('utf-8')


def clean(value):
    return ' '.join(unescape(re.sub(r'<[^>]+>', '', value)).split())


def grid_rows(html):
    table = re.search(r'<table\b[^>]*\bid="grid"[^>]*>.*?<tbody[^>]*>(.*?)</tbody>', html, re.I | re.S)
    if not table:
        raise ValueError('Missing Dataroma grid')
    # Activity rows on the source can omit the opening <tr>.
    for row in re.split(r'</tr\s*>', table[1], flags=re.I):
        cells = [clean(cell) for cell in re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.I | re.S)]
        if cells:
            yield cells


def stock(cell):
    ticker, separator, name = cell.partition(' - ')
    if not separator or not re.fullmatch(r'[A-Z0-9][A-Z0-9./-]{0,15}', ticker) or not name:
        raise ValueError('Invalid stock row')
    return {'ticker':ticker, 'name':name}


def integer(value):
    if not re.fullmatch(r'\$?\d+(?:,\d{3})*', value):
        raise ValueError('Invalid source integer')
    return int(value.replace(',', '').removeprefix('$'))


def parse_holdings(html):
    def field(name):
        match = re.search(re.escape(name) + r':\s*<span[^>]*>([^<]+)</span>', html)
        if not match:
            raise ValueError('Missing portfolio field')
        return clean(match[1])

    period = datetime.strptime(field('Portfolio date'), '%d %b %Y').date().isoformat()
    value = integer(field('Portfolio value'))
    holdings = []
    for cells in grid_rows(html):
        if len(cells) < 7:
            raise ValueError('Incomplete holding')
        weight = float(cells[2])
        if not 0 <= weight <= 100:
            raise ValueError('Invalid holding weight')
        holdings.append({**stock(cells[1]), 'weight_pct':weight, 'shares':integer(cells[4]),
                         'value_usd':integer(cells[6])})
    if not holdings or len(holdings) != integer(field('No. of stocks')):
        raise ValueError('Incomplete portfolio')
    return {'period':period, 'value_usd':value, 'holdings':holdings}


def parse_activity(html):
    actions = {'Buy':'new', 'Add':'increased', 'Reduce':'reduced', 'Sell':'closed'}
    quarters = {}
    quarter = None
    for cells in grid_rows(html):
        if len(cells) == 1 and re.fullmatch(r'Q[1-4] \d{4}', cells[0]):
            quarter = cells[0]
            quarters.setdefault(quarter, [])
            continue
        if not quarter or len(cells) < 5:
            raise ValueError('Incomplete activity row')
        action = actions.get(cells[2].split(maxsplit=1)[0] if cells[2] else '')
        if not action:
            raise ValueError('Unknown activity action')
        change = integer(cells[3])
        quarters[quarter].append({**stock(cells[1]), 'kind':action,
                                  'change':-change if action in ('reduced','closed') else change})
    if not quarters:
        raise ValueError('Missing quarterly activity')
    return [{'quarter':quarter,'changes':rows} for quarter,rows in quarters.items()]


@lru_cache(maxsize=2)
def tracking(cache_hour):
    portfolio = parse_holdings(fetch(HOLDINGS))
    try:
        activity = parse_activity(fetch(ACTIVITY))
    except (OSError, ValueError):
        activity = None
    return {**portfolio, 'activity':activity, 'checked_at':datetime.now(timezone.utc).isoformat()}
