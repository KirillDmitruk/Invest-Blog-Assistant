(() => {
  const sources = {
    sec:'https://www.sec.gov/edgar/browse/?CIK=0001067983',
    letters:'https://www.berkshirehathaway.com/letters/letters.html',
    fx:'https://www.cbr.ru/currency_base/dynamics/',
  };
  const labels = {'1m':'1М','3m':'3М','6m':'6М','1y':'1Г','3y':'3Г','5y':'5Л',max:'Всё'};
  const colors = {portfolio:'#55dfb4','BRK.B':'#55dfb4',SPY:'#ffb86b',MCFTR:'#9f9fff',IMOEX:'#9f9fff',RTSI:'#6fd3ff'};
  const number = (v, digits=2) => v == null ? '—' : Number(v).toLocaleString('ru-RU',{maximumFractionDigits:digits});
  const signed = (v, unit='%') => v == null ? '—' : (v>0?'+':'')+number(v)+' '+unit;
  const money = (v,currency='USD') => v == null ? '—' : Number(v).toLocaleString('ru-RU',{style:'currency',currency,maximumFractionDigits:2});
  const day = value => value ? value.split('-').reverse().join('.') : '—';
  function link(label,url) {
    const node=txt('a',label);node.href=url;node.target='_blank';node.rel='noopener noreferrer';return node;
  }
  function card(title) {
    const box=txt('section','');box.className='card full market-card';box.append(txt('h2',title));return box;
  }
  function table(headers, rows) {
    const scroll=txt('div','');scroll.className='scroll';
    const node=txt('table',''),head=txt('thead',''),body=txt('tbody',''),header=txt('tr','');
    for(const label of headers) header.append(txt('th',label));
    head.append(header);
    for(const values of rows){
      const row=txt('tr','');
      for(const value of values){const cell=txt('td','');cell.append(value instanceof Node?value:document.createTextNode(value));row.append(cell)}
      body.append(row);
    }
    node.append(head,body);scroll.append(node);return scroll;
  }
  function addChart(page, berkshire) {
    const box=card(berkshire?'Доходность BRK.B и SPY':'Сравнение с индексами');
    box.classList.add('market-hero');
    const controls=txt('form','');controls.className='editor-buttons market-controls';
    let selected=berkshire?'1y':'3m',currency=berkshire?'USD':'RUB',priceIndex=false,revision=0,loaded=false;
    const status=txt('p','');status.className='market-note';status.setAttribute('role','status');
    const plot=txt('div','');plot.className='market-chart';
    const canvas=txt('canvas','');canvas.id=berkshire?'berkshireReturnPlot':'portfolioBenchmarkPlot';
    plot.append(canvas);plot.hidden=true;
    const results=txt('div','');results.className='market-results';
    const footer=txt('p','');footer.className='market-note';
    if(berkshire) footer.append('BRK.B — рыночная доходность акции. SPY — фонд на S&P 500 с учётом выплат.');
    else footer.append('Линия портфеля охватывает сохранённые счета Т‑Инвестиций. Купоны и дивиденды учитываются через оценку счёта. SPY — фонд на S&P 500 с выплатами. РТС и IMOEX — ценовые индексы. Курсы — ',link('Банк России',sources.fx),'.');
    const buttons=new Map();
    for(const [key,label] of Object.entries(labels)){
      const button=txt('button',label);button.type='button';
      button.className='editor-btn';button.onclick=()=>{selected=key;load()};buttons.set(key,button);controls.append(button);
    }
    if(!berkshire){
      const unit=txt('select','');unit.setAttribute('aria-label','Валюта сравнения');
      for(const c of ['RUB','USD']){const option=txt('option',c==='RUB'?'₽ RUB':'$ USD');option.value=c;unit.append(option)}
      unit.onchange=()=>{currency=unit.value;load()};controls.append(unit);
      const index=txt('select','');index.setAttribute('aria-label','Индекс Мосбиржи');
      for(const [value,title] of [['total','MCFTR · с дивидендами'],['price','IMOEX · по ценам']]){
        const option=txt('option',title);option.value=value;index.append(option);
      }
      index.onchange=()=>{priceIndex=index.value==='price';load()};controls.append(index);
    }
    async function load(){
      loaded=true;const id=++revision;
      buttons.forEach((b,key)=>b.setAttribute('aria-pressed',String(key===selected)));
      status.textContent='Загружаем историю…';plot.hidden=true;results.replaceChildren();
      try {
        const data=await getJson('/api/benchmarks?'+new URLSearchParams({period:selected,currency,berkshire,price_index:priceIndex}));
        if(id!==revision)return;
        status.textContent=day(data.from)+' — '+day(data.to)+' · '+currency;
        const portfolio=data.personal;
        const available=data.lines.filter(line=>line.points?.length);
        const metrics=available.map(line=>[
          line.url?link(line.label,line.url):line.label,signed(line.return_pct),signed(line.excess_pp,'п.п.'),
          signed(line.cagr_pct),signed(line.drawdown_pct),number(line.volatility_pct)
        ]);
        if(metrics.length) results.append(table(['Серия','За период','Опережение ею','CAGR','Макс. просадка','Волатильность, %'].map((x,i)=>i===2?(berkshire?'BRK.B минус серия':'Портфель минус серия'):x),metrics));
        const missing=data.lines.filter(line=>!line.points?.length).map(line=>line.label);
        if(missing.length)results.append(txt('p','Нет данных за общий период: '+missing.join(', ')+'.'));
        if(portfolio?.status==='ok'){
          results.append(txt('p','Результат без пополнений и выводов '+money(portfolio.profit_rub,currency)+' · '+(portfolio.exact_twr?'TWR ':'TWR (оценка Modified Dietz) ')+signed(portfolio.twr_pct)+' · XIRR '+signed(portfolio.xirr_pct)));
          for(const warning of portfolio.warnings)results.append(txt('p',warning));
        }else if(!berkshire)results.append(txt('p','Доходность портфеля недоступна. '+(portfolio?.reason||'Нужна история оценок и денежных потоков.')));
        if(!available.length || !window.Chart) return;
        plot.hidden=false;
        state.charts[canvas.id]?.destroy();
        state.charts[canvas.id]=new Chart(canvas,{type:'line',data:{datasets:available.map(line=>({
          label:line.label,data:line.points.map(([d,y])=>({x:Date.parse(d),y})),borderColor:colors[line.id],
          borderWidth:2,pointRadius:0,pointHoverRadius:4
        }))},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'nearest',axis:'x',intersect:false},
          scales:{x:{type:'linear',ticks:{maxTicksLimit:7,callback:v=>new Date(v).toLocaleDateString('ru-RU',{timeZone:'UTC'})}},
            y:{ticks:{callback:v=>v+'%'}}},plugins:{legend:{labels:{color:'#cdd9ed'}},
            tooltip:{...chartTooltip,callbacks:{title:items=>day(new Date(items[0].parsed.x).toISOString().slice(0,10))}}}}});
      }catch(error){if(id===revision){status.textContent='Не удалось загрузить сравнение. '+error.message;loaded=false}}
    }
    const retry=txt('button','Обновить');retry.type='button';retry.className='editor-btn';retry.onclick=load;controls.append(retry);
    box.append(controls,status,plot,results,footer);page.append(box);return ()=>{if(!loaded)load()};
  }
  function addTracking(page){
    const box=card('Позиции и изменения по кварталам');
    const status=txt('p','');status.className='market-note';status.setAttribute('role','status');
    const content=txt('div','');
    const references=txt('p','');
    references.append(link('Позиции · Dataroma','https://www.dataroma.com/m/holdings.php?m=BRK'),' · ',
      link('История изменений · Dataroma','https://www.dataroma.com/m/m_activity.php?m=BRK'),' · ',
      link('Отчёт 13F от 16.11.2026','https://www.sec.gov/Archives/edgar/data/1067983/000119312526463399/0001193125-26-463399-index.htm'),' · ',
      link('SEC EDGAR',sources.sec),' · ',link('Официальный сайт Berkshire','https://www.berkshirehathaway.com/'),' · ',
      link('Письма акционерам',sources.letters));
    const refresh=txt('button','Проверить обновления');refresh.type='button';refresh.className='editor-btn';
    box.append(references,refresh,status,content);page.append(box);
    let loaded=false;
    const actions={new:'Новая позиция',increased:'Увеличена',reduced:'Сокращена',closed:'Закрыта'};
    async function load(){
      if(refresh.disabled)return;
      refresh.disabled=true;status.textContent='Загружаем данные Dataroma…';
      try{
        const data=await getJson('/api/berkshire/tracking');
        status.textContent='На '+day(data.period)+' · '+data.holdings.length+' позиций · '+money(data.value_usd)+' · Dataroma';
        content.replaceChildren(table(['Тикер','Компания','Акций','Стоимость','Доля'],data.holdings.map(h=>
          [h.ticker,h.name,number(h.shares,0),money(h.value_usd),number(h.weight_pct)+'%'])));
        content.append(txt('h3','Квартальные изменения'),
          txt('p','Изменения раскрытых позиций. Даты и цены отдельных сделок в этих данных отсутствуют.'));
        if(data.activity?.length){
          const quarter=txt('select','');quarter.setAttribute('aria-label','Квартал раскрытия');
          const moves=txt('div','');
          data.activity.forEach((entry,index)=>{const option=txt('option',entry.quarter);option.value=index;quarter.append(option)});
          function showQuarter(){
            const rows=data.activity[Number(quarter.value)].changes;
            moves.replaceChildren(rows.length?table(['Тикер','Компания','Изменение','Акций'],
              rows.map(row=>[row.ticker,row.name,actions[row.kind],signed(row.change,'шт.')])):txt('p','Изменений за квартал нет.'));
          }
          quarter.onchange=showQuarter;showQuarter();content.append(quarter,moves);
        }else content.append(txt('p','История изменений временно недоступна.'));
        loaded=true;
      }catch(error){status.textContent='Dataroma временно недоступна. Ссылки на источники доступны выше.'}
      finally{refresh.disabled=false}
    }
    refresh.onclick=load;
    return ()=>{if(!loaded)load()};
  }
  function addDisclosure(page){
    const overview=card('Раскрытый портфель SEC 13F'), holdings=card('Активы'), changes=card('Изменения за квартал'),
          history=card('История раскрытий'), reports=card('Отчётность'), events=card('Существенные события');
    const panels=[overview,holdings,changes,history,reports,events];
    const bodies=panels.map(panel=>{const b=txt('div','');panel.hidden=panel!==overview;panel.append(b);page.append(panel);return b});
    let loading=false,loaded=false;
    async function load(){
      if(loaded||loading)return;
      loading=true;bodies[0].textContent='Загружаем раскрытия SEC…';
      try{
        const data=await getJson('/api/berkshire/disclosures');
        bodies.forEach(b=>b.replaceChildren());
        const latest=data.latest;
        bodies[0].append(txt('p', latest?'На '+day(latest.period)+' · '+money(latest.value_usd)+' · подано '+day(latest.filed):'Отчёт 13F пока недоступен.'),
          txt('p','13F охватывает раскрываемые позиции в акциях. Денежные средства показаны отдельно по отчётности компании.'));
        if(data.cash)bodies[0].append(txt('p','Деньги и эквиваленты на '+day(data.cash.date)+' · '+money(data.cash.value_usd)),link('Отчёт с данными о денежных средствах',data.cash.url));
        if(latest?.holdings.length)bodies[1].append(table(['Компания','CUSIP','Количество','Стоимость','Доля'],latest.holdings.map(h=>[h.name,h.cusip,number(h.shares,0),money(h.value_usd),number(h.weight_pct)+'%'])));
        else bodies[1].append(txt('p','Таблица позиций SEC недоступна.'));
        bodies[2].append(txt('p','Разница по количеству бумаг между двумя первоначальными отчётами. Сплиты, реорганизации и поправки могут влиять на сравнение.'));
        const changeNames={new:'Новая',closed:'Исчезла',increased:'Увеличена',reduced:'Сокращена'};
        if(data.changes.length)bodies[2].append(table(['Компания','Изменение','Акций'],data.changes.map(c=>[c.name,changeNames[c.kind],signed(c.change,'шт.')])));
        else bodies[2].append(txt('p','Изменений не найдено или нет данных для двух кварталов.'));
        if(data.quarters.length)bodies[3].append(table(['Квартал','Стоимость раскрытых акций','Документ'],data.quarters.map(q=>[day(q.period),money(q.value_usd),link(q.form,q.url)])));
        bodies[4].append(link('Письма акционерам Berkshire Hathaway',sources.letters));
        for(const row of data.reports){const item=txt('p','');item.append(link(row.form+' · '+day(row.filed),row.url));bodies[4].append(item)}
        for(const row of data.events){const item=txt('p','');item.append(link(row.form+' · '+day(row.filed),row.url));bodies[5].append(item)}
        if(!data.events.length)bodies[5].append(txt('p','Отчёты о событиях недоступны.'));
        panels.forEach(panel=>panel.hidden=false);loaded=true;
      }catch(error){
        const retry=txt('button','Повторить загрузку');retry.type='button';retry.onclick=load;
        bodies[0].replaceChildren(txt('p','Раскрытия SEC недоступны. '),link('Открыть EDGAR',sources.sec),retry);
      }finally{loading=false}
    }
    return load;
  }
  const benchmarkHost=document.createDocumentFragment();
  const benchmark=addChart(benchmarkHost,false);
  el('benchmarkAnchor').replaceWith(benchmarkHost);
  const berkshire=el('berkshireAnalytics'), body=el('berkshireAnalyticsBody');
  const stock=addChart(body,true), tracking=addTracking(body);
  const official=txt('details','');official.className='card full';
  official.append(txt('summary','Официальные раскрытия SEC'));
  const reports=txt('div','');reports.className='grid';official.append(reports);body.append(official);
  const disclosure=addDisclosure(reports);
  official.addEventListener('toggle',()=>{if(official.open&&berkshire.open&&state.page==='performance')disclosure()});
  function loadBerkshire(){
    if(state.page==='performance'&&berkshire.open){stock();tracking();if(official.open)disclosure()}
  }
  berkshire.addEventListener('toggle',loadBerkshire);
  document.addEventListener('workspacechange',()=>{
    if(state.page==='performance'){benchmark();loadBerkshire()}
  });
})();
