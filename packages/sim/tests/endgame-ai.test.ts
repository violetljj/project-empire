import type { CampaignDirective, DiplomaticOffer, DiplomaticPersonality, PlayerView, RivalDiplomacyView, SimCommand, VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { expect, it } from 'vitest';
import { DIFFICULTIES, OrderBudget } from '../src/ai/ai-context.js';
import { DiplomacyAgent, diplomacyObservations, type DiplomacyObservation } from '../src/ai/diplomacy-agent.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civId = BASE_CONTENT_PACK.civilizations[0]!.id;
const rival: RivalDiplomacyView = { playerId: 1, team: 1, civId, age: 'castle', defeated: false, ourStance: 'enemy',
  theirStance: 'enemy', score: 1, power: 1000, warWeariness: 60 };
function unit(defId: string, id: number): VisibleEntityView {
  return { defId, id, ownerId: 0, x: 7500, y: 7500, hp: 100, maxHp: 100, action: 'idle' };
}
const initial: PlayerView = { tick: 0, age: 'castle', playerId: 0, civId, exploredRatio: 0,
  resources: { food: 100, wood: 100, gold: 0, stone: 0 }, population: 1, populationCap: 10, mapWidth: 48, mapHeight: 48,
  otherPlayers: [rival], ownEntities: [unit('town_center', 1)], visibleEnemies: [], visibleResources: [] };
type Observation = NonNullable<DiplomacyObservation[typeof diplomacyObservations]>;
function decide(ownPower: number, warWeariness: number, options: { view?: Partial<PlayerView>; facts?: Partial<Observation>;
  personality?: DiplomaticPersonality; agent?: DiplomacyAgent } = {}): SimCommand[] {
  const view = { ...initial, ...options.view,
    [diplomacyObservations]: { ownPower, warWeariness, visibleAttackers: [], ...options.facts } };
  const budget = new OrderBudget(view, DIFFICULTIES.standard, []);
  (options.agent ?? new DiplomacyAgent()).run({ view, budget, defs: registry.entities }, options.personality ?? 'guardian');
  return budget.commands;
}
const propose = (kind: DiplomaticOffer['kind']) =>
  ({ type: 'propose_terms', playerId: 0, targetPlayerId: 1, subjectId: 0, kind });

it('uses strict power ratios and inclusive weariness thresholds, even in a duel', () => {
  expect(decide(450, 100)).toEqual([]);
  expect(decide(449, 59)).toEqual([]);
  expect(decide(449, 60)).toEqual([propose('peace')]);
  expect(decide(300, 75)).toEqual([propose('peace')]);
  expect(decide(299, 75)).toEqual([propose('vassalage')]);
  expect(decide(549, 50, { personality: 'mercantile' })).toEqual([propose('peace')]);
  expect(decide(350, 70, { personality: 'vengeful' })).toEqual([]);
});

it('losing the last center permits fealty, but surrender needs the last producer gone and high exhaustion', () => {
  const outpost = { ownEntities: [unit('barracks', 1)] };
  expect(decide(900, 0, { view: outpost })).toEqual([propose('vassalage')]);
  expect(decide(900, 100, { view: { ...outpost, diplomacyLocked: true } })).toEqual([]);
  const locked = { ownEntities: [unit('house', 1)], diplomacyLocked: true };
  expect(decide(900, 89, { view: locked })).toEqual([]);
  expect(decide(900, 90, { view: locked })).toEqual([propose('surrender')]);
});

it.each([['peace', 549, 50], ['vassalage', 399, 65], ['surrender', 900, 80]] as const)(
  'replies to human %s demands with a ten-point concession; the same AI demand is refused', (kind, power, weariness) => {
    const offer: DiplomaticOffer = { id: 7, kind, fromPlayerId: 1, toPlayerId: 0, subjectId: 0, expiresTick: 600 };
    const facts = { incomingOffers: [offer] };
    const view = kind === 'surrender' ? { ownEntities: [unit('house', 1)] } : {};
    const respond = (accept: boolean) => [{ type: 'respond_terms', playerId: 0, offerId: 7, accept }];
    expect(decide(power, weariness, { facts, view })).toEqual(respond(false));
    expect(decide(power, weariness, { facts: { ...facts, humanOffererIds: new Set([1]) }, view })).toEqual(respond(true));
    const voluntary = { ...offer, subjectId: 1 };
    expect(decide(power, weariness, { facts: { incomingOffers: [voluntary] }, view })).toEqual(respond(true));
  });

it('keeps its lord’s diplomacy until strict independence criteria are reached', () => {
  const other = { ...rival, playerId: 2, power: 4000 };
  const facts = { overlordId: 1 }, view = { otherPlayers: [{ ...rival, ourStance: 'ally', theirStance: 'ally' } as const, other] };
  expect(decide(1250, 85, { view, facts })).toEqual([]);
  expect(decide(1251, 85, { view, facts })).toEqual([{ type: 'declare_independence', playerId: 0 }]);
  expect(decide(1251, 85, { view: { otherPlayers: [{ ...rival, warWeariness: 59 }, other] }, facts })).toEqual([]);
});

it('fields its contingent in the lord’s designated theatre even when the lord commands a much larger army', () => {
  const order: CampaignDirective = { kind: 'seize_hold', x: 30000, y: 30000, radiusTiles: 5, retreatLossPct: 35,
    avoidCastles: false, issuedTick: 0, initialArmyCount: 75 };
  const view = { ...initial, ownEntities: [unit('town_center', 1), unit('spearman', 2)], population: 1,
    campaignDirective: { ...order, x: 15000, y: 15000 },
    [diplomacyObservations]: { ownPower: 800, warWeariness: 0, visibleAttackers: [], overlordId: 1, overlordCampaign: order } };
  const commands = new HierarchicalAIController('standard', registry).decide(view);
  expect(commands).toEqual(expect.arrayContaining([expect.objectContaining({ type: 'attack_move', entityIds: [2],
    target: { x: order.x, y: order.y } })]));
});
