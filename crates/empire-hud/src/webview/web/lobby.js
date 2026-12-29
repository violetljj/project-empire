// The same map survey and launch rail serve both kinds of match.
import { mountInkHints } from './field-hints.js';
import { fieldNotes, inscribeModes, matchMark, stamp } from './lobby-marks.js';
import { stageMaps } from './atlas.js';
import { mapPrint } from './map-prints.js';
import { createNetwork } from './lobby-lan.js';
import { maxSeats, roomDescription, sizeName } from './lobby-format.js';
import { createPicker } from './lobby-picker.js';
import { installFolio } from './lobby-folio.js';
import { blades, compass, sortie } from './lobby-insignia.js';
import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { openingLesson } from './lobby-lesson.js';
import { chapterBook } from './lobby-chapters.js';
import { observeDensity } from './hit-regions.js';
import { persona, planStrip, selectPlan } from './lobby-persona.js';

const host = window.chrome?.webview;
const send = message => (host ? host.postMessage(message) : console.info('lobby →', message));
const $ = selector => document.querySelector(selector);
const chapters = chapterBook($, start);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

const LEVELS = [['casual', '休闲'], ['standard', '标准'], ['hard', '困难'], ['grandmaster', '宗师']];
const NUMERALS = ['一', '二', '三', '四', '五', '六', '七', '八'];
const SEED_MAX = 999999;
const SEED_INPUT_MAX = 9999990;

const DEMO = {
  maps: [
    { id: 'blackwood_pass', displayName: '黑林隘道', question: '林墙把世界切成几条路，你要决定守哪条、开哪条。', sizes: [{ seats: 2, sizeTiles: 88 }, { seats: 4, sizeTiles: 112, teamSize: 2 }] },
    { id: 'twin_river_crossings', displayName: '双河渡口', question: '两条河把地图分成三条带，渡口就是一切。', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'golden_basin_highlands', displayName: '金盆高地', question: '先下金盆占矿，还是扼住通往高地的山口？', sizes: [{ seats: 2, sizeTiles: 112 }, { seats: 4, sizeTiles: 128, teamSize: 2 }] },
    { id: 'grass_sea', displayName: '草海', question: '草海好纵马。先绕袭敌城，还是护住自家的工场？', sizes: [{ seats: 2, sizeTiles: 96 }, { seats: 4, sizeTiles: 128, teamSize: 2 }, { seats: 6, sizeTiles: 160, teamSize: 1, freeForAll: true }] },
    { id: 'longwater_demesne', displayName: '长川王畿', question: '沿河经营第二座城，还是把兵力都压在王桥？', sizes: [{ seats: 2, sizeTiles: 144 }] },
    { id: 'six_rivers', displayName: '六川原', question: '六水分境。先抢两岸商埠，还是越过内桥争中原？', sizes: [{ seats: 6, sizeTiles: 160, teamSize: 1, freeForAll: true }] },
  ],
  civilizations: [
    ['aegis_kingdom', '圣盾王国'], ['steppe_khanate', '苍穹汗国'], ['xuanyao_dynasty', '玄曜皇朝'], ['frostwolf_jarldom', '霜狼公国'],
    ['solaris_dominion', '曦阳神国'], ['crescent_sultanate', '新月商邦'], ['aurelian_empire', '紫宸拜占庭'], ['ironforge_guild', '赤铁工坊邦'],
  ].map(([id, displayName]) => ({ id, displayName })),
};

let catalog = null;
let state = null;
let activeSeat = 0;
let single, timer;
// Keep temporarily absent seats when switching to a smaller map and back.
// Only the visible seats ever go into the launch message.
let reserve;
function reconfigure(skeleton, seats) {
  reserve.civs.splice(0, state.civs.length, ...state.civs);
  reserve.difficulties.splice(0, state.difficulties.length, ...state.difficulties);
  reserve.personas.splice(0, state.personas.length, ...state.personas);
  state = settle({ ...state, ...reserve, skeleton, seats });
  render();
}

const showPlate = stageMaps(document.querySelector('.plates'));
const lesson = openingLesson();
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
  next.personas = seats.slice(1).map(i => persona(from.personas?.[i-1]));
  next.difficulties = seats.slice(1).map(i => {
    const value = from.difficulties?.[i - 1];
    return LEVELS.some(([key]) => key === value) ? value : 'standard';
  });
  return next;
}

function save() {
  if (!host && !network.active) localStorage.setItem('empire.lobby', JSON.stringify(state));
}

// A map can be inspected without changing the seat list, the saved setup
// or the radio selection. Never replace the button currently under the mouse.
let previewTimer;
function previewField(m) {
  clearTimeout(previewTimer);
  if (!catalog || network.inRoom || lesson.active) return;
  $('#map-question').hidden = false;
  m ??= map();
  const inspecting = m.id !== state.skeleton;
  $('#table').classList.toggle('surveying', inspecting);
  showField(m);
  // The forecast belongs to the plate, not to the still-pinned muster.
  const forecast = $('#forecast');
  forecast.hidden = !inspecting;
  if (inspecting) forecast.textContent = m.sizes.map(sizeName).join('　·　');
}

const scaleOf = size => size.sizeTiles + ' × ' + size.sizeTiles;
function showField(m) {
  showPlate(m.id);
  const seats = lesson.active ? lesson.settings.seats : state.seats;
  const format = m.sizes.find(s => s.seats === seats) ?? m.sizes[0];
  $('#map-tile-count').textContent = scaleOf(format);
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
  fieldNotes($('#map-question'), m, format, lesson.strategy(m));
}

function renderField() {
  previewField();
  const m = map();
  const rule = m.id === 'six_rivers'
    ? '六国资源按六十度旋转布置' : size().freeForAll
    ? '对角两国的资源点位与数量对称' : '各方资源点位与数量相同';
  $('#competitive').dataset.ink = '竞技规则 · ' + rule;
  $('#competitive').setAttribute('aria-description', rule);
  $('.sizes').innerHTML = m.sizes.map(s => `
    <button type="button" class="size" role="radio" aria-checked="${s.seats === state.seats}" data-seats="${s.seats}"
        ${m.sizes.length === 1 ? 'disabled' : ''} aria-label="${sizeName(s)}，${s.seats} 人" data-ink="${sizeName(s)} · ${s.seats} 人">
      <span class="size-name" aria-hidden="true">${matchMark(s)}</span>
    </button>`).join('');
}

function levelOf(i) {
  return LEVELS.findIndex(([key]) => key === state.difficulties[i - 1]);
}

function levelStrip(i) {
  if (!i) return '';
  const level = levelOf(i);
  const arrow = step => `<button type="button" class="level-arrow" data-tune="${step}" data-for="${i}"
      aria-label="电脑${NUMERALS[i - 1]}：${step < 0 ? '上一档' : '下一档'}难度">
      <svg viewBox="0 0 16 24" aria-hidden="true"><path d="M5 4l7 8-7 8"/></svg>
    </button>`;
  return `<div class="level-controls">${arrow(-1)}
    <button type="button" class="banner-level" data-level="${i}" data-ink="电脑${NUMERALS[i-1]}难度 · ${LEVELS[level][1]}" aria-label="电脑${NUMERALS[i - 1]}难度：${LEVELS[level][1]}">
      <span class="rank" aria-live="polite">${LEVELS[level][1]}</span>
      <span class="pips" aria-hidden="true">${LEVELS.map((_, k) => `<i class="${k <= level ? 'lit' : ''}"></i>`).join('')}</span>
    </button>${arrow(1)}</div>`;
}

function tuneLevel(i, step) {
  const level = (levelOf(i) + step + LEVELS.length) % LEVELS.length;
  state.difficulties[i - 1] = LEVELS[level][0];
  const strip = $(`[data-level="${i}"]`);
  strip.setAttribute('aria-label', `电脑${NUMERALS[i - 1]}难度：${LEVELS[level][1]}`);
  strip.dataset.ink = strip.getAttribute('aria-label');
  strip.querySelector('.rank').textContent = LEVELS[level][1];
  strip.querySelectorAll('.pips i').forEach((pip, k) => pip.classList.toggle('lit', k <= level));
  save();
}

function banner(i) {
  const id = state.civs[i];
  const c = civ(id);
  const who = !i ? '玩家' : state.seats === 2 ? '电脑' : '电脑' + NUMERALS[i - 1];
  return `
    <article class="banner${i ? '' : ' own'}" style="--dye:var(--team-${i % 8}); --i:${i}" data-seat="${i}">
      <button type="button" class="banner-civ" data-pick="${i}" data-who="${who}" data-ink="${who} · 切换到此席选文明" aria-controls="picker" aria-pressed="${i === activeSeat}"
          aria-label="${who}的文明：${esc(c?.displayName ?? '随机文明')}，点击选择">
        <span class="banner-who" aria-hidden="true">${stamp(i ? 'knight' : 'human')}${i && state.seats > 2 ? i : ''}</span>
        <span class="crest">${state.seats === 2 ? regalia(id) : ''}${seal(id ?? 'random', 82)}</span>
        <span class="banner-name">${esc(c?.displayName ?? '随机文明')}</span>
      </button>
      ${state.seats === 2 || !i ? '' : `<div class="level-pair">${planStrip(i,state.personas[i-1])}${levelStrip(i)}</div>`}
    </article>`;
}

function selectSeat(i) {
  activeSeat = i;
  for (const button of document.querySelectorAll('.roster [data-pick]')) {
    button.setAttribute('aria-pressed', String(+button.dataset.pick === i));
  }
  picker.show(i, $(`[data-pick="${i}"]`).dataset.who, state.civs[i], true);
}

function renderRoster() {
  const team = size().teamSize > 1 ? size().teamSize : 0;
  const independent = !team && state.seats > 2;
  const seats = state.civs.map((_, i) => banner(i));
  const roster = $('.roster');
  roster.dataset.seats = String(state.seats);
  roster.classList.toggle('teams', !!team);
  roster.classList.toggle('independent', independent);
  if (independent) {
    roster.innerHTML = seats.join('');
  } else if (team) {
    roster.innerHTML = Array.from({ length: seats.length / team }, (_, t) => `
      <div class="team" role="group" aria-label="${t ? '对手' : '本队'}">
        ${seats.slice(t * team, (t + 1) * team).join('')}</div>`).join('') + blades;
  } else {
    roster.innerHTML = `<div class="duel">${seats.join('')}${blades}</div>
      <div class="difficulty">
        <span class="banner-who" style="--dye:var(--team-1)" aria-hidden="true">${stamp('knight')}</span>
        ${planStrip(1,state.personas[0])}${levelStrip(1)}</div>`;
  }
  selectSeat(activeSeat < state.seats ? activeSeat : 0);
}

// ── The muster: the map strip, the seed, the rules and the start ─────────────────────────────────────
function renderMuster() {
  if (!$('.atlas-map')) $('.atlas').innerHTML = catalog.maps.map(m => `
    <button type="button" class="atlas-map" role="radio" aria-checked="${m.id === state.skeleton}" data-map="${esc(m.id)}">
      <span class="map-frame" aria-hidden="true">${mapPrint(m.id)}</span><span class="map-label">${esc(m.displayName)}</span>
    </button>`).join('');
  for (const tile of document.querySelectorAll('.atlas-map')) tile.setAttribute('aria-checked', String(tile.dataset.map === state.skeleton));
  const seed = $('#seed');
  if (document.activeElement !== seed && seed.getAttribute('aria-invalid') !== 'true') seed.value = String(state.seed);
  $('#competitive').setAttribute('aria-checked', String(state.competitive));
}

function render() {
  renderField();
  if (network.active) network.drawSeats();
  else renderRoster();
  renderMuster();
  save();
}

function chooseNation(i, id) {
  if (network.inRoom) return network.choose(i, id);
  if (lesson.active) switchLesson(false);
  state.civs[i] = id;
  $(`.banner[data-seat="${i}"]`).outerHTML = banner(i);
  selectSeat(i);
  save();
}
const picker = createPicker(chooseNation);
const loadFolio = installFolio({ current: () => state.civs[0], choose: chooseNation });

const network = createNetwork({
  submit: send, live: !!host, esc, levels: LEVELS, picker, mapPrint, connect,
  maps: id => catalog.maps.find(m => m.id === id)?.displayName,
  guestLimit: () => maxSeats(catalog.maps),
  config: () => ({ templateId: map().id, mapSize: size().sizeTiles, seats: state.seats, seed: state.seed }),
  names: id => civ(id)?.displayName ?? '随机文明',
  crest: id => seal(id, 44),
  resetMap: render,
  restore() {
    if (single) {
      ({ state, reserve } = single);
      $('#seed').value = single.seedDraft;
      $('#seed').setAttribute('aria-invalid', String(single.invalid));
      $('#seed-note').hidden = !single.invalid;
    }
    single = null;
    render();
  },
  present(room) {
    clearTimeout(previewTimer);
    const { templateId, mapSize } = room.config;
    const m = catalog.maps.find(it => it.id === templateId);
    if (m) showField(m);
    else { showPlate(templateId || 'unknown'); $('#map-name').textContent = '联机对局'; }
    $('#table').classList.remove('surveying');
    $('#map-tile-count').textContent = scaleOf({ sizeTiles: mapSize });
    $('#net-map').textContent = roomDescription(room, m?.sizes.find(s => s.seats === room.seats.length));
  },
});
function connect(scope) {
  if (!catalog) return;
  if (lesson.active) switchLesson(false);
  if (network.active) return network.open(scope);
  previewField();
  const seed = $('#seed');
  single = { state, reserve, seedDraft: seed.value, invalid: seed.getAttribute('aria-invalid') === 'true' };
  seed.value = String(state.seed);
  seed.removeAttribute('aria-invalid');
  $('#seed-note').hidden = true;
  state = settle(state);
  reserve = { civs: [...reserve.civs], difficulties: [...reserve.difficulties], personas: [...reserve.personas] };
  $('#pending-notice').hidden = true;
  network.open(scope);
}

// ── Wiring ───────────────────────────────────────────────────────────────────────────────────────────
function switchLesson(active) {
  clearTimeout(previewTimer);
  $('#table').classList.remove('surveying');
  $('#pending-notice').hidden = $('#forecast').hidden = $('#map-question').hidden = true;
  lesson.show(active);
  if (active) showField(catalog.maps.find(m => m.id === lesson.settings.skeleton));
  else previewField();
}

function bind() {
  mountInkHints(document.body);
  inscribeModes($('.modes'));
  $('label[for=seed]').innerHTML = stamp('seed');
  $('.toggle-name').insertAdjacentHTML('afterbegin', stamp('scales'));
  $('#start').insertAdjacentHTML('beforeend', sortie);
  for (const mark of document.querySelectorAll('.meridian')) mark.innerHTML = compass;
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
  atlas.addEventListener('pointerleave', () => {
    const pinned = atlas.querySelector(':focus-visible');
    if (pinned) inspect(pinned); else previewField();
  });
  atlas.addEventListener('focusin', e => { if (e.target.matches(':focus-visible')) inspect(e.target); });
  atlas.addEventListener('focusout', e => { if (!atlas.contains(e.relatedTarget)) previewField(); });
  window.addEventListener('blur', () => { if (catalog) previewField(); });
  document.addEventListener('click', e => {
    const t = e.target.closest('button');
    if (!t || !catalog || t.closest('#picker, #network')) return;
    if (t.dataset.map) {
      reconfigure(t.dataset.map, state.seats);
      $('.atlas [aria-checked="true"]').focus();
    } else if (t.dataset.seats) {
      reconfigure(state.skeleton, Number(t.dataset.seats));
      $('.sizes [aria-checked="true"]').focus();
    } else if (t.dataset.pick) {
      selectSeat(+t.dataset.pick);
      if (!e.detail) $('#picker [aria-pressed=true]')?.focus({preventScroll:true});
    } else if (t.dataset.style && !network.active) {
      const i = Number(t.parentElement.dataset.persona);
      state.personas[i - 1] = t.dataset.style;
      selectPlan(t);
      save();
    } else if (t.dataset.level) tuneLevel(+t.dataset.level, 1);
    else if (t.dataset.tune) tuneLevel(+t.dataset.for, +t.dataset.tune);
    else if (t.id === 'reroll') {
      state.seed = rollSeed();
      seed.value = String(state.seed);
      seed.removeAttribute('aria-invalid');
      hint.hidden = true;
      t.classList.toggle('rolled');
      save();
    } else if (t.id === 'competitive') {
      state.competitive = !state.competitive;
      t.setAttribute('aria-checked', String(state.competitive));
      save();
    } else if (t.id === 'lan' || t.id === 'public') connect(t.id);
    else if (t.id === 'guided' && !network.active) switchLesson(true);
    else if (t.id === 'solo' && lesson.active) switchLesson(false);
    else if (t.id === 'solo' && network.active) network.back();
    else if (t.id === 'start') network.active ? network.begin() : start();
    else if (t.id === 'leave') network.active ? network.back(true) : send({ action: 'cancel' });
  });
  document.addEventListener('keydown', e => {
    if (e.defaultPrevented || e.isComposing || e.target instanceof HTMLInputElement) return;
    if ($('#chapters').open || $('#roster').open) return;
    if (e.key === 'Escape' && !e.repeat) {
      if (lesson.active) {
        switchLesson(false);
        $('#solo').focus();
      } else if ($('#table').classList.contains('surveying')) {
        previewField();
        if (atlas.contains(e.target)) atlas.querySelector('[aria-checked=true]')?.focus();
      } else if (network.active) network.back();
      else if (catalog) previewField();
    }
    const delta = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.matches('[data-map]')) {
      const ends = { Home: atlas.firstElementChild, End: atlas.lastElementChild };
      if (Object.hasOwn(ends, e.key)) { e.preventDefault(); ends[e.key].focus(); return; }
    }
    if (!delta) return;
    if (e.target.matches('[role=radio]')) {
      e.preventDefault();
      const group = [...e.target.parentElement.children];
      const next = group[(group.indexOf(e.target) + delta + group.length) % group.length];
      if (next.dataset.map) next.focus();
      else {
        next.click();
        if (next.dataset.style) next.focus();
      }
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
    if (e.isComposing) return;
    if (e.key === 'Escape') { e.stopPropagation(); seed.value = String(state.seed); }
    if (e.key === 'Escape' || (e.key === 'Enter' && valid())) seed.blur();
  });
  seed.addEventListener('blur', () => {
    // Keep the invalid draft visible until corrected, rerolled, or
    // explicitly reverted. Never launch with a silently different seed.
    if (!valid()) return;
    state.seed = Number(seed.value);
    seed.value = String(state.seed);
    seed.removeAttribute('aria-invalid');
    hint.hidden = true;
    save();
  });
}

function start(chapter) {
  const button = $('#start');
  if (button.disabled) return;
  if (!chapter && !lesson.active && $('#seed').getAttribute('aria-invalid') === 'true') {
    $('#seed').focus();
    return;
  }
  const notice = $('#pending-notice');
  notice.hidden = true;
  button.disabled = $('#lan').disabled = $('#public').disabled = true;
  $('#table').inert = true;
  button.querySelector('span').textContent = '出征';
  const { skeleton, seed, seats, competitive, civs, difficulties, personas } = state;
  send(chapter ? { action: 'challenge', id: chapter.id }
    : lesson.active ? { action: 'skirmish', guided: true, settings: lesson.settings }
    : { action: 'skirmish', settings: { skeleton, seed, seats, competitive, civs, difficulties, personas } });
  // A failed native launch reports back. Never auto-resend a launch.
  timer = setTimeout(() => retry(host ? '尚未进入对局，请重试。' : ''), host ? 12000 : 1600);
}
function retry(message) {
  chapters.retry();
  clearTimeout(timer);
  $('#table').inert = false;
  $('#start').disabled = $('#lan').disabled = $('#public').disabled = false;
  $('#start span').textContent = lesson.active ? '开始引导' : '开战';
  $('#pending-notice').textContent = message;
  $('#pending-notice').hidden = !message;
}

// Only the native host confirms a match exists. Leave the selected painting
// in place while its terrain, settlement and units reach the swap chain.
function deploy() {
  clearTimeout(timer);
  clearTimeout(previewTimer);
  const table = $('#table');
  table.inert = true;
  table.classList.remove('surveying');
  table.classList.add('deploying');
  if (!network.inRoom && !lesson.active) showField(map());
  chapters.depart();
  $('#departure').hidden = false;
}

function load(data) {
  chapters.load(data.challenges);
  catalog = { maps: data.maps, civilizations: data.civilizations };
  lesson.load(catalog);
  picker.load(catalog);
  activeSeat = 0;
  loadFolio(catalog);
  let saved = data.saved;
  if (!host) try { saved = JSON.parse(localStorage.getItem('empire.lobby') ?? 'null'); } catch { saved = null; }
  state = settle(saved);
  reserve = fit({ seats: maxSeats(catalog.maps) }, saved ?? state);
  render();
  // Only stagger the initial entrance. Changing the setup must not move a target.
  document.querySelectorAll('.banner').forEach(banner => banner.classList.add('hung'));
}

bind();
if (host) {
  // In the game window the lobby covers the whole client area, so every click and key is the page's.
  const cover = () => send({ type: 'regions', rects: [[0, 0, innerWidth, innerHeight].map(v => Math.round(v * devicePixelRatio))] });
  new ResizeObserver(cover).observe(document.body);
  observeDensity(host, cover);
  host.addEventListener('message', e => {
    if (e.data?.type === 'probe_ui') import('./field-proof.js').then(m => m.observeControls(send));
    if (e.data?.type === 'lobby') load(e.data);
    if (e.data?.type === 'deploying') deploy();
    if (e.data?.type === 'lan') network.receive(e.data.reply);
    if (e.data?.type === 'lobby_error' && !network.active) retry(e.data.message);
  });
  send({ type: 'ready' });
} else load(DEMO);
