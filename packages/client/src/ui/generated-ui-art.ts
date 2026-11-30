import { iconAssets } from './generated-icon-assets.js';

type ArtSet = 'command' | 'era' | 'home' | 'policy' | 'selection';
export type GeneratedIconSet = keyof typeof iconAssets;

const selectionArt: Readonly<Record<string, string>> = {
  villager: 'villager',
  villager_female: 'villager',
  town_center: 'town-center',
  militia: 'infantry',
  archer: 'archer',
  spearman: 'spearman',
  knight: 'knight',
};

export function selectionImageName(id: string): string | undefined {
  return Object.hasOwn(selectionArt, id) ? selectionArt[id] : undefined;
}

/** Monochrome alpha art picks up the ink and state of the control that owns it. */
export function generatedUiArt(set: ArtSet, name: string, className = 'hud-svg'): string {
  return inkMask(`/assets/hud/${set}/${name}.png`, className);
}

export function generatedIcon(set: GeneratedIconSet, name: string, className = 'hud-svg', productArt?: string): string {
  return inkMask(`/assets/ui/generated/${set}/${name}.png`, className, productArt);
}

export function hasGeneratedIcon(set: GeneratedIconSet, name: string): boolean {
  return iconAssets[set].includes(name);
}

function inkMask(path: string, className: string, productArt?: string): string {
  const product = productArt ? ` data-product-art="${productArt}"` : '';
  return `<span class="${className} ui-ink-image" aria-hidden="true"${product} style="--ui-art-image:url('${path}')"></span>`;
}
