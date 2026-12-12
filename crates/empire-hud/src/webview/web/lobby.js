// The skirmish lobby (lobby.html): pick a map, a size, a civilisation and difficulty for every seat, and
// send the same settings the WinForms picker sends (lobby.rs). Opened in a plain browser it runs on the
// launch maps and the eight civilisations, and remembers its choices in localStorage.
import { vista } from './miniatures.js';
import { seal, palette } from './heraldry.js';
import { landscape, brocade } from './lobby-etchings.js';

const host = window.chrome?.webview;
const send = message => (host ? host.postMessage(message) : console.info('lobby →', message));
const $ = selector => document.querySelector(selector);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

// Civilisation identity and signature.
const CIVS = {
  aegis_kingdom: ['以土地养骑士的封建王国', '烽火'],
  steppe_khanate: ['整个国家骑在马背上', '迁营'],
  xuanyao_dynasty: ['一座按图纸生长的城', '坊区'],
  frostwolf_jarldom: ['靠名望与劫掠立国的海寇', '长船登陆'],
  solaris_dominion: ['太阳历驱动的祭祀之国', '俘获'],
  crescent_sultanate: ['用金子买一切的商路之城', '雇佣'],
  aurelian_empire: ['城墙与金币守护的老帝国', '收买'],
  ironforge_guild: ['把战争做成流水线的工匠联盟', '流水线'],
};
const LEVELS = [['casual', '休闲'], ['standard', '标准'], ['hard', '困难'], ['grandmaster', '宗师']];
// Seat dyes: the minimap's team colours (minimap.js), so a banner here is the same colour on the field.
const DYES = ['#2b6cb0', '#c53030', '#2f855a', '#d69e2e', '#00a3c4', '#805ad5', '#718096', '#dd6b20'];
const NUMERALS = ['一', '二', '三', '四', '五', '六', '七', '八'];
const SEED_MAX = 999999;

const DEMO = {
  maps: [
    { id: 'blackwood_pass', displayName: '黑林隘道', question: '林墙把世界切成几条路，你要决定守哪条、开哪条。', sizes: [{ seats: 2, sizeTiles: 88 }, { seats: 4, sizeTiles: 112, teamSize: 2 }] },
    { id: 'twin_river_crossings', displayName: '双河渡口', question: '两条河把地图分成三条带，渡口就是一切。', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'golden_basin_highlands', displayName: '金盆高地', question: '所有人都想要盆地里的金子，但从高地下去就回不来。', sizes: [{ seats: 2, sizeTiles: 112 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'grass_sea', displayName: '草海', question: '一望无际的草原，木头才是稀缺资源。', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
  ],
  civilizations: [
    ['aegis_kingdom', '圣盾王国'], ['steppe_khanate', '苍穹汗国'], ['xuanyao_dynasty', '玄曜皇朝'], ['frostwolf_jarldom', '霜狼公国'],
    ['solaris_dominion', '曦阳神国'], ['crescent_sultanate', '新月商邦'], ['aurelian_empire', '紫宸拜占庭'], ['ironforge_guild', '赤铁工坊邦'],
  ].map(([id, displayName]) => ({ id, displayName })),
};

let catalog = null;
let state = null;
let picking = -1;

const plate = id => `lobby/paintings/${encodeURIComponent(id)}.webp`;
const survey = id => `lobby/${encodeURIComponent(id)}.jpg`;
if (!host) {
  const UI = new URL('../../../../../packages/client/public', location.href).href;
  const face = document.createElement('style');
  face.textContent = `@font-face { font-family: "Empire Serif"; src: url('${UI}/fonts/empire-serif.woff2') format('woff2'); font-weight: 400 700; }`;
  document.head.append(face);
}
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

// ── The field: the plate, the map's name down the left edge, its question and its sizes ───────────────
// Two layers: the new plate decodes behind the shown one, then crossfades in. Only the latest choice wins.
let wantedPlate = null;
function showPlate(id) {
  if (wantedPlate === id) return;
  wantedPlate = id;
  const plates = [...document.querySelectorAll('.plate')];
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
      for (const p of plates) p.classList.toggle('shown', p === next);
      return;
    }
    // Never leave a different map's landmark under the new title.
    for (const p of plates) p.classList.remove('shown');
    wantedPlate = null;
  };
  void reveal();
}

function renderField() {
  const m = map();
  showPlate(m.id);
  const name = $('#map-name');
  if (name.textContent !== m.displayName) {
    const turningPage = !!name.textContent;
    name.textContent = m.displayName;
    $('.landscape').innerHTML = landscape(m.id);
    if (turningPage) {
      name.classList.remove('arrive');
      void name.offsetWidth;
      name.classList.add('arrive');
    }
  }
  // The question breaks after its first clause, so each line reads as one thought.
  const question = $('#map-question');
  question.setAttribute('aria-label', m.question);
  question.innerHTML = esc(m.question).replace(/[，；：]/, '<br>').replace(/。$/, '');
  $('.sizes').innerHTML = m.sizes.map(s => `
    <button type="button" class="size" role="radio" aria-checked="${s.seats === state.seats}" data-seats="${s.seats}">
      <span class="size-name">${s.teamSize > 1 ? `${s.seats / s.teamSize} 对 ${s.seats / s.teamSize}` : s.seats === 2 ? '双人对决' : `${NUMERALS[s.seats - 1]}人混战`}</span>
      <span class="size-note">${s.sizeTiles} × ${s.sizeTiles}</span>
    </button>`).join('');
}

// ── The roster: one hanging banner per seat ──────────────────────────────────────────────────────────
function levelOf(i) {
  return LEVELS.findIndex(([key]) => key === state.difficulties[i - 1]);
}

function levelStrip(i) {
  if (!i) return '<span class="banner-level own-hand">亲自指挥</span>';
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
  const mark = CIVS[id]?.[1];
  const who = i ? `电脑 ${NUMERALS[i - 1]}` : '你';
  return `
    <article class="banner${i ? '' : ' own'}" style="--dye:${DYES[i % DYES.length]}; --i:${i}" data-seat="${i}">
      <span class="crossbar" aria-hidden="true"></span>
      <div class="standard">
        ${brocade}
        <span class="banner-who">${who}</span>
        <button type="button" class="banner-civ" data-pick="${i}" aria-haspopup="dialog" aria-label="${who}的文明：${esc(c?.displayName ?? '随机')}，点击选择">
          <span class="crest">${seal(id ?? 'random', 108)}</span>
          <span class="banner-name">${esc(c?.displayName ?? '随机文明')}</span>
          <span class="banner-mark">${esc(mark ?? '选择文明')}</span>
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
  roster.innerHTML = groups.join('');
}

// ── The muster: the map strip, the seed, the rules and the start ─────────────────────────────────────
function renderMuster() {
  $('.atlas').innerHTML = catalog.maps.map(m => `
    <button type="button" class="atlas-map" role="radio" aria-checked="${m.id === state.skeleton}" data-map="${esc(m.id)}">
      <span class="map-frame"><img src="${plate(m.id)}" alt=""></span><span class="map-label">${esc(m.displayName)}</span>
    </button>`).join('');
  for (const img of document.querySelectorAll('.atlas-map img')) {
    img.addEventListener('error', () => { img.src = survey(img.closest('[data-map]').dataset.map); }, { once: true });
  }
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
function openPicker(seat) {
  picking = seat;
  const current = state.civs[seat];
  const choices = [{ id: null, displayName: '随机文明' }, ...catalog.civilizations];
  $('.picker-title').textContent = seat ? `电脑 ${NUMERALS[seat - 1]} 的文明` : '你的文明';
  $('.picker-grid').innerHTML = choices.map(c => {
    const [line, mark] = CIVS[c.id] ?? ['开局时抽签决定', null];
    const { ink, accent, light } = palette(c.id ?? 'random');
    return `
      <button type="button" class="pick${c.id === current ? ' chosen' : ''}" data-civ="${esc(c.id ?? '')}"
          style="--ink:${ink}; --accent:${accent}; --light:${light}" aria-pressed="${c.id === current}">
        ${vista(c.id)}
        <span class="crest">${seal(c.id ?? 'random', 76)}</span>
        <span class="pick-name">${esc(c.displayName)}</span>
        <span class="pick-line">${esc(line)}</span>
        ${mark ? `<span class="pick-mark">${esc(mark)}</span>` : ''}
      </button>`;
  }).join('');
  const picker = $('#picker');
  picker.style.setProperty('--dye', DYES[seat % DYES.length]);
  for (const el of document.querySelectorAll('#table > :not(#picker)')) el.inert = true;
  picker.hidden = false;
  (picker.querySelector('.pick.chosen') ?? picker.querySelector('.pick')).focus();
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
  $('.brand').innerHTML = seal('empire', 44);
  document.addEventListener('click', e => {
    const t = e.target.closest('button');
    if (!t) return;
    if (t.dataset.map) {
      state = settle({ ...state, skeleton: t.dataset.map });
      render();
      $('.atlas [aria-checked="true"]').focus();
    } else if (t.dataset.seats) {
      state.seats = Number(t.dataset.seats);
      fit(state, { ...state });
      render();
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
    if (e.key === 'Escape') closePicker();
    if (e.key === 'Tab' && picking >= 0) {
      const controls = [...$('#picker').querySelectorAll('button')];
      const i = controls.indexOf(e.target) + (e.shiftKey ? -1 : 1);
      if (i < 0 || i >= controls.length) {
        e.preventDefault();
        controls.at(i < 0 ? -1 : 0).focus();
      }
    }
    const delta = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -3, ArrowDown: 3 }[e.key];
    if (!delta || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.matches('.pick')) {
      e.preventDefault();
      const choices = [...$('.picker-grid').children];
      choices[(choices.indexOf(e.target) + delta + choices.length) % choices.length].focus();
    } else if (e.target.matches('[role=radio]')) {
      e.preventDefault();
      const group = [...e.target.parentElement.children];
      group[(group.indexOf(e.target) + Math.sign(delta) + group.length) % group.length].click();
    } else if (e.target.matches('[data-level]')) {
      e.preventDefault();
      tuneLevel(+e.target.dataset.level, Math.sign(delta));
    }
  });
  const seed = $('#seed');
  seed.addEventListener('input', () => { seed.value = seed.value.replace(/\D/g, ''); });
  seed.addEventListener('change', () => {
    const value = Number(seed.value);
    state.seed = seed.value && value >= 0 && value <= SEED_MAX * 10 ? value : state.seed;
    seed.value = String(state.seed);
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
  render();
  // The banners drop in once, when the table is laid; later changes redraw them in place.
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
