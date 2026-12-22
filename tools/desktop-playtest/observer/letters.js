// Participant recollections are not observer ratings. No outcome codes,
// scores or event times from this format can enter FieldNotes.summarize.
(() => {
  'use strict';
  const schema = 'empire.letters.1';
  const questions = {
    opening: ['选图和选国', '开局时，什么让你选了这张图、这个国家？当时还考虑过什么？'],
    flag: ['城外争夺', '城外有哪处地方值得争？你是怎么判断谁占上风、局面为什么变了或没变？'],
    recovery: ['城内遇袭', '遇袭后，城里什么停了？你怎么找到那里？后来有什么恢复了，怎么知道的？'],
    specialty: ['换个国家', '这个国家有什么不同？你第一次是怎么得手的？接下来遇到了什么门槛？'],
    road: ['短局抉择', '哪一刻，你本来还能做另一件事？你怎么选的，回城后看到了什么？'],
    trade: ['交易', '这局你做了哪些交易？你怎么知道东西到手了？哪一件会影响胜负，为什么？'],
    rival: ['初次遇敌', '第一次看见不认识的兵时，你怎么办？后来有什么让你觉得这办法管用或不管用？'],
    place: ['认路', '如果让一个没看过这局的人去找那条最重要的路，你会怎样指路？为什么那里最重要？'],
    research: ['研究与发展', '你做过什么研究？做完后得到了什么？后来把它用在了哪里？'],
  };
  const help = { alone: '只用游戏内信息', person: '有人提示或协助', guide: '看了外部攻略', unclear: '说不准' };
  const nations = { aegis: '圣盾王国', steppe: '苍穹汗国', xuanyao: '玄曜皇朝', frostwolf: '霜狼公国',
    solaris: '曦阳神国', crescent: '新月商邦', aurelian: '紫宸拜占庭', ironforge: '赤铁工坊邦' };
  const maps = { blackwood: '黑林隘道', twin: '双河渡口', golden: '金盆高地', grass: '草海', longwater: '长川王畿', ford: '风磨渡' };
  const result = { written: '写下回忆', lost: '没想起来', absent: '没遇到', pass: '不想回答' };
  function check(ok, error) {
    if (!ok) throw new Error(error);
  }
  function known(value, options, label) {
    check(typeof value === 'string' && Object.hasOwn(options, value), '请核对「' + label + '」。');
    return value;
  }
  function answer(value, kind, initial = false) {
    known(kind, result, '回忆情况');
    check(kind !== 'absent' || !initial, '首段还没选好。');
    check(typeof value === 'string' && value.length <= 240, '回信每段限 240 字。');
    if (kind === 'written') check(value.trim(), '写一点印象，或选择不答。');
    else check(!value.trim(), '未回答时请勿附带文字。');
    return value.trim();
  }
  function clean(raw) {
    check(raw && typeof raw.code === 'string' && /^[a-z0-9-]{3,16}$/i.test(raw.code),
      '请使用 3 至 16 位匿名代号，限字母、数字和短横。');
    const when = known(raw.when, { now: 1, later: 1 }, '回忆时间');
    const topic = raw.topic === '' && !raw.assigned && raw.response === 'pass' ? '' : known(raw.topic, questions, '追问');
    check(when !== 'later' || (topic === 'place' && raw.assigned), '隔局回信只追问认路。');
    check(typeof raw.assigned === 'boolean', '请核对追问来源。');
    return {
      code: raw.code.toUpperCase(), when, topic, assigned: raw.assigned,
      cohort: known(raw.cohort, FieldNotes.cohorts, '平时体验'),
      path: known(raw.path, FieldNotes.paths, '这局入口'),
      nation: known(raw.nation ?? '', { ...nations, '': true }, '国家'),
      map: known(raw.map ?? '', { ...maps, '': true }, '地图'),
      help: known(raw.help, help, '局外协助'),
      build: raw.build === null ? null : FieldNotes.version(raw.build),
      recall: answer(raw.recall, raw.memory, true), memory: raw.memory,
      detail: answer(raw.detail, raw.response), response: raw.response,
    };
  }
  // A recipient can open the offline file by itself. A prepared link carries
  // only an optional build fingerprint and the topic number, never a player.
  function invitation(topic, build) {
    if (topic) known(topic, questions, '追问');
    const prompt = topic ? Object.keys(questions).indexOf(topic) + 1 : 0;
    const tag = build ? FieldNotes.version(build) : null;
    return 'letter.html#' + encodeURIComponent(JSON.stringify([prompt, tag]));
  }
  function readLink(hash) {
    if (!hash) return { topic: '', build: null };
    let data;
    try { data = JSON.parse(decodeURIComponent(hash.slice(1))); } catch { /* handled below */ }
    check(Array.isArray(data) && data.length === 2 && Number.isInteger(data[0]) && data[0] >= 0
      && data[0] <= Object.keys(questions).length, '邀请页地址不完整，请重新打开。');
    return { topic: Object.keys(questions)[data[0] - 1] || '', build: data[1] === null ? null : FieldNotes.version(data[1]) };
  }
  function merge(records, data) {
    check(data?.schema === schema && Array.isArray(data.letters) && data.letters.length && data.letters.length <= 2000,
      '这里只收玩家主动导出的回信，不收其他文件。');
    const key = row => row.code + ':' + row.when;
    const byId = new Map(records.map(r => [key(r), r]));
    let repeats = 0;
    for (const raw of data.letters) {
      const row = clean(raw);
      const old = byId.get(key(row));
      if (old) {
        check(JSON.stringify(row) === JSON.stringify(old),
          row.code + ' 同一时点已有不同回信。未导入本批，不覆盖旧信。');
        repeats++;
      } else byId.set(key(row), row);
    }
    check(byId.size <= 2000, '请分批查看，单次不超过 2000 封。');
    return { letters: [...byId.values()], repeats };
  }
  function group(letters) {
    const groups = new Map();
    const opening = new Map(letters.filter(r => r.when === 'now').map(r => [r.code, r]));
    for (const r of letters) {
      const old = r.when === 'later' && opening.get(r.code);
      const paired = !!(old && r.build && old.path === r.path && old.cohort === r.cohort && old.nation === r.nation && old.map === r.map
        && old.help === r.help && JSON.stringify(old.build) === JSON.stringify(r.build));
      const key = JSON.stringify([r.build ?? r.code, r.cohort, r.path, r.help, r.when, r.topic, r.assigned, r.nation, r.map]);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push({ row: r, prior: paired ? old : null });
    }
    return [...groups.values()];
  }
  function elapsed(milliseconds) {
    if (!Number.isFinite(milliseconds) || milliseconds < 0 || milliseconds >= 60000000) return null;
    const t = Math.floor(milliseconds / 1000);
    return [Math.floor(t / 60), t % 60].map(n => String(n).padStart(2, '0')).join(':');
  }
  globalThis.FieldLetters = Object.freeze({ schema, questions, result, help, nations, maps, answer,
    clean, invitation, readLink, merge, group, elapsed });
})();
