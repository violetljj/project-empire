import { medal } from './field-icons.js';
import { createEstimate, reserveWarning } from './street.js';
import { tradeReceipt } from './duties.js';
import { orderEffect, orderKey } from './orders.js';
import { ageName, era, oathName } from './court.js';
import { branchGifts } from './charter-vista.js';
import { altarQueue, branchCost, redemptionTip } from './realm-start.js';
import { commandSubject, costHtml, hudIcon, RESOURCE_ZH, shortfall } from './field-subjects.js';

const elsewhere = new Set(['terms', 'cancel_train', 'workplace']);
const isAdvance = action => action.kind === 'advance_age';

// The age tile stands for all the ways to the next age: one price, enabled when any of them is.
function ageTile(state, ages) {
  if (!ages.length) return null;
  const { id: target, branch } = commandSubject(ages[0]);
  const tribute = branch === 'temple' ? ages[0].label : null;
  return { id: 'age', target, cost: ages[0].cost, enabled: ages.some(a => a.enabled),
    tribute, label: tribute ? '献贡加层' : `晋升${ageName(state, target)}`, hotkey: ages.find(a => a.hotkey)?.hotkey };
}

// Keep a tooltip, the age chooser and keyboard paging on the same live deck.
// The host still owns every order, including speed changes and idle selection.
export function createCommands({ $, esc, putHtml, placeAbove, pulse, orders, current, research, send, live, dismissLayer }) {
  const card = $('command-grid'), tooltip = $('cmd-tooltip'), chooser = $('age-chooser');
  let tipButton, overTile;

  function render(rosterOrders) {
    const state = current();
    // Workplace and squad-specific orders already live on their dossier rows.
    const actions = state.observing || state.review ? [] : (state.actions ?? []).filter(a =>
      !elsewhere.has(a.kind) && !a.id.startsWith('select/') && !rosterOrders.has(a.id));
    const ages = actions.filter(isAdvance);
    const replaced = orders.update(actions, ageTile(state, ages), state);
    if (tipButton && replaced) {
      const next = card.querySelector('.build-site:hover');
      if (next && next.dataset.id === tipButton.dataset.id) {
        tipButton = next;
        next.setAttribute('aria-describedby', tooltip.id);
      } else hideTip();
    }
    // Even with stable controls, quotes and the open chooser depend on current
    // prices, requirements, research and our progress towards victory.
    refreshTip();
    if (!chooser.hidden) {
      if (ages.length && card.querySelector('[data-age-open]')) renderAgeChooser();
      else closeAgeChooser();
    }
  }

  // One card per branch, advancing in place or by raising its landmark.
  function renderAgeChooser() {
    const state = current();
    const ages = (state.actions ?? []).filter(isAdvance);
    if (!ages.length) return closeAgeChooser();
    const { id: target, branch: route } = commandSubject(ages[0]);
    const temple = route === 'temple';
    const price = costHtml(ages[0].cost, state.resources);
    const progress = state.mechanics?.ageProgress;
    const measure = progress?.sources?.length === 1 && progress.sources[0].kind === 'prosperity' ? '繁荣度' : '晋升进度';
    const fee = temple ? '贡品' : '晋升费用';
    const requirement = price ? `<span data-ink="${fee}" role="img" aria-label="${fee}">${hudIcon('carry')}</span>${price}${shortfall(ages[0].cost, state.resources)}`
      : progress?.targetAge === target ? `<span tabindex="0" role="img" data-ink="${measure}" aria-label="${measure}">${hudIcon('laurel')}</span><b>${progress.current}/${progress.threshold}</b>` : '';
    const action = (a, text) => `<button type="button" class="age-act${a.id.endsWith('/landmark') ? ' landmark' : ''}" data-id="${esc(a.id)}"${a.enabled ? '' : ' aria-disabled="true"'}>${hudIcon(a.id.endsWith('/landmark') ? 'home' : 'ageUp')}${esc(text)}</button>`;
    const branches = ages.filter(a => !a.id.endsWith('/landmark')).map(a => {
      const landmark = ages.find(l => l.id === a.id + '/landmark');
      const branch = commandSubject(a).branch;
      const name = branch ? oathName(state, branch, a.label.split('・')[1] ?? a.label) : ageName(state, target);
      const rewards = branchGifts(state, target, branch, esc);
      const alternative = temple && !a.enabled ? altarQueue(state) : branchCost(state, target, branch, landmark);
      return `<section class="age-branch">${!branch && name === ageName(state, target) ? '' : `<strong class="age-branch-name">${esc(name)}</strong>`}
      ${rewards}
      ${alternative ? `<small class="age-cost-line">${esc(alternative)}</small>` : ''}
      <div class="age-acts">${action(a, temple ? '确认献贡' : '就地晋升')}${landmark ? action(landmark, landmark.label) : ''}</div></section>`;
    }).join('');
    putHtml(chooser, `<header class="age-head"><span class="age-mark">${medal(temple ? 'castle' : 'crown')}</span>
      <h3>${temple ? '神殿加层 · ' : ''}${esc(ageName(state, target))} · ${era(target)}</h3>
      <button type="button" class="age-close" aria-label="收起" data-age-close>${hudIcon('close')}</button></header>
    ${requirement ? `<div class="age-price">${requirement}</div>` : ''}
    <div class="age-branches">${branches}</div>`);
  }
  function chooseAdvancement() {
    // The advisor can be followed while the production desk is on its build page.
    orders.revealSubject();
    const tile = card.querySelector('[data-age-open]');
    if (tile) openAgeChooser(tile);
    else $('age-line').click();
  }
  function openAgeChooser(tile) {
    renderAgeChooser();
    hideTip();
    chooser.hidden = false;
    placeAbove(chooser, tile, $('command-panel'));
    tile.classList.add('active');
  }
  function closeAgeChooser() {
    chooser.hidden = true;
    document.querySelector('[data-age-open].active')?.classList.remove('active');
  }
  function dismissAge() {
    if (chooser.hidden) return false;
    const returnFocus = chooser.contains(document.activeElement);
    closeAgeChooser();
    if (returnFocus) card.querySelector('[data-age-open]')?.focus({ preventScroll: true });
    return true;
  }

  function releaseTip() {
    if (tipButton?.matches('.build-site')) estimate.clear();
    tipButton?.removeAttribute('aria-describedby');
  }
  function hideTip() {
    releaseTip();
    tipButton = null;
    tooltip.classList.add('hidden');
  }
  function refreshTip() {
    if (tipButton) showTip(tipButton);
  }
  function showTip(button) {
    const state = current();
    if (!button.isConnected || button.closest('.order-fan[hidden]') || !chooser.hidden || !$('tech-index').hidden || state?.matchEnded) return hideTip();
    const actions = state?.actions ?? [];
    const action = button.hasAttribute('data-age-open') ? ageTile(state, actions.filter(isAdvance))
      : actions.find(a => a.id === button.dataset.id);
    if (!action) return hideTip();
    const moved = tipButton !== button;
    if (moved) {
      releaseTip();
      tipButton = button;
      button.setAttribute('aria-describedby', tooltip.id);
    }
    const build = action.kind === 'build';
    tooltip.classList.toggle('estimate', build);
    const content = build ? estimate.quote(action, state) : orderTip(action, state);
    const changed = putHtml(tooltip, content);
    if (!changed && !moved) return;
    tooltip.classList.remove('hidden');
    // Clear the category row above the street and any taller stack of orders.
    placeAbove(tooltip, button, button.closest('.order-fan') ?? card, $('vil-build-tabs'));
  }
  function blockedOrder(action, state) {
    if (state.observing) return '观战中，不能下令';
    if (action.id === 'order/stop') return '暂无可停止的行动';
    const note = (action.tribute && altarQueue(state)) || state.orderNotes?.[action.id];
    const progress = action.id === 'age' && state.mechanics?.ageProgress;
    const reason = progress && progress.current < progress.threshold
      ? `晋升进度 ${progress.current}/${progress.threshold}` : note;
    const requirement = reason && `<span class="age-short">${esc(reason)}</span>`;
    return [requirement, shortfall(action.cost, state.resources)].filter(Boolean).join('　') || '暂不可用';
  }
  function orderTip(action, state) {
    if (action.id.startsWith('exchange/')) {
      const receipt = tradeReceipt(action, state, RESOURCE_ZH, cost => shortfall(cost, state.resources));
      if (receipt) return receipt;
    }
    const effect = action.tribute ?? redemptionTip(state, action.id) ?? orderEffect(action.id)
      ?? (action.kind === 'research' && research(commandSubject(action)?.id));
    const hotkey = orderKey(action);
    const key = hotkey && action.enabled ? `<kbd class="cmd-tip-key">${esc(hotkey)}</kbd>` : '';
    const price = costHtml(action.cost, state.resources);
    const cost = price ? `<div class="tip-cost">${price}${key}</div>` : '';
    const description = effect ? `<div class="tip-desc">${esc(effect)}</div>` : '';
    const pressed = tipButton.getAttribute('aria-pressed') === 'true';
    const why = pressed || action.enabled ? '' : `<div class="tip-desc">${blockedOrder(action, state)}</div>`;
    const lookup = live && !state.observing && !action.enabled && action.kind === 'research'
      ? '<div class="tip-desc">点击在图志中追查前置</div>' : '';
    const risk = action.kind === 'train' || action.kind === 'research' ? reserveWarning(action, state) : '';
    return `<strong>${esc(action.label)}${price ? '' : key}</strong>${description}${why}${lookup}${cost}${risk}`;
  }

  const estimate = createEstimate({ card, hudIcon, esc, refresh: showTip });
  // WebView can hold a normal mouseover for a compositor frame. Use the
  // earliest hit for the quote, never for orders. One render per button edge,
  // not per sample (including travel across the SVG inside a single button).
  function followTip(e) {
    if (e.buttons) return;
    const button = e.target.closest('.cmd-btn, .build-site');
    if (button === overTile) return;
    overTile = button;
    if (button) showTip(button); else hideTip();
  }
  card.addEventListener('pointerrawupdate', followTip, { passive: true });
  card.addEventListener('mouseover', followTip);
  card.addEventListener('focusin', e => {
    if (e.target.matches(':is(.cmd-btn, .build-site):focus-visible')) showTip(e.target);
  });
  card.addEventListener('focusout', hideTip);
  card.addEventListener('mouseleave', () => { overTile = null; hideTip(); });
  window.addEventListener('blur', hideTip);
  window.addEventListener('resize', hideTip);
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || e.isComposing || e.repeat) return;
    hideTip();
    if (!dismissLayer()) return;
    e.preventDefault();
    e.stopPropagation();
  }, true);
  document.addEventListener('pointerdown', e => {
    if (!chooser.hidden && !e.target.closest('#age-chooser, [data-age-open]')) closeAgeChooser();
  });

  function onOrder(e) {
    const state = current();
    if (state?.observing || state?.review) return;
    const age = e.target.closest('[data-age-open]');
    if (age) return chooser.hidden ? openAgeChooser(age) : closeAgeChooser();
    if (e.target.closest('[data-age-close]')) return closeAgeChooser();
    const button = e.target.closest('[data-id]');
    if (!button || button.getAttribute('aria-disabled') === 'true') return;
    if (button.matches('.build-site, .order-fan .cmd-btn')) hideTip();
    // A click can move focus off the previous quote after pointerover.
    // Keep the current lot under inspection while its price changes.
    if (button.dataset.id.startsWith('exchange/') && button.matches(':hover, :focus-visible')) showTip(button);
    send({ type: 'action', actionId: button.dataset.id });
    if (button.matches('.cmd-btn:not(.quote), .build-site')) pulse(button, [
      { color: 'var(--gold)' }, { color: 'var(--bright)' },
    ], 125);
    if (button.closest('#age-chooser')) closeAgeChooser();
  }
  $('orders-dock').addEventListener('click', onOrder);
  chooser.addEventListener('click', onOrder);

  function reset() {
    hideTip();
    closeAgeChooser();
    orders.reset();
  }
  return { render, reset, onOrder, chooseAdvancement, dismissAge, hideTip, refreshTip };
}
