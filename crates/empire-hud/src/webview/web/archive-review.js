// A film replays the external orders against the original seat's saved fog
// and controllers. Never project an enemy's orders or a free-camera omniscient view.
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';

const stamps = {
  chapter: 'book', home: 'homes', age: 'crown', attack: 'army', defended: 'castle', loss: 'ruin',
  interrupted: 'market', trade: 'market', enemyTrade: 'market', cart: 'market',
  accord: 'peace', deed: 'scroll', escortPaused: 'banner', escortResumed: 'army',
  lost: 'banner', gained: 'banner', lead: 'banner', receded: 'banner', enemyLead: 'banner',
};

export function transportTitle(meta, position) {
  if (meta.invalidFilm) return '校验失败';
  if (!meta.review) return '复盘练习';
  if (position?.outcome?.result === 'victory') return '回看结束 · 胜利';
  if (position?.outcome?.result === 'defeat') return '回看结束 · 败北';
  return position?.tick >= meta.recent?.endTick ? '回看结束' : '只读回看';
}

export function createFilm({ root, esc, send, onLayout, time, rate }) {
  const panel = document.createElement('section');
  panel.className = 'archive-film';
  panel.hidden = true;
  root.querySelector('.archive-list').before(panel);

  const transport = document.createElement('div');
  transport.className = 'film-transport hit';
  transport.setAttribute('role', 'group');
  transport.setAttribute('aria-label', '回看与练习控制');
  transport.hidden = true;
  transport.innerHTML = '<strong></strong>' +
    '<button type="button" data-film="play"></button>' +
    '<button type="button" data-film="branch" aria-label="从这里练习" data-ink="从这里练习">' + engraving('controls', 'techTab') + '</button>' +
    '<button type="button" data-film="undo">返回原局</button>';
  root.after(transport);

  let meta = {}, info, waiting = false, position, focus, opening = false, generation;
  const act = (action, fields = {}) => send({ type: 'review', action, ...fields });
  const query = selector => panel.querySelector(selector);
  const bar = name => transport.querySelector('[data-film="' + name + '"]');
  let returnTimer;
  function resetReturn() {
    clearTimeout(returnTimer);
    returnTimer = null;
    bar('undo').textContent = '返回原局';
  }
  window.addEventListener('blur', () => {
    if (returnTimer) { resetReturn(); onLayout(); }
  });
  transport.addEventListener('keydown', event => {
    if (event.repeat && ['Enter', ' '].includes(event.key)) event.preventDefault();
  });
  const asked = () => waiting || !!meta.loading;
  function note(reason) {
    panel.innerHTML = '<p class="archive-film-empty" role="status">' + esc(reason) + '</p>';
    onLayout();
  }
  function clamp(tick) {
    return Math.max(info.startTick, Math.min(info.endTick, tick));
  }
  function seek(tick, practice, at) {
    if (asked() || !info) return;
    waiting = true;
    focus = at;
    opening = false;
    act('seek', { tick: clamp(tick), id: info.id, practice });
    pending();
  }
  function pending() {
    panel.setAttribute('aria-busy', String(asked()));
    for (const el of panel.querySelectorAll('button, input')) el.disabled = asked();
    query('input')?.oninput?.();
    const progress = query('[data-film-progress]');
    if (progress) progress.textContent = asked() ? '正在校验并定位…' : '';
  }
  function draw() {
    const moments = info.moments.filter(row => row.tick >= info.startTick && row.tick < info.endTick);
    const broken = moments.find(row => row.kind === 'interrupted');
    const escort = moments.find(row => row.kind === 'escortPaused');
    const lost = moments.findLast(row => row.kind === 'lost');
    const quick = [broken, lost, escort].filter(Boolean);
    const rows = [...quick, ...moments.filter(row => !quick.includes(row))];
    const control = (action, label, event) => {
      const mark = action === 'view' ? 'vision' : 'techTab';
      const title = event ? `${label}：${esc(event.title)}` : label;
      return `<button type="button" data-clip="${action}" aria-label="${title}" data-ink="${label}">${engraving('controls', mark)}</button>`;
    };
    const span = Math.max(1, info.endTick - info.startTick);
    const cues = quick.map(e => `<i style="left:${(e.tick - info.startTick) * 100 / span}%"></i>`).join('');
    const duration = (info.startTick > 0 ? '续局片段 · ' : '') + time(info.startTick) + ' — ' + time(info.endTick);
    panel.innerHTML = '<div class="film-intro"><bdi>' + esc(info.mapName) + '</bdi><span>' + duration +
      ' · 第 ' + (info.viewer + 1) + ' 席视野 · ' + esc(info.version) + '</span></div>' +
      '<div class="film-scrub"><output></output><div class="film-axis"><input aria-label="选择录像时刻" type="range" min="' + info.startTick +
      '" max="' + info.endTick + '" value="' + info.startTick + '" step="1"><div aria-hidden="true">' + cues + '</div></div>' +
      control('view', '定位') + control('practice', '另开练习') + '</div>' +
      '<div class="film-title">关键时刻<span data-film-progress role="status"></span>' +
      (rows.length ? '<span>看现场</span><span>事前练习</span>' : '') + '</div>' +
      '<ol class="film-steps">' + rows.map((row, index) => {
        const pin = row === broken ? '首次断商' : row === lost ? '末次丢旗' : row === escort ? '首次中断' : '';
        const art = medal(Object.hasOwn(stamps, row.kind) ? stamps[row.kind] : 'scroll');
        return '<li data-event="' + index + '"><time>' + time(row.tick) + '</time>' + art +
          '<div>' + (pin ? '<b>' + pin + '</b>' : '') + '<span>' + esc(row.title) + '</span></div>' +
          control('view', '看现场', row) + control('practice', '事前练习', row) + '</li>';
      }).join('') + '</ol>' + (!rows.length ? '<p class="film-empty">暂无关键事件</p>' : '') +
      '<p class="film-hint">回看保留原局。事前练习最多提前 5 秒开始，进度另存。</p>';
    const slider = query('input');
    function selected() {
      const tick = +slider.value;
      query('output').textContent = time(tick);
      slider.style.setProperty('--read', (tick - info.startTick) / span);
      slider.setAttribute('aria-valuetext', time(tick));
      query('.film-scrub [data-clip="practice"]').disabled = asked() || tick >= info.endTick;
    }
    slider.oninput = selected;
    selected();
    panel.onclick = e => {
      if (e.detail > 1) return;
      const clip = e.target.closest('[data-clip]');
      if (!clip || clip.disabled) return;
      const practice = clip.dataset.clip === 'practice';
      const row = rows[+clip.closest('[data-event]')?.dataset.event];
      // Journal tick denotes the step producing the event. Show the
      // resulting boundary, not the simulation frame just before it.
      const target = row ? row.tick + (practice ? -5 * rate() : 1) : +slider.value;
      seek(target, practice, row?.at);
    };
    onLayout();
  }
  function refresh() {
    const active = meta.review || meta.practice;
    const readOnly = !!meta.review;
    const modeChanged = document.body.classList.contains('archive-read-only') !== readOnly;
    if (modeChanged) {
      document.body.classList.toggle('archive-read-only', readOnly);
      // Preserve the readable job progress, not its one-click cancellation.
      const queue = document.getElementById('sel-queue');
      if (queue) queue.inert = readOnly;
    }
    const changed = modeChanged || transport.hidden === !!active;
    transport.hidden = !active;
    if (!active) {
      if (changed) onLayout();
      return;
    }
    const label = transportTitle(meta, position);
    const finished = !!(meta.invalidFilm || position?.outcome || (meta.review && position?.tick >= meta.recent?.endTick));
    const control = position?.paused ? (meta.practice ? '继续' : '播放') : '暂停';
    const heading = transport.querySelector('strong'), play = bar('play');
    const resized = changed || heading.textContent !== label || play.dataset.ink !== control
      || play.hidden !== finished || bar('branch').hidden !== (!meta.review || finished) || bar('undo').hidden === !!meta.canUndo;
    if (!resized) return;
    heading.textContent = label;
    transport.toggleAttribute('data-failure', !!meta.invalidFilm);
    play.hidden = finished;
    play.dataset.ink = control;
    play.setAttribute('aria-label', control);
    play.innerHTML = engraving('controls', position?.paused ? 'resume' : 'pause');
    bar('branch').hidden = !meta.review || finished;
    bar('undo').hidden = !meta.canUndo;
    onLayout();
  }
  transport.addEventListener('click', event => {
    if (event.detail > 1 || meta.loading) return;
    const action = event.target.closest('[data-film]')?.dataset.film;
    if (action === 'play') send({ type: 'action', actionId: 'match/pause' });
    else if (action === 'undo' && meta.practice && !returnTimer) {
      bar('undo').textContent = '确认放弃未存练习？';
      onLayout();
      returnTimer = setTimeout(() => { resetReturn(); onLayout(); }, 5000);
    } else if (action === 'branch' || action === 'undo') {
      resetReturn();
      act(action);
    }
  });

  return {
    open() {
      panel.hidden = false;
      info = null;
      waiting = opening = true;
      note('正在核对最近一战…');
      act('list');
    },
    hide() {
      if (!panel.hidden && waiting) act('cancel');
      panel.hidden = true;
      waiting = opening = false;
      focus = null;
    },
    update(next) { position = next; refresh(); },
    receive(message) {
      let displayed;
      if (message.type === 'archive_loaded') {
        resetReturn();
        generation = message.loadGeneration;
        meta = { ...meta, review: message.review, practice: message.practice };
        const at = focus;
        focus = null;
        waiting = opening = false;
        if (at) requestAnimationFrame(() => requestAnimationFrame(() => {
          if (generation !== message.loadGeneration) return;
          send({ type: 'jump', x: at[0] / 1000, y: at[1] / 1000 });
        }));
      } else {
        meta = message.state;
        if (!panel.hidden && !opening && waiting && meta.loading && Number.isInteger(meta.seekPercent)) {
          query('[data-film-progress]').textContent = '定位 ' + meta.seekPercent + '% · Esc 取消';
        }
        if (!panel.hidden && waiting && !meta.loading) {
          waiting = false;
          if (meta.issue) {
            displayed = meta.issue;
            focus = null;
            if (opening || !info) note(meta.issue);
            else {
              pending();
              query('[data-film-progress]').textContent = meta.issue;
            }
          } else if (opening && meta.recent) {
            info = meta.recent;
            draw();
          }
          opening = false;
        }
      }
      refresh();
      return displayed;
    },
  };
}
