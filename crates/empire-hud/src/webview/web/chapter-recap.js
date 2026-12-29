import { timeAt } from './race-reading.js';
import { engraving } from './engraving.js';

// Escort time accumulates. Watch time resets at a lost post. Use the host's
// record of the active chapter, not the (bounded and filtered) highlights list.
export function chapterRecap(state) {
  const { trial: t, watch: w, outcome } = state;
  if (!t || !outcome) return null;
  const rows = [], clock = ticks => timeAt(ticks, state);
  if (t.changed) rows.push(['进入下篇', clock(t.changed)]);
  const full = w && !w.partial;
  if (full && (w.best || w.stops)) {
    rows.push([t.needsRoute ? '最长连续护商' : '最长连续驻守', clock(w.best)]);
    if (w.stops) {
      rows.push([t.needsRoute ? '中断满 1 秒' : '失守归零', w.stops + ' 次']);
      rows.push([t.needsRoute ? '恢复护商' : '重回旗位', w.recoveries + ' 次']);
    }
    if (w.idle > 0) rows.push(['中断合计', clock(w.idle) === '00:00' ? '<1 秒' : clock(w.idle)]);
  } else if (t.held > 0) {
    rows.push([t.needsRoute ? '累计护商' : '当前驻守', clock(t.held)]);
  }
  if (rows.length < 5 && t.deadline > outcome.tick) rows.push(['余时', timeAt(t.deadline - outcome.tick, state, true)]);
  if (!t.changed && t.stations?.length) {
    const required = t.stations.filter(s => !s.optional);
    rows.push(['目标驻守', required.filter(s => s.stationed).length + ' / ' + required.length]);
  }
  let hint = '';
  if (t.alternative && t.changed) {
    const [bridge, road] = t.alternative;
    hint = t.path === 'road' ? `先夺桥，护商只需 ${bridge} 秒。`
      : `绕开桥头发车，需护商 ${road} 秒。`;
  } else if (outcome.result !== 'victory') {
    hint = t.instruction;
  }
  return { rows, hint, phase: t.changed ? '下篇' : '上篇' };
}

export function chapterPanel(stats, ledger, writeTotals, putHtml, onLayout) {
  const nav = document.createElement('div');
  nav.className = 'chapter-note';
  nav.hidden = true;
  const text = document.createElement('span'), flip = document.createElement('button');
  flip.type = 'button';
  nav.append(text, flip);
  stats.append(nav);
  let current, general = false, key = '';
  function paint() {
    const data = chapterRecap(current);
    nav.hidden = !data;
    if (!data) general = false;
    flip.hidden = !current.summary;
    const label = general ? '本章战绩' : '常规统计';
    flip.setAttribute('aria-label', label);
    flip.dataset.ink = label;
    flip.innerHTML = engraving('controls', general ? 'techTab' : 'scroll');
    if (data) text.textContent = data.hint || '';
    ledger.classList.toggle('chapter-scores', Boolean(data && !general));
    if (general || !data) {
      writeTotals(current.summary);
      return;
    }
    // Keep the shared markup cache in step across repeated flips.
    putHtml(ledger, '');
    ledger.replaceChildren();
    for (const [name, value] of data.rows) {
      const line = document.createElement('div');
      const dt = document.createElement('dt'), dd = document.createElement('dd');
      dt.textContent = name;
      dd.textContent = value;
      line.append(dt, dd);
      ledger.append(line);
    }
    ledger.setAttribute('aria-label', data.phase + '战绩');
  }
  flip.addEventListener('click', () => {
    general = !general;
    paint();
    onLayout();
  });
  return next => {
    current = next;
    const token = [next.outcome.tick, next.trial?.id, next.trial?.path, next.trial?.held,
      next.watch?.best, next.watch?.idle, next.watch?.stops, next.watch?.recoveries, next.watch?.partial, Boolean(next.summary)].join(':');
    if (token === key && next.trial) return;
    if (token !== key) general = false;
    key = token;
    paint();
  };
}
