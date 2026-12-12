// A local, read-only projection. Ask only on open, refresh, or when a new completion arrives.
// Preview prices are base costs; only command-card orders carry the current effective price.
import { vista } from './miniatures.js';
import { civName } from './court.js';

export function createIndex({ send, esc, hudIcon, subjectIcon, costHtml, ages, names, roman, tps, live, onLayout }) {
  const sheet = document.getElementById('tech-index');
  const crest = document.getElementById('civ-crest-btn');
  const nav = sheet.querySelector('nav'), list = sheet.querySelector('.book-list');
  const page = sheet.querySelector('article'), seat = sheet.querySelector('.book-seat');
  const filter = sheet.querySelector('[data-book-site]'), menu = sheet.querySelector('#book-facilities');
  let site = '';
  const facilities = (open = false) => {
    menu.hidden = !open;
    filter.setAttribute('aria-expanded', String(open));
  };
  const modal = () => document.querySelector('#hud [aria-modal=true]:not([hidden])');
  let state, chapter, selected, data, records, pending, completed, timer;
  const close = () => {
    facilities();
    clearTimeout(timer);
    sheet.hidden = true;
    crest.setAttribute('aria-expanded', 'false');
    onLayout();
  };
  const note = message => {
    facilities();
    filter.disabled = true;
    filter.textContent = '全部建筑';
    nav.replaceChildren();
    page.replaceChildren();
    list.textContent = message;
    seat.textContent = civName(state);
    onLayout();
  };
  const request = () => {
    clearTimeout(timer);
    timer = setTimeout(() => note('未收到研究记录，请点更新重试。'), 3000);
    send({ type: 'research_index' });
  };
  function toggle() {
    if (!sheet.hidden) { close(); return; }
    if (!state || modal() || !live) return;
    chapter = state.age;
    site = '';
    selected = null;
    sheet.hidden = false;
    crest.setAttribute('aria-expanded', 'true');
    note('正在查阅研究记录…');
    request();
  }
  function status(t) {
    if (completed.has(t.id)) return '已掌握';
    if (pending.has(t.id)) return '队列中';
    if (t.exclusiveGroup && data.techs.some(o => o.exclusiveGroup === t.exclusiveGroup
      && (completed.has(o.id) || pending.has(o.id)))) return '互斥';
    if (ages.indexOf(t.age) > ages.indexOf(state.age)) return '待晋升';
    if (t.blocked) return '条件未满足';
    if (t.requiresTechIds.some(id => !completed.has(id))) return '缺前置';
    return t.unique ? '本国专属' : '';
  }
  const reference = id => {
    const t = records.get(id);
    return t ? `<button type="button" data-leaf="${esc(id)}">${esc(t.displayName)}${completed.has(id) ? ' ✓' : ' ›'}</button>` : '本国未收录';
  };
  function detail(t) {
    if (!t) { page.replaceChildren(); return; }
    const time = Math.ceil(t.researchTicks / tps);
    const group = data.techs.filter(o => o !== t && t.exclusiveGroup && o.exclusiveGroup === t.exclusiveGroup);
    const leads = data.techs.filter(o => o.requiresTechIds.includes(t.id));
    const links = (title, ids) => ids.length ? `<div class="book-links"><small>${title}</small>${ids.map(reference).join('')}</div>` : '';
    page.innerHTML = `<div class="book-front">${vista(state.civId)}${subjectIcon('tech', t.id)}<div>
        <small>${names[t.age]}${t.unique ? ' · 本国专属' : ''}</small><h3>${esc(t.displayName)}</h3>
      </div></div>
      <p>${esc(t.description)}</p>
      <div class="book-location">${hudIcon('home')}${t.sites.map(esc).join('、') || '已掌握'}</div>
      <div class="book-price">基础花费 ${costHtml(t.cost, t.cost)}<span>${time} 秒</span></div>
      ${links('前置', t.requiresTechIds)}
      ${links('后续', leads.map(o => o.id))}
      ${links('互斥', group.map(o => o.id))}`;
    page.scrollTop = 0;
  }
  function show(scroll = false) {
    const grouped = ages.map(age => data.techs.filter(t => t.age === age && (!site || t.sites.includes(site))));
    if (!grouped[ages.indexOf(chapter)]?.length && grouped.some(set => set.length)) {
      chapter = ages[grouped.findIndex(set => set.length)];
    }
    filter.textContent = site || '全部建筑';
    filter.disabled = false;
    const sites = [...new Set(data.techs.flatMap(t => t.sites))].sort((a,b) => a.localeCompare(b,'zh-CN'));
    menu.innerHTML = ['', ...sites].map(s => `<button type="button" data-site="${esc(s)}" aria-pressed="${s === site}">${esc(s || '全部建筑')}</button>`).join('');
    const rows = grouped[ages.indexOf(chapter)] ?? [];
    const current = rows.find(t => t.id === selected) ?? rows[0];
    selected = current?.id;
    nav.innerHTML = ages.map((age, i) => {
      const n = grouped[i].filter(t => completed.has(t.id)).length;
      return `<button type="button" data-chapter="${age}" aria-pressed="${chapter === age}"${grouped[i].length ? '' : ' disabled'}>
        <b>${roman[age]}</b>${names[age]} <small>${n} / ${grouped[i].length}</small></button>`;
    }).join('');
    list.innerHTML = rows.map(t => {
      const tags = [t.sites[0], status(t)].filter(Boolean);
      return `<button type="button" data-leaf="${esc(t.id)}" aria-pressed="${t === current}"${completed.has(t.id) ? ' class="learned"' : ''}>
        ${subjectIcon('tech', t.id)}<span><strong>${esc(t.displayName)}</strong><small>${tags.map(esc).join(' · ')}</small></span></button>`;
    }).join('') || '本时代没有可查阅的科技。';
    detail(current);
    if (scroll) {
      list.scrollTop = 0;
      list.querySelector('[aria-pressed=true]')?.scrollIntoView({block:'nearest'});
    }
    onLayout();
  }
  crest.disabled = !live;
  crest.addEventListener('click', toggle);
  sheet.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-book-close')) return close();
    if (b === filter) return facilities(menu.hidden);
    facilities();
    if (b.hasAttribute('data-site')) {
      site = b.dataset.site;
      selected = null;
      return show(true);
    }
    if (b.hasAttribute('data-book-refresh')) return request();
    if (b.dataset.chapter) { chapter = b.dataset.chapter; selected = null; show(true); }
    if (b.dataset.leaf) {
      selected = b.dataset.leaf;
      const t = records.get(selected);
      if (!list.contains(b)) {
        chapter = t.age;
        if (!t.sites.includes(site)) site = '';
        show(true);
      }
      else {
        list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed', 'false');
        b.setAttribute('aria-pressed', 'true');
        detail(t);
      }
    }
  });
  document.addEventListener('pointerdown', e => {
    if (!sheet.hidden && !sheet.contains(e.target) && !crest.contains(e.target)) close();
  }, true);
  return {
    render(next, prev) {
      state = next;
      if (!sheet.hidden) {
        if (next.playerId !== prev?.playerId || next.civId !== prev?.civId || next.tick < prev?.tick
          || (next.outcome && !prev?.outcome)) return close();
        const last = prev?.notices?.at(-1)?.id ?? -1;
        if (next.age !== prev?.age || next.notices?.some(n => n.kind === 'research_done' && n.id > last)) request();
      }
    },
    receive(msg) {
      if (sheet.hidden) return;
      clearTimeout(timer);
      if (msg.unavailable || msg.playerId !== state.playerId) return note('本席当前没有研究记录。');
      data = msg;
      if (site && !data.techs.some(t => t.sites.includes(site))) site = '';
      records = new Map(data.techs.map(t => [t.id, t]));
      completed = new Set(data.researchedTechIds);
      pending = new Set(data.queued);
      const seconds = Math.floor(msg.tick / tps);
      seat.textContent = [civName(state), '记录于 ' + Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0')].filter(Boolean).join('  ·  ');
      show();
    },
    shortcut(action) {
      if (action === 'tech_tree') { toggle(); return true; }
      if (!sheet.hidden && ['menu','help','archive','save_menu'].includes(action)) {
        close();
        if (action === 'menu') {
          if (!state.paused) send({ type: 'menu', action: 'resume' });
          return true;
        }
      }
      return false;
    },
  };
}
