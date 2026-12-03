(() => {
  const skills = {
    sport: { name: 'Спорт', color: '#ffc481', tasks: [['cindy', 'Синди'], ['charge', 'Зарядка за неделю'], ['practice', 'Тренировка']] },
    english: { name: 'Английский', color: '#8bbaff', tasks: [['read', 'Чтение'], ['speak', 'Разговор'], ['write', 'Письмо'], ['listen', 'Аудирование']] },
    personal: { name: 'Личная жизнь', color: '#ffa6c8', tasks: [['practice', 'Шаг к цели']] },
    work: { name: 'Работа', color: '#b8a1ff', tasks: [['practice', 'Шаг к цели']] },
    finance: { name: 'Финансы', color: '#ffd18b', tasks: [['practice', 'Шаг к цели']] },
    hobby: { name: 'Хобби', color: '#70dfbd', tasks: [['practice', 'Практика']] },
  };
  const annualAwards = [
    { skill:'sport', title:'2026 · Регулярные тренировки и прогресс в Синди', reward:90 },
    { skill:'english', title:'2026 · Разговорная практика', reward:72 },
    { skill:'work', title:'2026 · Завершённый рабочий сезон', reward:72 },
    { skill:'personal', title:'2026 · Шаг вперёд в личной жизни', reward:60 },
    { skill:'hobby', title:'2026 · Регулярный контент и цель по аудитории', reward:120 },
    { skill:'finance', title:'2026 · Пройдены два рубежа по капиталу', reward:120 },
  ];
  function drawAvatar() {
    const canvas = el('questAvatar'), ctx = canvas.getContext('2d');
    const palette = {
      X:'#211927', H:'#73452f', D:'#ad7042', S:'#f2ad73', E:'#ffe0a2',
      A:'#4a5e39', L:'#849858', F:'#c3ae75', K:'#564939',
      T:'#30516a', B:'#72d3ca', P:'#544467', C:'#85939e', W:'#e6efd9',
      G:'#f0b55c', R:'#de715e',
    };
    const sprite = [
      '.............XX.................',
      '..........XXXDDXX...............',
      '.........XDDDDDDXXX.............',
      '........XDDDDHHDDDDX............',
      '.......XXHHHXXXXHHHHXX..........',
      '......XHHXXCCCCXXXXDDX..........',
      '......XXXCWBBBBBWCXXXX..........',
      '.......XXCBBBBBBBCXX............',
      '.......XHXXXXXXXXSHX............',
      '.......XHSSXSSSXSSHX............',
      '.......XXSESSESSSSX.............',
      '........XSSSSRSSSX..............',
      '.........XXSSSSXX...............',
      '........XALLXXLLAX..............',
      '.......XKXALALAAKXXX............',
      '......XKKXXAAAAXKKKX............',
      '.....XKKXFXFFFFXKFKX..XXXXXXX...',
      '.....XKKXFFXFXFFFFXX.XCCCCCCCX..',
      '.....XKXXFXCCXFXFFSXXCXWWWWWXCX.',
      '.....XXSSXXBCXXXFSSXXCXAABABXCX.',
      '......XSXFXCCXFXFXX.XCXABBAAXCX.',
      '.......XKFXGGXFKKX..XCXXXXXXXCX.',
      '.......XKKKXXKKKKX..XCCXCCRXCCX.',
      '.......XTTLXTTTTTX..XCCXCXCCCCX.',
      '.......XTTTXTTTTTX..XCCCCCCXCCX.',
      '........XTTXTTTX.....XCCXCCCCX..',
      '........XKKXXKKX......XXXXXXX...',
      '.......XKDDXXDDKX...............',
      '......XKDDKXXKDDKX..............',
      '......XXXXX..XXXXX..............',
    ];
    ctx.fillStyle = '#29233a';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#383149';
    ctx.fillRect(3, 5, 26, 22);
    ctx.fillStyle = '#201c31';
    ctx.fillRect(3, 29, 26, 2);
    sprite.forEach((row, y) => [...row].forEach((pixel, x) => {
      if (!palette[pixel]) return;
      ctx.fillStyle = palette[pixel];
      ctx.fillRect(x, y, 1, 1);
    }));
  }
  const key = 'content-hub:life-quest:v1';
  const skill = el('questSkill'), kind = el('questKind'), date = el('questDate');
  const count = el('questCount'), note = el('questNote'), status = el('questStatus');
  const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Moscow' }).format(new Date());
  let entries = [];
  try {
    entries = JSON.parse(localStorage.getItem(key) || '[]');
    if (!Array.isArray(entries)) throw new Error();
  } catch {
    status.textContent = 'Не удалось прочитать журнал.';
    el('questForm').querySelector('button').disabled = true;
    return;
  }
  function save(next) {
    try {
      localStorage.setItem(key, JSON.stringify(next));
    } catch {
      status.textContent = 'Браузер не смог сохранить запись.';
      return false;
    }
    entries = next;
    render();
    return true;
  }
  function weekStart(day) {
    const monday = new Date(day + 'T00:00:00Z');
    monday.setUTCDate(monday.getUTCDate() - (monday.getUTCDay() + 6) % 7);
    return monday.toISOString().slice(0, 10);
  }
  function xp(entry) {
    if (entry.kind === 'skip' || entry.kind.startsWith('skip:')) return -8;
    if (entry.kind === 'annual') return entry.reward;
    if (entry.kind === 'quest') return 20;
    if (entry.kind === 'charge') return entry.count * 4;
    if (entry.kind === 'cindy') return 12 + Math.min(entry.count, 10) * 2;
    return 12;
  }
  function taskName(entry) {
    if (entry.kind.startsWith('skip:')) return 'Пропуск · ' + skills[entry.skill].tasks.find(([id]) => id === entry.kind.slice(5))[1];
    return ['quest','annual'].includes(entry.kind) ? entry.title : skills[entry.skill].tasks.find(([id]) => id === entry.kind)?.[1] || 'Пропуск';
  }
  function render() {
    const cards = el('questSkills'), journal = el('questJournal');
    cards.replaceChildren();
    journal.replaceChildren();
    let upgrades = 0;
    for (const [id, info] of Object.entries(skills)) {
      const total = [...entries].sort((a,b) => a.day.localeCompare(b.day)).filter(row => row.skill === id)
        .reduce((sum, row) => Math.max(0, sum + xp(row)), 0);
      const levels = Math.floor(total / 60);
      upgrades += levels;
      const card = txt('div', '');
      card.className = 'quest-skill';
      card.style.setProperty('--skill', info.color);
      const progress = document.createElement('progress');
      progress.max = 60;
      progress.value = total % 60;
      progress.setAttribute('aria-label', info.name + ' · опыт до следующего уровня');
      const select = txt('button', info.name);
      select.type = 'button';
      select.onclick = () => {
        skill.value = id;
        updateTasks();
        el('questKind').focus();
      };
      card.append(select, txt('span', 'Ур. ' + (levels + 1) + ' · ' + total % 60 + '/60 XP'), progress);
      if (id === 'english') {
        const breakdown = txt('details', '');
        breakdown.append(txt('summary', 'Четыре навыка'));
        for (const [task, label] of info.tasks) {
          const points = [...entries].sort((a,b) => a.day.localeCompare(b.day))
            .filter(row => row.skill === id && (row.kind === task || row.kind === 'skip:' + task))
            .reduce((sum, row) => Math.max(0, sum + xp(row)), 0);
          breakdown.append(txt('span', label + ' · ур. ' + (Math.floor(points / 60) + 1) + ' · ' + points % 60 + '/60 XP'));
        }
        card.append(breakdown);
      }
      cards.append(card);
    }
    el('questLevel').textContent = 'Уровень ' + (Math.floor(upgrades / 3) + 1);
    el('questLevelProgress').value = upgrades % 3;
    el('questNext').textContent = 'Повышения навыков до следующего уровня · ' + upgrades % 3 + '/3';
    if (!entries.length) journal.append(txt('p', 'Здесь появятся твои достижения.'));
    for (const row of [...entries].reverse().sort((a, b) => b.day.localeCompare(a.day))) {
      const item = txt('div', '');
      item.className = 'quest-entry';
      const detail = row.kind === 'cindy' ? ' · кругов ' + row.count :
        row.kind === 'charge' ? ' · утр ' + row.count + '/7' : '';
      const remove = txt('button', 'Удалить');
      remove.type = 'button';
      remove.onclick = () => {
        if (window.confirm('Удалить запись и пересчитать опыт?') && save(entries.filter(entry => entry !== row))) {
          status.textContent = 'Запись удалена, опыт пересчитан.';
        }
      };
      remove.hidden = row.kind === 'annual';
      item.append(txt('strong', row.day.split('-').reverse().join('.') + ' · ' + skills[row.skill].name),
        txt('p', taskName(row) + detail + ' · ' + (xp(row)>=0?'+':'') + xp(row) + ' XP'), remove);
      if (row.note) item.append(txt('p', row.note));
      journal.append(item);
    }
    renderTasks();
    const rounds = entries.filter(row => row.kind === 'cindy').map(row => row.count);
    el('questRecord').textContent = rounds.length ? 'Личный рекорд Синди · ' + Math.max(...rounds) + ' кругов' : '';
  }
  function updateCount() {
    const charge = kind.value === 'charge', cindy = kind.value === 'cindy';
    el('questCountField').hidden = !(charge || cindy);
    count.disabled = !(charge || cindy);
    count.required = !count.disabled;
    count.min = cindy ? 1 : 0;
    count.max = cindy ? 500 : 7;
    count.value = '';
    el('questCountLabel').textContent = charge ? 'Сколько утр с зарядкой (0–7)' : 'Полных кругов · 5 подтягиваний, 10 отжиманий, 15 приседаний';
  }
  function updateTasks() {
    const tasks = skills[skill.value].tasks;
    const skips = skill.value === 'english' ? tasks.map(([id,label]) => ['skip:' + id, 'Пропуск · ' + label]) : [['skip', 'Пропуск']];
    kind.replaceChildren(...[...tasks, ...skips]
      .map(([id, label]) => new Option(label, id)));
    updateCount();
  }
  skill.replaceChildren(...Object.entries(skills).map(([id, info]) => new Option(info.name, id)));
  skill.onchange = updateTasks;
  kind.onchange = updateCount;
  date.value = today;
  date.max = today;
  el('questForm').onsubmit = event => {
    event.preventDefault();
    const weekly = kind.value === 'charge';
    const row = { skill: skill.value, kind: kind.value, day: weekly ? weekStart(date.value) : date.value,
      count: count.disabled ? 0 : count.valueAsNumber, note: note.value.trim() };
    const next = weekly ? entries.filter(entry => entry.kind !== row.kind || entry.day !== row.day) : [...entries];
    if (save([...next, row])) {
      status.textContent = weekly ? 'Итог недели сохранён · ' + xp(row) + ' XP за неделю.' : 'Записано · ' + (xp(row)>=0?'+':'') + xp(row) + ' XP.';
      note.value = '';
      count.value = '';
    }
  };
  const week = weekStart(today);
  const weekKey = key + ':weekly';
  const weekStatus = el('questWeekStatus'), retry = el('questRetry');
  let tasks = [];
  function renderTasks() {
    const host = el('questTasks');
    host.replaceChildren();
    tasks.forEach(({ skill: id, title }, index) => {
      const row = txt('div', '');
      row.className = 'quest-entry';
      const done = entries.some(entry => entry.quest === week + ':' + index);
      const button = txt('button', done ? 'Выполнено' : 'Выполнить · +20 XP');
      button.type = 'button';
      button.disabled = done;
      button.onclick = () => save([...entries, { skill:id, kind:'quest', day:today, title, quest:week+':'+index }]);
      row.append(txt('strong', skills[id].name), txt('p', title), button);
      host.append(row);
    });
  }
  async function loadTasks() {
    retry.hidden = true;
    weekStatus.textContent = 'Готовим задания недели…';
    try {
      const cached = JSON.parse(localStorage.getItem(weekKey) || 'null');
      if (cached?.week === week) {
        tasks = cached.tasks;
      } else {
        const response = await editorRequest('/api/life-quest/weekly', 'POST', { week });
        tasks = response.tasks;
        localStorage.setItem(weekKey, JSON.stringify({ week, tasks }));
      }
      weekStatus.textContent = 'Неделя с ' + week.split('-').reverse().join('.');
      renderTasks();
    } catch {
      weekStatus.textContent = 'Задания недоступны. Проверь, что локальная модель Ollama запущена.';
      retry.hidden = false;
    }
  }
  retry.onclick = loadTasks;
  drawAvatar();
  if (!entries.some(row => row.kind === 'annual')) {
    save([...entries, ...annualAwards.map(award => ({...award, kind:'annual', day:'2026-12-01'}))]);
  }
  updateTasks();
  render();
  loadTasks();
})();
