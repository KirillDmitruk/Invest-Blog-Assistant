import sqlite3
from datetime import date, datetime, timezone

import pytest

from invest_blog.monthly_reports import load_draft, observe, prepare, recent_points, render_month


def test_monthly_report_uses_consolidated_weight_and_preserves_the_previous_month():
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    prepare(db)
    db.execute("UPDATE portfolio_report_preferences SET baseline_rub='1500',baseline_period='2026-03',"
               "pulse_followers=40,blog_started=1,observed_on='2026-11-30' WHERE id=1")
    db.execute("CREATE TABLE financial_goals (id INTEGER PRIMARY KEY,kind TEXT,target TEXT)")
    db.executemany("INSERT INTO financial_goals(kind,target) VALUES (?,?)", [
        ('total_capital','4000'),('pulse_followers','100'),
        ('broker_shares','20'),('broker_bonds','70'),('broker_gold','10')])
    view = {'combined': {'complete':True,'total_rub':'3000'}, 'broker':{'total_rub':'1000','manual_date':None},
            'allocation':[
                {'label':'PRIVATE_SYMBOL','asset_class':'shares','market':'russia','source':'tinvest','value_rub':'200'},
                {'asset_class':'bonds','market':'russia','source':'tinvest','value_rub':'700'},
                {'asset_class':'gold','market':'gold','source':'tinvest','value_rub':'100'},
                {'market':'international','source':'walt','value_rub':'1300'},
                {'market':'cash','source':'cash','value_rub':'700'},
            ]}
    observe(db,view,datetime(2026,11,30,18,tzinfo=timezone.utc))
    later={**view,'combined':{'complete':True,'total_rub':'3500'}}
    observe(db,later,datetime(2026,12,1,10,tzinfo=timezone.utc))
    points=recent_points(db)
    draft=load_draft(date(2026,12,1),points)
    assert draft.period=='2026-11'
    assert '3 000,00 ₽' in draft.body and '3 500,00' not in draft.body
    assert '75% от цели' in draft.body and 'акции и акционные фонды 50%' in draft.body
    assert 'облигации 70% из целевых 70%' in draft.body
    assert 'Подписчики в Пульсе · цель 100 | на 30.11 40 | 40% от цели' in draft.body
    assert 'PRIVATE_SYMBOL' not in str(points) and 'PRIVATE_SYMBOL' not in draft.body
    january=load_draft(date(2027,1,1),points)
    assert 'С прошлого снимка' in january.body and '+500,00 ₽' in january.body


def test_monthly_report_skips_incomplete_and_rejects_wrong_month():
    db=sqlite3.connect(':memory:')
    db.row_factory=sqlite3.Row
    prepare(db)
    observe(db,{'combined':{'complete':False}},datetime(2026,11,30,tzinfo=timezone.utc))
    assert recent_points(db)=={}
    with pytest.raises(ValueError,match='Нет сводного снимка'):
        load_draft(date(2026,12,1),{})
    with pytest.raises(ValueError,match='Дата снимка'):
        render_month('2026-11',{'2026-11':{'as_of':'2026-12-01'}})
