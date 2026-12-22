// Extra observer tools are optional. Manual event entries and older
// FieldNotes exports are unchanged, and no game process is controlled.
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const { questions, invitation, result, help, merge, group, schema, elapsed } = FieldLetters;

  function watch({ field, form }) {
    let start, timer;
    const marks = {};
    const keys = { help: '记求助', stop: '记放弃' };
    const clock = () => start === undefined ? null : elapsed(performance.now() - start);
    function update() {
      for (const [key, text] of Object.entries(keys)) {
        const button = $('stamp-' + key);
        const stage = field(key).value;
        const time = field(key + 'Time');
        time.disabled = ['', 'unknown', 'no'].includes(stage);
        if (stage === 'no' || stage === 'unknown') delete marks[key];
        if (time.disabled) time.value = '';
        else if (marks[key]) {
          if (!time.value) time.value = marks[key];
          delete marks[key];
        }
        button.textContent = marks[key] ? text + ' ' + marks[key] : text;
        button.disabled = !clock() || !!marks[key] || !!time.value || ['no', 'unknown'].includes(stage);
      }
    }
    function render() {
      $('elapsed').textContent = clock() ?? '—';
      if (clock() === null) {
        clearInterval(timer);
        update();
      }
    }
    $('start-watch').onclick = () => {
      start = performance.now();
      $('start-watch').disabled = true;
      render();
      update();
      timer = setInterval(render, 500);
    };
    for (const key of Object.keys(keys)) {
      $('stamp-' + key).onclick = () => {
        marks[key] = clock();
        update();
        if (!field(key).value) field(key).focus();
      };
      field(key + 'Time').addEventListener('input', update);
    }
    form.addEventListener('reset', () => {
      clearInterval(timer);
      start = undefined;
      for (const key of Object.keys(keys)) delete marks[key];
      $('elapsed').textContent = '00:00';
      $('start-watch').disabled = false;
    });
    return update;
  }

  function inbox({ status, make, download }) {
    let build, letters = [], pending = false;
    $('ask').add(new Option('玩家自选', ''));
    for (const [key, [title]] of Object.entries(questions))
      $('ask').add(new Option(title, key));
    function invite(pack) {
      build = pack;
      $('invite').href = invitation($('ask').value, build);
      $('letter-build').textContent = build ? '将带上所选构建的指纹，不附带代号。'
        : '尚未选定版本。无版本的回信只单独查看，不与其他回信合并。';
    }
    $('ask').onchange = () => invite(build);
    invite(null);
    const line = (label, kind, text) => make('p', label + '　' + (kind === 'written' ? text : '〔' + result[kind] + '〕'));
    function display() {
      $('received').textContent = String(letters.length);
      $('save-letters').disabled = !letters.length;
      const box = $('inbox');
      box.replaceChildren();
      if (!letters.length) box.append(make('p', '暂无玩家回信。'));
      for (const entries of group(letters)) {
        const { row: first } = entries[0];
        const block = make('article');
        const topic = questions[first.topic]?.[0] ?? '未选问题';
        const timing = first.when === 'now' ? '当局' : '隔局';
        const pack = first.build ? '构建 ' + first.build.revision.slice(0,10) + ' · 包 '
          + first.build.payloadSha256.slice(0,10) + (first.build.dirty ? ' · 含本地修改' : '') : '版本未核对';
        const badge = make('span', [FieldNotes.paths[first.path], FieldLetters.maps[first.map], FieldLetters.nations[first.nation],
          help[first.help], first.assigned ? '指定追问' : '自选追问', pack].filter(Boolean).join(' · '));
        badge.className = 'badge';
        block.append(make('h3', [FieldNotes.cohorts[first.cohort], timing, topic].join(' / ') + '　' + entries.length + ' 封'), badge);
        for (const { row, prior } of entries) {
          const item = make('details');
          item.append(make('summary', '回信 ' + row.code), line('先想起', row.memory, row.recall),
            line('追问后', row.response, row.detail));
          if (prior) {
            item.append(line('上次先想起', prior.memory, prior.recall));
            if (prior.topic === 'place') item.append(make('p', '上次已问认路，不能当作未经提示的复访。'));
          } else if (row.when === 'later') item.append(make('p', '未找到同代号、同版本且试玩条件一致的初记。'));
          const remove = make('button', '移除这封');
          remove.type = 'button';
          remove.onclick = () => {
            if (!confirm('只从本页移除 ' + row.code + ' 的这封信？已导出的文件不变。')) return;
            letters = letters.filter(note => note !== row);
            pending = !!letters.length;
            display();
            status('已移除这封回信。');
          };
          item.append(remove);
          block.append(item);
        }
        box.append(block);
      }
    }
    $('save-letters').onclick = () => {
      if (!letters.length) return;
      download('风磨渡回信', letters.length, { schema, letters });
      pending = false;
    };
    display();
    return {
      invite,
      get pending() { return pending; },
      receive(data) {
        const next = merge(letters, data);
        const delta = next.letters.length - letters.length;
        letters = next.letters;
        display();
        return '新增 ' + delta + ' 封回信，跳过 ' + next.repeats + ' 封相同回信。未计入观察手记。';
      },
    };
  }
  globalThis.ObservationDesk = Object.freeze({ watch, inbox });
})();
