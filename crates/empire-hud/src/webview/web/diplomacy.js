import { openSheet } from './sheets.js';
// In: state.diplomacy = { weariness, power, overlordId?, locked, seats: [{ playerId, civ }], rivals: [{ playerId,
//       civId, civ, relation: war|peace|ally|vassal|overlord, weariness, power, defeated, overlordId? }],
//       offers: [{ id, from, civId, kind: peace|vassalage|surrender, theyYield, cede?: [regionId],
//       tribute?: [{ regionId, gold, seconds }], ratePct?, expiresTick }] },
//     state.regions = [{ id, name, captureTile: {x, y}, values: [{ kind }], ownerPlayerId?, controllerPlayerId?,
//       occupiedValuePermille?, capture?: { playerId?, progressPermille, contested } }],
//     state.actions with ids terms/{offerId}/{true|false} and terms/{playerId}/{peace|vassal|demand|yield|declare}.
// Out: {type:'action', actionId} and {type:'jump', x, y} in tiles.

import { embassy } from './embassy.js';
import { clock, fmt } from './realm-parts.js';

const TPS = 20;
const TRUCE_MINUTES = 8;
const OFFER_SECONDS = 30;   // GDD §1.1: terms lapse after 30 s
/** Held by force: someone controls it, someone else holds the title. */
export const occupied = g => g.ownerPlayerId != null && g.controllerPlayerId != null && g.ownerPlayerId !== g.controllerPlayerId;
const share = g => Math.round((g.occupiedValuePermille ?? 1000) / 10);
// A capture under way, by what it does: a title holder taking back an occupation, a march on someone's
// region, or troops settling an unheld one. "占领中" itself is kept for an occupation that has happened.
const verb = g => occupied(g) && g.capture.playerId === g.ownerPlayerId ? '收回'
  : (g.controllerPlayerId ?? g.ownerPlayerId) == null ? '进驻' : '攻占';

export function createDiplomacy({ esc, send, crest, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('realms-chip'), sheet = $('realms-sheet'), card = $('terms-card'), strips = $('capture-strips');
  let state = null;
  let shownOffer = 0, answered = new Set();

  const dip = () => state?.diplomacy;
  const audience = embassy({ sheet, esc, send, onLayout, truce: TRUCE_MINUTES, ticks: TPS });
  const regionName = id => state?.regions?.find(r => r.id === id)?.name ?? '某地区';
  // Peace stops attacks, not a merchant victory. Watch public clocks only.
  // Keep the buttons in place while the seconds change.
  const peaceRisk = id => `<small class="peace-risk" data-rival="${id}" hidden></small>`;
  function updatePeaceRisk(root) {
    for (const note of root.querySelectorAll('.peace-risk')) {
      const ticks = state.hegemony?.clocks?.find(c => c.playerId === Number(note.dataset.rival)
        && c.relation === 'enemy')?.economy;
      const show = Number.isFinite(ticks) && ticks <= TRUCE_MINUTES * 60 * TPS;
      const text = show ? `距对方经济称霸仅剩 ${clock(ticks)}` : '';
      if (note.textContent !== text) { note.textContent = text; note.hidden = !show; }
    }
  }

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
    if (!sheet.hidden && !e.target.closest('#realms-sheet, #realms-chip, #hud-alert-stack')) toggle(false);
  });

  // ── Terms sent to us ─────────────────────────────────────────────────────────────────────────────────
  function headline(o, who) {
    switch (o.kind) {
      case 'peace': return o.theyYield ? `${who}遣使求和` : `${who}提议停战`;
      case 'vassalage': return o.theyYield ? `${who}愿奉我为宗主` : `${who}要求我方称臣`;
      default: return o.theyYield ? `${who}请降` : `${who}劝我方投降`;
    }
  }
  function body(o) {
    switch (o.kind) {
      case 'peace': return `议和后双方停战 ${TRUCE_MINUTES} 分钟，期间不能再次宣战。`;
      case 'vassalage': return o.theyYield ? `对方与我结盟、随我征伐，收入的 ${o.ratePct ?? 15}% 上缴我方。`
        : `我方成为对方藩属，随其征伐，收入的 ${o.ratePct ?? 15}% 上缴对方。`;
      default: return o.theyYield ? '对方势力就此灭亡，其库存归我。' : '我方势力就此灭亡，对局以失败结束。';
    }
  }
  // The regional stakes, said from the side that gives them up.
  // An occupied region changing title is mostly a signature: say so on each one.
  function stakes(o) {
    const giver = o.theyYield ? '对方' : '我方';
    const taker = o.theyYield ? state.playerId : o.from;
    const rows = [];
    let gain = false;
    const ceded = id => {
      const g = state?.regions?.find(r => r.id === id);
      const held = g?.capture && occupied(g) && g.controllerPlayerId === taker;
      gain ||= held && o.theyYield;
      const note = !held ? '' : o.theyYield ? (share(g) < 100 ? `现产出 ${share(g)}%` : '我军占着') : '已被对方占着';
      return `<span class="stake">${esc(regionName(id))}${note ? `<i>${note}</i>` : ''}</span>`;
    };
    if (o.cede?.length) rows.push(`<div><dt>${giver}割让</dt><dd>${o.cede.map(ceded).join('')}</dd></div>`);
    if (o.tribute?.length) rows.push(`<div><dt>${giver}纳贡</dt><dd>${o.tribute.map(t =>
      `<span class="stake">${esc(regionName(t.regionId))}<i>每 ${t.seconds} 秒 ${fmt(t.gold)} 金</i></span>`).join('')}</dd></div>`);
    if (gain) rows.push('<p class="stakes-gain">签约后归属一并转来：产出恢复全额，不必再驻军。</p>');
    return rows.length ? `<dl class="terms-stakes">${rows.join('')}</dl>` : '';
  }

  function renderCard() {
    const offers = (dip()?.offers ?? []).filter(o => !answered.has(o.id)).sort((a, b) => b.id - a.id);
    const o = state?.outcome || state?.defeated ? null : offers[0];
    if (offers.length) chip.dataset.pending = ''; else delete chip.dataset.pending;
    if (!o) {
      if (!card.hidden) { card.hidden = true; shownOffer = 0; onLayout(); }
      return;
    }
    const left = Math.max(0, (o.expiresTick - (state.tick ?? 0)) / TPS);
    if (o.id !== shownOffer) {
      shownOffer = o.id;
      const who = dip().rivals.find(r => r.playerId === o.from)?.civ ?? '他国';
      card.dataset.tone = o.theyYield ? 'favour' : 'threat';
      // The lit answer is the one that keeps our standing: accept a yielding rival, refuse a threat.
      const [yes, no] = o.theyYield ? ['接受', '拒绝'] : [o.kind === 'surrender' ? '确认投降' : '屈从', '断然拒绝'];
      // Never put an answer button under the cursor as a new offer arrives.
      // Replacing the disclosure also seals a second offer after answering the first.
      card.innerHTML = `<details>
        <summary class="terms-seal"><span class="realm-crest">${crest(o.civId)}</span>
          <span id="terms-card-title" role="status">${esc(headline(o, who))}</span><time></time>
        </summary>
        <div class="terms-letter">
        <p class="terms-text">${body(o)}</p>${stakes(o)}
        ${o.kind === 'peace' ? peaceRisk(o.from) : ''}
        <div class="terms-foot">
          <button type="button" data-answer="true"${o.theyYield ? ' class="lit"' : ''}>${yes}</button>
          <button type="button" data-answer="false"${o.theyYield ? '' : ' class="lit"'}>${no}</button>
          <small class="terms-more"></small>
        </div></div></details>`;
      card.hidden = false;
      onLayout();
    }
    if (o.kind === 'peace') updatePeaceRisk(card);
    card.style.setProperty('--left', Math.min(1, left / OFFER_SECONDS).toFixed(3));
    card.querySelector('time').textContent = `${Math.ceil(left)} 秒`;
    card.querySelector('.terms-more').textContent = offers.length > 1 ? `另有 ${offers.length - 1} 份待复` : '';
  }
  card.addEventListener('click', e => {
    const b = e.target.closest('button[data-answer]');
    if (!b || !shownOffer || !b.closest('details[open]')) return;
    send({ type: 'action', actionId: `terms/${shownOffer}/${b.dataset.answer}` });
    answered.add(shownOffer);
    shownOffer = 0;
    renderCard();
  });

  // ── Regions changing hands: ours being taken first, then ours to take ─────────────────────────────────
  function renderStrips() {
    const me = state?.playerId;
    // What is at stake is control: an occupation of ours slipping back counts as a loss, and our own
    // title coming home as a gain.
    const live = (state?.regions ?? []).filter(g => g.capture?.progressPermille > 0 && !state?.outcome).map(g => {
      const mine = (g.controllerPlayerId ?? g.ownerPlayerId) === me;
      const ours = g.capture.playerId === me;
      return mine && !ours ? { g, tone: 'loss', text: verb(g) === '收回' ? `${g.name} 正被收回` : `${g.name} 告急` }
        : ours ? { g, tone: 'gain', text: `${verb(g)} ${g.name}` } : null;
    }).filter(Boolean).sort((a, b) => (a.tone === 'loss' ? -1 : 1) - (b.tone === 'loss' ? -1 : 1)).slice(0, 2);
    // Hold a live jump target through a moving progress bar. Only a
    // different destination gets a different button between down and up.
    let resized = strips.childElementCount !== live.length;
    while (strips.childElementCount > live.length) strips.lastElementChild.remove();
    live.forEach(({ g, tone, text }, i) => {
      const jump = `${g.captureTile.x},${g.captureTile.y}`;
      let button = strips.children[i];
      if (button?.dataset.jump !== jump) {
        const fresh = document.createElement('button');
        fresh.type = 'button';
        fresh.className = 'capture-strip hit';
        fresh.dataset.jump = jump;
        fresh.innerHTML = '\n        <span></span><b></b>';
        if (button) button.replaceWith(fresh);
        else strips.append(fresh);
        button = fresh;
        resized = true;
      }
      if (button.dataset.tone !== tone) button.dataset.tone = tone;
      button.style.setProperty('--fill', (g.capture.progressPermille / 1000).toFixed(3));
      const status = g.capture.contested ? '争夺中' : `${Math.round(g.capture.progressPermille / 10)}%`;
      const [label, value] = button.children;
      if (label.textContent !== text) { label.textContent = text; resized = true; }
      if (value.textContent !== status) { value.textContent = status; resized = true; }
    });
    if (resized) onLayout();
  }
  strips.addEventListener('click', e => {
    const b = e.target.closest('[data-jump]');
    if (b) { const [x, y] = b.dataset.jump.split(',').map(Number); send({ type: 'jump', x: x + .5, y: y + .5 }); }
  });

  return {
    render(next) {
      state = next;
      chip.toggleAttribute('hidden', !dip());
      if (!dip()) { card.toggleAttribute('hidden', true); shownOffer = 0; if (!sheet.hidden) toggle(false); return; }
      const live = new Set(dip().offers.map(o => o.id));
      answered = new Set([...answered].filter(id => live.has(id)));
      audience.render(state);
      renderCard();
      renderStrips();
    },
    dismiss: audience.dismiss,
    close: () => { if (!sheet.hidden) toggle(false); },
    isOpen: () => !sheet.hidden,
  };
}
