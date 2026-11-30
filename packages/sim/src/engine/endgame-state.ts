import { MILLI_TILE, type CampaignDirective, type DiplomaticOffer, type PlayerId } from '@empire/contracts';
import { ENDGAME_RULES } from '../endgame-rules.js';
import type { SimEngine } from '../engine.js';
import type { StateHasher } from '@empire/math';
import type { SimPlayerState } from '../types.js';
import type { EngineState } from './engine-state.js';

export function incomingTerms(state: EngineState, recipient: PlayerId): DiplomaticOffer[] {
  const inbox: DiplomaticOffer[] = [];
  for (const offer of state.termsOffers.values()) {
    if (offer.toPlayerId === recipient) inbox.push({ ...offer, ...(offer.tribute && { tribute: { ...offer.tribute } }) });
  }
  return inbox.sort((a, b) => a.id - b.id);
}

/** A vassal follows an explicit directive first, otherwise the main front of the lord's field army.
 * Use the ally's issued march destinations and visible fighting positions, both reproducible from orders. */
export function overlordTheatre(engine: SimEngine, vassal: SimPlayerState): CampaignDirective | undefined {
  if (vassal.overlordId === undefined) return;
  const lord = engine.players.get(vassal.overlordId)!;
  if (lord.campaignDirective) return { ...lord.campaignDirective };
  const span = ENDGAME_RULES.sectorTiles * MILLI_TILE, columns = Math.ceil(engine.map.width * MILLI_TILE / span);
  const sectors = new Map<number, number>();
  for (const unit of engine.entities.roster.units) {
    if (unit.ownerId !== lord.playerId || unit.garrisonedInId !== undefined ||
        !engine.getDefForEntity(unit).tags.includes('military')) continue;
    const front = unit.attackMoveTarget ?? (unit.action === 'attacking' ? unit : undefined);
    if (!front || !engine.fog.isTileVisibleForPlayer(vassal.playerId, Math.floor(unit.x / MILLI_TILE), Math.floor(unit.y / MILLI_TILE))) continue;
    const sector = Math.floor(front.x / span) + columns * Math.floor(front.y / span);
    sectors.set(sector, (sectors.get(sector) ?? 0) + 1);
  }
  let front: number | undefined, votes = 0;
  for (const [sector, count] of sectors) {
    if (count > votes || (count === votes && sector < front!)) { front = sector; votes = count; }
  }
  if (front === undefined) return;
  return { kind: 'seize_hold', x: Math.min(engine.map.width * MILLI_TILE - 1, (front % columns + 0.5) * span),
    y: Math.min(engine.map.height * MILLI_TILE - 1, (Math.floor(front / columns) + 0.5) * span),
    radiusTiles: ENDGAME_RULES.sectorTiles, retreatLossPct: ENDGAME_RULES.campaignRetreatLossPct,
    avoidCastles: true, issuedTick: 0, initialArmyCount: 0 };
}

const resources = ['food', 'wood', 'gold', 'stone'] as const;

/** Hash active rules state, including the offer sequence after an inbox empties. */
export function hashEndgame(h: StateHasher, state: EngineState, players: ReadonlyMap<PlayerId, SimPlayerState>): void {
  if (state.nextTermsOfferId !== 1) {
    h.writeString('terms'); h.writeInt(state.nextTermsOfferId); h.writeInt(state.termsOffers.size);
    for (const offer of [...state.termsOffers.values()].sort((a, b) => a.id - b.id)) {
      for (const n of [offer.id, offer.fromPlayerId, offer.toPlayerId, offer.subjectId, offer.expiresTick]) h.writeInt(n);
      h.writeString(offer.kind); h.writeInt(offer.tributeRatePct ?? 0);
      h.writeInt(state.humanTermsOfferIds.has(offer.id) ? 1 : 0);
      for (const key of resources) h.writeInt(offer.tribute?.[key] ?? 0);
    }
  }
  for (const p of [...players.values()].sort((a, b) => a.playerId - b.playerId)) {
    if (!p.warWeariness && p.overlordId === undefined && p.lastHostileKillerId === undefined &&
        !p.truces?.size && !p.lastWarContact && !p.vassalTaxRemainders) continue;
    h.writeString('war'); h.writeInt(p.playerId); h.writeInt(p.warWeariness ?? 0);
    h.writeInt(p.overlordId ?? -1); h.writeInt(p.lastHostileKillerId ?? -1);
    const truces = [...(p.truces ?? [])].sort((a, b) => a[0] - b[0]);
    h.writeInt(truces.length);
    for (const [id, expiry] of truces) { h.writeInt(id); h.writeInt(expiry); }
    const contacts = Object.keys(p.lastWarContact ?? {}).map(Number).sort((a, b) => a - b);
    h.writeInt(contacts.length);
    for (const id of contacts) { h.writeInt(id); h.writeInt(p.lastWarContact![id]!); }
    for (const key of resources) h.writeInt(p.vassalTaxRemainders?.[key] ?? 0);
  }
}
