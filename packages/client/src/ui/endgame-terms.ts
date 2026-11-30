/**
 * Endgame terms in the interface (GDD §1.1): the "终局条款" actions in the diplomacy roster and the card
 * that presents terms other nations send us. The simulation decides whether terms are possible and accepted;
 * this module only frames the choice and sends `propose_terms` / `respond_terms` / `declare_independence`.
 */
import { SIM_TPS, type DiplomaticOffer, type PlayerHudState, type RenderSnapshot, type SimCommand, type TermsKind } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { getCivCrestSvg } from './svg-icons.js';
import './endgame-terms.css';

type Send = (command: SimCommand) => void;

/** What we ask of a rival; the subject is us for peace, them for vassalage and surrender. */
export const TERM_ACTIONS: readonly { kind: TermsKind; label: string; tip: string; subject: 'self' | 'them' }[] = [
  { kind: 'peace', label: '议和', tip: '提议停战 8 分钟；对方厌战越深越可能接受', subject: 'self' },
  { kind: 'vassalage', label: '索取称臣', tip: '要求对方成为藩属：结为同盟、随我征伐，并上缴 15% 收入', subject: 'them' },
  { kind: 'surrender', label: '劝降', tip: '要求对方投降：其势力灭亡，库存归我', subject: 'them' },
];

export function termsFieldset(): string {
  return `<fieldset class="dip-actions dip-terms-actions" data-terms-field hidden>
    <legend class="dip-legend-row"><span>终局条款</span><span class="dip-weariness"></span></legend>
    <div class="dip-choices">${TERM_ACTIONS.map(a =>
      `<button type="button" data-terms="${a.kind}" data-tip-title="${a.label}" data-tip="${a.tip}"><span>${a.label}</span></button>`).join('')}</div>
  </fieldset>`;
}

export function selfTermsMarkup(): string {
  return `<fieldset class="dip-actions dip-terms-actions" data-independence hidden>
    <legend class="dip-legend-row"><span>藩属</span><span class="dip-overlord"></span></legend>
    <div class="dip-choices" style="grid-template-columns:minmax(0,1fr)">
      <button type="button" data-independence-btn data-tip-title="宣布自立" data-tip="断绝宗主关系并转为敌对">宣布自立</button>
    </div>
  </fieldset>`;
}

const hostile = (a: PlayerHudState, b: PlayerHudState) =>
  a.diplomacy?.[String(b.playerId)] === 'enemy' || b.diplomacy?.[String(a.playerId)] === 'enemy';

export function wearinessLabel(player: PlayerHudState): string {
  const w = player.warWeariness;
  return w === undefined || w <= 0 ? '' : `厌战 ${w}${w >= 60 ? ' · 民心浮动' : ''}`;
}

/** Enable the terms that make sense against this rival right now. */
export function updateTermsRow(row: HTMLElement, viewer: PlayerHudState | undefined, player: PlayerHudState,
  canAct: boolean, locked: boolean): void {
  const field = row.querySelector<HTMLElement>('[data-terms-field]');
  if (!field) return;
  const atWar = !!viewer && hostile(viewer, player);
  const ourVassal = player.overlordId === viewer?.playerId;
  field.hidden = !viewer || player.defeated || ourVassal || (!atWar && !player.warWeariness);
  row.querySelector('.dip-weariness')!.textContent = wearinessLabel(player);
  for (const btn of field.querySelectorAll<HTMLButtonElement>('button[data-terms]')) {
    const kind = btn.dataset.terms as TermsKind;
    // Locked rules (classic conquest) keep only surrender; every term needs an open war.
    btn.disabled = !canAct || !atWar || player.defeated || (locked && kind !== 'surrender') || !!viewer?.overlordId;
  }
}

export function updateSelfRow(row: HTMLElement, viewer: PlayerHudState, players: PlayerHudState[], canAct: boolean,
  registry: ContentRegistry): void {
  const field = row.querySelector<HTMLElement>('[data-independence]');
  if (!field) return;
  const lord = viewer.overlordId !== undefined ? players.find(p => p.playerId === viewer.overlordId) : undefined;
  field.hidden = !lord;
  if (lord) row.querySelector('.dip-overlord')!.textContent = `宗主：${registry.civilizations.get(lord.civId)?.displayName ?? lord.name}`;
  field.querySelector<HTMLButtonElement>('button')!.disabled = !canAct;
}

export function termsCommand(button: HTMLButtonElement, playerId: number, targetPlayerId: number): SimCommand | undefined {
  if (button.hasAttribute('data-independence-btn')) return { type: 'declare_independence', playerId } as SimCommand;
  const action = TERM_ACTIONS.find(a => a.kind === button.dataset.terms);
  if (!action) return undefined;
  return { type: 'propose_terms', playerId, targetPlayerId, kind: action.kind,
    subjectId: action.subject === 'self' ? playerId : targetPlayerId } as SimCommand;
}

/** "苍穹汗国 请求议和" — phrased from the receiver's side. */
export function offerHeadline(offer: DiplomaticOffer, sender: string): string {
  const theyYield = offer.subjectId === offer.fromPlayerId;
  switch (offer.kind) {
    case 'peace': return theyYield ? `${sender} 遣使求和` : `${sender} 提议停战`;
    case 'vassalage': return theyYield ? `${sender} 愿奉我为宗主` : `${sender} 要求我方称臣`;
    case 'surrender': return theyYield ? `${sender} 请降` : `${sender} 劝我方投降`;
  }
}

export function offerTerms(offer: DiplomaticOffer): string {
  const theyYield = offer.subjectId === offer.fromPlayerId;
  const names = { food: '食', wood: '木', gold: '金', stone: '石' } as const;
  const tribute = (Object.keys(names) as (keyof typeof names)[]).filter(k => (offer.tribute?.[k] ?? 0) > 0)
    .map(k => `${names[k]} ${offer.tribute![k]}`).join('、');
  switch (offer.kind) {
    case 'peace': return `双方停战 8 分钟${tribute ? `，${theyYield ? '对方' : '我方'}献上 ${tribute}` : ''}。`;
    case 'vassalage': return theyYield
      ? `对方与我结为同盟、随我征伐，每次入账的 ${offer.tributeRatePct ?? 15}% 上缴我方。`
      : `我方成为对方藩属，随其征伐，并上缴 ${offer.tributeRatePct ?? 15}% 收入。`;
    case 'surrender': return theyYield ? '对方势力就此灭亡，其库存归我。' : '我方势力就此灭亡，库存归对方所有。';
  }
}

/** The card that presents terms sent to us; one at a time, newest first. */
export class TermsOfferCard {
  private readonly root = document.createElement('section');
  private shownId = 0;

  constructor(private readonly registry: ContentRegistry, private readonly send: Send, host: HTMLElement) {
    this.root.id = 'terms-offer';
    this.root.hidden = true;
    this.root.setAttribute('role', 'alertdialog');
    this.root.setAttribute('aria-labelledby', 'terms-offer-title');
    host.append(this.root);
    this.root.addEventListener('click', event => {
      const btn = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('button[data-answer]') : null;
      if (!btn || !this.shownId) return;
      const playerId = Number(this.root.dataset.playerId);
      this.send({ type: 'respond_terms', playerId, offerId: this.shownId, accept: btn.dataset.answer === 'accept' } as SimCommand);
      this.root.hidden = true;
      this.shownId = 0;
    });
  }

  reset(): void { this.root.hidden = true; this.shownId = 0; }

  update(viewer: PlayerHudState | undefined, snapshot: RenderSnapshot, canAct: boolean): void {
    const offer = canAct ? viewer?.incomingOffers?.slice().sort((a, b) => b.id - a.id)[0] : undefined;
    if (!offer || !viewer) { this.root.hidden = true; this.shownId = 0; return; }
    const secs = Math.max(0, Math.ceil((offer.expiresTick - snapshot.tick) / SIM_TPS));
    if (offer.id !== this.shownId) {
      const sender = snapshot.players.find(p => p.playerId === offer.fromPlayerId);
      const name = sender ? this.registry.civilizations.get(sender.civId)?.displayName ?? sender.name : '他国';
      const theyYield = offer.subjectId === offer.fromPlayerId;
      this.root.dataset.tone = theyYield ? 'favour' : 'threat';
      this.root.dataset.playerId = String(viewer.playerId);
      this.root.innerHTML = `
        <div class="terms-crest">${sender ? getCivCrestSvg(sender.civId) : ''}</div>
        <div class="terms-body">
          <h2 id="terms-offer-title"></h2>
          <p class="terms-text"></p>
          <div class="terms-actions">
            <button type="button" data-answer="accept">${theyYield ? '接受' : '屈从'}</button>
            <button type="button" data-answer="reject">${theyYield ? '拒绝' : '断然拒绝'}</button>
            <span class="terms-clock"></span>
          </div>
        </div>`;
      this.root.querySelector('h2')!.textContent = offerHeadline(offer, name);
      this.root.querySelector('.terms-text')!.textContent = offerTerms(offer);
      this.shownId = offer.id;
      this.root.hidden = false;
    }
    const clock = this.root.querySelector('.terms-clock')!;
    const label = `${secs} 秒内答复`;
    if (clock.textContent !== label) clock.textContent = label;
  }
}
