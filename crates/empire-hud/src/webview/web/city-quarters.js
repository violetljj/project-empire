// The register follows a seat, never the camera. Only the simulation
// assigns homes, starts clocks and records the ruin or recovery of a site.
import { camera, postFor } from './city-facts.js';
import { district } from './city-streets.js';
import { timeAt } from './race-reading.js';
import { medal } from './field-icons.js';

const names = { craft: '工坊', trade: '商街', muster: '军坊', ruin: '战损', renew: '复兴' };
const icons = { craft: 'work', trade: 'market', muster: 'army', ruin: 'ruin', renew: 'hammer', home: 'homes' };
const benefit = { craft: '生产提速 25%，运送不加速', trade: '跨区回款 +25%', muster: '训练提速 25%' };
const start = {
  craft: '让工人开工，设为「优先」可先争取附近住宅。',
  trade: '派商车跨区跑商，近 90 秒内有回款才吸引住户。',
  muster: '持续招兵可吸引住户。队列空了，训练加成也会暂停。',
};
const route = {
  craft: '工场改为普通，住户可转去经商或募兵。',
  trade: '要转回生产，可把附近工场设为「优先」。',
  muster: '附近市场收到跨区货款，住户会优先转去经商。',
};

export function siteStatus(site) {
  if (site.active) return benefit[site.kind];
  if (site.reason === 'war') return '战损停用';
  if (site.reason === 'idle') return { craft: '未开工', trade: '待跨区回款', muster: '未训兵' }[site.kind];
  if (site.reason === 'homes') return '还差 ' + (2 - site.homes.length) + ' 户';
  return '再过 ' + (30 - site.ready) + ' 秒成坊';
}

export function quarterFocus(state) {
  const board = state.settlement;
  const item = state.selection?.length === 1 && state.selection[0];
  if (!item || item.ownerId !== state.playerId || !board?.quarters) return;
  // A military dormitory can be both a training post and a home.
  // Inspect its own queue before another site it happens to support.
  const { sites } = board.quarters;
  const own = sites.find(s => s.id === item.entityId);
  const home = !own && board.homes.find(h => h[0] === item.entityId);
  const site = own ?? sites.find(s => s.homes.includes(item.entityId));
  if (!site && !home) return;
  if (!site) return {
    home, headline: '本宅未入坊',
    tip: !item.residents ? '等住户迁入，再看 7 格内有没有产业需要人手。'
      : '确认居民没有全部避难或应征。7 格内的产业每处只接两户。',
  };
  const title = (home ? '本宅支持' : '') + names[site.kind];
  const headline = title + ' · ' + (site.active ? '已成坊' : siteStatus(site));
  let tip = start[site.kind];
  if (site.reason === 'war') tip = '战后先复兴旧址，查看「战后」定位受损街区。';
  else if (site.reason === 'homes') tip = '在 7 格内安置住户。' + routeTo(site.kind);
  else if (site.active || site.reason === 'forming') {
    const when = site.active && site.since != null ? timeAt(site.since, state) + ' 成坊。' : '';
    tip = when + (site.active ? '' : '成坊后' + benefit[site.kind] + '。') + route[site.kind];
  }
  return { site, home, headline, tip };
}

function routeTo(kind) {
  return kind === 'craft' ? '把工场设为「优先」，比市场、军营更早得到支持。'
    : kind === 'trade' ? '把附近「优先」工场调回普通，给市场让出住户。'
    : '军营排在优先工场和有跨区回款的市场之后。';
}

function place(board, at) {
  return district(board, [0, ...at]) || camera(at).map(Math.floor).join('，');
}

export function quarterRows(state, page, focus) {
  const board = state.settlement, { sites, scars, history } = board.quarters;
  if (page === 'history') return history.map(({ at, tick, kind }, i) => ({
    key: 'event-' + i + '-' + tick, at, kind,
    name: place(board, at) + ' · ' + names[kind] + (kind === 'ruin' || kind === 'renew' ? '' : '兴起'),
    note: timeAt(tick, state),
  })).reverse();
  if (page === 'scars') return scars.map(({ at, losses, tick, remaining, recovered }) => ({
    key: 'scar-' + at + '-' + (remaining ? 'ruin' : 'renew'), at, kind: remaining ? 'ruin' : 'renew',
    name: place(board, at) + ' · 损失 ' + losses + ' 栋',
    note: remaining ? '还差 ' + remaining + ' 点' : timeAt(recovered, state) + ' 复兴',
    title: '最近战损 ' + timeAt(tick, state), progress: 1 - remaining / 90,
  })).sort((a, b) => Number(a.kind === 'renew') - Number(b.kind === 'renew'));
  const rows = [];
  const add = site => {
    const { id, at, kind, homes, ready, active, since } = site;
    const name = postFor(state, id)?.name || names[kind];
    rows.push({
      key: 'site-' + id, id, at, kind, active, picked: site === focus?.site, reason: site.reason,
      value: active ? '+25%' : site.reason === 'forming' ? (30 - ready) + ' 秒'
        : site.reason === 'homes' ? homes.length + '/2' : null,
      name: place(board, at) + ' · ' + name,
      note: active ? (kind === 'craft' ? '生产提速 25%' : benefit[kind]) : siteStatus(site),
      progress: ready / 30, title: names[kind] + ' · ' + homes.length + ' 户支持 · ' +
        (active && since != null ? timeAt(since, state) + ' 成坊' : '进度 ' + ready + '/30 秒') +
        '。' + (active ? route[kind] : site.reason === 'war' ? '先复兴附近旧址。' : start[kind]),
    });
  };
  if (focus?.site) {
    add(focus.site);
    for (const [i, id] of focus.site.homes.entries()) {
      const h = board.homes.find(h => h[0] === id);
      if (h) rows.push({
        key: 'house-' + id, kind: 'home', at: h.slice(1),
        name: district(board, h) + '住宅 · ' + (i + 1), note: id === focus.home?.[0] ? '本宅支持中' : '支持中',
      });
    }
  }
  for (const site of sites) if (site !== focus?.site) add(site);
  // Number duplicate workshops in the host's fixed order, not the order
  // after moving the inspected one to the top of the folio.
  const labels = new Map();
  for (const row of rows) {
    if (row.kind === 'home') continue;
    if (!labels.has(row.name)) labels.set(row.name, []);
    labels.get(row.name).push(row);
  }
  for (const group of labels.values()) if (group.length > 1) {
    if (group[0].picked) {
      group.sort((a, b) => a.id - b.id);
    }
    group.forEach((row, i) => row.name += ' ' + (i + 1));
  }
  return rows;
}

function caption({ sites, scars }, focus) {
  if (focus) return focus.headline;
  const wounds = scars.filter(s => s.remaining).length;
  const active = sites.filter(s => s.active).length;
  return [active && active + ' 处成坊', wounds && wounds + ' 处待复兴'].filter(Boolean).join(' · ') || '两户可成坊';
}

const help = {
  sites: '一宅只助一处。先帮优先工场，再帮近 90 秒有跨区回款的市场、训兵中的军营，最后帮普通、靠后工场。同级就近，缺户每秒退一点。',
  scars: '旧址 8 格内，一户定居每秒恢复 1 点，两户翻倍。市场每次跨区回款，可给 8 格内最近的受损旧址补 15 点。',
  history: '保留最近 24 条记录。点击可定位，街名按今天的市集标注。',
};

// These marks explain how to read the census, not a local prediction.
function marks(page, hudIcon) {
  const figures = page === 'sites'
    ? [['compass', '7 格', '住宅距产业不超过 7 格'], ['home', '×2', '两座有居民、未全员避难或应征的住宅'],
      ['patrol', '30 秒', '支持 30 秒后成坊'], ['ageUp', '25%', '生产、跨区回款或训练提升 25%']]
    : page === 'scars'
    ? [['compass', '8 格', '战损旧址周围 8 格暂停街坊加成'], ['home', '+1～2/秒', '每户每秒恢复 1 点，最多两户'],
      ['caravan', '+15', '市场跨区回款帮 8 格内最近的战损旧址恢复 15 点']]
    : [];
  return figures.map(([key, value, label]) => '<span role="img" tabindex="0" data-ink="' + label +
    '" aria-label="' + label + '">' + hudIcon(key) + '<b>' + value + '</b></span>').join('');
}

export function createQuarters(guide, { hudIcon, put, send }) {
  const panel = document.createElement('details');
  panel.name = 'city-disclosure';
  panel.className = 'city-quarters';
  panel.hidden = true;
  const leaves = [['sites', 'work', '产业'], ['scars', 'ruin', '战后'], ['history', 'scroll', '沿革']];
  panel.innerHTML = '<summary>' + hudIcon('scroll') + '街坊志<small></small></summary>' +
    '<nav aria-label="街坊志分册">' + leaves.map(([key, art, label]) =>
      '<button type="button" data-page="' + key + '" aria-label="' + label + '" data-ink="' + label + ' · ' + help[key] +
      '">' + medal(art) + '<span>' + label + '</span></button>').join('') + '</nav>' +
    '<section><div class="quarter-marks"></div><p class="quarter-hint"></p><div class="quarter-rows"></div></section>';
  guide.append(panel);
  const heading = panel.firstElementChild;
  const tabs = Array.from(panel.querySelectorAll('[data-page]'));
  const body = panel.lastElementChild;
  const list = panel.querySelector('.quarter-rows'), hint = panel.querySelector('.quarter-hint');
  let state, focus, page = 'sites', follow, current;
  const buttons = new Map();

  // A fresh census must not detach the camera target under a held click.
  function display(rows) {
    const live = new Set(rows.map(r => r.key));
    for (const [key, button] of buttons) {
      if (!live.has(key)) { button.remove(); buttons.delete(key); }
    }
    let before = list.firstElementChild;
    for (const row of rows) {
      let button = buttons.get(row.key);
      if (!button) {
        button = document.createElement('button');
        button.type = 'button';
        button.toggleAttribute('data-meter', row.progress != null);
        button.innerHTML = medal(icons[row.kind]) + '<span class="quarter-label"></span><em></em>';
        buttons.set(row.key, button);
        button.addEventListener('click', () => {
          const at = current.get(row.key)?.at;
          if (!at || panel.hidden || !panel.open) return;
          const [x, y] = camera(at);
          send({ type: 'jump', x, y });
        });
      }
      if (button !== before) list.insertBefore(button, before);
      before = button.nextElementSibling;
      put(button.querySelector('.quarter-label'), row.name);
      const stat = button.querySelector('em');
      if (stat.dataset.reason !== (row.reason || '')) {
        stat.dataset.reason = row.reason || '';
        stat.innerHTML = (row.reason === 'homes' ? hudIcon('home') : '') + '<b></b>';
      }
      put(stat.lastElementChild, row.value ?? row.note);
      const label = row.name + ' · ' + row.note + ' · 定位';
      if (button.getAttribute('aria-label') !== label) button.setAttribute('aria-label', label);
      const title = row.title ? label + '。' + row.title : label;
      if (button.dataset.ink !== title) button.dataset.ink = title;
      if (button.dataset.kind !== row.kind) button.dataset.kind = row.kind;
      button.toggleAttribute('data-active', !!row.active);
      button.toggleAttribute('data-pick', !!row.picked);
      if (row.progress != null && current?.get(row.key)?.progress !== row.progress) {
        button.style.setProperty('--fill', row.progress * 100 + '%');
      }
    }
    current = new Map(rows.map(r => [r.key, r]));
  }

  function draw() {
    if (!panel.open || panel.hidden) return;
    const rows = quarterRows(state, page, focus);
    const text = page === 'sites' ? focus?.tip ?? '两宅支持一处。优先工场先于市场、军营。'
      : page === 'scars' ? rows.length ? '战损暂停加成，安置住户或跨区回款可复兴。' : '暂无战损旧址'
      : rows.length ? '最近 ' + rows.length + ' 条 · 点击定位' : '尚无兴替记录';
    put(hint, text);
    display(rows);
  }

  function turn(value) {
    page = value;
    const key = body.firstElementChild;
    if (key.dataset.leaf !== page) {
      key.dataset.leaf = page;
      key.innerHTML = marks(page, hudIcon);
    }
    for (const tab of tabs) tab.setAttribute('aria-pressed', String(page === tab.dataset.page));
    body.scrollTop = 0;
    draw();
  }
  panel.addEventListener('toggle', () => {
    // Share the native Escape layer only when open. A folded journal
    // must not suppress the civ brief during the opening tutorial.
    panel.classList.toggle('city-register', panel.open);
    if (panel.open) turn(focus || !state.settlement.quarters.scars.some(s => s.remaining) ? 'sites' : 'scars');
  });
  for (const tab of tabs) tab.addEventListener('click', () => turn(tab.dataset.page));

  return {
    dismiss() {
      if (panel.hidden || !panel.open) return false;
      panel.open = false;
      if (panel.contains(document.activeElement)) heading.focus({ preventScroll: true });
      return true;
    },
    render(next, reset) {
      const q = next.settlement?.quarters;
      const visible = !guide.hidden && !next.trial && q &&
        (q.sites.length || q.scars.length || q.history.length || next.settlement.homes.length);
      if (reset || !visible) {
        panel.open = false;
        follow = null;
        if (buttons.size) display([]);
      }
      panel.toggleAttribute('hidden', !visible);
      if (!visible) return;
      state = next;
      focus = quarterFocus(state);
      put(heading.lastElementChild, caption(q, focus));
      const selected = focus?.home?.[0] ?? focus?.site?.id;
      if (selected != null && selected !== follow) turn('sites');
      else draw();
      follow = selected;
    },
  };
}
