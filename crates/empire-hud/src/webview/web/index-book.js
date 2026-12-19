// A local, read-only projection. The book and command glances share this seat’s research index.
// Preview prices are base costs; only command-card orders carry the current effective price.
import { civName, ageName } from './court.js';

// Marks along two interrupted arcs frame only the inspected technology.
const study = `<svg class="book-gauge" viewBox="-160 -60 320 120" fill="none" stroke="currentColor" aria-hidden="true">
  <g stroke-width=".8">
    <path d="M-160 0h88m144 0h88M-59 0h11m96 0h11M0 49v10M0-49v-10"/>
    <path d="M-47-18a50 50 0 0 1 94 0M-47 18a50 50 0 0 0 94 0"/>
  </g>
  <circle r="55" stroke-width="3" stroke-dasharray="1 4.76"/>
</svg>`;

// A small proofreader's mark on the icon; the full wording is on the leaf
// and on the button's accessible name. A future age needs no row of padlocks.
const marks = {
  '已掌握': 'M3 8l3 3 7-7',
  '队列中': 'M8 2a6 6 0 1 1 0 12A6 6 0 1 1 8 2M8 5v3l2 1',
  '条件未满足': 'M4 7h8v6H4zM5 7V5a3 3 0 0 1 6 0v2',
  '缺前置': 'M4 7h8v6H4zM5 7V5a3 3 0 0 1 6 0v2',
  '互斥': 'M4 4l8 8m0-8-8 8',
  '本国专属': 'M2 5l3 2 3-4 3 4 3-2-2 7H4z',
};

export function createIndex({ send, esc, hudIcon, subjectIcon, costHtml, ages, roman, tps, live, onLayout }) {
  const sheet = document.getElementById('tech-index');

  const crest = document.getElementById('civ-crest-btn');
  const nav = sheet.querySelector('nav'), list = sheet.querySelector('.book-list');
  const page = sheet.querySelector('article'), seat = sheet.querySelector('.book-seat');
  const filter = sheet.querySelector('[data-book-site]'), menu = sheet.querySelector('#book-facilities');
  sheet.querySelector('h2').insertAdjacentHTML('afterbegin', hudIcon('techTab'));
  sheet.querySelector('[data-book-close]').innerHTML = hudIcon('close');
  // A floating preview does not replace the pinned detail. Its links
  // cannot take focus. Leaving the register restores the original controls,
  // focus order and scroll position without rebuilding either column.
  const preview = document.createElement('article');
  preview.className = 'book-preview';
  preview.inert = true;
  let hovering, previewFrame;
  function unpeek() {
    cancelAnimationFrame(previewFrame);
    hovering?.removeAttribute('data-preview');
    hovering = null;
    preview.remove();
  }
  function peek(button, keyboard) {
    if (!keyboard && button === hovering) return;
    unpeek();
    if (!button || !menu.hidden || button.dataset.leaf === selected) return;
    hovering = button;
    const open = () => {
      button.setAttribute('data-preview', '');
      detail(records.get(button.dataset.leaf), preview);
      page.before(preview);
    };
    if (keyboard) open();
    else previewFrame = requestAnimationFrame(open);
  }
  list.addEventListener('pointermove', e => {
    if (e.pointerType !== 'touch') peek(e.target.closest('button[data-leaf]'), false);
  });
  list.addEventListener('pointerleave', unpeek);
  list.addEventListener('focusin', e => {
    if (e.target.matches('button[data-leaf]:focus-visible')) peek(e.target, true);
  });
  list.addEventListener('focusout', unpeek);
  list.addEventListener('scroll', () => {
    if (hovering && !hovering.matches(':hover, :focus-visible')) unpeek();
  });
  let site = '';
  const facilities = (open = false) => {
    menu.hidden = !open;
    filter.setAttribute('aria-expanded', String(open));
  };
  function dismissFilter() {
    facilities();
    filter.focus({ preventScroll: true });
  }
  const modal = () => document.querySelector('#hud [aria-modal=true]:not([hidden])');
  let state, chapter, selected, data, records, pending, completed, timer, requested;
  const close = () => {
    const restore = sheet.contains(document.activeElement) && document.activeElement.matches(':focus-visible');
    unpeek();
    facilities();
    clearTimeout(timer);
    sheet.hidden = true;
    crest.setAttribute('aria-expanded', 'false');
    if (restore) crest.focus({ preventScroll: true });
    onLayout();
  };
  // WebView focus can stay on a tabbed button. In that case the key comes
  // here rather than through the host's menu shortcut. Don't also open pause.
  document.addEventListener('keydown', e => {
    if (sheet.hidden || modal()) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      if (menu.hidden) close();
      else dismissFilter();
    } else if (e.key === 'F1') close();
  }, true);
  nav.addEventListener('keydown', e => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    const buttons = Array.from(nav.querySelectorAll('button:enabled'));
    const i = buttons.indexOf(e.target);
    if (i === -1) return;
    e.preventDefault();
    e.stopPropagation();
    buttons[(i + (e.key === 'ArrowRight' ? 1 : -1) + buttons.length) % buttons.length].focus();
  });
  const note = message => {
    unpeek();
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
    return '';
  }
  const reference = id => {
    const t = records.get(id);
    return t ? `<button type="button" data-leaf="${esc(id)}">${esc(t.displayName)}${completed.has(id) ? ' ✓' : ' ›'}</button>` : '本国未收录';
  };
  function detail(t, leaf = page) {
    if (!t) { leaf.replaceChildren(); return; }
    const time = Math.ceil(t.researchTicks / tps);
    const group = data.techs.filter(o => o !== t && t.exclusiveGroup && o.exclusiveGroup === t.exclusiveGroup);
    const leads = data.techs.filter(o => o.requiresTechIds.includes(t.id));
    const links = (title, ids) => ids.length ? `<div class="book-links"><small>${title}</small>${ids.map(reference).join('')}</div>` : '';
    const condition = status(t);
    const stamp = condition && `<span data-status="${condition}">${condition === '缺前置' ? '尚需前置科技' : condition}</span>`;
    const tags = [t.sites.map(esc).join('、'), t.unique && '本国专属', stamp].filter(Boolean);
    leaf.innerHTML = `<div class="book-front">
      <div class="book-figure">${study}${subjectIcon('tech', t.id)}</div><div>
        <h3>${esc(t.displayName)}</h3>${tags.length ? '<small>' + tags.join(' · ') + '</small>' : ''}
      </div></div>
      <p>${esc(t.description)}</p>
      <div class="book-price"><small>基础花费</small>${costHtml(t.cost, t.cost) || '无需资源'}<span>用时 ${time} 秒</span></div>
      ${links('前置科技', t.requiresTechIds)}
      ${links('后续科技', leads.map(o => o.id))}
      ${links('互斥科技', group.map(o => o.id))}`;
    leaf.scrollTop = 0;
  }
  function entry(t) {
    const tag = status(t) || (t.unique ? '本国专属' : '');
    const mark = marks[tag] ? `<svg data-mark="${tag}" viewBox="0 0 16 16" aria-hidden="true">
      <path d="${marks[tag]}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>` : '';
    const label = [t.displayName, t.sites.join('、'), tag].filter(Boolean).map(esc).join(' · ');
    return `<button type="button" data-leaf="${esc(t.id)}" aria-pressed="${t.id === selected}" aria-label="${label}">
      <span>${subjectIcon('tech', t.id)}${mark}</span>${esc(t.displayName)}</button>`;
  }
  function register(rows) {
    // A multi-site item is listed only once, but the filter covers every site.
    // Keep the host's order both between and within facilities.
    const groups = new Map();
    for (const t of rows) {
      const place = t.sites[0] || '已掌握';
      if (!groups.has(place)) groups.set(place, []);
      groups.get(place).push(t);
    }
    return Array.from(groups, ([place, techs]) => `<div class="book-group">
      <div class="book-site">${esc(place)}</div><div class="book-entries">${techs.map(entry).join('')}</div></div>`).join('');
  }
  function show(scroll = false) {
    unpeek();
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
      const progress = grouped[i].length ? `已掌握 ${n}/${grouped[i].length}` : '暂无科技';
      return `<button type="button" data-chapter="${age}" aria-pressed="${chapter === age}"${grouped[i].length ? '' : ' disabled'}>
        <b>${roman[age]}</b>${esc(ageName(state, age))} <small>${progress}</small></button>`;
    }).join('');
    list.innerHTML = (site ? `<div class="book-entries">${rows.map(entry).join('')}</div>` : register(rows))
      || '本时代没有可查阅的科技。';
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
    if (!b) return facilities();
    unpeek();
    if (b.hasAttribute('data-book-close')) return close();
    if (b === filter) {
      facilities(menu.hidden);
      if (!menu.hidden && !e.detail) menu.querySelector('[aria-pressed=true]').focus();
      return;
    }
    facilities();
    if (b.hasAttribute('data-site')) {
      site = b.dataset.site;
      selected = null;
      show(true);
      if (!e.detail) filter.focus({ preventScroll: true });
      return;
    }
    if (b.hasAttribute('data-book-refresh')) return request();
    if (b.dataset.chapter) {
      if (chapter === b.dataset.chapter) return;
      chapter = b.dataset.chapter;
      selected = null;
      show(true);
      if (!e.detail) nav.querySelector('[aria-pressed=true]').focus({ preventScroll: true });
    }
    if (b.dataset.leaf) {
      selected = b.dataset.leaf;
      const t = records.get(selected);
      if (!list.contains(b)) {
        chapter = t.age;
        if (!t.sites.includes(site)) site = '';
        show(true);
        if (!e.detail) list.querySelector('[aria-pressed=true]').focus({ preventScroll: true });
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
    // Only static descriptions are reused. Prices always come from the live order.
    description(id) {
      if (live && !records && !requested && sheet.hidden) {
        requested = true;
        send({ type: 'research_index' });
      }
      return records?.get(id)?.description;
    },
    render(next, prev) {
      state = next;
      const reset = next.playerId !== prev?.playerId || next.civId !== prev?.civId || next.tick < prev?.tick;
      if (reset) { records = undefined; requested = false; }
      if (!sheet.hidden) {
        if (reset || (next.outcome && !prev?.outcome)) return close();
        const last = prev?.notices?.at(-1)?.id ?? -1;
        if (next.age !== prev?.age || next.notices?.some(n => n.kind === 'research_done' && n.id > last)) request();
      }
    },
    receive(msg) {
      const available = !msg.unavailable && msg.playerId === state?.playerId;
      if (available) records = new Map(msg.techs.map(t => [t.id, t]));
      if (sheet.hidden) return;
      clearTimeout(timer);
      if (!available) return note('本席当前没有研究记录。');
      data = msg;
      if (site && !data.techs.some(t => t.sites.includes(site))) site = '';
      completed = new Set(data.researchedTechIds);
      pending = new Set(data.queued);
      const seconds = Math.floor(msg.tick / tps);
      seat.textContent = [civName(state), '记录于 ' + Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0')].filter(Boolean).join('  ·  ');
      show();
    },
    shortcut(action) {
      if (action === 'tech_tree') { toggle(); return true; }
      if (!sheet.hidden && ['menu','help','archive','save_menu'].includes(action)) {
        if (action === 'menu' && !menu.hidden) dismissFilter();
        else close();
        if (action === 'menu') {
          if (!state.paused) send({ type: 'menu', action: 'resume' });
          return true;
        }
      }
      return false;
    },
  };
}
