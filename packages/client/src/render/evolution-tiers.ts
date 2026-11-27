import {
  AGE_ORDER, type AgeId, type EntityDef, type EntityRenderState, type PlayerHudState, type StatModifier, type TechDef,
} from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

interface Research {
  age: AgeId;
  ids: readonly string[];
  techs: TechDef[];
  equipment: Map<string, number>;
}

function sameIds(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

function changesEquipment(mod: StatModifier, def: EntityDef, research: Research): boolean {
  const { target, condition, stat } = mod;
  if (target.defIds?.length && !target.defIds.includes(def.id)) return false;
  if (target.tags?.some(tag => !def.tags.includes(tag)) || target.notTags?.some(tag => def.tags.includes(tag))) return false;
  if (condition?.minAge && AGE_ORDER.indexOf(research.age) < AGE_ORDER.indexOf(condition.minAge)) return false;
  if (condition?.maxAge && AGE_ORDER.indexOf(research.age) > AGE_ORDER.indexOf(condition.maxAge)) return false;
  if (condition?.requiresTech && !research.ids.includes(condition.requiresTech)) return false;
  return stat.startsWith('combat.') || stat.startsWith('health.armorByClass.') || stat === 'health.maxHp' ||
    stat === 'locomotion.speedMilliPerTick' || stat.startsWith('gatherer.');
}

/** Score completed equipment research once per owner and unit type. Building tiers
 * follow the observed entity age so an explored landmark keeps its last known look. */
export class EvolutionTiers {
  private readonly players = new Map<number, Research>();

  constructor(private readonly registry: ContentRegistry) {}

  research(players: readonly PlayerHudState[]): void {
    for (const player of players) {
      const prior = this.players.get(player.playerId);
      if (prior?.age === player.age && sameIds(prior.ids, player.researchedTechIds)) continue;
      // Resolve in era order so the final kit is independent of research or replay ordering.
      const techs: TechDef[] = [];
      for (const id of player.researchedTechIds) {
        const tech = this.registry.techs.get(id);
        if (tech) techs.push(tech);
      }
      techs.sort((a, b) => AGE_ORDER.indexOf(a.age) - AGE_ORDER.indexOf(b.age));
      this.players.set(player.playerId, { age: player.age, ids: player.researchedTechIds.slice(), techs, equipment: new Map() });
    }
  }

  tier(entity: EntityRenderState, def: EntityDef): number {
    const ageIndex = AGE_ORDER.indexOf(entity.age);
    if (entity.kind === 'building') return ageIndex;
    const ageFloor = Math.floor(ageIndex / 1.5);
    const research = this.players.get(entity.ownerId);
    if (!research) return ageFloor;

    let score = research.equipment.get(def.id);
    if (score === undefined) {
      score = 0;
      for (const tech of research.techs) {
        const namedUpgrade = tech.displayNameOverrides && Object.hasOwn(tech.displayNameOverrides, def.id);
        if (!namedUpgrade && !tech.modifiers.some(mod => changesEquipment(mod, def, research))) continue;
        // A single Castle/Imperial upgrade must read above that era's unupgraded
        // uniform. Earlier smithing or tool improvements can reach the same tier together.
        score = Math.max(score + 1, AGE_ORDER.indexOf(tech.age));
        if (score === 3) break;
      }
      research.equipment.set(def.id, score);
    }
    return Math.min(3, Math.max(ageFloor, score));
  }
}
