/* Plain script so the same validator works on file:// and in Node tests. */
(() => {
  'use strict';
  const cohorts = { new: '类型新手', city: '经营玩家', rts: '传统 RTS 玩家' };
  const tasks = { train: '出兵', capture: '夺旗', recover: '受袭恢复', explain: '说清败因' };
  const trial = { alone: '独立完成', assisted: '协助完成', failed: '尝试未成', absent: '未遇到', skipped: '未观察' };
  const moves = { seed: '只换种子', civ: '只换己方文明', map: '只换地图' };
  const again = { yes: '主动开了', no: '未开', invited: '受邀后开', unknown: '没有机会观察' };
  const stage = { no: '全程未发生', lobby: '大厅', opening: '开局', economy: '城镇',
    army: '出兵', flag: '夺旗', raid: '受袭', recovery: '恢复', end: '结局', other: '其他', unknown: '未观察' };
  const paths = { guided: '新手入门', regular: '遭遇战', trial: '短局挑战', none: '未进局' };
  const schema = 'empire.fieldnotes.1';
  const has = (dict, key) => typeof key === 'string' && Object.hasOwn(dict, key);
  function need(ok, message) {
    if (!ok) throw new Error(message);
  }
  function choice(value, options, title) {
    need(has(options, value), '请核对「' + title + '」。');
    return value;
  }
  function note(value, title, required = false) {
    need(typeof value === 'string' && value.length <= 240 && (!required || value.trim()),
      '请补充「' + title + '」，不超过 240 字。');
    return value.trim();
  }
  function version(data) {
    need(data && typeof data.revision === 'string' && /^[0-9a-f]{40}$/.test(data.revision) && typeof data.dirty === 'boolean'
      && [data.payloadSha256, data.executableSha256, data.sourceSha256]
        .every(s => typeof s === 'string' && /^[0-9a-f]{64}$/.test(s)), '请选择随包 support/version.json。');
    return { revision: String(data.revision), dirty: data.dirty, payloadSha256: data.payloadSha256,
      executableSha256: data.executableSha256, sourceSha256: data.sourceSha256 };
  }
  function layout(variable, order) {
    choice(variable, moves, '对照项');
    choice(order, { ab: true, ba: true }, '次序');
    const first = { map: '双河渡口', seed: 82225, civ: '新月商邦' };
    const second = { ...first, ...({ seed: { seed: 55665 }, civ: { civ: '赤铁工坊邦' },
      map: { map: '黑林隘道' } })[variable] };
    return order === 'ab' ? [first, second] : [second, first];
  }
  function event(raw, key, title) {
    const place = choice(raw[key], stage, title);
    const happened = !['no', 'unknown'].includes(place);
    const clock = happened ? raw[key + 'Time'] : '';
    need(!happened || (typeof clock === 'string' && /^\d{1,3}:[0-5]\d$/.test(clock)),
      title + '需要经过时间，如 03:14。');
    return { [key]: place, [key + 'Time']: clock };
  }
  function clean(raw) {
    need(raw && typeof raw === 'object' && typeof raw.code === 'string'
      && /^[A-Z0-9-]{3,16}$/i.test(raw.code), '请使用 3 至 16 位匿名代号，限字母、数字和短横。');
    const row = { code: raw.code.toUpperCase(), cohort: choice(raw.cohort, cohorts, '自述经验'),
      mode: choice(raw.mode, { first: true, pair: true }, '观察类型'), build: version(raw.build) };
    if (row.mode === 'first') {
      const path = choice(raw.path, paths, '首局入口');
      const answers = {};
      for (const [key, title] of Object.entries(tasks)) {
        const mark = choice(raw[key], trial, title);
        need(path !== 'none' || ['absent', 'skipped'].includes(mark), '未进局不能记录局内表现。');
        answers[key] = mark;
      }
      const help = event(raw, 'help', '首次求助');
      const stop = event(raw, 'stop', '首次放弃');
      const replay = choice(raw.again, again, '再开一局');
      need(path !== 'none' || replay === 'unknown', '未进局无法观察再开。');
      need(!(Object.values(answers).includes('assisted') && help.help === 'no'),
        '有协助但没有求助？请核对是否主动提示，主动提示的任务标为未观察，勿计作独立。');
      return { ...row, path, ...answers, ...help, ...stop, again: replay,
        quote: note(raw.quote, '观察记录', answers.explain === 'alone' || answers.explain === 'assisted'
          || !!help.helpTime || !!stop.stopTime) };
    }
    const assigned = layout(raw.variable, raw.order);
    if (raw.assigned !== undefined) need(Array.isArray(raw.assigned) && raw.assigned.length === assigned.length
      && assigned.every((a, i) => Object.keys(a).every(k => raw.assigned[i]?.[k] === a[k])),
      '对照场景与次序不一致，请核对版本和条件。');
    const completion = choice(raw.completion,
      { done: true, declined: true, interrupted: true, mismatch: true }, '对照进度');
    const done = completion === 'done';
    const planA = note(raw.planA, '第一局计划', done);
    const planB = note(raw.planB, '第二局计划', done);
    const motivation = note(raw.motivation, '复玩意愿和原因', completion !== 'interrupted');
    const change = done ? choice(raw.change, { yes: true, no: true, unclear: true }, '计划变化') : 'unclear';
    const reason = note(raw.reason, '取舍依据或中断原因', done || completion === 'mismatch');
    return { ...row, variable: raw.variable, order: raw.order, assigned, completion,
      change, planA, planB, reason, motivation };
  }
  const key = row => [row.code, row.mode].join(':');
  const buildKey = row => JSON.stringify(row.build);
  function merge(records, file) {
    need(file?.schema === schema && Array.isArray(file.observations)
      && file.observations.length > 0 && file.observations.length <= 2000, '只接受本手记导出的非空记录。');
    const known = new Map(records.map(row => [key(row), row]));
    let repeats = 0;
    for (const item of file.observations) {
      const row = clean(item);
      const old = known.get(key(row));
      if (old) {
        need(JSON.stringify(old) === JSON.stringify(row),
          row.code + ' 同一观察类型已有不同内容。未导入本批，不覆盖旧记录。');
        repeats++;
      } else known.set(key(row), row);
    }
    need(known.size <= 2000, '请按批次单独查看，单次不超过 2000 份。');
    return { records: [...known.values()], repeats };
  }
  function summarize(records) {
    const buckets = new Map();
    for (const row of records) {
      const group = [buildKey(row), row.cohort, row.mode, row.mode === 'first'
        ? row.path : row.variable + '.' + row.order].join('/');
      if (!buckets.has(group)) buckets.set(group, []);
      buckets.get(group).push(row);
    }
    const tally = (rows, field, options) => Object.fromEntries(Object.keys(options)
      .map(k => [k, rows.filter(row => row[field] === k).length]));
    return Array.from(buckets.values(), rows => {
      const first = rows[0];
      const group = { first, members: rows, count: rows.length };
      if (first.mode === 'pair') {
        const done = rows.filter(r => r.completion === 'done');
        return { ...group, done: done.length, changed: done.filter(r => r.change === 'yes').length,
          unchanged: done.filter(r => r.change === 'no').length,
          outcomes: tally(rows, 'completion', { declined: 0, interrupted: 0, mismatch: 0 }) };
      }
      const counts = {};
      for (const k of Object.keys(tasks)) {
        counts[k] = tally(rows, k, trial);
        counts[k].observed = rows.length - counts[k].absent - counts[k].skipped;
      }
      return { ...group, counts, replay: tally(rows, 'again', again), help: tally(rows, 'help', stage),
        stop: tally(rows, 'stop', stage) };
    });
  }
  globalThis.FieldNotes = Object.freeze({ schema, cohorts, tasks, trial, moves, again, stage, paths,
    version, layout, clean, key, merge, summarize });
})();
