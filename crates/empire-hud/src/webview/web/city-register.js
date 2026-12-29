// A fold-out only when there is something concrete to inspect. Keep navigation
// separate from orders: a camera link cannot hire, demolish or dispatch a cart.
import { district, homeBenefits, movement } from './city-streets.js';
import { ticksPerSecond } from './race-reading.js';
import { camera, postFor, recoveryTracker, reopeningTracker } from './city-facts.js';
import { medal } from './field-icons.js';

export function createRegister(guide, { hudIcon, esc, put, putHtml, send }) {
  const panel = document.createElement('details');
  panel.className = 'city-register';
  panel.name = 'city-disclosure';
  panel.hidden = true;
  panel.innerHTML = '<summary data-ink="居民名册 · 点击条目定位">' + hudIcon('home') + '<span></span></summary><section></section>';
  guide.append(panel);
  const heading = panel.firstElementChild, body = panel.lastElementChild;
  const track = recoveryTracker(), reopen = reopeningTracker();
  let back = [];
  let state, recovering = [], oldMarkets, market, resident, move, benefits;
  let openedAt = new Map(), targets = new Map();

  panel.addEventListener('toggle', () => { if (panel.open && !panel.hidden) draw(); });
  body.addEventListener('click', e => {
    if (panel.hidden || !panel.open) return;
    const jump = targets.get(e.target.closest('button')?.dataset.street);
    if (jump) send({ type: 'jump', x: jump[0], y: jump[1] });
  });

  function link(name, id, point, label = '', art = 'work', detail = '') {
    const key = String(id);
    targets.set(key, point);
    const desc = ['定位' + name, label, detail].filter(Boolean).join(' · ');
    return `<button type="button" data-street="${esc(key)}" aria-label="${esc(desc)}" data-ink="${esc(desc)}">${medal(art)}<span>${esc(name)}</span>${label ? '<em>' + esc(label) + '</em>' : ''}</button>`;
  }
  function stop(name, site, label, detail) {
    const art = state.settlement.destination?.[0] === site[0] ? 'market'
      : postFor(state, site[0]) ? 'work' : 'homes';
    return link(name, site[0], camera(site.slice(1)), label, art, detail);
  }

  function draw() {
    targets.clear();
    const board = state.settlement;
    const lines = [];
    if (recovering.length) {
      const reasons = new Set();
      for (const task of recovering) {
        if (task.key && !reasons.has(task.key)) {
          lines.push('<p class="city-reason">' + esc(task.text) + '</p>');
          reasons.add(task.key);
        }
        const post = task.key === 'shelter' && postFor(state, task.id);
        lines.push(post?.crew?.sheltered
          ? link(post.name, task.id, task.point, post.crew.sheltered + ' 人避难', 'ruin', task.text)
          : link(task.title, task.id, task.point, task.label, 'hammer', task.text));
        if (!task.key) lines.push('<p>' + esc(task.text) + '</p>');
      }
    }
    if (back.length) {
      lines.push('<h4>工场复工</h4>');
      for (const job of back) {
        const status = job.crew?.hauling ? '运货' : '复工';
        lines.push(link(job.name, job.id, camera(job.at), status + ' · ' + job.assigned + '/' + job.slots));
      }
    }
    if (move) {
      if (recovering.length || back.length) lines.push('<h4>' + esc(move.title) + '</h4>');
      lines.push('<div>' + move.links.map(([name, site]) => stop(name, site, '', move.text)).join('') + '</div>');
    }
    if (resident) {
      const post = resident.job && postFor(state, resident.job[0]);
      const links = [];
      if (resident.home) links.push(stop(district(board, resident.home) + '住处', resident.home));
      if (post) links.push(stop(post.name, resident.job));
      if (links.length) lines.push('<div>' + links.join('') + '</div>');
    }
    if (market) {
      const tick = openedAt.get(market[0]);
      const seconds = Math.floor(tick / ticksPerSecond(state));
      const when = tick == null ? '' : ' · ' + Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0') + ' 开市';
      if (when || recovering.length || back.length || move) lines.push('<h4>' + esc((district(board, market) || '市街') + when) + '</h4>');
      if (benefits.length) {
        benefits.forEach((r, i) => lines.push(stop('住户 ' + (i + 1), r.site, r.summary, '回款推进计时，不直接发钱')));
      } else lines.push('<p>暂无沿街回款 · 现货不计</p>');
      const station = board.destination;
      if (station) lines.push(stop('定位商驿', station, '选商车，右键商驿'));
      else lines.push('<p>先派兵侦察商驿</p>');
    }
    putHtml(body, lines.join(''));
  }

  return {
    get pending() { return recovering; },
    dismiss() {
      if (panel.hidden || !panel.open) return false;
      const focus = panel.contains(document.activeElement);
      panel.open = false;
      if (focus) heading.focus({ preventScroll: true });
      return true;
    },
    render(next, reset) {
      const consecutive = state && next.tick >= state.tick && next.tick - state.tick <= 2 * ticksPerSecond(next);
      state = next;
      recovering = track(state, reset);
      back = reopen(state, reset);
      const board = state.settlement;
      if (reset || !board || guide.hidden) {
        panel.open = false;
        oldMarkets = undefined;
        openedAt.clear();
      }
      if (!board || guide.hidden) {
        panel.hidden = true;
        return;
      }
      // Don't label a market already standing on load with a fabricated date.
      const ids = new Set(board.markets.map(m => m[0]));
      if (oldMarkets) {
        if (consecutive) for (const id of ids) if (!oldMarkets.has(id)) openedAt.set(id, state.tick);
        for (const id of oldMarkets) if (!ids.has(id)) openedAt.delete(id);
      }
      oldMarkets = ids;
      const item = state.selection.length === 1 && state.selection[0];
      const own = item?.ownerId === state.playerId;
      resident = own && item.residentState && board.person;
      market = own && board.markets.find(m => m[0] === item.entityId);
      benefits = market ? homeBenefits(state, market[0]) : [];
      move = movement(board);
      const first = recovering[0];
      const issue = first && (first.key === 'shelter' ? postFor(state, first.id).name + '有人避难' : first.title);
      const recovery = issue ? issue + (recovering.length > 1 ? '，另 ' + (recovering.length - 1) + ' 处' : '') : '';
      const restored = back.length === 1 && !issue ? back[0].name + '已复工' : back.length + ' 处复工';
      const caption = [recovery, back.length && restored].filter(Boolean).join(' · ') ||
        (move ? move.title : market ? (district(board, market) || '市场') + (benefits.length ? ' · 沿街明细' : ' · 商路')
        : resident?.home || resident?.job ? '居民名册' : '');
      panel.toggleAttribute('hidden', !caption);
      if (!caption) { panel.open = false; return; }
      put(heading.lastElementChild, caption);
      if (panel.open) draw();
    },
  };
}
