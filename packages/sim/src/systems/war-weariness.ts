import type { EntityDef, ResourceType } from '@empire/contracts';
import { ENDGAME_RULES as rules } from '../endgame-rules.js';
import type { SimEngine } from '../engine.js';
import { publicPowerRatings } from '../engine/power-rating.js';
import type { SimPlayerState } from '../types.js';
import { isHostile } from './diplomacy.js';

/** Losses are recorded for combat casualties, never for a wall replacement or voluntary demolition. */
export function recordWarLoss(owner: SimPlayerState, def: EntityDef): void {
  let loss = 0;
  if (def.kind === 'unit') loss = def.populationCost * rules.wearinessPerPopulation;
  else if (def.kind === 'building') {
    loss = def.tags.includes('town_center') ? rules.townCenterLossWeariness : rules.buildingLossWeariness;
  }
  if (loss) owner.warWeariness = Math.min(rules.maxWeariness, (owner.warWeariness ?? 0) + loss);
}

export function noteWarContact(attacker: SimPlayerState, defender: SimPlayerState, tick: number): void {
  if (attacker.defeated || defender.defeated || !(isHostile(attacker, defender) || isHostile(defender, attacker))) return;
  (attacker.lastWarContact ??= {})[defender.playerId] = tick;
  (defender.lastWarContact ??= {})[attacker.playerId] = tick;
}

export function stepWarWeariness(engine: SimEngine): void {
  if ((engine.tick + 1) % rules.wearinessIntervalTicks) return;
  let ratings: ReturnType<typeof publicPowerRatings> | undefined;
  for (const player of engine.players.values()) {
    if (player.defeated || (!player.warWeariness && !player.lastWarContact)) continue;
    let atWar = false, underPressure = false;
    for (const rival of engine.players.values()) {
      if (rival.defeated || rival === player || !(isHostile(player, rival) || isHostile(rival, player))) continue;
      atWar = true;
      const hit = player.lastWarContact?.[rival.playerId];
      if (hit === undefined || engine.tick - hit >= rules.wearinessIntervalTicks) continue;
      ratings ??= publicPowerRatings(engine);
      if (ratings.get(rival.playerId)!.total > ratings.get(player.playerId)!.total) underPressure = true;
    }
    const current = player.warWeariness ?? 0;
    if (underPressure) player.warWeariness = Math.min(rules.maxWeariness, current + rules.pressureWeariness);
    else if (!atWar && current) player.warWeariness = Math.max(0, current - rules.peaceRecovery);
    player.lastWarContact = undefined;
  }
}

/** Apply tax only to gathered cargo and its harvest bonuses. Carry fractional shares across deposits. */
export function creditHarvest(players: ReadonlyMap<number, SimPlayerState>, owner: SimPlayerState,
  type: ResourceType, amount: number): void {
  if (!amount) return;
  const lord = owner.overlordId === undefined ? undefined : players.get(owner.overlordId);
  let tax = 0;
  if (lord && !lord.defeated) {
    const remainders = owner.vassalTaxRemainders ??= {};
    const share = amount * rules.vassalTaxPct + (remainders[type] ?? 0);
    tax = Math.floor(share / 100);
    remainders[type] = share % 100;
    lord.resources[type] += tax;
  }
  owner.resources[type] += amount - tax;
}
