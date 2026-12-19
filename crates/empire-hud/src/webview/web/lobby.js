// The skirmish lobby (lobby.html): pick a map, a size, a civilisation and difficulty for every seat, and
// send the same settings the WinForms picker sends (lobby.rs). Opened in a plain browser it runs on the
// launch maps and the eight civilisations, and remembers its choices in localStorage.
import { mountLaurel } from './astrolabe.js';
import { sprig } from './sheets.js';
import { seal } from './heraldry.js';
import { CIVS, stageRealms } from './skyline.js';

const host = window.chrome?.webview;
const send = message => (host ? host.postMessage(message) : console.info('lobby →', message));
const $ = selector => document.querySelector(selector);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

const LEVELS = [['casual', '休闲'], ['standard', '标准'], ['hard', '困难'], ['grandmaster', '宗师']];
const NUMERALS = ['一', '二', '三', '四', '五', '六', '七', '八'];
const SEED_MAX = 999999;
const SEED_INPUT_MAX = 9999990;

const DEMO = {
  maps: [
    { id: 'blackwood_pass', displayName: '黑林隘道', question: '林墙把世界切成几条路，你要决定守哪条、开哪条。', sizes: [{ seats: 2, sizeTiles: 88 }, { seats: 4, sizeTiles: 112, teamSize: 2 }] },
    { id: 'twin_river_crossings', displayName: '双河渡口', question: '两条河把地图分成三条带，渡口就是一切。', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'golden_basin_highlands', displayName: '金盆高地', question: '所有人都想要盆地里的金子，但从高地下去就回不来。', sizes: [{ seats: 2, sizeTiles: 112 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'grass_sea', displayName: '草海', question: '一望无际的草原，木头才是稀缺资源。', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'longwater_demesne', displayName: '长川王畿', question: '沿河经营第二座城，还是把兵力都压在王桥？', sizes: [{ seats: 2, sizeTiles: 144 }] },
  ],
  civilizations: [
    ['aegis_kingdom', '圣盾王国'], ['steppe_khanate', '苍穹汗国'], ['xuanyao_dynasty', '玄曜皇朝'], ['frostwolf_jarldom', '霜狼公国'],
    ['solaris_dominion', '曦阳神国'], ['crescent_sultanate', '新月商邦'], ['aurelian_empire', '紫宸拜占庭'], ['ironforge_guild', '赤铁工坊邦'],
  ].map(([id, displayName]) => ({ id, displayName })),
};

let catalog = null;
let state = null;
let picking = -1;
// Keep temporarily absent seats when switching to a smaller map and back.
// Only the visible seats ever go into the launch message.
let reserve;
function reconfigure(skeleton, seats) {
  reserve.civs.splice(0, state.civs.length, ...state.civs);
  reserve.difficulties.splice(0, state.difficulties.length, ...state.difficulties);
  state = settle({ ...state, ...reserve, skeleton, seats });
  render();
}

// Campaign views reuse the art-direction studies; these are not seed-specific maps.
const plate = id => `lobby/views/${encodeURIComponent(id)}.jpg`;
const survey = id => `lobby/${encodeURIComponent(id)}.jpg`;
const map = () => catalog.maps.find(m => m.id === state.skeleton) ?? catalog.maps[0];
const size = () => map().sizes.find(s => s.seats === state.seats) ?? map().sizes[0];
const civ = id => catalog.civilizations.find(c => c.id === id);
const rollSeed = () => 1 + Math.floor(Math.random() * SEED_MAX);

/** Fits a saved or default choice to the catalogue: an unknown map, size or civilisation falls back. */
function settle(saved) {
  const first = catalog.maps[0];
  const chosen = catalog.maps.find(m => m.id === saved?.skeleton) ?? first;
  const seats = chosen.sizes.some(s => s.seats === saved?.seats) ? saved.seats : chosen.sizes[0].seats;
  const next = {
    skeleton: chosen.id, seats, seed: Number.isSafeInteger(saved?.seed) ? saved.seed : rollSeed(),
    competitive: !!saved?.competitive, civs: [], difficulties: [],
  };
  return fit(next, saved ?? next);
}

/** Pads or trims the seat lists to the seat count, keeping what each seat already had. */
function fit(next, from = next) {
  const seats = Array.from({ length: next.seats }, (_, i) => i);
  next.civs = seats.map(i => (civ(from.civs?.[i]) ? from.civs[i] : null));
  next.difficulties = seats.slice(1).map(i => {
    const value = from.difficulties?.[i - 1];
    return LEVELS.some(([key]) => key === value) ? value : 'standard';
  });
  return next;
}

function save() {
  if (!host) localStorage.setItem('empire.lobby', JSON.stringify(state));
}

// Crossfade only decoded views. Rapid inspections must not change the settled choice.
let wantedPlate = null;
function showPlate(id) {
  if (wantedPlate === id) return;
  wantedPlate = id;
  const plates = [...document.querySelectorAll('.plate')];
  if (plates.some(p => p.classList.contains('shown') && p.getAttribute('src') === plate(id))) return;
  const next = plates.find(p => !p.classList.contains('shown')) ?? plates[0];
  const reveal = async () => {
    for (const src of [plate(id), survey(id)]) {
      next.src = src;
      try {
        await next.decode();
      } catch (error) {
        if (wantedPlate !== id || next.getAttribute('src') !== src) return;
        if (!next.naturalWidth) {
          console.warn('大厅地图背景加载失败：', src, error);
          continue;
        }
      }
      if (wantedPlate !== id || next.getAttribute('src') !== src) return;
      next.classList.toggle('survey', src === survey(id));
      for (const p of plates) p.classList.toggle('shown', p === next);
      return;
    }
    // Never leave a different map's landmark under the new title.
    for (const p of plates) p.classList.remove('shown');
    wantedPlate = null;
  };
  void reveal();
}

// A map can be inspected without changing the seat list, the saved setup
// or the radio selection. Never replace the button currently under the mouse.
let previewTimer;
function previewField(m) {
  clearTimeout(previewTimer);
  if (!catalog) return;
  $('#map-question').hidden = !m;
  m ??= map();
  const inspecting = m.id !== state.skeleton;
  $('#table').classList.toggle('surveying', inspecting);
  showField(m);
  // Preview the available formats too. A two-seat battlefield must never
  // advertise the four seats of the pinned map or change its roster.
  const sizes = $('.sizes');
  sizes.hidden = inspecting;
  const forecast = $('#forecast');
  forecast.hidden = !inspecting;
  if (inspecting) forecast.textContent = m.sizes.map(sizeName).join('　·　');
}

const sizeName = s => s.teamSize > 1 ? `${s.seats / s.teamSize} 对 ${s.seats / s.teamSize}`
  : s.seats === 2 ? '双人对决' : `${NUMERALS[s.seats - 1]}人混战`;
const scaleOf = size => size.sizeTiles + ' × ' + size.sizeTiles;
function showField(m) {
  showPlate(m.id);
  $('#map-tile-count').textContent = scaleOf(m.sizes.find(s => s.seats === state.seats) ?? m.sizes[0]);
  const name = $('#map-name');
  if (name.textContent !== m.displayName) {
    const turningPage = !!name.textContent;
    name.textContent = m.displayName;
    if (turningPage) {
      name.classList.remove('arrive');
      void name.offsetWidth;
      name.classList.add('arrive');
    }
  }
  const question = $('#map-question');
  question.textContent = m.question;
}

function renderField() {
  previewField();
  const m = map();
  $('.sizes').innerHTML = m.sizes.map(s => `
    <button type="button" class="size" role="radio" aria-checked="${s.seats === state.seats}" data-seats="${s.seats}">
      <span class="size-name">${sizeName(s)}</span>
    </button>`).join('');
}

// ── The roster: one line per seat ──────────────────────────────────────────────────────────
function levelOf(i) {
  return LEVELS.findIndex(([key]) => key === state.difficulties[i - 1]);
}

function levelStrip(i) {
  if (!i) return '<svg viewBox="0 0 28 28" class="own-hand" aria-hidden="true" stroke="currentColor" fill="none" stroke-width="1.5"><path d="m4 7 5 6 5-9 5 9 5-6-3 12H7ZM8 23h12"/></svg>';
  const level = levelOf(i);
  const arrow = step => `<button type="button" class="level-arrow" data-tune="${step}" data-for="${i}"
      aria-label="电脑${NUMERALS[i - 1]}：${step < 0 ? '上一档' : '下一档'}难度">
      <svg viewBox="0 0 16 24" aria-hidden="true"><path d="M5 4l7 8-7 8"/></svg>
    </button>`;
  return `<div class="level-controls">${arrow(-1)}
    <button type="button" class="banner-level" data-level="${i}" title="切换难度">
      <span class="rank" aria-live="polite">${LEVELS[level][1]}</span>
      <span class="pips" aria-hidden="true">${LEVELS.map((_, k) => `<i class="${k <= level ? 'lit' : ''}"></i>`).join('')}</span>
    </button>${arrow(1)}</div>`;
}

function tuneLevel(i, step) {
  const level = (levelOf(i) + step + LEVELS.length) % LEVELS.length;
  state.difficulties[i - 1] = LEVELS[level][0];
  const strip = $(`[data-level="${i}"]`);
  strip.querySelector('.rank').textContent = LEVELS[level][1];
  strip.querySelectorAll('.pips i').forEach((pip, k) => pip.classList.toggle('lit', k <= level));
  save();
}

function banner(i) {
  const id = state.civs[i];
  const c = civ(id);
  const mark = CIVS[id]?.[1] ?? '';
  const who = i ? `电脑 ${NUMERALS[i - 1]}` : '玩家';
  return `
    <article class="banner${i ? '' : ' own'}" style="--dye:var(--team-${i % 8}); --i:${i}" data-seat="${i}">
      <div class="standard">
        <button type="button" class="banner-civ" data-pick="${i}" aria-haspopup="dialog" aria-label="${who}的文明：${esc(c?.displayName ?? '随机')}，点击选择">
          <span class="crest">${seal(id ?? 'random', 58)}</span>
          <span class="banner-who">${who}</span>
          <span class="banner-name">${esc(c?.displayName ?? '随机文明')}<svg viewBox="0 0 16 10" aria-hidden="true"><path d="m2 2 6 6 6-6"/></svg></span>
          <span class="banner-mark">${esc(mark)}</span>
        </button>
        ${levelStrip(i)}
      </div>
    </article>`;
}

function renderRoster() {
  const team = size().teamSize > 1 ? size().teamSize : 0;
  const seats = state.civs.map((_, i) => banner(i));
  const groups = team
    ? Array.from({ length: seats.length / team }, (_, t) => `
        <div class="team"><div class="team-name">第${NUMERALS[t]}队</div>
        <div class="team-banners">${seats.slice(t * team, (t + 1) * team).join('')}</div></div>`)
    : seats;
  const roster = $('.roster');
  roster.dataset.seats = String(state.seats);
  roster.classList.toggle('teams', !!team);
  const title = team ? '' : `<header class="sheet-heading"><h2>${sprig}对阵${sprig}</h2></header>`;
  roster.innerHTML = title + groups.join('');
}

// ── The muster: the map strip, the seed, the rules and the start ─────────────────────────────────────
function renderMuster() {
  if (!$('.atlas-map')) $('.atlas').innerHTML = catalog.maps.map(m => `
    <button type="button" class="atlas-map" role="radio" aria-checked="${m.id === state.skeleton}" data-map="${esc(m.id)}">
      <span class="map-frame" aria-hidden="true"><img src="${esc(plate(m.id))}" alt=""></span><span class="map-label">${esc(m.displayName)}</span>
    </button>`).join('');
  for (const tile of document.querySelectorAll('.atlas-map')) tile.setAttribute('aria-checked', String(tile.dataset.map === state.skeleton));
  const seed = $('#seed');
  if (document.activeElement !== seed) seed.value = String(state.seed);
  $('#competitive').setAttribute('aria-checked', String(state.competitive));
}

function render() {
  renderField();
  renderRoster();
  renderMuster();
  save();
}

// ── The civilisation sheet ───────────────────────────────────────────────────────────────────────────
let setScene;
function inspectRealm(button, opening = false) {
  if (!button || button.classList.contains('previewing')) return;
  $('.pick.previewing')?.classList.remove('previewing');
  button.classList.add('previewing');
  setScene(button.dataset.civ, opening);
}
function openPicker(seat) {
  setScene ??= stageRealms($('.theatre'));
  picking = seat;
  const current = state.civs[seat];
  const choices = [{ id: null, displayName: '随机文明' }, ...catalog.civilizations];
  $('.picker-title').textContent = seat ? `电脑${NUMERALS[seat - 1]} · 选择文明` : '选择文明';
  $('.picker-grid').innerHTML = choices.map(c => {
    const [line, mark] = Object.hasOwn(CIVS, c.id ?? 'random') ? CIVS[c.id ?? 'random'] : ['', ''];
    return `
      <button type="button" class="pick${c.id === current ? ' chosen' : ''}" data-civ="${esc(c.id ?? '')}"
          aria-pressed="${c.id === current}">
        <span class="crest">${seal(c.id ?? 'random', 76)}</span>
        <span class="pick-name">${esc(c.displayName)}</span>
        <span class="pick-note">
          <span class="realm-display" aria-hidden="true">${esc(c.displayName)}</span>
          <span class="pick-mark">${esc(mark ?? '')}</span>
          <span class="pick-line">${esc(line)}</span>
        </span>
      </button>`;
  }).join('');
  const picker = $('#picker');
  for (const el of document.querySelectorAll('#table > :not(#picker)')) el.inert = true;
  picker.hidden = false;
  const first = picker.querySelector('.pick.chosen') ?? picker.querySelector('.pick');
  inspectRealm(first, true);
  first.focus();
}

function closePicker() {
  if (picking < 0) return;
  $('#picker').hidden = true;
  for (const el of document.querySelectorAll('#table > :not(#picker)')) el.inert = false;
  document.querySelector(`[data-pick="${picking}"]`)?.focus();
  picking = -1;
}

// ── Wiring ───────────────────────────────────────────────────────────────────────────────────────────
function bind() {
  mountLaurel();
  const grid = $('.picker-grid');
  grid.addEventListener('pointerover', e => inspectRealm(e.target.closest('.pick')));
  grid.addEventListener('focusin', e => inspectRealm(e.target.closest('.pick')));
  grid.addEventListener('pointerleave', () => inspectRealm(grid.querySelector('.pick:focus-visible') ?? grid.querySelector('.chosen')));
  const atlas = $('.atlas');
  const inspect = (target, delay) => {
    const button = target.closest('[data-map]');
    if (!button) return;
    clearTimeout(previewTimer);
    const m = catalog.maps.find(it => it.id === button.dataset.map);
    if (delay) previewTimer = setTimeout(() => previewField(m), delay);
    else previewField(m);
  };
  atlas.addEventListener('pointerover', e => {
    const tile = e.target.closest('[data-map]');
    if (e.pointerType === 'mouse' && tile && !tile.contains(e.relatedTarget)) inspect(tile, 65);
  });
  // Cross the gutter between thumbnails without flashing back to the pinned scene.
  atlas.addEventListener('pointerout', e => {
    if (e.relatedTarget !== atlas) return;
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => previewField(), 100);
  });
  atlas.addEventListener('pointerleave', () => previewField());
  atlas.addEventListener('error', e => {
    const img = e.target, tile = img.closest('[data-map]');
    if (!tile || img.tagName !== 'IMG') return;
    const fallback = survey(tile.dataset.map);
    if (img.getAttribute('src') !== fallback) img.src = fallback;
    else img.hidden = true;
  }, true);
  atlas.addEventListener('focusin', e => { if (e.target.matches(':focus-visible')) inspect(e.target); });
  atlas.addEventListener('focusout', e => { if (!atlas.contains(e.relatedTarget)) previewField(); });
  window.addEventListener('blur', () => { if (catalog) previewField(); });
  document.addEventListener('click', e => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.map) {
      reconfigure(t.dataset.map, state.seats);
      $('.atlas [aria-checked="true"]').focus();
    } else if (t.dataset.seats) {
      reconfigure(state.skeleton, Number(t.dataset.seats));
      $('.sizes [aria-checked="true"]').focus();
    } else if (t.dataset.pick) openPicker(Number(t.dataset.pick));
    else if (t.dataset.level) tuneLevel(+t.dataset.level, 1);
    else if (t.dataset.tune) tuneLevel(+t.dataset.for, +t.dataset.tune);
    else if (t.id === 'close-picker') closePicker();
    else if (t.classList.contains('pick')) {
      state.civs[picking] = t.dataset.civ || null;
      $(`.banner[data-seat="${picking}"]`).outerHTML = banner(picking);
      closePicker();
      save();
    } else if (t.id === 'reroll') {
      state.seed = rollSeed();
      $('#seed').value = String(state.seed);
      t.classList.toggle('rolled');
      save();
    } else if (t.id === 'competitive') {
      state.competitive = !state.competitive;
      t.setAttribute('aria-checked', String(state.competitive));
      save();
    } else if (t.id === 'lan') send({ action: 'lan' });
    else if (t.id === 'start') start();
    else if (t.id === 'leave') send({ action: 'cancel' });
  });
  $('#picker').addEventListener('click', e => { if (e.target.id === 'picker') closePicker(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      if (picking >= 0) closePicker();
      else if (catalog) previewField();
    }
    if (e.key === 'Tab' && picking >= 0) {
      const controls = [...$('#picker').querySelectorAll('button')];
      const i = controls.indexOf(e.target) + (e.shiftKey ? -1 : 1);
      if (i < 0 || i >= controls.length) {
        e.preventDefault();
        controls.at(i < 0 ? -1 : 0).focus();
      }
    }
    const delta = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (!delta || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.matches('.pick')) {
      e.preventDefault();
      const choices = [...$('.picker-grid').children];
      choices[(choices.indexOf(e.target) + delta + choices.length) % choices.length].focus();
    } else if (e.target.matches('[role=radio]')) {
      e.preventDefault();
      const group = [...e.target.parentElement.children];
      const next = group[(group.indexOf(e.target) + delta + group.length) % group.length];
      if (next.dataset.map) next.focus();
      else next.click();
    } else if (e.target.matches('[data-level]')) {
      e.preventDefault();
      tuneLevel(+e.target.dataset.level, Math.sign(delta));
    }
  });
  const seed = $('#seed');
  const hint = $('#seed-note');
  hint.textContent = `种子范围 0 – ${SEED_INPUT_MAX}`;
  const valid = () => seed.value !== '' && Number(seed.value) <= SEED_INPUT_MAX;
  seed.addEventListener('input', () => {
    seed.value = seed.value.replace(/\D/g, '');
    hint.hidden = valid();
    seed.setAttribute('aria-invalid', String(!hint.hidden));
  });
  seed.addEventListener('keydown', e => {
    if (e.key === 'Escape') seed.value = String(state.seed);
    if (e.key === 'Escape' || (e.key === 'Enter' && valid())) seed.blur();
  });
  seed.addEventListener('blur', () => {
    if (valid()) state.seed = Number(seed.value);
    seed.value = String(state.seed);
    seed.removeAttribute('aria-invalid');
    hint.hidden = true;
    save();
  });
}

function start() {
  const button = $('#start');
  if (button.disabled) return;
  const notice = $('#pending-notice');
  notice.hidden = true;
  button.disabled = true;
  button.querySelector('span').textContent = '出征';
  const { skeleton, seed, seats, competitive, civs, difficulties } = state;
  send({ action: 'skirmish', settings: { skeleton, seed, seats, competitive, civs, difficulties } });
  // Success navigates away. The host sends no reply if the LAN picker is
  // still open or the launch fails; allow a manual retry, never auto-resend.
  setTimeout(() => {
    button.disabled = false;
    button.querySelector('span').textContent = '开战';
    notice.hidden = !host;
  }, host ? 12000 : 1600);
}

function load(data) {
  catalog = { maps: data.maps, civilizations: data.civilizations };
  let saved = data.saved;
  if (!host) try { saved = JSON.parse(localStorage.getItem('empire.lobby') ?? 'null'); } catch { saved = null; }
  state = settle(saved);
  reserve = { civs: [...state.civs], difficulties: [...state.difficulties] };
  render();
  // Only stagger the initial entrance. Changing the setup must not move a target.
  document.querySelectorAll('.banner').forEach(banner => banner.classList.add('hung'));
}

bind();
if (host) {
  // In the game window the lobby covers the whole client area, so every click and key is the page's.
  const cover = () => send({ type: 'regions', rects: [[0, 0, innerWidth, innerHeight].map(v => Math.round(v * devicePixelRatio))] });
  new ResizeObserver(cover).observe(document.body);
  const typing = el => el?.matches?.('input:not([type=button], [type=checkbox], [type=radio])');
  document.addEventListener('focusin', e => { if (typing(e.target)) send({ type: 'editing', active: true }); });
  document.addEventListener('focusout', e => { if (typing(e.target) && !typing(e.relatedTarget)) send({ type: 'editing', active: false }); });
  host.addEventListener('message', e => { if (e.data?.type === 'lobby') load(e.data); });
  send({ type: 'ready' });
} else load(DEMO);
