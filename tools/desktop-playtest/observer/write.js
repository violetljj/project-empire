(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const { questions, result, help, readLink, clean, answer, schema } = FieldLetters;
  let dirty = false, initial;
  const letter = {};
  function status(message = '', problem = false) {
    const box = $('status');
    box.hidden = !message;
    box.classList.toggle('problem', problem);
    box.textContent = message;
    if (message) box.focus();
  }
  function step(id) {
    status();
    for (const item of document.querySelectorAll('main section')) item.hidden = item.id !== id;
    $(id).querySelector('h2').focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  function packageName() {
    const build = letter.build;
    $('version').textContent = build
      ? '构建 ' + build.revision.slice(0, 10) + ' · 包 ' + build.payloadSha256.slice(0, 10) + (build.dirty ? ' · 含本地修改' : '')
      : '未指定版本，只作单封参考。可选择游戏包内的 support/version.json。';
  }
  function options(id, items, first = '请选择') {
    $(id).add(new Option(first, ''));
    for (const [key, label] of Object.entries(items)) $(id).add(new Option(label, key));
  }
  try { initial = readLink(location.hash); } catch (error) {
    $('welcome').hidden = true;
    status(error.message, true);
    return;
  }
  options('cohort', FieldNotes.cohorts);
  options('path', FieldNotes.paths);
  options('help', help);
  function start(later) {
    Object.assign(letter, initial, {
      when: later ? 'later' : 'now',
      assigned: later || !!initial.topic,
      topic: later ? 'place' : initial.topic,
    });
    $('recallPrompt').textContent = later ? '再往前一局，你还记得哪个画面？' : '这局最先浮现在脑海的一幕是什么？';
    $('reference').textContent = later ? '请回想第一次写信的那局。中间要真的玩过另一局，不用翻旧信。'
      : '可以是你的一次选择、一件意料之外的事，或是卡住你的地方。';
    $('choose').hidden = letter.assigned;
    $('codeNote').textContent = later ? '用上一次写信时的代号。没有代号时请不要填写姓名。'
      : '已有观察代号请沿用，没有可用这里的随机代号。隔局回忆时记得用同一个。';
    if (!later) $('code').value = 'W-' + crypto.getRandomValues(new Uint32Array(1))[0].toString(16).toUpperCase().padStart(8, '0');
    packageName();
    step('memory');
  }
  $('now').onclick = () => start(false);
  $('later').onclick = () => start(true);
  function follow() {
    const selected = $('topic').value;
    $('question').textContent = selected ? questions[selected][1] : '只选一件想再谈的事。';
    $('extra').hidden = !selected;
    for (const button of $('follow').querySelectorAll('[data-answer]'))
      button.disabled = !selected && button.dataset.answer !== 'pass';
  }
  $('topic').addEventListener('change', () => {
    if ($('detail').value.trim()) {
      $('topic').value = letter.topic;
      status('已写过这道追问。想换题时请先清空这一段。', true);
      return;
    }
    status();
    letter.topic = $('topic').value;
    follow();
  });
  function describe(kind, value) {
    return kind === 'written' ? value : '〔' + result[kind] + '〕';
  }
  for (const button of document.querySelectorAll('[data-answer]')) button.addEventListener('click', () => {
    try {
      const kind = button.dataset.answer;
      if (!$('memory').hidden) {
        letter.recall = answer($('recall').value, kind, true);
        letter.memory = kind;
        dirty = true;
        if (!$('topic').options.length)
          options('topic', Object.fromEntries(Object.entries(questions).map(([k, v]) => [k, v[0]])));
        $('topic').value = letter.topic;
        follow();
        step('follow');
      } else if (!$('follow').hidden) {
        letter.detail = answer($('detail').value, kind);
        letter.response = kind;
        // Even the names of the maps and nations can cue a memory. Offer
        // them only after both answers have been committed.
        options('nation', FieldLetters.nations, '不确定或未选择');
        options('map', FieldLetters.maps, '不确定或未选择');
        $('free').textContent = '最初的印象　' + describe(letter.memory, letter.recall);
        $('answer').textContent = (questions[letter.topic]?.[0] || '追问') + '　' + describe(kind, letter.detail);
        step('review');
      }
    } catch (error) { status(error.message, true); }
  });
  $('build').addEventListener('change', async e => {
    const file = e.target.files[0];
    if (!file) return;
    const submit = document.querySelector('[type=submit]');
    submit.disabled = e.target.disabled = true;
    letter.build = null;
    try {
      if (file.size > 1024 * 1024) throw new Error();
      letter.build = FieldNotes.version(JSON.parse(await file.text()));
      status('已选择版本。');
    } catch { status('无法核对版本，请选择游戏包里的 support/version.json。', true); }
    finally {
      submit.disabled = e.target.disabled = false;
      e.target.value = '';
      packageName();
    }
  });
  const form = document.querySelector('form');
  form.addEventListener('input', () => { dirty = true; });
  form.addEventListener('submit', e => {
    e.preventDefault();
    if ($('review').hidden || $('build').disabled) return;
    try {
      for (const field of ['code', 'cohort', 'path', 'help', 'nation', 'map']) letter[field] = $(field).value.trim();
      const row = clean(letter);
      const data = new Blob([JSON.stringify({ schema, letters: [row] }, null, 2)], { type: 'application/json' });
      const link = document.createElement('a');
      link.href = URL.createObjectURL(data);
      link.download = '风磨渡回信-' + (row.when === 'now' ? '初记' : '隔局') + '.json';
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 15000);
      dirty = false;
      status('已请求导出。请在关闭前确认文件已保存。');
    } catch (error) { status(error.message, true); }
  });
  $('discard').onclick = () => {
    if (!confirm('放弃当前回信？只清空本页，不更改已导出的文件。')) return;
    dirty = false;
    form.reset();
    for (const key of Object.keys(letter)) delete letter[key];
    for (const id of ['topic', 'nation', 'map']) $(id).replaceChildren();
    $('question').textContent = $('recallPrompt').textContent = '';
    $('free').textContent = $('answer').textContent = '';
    step('welcome');
  };
  window.addEventListener('beforeunload', e => {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  });
})();
