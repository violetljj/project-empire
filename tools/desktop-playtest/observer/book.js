(() => {
  'use strict';
  const { cohorts, tasks, moves, paths, stage, again, trial, layout, version, schema, merge, summarize } = FieldNotes;
  const $ = id => document.getElementById(id);
  const form = $('sheet');
  const field = name => form.elements.namedItem(name);
  const completion = { done: '完成两局各十分钟', declined: '谢绝下一局', interrupted: '中途停止',
    mismatch: '条件与分配不符' };
  const orders = { ab: '先基准、后变体', ba: '先变体、后基准' };
  const changes = { yes: '改变', no: '没变', unclear: '说不清' };
  let build, records = [], mode = 'first', pending = false;
  function make(tag, text = '') {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  }
  function status(message, problem = false) {
    const target = $('status');
    target.textContent = message;
    target.hidden = !message;
    target.classList.toggle('problem', problem);
    if (message) target.focus({ preventScroll: true });
    if (message) target.scrollIntoView({ block: 'nearest' });
  }
  function populate(name, options) {
    const select = field(name);
    select.add(new Option('请选择', ''));
    for (const [key, label] of Object.entries(options)) select.add(new Option(label, key));
  }
  for (const [key, title] of Object.entries(tasks)) {
    const label = make('label', title);
    const select = make('select');
    select.name = key;
    label.append(select);
    $('tasks').append(label);
    populate(key, trial);
  }
  for (const [name, options] of Object.entries({ cohort: cohorts, path: paths, again, help: stage, stop: stage,
    variable: moves, order: orders, completion, change: changes })) populate(name, options);
  const watch = ObservationDesk.watch({ form, field });
  const inbox = ObservationDesk.inbox({ status, make, download });
  function update() {
    $('count').textContent = String(records.length);
    $('export').disabled = !records.length;
    watch();
    const ready = field('completion').value === 'done';
    field('change').disabled = !ready;
    if (!ready) field('change').value = '';
    const v = field('variable').value, o = field('order').value;
    $('scenarios').hidden = !v || !o;
    $('scenarios').replaceChildren();
    if (v && o) for (const s of layout(v, o)) $('scenarios').append(make('li', `${s.map}　#${s.seed}　${s.civ}`));
  }
  function show(tab) {
    mode = tab;
    for (const button of document.querySelectorAll('[data-tab]'))
      button.setAttribute('aria-pressed', String(button.dataset.tab === mode));
    form.hidden = mode === 'results' || mode === 'letters';
    $('results').hidden = mode !== 'results';
    $('letters').hidden = mode !== 'letters';
    for (const id of ['first', 'pair']) $(id).hidden = $(id).disabled = mode !== id;
    update();
    if (mode === 'results') results();
  }
  const incident = (u, key) => stage[u[key]] + (u[key + 'Time'] ? ' ' + u[key + 'Time'] : '');
  function readable(row) {
    if (row.mode === 'pair') return [row.code, orders[row.order], completion[row.completion],
      '计划变化：' + changes[row.change], '第一局：' + (row.planA || '—'), '第二局：' + (row.planB || '—'),
      '依据：' + (row.reason || '—'), '复玩意愿：' + (row.motivation || '—')].join('　');
    return [row.code, ...Object.entries(tasks).map(([k, t]) => t + ' ' + trial[row[k]]),
      '求助 ' + incident(row, 'help'), '放弃 ' + incident(row, 'stop'), '再开 ' + again[row.again], row.quote].join('　');
  }
  const stages = marks => Object.entries(marks).filter(([, n]) => n).map(([key, n]) => stage[key] + ' ' + n).join(' · ');
  function results() {
    const container = $('results');
    container.replaceChildren(make('h2', '按受试组查看'));
    container.append(make('p', records.length ? '分母只算实际观察到的机会。复玩对照是受邀的单独实验，不是留存率。'
      : '尚无真人记录。可填写手记，或从本机导入。这里不接收游戏日志或 AI 对局。'));
    for (const g of summarize(records)) {
      const r = g.first;
      const group = make('article');
      const condition = r.mode === 'first' ? paths[r.path] : moves[r.variable] + ' · ' + orders[r.order];
      group.append(make('h3', cohorts[r.cohort] + ' / ' + condition + '　' + g.count + ' 份'));
      const badge = make('span', `构建 ${r.build.revision.slice(0,10)} · 包 ${r.build.payloadSha256.slice(0,10)}${r.build.dirty ? ' · 含本地修改' : ''}`);
      badge.className = 'badge';
      group.append(badge);
      if (r.mode === 'first') {
        for (const [k, title] of Object.entries(tasks)) {
          const v = g.counts[k], p = make('p');
          p.append(make('strong', `${title}　独立 ${v.alone}/${v.observed}`),
            `　协助 ${v.assisted} · 未成 ${v.failed} · 未遇到 ${v.absent} · 未观察 ${v.skipped}`);
          group.append(p);
        }
        const a = g.replay;
        group.append(make('p', `主动再开 ${a.yes}/${g.count-a.unknown}　受邀 ${a.invited} · 未开 ${a.no} · 无观察机会 ${a.unknown}`),
          make('p', '首次求助　' + stages(g.help)), make('p', '首次放弃　' + stages(g.stop)));
      } else {
        const { declined, interrupted, mismatch } = g.outcomes;
        group.append(make('p', `完成 ${g.done}/${g.count}　谢绝 ${declined} · 中断 ${interrupted} · 条件不同 ${mismatch}`),
          make('p', `计划改变 ${g.changed}/${g.done} · 未改 ${g.unchanged} · 说不清 ${g.done-g.changed-g.unchanged}`));
      }
      const details = make('details');
      details.append(make('summary', '查看原始记录'));
      for (const row of g.members) {
        const box = make('div', readable(row));
        const forget = make('button', '移除这份');
        forget.type = 'button';
        forget.addEventListener('click', () => {
          if (!confirm('只从本页移除 ' + row.code + ' 的这份手记，不改已导出的文件？')) return;
          records = records.filter(x => x !== row);
          pending = records.length > 0;
          show('results');
          status('已从本页移除。');
        });
        box.append(document.createElement('br'), forget);
        details.append(box);
      }
      group.append(details);
      container.append(group);
    }
  }
  for (const button of document.querySelectorAll('[data-tab]'))
    button.addEventListener('click', () => { status(''); show(button.dataset.tab); });
  form.addEventListener('change', update);
  form.addEventListener('reset', () => queueMicrotask(update));
  form.addEventListener('submit', e => {
    e.preventDefault();
    if (form.hidden) return;
    try {
      if (!build) throw new Error('先选择本次试玩包里的 support/version.json。');
      const row = { ...Object.fromEntries(new FormData(form)), mode, build };
      const next = merge(records, { schema, observations: [row] });
      if (next.repeats) throw new Error('已经记过相同的一份。');
      records = next.records;
      pending = true;
      form.reset();
      update();
      status(row.code + ' 已记下。导出后再关页。');
    } catch (error) { status(error.message, true); }
  });
  for (const id of ['build', 'import']) $(id).addEventListener('change', async e => {
    const input = e.target;
    const file = input.files[0];
    if (!file) return;
    if (id === 'build') {
      build = null;
      inbox.invite(null);
      $('version').textContent = '还未指定版本。';
    }
    try {
      input.disabled = true;
      if (file.size > 20 * 1024 * 1024) throw new Error('文件过大，请只选版本文件或分批导出的记录。');
      let data;
      try { data = JSON.parse(await file.text()); } catch { throw new Error('无法读取 JSON，请检查文件类型。'); }
      if (id === 'build') {
        build = version(data);
        inbox.invite(build);
        $('version').textContent = `构建 ${build.revision.slice(0,10)} · 包 ${build.payloadSha256.slice(0,10)}${build.dirty ? ' · 含本地修改' : ''}`;
        status('版本已选定。');
      } else if (data?.schema === FieldLetters.schema) {
        const message = inbox.receive(data);
        show('letters');
        status(message);
      } else {
        const { records: next, repeats } = merge(records, data);
        const delta = next.length - records.length;
        records = next;
        show('results');
        status(`新增 ${delta} 份，跳过 ${repeats} 份相同记录。`);
      }
    } catch (error) { status(error.message, true); }
    finally { input.disabled = false; input.value = ''; }
  });
  function download(name, count, data) {
    const file = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const link = make('a');
    link.href = URL.createObjectURL(file);
    link.download = name + '-' + count + '.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 15000);
    status('已请求导出' + name + ' ' + count + ' 份。关页前请确认文件已保存。');
  }
  $('export').addEventListener('click', () => {
    if (!records.length) return;
    download('风磨渡手记', records.length, { schema, observations: records });
    pending = false;
  });
  window.addEventListener('beforeunload', e => {
    if (pending || inbox.pending) { e.preventDefault(); e.returnValue = ''; }
  });
  show(mode);
})();
