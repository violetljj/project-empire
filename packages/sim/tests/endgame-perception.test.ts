import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { diplomacyObservations, type DiplomacyObservation } from '../src/ai/diplomacy-agent.js';
import { SimEngine } from '../src/engine.js';
import { generateStarterMap } from '../src/mapgen/starter-map.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function match() {
  const seed = 216;
  return new SimEngine(registry, { seed,
    map: generateStarterMap({ seed, templateId: 'open_plains', width: 64, height: 64, playerCount: 3 }),
    players: Array.from(registry.civilizations.keys()).slice(0, 3).map((civId, playerId) => ({
      civId, playerId, team: playerId, colorIndex: playerId, isAI: false, name: String(playerId),
    })),
  });
}
const facts = (sim: SimEngine, id: number) => (sim.getPlayerView(id) as DiplomacyObservation)[diplomacyObservations]!;

it('publishes HUD national power and weariness, with an isolated inbox for each recipient', () => {
  const sim = match();
  sim.players.get(0)!.warWeariness = 61;
  sim.step([{ type: 'propose_terms', playerId: 0, targetPlayerId: 1, subjectId: 0, kind: 'peace' }]);
  const hash = sim.computeStateHash();
  const other = sim.getRenderSnapshot(2);
  expect(other.events.some(e => e.type === 'terms_offered')).toBe(false);
  expect(other.players.find(p => p.playerId === 1)?.incomingOffers).toBeUndefined();
  expect(sim.getPlayerView(2).otherPlayers?.find(p => p.playerId === 0)).toMatchObject({
    power: other.players.find(p => p.playerId === 0)!.powerRating!.total, warWeariness: 61,
  });
  const recipient = sim.getIncrementalRenderSnapshot(1).snapshot;
  const event = recipient.events.find(e => e.type === 'terms_offered')!;
  event.offer.tribute!.gold = 9999;
  recipient.players.find(p => p.playerId === 1)!.incomingOffers![0]!.tribute!.gold = 8888;
  expect(facts(sim, 1).incomingOffers?.[0]?.tribute?.gold).toBeLessThan(8888);
  expect(facts(sim, 1).humanOffererIds?.has(0)).toBe(true);
  expect(sim.computeStateHash()).toBe(hash);
});

it('relays the observed front of the lord’s army until an explicit campaign takes precedence', () => {
  const sim = match();
  sim.step([{ type: 'propose_terms', playerId: 1, targetPlayerId: 0, subjectId: 1, kind: 'vassalage' }]);
  sim.step([{ type: 'respond_terms', playerId: 0, offerId: 1, accept: true }]);
  const start = sim.map.playerStarts[0]!;
  const troop = sim.spawnEntityAtTile('militia', 0, start.tileX + 1, start.tileY, true);
  troop.attackMoveTarget = { x: 35_000, y: 40_500 };
  expect(facts(sim, 1).overlordCampaign).toMatchObject({ kind: 'seize_hold', x: 36_000, y: 44_000 });
  expect(facts(sim, 2).overlordCampaign).toBeUndefined();
  sim.step([{ type: 'set_campaign_directive', playerId: 0, directive: { kind: 'defend_zone', x: 9000, y: 7500 } }]);
  expect(facts(sim, 1).overlordCampaign).toMatchObject({ kind: 'defend_zone', x: 9000, y: 7500 });
});
