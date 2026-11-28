import { AGE_ORDER, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { game, registry } from '../app/game-state.js';

const capacities = new WeakMap<PlayerHudState, Map<string, number>>();

/** Transports publish their resolved capacity. Buildings and land carriers use the owner's visible research. */
export function seatCapacity(target: EntityRenderState): number {
  const snapshot = game.latestSnapshot;
  const authoritative = snapshot?.garrisonCapacities?.get(target.id);
  if (authoritative !== undefined) return authoritative;
  const def = registry.getEntity(target.defId);
  const base = def.garrison?.capacity ?? 0;
  const player = snapshot?.players.find(p => p.playerId === target.ownerId);
  if (!def.garrison || !player?.researchedTechIds.length) return base;
  let byDefinition = capacities.get(player);
  if (!byDefinition) capacities.set(player, byDefinition = new Map());
  const saved = byDefinition.get(def.id);
  if (saved !== undefined) return saved;
  const age = AGE_ORDER.indexOf(player.age);
  const research = player.researchedTechIds.map(id => registry.getTech(id))
    .sort((a, b) => AGE_ORDER.indexOf(a.age) - AGE_ORDER.indexOf(b.age) || a.id.localeCompare(b.id));
  let capacity = base;
  for (const tech of research) {
    for (const mod of tech.modifiers) {
      const { target: t, condition: c } = mod;
      if (mod.stat !== 'garrison.capacity' || (t.defIds?.length && !t.defIds.includes(def.id)) ||
          t.tags?.some(tag => !def.tags.includes(tag)) || t.notTags?.some(tag => def.tags.includes(tag)) ||
          (c?.minAge && age < AGE_ORDER.indexOf(c.minAge)) || (c?.maxAge && age > AGE_ORDER.indexOf(c.maxAge)) ||
          (c?.requiresTech && !player.researchedTechIds.includes(c.requiresTech))) continue;
      capacity = Math.max(0, Math.round(mod.op === 'add' ? capacity + mod.value : mod.op === 'mul' ? capacity * mod.value : mod.value));
    }
  }
  byDefinition.set(def.id, capacity);
  return capacity;
}
