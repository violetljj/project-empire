import { ticksPerSecond, timeAt } from './race-reading.js';
import { engraving } from './engraving.js';
import { sandglass, stationMark } from './ford-art.js';

// One objective, one current action. The previous order remains in
// the heading's title; the timer, stance and map links never swap positions.
function prompt(t, active, contact, stance, route) {
  if (active) return t.needsRoute ? '护商累计' : t.roadChoice ? '连续守桥' : '连续驻守';
  if (t.needsRoute) {
    const post = t.stations.find(s => !s.optional && !s.stationed);
    if (post) return t.held ? post.name + '缺守，护商暂停' : '派兵驻守' + post.name;
    if (route === 'stopped') return t.held ? '商车停运，护商暂停' : '商车停运';
    if (route === 'waiting') return '商车等候通行';
    if (route === 'first') return '粮车在途';
    if (t.held) return '商路中断，护商暂停';
    return t.market?.name ? '商车右击' + t.market.name : '等待通商';
  }
  if (contact) return stance ? '桥头接战' : '选中桥头部队';
  if (t.braced) return `争旗中 · ${t.braced} 人坚守`;
  if (t.changed && t.stations.length > 1) {
    const post = t.stations.find(s => !s.optional && !s.stationed);
    if (post) return `${post.name}缺守，派兵回防`;
  }
  if (t.roadChoice) return '守桥开近路';
  return t.instruction;
}

export function createSortie({ send, put, onLayout }) {
  const root = document.getElementById('sortie');
  const toggle = root.querySelector('button'), body = document.getElementById('sortie-body');
  const title = toggle.querySelector('strong'), clock = toggle.querySelector('time');
  const meter = body.querySelector('progress'), cue = body.querySelector('.sortie-call');
  const stops = root.querySelector('nav'), branch = body.querySelector('small');
  const count = body.querySelector('.sortie-count'), order = document.getElementById('trial-hold');
  const key = order.querySelector('kbd');
  clock.insertAdjacentHTML('beforebegin', sandglass);
  order.insertAdjacentHTML('afterbegin', engraving('controls', 'guard'));
  order.title = '让选中的部队原地交战';
  order.addEventListener('click', () => {
    if (!root.hidden && !body.hidden && !order.hidden) send({ type:'action', actionId:'trial/hold' });
  });
  let serial, sites = [], fingerprint;
  function fold(compact) {
    body.hidden = compact;
    toggle.setAttribute('aria-expanded', String(!compact));
    onLayout();
  }
  toggle.addEventListener('click', () => fold(!body.hidden));
  stops.addEventListener('click', event => {
    const button = event.target.closest('[data-site]');
    const marker = button && sites[Number(button.dataset.site)];
    if (marker) send({ type: 'jump', x: marker.x + .5, y: marker.y + .5 });
  });
  function stations(t, active) {
    const anchors = [...t.stations, ...(t.market ? [t.market] : [])];
    const road = t.needsRoute && t.market && anchors.length === 3;
    const hash = [!!road, ...anchors.map(m => [m.name, m.x, m.y, m.stationed == null].join('/'))].join('|');
    if (fingerprint !== hash) {
      fingerprint = hash;
      root.classList.toggle('one-post', anchors.length === 1);
      root.classList.toggle('caravan', !!road);
      // The cart connects the two garrisons. Preserve host indexes even
      // when the market is drawn between them, including keyboard order.
      const links = road ? [0, 2, 1] : anchors.map((_, i) => i);
      stops.replaceChildren(...links.map(i => {
        const m = anchors[i], b = document.createElement('button');
        b.dataset.site = i;
        b.type = 'button';
        if (m.stationed == null) {
          b.innerHTML = road ? engraving('units', 'trade_cart') : engraving('buildings', 'market');
        } else b.innerHTML = stationMark();
        const label = document.createElement('span');
        label.textContent = m.stationed == null && anchors.length === 4 && m.name.endsWith('市场') ? '市场' : m.name;
        b.append(label);
        return b;
      }));
      onLayout();
    }
    sites = anchors;
    for (const b of stops.children) {
      const m = sites[Number(b.dataset.site)];
      const status = m.stationed == null ? road && active ? '商路通行' : '交易地点'
        : m.stationed ? '已有守军' : '尚未守住';
      const label = `定位${m.name} · ${status}`;
      if (b.title === label) continue;
      b.dataset.state = m.stationed == null ? 'market' : m.stationed ? 'manned' : 'vacant';
      b.title = label;
      b.setAttribute('aria-label', label);
    }
  }
  return (state, reset) => {
    const t = state.trial;
    const show = !!t && !state.outcome && !state.observing && !state.defeated;
    // The fronts observer reflows the capture strips when this flips.
    // Setting .hidden on every tick notifies it even when nothing changed.
    root.toggleAttribute('hidden', !show);
    if (!show) { serial = undefined; return; }
    const turn = t.id + '/' + t.chapter + '/' + t.path;
    if (reset || turn !== serial) {
      serial = turn;
      fold(false);
      put(title, t.title);
      toggle.title = `${t.chapter} · ${t.changed ? '下篇' : '上篇'}\n${t.instruction}`;
      toggle.setAttribute('aria-label', `${t.title}，${toggle.title}`);
      branch.hidden = !t.alternative || !!t.changed;
      if (!branch.hidden) {
        const [short, long] = t.alternative;
        put(branch, `夺桥后护商 ${short} 秒　绕行 ${long} 秒`);
      }
    }
    const left = Math.max(0, t.deadline - state.tick), rate = ticksPerSecond(state);
    const failed = t.stations.some(s => !s.optional && !s.stationed);
    const active = !failed && (!t.needsRoute || t.protected);
    const contact = t.holdCue && failed && !t.needsRoute && !t.changed;
    const stance = contact && state.trialHold && state.actions?.find(a => a.id === 'stance/stand_ground' && a.enabled);
    if (order.hidden === !!stance) {
      order.hidden = !stance;
      onLayout();
    }
    if (stance) {
      key.hidden = !stance.hotkey;
      put(key, stance.hotkey || '');
    }
    root.classList.toggle('last-minute', left <= 60 * rate);
    root.classList.toggle('earning', active);
    root.classList.toggle('contact', !!contact);
    put(clock, timeAt(left, state, true));
    meter.max = t.target;
    meter.value = t.held;
    root.classList.toggle('interrupted', t.needsRoute && !active && t.held > 0);
    put(cue, prompt(t, active, contact, stance, state.raceReading?.routeState));
    put(count.firstElementChild, String(Math.floor(t.held / rate)));
    put(count.lastElementChild, ` / ${Math.ceil(t.target / rate)} 秒`);
    stations(t, active);
  };
}
