import type { EntityDef } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';

/** A settled town can turn surplus stone into income or cover an approach with a
 * permanent battery. Count foundations too, so one purchase never starts a tower spree. */
export function capitalWorks(frame: AIFrame, existing: ReadonlySet<string>): EntityDef | undefined {
  const { view, workers, budget } = frame;
  if (!frame.rules.microDepth || workers.length < 4 || (view.age !== 'castle' && view.age !== 'imperial')) return;
  const stock = budget.funds;
  const crewFood = frame.defs.get(workers[0]!.defId)?.cost?.food ?? 0;
  const houseWood = frame.buildings.find(d => d.tags.includes('house'))?.cost?.wood ?? 0;
  const matureEconomy = view.age === 'imperial' && stock.food >= 500 && stock.wood >= 400 && stock.gold >= 200;
  const castle = frame.buildings.find(d => d.tags.includes('castle'));
  const castleReserve = view.age === 'castle' && castle && !existing.has(castle.id) ? castle.cost?.stone ?? 0 : 0;
  let treasury: EntityDef | undefined, bastion: EntityDef | undefined;
  let income = 0, protection = 0;
  for (const def of frame.buildings) {
    const cost = def.cost;
    if (!cost || frame.uniqueBuildings.has(def.id) || !budget.canAfford(cost) ||
        stock.food - cost.food < 2 * crewFood || stock.wood - cost.wood < houseWood) continue;
    const spareStone = stock.stone >= cost.stone + Math.max(100, Math.ceil(cost.stone / 2));
    if (!spareStone && !matureEconomy) continue;
    const aura = def.buildingAura;
    const gold = aura?.passiveGoldPer40Ticks ?? 0;
    if (gold > 0) {
      const yieldScore = 10 * gold + (aura?.miningGatherPct ?? 0);
      if (yieldScore > income) { treasury = def; income = yieldScore; }
    }
    if (!def.tags.includes('defense') || def.tags.includes('castle') || !def.combat ||
        stock.stone - cost.stone < castleReserve) continue;
    const armor = def.health?.armorByClass.pierce ?? 0;
    if (armor < 4) continue;
    const range = Math.max(0, ...def.combat.weapons.map(w => w.maxRangeMilli));
    const score = (def.health?.maxHp ?? 0) + 100 * armor + Math.trunc(range / 10);
    if (score > protection) { bastion = def; protection = score; }
  }
  if (treasury && !existing.has(treasury.id)) return treasury;
  if (bastion && !existing.has(bastion.id)) return bastion;
}
