/* Read-only cloud PAPER dashboard. Never calls wallet or order endpoints. */
(()=>{
 const page=txt('section','');page.id='page-paper';page.className='section';
 page.innerHTML=`<div class="paper-hero"><span class="paper-badge">🧪 PAPER · АВТОНОМНО</span><h2>Walt демо</h2><p>Виртуальный старт $10 000 · решения ИИ · автоматическое управление позициями.</p><div id="paperStats" class="paper-stats"></div><button id="paperRefresh" type="button">↻ Обновить снимок</button><div id="paperFreshness" class="demo-freshness"></div><p id="paperRefreshFeedback" class="demo-refresh-feedback" role="status" aria-live="polite"></p><p id="paperStatus" role="status">Получаем виртуальный счёт…</p></div><div class="paper-card"><div class="paper-section-head"><h2>Открытые позиции</h2><span class="paper-chip" id="paperCount">0 / 4</span></div><p class="paper-muted">Входы, защитные уровни и результат — в одном месте.</p><div id="paperPositions"></div></div><div class="paper-card"><div class="paper-chart-head"><h2>Динамика виртуального кошелька</h2><strong id="paperChartTotal"></strong></div><div id="paperChart"></div><p class="paper-chart-note" id="paperChartNote"></p></div><div class="paper-card"><h2>История сделок</h2><p id="paperWinRate" class="paper-muted"></p><div id="paperClosed"></div></div><details class="paper-card"><summary>Как проходит эксперимент</summary><p>Новый анализ рынка — примерно каждые 2 часа. Облачная проверка позиций — примерно каждые 5 минут; возможны задержки GitHub. Стопы и тейки восстанавливаются по закрытым минутным свечам mark price. При касании обоих уровней сначала засчитывается стоп.</p><p>Исполнение моделируется: комиссия 0,07% на вход и выход, проскальзывание 0,05%, исторический фандинг. Это не точная копия исполнения Walt. Первая неполная минута входа не переигрывается. При пробелах данных новые входы приостанавливаются.</p><p>Лимиты: риск до 1% капитала на сделку, до 4 позиций, до 2 в приблизительной группе, плечо для BTC до 5×, для остальных контрактов до 3×. Правила v3 для новых входов: согласование 1ч/4ч и расстояние EMA от 0,2 ATR. После стопа пауза час, после двух подряд за сутки — четыре часа; повторный вход требует новой свечи и пробоя с объёмом. до двух позиций в одном направлении; суммарный расчётный риск этой стороны до стопов — не больше 2,5% капитала с учётом расходов. Ранее открытые позиции сопровождаются по прежним уровням и не закрываются только из-за обновления правил. Дневной убыток 3% или просадка 10% приостанавливают новые входы. Подтверждённых сигналов может не быть — сделки ради активности не создаются.</p><p>Ранее открытые реальные позиции Walt не управляются этим симулятором. Проверь их самостоятельно в кошельке.</p></details>`;
  const accountSplit=txt('div','');accountSplit.className='full demo-account-split';
  const positionsPanel=page.querySelector('#paperPositions').closest('.paper-card'),chartPanel=page.querySelector('#paperChart').closest('.paper-card');
  chartPanel.classList.add('demo-chart-panel');positionsPanel.before(accountSplit);accountSplit.append(positionsPanel,chartPanel);
 const ideasPanel=txt('section','');ideasPanel.className='paper-card';
 const ideasList=txt('ol','');const ideasStatus=txt('p','');ideasStatus.className='paper-muted';
 const btcStatus=txt('p','');btcStatus.className='paper-muted';
 const experiment=txt('p','');experiment.className='paper-muted';
 const timingStudy=txt('div','');
 ideasPanel.append(txt('h2','Сравнение идей'),btcStatus,ideasStatus,ideasList,experiment,timingStudy);
 ideasPanel.hidden=true;accountSplit.before(ideasPanel);
 (el('page-walt-agent')||el('page-trading')||el('page-overview')).after(page);
 const button=txt('button','◈ Walt демо');button.dataset.page='paper';button.onclick=()=>{showPage('paper');refresh()};document.querySelector('.nav').append(button);
 for(const id of ['page-walt-agent']){const old=el(id);if(!old)continue;const box=txt('div','');box.className='paper-card';box.append(txt('strong','🧪 Криптосимулятор: 10 000 виртуальных долларов'),txt('p','Автоматические виртуальные позиции находятся в отдельном окне. Рублёвый счёт фьючерсов Т-Инвестиций находится во вкладке «Т-инвестиции демо».'));const link=txt('button','Открыть виртуальные позиции');link.type='button';link.onclick=()=>showPage('paper');box.append(link);old.prepend(box)}
 const css=document.createElement('style');css.textContent=`.paper-hero{padding:28px;border:1px solid #4974a3;border-radius:22px;background:radial-gradient(at 95% 0%,#3e2977,transparent 60%),linear-gradient(125deg,#153949,#152333);margin-bottom:18px}.paper-hero h2{font-size:30px;margin:12px 0}.paper-hero p{color:#b5cadf;line-height:1.6}.paper-badge{color:#8ff0d1;font-size:12px;font-weight:800;letter-spacing:2px}.paper-hero button{border:1px solid #68bcd7;background:#214963;color:#e7f6ff;border-radius:10px;padding:11px 18px;cursor:pointer}.paper-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:20px}.paper-stat,.paper-card{padding:20px;border:1px solid #354c69;border-radius:17px;background:#142334;margin-bottom:15px}.paper-stat strong{display:block;font-size:26px;margin-top:10px}.paper-stat span,.paper-muted{color:#9ab4cc}.paper-position{border:1px solid #324f65;border-radius:14px;padding:18px;margin:12px 0;background:linear-gradient(120deg,#153242,#22263f)}.paper-position h3{margin:0 0 12px}.paper-fields{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.paper-fields strong{display:block;margin-top:4px}.paper-positive{color:#64e4b7}.paper-negative{color:#ff8f9a}.paper-card p{line-height:1.6}.paper-card summary{cursor:pointer;color:#87c8ff}@media(max-width:800px){.paper-stats,.paper-fields{grid-template-columns:repeat(2,1fr)}}@media(max-width:450px){.paper-stats{grid-template-columns:1fr}.paper-hero h2{font-size:25px}}`;
 document.head.append(css);
 const theme=document.createElement('link');theme.rel='stylesheet';theme.href='/static/paper-demo.css';document.head.append(theme);
 const usd=x=>Number(x).toLocaleString('ru-RU',{style:'currency',currency:'USD',maximumFractionDigits:2});
 const price=x=>Number(x).toLocaleString('ru-RU',{maximumFractionDigits:8});
 function field(label,value){const d=txt('div','');d.append(txt('span',label),txt('strong',value));return d}
 async function refresh(manual=false){
  const b=el('paperRefresh');if(b.disabled)return;const before=el('paperFreshness').dataset.cycle||'';b.disabled=true;b.textContent='⟳ Получаем снимок…';
  if(manual)el('paperRefreshFeedback').textContent='Проверяем сохранённый результат в облаке…';
  try{
   const data=await getJson('/api/paper/overview'+(manual?'?refresh=true&t='+Date.now():''));
   if(data.real_execution_disabled){const foot=document.querySelector('.sidebar-foot');if(foot)foot.textContent='Режим PAPER. Реальные торговые действия Walt отключены.'}
   if(!data.state){el('paperStatus').textContent=data.message;el('paperRefreshFeedback').textContent=data.message;return}
   const s=data.state;el('paperCount').textContent=Object.keys(s.positions).length+' / 4';el('pageTitle').textContent='Walt демо';el('pageDesc').textContent='Облачный виртуальный счёт · без реальных заявок';
   const freshness=el('paperFreshness'),cycle=s.last_cycle?Number(s.last_cycle)*1000:0,age=cycle?Math.max(0,Math.floor((Date.now()-cycle)/60000)):null;
   freshness.replaceChildren();freshness.dataset.cycle=String(s.last_cycle||'');freshness.className='demo-freshness'+(age===null||age>10?' demo-stale':'');
   for(const [label,value] of [['Последний расчёт',cycle?new Date(cycle).toLocaleString('ru-RU'):'Ещё не выполнен'],['Снимок получен',data.fetched_at?new Date(data.fetched_at*1000).toLocaleTimeString('ru-RU'):'—'],['Возраст данных',age===null?'Нет расчёта':age+' мин']]){const f=txt('div','');f.append(txt('span',label),txt('strong',value));freshness.append(f)}
   if(manual){el('paperRefreshFeedback').textContent=data.sync==='unavailable'?'Не удалось связаться с облаком. Показан прежний снимок.':(before===String(s.last_cycle||'')?'Облако проверено. Нового расчёта пока нет; суммы остались прежними.':'Получен новый облачный расчёт. Позиции и суммы обновлены.');}
   if(age===null||age>10){const warning=txt('p','⚠ '+(age===null?'Первый облачный расчёт ещё не получен.':'Расчёт старше 10 минут. Облачный запуск задерживается; это не текущая цена.')+' Кнопка загружает снимок и не запускает торговый цикл.');warning.className='demo-stale-note';freshness.append(warning)}
   el('paperStatus').textContent=(data.message?data.message+' ':'')+(s.last_cycle?'Проверено '+new Date(s.last_cycle*1000).toLocaleString('ru-RU')+'. ':'Первый цикл ещё не завершён. ')+s.reason+(s.strategy_baseline?' Правила '+(s.strategy_version?.includes('-v3-')?'v3':'v2')+' с '+new Date(s.strategy_baseline.at*1000).toLocaleString('ru-RU')+' · результат с обновления '+usd(Number(s.equity)-Number(s.strategy_baseline.equity))+'.':'');
   const comparison=s.idea_comparison;
   const btc=s.btc_signal;
   const watch=s.btc_watch;
   ideasPanel.hidden=!comparison&&!btc&&!watch&&!s.btc_timing_study;
   btcStatus.textContent='';
   if(btc){
    const stamp=value=>new Date(value).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК';
    const rejection=s.entry_rejections?.find(row=>row.symbol==='BTC');
    const aiReasons={trend_unclear:'неоднозначный тренд',news_risk:'новостной риск',data_uncertainty:'недостаточно данных',
      countertrend:'движение против тренда',weak_volume:'слабый объём',exhaustion:'движение теряет импульс'};
    const reason=btc.blockers?.join(', ')||rejection?.reason||
      (btc.ai?.accept?'идея подтверждена ИИ':aiReasons[btc.ai?.reason]||'нет подтверждения ИИ');
    const move=btc.hour_change==null?'':' · '+btc.hour_change.toLocaleString('ru-RU',{signDisplay:'exceptZero',maximumFractionDigits:2})+'% за час';
    const cutoff=btc.cutoff?'Свеча до '+stamp(btc.cutoff*1000):'Обзор '+stamp(btc.at);
    const side=btc.side==='short'?'шорт':btc.side==='long'?'лонг':'ожидание';
    btcStatus.textContent=btc.available?'BTC · '+side+' · '+cutoff+move+' · '+reason:
      'BTC · в обзоре '+stamp(btc.at)+' нет подтверждённых данных.';
   }
   ideasList.replaceChildren();
   if(comparison){
    ideasStatus.textContent=comparison.ideas.length
     ? 'Приоритет по совпадению трендов 1ч и 4ч, пробою с объёмом и относительному объёму. Бот проверяет возможность виртуального входа в этом порядке.'
     : 'В этом обзоре ИИ не подтвердил ни одной идеи для входа.';
    for(const idea of comparison.ideas){
     const signals=[idea.aligned?'тренды 1ч и 4ч совпадают':null,idea.breakout?'есть объём для подтверждения пробоя':null,
      idea.relative_volume==null?null:'объём '+price(idea.relative_volume)+'× среднего'].filter(Boolean);
     const item=txt('li','');
     item.append(txt('strong',idea.symbol+' · '+(idea.side==='long'?'лонг':'шорт')));
     const context=[idea.label,...signals].filter(Boolean).join(' · ');
     if(context)item.append(document.createTextNode(' — '+context));
     ideasList.append(item);
    }
   }
   if(watch?.price){
    const timing={short:'локальный пробой вниз удерживается',long:'локальный пробой вверх удерживается',
      wait:'ждать, цена остаётся в диапазоне или вернулась в него',
      unavailable:'ждать, минутные данные неполные'};
    const checked=new Date(watch.at*1000).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'});
    btcStatus.append(document.createElement('br'),document.createTextNode(
      'BTC · цена маркировки Lighter '+usd(Number(watch.price))+' · '+checked+' МСК'+(watch.stale?' · обновление недоступно':watch.timing?' · '+timing[watch.timing]:'')));
   }
   const study=(s.closed||[]).filter(row=>row.experiment==='btc_selloff');
   const openStudy=Object.values(s.positions).filter(row=>row.experiment==='btc_selloff').length;
   const stops=study.filter(row=>row.reason?.startsWith('stop')).length;
   const net=study.reduce((sum,row)=>sum+Number(row.net_pnl),0);
   experiment.textContent='BTC после падения ≥10% · открыто: '+openStudy+' · закрыто: '+study.length+
    ' · из них по стопу: '+stops+' · итог закрытых: '+usd(net)+'.';
   timingStudy.replaceChildren();
   if(s.btc_timing_study){
    timingStudy.append(txt('h3','Сравнение входов BTC'),txt('p','Три виртуальных счёта с одинаковыми сигналами и расходами. Отличается подтверждение входа.'));
    for(const [key,label] of [['control','Текущая проверка'],['5m','Свечи 5 мин'],['15m','Свечи 15 мин']]){
     const account=s.btc_timing_study[key];
     if(!account)continue;
     const trades=account.closed||[];
     const r=trades.reduce((sum,trade)=>sum+(Number(trade.risk)>0?Number(trade.net_pnl)/Number(trade.risk):0),0);
     const wins=account.closed_stats?.wins??0,total=account.closed_stats?.total??trades.length;
     const drawdown=Math.max(0,100*(1-Number(account.equity)/Number(account.high_water)));
     timingStudy.append(txt('p',label+' · '+Object.keys(account.positions).length+' откр. · '+wins+'/'+total+
       ' в плюс · '+(trades.length?'средний '+price(r/trades.length)+'R':'результатов пока нет')+
       ' · просадка сейчас '+price(drawdown)+'%'));
    }
   }
   const stats=el('paperStats');stats.replaceChildren();
   for(const [label,value] of [['Капитал',usd(s.equity)],['Результат от старта',usd(Number(s.equity)-10000)],['Свободно',usd(s.free??10000)],['Позиции',Object.keys(s.positions).length+' / 4']]){const d=txt('div','');d.className='paper-stat';if(label==='Результат от старта')d.classList.add(Number(s.equity)>=10000?'paper-gain':'paper-loss');d.append(txt('span',label),txt('strong',value));stats.append(d)}
   const history=s.strategy_baseline?[{at:s.strategy_baseline.at,equity:s.strategy_baseline.equity}]:[];history.push(...(s.equity_history||[]));if(s.last_cycle)history.push({at:s.last_cycle,equity:s.equity,partial:!!s.warnings?.length});
   el('paperChartTotal').textContent=usd(s.equity);window.DemoEquityChart.draw(el('paperChart'),history,{budget:s.initial_balance,currency:'USD',color:'#73dfca',label:'Сохранённая стоимость виртуального кошелька Walt в долларах'});
   el('paperChartNote').textContent='Бирюзовая линия — сохранённая стоимость кошелька с результатом открытых позиций, комиссиями и фандингом. Пунктир — старт $10 000. История пополняется после облачных расчётов; промежуточные котировки не восстанавливаются.'+(s.warnings?.length?' Часть текущих котировок не обновлена — оценка может быть неполной.':'');
   const positions=el('paperPositions');positions.replaceChildren();
   for(const p of Object.values(s.positions)){
    const pnl=Number(p.quantity)*(Number(p.mark)-Number(p.entry))*(p.side==='long'?1:-1);
    const card=txt('article','');card.className='paper-position '+(p.side==='long'?'paper-long':'paper-short');const head=txt('div','');head.className='paper-position-head';const title=txt('div','');title.append(txt('h3',p.symbol));const badge=txt('span',(p.side==='long'?'↗ Лонг':'↘ Шорт')+' · '+p.leverage+'×');badge.className='paper-direction';title.append(badge);const result=txt('strong',(pnl>0?'+':'')+usd(pnl));result.className='paper-position-pnl '+(pnl>=0?'paper-positive':'paper-negative');const resultBox=txt('div','');resultBox.className='paper-position-result';
    const roi=Number.isFinite(pnl)&&Number.isFinite(Number(p.margin))&&Number(p.margin)>0?pnl/Number(p.margin)*100:null;
    const percent=txt('span',roi===null?'—':(roi>0?'+':'')+roi.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+'%');percent.className='paper-position-roi '+(pnl>=0?'paper-positive':'paper-negative');percent.title='PnL по цене / выделенная маржа × 100%. Комиссии и фандинг в этот процент не включены.';
    const roiNote=txt('small','от маржи · до расходов');roiNote.className='paper-roi-note';resultBox.append(result,percent,roiNote);head.append(title,resultBox);card.append(head);
    const fields=txt('div','');fields.className='paper-fields';for(const [label,value] of [['Маржа',usd(p.margin)],['Вход',price(p.entry)],['Текущая оценка',price(p.mark)],['PnL по цене',usd(pnl)],['Стоп',price(p.stop)],['Тейк',price(p.take)],['Фандинг списано',usd(p.funding_paid)],['Открыта',new Date(p.opened_at*1000).toLocaleString('ru-RU')]]){const f=field(label,value);if(label==='Стоп')f.className='paper-stop';if(label==='Тейк')f.className='paper-take';fields.append(f)};
    card.append(fields);if(p.data_error){const warning=txt('p',p.data_error);warning.className='paper-data-warning';card.append(warning)}positions.append(card)
   }
   if(!Object.keys(s.positions).length)positions.append(txt('p','Пока открытых виртуальных позиций нет. '+s.reason));
   const closedStats=s.closed_stats||{wins:s.closed.filter(p=>Number(p.net_pnl)>0).length,total:s.closed.length};
   el('paperWinRate').textContent=closedStats.total
    ? 'Прибыльные сделки · '+(closedStats.wins/closedStats.total).toLocaleString('ru-RU',{style:'percent',maximumFractionDigits:2})+' · '+closedStats.wins+' из '+closedStats.total+' закрытых'
    : 'Прибыльные сделки · пока нет закрытий';
   const reasons={stop:'стоп-лосс',stop_quote:'стоп по котировке',take:'тейк-профит',take_quote:'тейк по котировке',liquidation_model:'ликвидация в модели'};
   const closed=el('paperClosed');closed.replaceChildren();for(const p of [...s.closed].reverse().slice(0,10)){const row=txt('p',p.symbol+' · '+(p.side==='long'?'лонг':'шорт')+' · '+(reasons[p.reason]||p.reason)+' · '+usd(p.net_pnl));row.className='paper-closed-row '+(Number(p.net_pnl)>=0?'paper-positive':'paper-negative');const roi=Number.isFinite(Number(p.net_pnl))&&Number(p.margin)>0?Number(p.net_pnl)/Number(p.margin)*100:null;const percentage=txt('span',roi===null?'% —':(roi>0?'+':'')+roi.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+'%');percentage.className='paper-closed-roi';percentage.title='Чистый результат после комиссий и фандинга / маржа входа × 100%';row.append(percentage);const when=Number(p.closed_at);const date=txt('small',Number.isFinite(when)&&when>0?'Закрыта '+new Date(when*1000).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК':'Время закрытия не сохранено');date.className='paper-muted';date.style.display='block';row.append(date);const known=(value,format)=>value!==null&&value!==undefined&&Number.isFinite(Number(value))?format(value):'Не сохранено';const stop=String(p.reason).startsWith('stop'),take=String(p.reason).startsWith('take');closed.append(window.DemoTradeHistory.wrap(row,[['Открыта',window.DemoTradeHistory.date(p.opened_at,true)],['Закрыта',window.DemoTradeHistory.date(p.closed_at,true)],['Цена входа',known(p.entry,price)],['Цена закрытия',known(p.exit,price)],['Маржа входа',known(p.margin,usd)],['Плечо',p.leverage?p.leverage+'×':null],['Объём актива',known(p.quantity,price)],['Причина выхода',reasons[p.reason]||p.reason],['Стоп'+(stop?' · сработал':''),known(p.stop,price),stop?'stop':null],['Тейк'+(take?' · сработал':''),known(p.take,price),take?'take':null],['Комиссии входа и выхода',p.entry_fee!=null&&p.exit_fee!=null?usd(Number(p.entry_fee)+Number(p.exit_fee)):null],['Фандинг списано',known(p.funding_paid,usd)],['Чистый результат',known(p.net_pnl,usd)]],'walt:'+(p.id||p.symbol+':'+p.closed_at)))}if(!s.closed.length)closed.append(txt('p','Закрытых виртуальных сделок пока нет.'));
  }catch(e){el('paperRefreshFeedback').textContent='Не удалось обновить снимок: '+e.message;el('paperRefreshFeedback').classList.add('paper-negative')}finally{b.disabled=false;b.textContent='↻ Обновить снимок'}
 }
 el('paperRefresh').onclick=()=>refresh(true);
 document.addEventListener('workspacechange',()=>{if(state.page==='paper')refresh()});
 setInterval(()=>{if(state.page==='paper'&&!document.hidden)refresh()},120000);
})();
