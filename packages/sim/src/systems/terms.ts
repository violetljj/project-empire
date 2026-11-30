import type { DiplomaticOffer, SimCommand, TermsKind } from '@empire/contracts';
import { ENDGAME_RULES as rules } from '../endgame-rules.js';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { publicPowerRatings } from '../engine/power-rating.js';
import type { SimPlayerState } from '../types.js';
import { isHostile, releaseVassal, setRealmStance, swearFealty } from './diplomacy.js';
import { defeatPlayer, removeDefeatedAssets } from './victory.js';

type TermsCommand = Extract<SimCommand, { type: 'propose_terms' | 'respond_terms' | 'declare_independence' }>;

function eligible(state: EngineState, a: SimPlayerState, b: SimPlayerState, kind: TermsKind): boolean {
  if (state.gameOver || a === b || a.defeated || b.defeated || !(isHostile(a, b) || isHostile(b, a))) return false;
  return kind === 'surrender' || (!state.diplomacyLocked && a.overlordId === undefined && b.overlordId === undefined);
}

function resolve(engine: SimEngine, state: EngineState, offer: DiplomaticOffer, accepted: boolean): void {
  const otherId = offer.subjectId === offer.fromPlayerId ? offer.toPlayerId : offer.fromPlayerId;
  state.termsOffers.delete(offer.id);
  state.humanTermsOfferIds.delete(offer.id);
  state.pendingEvents.push({ type: 'terms_resolved', tick: engine.tick, offerId: offer.id, kind: offer.kind,
    subjectId: offer.subjectId, otherId, accepted });
  if (!accepted) return;
  const subject = engine.players.get(offer.subjectId)!, other = engine.players.get(otherId)!;
  switch (offer.kind) {
    case 'peace': {
      const gold = offer.tribute!.gold!;
      subject.resources.gold -= gold;
      other.resources.gold += gold;
      setRealmStance(engine, state, subject, other, 'neutral', true, engine.tick + rules.peaceTruceTicks);
      break;
    }
    case 'vassalage':
      swearFealty(engine, state, subject, other);
      break;
    case 'surrender':
      for (const resource of ['food', 'wood', 'gold', 'stone'] as const) {
        other.resources[resource] += subject.resources[resource];
        subject.resources[resource] = 0;
      }
      defeatPlayer(engine, state, subject, 'surrender', otherId);
      removeDefeatedAssets(engine, state);
      break;
  }
}

export function executeTermsCommand(engine: SimEngine, state: EngineState, player: SimPlayerState, cmd: TermsCommand): void {
  if (player.defeated || state.gameOver) return;
  if (cmd.type === 'declare_independence') {
    if (state.diplomacyLocked || player.overlordId === undefined) return;
    const lord = engine.players.get(player.overlordId)!;
    if ((lord.warWeariness ?? 0) < rules.independenceWeariness) return;
    const ratings = publicPowerRatings(engine);
    if (ratings.get(player.playerId)!.total * 100 > ratings.get(lord.playerId)!.total * rules.independencePowerPct)
      releaseVassal(engine, state, player, lord, 'enemy');
    return;
  }
  if (cmd.type === 'respond_terms') {
    const offer = state.termsOffers.get(cmd.offerId);
    if (!offer || offer.toPlayerId !== player.playerId) return;
    const sender = engine.players.get(offer.fromPlayerId)!, subject = engine.players.get(offer.subjectId)!;
    const funded = subject.resources.gold >= (offer.tribute?.gold ?? 0);
    resolve(engine, state, offer, cmd.accept && funded && offer.expiresTick > engine.tick &&
      eligible(state, player, sender, offer.kind));
    return;
  }
  const target = engine.players.get(cmd.targetPlayerId);
  if (!target || (cmd.subjectId !== player.playerId && cmd.subjectId !== target.playerId) ||
      !eligible(state, player, target, cmd.kind)) return;
  for (const offer of state.termsOffers.values()) {
    if ((offer.toPlayerId === target.playerId && offer.fromPlayerId === player.playerId) ||
        (offer.toPlayerId === player.playerId && offer.fromPlayerId === target.playerId)) return;
  }
  const subject = engine.players.get(cmd.subjectId)!;
  const offer: DiplomaticOffer = { id: state.nextTermsOfferId++, fromPlayerId: player.playerId,
    toPlayerId: target.playerId, kind: cmd.kind, subjectId: cmd.subjectId, expiresTick: engine.tick + rules.offerDurationTicks };
  if (cmd.kind === 'peace')
    offer.tribute = { gold: Math.min(rules.peaceTributeGoldCap, Math.floor(subject.resources.gold * rules.peaceTributeGoldPct / 100)) };
  if (cmd.kind === 'vassalage') offer.tributeRatePct = rules.vassalTaxPct;
  state.termsOffers.set(offer.id, offer);
  if (!player.isAI && !player.autopilotEnabled) state.humanTermsOfferIds.add(offer.id);
  state.pendingEvents.push({ type: 'terms_offered', tick: engine.tick, offer: structuredClone(offer) });
}

/** Tick boundaries expire cards even when nobody takes another diplomacy action. */
export function stepTerms(engine: SimEngine, state: EngineState): void {
  if (!state.termsOffers.size) return;
  // Entries are appended in monotonically increasing offer ID order, including after a saved game restore.
  for (const offer of state.termsOffers.values()) {
    if (engine.tick >= offer.expiresTick ||
        !eligible(state, engine.players.get(offer.fromPlayerId)!, engine.players.get(offer.toPlayerId)!, offer.kind))
      resolve(engine, state, offer, false);
  }
}
