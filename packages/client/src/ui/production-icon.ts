import type { AgeId, ArchStyleId, ProductionQueueItemView, TechDef, TurretUpgradeId } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import { assets, registry } from '../app/game-state.js';
import { hudIcon, techIconKey, type HudIconKey } from './svg-icons.js';
import { eraArtKey, technologyArtKey, technologyLineArtMarkup } from './technology-icon-art.js';
import { commandSubjectIcon } from './command-icon-art.js';

export type ProductionSubject = { kind: ProductionQueueItemView['kind'] | 'turret' | 'building'; id: string };
export type ProductionIcon = { url?: string; glyph: HudIconKey; artKey?: string };
type IconSources = { registry: ContentRegistry; assets: Pick<AssetManager, 'getIconUrl'> };

type ResearchArt = { glyph: HudIconKey; subjectId?: string };
const researchArt = new WeakMap<ContentRegistry, WeakMap<TechDef, ResearchArt>>();
const resources = [
  ['food', 'prop_carry_food'], ['wood', 'prop_carry_wood'], ['gold', 'gold_mine'], ['stone', 'stone_mine'],
] as const;

function researchSubject(tech: TechDef, registry: ContentRegistry): ResearchArt {
  let cache = researchArt.get(registry);
  if (!cache) { cache = new WeakMap(); researchArt.set(registry, cache); }
  const cached = cache.get(tech);
  if (cached) return cached;
  const unique = [...registry.civilizations.values()].some(civ => civ.uniqueTechIds.includes(tech.id));
  const result: ResearchArt = { glyph: techIconKey(tech, registry.entities, unique) };
  const affected = resources.filter(([resource]) =>
    tech.modifiers.some(modifier => modifier.stat === 'gatherer.gatherPerTickMilli.' + resource));
  const farm = tech.modifiers.some(({ stat, target }) => stat.startsWith('resourceNode.') &&
    (target.tags?.includes('farm') || target.defIds?.some(id => registry.entities.get(id)?.tags.includes('farm'))));
  if (tech.replacesEntity) result.subjectId = tech.replacesEntity.toId;
  else if (tech.unlocksEntityIds.length === 1) result.subjectId = tech.unlocksEntityIds[0];
  else if (farm) { result.subjectId = 'farm'; result.glyph = 'food'; }
  else if (affected.length === 1) {
    const [resource, artId] = affected[0]!;
    result.subjectId = artId;
    result.glyph = resource;
  } else if (affected.length === 2 && affected.every(([resource]) => resource === 'gold' || resource === 'stone')) {
    result.glyph = 'techMining';
  } else {
    // Named unit upgrades such as Veteran Spearman show the unit they actually improve.
    const targets = new Set(tech.modifiers.flatMap(modifier => modifier.target.defIds ?? []));
    if (targets.size === 1 && tech.modifiers.every(modifier => modifier.target.defIds?.length === 1)) {
      result.subjectId = [...targets][0];
    }
  }
  cache.set(tech, result);
  return result;
}

export function resolveProductionIcon({ kind, id }: ProductionSubject, style: ArchStyleId, age: AgeId,
  source: IconSources = { assets, registry }): ProductionIcon {
  const iconUrl = (key?: string) => key ? source.assets.getIconUrl(key, style, age) : undefined;
  if (kind === 'unit') return { url: iconUrl(id), glyph: 'sword' };
  if (kind === 'building') return { url: iconUrl(id), glyph: 'home' };
  if (kind === 'age') {
    const url = iconUrl('age_' + id) ?? (source.registry.entities.has(id) ? undefined : iconUrl(id));
    return { url, glyph: 'ageUp', artKey: eraArtKey(id) };
  }
  if (kind === 'turret') {
    const turret = source.registry.turretUpgrades.get(id as TurretUpgradeId);
    return { url: iconUrl(turret?.visualAssetKey) ?? iconUrl(id), glyph: 'techFortification' };
  }
  const tech = source.registry.techs.get(id);
  if (!tech) return { url: iconUrl(id), glyph: 'research' };
  const art = researchSubject(tech, source.registry);
  const key = technologyArtKey(id);
  const url = iconUrl(tech.iconKey) ?? iconUrl('tech_' + id) ?? iconUrl(id);
  const resolved = { url: url ?? iconUrl(art.subjectId), glyph: art.glyph };
  return key ? { ...resolved, artKey: key } : resolved;
}

export function productionName({ kind, id }: ProductionSubject): string {
  switch (kind) {
    case 'building':
    case 'unit': return registry.entities.get(id)?.displayName ?? id;
    case 'tech': return registry.techs.get(id)?.displayName ?? id;
    case 'age': return registry.ages.get(id as AgeId)?.displayName ?? id;
    case 'turret': return registry.turretUpgrades.get(id as TurretUpgradeId)?.displayName ?? id;
  }
}

// A stable instance name keeps a focused queue button mounted across progress-only ticks.
export function productionIconMarkup(icon: ProductionIcon, imageClass = '', instance?: string): string {
  if (icon.artKey) return technologyLineArtMarkup(icon.artKey);
  if (!icon.url) return hudIcon(icon.glyph, 'hud-svg', instance);
  const src = icon.url.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');
  return `<img${imageClass ? ` class="${imageClass}"` : ''} src="${src}" alt="" data-production-fallback="${icon.glyph}">`;
}

export function fieldProductionIconMarkup({ kind, id }: ProductionSubject, definitions: ContentRegistry = registry): string {
  const className = 'hud-svg field-command-icon';
  if (kind === 'age') return technologyLineArtMarkup('age-' + id) || hudIcon('ageUp', className);
  const drawing = commandSubjectIcon(kind, id, definitions.entities.get(id)?.tags ?? []);
  if (drawing) return drawing;
  const technology = technologyLineArtMarkup(id);
  if (technology) return technology;
  const tech = definitions.techs.get(id);
  return hudIcon(tech ? researchSubject(tech, definitions).glyph : 'research', className);
}

function replaceFailedPortrait(event: Event): void {
  const image = event.target;
  if (!(image instanceof HTMLImageElement) || !image.dataset.productionFallback) return;
  image.outerHTML = hudIcon(image.dataset.productionFallback as HudIconKey);
}

export function bindProductionIconFallback(container: HTMLElement): void {
  // Image errors don't bubble. Capturing on the parent also covers newly queued items.
  container.addEventListener('error', replaceFailedPortrait, true);
}
