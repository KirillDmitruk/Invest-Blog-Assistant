/* Consolidated capital and manually recorded holdings. */
(() => {
  const section = (id, html) => {
    const n=document.createElement('section');n.id='page-'+id;n.className='section';n.innerHTML=html;
    document.querySelector('main footer').before(n);
    const b=txt('button',id==='assets'?'Мой портфель':'Walt');b.type='button';b.dataset.page=id;
    b.onclick=()=>showPage(id);if(id==='assets')document.querySelector('.nav [data-page=overview]').before(b);else document.querySelector('.nav').append(b);
    return n;
  };
  section('assets', `
    <div class="editor-toolbar"><label>Показывать <select id="assetsFilter" class="editor-input"><option value="all">Весь капитал</option><option value="tinvest">Т-Инвестиции</option><option value="walt">Walt</option><option value="binance">Binance</option><option value="bybit">Bybit</option></select></label><div class="editor-buttons"><button type="button" id="assetsAdd">Добавить оценку</button><button type="button" id="assetsRefresh">Обновить обзор</button><button type="button" id="assetsSnapshot">Сохранить снимок</button><button type="button" id="assetsOpenWalt">Позиции Walt</button></div></div>
    <div id="assetsFeedback" role="status"></div><div id="assetsLiveStatus" class="capital-live-status"></div><div id="assetsWarnings"></div>
    <div class="grid capital-dashboard">
      <div class="capital-summary">
      <div class="card capital-hero"><div class="name">Стоимость портфеля</div><h2 id="assetsTotalRub">—</h2><p class="hint" id="assetsTotalHint"></p></div>
      <div class="card capital-hero capital-hero-secondary"><div class="name">Эквивалент в USD</div><h2 id="assetsTotalUsd">—</h2><p class="hint" id="assetsAvailable"></p></div>
      <div class="card capital-hero"><div class="name">Внесено средств</div><h2 id="capitalDepositsMetric">—</h2><p class="hint">Т-Инвестиции · за период</p></div>
      </div>
      <div class="capital-dashboard-body">
      <div class="card capital-composition"><div class="editor-toolbar"><h2>Распределение активов</h2>
        <div class="editor-buttons"><button type="button" id="capitalByMarkets" aria-pressed="true">По рынкам</button>
        <button type="button" id="capitalByPlatforms" aria-pressed="false">По площадкам</button></div></div>
        <div class="capital-layout">
          <div class="capital-plot"><div id="capitalDonut" class="capital-donut" aria-hidden="true"><div><span id="capitalDonutLabel"></span><strong id="capitalDonutTotal"></strong><span id="capitalDonutUsd"></span></div></div></div>
          <div id="capitalLegend" class="capital-legend"></div>
        </div>
        <p class="hint" id="capitalChartNote"></p><p class="hint" id="capitalBrokerComposition"></p><div id="assetsAllocation" class="capital-breakdown"></div>
      </div>
      <div class="capital-dashboard-side">
        <div id="capitalDashboardHistory"></div>
        <section class="card capital-contributions" aria-labelledby="capitalContributionsTitle">
          <div class="editor-toolbar"><h2 id="capitalContributionsTitle">Пополнения · <span id="capitalContributionsYear">—</span></h2>
            <strong id="capitalContributionsTotal">— ₽</strong></div>
          <div class="chart"><canvas id="capitalContributionsChart"></canvas></div>
          <p class="hint" id="capitalContributionsHint">Загружаем историю пополнений…</p>
        </section>
        <section class="card capital-goal"><h2>Прогресс по целям</h2>
          <div class="editor-toolbar"><strong>Капитал к концу 2026 года</strong><strong id="capitalGoalPercent">—</strong></div>
          <progress id="capitalGoalProgress" max="100" aria-label="Прогресс к цели по капиталу"></progress>
          <p class="hint" id="capitalGoalAmounts">—</p>
        </section>
      </div>
      </div>
      <section class="card full capital-monthly" aria-labelledby="capitalMonthlyTitle">
        <div class="editor-toolbar"><h2 id="capitalMonthlyTitle">Изменение капитала за месяц</h2>
          <label>Месяц <input type="month" id="capitalMonthlyPeriod" class="editor-input"></label></div>
        <div class="capital-summary">
          <div><span class="name">Изменение капитала</span><strong id="capitalMonthlyChange">—</strong></div>
          <div><span class="name">Внешние пополнения минус выводы</span><strong id="capitalMonthlyFlow">—</strong></div>
          <div><span class="name">Купоны и дивиденды</span><strong id="capitalMonthlyIncome">—</strong></div>
          <div><span class="name">Комиссии по журналу</span><strong id="capitalMonthlyFees">—</strong></div>
          <div><span class="name">Прочее изменение</span><strong id="capitalMonthlyResidual">—</strong></div>
        </div>
        <p id="capitalMonthlyStatus" class="hint" role="status"></p>
        <details><summary>Журнал операций</summary>
          <label>Тип <select id="capitalJournalKind" class="editor-input"></select></label>
          <p class="hint" id="capitalJournalCoverage"></p>
          <p class="hint" id="capitalJournalNet"></p>
          <div class="scroll" id="capitalJournalRows"></div>
        </details>
        <details><summary>Добавить операцию или импортировать CSV</summary>
          <label>Площадка <select id="capitalJournalSource" class="editor-input"></select></label>
          <form id="capitalJournalManual" class="goal-form">
            <label>Дата <input name="day" type="date" required></label>
            <label>Тип <select name="kind"></select></label>
            <label>Сумма со знаком <input name="amount" inputmode="decimal" required></label>
            <label>Валюта <input name="currency" value="RUB" maxlength="10" required></label>
            <label>Заметка <input name="detail" maxlength="250"></label>
            <div class="goal-actions"><button type="submit">Записать операцию</button></div>
          </form>
          <form id="capitalJournalImport" class="goal-form">
            <label>CSV в UTF-8 <input type="file" accept=".csv,text/csv" required></label>
            <div class="goal-actions"><button type="submit">Импортировать</button></div>
          </form>
          <p class="hint">Используй стабильный ID операции для повторного импорта. Записи добавляются в журнал операций.</p>
          <pre>reference,day,kind,amount,currency,detail
op-123,2026-01-15,deposit,1000,RUB,Пополнение</pre>
          <p class="hint">Типы CSV: deposit, withdrawal, purchase, sale, conversion, fee, coupon, dividend, other.</p>
          <p id="capitalJournalFeedback" role="status"></p>
        </details>
        <details><summary>Подтвердить внешние движения</summary>
          <label>Чистая сумма в ₽ <input id="capitalMonthlyFlowInput" class="editor-input" inputmode="decimal" placeholder="Например, 5000 или −2000"></label>
          <p class="hint">Сверь чистую сумму внешних движений в рублях на дату снимка. Исключи переводы между своими площадками и учти операции в других валютах.</p>
          <button type="button" id="capitalMonthlyConfirm">Подтвердить сумму</button>
          <p class="hint" id="capitalMonthlyConfirmStatus" role="status"></p>
        </details>
      </section>
      <div class="card full" id="depositPanel" hidden><h2>Вклады</h2><div id="depositRows"></div><div id="depositFeedback" role="status"></div></div>
      <dialog id="depositDialog" aria-labelledby="depositTitle">
        <h2 id="depositTitle"></h2>
        <form id="depositForm" class="goal-form">
          <label><span id="depositAmountLabel"></span><input id="depositAmount" inputmode="decimal" required></label>
          <div class="goal-actions"><button type="submit" id="depositSave">Сохранить</button><button type="button" id="depositCancel">Отмена</button></div>
        </form>
        <div id="depositError" role="status"></div>
      </dialog>
      <div class="card full" id="brokerSpecialPanel" hidden><h2>Отдельные счета Т‑Инвестиций</h2><div id="brokerSpecialRows"></div></div>
      <div id="assetsAnalyticsAnchor" hidden></div>
      <div class="card full"><h2>Оценка баланса</h2><div id="assetsBalanceReview" class="balance-review"></div>
        <p class="hint">Рынок Т-Инвестиций определён по брокерскому счёту. У фондов может быть другая география и валюта активов.</p></div>
    </div>
    <dialog id="assetsDetailsDialog" aria-label="Управление оценками">
      <form method="dialog" class="editor-buttons"><button type="submit">Закрыть</button></form>
      <div class="grid">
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
          <label data-market-reference>Тикер для котировок<select id="assetsManualSymbol"></select></label>
          <label data-market-reference>Цена токена на дату оценки, USD<input id="assetsManualAnchor" inputmode="decimal"></label>
          <label data-market-reference>Количество токенов<input id="assetsManualQuantity" inputmode="decimal"></label>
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
      </div>
    </dialog>`);
  const monthInput=el('capitalMonthlyPeriod');
  const flowInput=el('capitalMonthlyFlowInput');
  const flowKey=()=> 'content-hub:external-flow:'+monthInput.value;
  const journalKinds={deposit:'Пополнения',withdrawal:'Выводы',purchase:'Покупки',sale:'Продажи',
    conversion:'Конвертации',fee:'Комиссии',coupon:'Купоны',dividend:'Дивиденды',other:'Прочие операции'};
  const journalKind=el('capitalJournalKind');
  for(const [key,label] of Object.entries({'':'Все операции',...journalKinds})){
    const option=txt('option',label);
    option.value=key;
    journalKind.append(option);
  }
  journalKind.addEventListener('change',renderMonthlyChange);
  const manualJournal=el('capitalJournalManual');
  const importJournal=el('capitalJournalImport');
  const journalSource=el('capitalJournalSource');
  for(const [key,label] of Object.entries({binance:'Binance',bybit:'Bybit',cifra:'Cifra',
    sber:'Сбер',cash:'Наличные',deposit:'Вклад',other:'Другая площадка'})){
    const option=txt('option',label);
    option.value=key;
    journalSource.append(option);
  }
  for(const option of [...journalKind.options].slice(1))manualJournal.elements.kind.append(option.cloneNode(true));
  let manualReference;
  manualJournal.addEventListener('input',()=>{manualReference=undefined;});
  journalSource.addEventListener('change',()=>{manualReference=undefined;});
  async function submitJournal(event,path,payload){
    event.preventDefault();
    const button=event.submitter;
    if(button.disabled)return;
    button.disabled=true;
    journalSource.disabled=true;
    const message=el('capitalJournalFeedback');
    try{
      const result=await mutate(path,'POST',await payload());
      event.target.reset();
      if(path==='/journal')manualReference=undefined;
      message.textContent=result.added?'Добавлено операций: '+result.added:'Эти операции уже есть в журнале.';
      state.capital=await getJson('/api/analytics/capital');
      renderMonthlyChange();
    }catch(error){message.textContent=errorText(error);}
    finally{button.disabled=false;journalSource.disabled=false;}
  }
  manualJournal.addEventListener('submit',event=>submitJournal(event,'/journal',()=>{
    const fields=Object.fromEntries(new FormData(manualJournal));
    manualReference??=crypto.randomUUID();
    return {...fields,source:journalSource.value,reference:manualReference,
      amount:fields.amount.trim().replace('−','-').replace(',','.'),currency:fields.currency.trim().toUpperCase()};
  }));
  importJournal.addEventListener('submit',event=>submitJournal(event,'/journal/import',async()=>{
    const file=importJournal.querySelector('input').files[0];
    if(file.size>500000)throw new Error('Файл должен быть меньше 500 КБ.');
    return {source:journalSource.value,csv_text:await file.text()};
  }));
  let activeMonth='';
  function renderMonthlyChange(){
    const latest=state.capital?.as_of;
    if(!latest)return;
    const currentMonth=latest.slice(0,7);
    monthInput.max=currentMonth;
    if(!monthInput.value)monthInput.value=currentMonth;
    const month=monthInput.value;
    if(month!==activeMonth){
      activeMonth=month;
      try{flowInput.value=localStorage.getItem(flowKey())||'';}catch{flowInput.value='';}
    }
    const journal=state.capital.cash_journal;
    const movements=(journal?.movements||[]).filter(row=>row.day.startsWith(month+'-'));
    const cashMovements=movements.filter(row=>['deposit','withdrawal'].includes(row.kind));
    const totals=new Map();
    for(const row of cashMovements.filter(row=>row.transfer_status!=='matched'))totals.set(row.currency,(totals.get(row.currency)||0)+Math.round(Number(row.amount)*100));
    const showMovement=(value,currency)=>(Number(value)>0?'+':'')+
      (currency==='RUB'?rub(value):Number(value).toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:8})+' '+currency);
    el('capitalJournalNet').textContent=totals.size
      ? 'Движения без найденной пары · '+[...totals].map(([currency,cents])=>showMovement(cents/100,currency)).join(' · ')
      : 'Движений без найденной пары нет.';
    const coverage=(journal?.broker_coverage||[]).filter(row=>row.first_day.slice(0,7)<=month&&row.last_day.slice(0,7)>=month);
    el('capitalJournalCoverage').textContent=(coverage.length
      ? 'Импорт Т‑Инвестиций · '+coverage.map(row=>'•'+row.account+' '+shortDate(row.first_day)+'–'+shortDate(row.last_day)).join(' · ')+'. '
      : 'За этот месяц подтверждённых периодов импорта Т‑Инвестиций нет. ')+
      'Walt — по записям в хабе. Журнал может включать переводы между своими счетами.';
    const visible=journalKind.value?movements.filter(row=>row.kind===journalKind.value):movements;
    table('capitalJournalRows',['Дата','Площадка','Операция','Сумма','Сверка'],visible.map(row=>{
      const cash=['deposit','withdrawal'].includes(row.kind);
      const status=!cash?'—':row.transfer_status==='matched'
        ? 'Пара · '+row.counterparty.source+' · '+shortDate(row.counterparty.day)
        : row.transfer_status==='ambiguous'?'Несколько возможных пар':'Пара не найдена';
      const operation=journalKinds[row.kind]+(row.detail?' · '+row.detail:'');
      return [shortDate(row.day),row.source,operation,(row.estimated?'≈ ':'')+
        showMovement(row.amount,row.currency),status];
    }));
    const rows=state.capital.history||[];
    const opening=rows.filter(row=>row.day<month+'-01').at(-1);
    const closing=rows.filter(row=>row.day.slice(0,7)===month).at(-1);
    const change=opening&&closing?Number(closing.total)-Number(opening.total):null;
    const confirmed=state.capital.confirmed_flows?.[month];
    const savedFlow=closing&&confirmed?.through_day===closing.day?Number(confirmed.net_rub):null;
    const candidate=totals.has('RUB')?totals.get('RUB')/100:null;
    const flow=savedFlow??candidate;
    const fees=movements.filter(row=>row.kind==='fee'&&row.currency==='RUB');
    const feeTotal=fees.length?fees.reduce((sum,row)=>sum+Math.round(Number(row.amount)*100),0)/100:null;
    const confirmButton=el('capitalMonthlyConfirm');
    confirmButton.disabled=!closing;
    confirmButton.dataset.through=closing?.day||'';
    const suggested=savedFlow??candidate;
    flowInput.placeholder=suggested==null?'Например, 5000 или −2000':String(suggested);
    confirmButton.dataset.suggested=suggested??'';
    const income=state.income?.months?.find(row=>row.month===month)?.total_rub??null;
    const previousDay=new Date(Date.parse(month+'-01')-86400000).toISOString().slice(0,10);
    const lastCalendarDay=new Date(Date.UTC(Number(month.slice(0,4)),Number(month.slice(5,7)),0)).toISOString().slice(0,10);
    const expectedClose=month===currentMonth?latest:lastCalendarDay;
    const aligned=opening?.day===previousDay&&closing?.day===expectedClose;
    const residual=aligned&&savedFlow!=null&&income!=null?change-savedFlow-Number(income)-(feeTotal??0):null;
    const money=value=>value==null?'—':(value>0?'+':'')+rub(value);
    el('capitalMonthlyChange').textContent=money(change);
    el('capitalMonthlyFlow').textContent=money(flow)+(savedFlow==null&&candidate!=null?' · по рублёвым записям':'');
    el('capitalMonthlyFees').textContent=money(feeTotal);
    el('capitalMonthlyIncome').textContent=money(income);
    el('capitalMonthlyResidual').textContent=money(residual);
    const period=change!=null?shortDate(opening.day)+' → '+shortDate(closing.day)+'. ':'Нужны снимки до начала и за выбранный месяц. ';
    el('capitalMonthlyStatus').textContent=period+(aligned
      ? 'Прочее изменение включает переоценку, изменение курса и операции вне разбивки. Для расчёта подтвердите внешние движения.'
      : 'Доходы и движения показаны за выбранный месяц. Для расчёта остатка нужны снимки на границах периода.');
  }
  function renderContributions(){
    const report=state.capital?.contributions;
    if(!report)return;
    el('capitalContributionsYear').textContent=String(report.year);
    el('capitalContributionsTotal').textContent=rub(Number(report.total_rub));
    chart('capitalContributionsChart','bar',report.months.map(row=>row.month),[
      {label:'Пополнено, ₽',data:report.months.map(row=>Number(row.amount_rub)||0),
       backgroundColor:'#67dfdf',borderColor:'#67dfdf'}
    ]);
    const notes=[];
    if(report.fx_usd_rub)notes.push('USD и USDT пересчитаны по сохранённому курсу '+
      Number(report.fx_usd_rub).toLocaleString('ru-RU')+' ₽.');
    if(report.ambiguous_count)notes.push('Неоднозначные переводы исключены: '+report.ambiguous_count+'.');
    if(report.unconverted_count)notes.push('Не пересчитаны операции в других валютах: '+report.unconverted_count+'.');
    el('capitalContributionsHint').textContent='Внешние пополнения с начала года; переводы между своими счетами исключены.'+
      (notes.length?' '+notes.join(' '):'');
  }
  window.renderCapitalContributions=renderContributions;
  window.renderCapitalMonthlyChange=renderMonthlyChange;
  monthInput.addEventListener('change',renderMonthlyChange);
  flowInput.addEventListener('change',()=>{
    try{localStorage.setItem(flowKey(),flowInput.value.trim());}catch{}
    renderMonthlyChange();
  });
  el('capitalMonthlyConfirm').addEventListener('click',async event=>{
    const button=event.currentTarget;
    const status=el('capitalMonthlyConfirmStatus');
    const through=button.dataset.through;
    const netRub=flowInput.value.trim().replace('−','-').replace(',','.')||button.dataset.suggested;
    if(!netRub||!Number.isFinite(Number(netRub))){
      status.textContent='Укажи чистую сумму в рублях. Если движений не было, введи 0.';
      return;
    }
    button.disabled=true;
    try{
      await mutate('/monthly-flow','PUT',{through_day:through,net_rub:netRub});
      state.capital=await getJson('/api/analytics/capital');
      renderMonthlyChange();
      status.textContent='Сумма подтверждена по '+shortDate(through)+'.';
    }catch(error){status.textContent=errorText(error);}
    finally{button.disabled=!button.dataset.through;}
  });
  const portfolioAnchor=el('assetsAnalyticsAnchor');
  for(const id of ['history','alerts']){
    const card=el(id).closest('.card');
    card.classList.remove('wide');card.classList.add('full');
    if(id==='history')el('capitalDashboardHistory').append(card);else portfolioAnchor.before(card);
  }
  portfolioAnchor.remove();
  const incomeGrid=el('page-income').querySelector('.grid');
  const incomeCards=['couponTotal','dividendTotal','payoutToday','waltDividendUpcoming','overviewIncome']
    .map(id=>el(id).closest('.card'));
  incomeGrid.prepend(...incomeCards.slice(0,2),el('actualRepayments').closest('.card'),
    el('actualDeposits').closest('.card'),...incomeCards.slice(2));
  el('actualCoupons').closest('.card').hidden=true;
  el('actualDividends').closest('.card').hidden=true;
  el('actualIncome').closest('.card').hidden=true;
  el('couponTotal').closest('.card').classList.add('income-card-coupons');
  el('dividendTotal').closest('.card').classList.add('income-card-dividends');
  el('overviewIncome').closest('.card').classList.add('income-card-chart');
  el('actualRepayments').closest('.card').classList.add('income-card-repayments');
  el('actualDeposits').closest('.card').classList.add('income-card-deposits');
  section('walt', `
    <div class="editor-buttons"><button type="button" id="waltOverview">Все активы</button><button type="button" id="waltRefresh">Обновить список</button></div>
    <div id="waltFeedback" role="status"></div>
    <div class="grid">
      <div class="card half capital-hero"><div class="name">Стоимость Walt</div><h2 id="waltValue">—</h2><p class="hint" id="waltPriceCoverage"></p></div>
      <div class="card half capital-hero capital-hero-secondary"><div class="name">Свободный USDT по журналу</div><h2 id="waltCashValue">—</h2><p class="hint" id="waltCashFlows"></p></div>
      <div class="card full"><h2>Движения Walt</h2><div id="waltCashFeedback" role="status"></div>
        <form id="waltCashForm" class="goal-form">
          <label>Операция<select id="waltCashKind"><option value="balance">Указать текущий остаток</option><option value="deposit" selected>Пополнение</option><option value="withdrawal">Вывод</option>
            <option value="sale">Из позиции в USDT</option></select></label>
          <label>Сумма USDT<input id="waltCashAmount" inputmode="decimal" required placeholder="Например, 50"></label>
          <label>Дата<input id="waltCashDate" type="date" required></label>
          <label>Заметка<input id="waltCashNote" maxlength="400" placeholder="Откуда поступили средства"></label>
          <label class="cash-check"><input id="waltCashReflected" type="checkbox"> Уже отражено в портфеле</label>
          <div class="goal-actions"><button type="submit">Записать движение</button></div>
        </form>
        <p class="hint" id="waltCashHelp"></p>
        <details id="waltCashHistory"><summary>История движений</summary><div id="waltCashRows"></div></details>
      </div>
      <div class="card full"><h2>Покупка актива Walt</h2><form id="waltPurchaseForm" class="goal-form"><label>Актив<select id="waltPurchaseSymbol" required></select></label><label>Сумма USDT<input id="waltPurchaseAmount" inputmode="decimal" required placeholder="20"></label><button type="submit">Записать покупку</button></form><p class="hint">Количество рассчитывается по свежей рыночной цене.</p><p class="hint" id="waltPurchaseQuote" aria-live="polite"></p><div id="waltPurchaseFeedback" role="status"></div></div>
      <div class="card full capital-composition">
        <h2>Распределение крипты Walt</h2>
        <div class="capital-layout">
          <div class="capital-plot"><div id="waltCryptoDonut" class="capital-donut" aria-hidden="true"><div><span>Криптовалюта Walt</span><strong id="waltCryptoTotal"></strong></div></div></div>
          <div id="waltCryptoLegend" class="capital-legend"></div>
        </div>
        <p class="hint" id="waltCryptoNote">Свободные USDT и золото учитываются отдельно.</p>
      </div>
      <div class="card full capital-composition"><h2>Распределение акций и фондов Walt</h2>
      <div class="capital-layout"><div class="capital-plot"><div id="waltStocksDonut" class="capital-donut" aria-hidden="true"><div><span>Акции и фонды</span><strong id="waltStocksTotal"></strong></div></div></div><div id="waltStocksLegend" class="capital-legend"></div></div></div>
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
  const assetsDetailsDialog=el('assetsDetailsDialog');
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
  const privacyPages=[el('page-assets'),el('page-walt')];
  const privacyKey='content-hub:hide-portfolio-amounts';
  const privacyButton=txt('button','');
  privacyButton.type='button';
  privacyButton.className='portfolio-privacy';
  privacyButton.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z"/><circle cx="12" cy="12" r="2.5"/><path class="portfolio-eye-slash" d="m3 3 18 18"/></svg>';
  const privacyLabel=txt('span','');
  privacyButton.append(privacyLabel);
  let privateAmounts=false;
  try{privateAmounts=localStorage.getItem(privacyKey)==='true';}catch{}
  const maskedTexts=new Map();
  const moneyText=/[+−-]?(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[,.]\d+)?[ \u00a0\u202f]*(?:₽|\$|€|USDT\b|USDC\b|USD\b|RUB\b)/gu;
  const observer=new MutationObserver(maskAmounts);
  function maskAmounts(){
    observer.disconnect();
    for(const node of maskedTexts.keys())if(!node.isConnected)maskedTexts.delete(node);
    for(const page of privacyPages){
      const walker=document.createTreeWalker(page,NodeFilter.SHOW_TEXT);
      while(walker.nextNode()){
        const node=walker.currentNode, value=node.nodeValue;
        const masked=value.replace(moneyText,'****');
        if(masked!==value){maskedTexts.set(node,value);node.nodeValue=masked;}
      }
      observer.observe(page,{subtree:true,childList:true,characterData:true});
    }
  }
  function updatePrivacy(){
    const page=privacyPages.find(section=>section.classList.contains('active'));
    privacyButton.hidden=!page;
    if(page){
      const anchor=page.id==='page-assets'?el('capitalByMarkets'):el('waltOverview');
      if(privacyButton.parentElement!==anchor.parentElement)anchor.before(privacyButton);
    }
    privacyButton.setAttribute('aria-label',privateAmounts?'Показать суммы':'Скрыть суммы');
    privacyLabel.textContent=privacyButton.getAttribute('aria-label');
    privacyButton.setAttribute('aria-pressed',String(privateAmounts));
    privacyPages.forEach(page=>page.classList.toggle('portfolio-private',privateAmounts));
    if(privateAmounts)maskAmounts();
    else{
      observer.disconnect();
      for(const [node,value] of maskedTexts)if(node.isConnected)node.nodeValue=value;
      maskedTexts.clear();
    }
  }
  privacyButton.onclick=()=>{
    privateAmounts=!privateAmounts;
    try{localStorage.setItem(privacyKey,String(privateAmounts));}catch{}
    updatePrivacy();
  };
  document.addEventListener('workspacechange',updatePrivacy);
  updatePrivacy();
  const usd=v=>v===null||v===undefined?'Нет полной оценки':new Intl.NumberFormat('ru-RU',{style:'currency',currency:'USD'}).format(Number(v));
  const feedback=(id,message,bad=false)=>el(id).replaceChildren(alertNode(message,bad?'warning':'info'));
  const decimal=id=>el(id).value.trim().replace(/\s/g,'').replace(',','.').replace('−','-');
  const optional=id=>decimal(id)||null;
  const errorText=e=>typeof e.message==='string'?e.message:'Не удалось выполнить действие';
  async function mutate(path,method,payload){
    if(!state.editorToken)state.editorToken=(await getJson('/api/editor-token')).token;
    // Format validation errors as readable text instead of [object Object].
    const send=token=>fetch('/api/assets'+path,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify(payload)});
    const usedToken=state.editorToken;
    let response=await send(usedToken);
    if(response.status===403){
      state.editorToken=(await getJson('/api/editor-token')).token;
      if(state.editorToken!==usedToken)response=await send(state.editorToken);
    }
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
  const markRub=value=>Number(value).toLocaleString('ru-RU',{maximumFractionDigits:6})+' ₽';
  const percentage=value=>signed(value,v=>Number(v).toLocaleString('ru-RU')+'%');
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
    const symbols=data?.walt_quote_symbols?.[source]??[];
    for(const field of manualForm.querySelectorAll('[data-market-reference]'))field.style.display=symbols.length?'':'none';
    el('assetsManualAnchor').closest('label').style.display=symbols.length&&manualCurrency.value!=='RUB'?'':'none';
    manualSymbol.replaceChildren(new Option('Без переоценки',''),...symbols.map(symbol=>new Option(symbol,symbol)));
    if(symbols.includes(preferredSymbol))manualSymbol.value=preferredSymbol;
    el('assetsManualSourceHint').textContent=isBroker?'При подключённом счёте используется сумма из API Т-Инвестиций.':
      source==='bybit'?'Укажи тикер и количество каждой монеты. Разбивка по монетам заменяет сводную оценку Bybit.':
      symbols.length?'Для рыночной переоценки выбери тикер и укажи количество. Для оценки в USD подойдёт и цена на дату снимка.':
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
    if(!assetsDetailsDialog.open)assetsDetailsDialog.showModal();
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
      if(result==='—'&&row.change_from_snapshot_pct!=null)result=percentage(row.change_from_snapshot_pct)+' к снимку';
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
        row.locked?'Заблокирован':row.included?'Учитывается':row.source==='bybit'?'Заменена актуальной оценкой Bybit':'Заменена снимком брокера',actions];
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
    cifra:['Cifra','#ff8ab8'], binance:['Binance','#ffd455'], bybit:['Bybit','#ff9f69'], locked:['Заблокированные активы','#8dabe7'],
    cash:['Наличные','#83d6b7'], deposit:['Вклад','#dca6ff'],
    reserve:['Резерв · денежный рынок','#67cdb4'], foreign_reserve:['Резерв для Walt','#81aaff'],
    other:['Другие площадки','#b6c5d9'],
  };
  const marketColors={russia:'#f5c260',international:'#a79aff',crypto:'#57ccec',gold:'#ffa872',
    cash:'#a4d991',savings:'#58d5ae',deposit:'#dca6ff',reserve:'#67cdb4',foreign_reserve:'#81aaff',unclassified:'#b6c5d9'};
  function allocationUsd(row){
    if(row.value_usd!=null)return Number(row.value_usd);
    if(['USD','USDT'].includes(row.currency)&&row.value_native!=null)return Number(row.value_native);
    const rate=Number(data.fx.usd_rub);
    return rate>0&&row.value_rub!=null?Number(row.value_rub)/rate:null;
  }
  function capitalPosition(row, bothCurrencies=false){
    const line=txt('div','');line.className='capital-position';
    const name=txt('span','');name.append(txt('strong',row.label));
    if(bothCurrencies){
      const platforms={tinvest:'Т-Инвестиции',walt:'Walt',binance:'Binance',bybit:'Bybit',cifra:'Cifra',
        sber:'Сбер',cash:'Наличные',other:'Другая площадка'};
      const platform=txt('span',platforms[row.source]||row.source);
      platform.className='capital-platform';
      name.append(platform);
    }
    const details=[];
    if(['binance','bybit'].includes(row.source)&&row.quantity)details.push(row.quantity.replace('.',',')+' ед.');
    if(row.quote)details.push('Цена '+(row.quote.price_rub==null?markUsd(row.quote.price_usd):markRub(row.quote.price_rub)),
      timeMsk(row.quote.as_of)+(row.quote.stale?' · последняя котировка':''));
    if(row.average_cost_usd!=null)details.push('Средняя покупка ≈ '+markUsd(row.average_cost_usd));
    if(row.average_cost_rub!=null)details.push('Средняя покупка ≈ '+markRub(row.average_cost_rub));
    if(details.length){const detail=txt('small',details.join(' · '));detail.className='capital-quote';name.append(detail)}
    const value=txt('strong',row.currency?nativeMoney(row.value_native,row.currency):
      row.value_usd?usd(row.value_usd):rub(Number(row.value_rub)));
    const numbers=txt('span','');numbers.className='capital-position-values';numbers.append(value);
    if(bothCurrencies){
      value.textContent=row.value_rub==null?'— ₽':rub(Number(row.value_rub));
      const dollars=allocationUsd(row);
      numbers.append(txt('small',dollars==null?'— $':usd(dollars)));
    }
    if(row.pnl_amount!=null){
      const percent=row.pnl_pct==null?'':' · '+signed(row.pnl_pct,v=>Number(v).toLocaleString('ru-RU')+'%');
      const pnl=txt('small',signed(row.pnl_amount,v=>nativeMoney(v,row.currency))+percent);
      pnl.className=Number(row.pnl_amount)<0?'capital-loss':Number(row.pnl_amount)>0?'capital-gain':'';
      numbers.append(pnl);
    }else if(row.change_from_snapshot_pct!=null){
      const change=txt('small',percentage(row.change_from_snapshot_pct)+' к снимку');
      change.className=Number(row.change_from_snapshot_pct)<0?'capital-loss':Number(row.change_from_snapshot_pct)>0?'capital-gain':'';
      numbers.append(change);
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
  function renderDonut(plot, segments){
    const wrapper=plot.parentElement;
    wrapper.querySelector('.capital-tooltip')?.remove();
    const tooltip=txt('div','');
    tooltip.className='capital-tooltip';
    tooltip.setAttribute('role','tooltip');
    tooltip.hidden=true;
    wrapper.append(tooltip);
    let active=null;
    function select(segment){
      if(segment===active)return;
      active=segment;
      const stops=segments.map(({start,end,color},index)=>{
        const fill=segments[index]===segment?'color-mix(in srgb, '+color+' 72%, white)':color;
        return fill+' '+start+'% '+end+'%';
      });
      plot.style.setProperty('--capital-slices',stops.length?'conic-gradient('+stops.join(',')+')':'var(--line)');
      tooltip.hidden=!segment;
      if(segment)tooltip.replaceChildren(txt('strong',segment.label),
        txt('span',segment.share.toLocaleString('ru-RU',{maximumFractionDigits:2})+'% · '+segment.amount));
    }
    function hit(event){
      const rect=plot.getBoundingClientRect();
      const x=event.clientX-rect.left-rect.width/2,y=event.clientY-rect.top-rect.height/2;
      const radius=Math.hypot(x,y)/(rect.width/2);
      const angle=(Math.atan2(x,-y)/(2*Math.PI)+1)%1*100;
      select(radius>=.76&&radius<=1?segments.find(({start,end})=>angle>=start&&angle<end):undefined);
    }
    plot.onpointermove=hit;
    plot.onpointerdown=hit;
    plot.onpointerleave=event=>{if(event.pointerType!=='touch')select();};
    for(const segment of segments){
      const {item}=segment;
      if(item.tagName!=='BUTTON')item.tabIndex=0;
      item.onfocus=()=>select(segment);
      item.onblur=()=>select();
      item.onpointerenter=()=>select(segment);
      item.onpointerleave=()=>select();
    }
    select();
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
    const goals={russia:25,crypto:25,gold:10,international:40};
    const showGoals=filter==='all'&&capitalMode==='markets';
    const targetGroups=Object.keys(goals).map(key=>groups.get(key)).filter(Boolean);
    const targetTotal=targetGroups.every(group=>group.priced)
      ?targetGroups.reduce((sum,group)=>sum+group.rubles,0):0;
    const plot=el('capitalDonut'),legend=el('capitalLegend'),breakdown=el('assetsAllocation');
    legend.classList.toggle('capital-legend-with-goals',showGoals);
    legend.replaceChildren();breakdown.replaceChildren();
    const styles=capitalMode==='markets'?Object.fromEntries(
      Object.entries(data.markets).map(([key,label])=>[key,[label,marketColors[key]]])):capitalStyles;
    const visible=Object.entries(styles).filter(([key])=>groups.has(key));
    const inMarketChart=key=>Object.hasOwn(goals,key)||['deposit','reserve','foreign_reserve'].includes(key);
    const chartGroups=capitalMode==='markets'?visible.filter(([key])=>inMarketChart(key)):visible;
    const positive=chartGroups.reduce((sum,[key])=>sum+Math.max(0,groups.get(key).rubles),0);
    const ready=positive>0&&(capitalMode==='markets'?chartGroups.every(([key])=>groups.get(key).priced):totalRub!==null);
    const negative=chartGroups.some(([key])=>groups.get(key).rubles<0);
    const slices=[];
    let offset=0;
    el('capitalDonutLabel').textContent='Всего в портфеле';
    el('capitalDonutTotal').textContent=totalRub===null?'—':rub(Number(totalRub));
    const dollarValues=visible.flatMap(([key])=>groups.get(key).rows.map(allocationUsd));
    el('capitalDonutUsd').textContent=dollarValues.length&&dollarValues.every(value=>value!=null)
      ?usd(dollarValues.reduce((sum,value)=>sum+value,0)):'— $';
    el('capitalChartNote').textContent=!ready?'Доли появятся, когда будет доступна общая оценка.':
      negative?'Диаграмма показывает положительные остатки. Отрицательные суммы видны в разбивке.':'';
    if(capitalMode==='markets'&&ready)el('capitalChartNote').append(
      ' Кольцо показывает рыночные секторы, вклад и резервы. Целевые доли считаются между четырьмя рыночными секторами.');
    for(const [key,[label,color]] of visible){
      const group=groups.get(key),share=ready&&group.rubles>=0&&(capitalMode!=='markets'||inMarketChart(key))?group.rubles/positive:0;
      const summary=txt('summary','');
      const block=document.createElement('details');block.className='capital-group';block.dataset.group=key;
      block.style.setProperty('--capital-accent',color);block.open=opened.has(key);
      const labelValue=group.priced?rub(group.rubles):'Нет курса';
      const showShare=group.rows.some(row=>!['cash','savings'].includes(row.market));
      const shareLabel=showShare&&share>0?(share*100).toLocaleString('ru-RU',{maximumFractionDigits:1})+'%':'';
      const dollarValues=group.rows.map(allocationUsd);
      const dollarLabel=dollarValues.every(value=>value!=null)
        ?usd(dollarValues.reduce((sum,value)=>sum+value,0)):'— $';
      summary.append(txt('strong',label),txt('span',labelValue+' · '+dollarLabel));
      block.append(summary);
      for(const row of group.rows)block.append(capitalPosition(row,true));
      const item=txt('button','');item.type='button';item.className='capital-legend-item';
      item.style.setProperty('--capital-accent',color);
      const amounts=txt('strong','');amounts.className='capital-position-values';
      amounts.append(txt('span',labelValue),txt('span',dollarLabel));
      const percentages=txt('small','');percentages.className='capital-position-values';
      if(showGoals&&Object.hasOwn(goals,key)){
        const actual=targetTotal>0?100*group.rubles/targetTotal:null;
        const percent=number=>number.toLocaleString('ru-RU',{maximumFractionDigits:1})+'%';
        percentages.append(txt('span','Факт '+(actual==null?'—':percent(actual))+' · цель '+goals[key]+'%'));
        if(actual!=null){
          const difference=actual-goals[key];
          const rubDifference=group.rubles-targetTotal*goals[key]/100;
          const pp=difference.toLocaleString('ru-RU',{maximumFractionDigits:1,signDisplay:'exceptZero'});
          const rate=Number(data.fx.usd_rub);
          const deviation=key==='russia'?signed(rubDifference,rub):
            rate>0?signed(rubDifference/rate,usd):'— $';
          percentages.append(txt('span',pp+' п.п. · '+deviation));
        }
      }else if(shareLabel){percentages.textContent=shareLabel;}
      item.append(txt('span',label),amounts,percentages);
      item.onclick=()=>{block.open=true;summary.focus();block.scrollIntoView({block:'nearest',behavior:'smooth'})};
      if(share>0){
        const end=offset+share*100;
        slices.push({start:offset,end,color,label,share:share*100,amount:labelValue+' · '+dollarLabel,item});
        offset=end;
      }
      legend.append(item);breakdown.append(block);
    }
    if(!visible.length)legend.append(txt('p','Пока нет оценённых позиций.'));
    renderDonut(plot,slices);
  }
  const movementNames={balance:'Уточнение остатка',deposit:'Пополнение',withdrawal:'Вывод',purchase:'Покупка за USDT',sale:'Из позиции в USDT'};
  function renderWaltCash(){
    const select=el('waltPurchaseSymbol'), previous=select.value;
    select.replaceChildren();
    for(const [label,symbols] of [
      ['Криптовалюта',Object.keys(data.walt_crypto_targets||{})],
      ['Акции и фонды',data.walt_quote_symbols?.walt_other||[]],
      ['Золото',data.walt_gold_symbols||[]]
    ]){
      const group=document.createElement('optgroup');group.label=label;
      for(const symbol of symbols){
        const option=txt('option',symbol);option.value=symbol;group.append(option);
      }
      if(symbols.length)select.append(group);
    }
    if(previous)select.value=previous;
    renderWaltPurchaseQuote();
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
      const info=txt('div','');info.append(txt('strong',movementNames[entry.kind]+(entry.purchase_symbol?' · '+entry.purchase_symbol:'')+' · '+nativeMoney(entry.amount_usdt,'USDT')),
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
      row.append(info);if(!entry.purchase_symbol)row.append(undo);rows.append(row);
    }
    if(!cash.movements.length)rows.append(txt('p','Движений ещё нет.'));
  }
  function renderWaltCryptoAllocation(){
    const targets=[
      ['BTC','Bitcoin','#f5ad48'],['ETH','Ethereum','#a69bff'],
      ['BNB','BNB','#f3db69'],['SOL','Solana','#5bdfbb'],
      ['TRX','TRON','#ff778b'],['XRP','XRP','#69aaff'],['HYPE','Hyperliquid','#80e6ef'],['GRAM','Gram','#9b9eff'],['other','Остальные монеты','#ee91cd']
    ];
    const values=new Map(targets.map(([symbol])=>[symbol,0]));
    let missing=0;
    const add=(symbol,value)=>{
      if(value==null||!Number.isFinite(Number(value))){missing++;return;}
      const key=values.has(symbol)?symbol:'other';
      values.set(key,values.get(key)+Number(value));
    };
    for(const row of data.allocation){
      if(row.source==='walt'&&row.market==='crypto'&&row.manual_id!=null){
        const rate=Number(data.fx.usd_rub);
        add(row.symbol?.toUpperCase(),row.value_usd??(rate>0&&row.value_rub!=null?Number(row.value_rub)/rate:null));
      }
    }
    for(const row of data.positions){
      const symbol=row.symbol.toUpperCase();
      if(row.included&&row.kind==='crypto'&&!['XAUT','USDT'].includes(symbol))add(symbol,row.value_usd);
    }
    const total=[...values.values()].reduce((sum,value)=>sum+value,0);
    const legend=el('waltCryptoLegend'),slices=[];
    legend.replaceChildren();
    let offset=0;
    const ordered=targets.sort(([a],[b])=>values.get(b)-values.get(a));
    for(const [symbol,label,color] of ordered){
      const target=data.walt_crypto_targets?.[symbol]??0;
      const value=values.get(symbol),share=total>0?100*value/total:0;
      const item=txt('div','');item.className='capital-legend-item';
      item.style.setProperty('--capital-accent',color);
      const formatted=total>0?share.toLocaleString('ru-RU',{maximumFractionDigits:1})+'%':'—';
      const displayLabel=symbol==='other'||label===symbol?label:label+' '+'·'+' '+symbol;
      item.append(txt('span',displayLabel),txt('strong',usd(value)),txt('small',formatted+' · цель '+target.toLocaleString('ru-RU',{maximumFractionDigits:3})+'%'));
      if(share>0){slices.push({start:offset,end:offset+share,color,label:displayLabel,share,amount:usd(value),item});offset+=share;}
      legend.append(item);
    }
    el('waltCryptoTotal').textContent=usd(total);
    renderDonut(el('waltCryptoDonut'),slices);
    el('waltCryptoNote').textContent='Свободные USDT и золото учитываются отдельно.'+
      (missing?' Доли рассчитаны по позициям с доступной оценкой.':'');
  }
  const waltStockTargets={SPYX:50,SCHFX:17,IEMGX:10,SPCXX:8,ANTX:3,NVDAX:2.5,MRVLX:1.5,
    KOX:1.5,AAPLX:1.5,JNJX:1.5,XOMX:1.5,TSLAX:1,INTCX:1};
  function renderWaltStockAllocation(){
    const values=new Map();
    function add(label,value){
      if(value!=null&&Number.isFinite(Number(value)))values.set(label,(values.get(label)||0)+Number(value));
    }
    const rate=Number(data.fx.usd_rub);
    for(const row of data.allocation){
      if(row.source==='walt'&&row.market==='international'&&row.manual_id!=null){
        add(row.symbol||row.label,row.value_usd??(rate>0&&row.value_rub!=null?Number(row.value_rub)/rate:null));
      }
    }
    for(const row of data.positions){
      if(row.included&&['tokenized_stock','tokenized_etf'].includes(row.kind))add(row.symbol,row.value_usd);
    }
    const total=[...values.values()].reduce((sum,value)=>sum+value,0);
    const legend=el('waltStocksLegend'),slices=[];
    legend.replaceChildren();
    let offset=0;
    for(const [index,[label,value]] of [...values].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).entries()){
      const color='hsl('+Math.round((index*137.508+200)%360)+' 75% 68%)';
      const share=total>0?100*value/total:0;
      const item=txt('div','');item.className='capital-legend-item';
      item.style.setProperty('--capital-accent',color);
      const symbol=label.split(' · ')[0].trim().toUpperCase();
      const target=waltStockTargets[symbol];
      const actual=total>0?share.toLocaleString('ru-RU',{maximumFractionDigits:1})+'%':'—';
      const plan=target==null?'':' · цель '+target.toLocaleString('ru-RU')+'%';
      item.append(txt('span',label),txt('strong',usd(value)),txt('small',actual+plan));
      if(share>0){slices.push({start:offset,end:offset+share,color,label,share,amount:usd(value),item});offset+=share;}
      legend.append(item);
    }
    if(!values.size)legend.append(txt('p','Оценки акций и фондов пока отсутствуют.'));
    el('waltStocksTotal').textContent=usd(total);
    renderDonut(el('waltStocksDonut'),slices);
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
      group.append(summary,...rows.map(row=>capitalPosition(row)));host.append(group);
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
  let depositEdit;
  function renderDeposits(filter){
    const deposits=data.manual.filter(row=>row.source==='deposit'&&row.currency==='RUB');
    el('depositPanel').hidden=filter!=='all'||!deposits.length;
    const rows=el('depositRows');rows.replaceChildren();
    for(const row of deposits){
      const line=txt('div','');line.className='editor-toolbar';
      const actions=txt('div','');actions.className='editor-buttons';
      for(const [label,topUp] of [['Пополнить',true],['Изменить остаток',false]]){
        const button=txt('button',label);button.type='button';
        button.onclick=()=>{
          depositEdit={row,topUp};
          el('depositTitle').textContent=label+' · '+row.name;
          el('depositAmountLabel').textContent=topUp?'Сумма пополнения, ₽':'Новый остаток, ₽';
          el('depositAmount').value=topUp?'':row.value;
          el('depositError').replaceChildren();
          el('depositDialog').showModal();
          el('depositAmount').focus();
        };
        actions.append(button);
      }
      line.append(txt('strong',row.name+' · '+rub(Number(row.value))),actions);
      rows.append(line);
    }
  }
  el('depositCancel').onclick=()=>el('depositDialog').close();
  el('depositForm').onsubmit=async event=>{
    event.preventDefault();
    const {row,topUp}=depositEdit;
    const entered=decimal('depositAmount');
    const cents=Math.round(Number(entered)*100);
    if(!/^\d+(?:\.\d{1,2})?$/.test(entered)||!Number.isSafeInteger(cents)||(topUp&&cents<=0)){
      feedback('depositError',topUp?'Введи положительную сумму в рублях.':'Введи остаток в рублях.',true);
      return;
    }
    const value=topUp?((Math.round(Number(row.value)*100)+cents)/100).toFixed(2):entered;
    const save=el('depositSave');save.disabled=true;
    try{
      const payload={};
      for(const key of ['source','name','currency','locked','pnl_amount','pnl_pct','quote_symbol','anchor_price_usd','quantity','revision'])payload[key]=row[key];
      payload.locked=Boolean(payload.locked);
      await mutate('/manual/'+row.id,'PUT',{...payload,value,valued_on:today()});
      el('depositDialog').close();
      await refresh();
      feedback('depositFeedback',topUp?'Пополнение учтено.':'Остаток обновлён.');
    }catch(error){
      feedback('depositError',errorText(error),true);
      await refresh();
      const latest=data.manual.find(item=>item.id===row.id);
      if(latest&&latest.revision!==row.revision){
        el('depositDialog').close();
        feedback('depositFeedback','Остаток изменился. Открой форму заново.',true);
      }
    }finally{save.disabled=false}
  };
  function render(){
    if(!data)return;
    const filter=el('assetsFilter').value,rate=data.fx.usd_rub?Number(data.fx.usd_rub):null;
    const broker=data.broker.total_rub,walt=data.walt.total_usd;
    const exchangeRows=data.allocation.filter(row=>row.source===filter);
    const exchangeTotal=exchangeRows.length&&exchangeRows.every(row=>row.value_rub!=null)
      ?exchangeRows.reduce((total,row)=>total+Number(row.value_rub),0):null;
    const totalRub=filter==='all'?data.combined.total_rub:filter==='tinvest'?broker:filter==='walt'
      ?(walt!==null&&rate?Number(walt)*rate:null):exchangeTotal;
    const totalUsd=filter==='walt'?walt:(totalRub!==null&&rate?Number(totalRub)/rate:null);
    el('assetsTotalRub').textContent=totalRub===null?'Нет полной оценки':rub(Number(totalRub));
    el('assetsTotalUsd').textContent=usd(totalUsd);
    const goal = 1_000_000;
    const capital = data.combined.total_rub;
    const progress = el('capitalGoalProgress');
    if(capital==null){
      progress.removeAttribute('value');
      el('capitalGoalPercent').textContent='—';
      el('capitalGoalAmounts').textContent='Нет полной оценки капитала';
    }else{
      const share = Number(capital) / goal * 100;
      progress.value=Math.max(0,Math.min(share,100));
      el('capitalGoalPercent').textContent=num(share)+'%';
      el('capitalGoalAmounts').textContent=rub(Number(capital))+' / '+rub(goal);
    }
    el('assetsTotalHint').textContent=totalRub===null?'Доступные оценки показаны ниже.':'Сумма последних сохранённых оценок.';
    el('assetsAvailable').textContent=filter==='all'&&data.combined.available_rub!==null&&Number(data.combined.locked_rub)>0
      ?'Без заблокированных активов · '+rub(Number(data.combined.available_rub))+
        (data.combined.available_usd===null?'':' / '+usd(data.combined.available_usd)):'';
    el('assetsWarnings').replaceChildren(...data.warnings.map(x=>alertNode(x,'warning')));
    const brokerComposition=el('capitalBrokerComposition');
    const brokerParts=data.allocation.filter(row=>row.source==='tinvest');
    const part=market=>brokerParts.filter(row=>row.market===market)
      .reduce((sum,row)=>sum+Number(row.value_rub??0),0);
    brokerComposition.textContent=(filter==='all'||filter==='tinvest')&&data.broker.total_rub!=null
      ? 'Т-Инвестиции целиком · '+rub(Number(data.broker.total_rub))+' · российские бумаги '+rub(part('russia'))+
        ' · золото '+rub(part('gold'))+' · свободные деньги '+rub(part('cash'))
      : '';
    const brokerBox=el('assetsBroker');brokerBox.replaceChildren(txt('p','Известная сумма: '+rub(Number(data.broker.known_total_rub))));
    if(data.broker.manual_date)brokerBox.append(txt('strong','Ручная оценка · '+rub(Number(broker))+' · '+data.broker.manual_date));
    for(const [i,a] of data.broker.accounts.entries())brokerBox.append(txt('p','Счёт '+(i+1)+' · '+rub(Number(a.total_rub))+' · '+
      (a.source==='api'?'API · '+timeMsk(a.captured_at):'Снимок · '+a.day)));
    if(!data.broker.accounts.length)brokerBox.append(txt('p','Сначала выполни синхронизацию Т-Инвестиций.'));
    const waltEntries=data.positions.filter(p=>p.included).length+
      data.manual.filter(row=>row.source==='walt_crypto'||row.source==='walt_other').length;
    el('assetsWalt').replaceChildren(txt('p',data.walt.has_data?'Оценённая часть: '+usd(data.walt.known_total_usd):'Остатки ещё не внесены'),txt('p','Позиций: '+waltEntries+' · Без цены: '+data.walt.missing_prices.length));
    const liveStatus=[];
    if(data.tinvest_configured)liveStatus.push('Т-Инвестиции · '+(data.broker.accounts.some(row=>row.source==='api')?'сумма из API · обновление раз в день':'последний сохранённый снимок'));
    if(data.walt.tracked)liveStatus.push('Walt · свежие котировки '+data.walt.fresh_quotes+' из '+data.walt.tracked);
    for(const source of ['binance','bybit']){
      const tracked=data.manual.filter(row=>row.source===source&&row.included&&row.quote_symbol);
      if(tracked.length)liveStatus.push(capitalStyles[source][0]+' · свежие котировки '+
        tracked.filter(row=>row.quote&&!row.quote.stale).length+' из '+tracked.length);
    }
    if(liveStatus.length)liveStatus.push('Рыночные котировки обновляются раз в минуту на открытой странице');
    el('assetsLiveStatus').textContent=liveStatus.join(' · ');
    renderCapital(filter,totalRub);
    renderDeposits(filter);
    const specialAccounts=data.broker.special_accounts||[];
    el('brokerSpecialPanel').hidden=filter!=='all'||!specialAccounts.length;
    el('brokerSpecialRows').replaceChildren(...specialAccounts.map(row=>txt('p',
      row.label+' · '+(row.value_rub==null?'ожидается снимок':rub(Number(row.value_rub)))+
      (row.category==='credit'?' · вне собственного капитала':''))));
    renderBalanceReview();
    renderWaltCash();
    renderWaltHoldings();
    renderWaltCryptoAllocation();
    renderWaltStockAllocation();
    renderManual();
    const bybit=data.bybit;
    const manualBybit=data.manual.filter(row=>row.source==='bybit'&&row.included&&row.quote_symbol);
    el('assetsBybitRefresh').hidden=!data.bybit_configured||manualBybit.length>0;
    el('assetsBybitStatus').textContent=bybit
      ?'Снимок Bybit · '+usd(bybit.total_usd)+' · '+new Date(bybit.captured_at).toLocaleString('ru-RU',{timeZone:'Europe/Moscow'})+' МСК'
      :manualBybit.length?'Ручные позиции · '+manualBybit.length+' · котировки CoinGecko':
      'Ручная оценка. Для детализации добавь монеты с количеством в «Ручных оценках».';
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
  async function refresh(){const request=++loading;try{const result=await getJson('/api/assets/overview');if(request!==loading)return;data=result;render();renderContributions();
      try{const history=await getJson('/api/assets/history');if(request!==loading)return;table('assetsHistory',['Сохранено','Walt, USD','Общий портфель, ₽'],history.map(r=>[new Date(r.captured_at).toLocaleString('ru-RU'),r.walt.total_usd===null?'Неполная оценка':usd(r.walt.total_usd),r.combined.total_rub===null?'Неполная оценка':rub(Number(r.combined.total_rub))]))}catch{el('assetsHistory').replaceChildren(txt('p','История временно недоступна. Текущие данные сохранены.'))}
    }catch(e){feedback(state.page==='walt'?'waltFeedback':'assetsFeedback','Не удалось обновить данные: '+errorText(e),true);return false}}
  form.onsubmit=async e=>{e.preventDefault();const before=snapshot(),record=selected;const button=el('waltSave');button.disabled=true;
    try{const payload={symbol:el('waltSymbol').value,name:el('waltName').value,kind:el('waltKind').value,quantity:decimal('waltQuantity'),unit_price_usd:optional('waltPrice'),cost_usd:optional('waltCost'),valued_on:el('waltDate').value,notes:el('waltNotes').value};if(record)payload.revision=record.revision;
      const result=await mutate(record?'/walt/'+record.id:'/walt',record?'PUT':'POST',payload);selected=result;
      if(snapshot()===before)reset();else saved=before;
      await refresh();feedback('waltFeedback','Позиция сохранена. Общая оценка пересчитана; снимок добавлен в историю.');
    }catch(error){feedback('waltFeedback',errorText(error),true)}finally{button.disabled=false}};
  el('waltReset').onclick=()=>{if(!el('waltSave').disabled&&canReplace())reset()};
  manualSource.onchange=()=>{el('assetsManualAnchor').value='';el('assetsManualQuantity').value='';updateManualControls('')};
  manualCurrency.onchange=()=>updateManualControls();
  manualMode.onchange=()=>updateManualControls();
  manualSaved=manualSnapshot();
  el('assetsAdd').onclick=()=>{if(!assetsDetailsDialog.open)assetsDetailsDialog.showModal();el('assetsManualPanel').open=true;el('assetsManualDetails').open=true;el('assetsManualName').focus()};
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
      anchor_price_usd:manualSymbol.value&&manualCurrency.value!=='RUB'?optional('assetsManualAnchor'):null,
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
  el('assetsSnapshot').onclick=async e=>{const b=e.currentTarget;b.disabled=true;try{const result=await mutate('/snapshot','POST',{});await refresh();const warning=brokerRefreshWarning(result);feedback('assetsFeedback','Снимок сохранён. '+warning,Boolean(warning))}catch(error){feedback('assetsFeedback',errorText(error),true)}finally{b.disabled=false}};
  el('assetsMonthlySync').onclick=async e=>{
    const button=e.currentTarget;button.disabled=true;
    try{const result=await mutate('/monthly-report/sync','POST',{});
      feedback('assetsMonthlyFeedback',result.status==='saved'?'Сводка сохранена в облаке.':'Обновление уже выполняется.')}
    catch(error){feedback('assetsMonthlyFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  function renderWaltPurchaseQuote(){
    const symbol=el('waltPurchaseSymbol').value;
    const quote=data?.walt.market_quotes?.[symbol];
    const label=el('waltPurchaseQuote');
    if(!quote){label.textContent='Котировка пока недоступна.';return;}
    const at=new Date(quote.as_of);
    const price=Number(quote.price_usd).toLocaleString('ru-RU',{style:'currency',currency:'USD',maximumFractionDigits:8});
    const time=at.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Moscow'});
    label.textContent='1 '+symbol+' · '+price+' · '+time+' МСК'+(Date.now()-at>600000?' · последняя сохранённая цена':'');
  }
  el('waltPurchaseSymbol').onchange=renderWaltPurchaseQuote;
  const purchaseForm=el('waltPurchaseForm');
  let purchaseRequest=null;
  purchaseForm.onsubmit=async event=>{
    event.preventDefault();
    const button=purchaseForm.querySelector('button');
    if(button.disabled)return;
    const symbol=el('waltPurchaseSymbol').value;
    const fields={kind:'purchase',amount_usdt:decimal('waltPurchaseAmount'),occurred_on:today()};
    const key=JSON.stringify([symbol,fields]);
    if(purchaseRequest?.key!==key)purchaseRequest={key,id:crypto.randomUUID()};
    button.disabled=true;
    try{
      await mutate('/walt/purchases?symbol='+encodeURIComponent(symbol),'POST',{...fields,request_id:purchaseRequest.id});
      purchaseRequest=null;el('waltPurchaseAmount').value='';
      await refresh();
      feedback('waltPurchaseFeedback','Покупка '+symbol+' записана. Остаток USDT и позиция обновлены.');
    }catch(error){feedback('waltPurchaseFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  const cashForm=el('waltCashForm');
  function cashHelp(){
    const kind=el('waltCashKind').value;
    const reflected=el('waltCashReflected');
    reflected.disabled=kind==='balance';
    if(reflected.disabled)reflected.checked=false;
    el('waltCashHelp').textContent=kind==='balance'
      ?'Введи весь свободный остаток на эту дату. Он заменит расчётный остаток на момент записи; в пополнения сумма не попадёт.'
      :reflected.checked
      ?'Движение сохранится в истории. Стоимость портфеля останется прежней.'
      :kind==='deposit'?'Введи зачисленную сумму USDT. Она войдёт в стоимость Walt и общий портфель. При переводе между площадками обнови и баланс отправителя.'
      :kind==='withdrawal'?'Сумма вычитается из свободного остатка по журналу.'
      :kind==='purchase'?'Введи списанную сумму с комиссией, если её удержали в USDT. Она вычтется из остатка. Затем обнови количество и себестоимость актива.'
      :'Сумма прибавится к свободным USDT. Отдельно обнови количество и себестоимость позиции.';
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
      await refresh();
      const message=fields.kind==='deposit'&&!fields.reflected
        ?'Пополнение сохранено в Walt и учтено в общей оценке.'
        :'Движение сохранено. Остаток пересчитан.';
      feedback('waltCashFeedback',message);
    }catch(error){feedback('waltCashFeedback',errorText(error),true)}
    finally{button.disabled=false}
  };
  el('assetsFxReset').onclick=()=>{if(data){el('assetsFxRate').value=data.fx.usd_rub||'';el('assetsFxDate').value=data.fx.as_of||today();fxRevision=data.fx.revision;savedFx=fxSnapshot()}};
  const active=()=>['assets','walt'].includes(state.page)&&!document.hidden;
  const pendingRefreshes=new Map();
  async function manualRefresh(){
    const button=el(state.page==='walt'?'waltRefresh':'assetsRefresh');
    const target=state.page==='walt'?'waltFeedback':'assetsFeedback';
    button.disabled=true;
    const label=button.textContent;
    button.textContent='Обновляем…';
    feedback(target,'Запрашиваем свежие данные…');
    if(liveBusy){pendingRefreshes.set(target,{button,target,label});return;}
    await refreshLive(true,{button,target,label});
  }
  function brokerRefreshWarning(result){
    const accounts=result?.unavailable_accounts||[];
    return accounts.length?'Не получены остатки: '+accounts.join(', ')+'. Проверь доступ токена к счетам.':'';
  }
  async function refreshLive(manual=false, feedbackTarget=null){
    if(liveBusy||(!manual&&!active()))return;
    liveBusy=true;
    try{
      if(!data)await refresh();
      if(!data)throw Error('Не удалось загрузить данные портфеля.');
      const requests=[];
      if(feedbackTarget?.target==='assetsFeedback'&&data.tinvest_configured)requests.push(mutate('/tinvest/refresh?force=true','POST',{}));
      if(manual||state.page==='walt'||data.manual.some(row=>row.included&&row.quote_symbol))requests.push(mutate('/quotes/refresh'+(manual?'?force=true':''),'POST',{}));
      const results=await Promise.allSettled(requests);
      const refreshed=await refresh();
      const messages=results.filter(item=>item.status==='rejected').map(item=>errorText(item.reason));
      for(const result of results){
        const warning=result.status==='fulfilled'&&brokerRefreshWarning(result.value);
        if(warning)messages.push(warning);
      }
      const quotes=results.find(item=>item.status==='fulfilled'&&item.value.requested_quotes!=null)?.value;
      if(quotes&&quotes.received_quotes<quotes.requested_quotes){
        messages.push('CoinGecko вернул '+quotes.received_quotes+' из '+quotes.requested_quotes+' котировок.');
      }
      if(refreshed===false)messages.push('Новые данные не удалось показать.');
      const message=messages.join(' ');
      if(feedbackTarget){
        feedback(feedbackTarget.target,message||'Обзор обновлён.',Boolean(message));
      }else if(active()){
        const target=state.page==='walt'?'waltFeedback':'assetsFeedback';
        const container=el(target);
        if(message){feedback(target,message,true);container.dataset.liveError='true'}
        else if(container.dataset.liveError==='true'){container.replaceChildren();delete container.dataset.liveError}
      }
    } catch(error) {
      if(feedbackTarget)feedback(feedbackTarget.target,errorText(error),true);
    } finally {
      liveBusy=false;
      if(feedbackTarget){
        feedbackTarget.button.disabled=false;
        feedbackTarget.button.textContent=feedbackTarget.label;
      }
      if(pendingRefreshes.size){
        const [key,queued]=pendingRefreshes.entries().next().value;
        pendingRefreshes.delete(key);
        void refreshLive(true,queued);
      }
    }
  }
  el('assetsFilter').onchange=render;el('assetsRefresh').onclick=el('waltRefresh').onclick=manualRefresh;
  function setCapitalMode(mode){
    capitalMode=mode;
    el('capitalByMarkets').setAttribute('aria-pressed',String(mode==='markets'));
    el('capitalByPlatforms').setAttribute('aria-pressed',String(mode==='platforms'));
    render();
  }
  el('capitalByMarkets').onclick=()=>setCapitalMode('markets');
  el('capitalByPlatforms').onclick=()=>setCapitalMode('platforms');
  el('assetsOpenWalt').onclick=()=>showPage('walt');el('waltOverview').onclick=()=>showPage('assets');el('assetsBrokerLink').onclick=()=>{assetsDetailsDialog.close();showPage('performance')};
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
