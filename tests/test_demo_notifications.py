from copy import deepcopy
from invest_blog.demo_notifications import walt_summary, futures_summary, result
from test_paper_perps import opened, NOW

def test_walt_open_includes_equity_return_and_protection():
    e,_=opened();text=walt_summary(e.state,e.changes)
    assert '🧪 Walt · ДЕМО' in text and 'Открыта · BTC' in text
    assert 'От старта:' in text and 'Стоп ' in text and 'тейк ' in text
    assert 'Закрытых сделок пока нет.' in text and 'Открытые позиции · 1' in text
    assert 'Рыночные сигналы' not in text and len(text)<1500

def test_walt_closed_uses_net_including_entry_exit_and_funding():
    e,_=opened();e.changes=[];p=e.state['positions']['1'];p['funding_paid']='3'
    e.close('1','110',NOW+60,'take');e.values()
    t=e.state['closed'][-1];text=walt_summary(e.state,e.changes)
    assert result(t['net_pnl'],t['margin'],'$') in text
    assert 'BTC ·' in text and 'после комиссий и фандинга' in text
    assert 'Прибыльные сделки: 100,00% (1 из 1)' in text
    assert 'Открытых позиций нет.' in text

def test_futures_summary_uses_closed_statistics_and_original_go():
    after={'state':{'positions':{},'budget':'1000000','last_cycle':'2026-11-26T13:00:00+00:00'},
           'account':{'equity':'1000500'},'closed_stats':{'wins':2,'total':5,'unmatched':1},
           'recent_closed':[{'symbol':'BRZ6','side':'short','net_pnl':'480','margin':'10000',
                             'reason':'Тейк','closed_at':'2026-11-26T12:50:00+00:00'}]}
    text=futures_summary(after)
    assert '16:00 МСК' in text and '+500,00 ₽ (+0,05%)' in text
    assert '+480,00 ₽ (+4,80%)' in text
    assert '40,00% (2 из 5)' in text and 'не подтверждён: 1' in text
    assert 'Открытых позиций нет.' in text


def test_unknown_basis_is_never_invented():
    assert '% нет данных' in result('10',None,'₽')
    assert 'результат не подтверждён' in result(None,None,'₽')


def test_walt_stale_snapshot_is_explicit():
    e,_=opened();e.state['warnings']=['Не удалось проверить BTC']
    assert '⚠️ Не удалось проверить BTC' in walt_summary(e.state)


def test_futures_lists_carried_open_positions_alongside_closed_trades():
    position = {'ticker':'RIZ6','side':'short','contracts':9,'accrued_pnl':'110',
                'entry_fee':'10','reserved_margin':'10000'}
    after = {'state':{'positions':{'uid':position},'budget':'1000000'},
             'account':{'equity':'1000100'},'closed_stats':{'wins':0,'total':0,'unmatched':0},
             'recent_closed':[]}
    text = futures_summary(after)
    assert 'Открытые позиции · 1' in text and 'RIZ6 · ↘ Шорт · 9 контр.' in text
    assert '+100,00 ₽ (+1,00%)' in text and 'Последние закрытые сделки' in text


def test_walt_summary_includes_all_btc_timing_variants():
    from invest_blog.paper_perps import initial

    state = initial()
    variant = initial()
    variant.update(
        closed=[{'net_pnl': '20', 'risk': '40', 'initial_risk': '10'}],
        equity='9900', high_water='10000',
    )
    state['btc_timing_study'] = {'control': initial(), '5m': variant, '15m': initial()}
    text = walt_summary(state)
    assert 'BTC · тест входов' in text
    assert 'Контроль · 0 откр. · без закрытий' in text
    assert '5 минут · 0 откр. · 1/1 в плюс (100,00%) · итог закрытий +20,00 $ · среднее +2,00R · просадка 1,00%' in text
    assert '15 минут · 0 откр. · без закрытий' in text
