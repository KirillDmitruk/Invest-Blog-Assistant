/* Consolidated capital and manual Walt positions. */
(() => {
  const section = (id, html) => {
    const n=document.createElement('section');n.id='page-'+id;n.className='section';n.innerHTML=html;
    document.querySelector('main footer').before(n);
    const b=txt('button',id==='assets'?'Все активы':'Walt');b.type='button';b.dataset.page=id;
    b.onclick=()=>showPage(id);document.querySelector('.nav').append(b);
    return n;
  };
  section('assets', `
    <div class="editor-toolbar"><label>Показывать <select id="assetsFilter" class="editor-input"><option value="all">Весь капитал</option><option value="tinvest">Т-Инвестиции</option><option value="walt">Walt</option></select></label><div class="editor-buttons"><button type="button" id="assetsAdd">Добавить оценку</button><button type="button" id="assetsRefresh">Обновить обзор</button><button type="button" id="assetsSnapshot">Сохранить снимок</button><button type="button" id="assetsOpenWalt">Позиции Walt</button></div></div>
    <div id="assetsFeedback" role="status"></div><div id="assetsLiveStatus" class="capital-live-status"></div><div id="assetsWarnings"></div>
    <div class="grid">
      <div class="card half capital-hero"><div class="name">Стоимость портфеля</div><h2 id="assetsTotalRub">—</h2><p class="hint" id="assetsTotalHint"></p></div>
      <div class="card half capital-hero capital-hero-secondary"><div class="name">Эквивалент в USD</div><h2 id="assetsTotalUsd">—</h2><p class="hint" id="assetsAvailable"></p></div>
      <div class="card full capital-composition"><div class="editor-toolbar"><h2>Состав портфеля</h2>
        <div class="editor-buttons"><button type="button" id="capitalByMarkets" aria-pressed="true">По рынкам</button>
        <button type="button" id="capitalByPlatforms" aria-pressed="false">По площадкам</button></div></div>
        <div class="capital-layout">
          <div class="capital-plot"><div id="capitalDonut" class="capital-donut" aria-hidden="true"><div><span id="capitalDonutLabel"></span><strong id="capitalDonutTotal"></strong></div></div></div>
          <div id="capitalLegend" class="capital-legend"></div>
        </div>
        <p class="hint" id="capitalChartNote"></p><div id="assetsAllocation" class="capital-breakdown"></div>
      </div>
      <div class="card full"><h2>Оценка баланса</h2><div id="assetsBalanceReview" class="balance-review"></div>
        <p class="hint">Рынок Т-Инвестиций определён по брокерскому счёту. У фондов может быть другая география и валюта активов.</p></div>
      <div class="card half"><h2>Т-Инвестиции</h2><div id="assetsBroker"></div><button type="button" class="editor-btn" id="assetsBrokerLink">Открыть аналитику брокера</button></div>
      <div class="card half"><h2>Walt</h2><div id="assetsWalt"></div><p class="hint">Котировки CoinGecko. Количество из скриншотов оценено по стоимости позиции и цене токена. После покупок и продаж его нужно обновить.</p></div>
      <div class="card full"><div class="editor-toolbar"><h2>Bybit</h2><button type="button" id="assetsBybitRefresh">Обновить Bybit</button></div>
        <div id="assetsBybitStatus" class="hint"></div><div id="assetsBybitFeedback" role="status"></div>
        <div id="assetsBybitAccounts" class="scroll"></div></div>
      <details class="card full" id="assetsManualPanel"><summary>Ручные оценки</summary><div id="assetsManualFeedback" role="status"></div>
      <details id="assetsManualDetails"><summary id="assetsManualTitle">Новая оценка</summary>
        <form id="assetsManualForm" class="goal-form">
          <label>Площадка<select id="assetsManualSource" required></select></label>
          <label>Счёт или актив<input id="assetsManualName" required maxlength="150" placeholder="Например, Nvidia или основной счёт"></label>
          <label>Валюта<select id="assetsManualCurrency"><option value="RUB">₽ · RUB</option><option value="USD">$ · USD</option><option value="USDT">USDT</option></select></label>
          <label>Стоимость на дату оценки<input id="assetsManualValue" inputmode="decimal" required></label>
          <label>Дата оценки<input id="assetsManualDate" type="date" required></label>
          <label>Прибыль или убыток<select id="assetsManualPnlMode"><option value="">Неизвестно</option><option value="amount">В валюте оценки</option><option value="pct">В процентах</option></select></label>
          <label id="assetsManualPnlField" style="display:none">Результат со знаком<input id="assetsManualPnl" inputmode="decimal" placeholder="Например, +15 или −6,5"></label>
          <label data-walt-reference>Тикер Walt<select id="assetsManualSymbol"></select></label>
          <label data-walt-reference>Цена токена на дату оценки, USD<input id="assetsManualAnchor" inputmode="decimal"></label>
          <label data-walt-reference>Точное количество, если известно<input id="assetsManualQuantity" inputmode="decimal"></label>
          <label style="display:flex;align-items:center"><input id="assetsManualLocked" type="checkbox" style="width:auto"> Актив заблокирован</label>
          <div class="goal-actions"><button id="assetsManualSave" type="submit">Сохранить</button><button id="assetsManualReset" type="button">Очистить форму</button></div>
        </form>
        <p class="hint" id="assetsManualSourceHint"></p>
      </details>
      <div id="assetsManualList" class="scroll"></div></details>
      <div class="card full"><h2>Курс для пересчёта USD → RUB</h2><form id="assetsFxForm" class="goal-form"><label>Рублей за 1 USD<input id="assetsFxRate" type="text" inputmode="decimal" required placeholder="Например, 95.50"></label><label>Дата курса<input id="assetsFxDate" type="date" required></label><div class="goal-actions"><button type="submit">Сохранить курс</button><button type="button" id="assetsFxCbr">Получить курс ЦБ</button><button type="button" id="assetsFxReset">Отменить изменения</button></div></form><p class="hint" id="assetsFxInfo"></p><p class="hint">Курс ЦБ используется для справочного пересчёта, а не как цена покупки или продажи USDT. Цены позиций он не обновляет.</p></div>
      <div class="card full"><h2>История оценок</h2><div id="assetsHistory" class="scroll"></div><p class="hint">Снимки сохраняются при изменении позиций, курса и по кнопке. Это история стоимости, а не доходности: изменения включают покупки, продажи и переводы. Общая доходность недоступна без истории операций.</p></div>
      <div class="card full"><div class="editor-toolbar"><h2>Месячная сводка</h2><button type="button" id="assetsMonthlySync">Обновить в облаке</button></div>
        <div id="assetsMonthlyFeedback" role="status"></div><p class="hint">Для черновика в Telegram передаются итог, доли и прогресс по целям.</p></div>
    </div>`);
  section('walt', `
    <div class="editor-buttons"><button type="button" id="waltOverview">Все активы</button><button type="button" id="waltRefresh">Обновить список</button></div>
    <div id="waltFeedback" role="status"></div>
    <div class="grid">
      <div class="card half capital-hero"><div class="name">Стоимость Walt</div><h2 id="waltValue">—</h2><p class="hint" id="waltPriceCoverage"></p></div>
      <div class="card half capital-hero capital-hero-secondary"><div class="name">Свободный USDT по журналу</div><h2 id="waltCashValue">—</h2><p class="hint" id="waltCashFlows"></p></div>
      <div class="card full"><h2>Движения Walt</h2><div id="waltCashFeedback" role="status"></div>
        <form id="waltCashForm" class="goal-form">
          <label>Операция<select id="waltCashKind"><option value="deposit">Пополнение</option><option value="withdrawal">Вывод</option>
            <option value="purchase">Из USDT в позицию</option><option value="sale">Из позиции в USDT</option></select></label>
          <label>Сумма USDT<input id="waltCashAmount" inputmode="decimal" required placeholder="Например, 50"></label>
          <label>Дата<input id="waltCashDate" type="date" required></label>
          <label>Заметка<input id="waltCashNote" maxlength="400" placeholder="Откуда поступили средства"></label>
          <label class="cash-check"><input id="waltCashReflected" type="checkbox"> Уже отражено в портфеле</label>
          <div class="goal-actions"><button type="submit">Записать движение</button></div>
        </form>
        <p class="hint" id="waltCashHelp"></p>
        <details id="waltCashHistory"><summary>История движений</summary><div id="waltCashRows"></div></details>
      </div>
      <div class="card full"><h2>Рыночные позиции Walt</h2><div id="waltQuotedPositions" class="capital-breakdown"></div></div>
      <details class="card half"><summary id="waltFormTitle">Добавить позицию с точным количеством</summary>
    <form id="waltForm" class="goal-form">
      <label>Точный тикер<input id="waltSymbol" maxlength="40" required placeholder="BTC, USDT, SPYx"></label>
      <label>Название<input id="waltName" maxlength="150" required placeholder="Название из Walt"></label>
      <label>Тип актива<select id="waltKind"><option value="crypto">Криптовалюта</option><option value="stablecoin">Стейблкоин</option><option value="tokenized_stock">Токенизированная акция</option><option value="tokenized_etf">Токенизированный фонд</option><option value="other">Другое</option></select></label>
      <label>Количество<input id="waltQuantity" type="text" inputmode="decimal" required placeholder="Например, 0.01234567"></label>
      <label>Цена одной единицы, USD<input id="waltPrice" type="text" inputmode="decimal" placeholder="Нет цены — оставь пустым"></label>
      <label>Дата оценки<input id="waltDate" type="date" required></label>
      <label>Всего потрачено, USD (если известно)<input id="waltCost" type="text" inputmode="decimal" placeholder="Необязательно, с учётом комиссий"></label>
      <label>Заметка<input id="waltNotes" maxlength="1500" placeholder="Источник цены, ограничения, Earn"></label>
      <div class="goal-actions"><button type="submit" id="waltSave">Сохранить</button><button type="button" id="waltReset">Новая позиция</button></div>
    </form><p class="hint">Для позиций со скриншотов измени существующую запись через «Изменить». Введи количество и цену, которые показывает Walt.</p></details>
    <details class="card half"><summary>Позиции с точным количеством</summary><div id="waltTotals"></div><div class="scroll" id="waltPositions"></div></details></div>`);

  let data=null, selected=null, fxRevision=0, loading=0, liveBusy=false;
  const form=el('waltForm');
  const manualForm=el('assetsManualForm'), manualSource=el('assetsManualSource');
  const manualMode=el('assetsManualPnlMode'), manualDate=el('assetsManualDate');
  const manualSymbol=el('assetsManualSymbol');
  const manualLocked=el('assetsManualLocked'), manualCurrency=el('assetsManualCurrency');
  const manualButton=el('assetsManualSave');
  let manualSelected=null, manualSaved='';
  let capitalMode='markets', cashRequest=null;
  const fields=['waltSymbol','waltName','waltKind','waltQuantity','waltPrice','waltDate','waltCost','waltNotes'];
  const today=()=>new Date().toLocaleDateString('en-CA',{timeZone:'Europe/Moscow'});
  el('waltDate').value=el('assetsFxDate').value=today();
  el('waltDate').max=el('assetsFxDate').max=today();
  manualDate.value=manualDate.max=today();
  el('waltCashDate').value=el('waltCashDate').max=today();
  const snapshot=()=>JSON.stringify(fields.map(id=>el(id).value));
  let saved=snapshot();
  const fxSnapshot=()=>JSON.stringify([el('assetsFxRate').value,el('assetsFxDate').value]);
  let savedFx=fxSnapshot();
  const dirty=()=>snapshot()!==saved;
  const canReplace=()=>!dirty()||confirm('Есть несохранённые изменения позиции Walt. Заменить их?');
  const usd=v=>v===null||v===undefined?'Нет полной оценки':new Intl.NumberFormat('ru-RU',{style:'currency',currency:'USD'}).format(Number(v));
  const feedback=(id,message,bad=false)=>el(id).replaceChildren(alertNode(message,bad?'warning':'info'));
  const decimal=id=>el(id).value.trim().replace(/\s/g,'').replace(',','.').replace('−','-');
  const optional=id=>decimal(id)||null;
  const errorText=e=>typeof e.message==='string'?e.message:'Не удалось выполнить действие';
  async function mutate(path,method,payload){
    if(!state.editorToken)state.editorToken=(await getJson('/api/editor-token')).token;
    // Format validation errors as readable text instead of [object Object].
    const response=await fetch('/api/assets'+path,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':state.editorToken},body:JSON.stringify(payload)});
    const result=await response.json().catch(()=>({}));
    if(!response.ok){const detail=result.detail;throw Error(Array.isArray(detail)?detail.map(x=>x.loc.slice(1).join('.')+': '+x.msg).join('; '):detail||'Ошибка сохранения')}
    return result;
  }
  function reset(){selected=null;form.reset();el('waltDate').value=today();el('waltFormTitle').textContent='Добавить позицию с точным количеством';saved=snapshot()}
  function edit(p){if(el('waltSave').disabled||!canReplace())return;selected=p;const values=[p.symbol,p.name,p.kind,p.quantity,p.unit_price_usd??'',p.valued_on,p.cost_usd??'',p.notes];fields.forEach((id,i)=>el(id).value=values[i]);saved=snapshot();el('waltFormTitle').textContent='Редактирование · '+p.symbol;form.closest('details').open=true;form.scrollIntoView({behavior:'smooth',block:'center'})}
  const nativeMoney=(value,currency)=>currency==='USD'?usd(value):currency==='USDT'
    ?Number(value).toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+' USDT'
    :rub(Number(value));
  const signed=(value,format)=>(Number(value)>0?'+':'')+format(value);
  const markUsd=value=>Number(value).toLocaleString('ru-RU',{maximumFractionDigits:6})+' $';
  const timeMsk=stamp=>new Date(stamp).toLocaleString('ru-RU',
    {timeZone:'Europe/Moscow',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})+' МСК';
  const manualSnapshot=()=>JSON.stringify([...manualForm.elements].filter(x=>x.tagName!=='BUTTON').map(x=>x.type==='checkbox'?x.checked:x.value));
  const canReplaceManual=()=>manualSnapshot()===manualSaved||confirm('Заменить несохранённую оценку?');
  function updateManualControls(preferredSymbol=manualSymbol.value){
    const source=manualSource.value, isWalt=source.startsWith('walt_'), isBroker=source==='tinvest';
    manualCurrency.disabled=manualLocked.disabled=isBroker||isWalt;
    if(isBroker||isWalt){manualCurrency.value=isBroker?'RUB':'USD';manualLocked.checked=false}
    el('assetsManualPnlField').style.display=manualMode.value?'':'none';
    el('assetsManualPnl').required=!!manualMode.value;
    for(const field of manualForm.querySelectorAll('[data-walt-reference]'))field.style.display=isWalt?'':'none';
    const symbols=data?.walt_quote_symbols?.[source]??[];
    manualSymbol.replaceChildren(new Option('Без переоценки',''),...symbols.map(symbol=>new Option(symbol,symbol)));
    if(symbols.includes(preferredSymbol))manualSymbol.value=preferredSymbol;
    el('assetsManualSourceHint').textContent=isBroker?'При подключённом счёте используется сумма из API Т-Инвестиций.':
      isWalt?'Для переоценки выбери тикер и введи цену на дату снимка или точное количество.':
      'Суммы и результат можно внести без цены покупки. Доходность всего портфеля по ним не рассчитывается.';
  }
  function resetManual(){
    manualSelected=null;manualForm.reset();manualDate.value=today();
    el('assetsManualTitle').textContent='Новая оценка';updateManualControls('');manualSaved=manualSnapshot();
  }
  function editManual(row){
    if(manualButton.disabled||!canReplaceManual())return;
    manualSelected=row;manualSource.value=row.source;manualCurrency.value=row.currency;
    el('assetsManualName').value=row.name;el('assetsManualValue').value=row.value;manualDate.value=row.valued_on;
    manualLocked.checked=!!row.locked;
    manualMode.value=row.pnl_amount!==null?'amount':row.pnl_pct!==null?'pct':'';
    el('assetsManualPnl').value=row.pnl_amount??row.pnl_pct??'';
    el('assetsManualAnchor').value=row.anchor_price_usd??'';
    el('assetsManualQuantity').value=row.quantity??'';
    updateManualControls(row.quote_symbol??'');manualSaved=manualSnapshot();
    el('assetsManualTitle').textContent='Редактирование · '+row.name;
    el('assetsManualPanel').open=true;el('assetsManualDetails').open=true;el('assetsManualName').focus();
  }
  function renderManual(){
    if(!manualSource.options.length){
      manualSource.replaceChildren(...Object.entries(data.manual_sources).map(([key,label])=>new Option(label,key)));
      updateManualControls();manualSaved=manualSnapshot();
    }
    const rows=data.manual.map(row=>{
      let result='—';
      if(row.display_pnl_pct!==null)result=signed(row.display_pnl_pct,v=>Number(v).toLocaleString('ru-RU')+'%');
      if(row.display_pnl_amount!==null){
        const change=signed(row.display_pnl_amount,v=>nativeMoney(v,row.currency));
        result=result==='—'?change:result+' (≈ '+change+')';
      }
      const editButton=txt('button','Изменить');editButton.type='button';editButton.onclick=()=>editManual(row);
      const remove=txt('button','Убрать');remove.type='button';remove.onclick=async()=>{
        if(manualButton.disabled||(manualSelected?.id===row.id&&!canReplaceManual()))return;
        if(!confirm('Убрать оценку «'+row.name+'» из текущего капитала?'))return;
        remove.disabled=true;
        try{
          await mutate('/manual/'+row.id,'DELETE',{revision:row.revision});
          if(manualSelected?.id===row.id)resetManual();
          await refresh();feedback('assetsManualFeedback','Оценка убрана из текущего капитала.');
        }catch(error){feedback('assetsManualFeedback',errorText(error),true)}
        finally{remove.disabled=false}
      };
      const actions=txt('div','');actions.className='editor-buttons';actions.append(editButton,remove);
      return [row.name,row.source_label,nativeMoney(row.display_value,row.currency),result,
        row.estimated_cost===null?'—':'≈ '+nativeMoney(row.estimated_cost,row.currency),row.valued_on,
        row.locked?'Заблокирован':row.included?'Учитывается':row.source==='bybit'?'Заменена снимком Bybit':'Заменена снимком брокера',actions];
    });
    table('assetsManualList',['Актив','Площадка','Стоимость','Плюс / минус','Расчётная себестоимость','Дата','Статус',''],
      rows.map(row=>[...row.slice(0,-1),'']));
    el('assetsManualList').querySelectorAll('tr').forEach((tr,index)=>{
      if(index)tr.lastElementChild.append(rows[index-1].at(-1));
    });
  }
  const capitalStyles={
    tinvest:['Т-Инвестиции','#f5c260'], sber:['Сбер','#58d5ae'],
    walt_other:['Walt · акции и фонды','#a79aff'], walt_crypto:['Walt · крипто','#57ccec'],
    walt_cash:['Walt · свободный USDT','#a4d991'],
    cifra:['Cifra','#ff8ab8'], bybit:['Bybit','#ff9f69'], locked:['Заблокированные активы','#8dabe7'],
    cash:['Наличные','#83d6b7'],
    other:['Другие площадки','#b6c5d9'],
  };
  const marketColors={russia:'#f5c260',international:'#a79aff',crypto:'#57ccec',gold:'#ffa872',
    cash:'#a4d991',savings:'#58d5ae',unclassified:'#b6c5d9'};
  function capitalPosition(row){
    const line=txt('div','');line.className='capital-position';
    const name=txt('span','');name.append(txt('strong',row.label));
    const details=[];
    if(row.quote)details.push('Цена '+markUsd(row.quote.price_usd),timeMsk(row.quote.as_of)+(row.quote.stale?' · последняя котировка':''));
    else if(row.average_cost_usd!=null)details.push('Оценка из Walt');
    if(row.average_cost_usd!=null)details.push('Средняя покупка ≈ '+markUsd(row.average_cost_usd));
    if(details.length){const detail=txt('small',details.join(' · '));detail.className='capital-quote';name.append(detail)}
    const value=txt('strong',row.currency?nativeMoney(row.value_native,row.currency):
      row.value_usd?usd(row.value_usd):rub(Number(row.value_rub)));
    const numbers=txt('span','');numbers.className='capital-position-values';numbers.append(value);
    if(row.pnl_amount!=null){
      const percent=row.pnl_pct==null?'':' · '+signed(row.pnl_pct,v=>Number(v).toLocaleString('ru-RU')+'%');
      const pnl=txt('small',signed(row.pnl_amount,v=>nativeMoney(v,row.currency))+percent);
      pnl.className=Number(row.pnl_amount)<0?'capital-loss':Number(row.pnl_amount)>0?'capital-gain':'';
      numbers.append(pnl);
    }
    line.append(name,numbers);
    if(row.manual_id){
      const edit=txt('button','Изменить');edit.type='button';
      edit.onclick=()=>{
        if(state.page==='walt')showPage('assets');
        editManual(data.manual.find(item=>item.id===row.manual_id));
      };
      line.append(edit);
    }
    return line;
  }
  function renderCapital(filter,totalRub){
    const opened=new Set([...el('assetsAllocation').querySelectorAll('details[open]')].map(node=>node.dataset.group));
    const groups=new Map();
    for(const row of data.allocation){
      if(filter!=='all'&&row.source!==filter)continue;
      const key=capitalMode==='markets'?row.market:row.group??row.source;
      if(!groups.has(key))groups.set(key,{rows:[],rubles:0,priced:true});
      const group=groups.get(key);group.rows.push(row);
      if(row.value_rub===null||row.value_rub===undefined)group.priced=false;
      else group.rubles+=Number(row.value_rub);
    }
    const plot=el('capitalDonut'),legend=el('capitalLegend'),breakdown=el('assetsAllocation');
    legend.replaceChildren();breakdown.replaceChildren();
    const styles=capitalMode==='markets'?Object.fromEntries(
      Object.entries(data.markets).map(([key,label])=>[key,[label,marketColors[key]]])):capitalStyles;
    const visible=Object.entries(styles).filter(([key])=>groups.has(key));
    const positive=visible.reduce((sum,[key])=>sum+Math.max(0,groups.get(key).rubles),0);
    const ready=totalRub!==null&&positive>0;
    const negative=visible.some(([key])=>groups.get(key).rubles<0);
    const slices=[];
    let offset=0;
    el('capitalDonutLabel').textContent='В портфеле';
    el('capitalDonutTotal').textContent=totalRub===null?'—':rub(Number(totalRub));
    el('capitalChartNote').textContent=!ready?'Доли появятся, когда будет доступна общая оценка.':
      negative?'Диаграмма показывает положительные остатки. Отрицательные суммы видны в разбивке.':'';
    for(const [key,[label,color]] of visible){
      const group=groups.get(key),share=ready&&group.rubles>=0?group.rubles/positive:0;
      if(share>0){
        const end=offset+share*100;
        slices.push(color+' '+offset+'% '+end+'%');offset=end;
      }
      const summary=txt('summary','');
      const block=document.createElement('details');block.className='capital-group';block.dataset.group=key;
      block.style.setProperty('--capital-accent',color);block.open=opened.has(key);
      const labelValue=group.priced?rub(group.rubles):'Нет курса';
      const shareLabel=share>0?(share*100).toLocaleString('ru-RU',{maximumFractionDigits:1})+'%':'';
      summary.append(txt('strong',label),txt('span',labelValue));
      block.append(summary);
      for(const row of group.rows)block.append(capitalPosition(row));
      const item=txt('button','');item.type='button';item.className='capital-legend-item';
      item.style.setProperty('--capital-accent',color);
      item.append(txt('span',label),txt('strong',labelValue),txt('small',shareLabel));
      item.onclick=()=>{block.open=true;summary.focus();block.scrollIntoView({block:'nearest',behavior:'smooth'})};
      legend.append(item);breakdown.append(block);
    }
    if(!visible.length)legend.append(txt('p','Пока нет оценённых позиций.'));
    plot.style.setProperty('--capital-slices',slices.length?'conic-gradient('+slices.join(',')+')':'var(--line)');
  }
  const movementNames={deposit:'Пополнение',withdrawal:'Вывод',purchase:'Из USDT в позицию',sale:'Из позиции в USDT'};
  function renderWaltCash(){
    const cash=data.walt.cash;
    el('waltValue').textContent=usd(data.walt.total_usd);
    el('waltCashValue').textContent=nativeMoney(cash.balance_usdt,'USDT');
    el('waltPriceCoverage').textContent=data.walt.tracked
      ?'Рыночные цены · свежие '+data.walt.fresh_quotes+' из '+data.walt.tracked:'Оценка по сохранённым позициям';
    el('waltCashFlows').textContent=cash.has_records?'Пополнения '+nativeMoney(cash.deposits_usdt,'USDT')+
      ' · выводы '+nativeMoney(cash.withdrawals_usdt,'USDT'):'Журнал пока пуст';
    const rows=el('waltCashRows');rows.replaceChildren();
    for(const entry of cash.movements){
      const row=txt('div','');row.className='cash-movement';
      const info=txt('div','');info.append(txt('strong',movementNames[entry.kind]+' · '+nativeMoney(entry.amount_usdt,'USDT')),
        txt('p',[entry.occurred_on,entry.reflected?'В журнале, без изменения остатка':'',entry.note].filter(Boolean).join(' · ')));
      const undo=txt('button','Отменить запись');undo.type='button';
      undo.onclick=async()=>{
        if(!confirm('Отменить запись в журнале Walt?'))return;
        undo.disabled=true;
        try{await mutate('/walt/movements/'+entry.id,'DELETE',{});await refresh();
          feedback('waltCashFeedback','Запись отменена. Остаток пересчитан.')}
        catch(error){feedback('waltCashFeedback',errorText(error),true)}
        finally{undo.disabled=false}
      };
      row.append(info,undo);rows.append(row);
    }
    if(!cash.movements.length)rows.append(txt('p','Движений ещё нет.'));
  }
  function renderWaltHoldings(){
    const host=el('waltQuotedPositions');
    const opened=new Set([...host.querySelectorAll('details[open]')].map(node=>node.dataset.holdingGroup));
    host.replaceChildren();
    for(const key of ['walt_other','walt_crypto']){
      const rows=data.allocation.filter(row=>row.group===key);
      if(!rows.length)continue;
      const [label,color]=capitalStyles[key];
      const group=txt('details','');group.className='capital-group';group.dataset.holdingGroup=key;
      group.style.setProperty('--capital-accent',color); group.open=opened.has(key);
      const total=rows.reduce((sum,row)=>sum+Number(row.value_native??row.value_usd??0),0);
      const summary=txt('summary','');summary.append(txt('strong',label),txt('span',usd(total)));
      group.append(summary,...rows.map(capitalPosition));host.append(group);
    }
    if(!host.childElementCount)host.append(txt('p','Позиции пока не внесены.'));
  }
  function renderBalanceReview(){
    for(const id of ['assetsBalanceReview','riskCapitalReview']){
      const holder=el(id);holder.replaceChildren();
      for(const fact of data.balance_review){
        const item=txt('div','');item.className='balance-fact';
        item.append(txt('strong',fact.title),txt('p',fact.text));holder.append(item);
      }
    }
    const bonds=data.allocation.find(row=>row.asset_class==='bonds');
    const total=Number(data.combined.total_rub);
    el('bondsCapitalContext').textContent=bonds&&total>0
      ?rub(Number(bonds.value_rub))+' в облигациях · '+(Number(bonds.value_rub)/total*100).toLocaleString('ru-RU',{maximumFractionDigits:1})+'% всего капитала'
      :'Доля в общем капитале появится, когда будут доступны оценки.';
  }
  function render(){
    if(!data)return;
    const filter=el('assetsFilter').value,rate=data.fx.usd_rub?Number(data.fx.usd_rub):null;
    const broker=data.broker.total_rub,walt=data.walt.total_usd;
    const totalRub=filter==='all'?data.combined.total_rub:filter==='tinvest'?broker:(walt!==null&&rate?Number(walt)*rate:null);
    const totalUsd=filter==='walt'?walt:(totalRub!==null&&rate?Number(totalRub)/rate:null);
    el('assetsTotalRub').textContent=totalRub===null?'Нет полной оценки':rub(Number(totalRub));
    el('assetsTotalUsd').textContent=usd(totalUsd);
    el('assetsTotalHint').textContent=totalRub===null?'Доступные оценки показаны ниже.':'Сумма последних сохранённых оценок.';
    el('assetsAvailable').textContent=filter==='all'&&data.combined.available_rub!==null&&Number(data.combined.locked_rub)>0
      ?'Без заблокированных активов · '+rub(Number(data.combined.available_rub))+
        (data.combined.available_usd===null?'':' / '+usd(data.combined.available_usd)):'';
    el('assetsWarnings').replaceChildren(...data.warnings.map(x=>alertNode(x,'warning')));
    const brokerBox=el('assetsBroker');brokerBox.replaceChildren(txt('p','Известная сумма: '+rub(Number(data.broker.known_total_rub))));
    if(data.broker.manual_date)brokerBox.append(txt('strong','Ручная оценка · '+rub(Number(broker))+' · '+data.broker.manual_date));
    for(const [i,a] of data.broker.accounts.entries())brokerBox.append(txt('p','Счёт '+(i+1)+' · '+rub(Number(a.total_rub))+' · '+
      (a.source==='api'?'API · '+timeMsk(a.captured_at):'Снимок · '+a.day)));
    if(!data.broker.accounts.length)brokerBox.append(txt('p','Сначала выполни синхронизацию Т-Инвестиций.'));
    const waltEntries=data.positions.filter(p=>p.included).length+
      data.manual.filter(row=>row.source==='walt_crypto'||row.source==='walt_other').length;
    el('assetsWalt').replaceChildren(txt('p',data.walt.has_data?'Оценённая часть: '+usd(data.walt.known_total_usd):'Остатки ещё не внесены'),txt('p','Позиций: '+waltEntries+' · Без цены: '+data.walt.missing_prices.length));
    const liveStatus=[];
    if(data.tinvest_configured)liveStatus.push('Т-Инвестиции · '+(data.broker.accounts.some(row=>row.source==='api')?'сумма из API':'последний сохранённый снимок'));
    if(data.walt.tracked)liveStatus.push('Walt · свежие котировки '+data.walt.fresh_quotes+' из '+data.walt.tracked);
    if(liveStatus.length)liveStatus.push('Обновление раз в минуту на открытой странице');
    el('assetsLiveStatus').textContent=liveStatus.join(' · ');
    renderCapital(filter,totalRub);
    renderBalanceReview();
    renderWaltCash();
    renderWaltHoldings();
    renderManual();
    const bybit=data.bybit;
    el('assetsBybitStatus').textContent=bybit
      ?'Снимок Bybit · '+usd(bybit.total_usd)+' · '+new Date(bybit.captured_at).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК'
      :data.bybit_configured?'Ключ настроен. Обнови Bybit, чтобы получить баланс.':'До первого обновления используется ручная оценка. Для подключения добавь ключ Bybit в локальный .env.';
    const bybitNames={FundingAccount:'Финансирование',UnifiedTradingAccount:'Единый торговый аккаунт',Earn:'Earn',TradingBot:'Торговые боты'};
    if(bybit?.accounts.length)table('assetsBybitAccounts',['Раздел','Стоимость'],bybit.accounts.map(row=>[bybitNames[row.name]??row.name,usd(row.value_usd)]));
    else el('assetsBybitAccounts').replaceChildren();
    el('waltTotals').textContent=data.walt.total_usd===null?'Полная стоимость неизвестна. Известная часть: '+usd(data.walt.known_total_usd):'Итого: '+usd(data.walt.total_usd);
    const host=el('waltPositions');host.replaceChildren();
    if(!data.positions.length)host.append(txt('p',data.walt.has_data?'Ручные оценки по тикерам доступны в разделе «Все активы».':'Добавь первую позицию из Walt.'));
    for(const p of data.positions){const card=txt('div','');card.className='goal-item';card.append(txt('strong',p.symbol+' · '+p.name),txt('p',data.kinds[p.kind]+' · '+p.quantity+' ед. · '+(p.value_usd===null?'Нет цены':usd(p.value_usd))),txt('small','Оценка: '+p.valued_on+' · '+(p.included?'ручной ввод':'в общем капитале учтена сводная оценка')));
      const actions=txt('div','');actions.className='editor-buttons';const change=txt('button','Изменить');change.type='button';change.onclick=()=>edit(p);
      const remove=txt('button','Убрать позицию');remove.type='button';remove.onclick=async()=>{if(el('waltSave').disabled)return;if(selected?.id===p.id&&!canReplace())return;if(!confirm('Убрать '+p.symbol+' из текущего портфеля? История оценок сохранится.'))return;remove.disabled=true;try{await mutate('/walt/'+p.id,'DELETE',{revision:p.revision});if(selected?.id===p.id)reset();await refresh();feedback('waltFeedback','Позиция убрана. История сохранена.')}catch(e){feedback('waltFeedback',errorText(e),true)}finally{remove.disabled=false}};
      actions.append(change,remove);card.append(actions);host.append(card);
    }
    if(fxSnapshot()===savedFx){el('assetsFxRate').value=data.fx.usd_rub||'';el('assetsFxDate').value=data.fx.as_of||today();fxRevision=data.fx.revision;savedFx=fxSnapshot()}
    el('assetsFxInfo').textContent=data.fx.usd_rub?'Сохранённый курс: '+data.fx.usd_rub+' · '+data.fx.as_of+' · '+(data.fx.source==='cbr'?'Банк России':'ручной ввод'):'Курс ещё не сохранён.';
  }
  async function refresh(){const request=++loading;try{const result=await getJson('/api/assets/overview');if(request!==loading)return;data=result;render();
      try{const history=await getJson('/api/assets/history');if(request!==loading)return;table('assetsHistory',['Сохранено','Walt, USD','Общий портфель, ₽'],history.map(r=>[new Date(r.captured_at).toLocaleString('ru-RU'),r.walt.total_usd===null?'Неполная оценка':usd(r.walt.total_usd),r.combined.total_rub===null?'Неполная оценка':rub(Number(r.combined.total_rub))]))}catch{el('assetsHistory').replaceChildren(txt('p','История временно недоступна. Текущие данные сохранены.'))}
    }catch(e){feedback(state.page==='walt'?'waltFeedback':'assetsFeedback','Не удалось обновить данные: '+errorText(e),true)}}
  form.onsubmit=async e=>{e.preventDefault();const before=snapshot(),record=selected;const button=el('waltSave');button.disabled=true;
    try{const payload={symbol:el('waltSymbol').value,name:el('waltName').value,kind:el('waltKind').value,quantity:decimal('waltQuantity'),unit_price_usd:optional('waltPrice'),cost_usd:optional('waltCost'),valued_on:el('waltDate').value,notes:el('waltNotes').value};if(record)payload.revision=record.revision;
      const result=await mutate(record?'/walt/'+record.id:'/walt',record?'PUT':'POST',payload);selected=result;
      if(snapshot()===before)reset();else saved=before;
      await refresh();feedback('waltFeedback','Позиция сохранена. Общая оценка пересчитана; снимок добавлен в историю.');
    }catch(error){feedback('waltFeedback',errorText(error),true)}finally{button.disabled=false}};
  el('waltReset').onclick=()=>{if(!el('waltSave').disabled&&canReplace())reset()};
  manualSource.onchange=()=>{el('assetsManualAnchor').value='';el('assetsManualQuantity').value='';updateManualControls('')};
  manualMode.onchange=()=>updateManualControls();
  manualSaved=manualSnapshot();
  el('assetsAdd').onclick=()=>{el('assetsManualPanel').open=true;el('assetsManualDetails').open=true;el('assetsManualName').focus()};
  el('assetsBybitRefresh').onclick=async e=>{
    const button=e.currentTarget;button.disabled=true;
    try{
      await mutate('/bybit/refresh','POST',{});await refresh();
      feedback('assetsBybitFeedback','Снимок Bybit сохранён. Общий капитал пересчитан.');
    }catch(error){feedback('assetsBybitFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  el('assetsManualReset').onclick=()=>{if(!manualButton.disabled&&canReplaceManual())resetManual()};
  manualForm.onsubmit=async e=>{
    e.preventDefault();const record=manualSelected,before=manualSnapshot();manualButton.disabled=true;
    const payload={source:manualSource.value,name:el('assetsManualName').value,currency:manualCurrency.value,
      value:decimal('assetsManualValue'),valued_on:manualDate.value,locked:manualLocked.checked,
      pnl_amount:manualMode.value==='amount'?optional('assetsManualPnl'):null,
      pnl_pct:manualMode.value==='pct'?optional('assetsManualPnl'):null,
      quote_symbol:manualSymbol.value||null,
      anchor_price_usd:manualSymbol.value?optional('assetsManualAnchor'):null,
      quantity:manualSymbol.value?optional('assetsManualQuantity'):null};
    if(record)payload.revision=record.revision;
    try{
      const result=await mutate(record?'/manual/'+record.id:'/manual',record?'PUT':'POST',payload);
      if(manualSnapshot()===before){resetManual();el('assetsManualDetails').open=false}
      else{manualSelected=result;manualSaved=before}
      await refresh();feedback('assetsManualFeedback','Оценка сохранена. Общий капитал пересчитан.');
    }catch(error){feedback('assetsManualFeedback',errorText(error),true)}
    finally{manualButton.disabled=false}
  };
  el('assetsFxForm').onsubmit=async e=>{e.preventDefault();const before=fxSnapshot();const buttons=[...el('assetsFxForm').querySelectorAll('button')];buttons.forEach(b=>b.disabled=true);
    try{const result=await mutate('/fx','PUT',{rate:decimal('assetsFxRate'),as_of:el('assetsFxDate').value,revision:fxRevision});fxRevision=result.revision;savedFx=before;await refresh();feedback('assetsFeedback','Курс сохранён. Общая оценка пересчитана.')}catch(error){feedback('assetsFeedback',errorText(error),true)}finally{buttons.forEach(b=>b.disabled=false)}};
  el('assetsFxCbr').onclick=async e=>{if(fxSnapshot()!==savedFx&&!confirm('Заменить несохранённый курс значением ЦБ?'))return;const button=e.currentTarget,before=fxSnapshot();button.disabled=true;
    try{const result=await mutate('/fx/cbr','POST',{revision:fxRevision});fxRevision=result.revision;savedFx=before;await refresh();feedback('assetsFeedback','Получен официальный курс ЦБ. Цены активов Walt остаются введёнными вручную.')}catch(error){feedback('assetsFeedback',errorText(error),true)}finally{button.disabled=false}};
  el('assetsSnapshot').onclick=async e=>{const b=e.currentTarget;b.disabled=true;try{await mutate('/snapshot','POST',{});await refresh();feedback('assetsFeedback','Снимок сохранён по ранее сохранённым позициям и курсу.')}catch(error){feedback('assetsFeedback',errorText(error),true)}finally{b.disabled=false}};
  el('assetsMonthlySync').onclick=async e=>{
    const button=e.currentTarget;button.disabled=true;
    try{const result=await mutate('/monthly-report/sync','POST',{});
      feedback('assetsMonthlyFeedback',result.status==='saved'?'Сводка сохранена в облаке.':'Обновление уже выполняется.')}
    catch(error){feedback('assetsMonthlyFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  const cashForm=el('waltCashForm');
  function cashHelp(){
    const kind=el('waltCashKind').value;
    el('waltCashHelp').textContent=el('waltCashReflected').checked
      ?'Движение сохранится в истории. Стоимость портфеля останется прежней.'
      :kind==='deposit'?'Введи зачисленную сумму. Если деньги пришли с другой площадки в хабе, обнови баланс отправителя.'
      :kind==='withdrawal'?'Сумма вычитается из свободного остатка по журналу.'
      :'Запись меняет свободные USDT. Отдельно обнови количество и себестоимость позиции.';
  }
  el('waltCashKind').onchange=el('waltCashReflected').onchange=cashHelp;
  cashHelp();
  cashForm.onsubmit=async event=>{
    event.preventDefault();
    const button=cashForm.querySelector('button[type="submit"]');
    if(button.disabled)return;
    const fields={kind:el('waltCashKind').value,amount_usdt:decimal('waltCashAmount'),
      occurred_on:el('waltCashDate').value,note:el('waltCashNote').value,reflected:el('waltCashReflected').checked};
    const key=JSON.stringify(fields);
    if(cashRequest?.key!==key)cashRequest={key,id:crypto.randomUUID()};
    button.disabled=true;
    try{
      await mutate('/walt/movements','POST',{...fields,request_id:cashRequest.id});
      cashRequest=null;cashForm.reset();el('waltCashDate').value=today();cashHelp();
      await refresh();feedback('waltCashFeedback','Движение сохранено. Остаток пересчитан.');
    }catch(error){feedback('waltCashFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  el('assetsFxReset').onclick=()=>{if(data){el('assetsFxRate').value=data.fx.usd_rub||'';el('assetsFxDate').value=data.fx.as_of||today();fxRevision=data.fx.revision;savedFx=fxSnapshot()}};
  const active=()=>['assets','walt'].includes(state.page)&&!document.hidden;
  async function refreshLive(){
    if(liveBusy||!active())return;
    liveBusy=true;
    try{
      if(!data)await refresh();
      if(!data)return;
      const requests=[];
      if(data.tinvest_configured)requests.push(mutate('/tinvest/refresh','POST',{}));
      if(data.walt.tracked)requests.push(mutate('/walt/quotes/refresh','POST',{}));
      const results=await Promise.allSettled(requests);
      await refresh();
      const message=results.filter(item=>item.status==='rejected').map(item=>errorText(item.reason)).join(' ');
      if(active()){
        const target=state.page==='walt'?'waltFeedback':'assetsFeedback';
        const container=el(target);
        if(message){feedback(target,message,true);container.dataset.liveError='true'}
        else if(container.dataset.liveError==='true'){container.replaceChildren();delete container.dataset.liveError}
      }
    }finally{liveBusy=false}
  }
  el('assetsFilter').onchange=render;el('assetsRefresh').onclick=el('waltRefresh').onclick=refreshLive;
  function setCapitalMode(mode){
    capitalMode=mode;
    el('capitalByMarkets').setAttribute('aria-pressed',String(mode==='markets'));
    el('capitalByPlatforms').setAttribute('aria-pressed',String(mode==='platforms'));
    render();
  }
  el('capitalByMarkets').onclick=()=>setCapitalMode('markets');
  el('capitalByPlatforms').onclick=()=>setCapitalMode('platforms');
  el('assetsOpenWalt').onclick=()=>showPage('walt');el('waltOverview').onclick=()=>showPage('assets');el('assetsBrokerLink').onclick=()=>showPage('overview');
  document.addEventListener('workspacechange',()=>{
    if(active()){
      el('pageDesc').textContent=state.page==='assets'?'Инвестиционные счета, кошельки и заблокированные активы':'Рыночные позиции, пополнения и свободные USDT';
      refreshLive();
    }else if(['bonds','risk'].includes(state.page))refresh();
  });
  document.addEventListener('visibilitychange',()=>{if(active())refreshLive()});
  window.setInterval(()=>{if(active())refreshLive()},60000);
  window.addEventListener('beforeunload',e=>{if(dirty()||fxSnapshot()!==savedFx||manualSnapshot()!==manualSaved||el('waltCashAmount').value||el('waltCashNote').value){e.preventDefault();e.returnValue=''}});
})();
