(() => {
'use strict';
const $ = q => document.querySelector(q);
const all = q => [...document.querySelectorAll(q)];
const d = JSON.parse($('#snapshot').textContent);
const { git, fixed, qa, queue, receipts, lab, arena } = d;
const esc = x => String(x ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const short = h => esc(typeof h === 'string' && h.slice(0, 9) || '未记录');
const n = (value, digits = 0) => Number.isFinite(value) ? value.toFixed(digits) : '—';
const duration = ms => Number.isFinite(ms) ? (ms < 1000 ? n(ms) + ' ms' : n(ms / 1000, 1) + ' s') : '—';
const time = (t, full = false) => {
  if (!Number.isFinite(Date.parse(t))) return '未记录';
  const v = new Date(t), part = n => String(n).padStart(2, '0');
  return (full ? v.getFullYear() + '.' : '') + part(v.getMonth() + 1) + '.' + part(v.getDate()) + ' ' +
    part(v.getHours()) + ':' + part(v.getMinutes()) + (full ? ':' + part(v.getSeconds()) : '');
};
function href(file) {
  if (!file) return '';
  const absolute = /^[a-z]:\//i.test(file);
  const rel = file.split('/').map((s, i) => absolute && i === 0 ? s : encodeURIComponent(s)).join('/');
  const url = new URL(absolute ? 'file:///' + rel : rel, d.base);
  return url.protocol === 'file:' && !url.host ? esc(url.href) : '';
}
const link = (file, label = file) => file ?
  `<a class="path" target="_blank" rel="noreferrer" title="${esc(file)}" href="${href(file)}">${esc(label)} ↗</a>` : '';
const button = code => `<button class="copy" data-copy="${esc(code)}" title="复制命令">${esc(code)} ⧉</button>`;
const empty = message => `<div class="empty">${esc(message)}</div>`;
const result = pass => pass === null ? '未确认' : pass ? '通过' : '未通过';
const state = row => !row ? '无报告' : result(row.passed) + ' · ' + row.identity;
const kind = { verify: '验证', playtest: '实机交互', release: '发行' };
function title(row) {
  if (row.kind === 'playtest') {
    if (row.mode === 'full') return '实机交互 · 全流程';
    return row.mode === 'focused' ? '实机交互 · 定向' : '实机交互 · 范围未知';
  }
  if (row.kind === 'release') {
    if (row.mode === 'full') return '发行全验';
    return row.mode === 'smoke' ? '便携包冒烟' : '发行 · 范围未知';
  }
  return [kind[row.kind], row.label || row.mode || ''].join(' ');
}
const label = r => r.passed === false ? 'failed' : r.passed === true && r.identity === '同一提交' ? 'good' : 'muted';
const note = (s, color = '') => `<span class="badge ${color}">${esc(s)}</span>`;
const anchor = (id, name, value, detail, cls = '') => `<a class="stat" href="#${id}" ${id === 'checks' ? 'data-select="verify"' : ''}><span>${name}</span>
  <strong class="${cls}">${value}</strong><small>${detail}</small></a>`;
const ratio = (a, b) => `${n(a)}<i> / ${n(b)}</i>`;
function header() {
  const verify = receipts.find(r => r.kind === 'verify');
  const last = fixed[0], running = queue?.jobs.filter(j => j.state === 'running').length;
  return `<header><div class="width top">
    <div class="brand"><svg width="34" height="36" viewBox="0 0 34 36" fill="#e0b77c" aria-hidden="true">
      <path d="M2 6h5v4h3V6h4v9H2zm18 0h4v4h3V6h5v9H20zM4 17h26v10l-11 6v-9a2 2 0 0 0-4 0v9L4 27z"/>
      <path d="m17 1 2.4 3L17 7l-2.4-3Z"/></svg><div>代号：帝国<small>PROJECT EMPIRE</small></div></div>
    <nav><a href="#desktop">实机</a><a href="#checks">验收</a><a href="#sim">模拟</a></nav>
    <span class="stamp">${d.quick ? '快照 · 未核指纹' : '本地快照'}　${time(d.generatedAt, true)}</span></div></header>
    <div class="width"><div class="heading"><div><h1>开发控制台</h1><p class="status">
    ${git ? `<b>${esc(git.branch)} / ${short(git.commit)}</b>　${n(git.changes)} 项改动 · 暂存 ${n(git.staged)} · 新增未跟踪 ${n(git.untracked)} · 冲突 ${n(git.conflicts)}` : '当前工作树未知'}</p></div>
    <div class="regenerate">重新生成　${button('pnpm dev:dashboard')}</div></div>
    ${d.warnings.map(w => `<p class="warning">报告提示 · ${esc(w)}</p>`).join('')}
    <div class="stats">
    ${anchor('desktop', '桌面全量巡检', qa.full ? ratio(qa.full.count, qa.full.total) : '—',
      qa.full ? state(qa.full) : '等待全量报告', qa.full ? label(qa.full) : '')}
    ${anchor('checks', '最近验证 · ' + esc(verify?.label || verify?.mode || '未运行'),
      verify ? ratio(verify.steps.filter(s => s.status === 'PASS').length, verify.steps.length) : '—',
      verify ? state(verify) : '等待 verify 回执', verify ? label(verify) : '')}
    ${anchor('sim', '冻结回放 · 最近一轮', last ? ratio(last.matched, last.total) : '—', last ?
      (last.full ? '全套' : '选例 / 旧基准') + ' · ' + duration(last.elapsedMs) + ' · 复用 ' + n(last.reused) : '等待回放记录',
      last && !last.passed ? 'failed' : 'muted')}
    ${anchor('queue', '共享队列', queue ? `${running}<i> 运行　</i>${queue.jobs.length - running}<i> 等待</i>` : '—',
      queue?.threadBudget ? `线程上限 ${n(queue.threadBudget)} · 模拟 ${n(queue.simBudget)}` : '生成时状态 · 不自动轮询')}
    </div>
    <div class="columns"><section id="desktop"></section><aside>${taskList()}${workQueue()}</aside></div>`;
}
function workQueue() {
  const res = { compile: '编译', sim: '模拟', gpu: 'GPU', shared: '共享', exclusive: '独占', light: '轻量' };
  return `<section id="queue"><h2>任务队列</h2><div class="jobs">${queue?.jobs.length ? queue.jobs.map(job => {
    const active = job.state === 'running';
    const elapsed = active ? job.runningSeconds : job.waitSeconds ?? job.queuedSeconds;
    return `<div class="item"><div><b>${esc(job.name)}</b>
      <small>${res[job.resource] || (job.slots === queue.capacity ? '独占' : '共享')}${job.threads ? ' · ' + n(job.threads) + ' 线程' : ''} · PID ${n(job.childPid || job.ownerPid)}</small></div>
      <div>${note(active ? '运行中' : '等待', active ? 'good' : '')}
      <small>${Number.isFinite(elapsed) ? n(elapsed) + ' s' : '起始未知'}</small></div></div>`;
  }).join('') : empty(queue ? '当前队列空闲' : '无法读取队列')}</div></section>`;
}
function taskList() {
  const lanes = [{ kind: 'playtest', mode: 'full' }, { kind: 'playtest', mode: 'focused' },
    { kind: 'release', mode: 'full' }, { kind: 'release', mode: 'smoke' }];
  const byKind = lanes.map(lane => {
    const r = receipts.find(r => r.kind === lane.kind && lane.mode === r.mode);
    if (!r && lane.mode !== 'full') return '';
    return `<a class="item" href="#checks" data-select="${lane.kind}"><div><b>${title(lane)}</b>
      <small>${r ? time(r.timestamp) + ' · ' + r.identity : '暂无回执'}</small></div>
      ${note(r ? result(r.passed) + ' ↘' : '—', r ? label(r) : '')}</a>`;
  });
  const failed = receipts.find(r => r.passed === false);
  const detail = failed?.steps.find(s => s.status === 'FAIL');
  return `<section><h2>验收摘要</h2>${byKind.join('')}
    ${failed ? `<a class="warnbox" href="#checks" data-select="failed">最近一次失败　${time(failed.timestamp)}
      <b>${esc(title(failed))} / ${esc(detail?.id || '查看回执')}</b></a>` : ''}
    <small class="aside-note">按报告原始结果展示。灰色表示版本或输入未确认；定向复测不替代全量验收。</small></section>`;
}
let scope = qa.full || !qa.focused ? 'full' : 'focused';
const scene = s => ({ opening: '开局', economy: '生产', battle: '会战', town: '城镇', fog: '迷雾' })[s] ?? s;
function diagnosis(row) {
  if (!row.pair) return '';
  const region = { hudHits: 'HUD 命中区内', outsideHits: '命中区外', unknown: '区域未知' };
  const share = v => Number.isFinite(v) ? n(v * 100, 1) + '%' : '—';
  const hasGate = row.regions.some(r => r.gateShare != null);
  return `<p>帧对 ${esc(row.pair.join('–'))} · ${esc(row.band)} 峰值 ${n(row.peak, 3)}
    ${hasGate ? '门禁贡献' : '热图占比'} · ${row.regions.map(r => esc(region[r.name] || r.name) + ' ' + share(hasGate ? r.gateShare : r.share)).join(' · ')}</p>
    ${row.hotspots.length ? `<details><summary>热区分布 · 门禁贡献与热图占比</summary>
    ${row.hotspots.toSorted((a,b) => (b.gateShare ?? 0) - (a.gateShare ?? 0))
      .map(h => `<p>${esc(h.bounds.join(', '))}　门禁 ${share(h.gateShare)}　热图 ${share(h.share)}</p>`).join('')}
    <small>热区按物理坐标分组，不代表发生变化的图层。热图诊断与门禁帧差的采样范围和计算方法不同。</small></details>` : ''}`;
}
function rerun(row) {
  // This command is copied into a terminal; never copy arbitrary strings from a report.
  return /^(opening|economy|battle|town|fog)$/.test(row.scene) && /^\d+×\d+$/.test(row.size)
    ? button('pnpm qa:desktop --scene ' + row.scene + ' --size ' + row.size.replace('×', 'x')) : '';
}
function displayQA(index, image) {
  const q = qa[scope];
  const selected = index ?? Math.max(0, q?.cases.findIndex(c => !c.passed));
  const r = q?.cases[selected];
  const names = { screenshot: '截图', before: '前帧', after: '后帧', heatmap: '热图' };
  const key = image || (r?.heatmap ? 'heatmap' : 'screenshot');
  const pic = r?.[key] || q?.overview;
  $('#desktop').innerHTML = `<div class="row"><h2>原生实机巡检</h2><div class="tabs">
    ${['full','focused'].map(s => `<button data-scope="${s}" aria-pressed="${s === scope}" ${qa[s] ? '' : 'disabled'}>${s === 'full' ? '全量' : '定向复测'}</button>`).join('')}
    </div></div>${q ? `
    <div class="meta">${note(state(q), label(q))}<span>${q.inferredTime ? '文件时间 ' : ''}${time(q.timestamp)} · ${n(q.seconds, 1)} s · 最低 ${n(q.minFps, 1)} FPS</span>${link(q.immutable || q.file, '报告')}</div>
    ${q.errors.map(e => `<p class="warning">${esc(e)}</p>`).join('')}
    <div class="image">${pic ? `<button data-preview title="查看大图"><img alt="${esc(r.scene)} ${names[key]}" src="${href(pic)}"></button>` : ''}
      <span ${pic ? 'hidden' : ''}>未留图或文件已移走</span></div>
    <div class="row under"><b>${esc(scene(r.scene))} · ${esc(r.size)}</b>
      <div class="tabs">${Object.entries(names).filter(([k]) => r[k]).map(([k,name]) => `<button data-pic="${k}" aria-pressed="${key === k}">${name}</button>`).join('')}</div></div>
    <p class="readings">${n(r.fps,1)} FPS · 帧差（左 / 中 / 右） ${['left','mid','right'].map(k => n(r.diff?.[k],3)).join(' / ')}
      · 阈值 &lt; ${n(q.threshold,2)}</p>
    ${diagnosis(r)}
    ${r.failures.map(f => `<p class="warning">${esc(f)}</p>`).join('')}
    ${r.passed ? '' : rerun(r)}
    <div class="cases">${q.cases.map((v,i) => ({v,i})).sort((a,b) => a.v.size.localeCompare(b.v.size)).map(({v,i}) =>
      `<button data-case="${i}" aria-pressed="${i === selected}" class="${v.passed ? '' : 'bad'}">
      <b>${v.passed ? '✓' : '×'} ${esc(scene(v.scene))}</b><small>${esc(v.size)}</small></button>`).join('')}</div>
    <details class="details"><summary>版本与输入 · EXE ${short(q.binary)}</summary>
    <p>采集时提交 ${short(q.commit)} · ${q.dirty == null ? '工作树未知' : q.dirty ? '含本地修改' : '输入域干净'} · ${esc(q.freshness)}</p>
    <p>${esc(q.binaryPath)}</p>${q.notes.map(n => `<p>${esc(n)}</p>`).join('')}
    ${Object.entries(q.inputs).map(([k,v]) => `<p>${esc(k)}　记录 ${short(v)}　当前默认 ${short(d.current?.[k])}</p>`).join('')}
    <p>${d.quick ? '本次跳过指纹采集。' : ''}指纹仅供核对，时间与目录元数据不能证明部署字节一致。</p>${link(q.file)}　${link(q.overview, '全景拼图')}</details>
    ` : empty('还没有桌面巡检报告。运行 pnpm qa:desktop 后重新生成。')}`;
  const img = $('.image img');
  if (img) {
    const fallback = $('.image span');
    const hide = () => { img.parentElement.hidden = true; fallback.hidden = false; };
    img.onerror = hide;
    if (img.complete && !img.naturalWidth) hide();
  }
  all('[data-scope]').forEach(b => b.onclick = () => { scope = b.dataset.scope; displayQA(); });
  all('[data-pic]').forEach(b => b.onclick = () => displayQA(selected, b.dataset.pic));
  all('[data-case]').forEach(b => b.onclick = () => displayQA(Number(b.dataset.case)));
  if ($('[data-preview]')) $('[data-preview]').onclick = () => {
    $('#zoom img').src = img.src;
    $('#zoom').showModal();
  };
}
function runDetails(r) {
  return `<details class="receipt">
    <summary><b>${esc(title(r))}</b>${note(state(r), label(r))}<span>${n(r.steps.filter(s => s.status === 'PASS').length)}/${r.steps.length} 步 · ${duration(r.elapsedMs)}</span><span>${time(r.timestamp)}</span></summary>
    <div class="body"><p>提交 ${short(r.commit)} · ${r.dirty === true ? '含本地修改' : r.dirty === false ? '工作树干净' : '工作树未知'}
      ${r.binary ? ' · EXE ' + short(r.binary) : ''} · ${link(r.file)}</p>
    ${r.pathCount ? `<details><summary>输入路径 · ${r.pathCount}</summary><pre>${esc(r.paths.join('\n'))}${r.pathCount > r.paths.length ? '\n… 其余见报告' : ''}</pre></details>` : ''}
    ${r.uncovered.length ? `<p class="warning">未覆盖　${esc(r.uncovered.join(' · '))}</p>` : ''}
    ${r.error ? `<p class="warning">${esc(r.error)}</p>` : ''}
    <div class="step cols"><b>步骤</b><span>排队</span><span>执行</span><span>总耗时</span></div>
    ${r.steps.map(s => `<div class="step"><span title="${esc(s.command)}">${note(s.status, s.status === 'FAIL' ? 'failed' : '')} ${esc(s.id)}</span>
      <span>${duration(s.waitMs)}</span><span>${duration(s.runMs)}</span><span>${duration(s.ms)}</span></div>
      ${s.detail ? `<pre>${esc(s.detail)}</pre>` : ''}`).join('')}</div>
  </details>`;
}
function timings(list) {
  const latest = list[0];
  if (!latest) return '';
  const slow = latest.steps.filter(s => s.status !== 'SKIP' && s.ms != null).sort((a,b) => b.ms - a.ms)[0];
  if (!slow) return '';
  const split = slow.waitMs == null ? '' : `（排队 ${duration(slow.waitMs)} · 执行 ${duration(slow.runMs)}）`;
  // Compare individual step durations. Parallel steps cannot be summed into a wall-clock cost.
  const history = list.filter(r => r.kind === latest.kind && r.mode === latest.mode)
    .map(r => ({ r, step: r.steps.find(s => s.id === slow.id && s.command === slow.command) }))
    .filter(v => v.step?.status === 'PASS' && v.step.ms != null).slice(0, 12).reverse();
  return `<p class="timings">最近一轮耗时最长　<b>${esc(slow.id)}</b>　${duration(slow.ms)} ${split}</p>
    ${history.length < 2 ? '' : `<details class="durations"><summary>同模式 · ${esc(slow.id)} 近期通过耗时</summary>
      ${bars(history.map(({r,step}) => ({ ...r, elapsedMs: step.ms })))}
      <small>单位：秒 · 同模式、同名步骤，含排队；输入、缓存和并发情况可能不同。</small></details>`}`;
}
function displayChecks(filter = 'all') {
  const list = receipts.filter(r => filter === 'all' || (filter === 'failed' ? r.passed === false : filter === r.kind));
  const filters = { all: '全部', verify: '验证', playtest: '实机交互', release: '发行', failed: '只看失败' };
  $('#checks').innerHTML = `<div class="row"><h2>验收记录 <i>${list.length}</i></h2><div class="tabs">
    ${Object.entries(filters).map(([k,v]) => `<button data-filter="${k}" aria-pressed="${k === filter}">${v}</button>`).join('')}</div></div>
    ${timings(list)}
    <div class="records">${list.map(runDetails).join('') || empty(filter === 'all' ? '暂无报告。实际执行 verify 后再生成，--plan 不会留下验收记录。' : '此筛选条件下没有记录')}</div>`;
  all('[data-filter]').forEach(b => b.onclick = () => displayChecks(b.dataset.filter));
}
function bars(sample) {
  const values = sample.map(r => r.elapsedMs).sort((a, b) => a - b);
  const half = (values.length - 1) / 2;
  const median = (values[Math.ceil(half)] + values[Math.floor(half)]) / 2;
  return `<div class="chart-header"><span>近期耗时 · ${sample.length} 轮</span><b>中位 ${duration(median)}</b></div>
    <div class="chart" aria-label="耗时（秒），按报告时间从左至右">
    ${sample.map(r => `<a target="_blank" rel="noreferrer" href="${href(r.file)}" title="${time(r.timestamp)} · ${duration(r.elapsedMs)} · ${short(r.engine || r.commit)}" style="--h:${n(Math.max(1, r.elapsedMs / Math.max(1, values.at(-1)) * 100))}%">
      <span>${n(r.elapsedMs / 1000, r.elapsedMs < 10000 ? 1 : 0)}</span></a>`).join('')}</div>
    <div class="legend"><span>${time(sample[0].timestamp)}</span><span>${time(sample.at(-1).timestamp)}</span></div>`;
}
function trend() {
  const sample = fixed.filter(r => r.full && r.everyTick === false && r.passed && r.reused === 0 && r.elapsedMs !== null).slice(0, 12).reverse();
  if (!sample.length) return empty('暂无全套实跑记录');
  return bars(sample) + '<small>单位：秒 · 仅全套检查点通过且无复用；含不同版本及构建成本，不能视为引擎提速。</small>';
}
function simulation() {
  const r = fixed[0];
  const id = r?.slowest?.id;
  const timing = typeof id === 'string' && /^[a-z0-9][a-z0-9_-]*$/i.test(id) ? 'pnpm sim:timing --case ' + id : 'pnpm sim:timing';
  return `<div class="columns" id="sim">
    <section><div class="row"><h2>冻结规则回放</h2>${r ? link(r.file,'最近报告') : ''}</div>
    ${r ? `<p>${time(r.timestamp)} · ${r.full ? '全套' : '选例或基准变更'} · ${r.everyTick == null ? '密度未知' : r.everyTick ? '逐 tick' : '检查点'} · 引擎 ${short(r.engine)}</p>
      <div class="chips">${note(result(r.passed) + ' ' + r.matched + '/' + r.total, r.passed ? '' : 'failed')}
        ${note('新比对 ' + n(r.hashChecks))}${note('复用 ' + n(r.reused))}${note(duration(r.elapsedMs))}</div>
      ${r.failures.length ? `<p class="warning">失败　${esc(r.failures.join(' · '))}</p>` : ''}
      ${r.slowest ? `<p>最长用例　${esc(r.slowest.id)}　${duration(r.slowest.ms)}</p>` : ''}
      <div class="meta">只读查看最近成功实跑分段　${button(timing)}</div>
      ${r.buildMs != null ? `<p>排队 ${duration(r.queueMs)} · 构建 ${duration(r.buildMs)} · 回放 ${duration(r.replayMs)}</p>` : ''}
      ${trend()}
      <details class="details"><summary>最近 ${fixed.length} 份回放记录</summary>
        ${fixed.map(v => `<p>${link(v.file,time(v.timestamp))} · ${v.full ? '全套' : '其他'} · ${v.everyTick == null ? '密度未知' : v.everyTick ? '逐 tick' : '检查点'} · ${v.matched}/${v.total} · 复用 ${n(v.reused)} · ${duration(v.elapsedMs)}　${short(v.engine)}</p>`).join('')}
      </details>` : empty('尚无本地回放结果')}
    </section>
    <aside><section><h2>演武台</h2>${lab ? `<p>${time(lab.timestamp)} · ${esc(lab.mode)} · ${n(lab.count)} 局</p>
      <div class="chips">${note('模拟 ' + duration(lab.simMs))}${note('拒单 ' + n(lab.rejected))}</div>
      <p>${lab.verified ? '已回放' : '未确认回放'} · ${lab.repeated ? '已复跑 AI' : '未确认复跑 AI'} · ${n(lab.ticks)} tick</p>
      <small>引擎 ${short(lab.engine)} · 短局不作平衡结论。</small>${link(lab.file,'演武台记录')}` : empty('尚无演武台记录')}</section>
    <section><h2>竞技场</h2>${arena ? `<p>${time(arena.timestamp)} · ${n(arena.count)} 局 · 复验 ${n(arena.replayed)} 局</p>
      <p>胜负已定 ${n(arena.wins)} · 平局 ${n(arena.draws)} · 超时 ${n(arena.timeouts)}</p>${link(arena.file,'对局汇总')}` : empty('可用 --arena 指定已有联赛目录')}</section></aside></div>`;
}
$('#app').innerHTML = header() + '<section id="checks"></section>' + simulation() +
  '<footer>代号：帝国　/　离线快照 · 本机时间　·　重新载入页面不会重新采集数据</footer></div>';
displayQA();
displayChecks();
all('[data-select]').forEach(b => b.onclick = () => displayChecks(b.dataset.select));
$('#zoom button').onclick = () => $('#zoom').close();
$('#zoom').onclick = e => { if (e.target === $('#zoom')) $('#zoom').close(); };
let timer;
$('#app').addEventListener('click', async event => {
  const b = event.target.closest('[data-copy]');
  if (!b) return;
  const value = b.dataset.copy;
  try { await navigator.clipboard.writeText(value); }
  catch { window.prompt('复制下面的命令', value); return; }
  clearTimeout(timer);
  $('#toast').textContent = '已复制：' + value;
  $('#toast').hidden = false;
  timer = setTimeout(() => { $('#toast').hidden = true; }, 2200);
});
})();
