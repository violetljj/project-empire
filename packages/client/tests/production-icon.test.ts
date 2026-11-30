import { afterEach, expect, it, vi } from 'vitest';
import { assets, registry } from '../src/app/game-state.js';
import { fieldProductionIconMarkup, productionIconMarkup, resolveProductionIcon, type ProductionSubject } from '../src/ui/production-icon.js';
import { techIconKey } from '../src/ui/svg-icons.js';

vi.mock('../src/app/game-state.js', async () => {
  const { BASE_CONTENT_PACK, ContentRegistry } = await import('@empire/data');
  const { default: manifest } = await import('../public/assets/manifest.json');
  const icons: Record<string, string> = manifest.icons;
  return { registry: new ContentRegistry([BASE_CONTENT_PACK]), assets: { getIconUrl: vi.fn((id: string) => icons[id]) } };
});

afterEach(() => vi.clearAllMocks());

const icon = (kind: ProductionSubject['kind'], id: string) =>
  resolveProductionIcon({ kind, id }, 'east_asia', 'castle');

it('uses the queued subject and authored turret art, resolves single-resource research, and preserves civilization/age', () => {
  expect(icon('unit', 'spearman').url).toContain('/spearman.png');
  expect(icon('building', 'farm').url).toContain('/farm.png');
  expect(icon('turret', 'springald').url).toContain('/turret_springald.png');
  for (const id of ['gold_mining', 'gold_shaft_mining', 'stone_mining', 'stone_shaft_mining', 'horse_collar']) {
    expect(icon('tech', id).artKey).toBe(id);
    expect(assets.getIconUrl).toHaveBeenCalledWith('tech_' + id, 'east_asia', 'castle');
  }
  expect(icon('tech', 'pikeman').url).toContain('/spearman.png');
  expect(icon('tech', 'vein_refining')).toMatchObject({ glyph: 'techMining', url: undefined });
  for (const id of ['gold_mining', 'stone_mining', 'vein_refining']) {
    expect(techIconKey(registry.getTech(id), registry.entities)).toBe('techMining');
  }
});

it('shows the actual town-center tools and keeps the two transportation upgrades visually distinct', () => {
  for (const [id, glyph] of [['loom', 'techLoom'], ['wheelbarrow', 'techWheelbarrow'], ['hand_cart', 'techHandCart']] as const) {
    expect(registry.techs.get(id)?.researchedAtIds).toContain('town_center');
    const resolved = icon('tech', id);
    expect(resolved.glyph).toBe(glyph);
    const fallback = { glyph: resolved.glyph };
    const card = productionIconMarkup(fallback, 'cmd-icon', 'tool-test');
    const queue = productionIconMarkup(fallback, '', 'tool-test');
    expect(card).toEqual(queue);
    expect(card).toContain('/assets/ui/generated/technology/' + id + '.png');
  }
  expect(productionIconMarkup(icon('tech', 'wheelbarrow'), '', 'cart-test'))
    .not.toEqual(productionIconMarkup(icon('tech', 'hand_cart'), '', 'cart-test'));
});

it('uses generated ink masks for field portraits, orders and research', () => {
  const subjects = [
    ['building', 'house'], ['building', 'farm'], ['building', 'mill'], ['building', 'lumber_camp'],
    ['unit', 'villager'], ['unit', 'archer'], ['unit', 'spearman'], ['unit', 'knight'],
    ['tech', 'loom'], ['tech', 'wheelbarrow'], ['tech', 'town_watch'], ['age', 'castle'],
  ] as const;
  const icons = subjects.map(([kind, id]) => fieldProductionIconMarkup({ kind, id }));
  expect(new Set(icons).size).toBe(subjects.length);
  for (const icon of icons) {
    expect(icon).toContain('ui-ink-image');
    expect(icon).not.toMatch(/<img|<svg/i);
  }
  expect(icons[0]).toContain('/assets/ui/generated/buildings/house.png');
  expect(icons.at(-1)).toContain('/assets/ui/generated/technology/age-castle.png');
  expect(assets.getIconUrl).not.toHaveBeenCalled();
});

it('honors content-pack artwork and keeps a meaningful fallback when an icon is absent', () => {
  const tech = { ...registry.techs.get('gold_mining')!, id: 'custom-art-test', iconKey: 'prop_carry_gold' };
  registry.techs.set(tech.id, tech);
  try {
    const image = productionIconMarkup(icon('tech', tech.id), 'cmd-icon');
    expect(image).toContain('/prop_carry_gold.png');
    expect(image).toContain('class="cmd-icon"');
    expect(image).toContain('data-production-fallback="gold"');
  } finally {
    registry.techs.delete(tech.id);
  }
  expect(icon('unit', 'absent-unit')).toEqual({ glyph: 'sword', url: undefined });
  expect(icon('building', 'absent-building')).toEqual({ glyph: 'home', url: undefined });
  expect(icon('age', 'castle')).toEqual({ glyph: 'ageUp', artKey: 'age-castle', url: undefined });
});

it('falls back by effect for a pack research with no illustration and honors its named era art', () => {
  const tech = { ...registry.getTech('gold_mining'), id: 'unillustrated_prospecting' };
  registry.techs.set(tech.id, tech);
  try {
    expect(icon('tech', tech.id)).toMatchObject({ glyph: 'gold', url: '/assets/icons/gold_mine.png' });
  } finally { registry.techs.delete(tech.id); }
  const source = { registry, assets: { getIconUrl: (id: string) => ({
    feudal: '/old-ages/feudal.png', castle: '/buildings/castle.png', age_castle: '/new-ages/castle.png',
  } as Record<string, string>)[id] } };
  expect(resolveProductionIcon({ kind: 'age', id: 'feudal' }, 'west_europe', 'dark', source).url).toBe('/old-ages/feudal.png');
  expect(resolveProductionIcon({ kind: 'age', id: 'castle' }, 'west_europe', 'dark', source).url).toBe('/new-ages/castle.png');
});

it('assigns a distinct visible artwork to every base technology and each age', () => {
  for (const [kind, ids] of [['tech', [...registry.techs.keys()]], ['age', [...registry.ages.keys()]]] as const) {
    const rendered = ids.map(id => productionIconMarkup(icon(kind, id), '', 'catalog').replace(/ data-product-art="[^"]+"/g, ''));
    expect(new Set(rendered).size).toBe(ids.length);
  }
});

it('reuses the same stable research mask across simultaneous queue tiles', () => {
  const research = icon('tech', 'iron_casting');
  expect(research).toEqual({ glyph: 'techWeapons', artKey: 'iron_casting', url: undefined });
  const first = productionIconMarkup(research, '', 'selection-queue-0');
  expect(first).toEqual(productionIconMarkup(research, '', 'selection-queue-0'));
  expect(first).toContain('/assets/ui/generated/technology/iron_casting.png');
  expect(first).not.toContain('<svg');
  expect(productionIconMarkup(research, '', 'selection-queue-1')).toEqual(first);
});
