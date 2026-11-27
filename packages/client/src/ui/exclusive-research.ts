import type { EntityRenderState, PlayerHudState, TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

/** A specialization is reserved as soon as any of this player's workshops queues it. */
export function exclusiveChoices(registry: ContentRegistry, player: PlayerHudState, entities: readonly EntityRenderState[]): Map<string, TechDef> {
  const choices = new Map<string, TechDef>();
  function reserve(id: string): void {
    const tech = registry.techs.get(id);
    if (tech?.exclusiveGroup) choices.set(tech.exclusiveGroup, tech);
  }
  for (const id of player.researchedTechIds) reserve(id);
  for (const entity of entities) {
    if (entity.ownerId !== player.playerId || entity.action === 'dead' || !entity.productionQueue) continue;
    for (const item of entity.productionQueue) if (item.kind === 'tech') reserve(item.id);
  }
  return choices;
}

export function exclusiveLock(tech: TechDef, choices: ReadonlyMap<string, TechDef>, researched: readonly string[]): string {
  const choice = tech.exclusiveGroup && choices.get(tech.exclusiveGroup);
  if (!choice || choice.id === tech.id) return '';
  return `已互斥锁定 · ${researched.includes(choice.id) ? '已研发' : '正在研发'}「${choice.displayName}」`;
}
