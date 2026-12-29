import { seatTitle } from './court.js';
import { openSheet } from './sheets.js';
// In: state.diplomacy = { weariness, power, overlordId?, locked, seats: [{ playerId, civ }], rivals: [{ playerId,
//       civId, civ, relation: war|peace|ally|vassal|overlord, ourAlly, theirAlly, weariness, power, defeated, overlordId? }],
//       offers: [{ id, from, civId, kind: peace|vassalage|surrender, theyYield, cede?: [regionId],
//       tribute?: [{ regionId, gold, ticks }], ratePct?, expiresTick }] },
//     state.regions = [{ id, name, captureTile: {x, y}, values: [{ kind }], ownerPlayerId?, controllerPlayerId?,
//       occupiedValuePermille?, capture?: { playerId?, progressPermille, contested } }],
//     state.actions with ids terms/{offerId}/{true|false} and terms/{playerId}/{peace|vassal|demand|yield|declare|ally|neutral}.
// Out: {type:'action', actionId} and {type:'jump', x, y} in tiles.

import { medal } from './field-icons.js';
import { engraving } from './engraving.js';
import { createFronts } from './fronts.js';
import { embassy } from './embassy.js';
import { allianceChange, treatyTime, exchange, treatyRows, peaceReading, decisionText, fealtyDecision } from './treaty.js';

/** Held by force: someone controls it, someone else holds the title. */
export const occupied = g => g.ownerPlayerId != null && g.controllerPlayerId != null && g.ownerPlayerId !== g.controllerPlayerId;
export function createDiplomacy({ esc, send, crest, onLayout, report = () => {} }) {
  const $ = id => document.getElementById(id);
  const chip = $('realms-chip'), sheet = $('realms-sheet'), card = $('terms-card'), strips = $('capture-strips');
  let state = null;
  let shownOffer = null, signature = '', seenReceipts;
  const pending = new Map();
  const dip = () => state?.diplomacy;
  const audience = embassy({ sheet, esc, send, onLayout });

  function toggle(open = sheet.hidden) {
    sheet.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) {
      audience.open(state);
      openSheet(sheet, chip);
    }
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  document.addEventListener('pointerdown', e => {
    if (!sheet.hidden && !e.target.closest('#realms-sheet, #realms-chip, #hud-alert-stack, #terms-card')) toggle(false);
  });

  // ── Terms sent to us ─────────────────────────────────────────────────────────────────────────────────
  function headline(o, who) {
    switch (o.kind) {
      case 'peace': return who + (o.theyYield ? '求和' : '提议停战');
      case 'vassalage': return who + (o.theyYield ? '请求称臣' : '要求我方称臣');
      default: return who + (o.theyYield ? '请降' : '劝我方投降');
    }
  }
  function body(o, finalBond) {
    switch (o.kind) {
      case 'peace': return `停战 ${treatyTime(state).duration}，期间不得宣战`;
      case 'vassalage': {
        const role = o.theyYield ? '对方称臣' : '我方称臣';
        const war = finalBond ? '' : '，随宗主出征';
        const tax = o.ratePct == null ? '' : `，上缴 ${o.ratePct}% 采集收入`;
        return role + war + tax;
      }
      default: return o.theyYield ? '对方退出战局，库存归我方' : '我方退出战局，库存归对方';
    }
  }

  function activeLetters() {
    return (dip()?.offers ?? []).filter(o => o.expiresTick > (state.tick ?? 0))
      .sort((a, b) => a.expiresTick - b.expiresTick || a.id - b.id);
  }

  function renderCard() {
    const offers = activeLetters();
    const o = state?.outcome || state?.defeated ? null : offers.find(o => o.id === shownOffer) ?? offers[0];
    // An overture has no expiry or binding terms. Point to the embassy,
    // never present it as one of the timed, payable peace letters.
    const invited = !state.outcome && !state.defeated && !state.review && !state.observing &&
      dip().rivals.some(r => r.theirAlly && !r.ourAlly && !r.defeated &&
        state.actions?.some(a => a.id === `terms/${r.playerId}/ally` && a.enabled));
    chip.toggleAttribute('data-pending', !!o || invited);
    const label = o ? '列国 · 有国书待复' : invited ? '列国 · 有国家愿意结盟' : '列国';
    if (chip.getAttribute('aria-label') !== label) chip.setAttribute('aria-label', label);
    if (chip.dataset.ink !== label) chip.dataset.ink = label;
    if (!o) {
      if (!card.hidden) { card.hidden = true; card.replaceChildren(); onLayout(); }
      shownOffer = null;
      signature = '';
      return;
    }
    const { tps, offer } = treatyTime(state);
    const left = o.expiresTick - (state.tick ?? 0);
    const lands = exchange(state, o);
    // Never re-use a pressed button for a different offer, or sign the
    // former interpretation after a province is lost to fog.
    const finalBond = fealtyDecision(dip(), o);
    const text = body(o, finalBond);
    const readOnly = !!(state.review || state.observing);
    const who = seatTitle(dip(), o.from, dip().rivals.find(r => r.playerId === o.from)?.civ ?? '他国');
    const next = JSON.stringify([o, who, lands, text, finalBond, readOnly]);
    if (signature !== next) {
      const reopen = shownOffer === o.id && card.querySelector('details')?.open;
      shownOffer = o.id;
      signature = next;
      const peace = o.kind === 'peace';
      const yes = peace ? '签订和约' : o.theyYield ? o.kind === 'surrender' ? '接受投降' : '接纳藩属'
        : o.kind === 'surrender' ? '确认投降' : finalBond ? '称臣并认负' : '确认称臣';
      const severe = !o.theyYield && !peace;
      card.dataset.tone = severe ? 'threat' : 'treaty';
      const mark = peace ? 'laurel' : severe ? 'lowerFlag' : 'scroll';
      card.innerHTML = `<details>
        <summary class="terms-seal">
          <span class="realm-crest">${crest(o.civId)}</span>
          <span id="terms-card-title" role="status">${esc(headline(o, who))}</span>
          <time data-ink="答复时限" aria-label="答复时限"></time>
        </summary>
        <div class="terms-letter">
          <div class="terms-copy" role="group" aria-label="条款与影响">
            <p class="terms-text">${medal(peace ? 'peace' : o.kind === 'vassalage' ? 'crown' : 'banner')}${esc(text)}</p>${treatyRows(o, lands, esc)}
            <small class="peace-risk" hidden><strong></strong><span></span><span></span></small>
          </div>
          <div class="terms-foot">
            <button type="button" data-answer="true" aria-label="${yes}" data-offer="${o.id}">${engraving('controls',mark)}${yes}</button>
            <button type="button" data-answer="false" aria-label="拒绝" data-offer="${o.id}">${engraving('controls','close')}拒绝</button>
            <button type="button" class="terms-more" hidden></button>
          </div>
          <small class="terms-pending" role="status" hidden></small>
        </div>
      </details>`;
      if (reopen) card.querySelector('details').open = true;
      card.hidden = false;
      onLayout();
    }
    const set = (el, value) => {
      if (el.textContent === value && el.hidden === !value) return;
      el.textContent = value;
      el.hidden = !value;
      onLayout();
    };
    const { intro, races, change } = o.kind === 'peace' ? peaceReading(state, o.from, lands)
      : { races: [], change: finalBond };
    const warning = card.querySelector('.peace-risk');
    warning.hidden = !races.length && !change;
    warning.classList.toggle('decisive', !!finalBond);
    set(warning.firstElementChild, races.length ? intro : '');
    set(warning.children[1], races.join('　'));
    set(warning.lastElementChild, change);
    card.toggleAttribute('data-urgent', left <= 5 * tps);
    card.style.setProperty('--left', offer ? Math.min(1, left / offer).toFixed(3) : '0');
    const until = letter => Math.ceil((letter.expiresTick - (state.tick ?? 0)) / tps);
    const seconds = until(o);
    const time = card.querySelector('time');
    set(time, `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`);
    time.setAttribute('aria-label', `答复时限 ${seconds} 秒`);
    const more = card.querySelector('.terms-more');
    const urgent = offers[0] !== o && offers[0].expiresTick < o.expiresTick
      ? `　最早到期 ${until(offers[0])} 秒` : '';
    set(more, offers.length < 2 ? '' : `下一封　${offers.indexOf(o) + 1} / ${offers.length}${urgent}`);
    const waiting = !readOnly && pending.has(o.id);
    card.querySelector('.terms-foot').hidden = readOnly && offers.length < 2;
    const stale = waiting && state.tick - pending.get(o.id) >= 4 * tps;
    set(card.querySelector('.terms-pending'), !waiting ? '' : stale
      ? '答复尚未确认，请核对连接或重试' : '答复已送出，等待确认');
    for (const b of card.querySelectorAll('[data-answer]')) {
      b.hidden = readOnly;
      b.disabled = readOnly || (waiting && !stale);
    }
  }
  card.addEventListener('toggle', onLayout, true);
  card.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b || b.disabled || !b.closest('details[open]')) return;
    const offers = activeLetters();
    const index = offers.findIndex(o => o.id === shownOffer);
    if (index < 0) return;
    if (b.classList.contains('terms-more')) {
      shownOffer = offers[(index + 1) % offers.length].id;
      renderCard();
      card.querySelector('.terms-more')?.focus({ preventScroll: true });
      return;
    }
    if (state.review || state.observing || document.body.classList.contains('archive-read-only')) return;
    if (b.dataset.offer !== String(shownOffer) || !b.dataset.answer) return;
    pending.set(shownOffer, state.tick);
    send({ type: 'action', actionId: `terms/${shownOffer}/${b.dataset.answer}` });
    renderCard();
  });

  function receiveLetters() {
    const receipts = dip()?.receipts ?? [];
    const ids = new Set(receipts.map(r => r.id));
    for (const r of receipts) {
      if (seenReceipts && !seenReceipts.has(r.id)) report({ kind: 'treaty', tick: r.tick, text: decisionText(dip(), r) });
    }
    seenReceipts = ids;
    for (const id of pending.keys()) {
      if (dip().offers.some(o => o.id === id && o.expiresTick > state.tick)) continue;
      if (!ids.has(id)) report({ kind: 'treaty', text: '国书已撤下，未收到答复确认' });
      pending.delete(id);
    }
  }

  const renderStrips = createFronts(strips, { send, onLayout });
  return {
    render(next, reset = false) {
      if (reset || state?.playerId !== next.playerId || next.tick < state?.tick) {
        pending.clear();
        seenReceipts = undefined;
        signature = '';
        shownOffer = null;
        if (!sheet.hidden) toggle(false);
      } else if (dip() && next.diplomacy && !next.observing && !next.review && !next.matchEnded) {
        for (const rival of next.diplomacy.rivals) {
          const before = dip().rivals.find(r => r.playerId === rival.playerId);
          const change = allianceChange(before, rival);
          if (!change) continue;
          const name = seatTitle(next.diplomacy, rival.playerId, rival.civ);
          report({ kind: 'treaty', tick: next.tick, text: name + ' · ' + change });
        }
      }
      state = next;
      chip.toggleAttribute('hidden', !dip());
      if (!dip()) {
        card.hidden = true;
        card.replaceChildren();
        renderStrips(null, true);
        signature = '';
        shownOffer = null;
        if (!sheet.hidden) toggle(false);
        return;
      }
      receiveLetters();
      audience.render(state);
      renderCard();
      renderStrips(state, reset);
    },
    dismiss() {
      const letter = card.querySelector('details[open]');
      if (!letter || card.hidden) return audience.dismiss();
      const returnFocus = letter.contains(document.activeElement);
      letter.open = false;
      if (returnFocus) letter.querySelector('summary').focus({ preventScroll: true });
      onLayout();
      return true;
    },
    close: () => { if (!sheet.hidden) toggle(false); },
    isOpen: () => !sheet.hidden,
  };
}
