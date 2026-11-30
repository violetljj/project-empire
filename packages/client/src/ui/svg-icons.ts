/** Generated monochrome stencils for interface controls and civilization crests. */
import type { EntityDef, TechDef } from '@empire/contracts';
import { generatedIcon, generatedUiArt, hasGeneratedIcon } from './generated-ui-art.js';

export type TechIconKey = 'techWeapons' | 'techArmor' | 'techEconomy' | 'techMining' | 'techFortification' | 'techNaval' | 'techImperial'
  | 'techLoom' | 'techWheelbarrow' | 'techHandCart';

const toolIcons = new Map<string, TechIconKey>([
  ['loom', 'techLoom'], ['wheelbarrow', 'techWheelbarrow'], ['hand_cart', 'techHandCart'],
]);

/** Classify by what the research changes, including named targets from content packs. */
export function techIconKey(tech: TechDef, entities: ReadonlyMap<string, EntityDef>, unique = false): TechIconKey {
  const tool = toolIcons.get(tech.id);
  if (tool) return tool;
  if (unique) return 'techImperial';
  const targets = new Set<string>();
  const addTarget = (id: string) => { for (const tag of entities.get(id)?.tags ?? []) targets.add(tag); };
  for (const { target } of tech.modifiers) {
    for (const tag of target.tags ?? []) targets.add(tag);
    for (const id of target.defIds ?? []) addTarget(id);
  }
  for (const id of tech.unlocksEntityIds) addTarget(id);
  if (tech.replacesEntity) addTarget(tech.replacesEntity.toId);
  if (targets.has('naval') || targets.has('ship') || tech.researchedAtIds.some(id => entities.get(id)?.tags.includes('dock'))) return 'techNaval';
  const changes = (prefix: string) => tech.modifiers.some(m => m.stat.startsWith(prefix));
  if (tech.modifiers.length && tech.modifiers.every(m =>
    m.stat === 'gatherer.gatherPerTickMilli.gold' || m.stat === 'gatherer.gatherPerTickMilli.stone')) return 'techMining';
  if (changes('gatherer.') || changes('resourceNode.') || targets.has('trade') || targets.has('farm')) return 'techEconomy';
  if (targets.has('defense') || targets.has('wall') || targets.has('building') && changes('health.')) return 'techFortification';
  if (changes('combat.') || tech.hooks.some(h => h.event === 'onAttackHit' || h.params.enableBallistics)) return 'techWeapons';
  if (changes('health.armorByClass.')) return 'techArmor';
  if (targets.has('villager') || targets.has('economic') || changes('cost.')) return 'techEconomy';
  if (targets.has('military')) return 'techWeapons';
  return 'techImperial';
}

export type HudIconKey =
  | 'prestige' | 'signalPin' | 'formationLine' | 'highGround' | 'forestCover' | 'ford' | 'fieldStakes' | 'icebound' | 'frost'
  | TechIconKey
  | 'multiplayer' | 'archives' | 'codex' | 'parade' | 'policy' | 'diplomacy'
  | 'food'
  | 'wood'
  | 'gold'
  | 'stone'
  | 'pop'
  | 'idle'
  | 'techTree'
  | 'lobby'
  | 'soundOn'
  | 'soundOff'
  | 'pause'
  | 'home'
  | 'dice'
  | 'close'
  | 'sword'
  | 'statAtk'
  | 'statRange'
  | 'shield'
  | 'pierceShield'
  | 'speed'
  | 'carry'
  | 'stop'
  | 'attackMove'
  | 'attackGround'
  | 'formationBox'
  | 'formationStaggered'
  | 'formationFlank'
  | 'ageUp'
  | 'research'
  | 'ecoTab'
  | 'techTab'
  | 'milTab'
  | 'stopTab'
  | 'helpBar'
  | 'lobbyBar'
  | 'gearBar'
  | 'boltSmall'
  | 'compass'
  | 'palette'
  | 'gear'
  | 'advisor' | 'regent' | 'shelter' | 'rebuild' | 'discard' | 'bell' | 'check' | 'garrison' | 'unload' | 'rally';

const controlAliases: Partial<Record<HudIconKey, string>> = {
  statAtk: 'sword', stopTab: 'stop', lobbyBar: 'lobby', gearBar: 'gear',
};
const identityIcons: Partial<Record<HudIconKey, string>> = {
  multiplayer: 'multiplayer', archives: 'archive', codex: 'encyclopedia', parade: 'gallery', diplomacy: 'diplomacy',
};
const researchIcons: Record<TechIconKey, string> = {
  techWeapons: 'forging', techArmor: 'plate_mail_armor', techEconomy: 'bullion_standard', techMining: 'gold_mining',
  techFortification: 'masonry', techNaval: 'shipwright', techImperial: 'age-imperial',
  techLoom: 'loom', techWheelbarrow: 'wheelbarrow', techHandCart: 'hand_cart',
};

export function hudIcon(key: HudIconKey, className = 'hud-svg', _instance?: string): string {
  const identity = identityIcons[key];
  if (identity) return generatedIcon('identity', identity, className);
  if (key === 'policy') return generatedUiArt('policy', 'edict', className);
  if (key in researchIcons) {
    const art = researchIcons[key as TechIconKey];
    return hasGeneratedIcon('technology', art) ? generatedIcon('technology', art, className) : generatedIcon('controls', 'research', className);
  }
  return generatedIcon('controls', controlAliases[key] ?? key, className);
}
export function getCivCrestSvg(civId: string, className = 'civ-crest-svg'): string {
  return hasGeneratedIcon('identity', civId) ? generatedIcon('identity', civId, className) : hudIcon('shield', className);
}
