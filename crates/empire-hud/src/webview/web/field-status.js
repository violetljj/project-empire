import { ageName, civName, mountDial } from './court.js';
import { ticksPerSecond } from './race-reading.js';
import { createStock } from './stock.js';
import { hudIcon, RESOURCE_ZH } from './field-subjects.js';

const goods = Object.keys(RESOURCE_ZH);
const seconds = state => Math.floor((state.tick ?? 0) / ticksPerSecond(state));

export function createTopBar({ $, put, toast, onOrder }) {
  const setDial = mountDial($('match-clock'));
  const renderStock = createStock({ resources: RESOURCE_ZH, hudIcon, put, toast });
  const count = $('res-pop'), pop = count.closest('.population');
  const group = $('speed-group');
  group.addEventListener('click', onOrder);

  // Keep the five speeds in place while picking. Reordering on each host
  // echo used to put a different multiplier under a second quick click.
  const rates = group.querySelector('.speed-rates');
  const speeds = Array.from(group.querySelectorAll('.speed-btn'), button => [button, Number(button.dataset.speed)]);
  function pinRate() {
    if (!rates.querySelector('[data-anchor]')) rates.querySelector('.active')?.setAttribute('data-anchor', '');
  }
  function releaseRate() {
    if (!rates.matches(':hover,:has(:focus-visible)')) rates.querySelector('[data-anchor]')?.removeAttribute('data-anchor');
  }
  rates.addEventListener('pointerenter', pinRate);
  rates.addEventListener('pointerleave', releaseRate);
  rates.addEventListener('focusin', e => { if (e.target.matches(':focus-visible')) pinRate(); });
  rates.addEventListener('focusout', () => queueMicrotask(releaseRate));

  function roomControls({ host: leader, connected }, state) {
    leader = leader && connected !== false;
    group.dataset.room = leader ? 'host' : 'guest';
    group.toggleAttribute('data-offline', connected === false);
    group.setAttribute('aria-label', connected === false ? '断线前流速' : leader ? '房主控制对局流速' : '当前流速，由房主控制');
    for (const [button, value] of speeds) {
      button.hidden = ![0, 1, 2].includes(value);
      button.disabled = !leader;
      button.removeAttribute('data-anchor');
    }
    if (state) renderSpeed(state);
  }

  function renderSpeed(state) {
    // A host that publishes no speed cannot change it: no control rather than a dead one.
    group.hidden = typeof state.speed !== 'number';
    if (group.hidden) return;
    group.setAttribute('role', 'group');
    for (const [button, value] of speeds) {
      const on = value === 0 ? !!state.paused : Math.abs(value - state.speed) < 1e-3;
      if (value === 0) {
        // For a guest this is a readout, not a promise that they can resume.
        // A changing action label is not an aria-pressed toggle.
        const target = group.dataset.room === 'host' ? '所有玩家的对局' : state.review ? '回看' : '对局';
        const label = group.hasAttribute('data-offline') ? '已断开，不能控制对局'
          : button.disabled ? (on ? '全局已暂停，等待房主继续' : '对局进行中，由房主控制')
          : (on ? '已暂停，继续' : '暂停') + target;
        if (button.getAttribute('aria-label') !== label) {
          button.setAttribute('aria-label', label);
          button.removeAttribute('aria-pressed');
          button.innerHTML = hudIcon(on && !button.disabled ? 'resume' : 'pause');
        }
      }
      if (button.classList.contains('active') !== on) {
        button.classList.toggle('active', on);
        if (value !== 0) button.setAttribute('aria-pressed', String(on));
      }
    }
  }

  function render(state, previous) {
    const r = state.resources ?? {};
    for (const k of goods) {
      if (!previous || previous.resources?.[k] !== r[k]) put($(`res-${k}`), String(r[k] ?? 0));
    }
    renderStock(state);
    put(count, `${state.population}/${state.populationCap}`);
    const remaining = state.populationCap - state.population;
    pop.classList.toggle('capped', remaining <= 0);
    pop.classList.toggle('near-cap', remaining > 0 && remaining <= 2);
    put($('age-badge'), ageName(state, state.age));
    put($('civ-badge'), civName(state));
    const s = seconds(state);
    if (!previous || previous.civId !== state.civId || seconds(previous) !== s) setDial(s, state.civId);
    if (!previous || previous.speed !== state.speed || previous.paused !== state.paused || previous.review !== state.review) renderSpeed(state);
  }
  return { render, roomControls };
}

// Idle buttons and the population count share one focus and hover path.
export function createIdleRail({ $, put, onOrder }) {
  const rail = $('idle-rail');
  rail.addEventListener('click', onOrder);
  const idleCall = $('idle-call');
  idleCall.firstElementChild.innerHTML = hudIcon('idle');
  idleCall.addEventListener('click', onOrder);
  // Keep the hover path open across any special measures below population.
  const population = $('res-pop').closest('.population');
  const citizens = population.closest('.citizens');
  population.addEventListener('pointerenter', () => citizens.classList.add('inspect-idle'));
  citizens.addEventListener('pointerleave', () => citizens.classList.remove('inspect-idle'));
  population.addEventListener('focus', () => {
    if (population.matches(':focus-visible')) citizens.classList.add('tab-idle');
  });
  citizens.addEventListener('focusout', e => {
    if (e.relatedTarget !== population && !rail.contains(e.relatedTarget)) citizens.classList.remove('tab-idle');
  });

  return function renderIdle(state) {
    if (rail.hidden !== !state.idle) rail.hidden = !state.idle;
    const tabIndex = rail.hidden ? -1 : 0;
    if (population.tabIndex !== tabIndex) population.tabIndex = tabIndex;
    const waiting = state.idle?.villagers ?? 0;
    idleCall.toggleAttribute('hidden', !waiting || !!state.observing || !!state.review);
    if (!state.idle) return;
    for (const [id, count] of [['vil', state.idle.villagers], ['mil', state.idle.military]]) {
      const button = $(`btn-idle-${id}`);
      const action = (state.actions ?? []).find(a => a.id === button.dataset.id);
      put($(`idle-${id}-count`), String(count));
      button.classList.toggle('has-idle', count > 0);
      button.toggleAttribute('disabled', !action?.enabled);
      const title = `${button.getAttribute('aria-label')} · 当前空闲 ${count}${action?.hotkey ? ` (${action.hotkey})` : ''}`;
      if (button.title !== title) button.title = title;
      if (id === 'vil' && !idleCall.hidden) {
        put(idleCall.lastElementChild, String(count));
        idleCall.toggleAttribute('disabled', !action?.enabled);
        if (idleCall.title !== title) {
          idleCall.title = title;
          idleCall.setAttribute('aria-label', title);
        }
      }
    }
  };
}
