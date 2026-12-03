/* Local IIS return vs. public benchmark closes. No chart CDN. */
'use strict';
(() => {
  const panel = document.querySelector('#benchmarkPanel');
  const el = (id) => document.getElementById(id);
  const palette = {iis:'#a994ff', sp500:'#6bd9c9', rtsi:'#ffc474', imoex:'#87b8ff'};
  const dateFmt = new Intl.DateTimeFormat('ru-RU', {day:'2-digit', month:'short', year:'numeric', timeZone:'UTC'});
  const percent = new Intl.NumberFormat('ru-RU', {maximumFractionDigits:2, minimumFractionDigits:2, signDisplay:'exceptZero'});
  let controller;
  const when = (value) => dateFmt.format(new Date(value + 'T00:00:00Z'));
  const pct = (value) => value == null ? '—' : percent.format(value) + '%';
  function html(tag, value) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    return node;
  }
  function svg(tag, attrs, value) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (value !== undefined) node.textContent = value;
    return node;
  }

  function draw({dates, series, approximate}) {
    const width=800, height=275, left=77, right=780, top=19, bottom=235;
    const levels = series.flatMap(({values})=>values.filter(v=>v!==null));
    const lo = Math.min(0,...levels), hi = Math.max(0,...levels);
    const padding = Math.max(0.25, (hi-lo)*0.07);
    const min=lo-padding, max=hi+padding;
    const dateValues = dates.map(d=>Date.parse(d+'T00:00:00Z'));
    const x = (n) => left + (dateValues[n]-dateValues[0])/(dateValues.at(-1)-dateValues[0])*(right-left);
    const y = (v) => bottom - (v-min)/(max-min)*(bottom-top);
    const chart = svg('svg', {viewBox:`0 0 ${width} ${height}`, role:'img', 'aria-label':'Накопленная доходность в рублях. Значения по датам доступны под графиком.'});
    for (const v of [hi||max, ...(hi>0&&lo<0?[0]:[]), lo||min]) {
      chart.append(svg('line',{x1:left,x2:right,y1:y(v),y2:y(v),class:'bench-grid'}),
                   svg('text',{x:left-8,y:y(v)+5,'text-anchor':'end',class:'bench-axis'},pct(v)));
    }
    const zero = y(0);
    chart.append(svg('line',{x1:left,x2:right,y1:zero,y2:zero,class:'bench-zero'}),
                 svg('text',{x:left,y:263,'text-anchor':'start',class:'bench-axis'},when(dates[0])),
                 svg('text',{x:right,y:263,'text-anchor':'end',class:'bench-axis'},when(dates.at(-1))));
    const guides = svg('g', {});
    const cards = [];
    for (const line of [...series].reverse()) {
      let path = '', next = 'M';
      line.values.forEach((v,i)=>{
        if (v===null) { next='M'; return; }
        path += `${next}${x(i).toFixed(2)},${y(v).toFixed(2)}`;
        next='L';
      });
      if (path) chart.append(svg('path',{d:path,stroke:palette[line.key],fill:'none','stroke-width':line.key==='iis'?3:2,'vector-effect':'non-scaling-stroke'}));
    }
    chart.append(guides);
    el('benchmarkGraph').replaceChildren(chart);
    for (const line of series) {
      const card=html('div');
      card.className='bench-card';
      card.style.setProperty('--curve', palette[line.key]);
      const name=html(line.source?'a':'span', line.label);
      if (line.source) {
        name.href=line.source;
        name.target='_blank';
        name.rel='noopener noreferrer';
      }
      const result=html('strong');
      card.append(name,result);
      if (line.reason) card.append(html('small',line.reason));
      cards.push([card,result]);
    }
    el('benchmarkLegend').replaceChildren(...cards.map(([card])=>card));
    const cursor=el('benchmarkCursor');
    cursor.max=dates.length-1;
    cursor.value=cursor.max;
    const focus = (i) => {
      el('benchmarkDate').textContent=when(dates[i]);
      cursor.setAttribute('aria-valuetext', when(dates[i]));
      guides.replaceChildren(svg('line',{x1:x(i),x2:x(i),y1:top,y2:bottom,class:'bench-guide'}));
      series.forEach((line,j)=>{
        const v=line.values[i];
        cards[j][1].textContent=pct(v);
        if (v!==null) guides.append(svg('circle',{cx:x(i),cy:y(v),r:4,fill:palette[line.key]}));
      });
    };
    cursor.oninput=()=>focus(Number(cursor.value));
    focus(dates.length-1);
    el('benchmarkResult').hidden=false;
    el('benchmarkStatus').textContent=approximate
      ? 'ИИС: приближённая доходность без влияния пополнений и выводов (Modified Dietz).'
      : 'ИИС: доходность по сохранённым снимкам. В периоде не было внешних денежных потоков.';
  }

  async function load(manual=false) {
    controller?.abort();
    const account = panel.dataset.account || '';
    if (!account || panel.closest('#report').hidden) return;
    const request = new AbortController();
    controller=request;
    const button=el('benchmarkReload');
    button.disabled=manual;
    el('benchmarkStatus').textContent=manual?'Обновляем снимок и операции Т-Инвестиций…':'Загружаем историю доходности…';
    const params=new URLSearchParams({account_id:account, days:el('benchmarkDays').value});
    try {
      const options={signal:request.signal,cache:'no-store'};
      if(manual){
        const token=await fetch('/api/editor-token',options).then(r=>r.json());
        options.method='POST';
        options.headers={'X-CSRF-Token':token.token};
      }
      const response=await fetch('/api/iis-review/benchmarks'+(manual?'/refresh':'')+'?'+params,options);
      if(!response.ok){
        const error=await response.json().catch(()=>({}));
        throw new Error(typeof error.detail==='string'?error.detail:'HTTP '+response.status);
      }
      const data=await response.json();
      if (request.signal.aborted) return;
      if (data.reason) {
        el('benchmarkStatus').textContent='Доходность не рассчитана: '+data.reason+'.';
      } else {
        draw(data);
        if(manual&&data.to)el('benchmarkStatus').append(' Данные до '+when(data.to)+'.');
      }
    } catch (error) {
      if (!request.signal.aborted) el('benchmarkStatus').textContent='Не удалось обновить график. '+error.message;
    }finally{
      if(controller===request)button.disabled=false;
    }
  }

  el('benchmarkDays').addEventListener('change',()=>load());
  el('benchmarkReload').addEventListener('click',()=>load(true));
  el('account').addEventListener('change',()=>{
    controller?.abort();
    panel.dataset.account='';
    el('benchmarkResult').hidden=true;
    el('benchmarkStatus').textContent='Загружаем выбранный счёт…';
  });
  document.addEventListener('iis:benchmark-account',()=>load());
})();
