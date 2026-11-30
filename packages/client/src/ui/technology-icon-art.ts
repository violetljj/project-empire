import { generatedIcon, generatedUiArt, hasGeneratedIcon } from './generated-ui-art.js';

const cardInk = 'hud-svg field-command-icon';
const ages = new Set<string>(['dark', 'feudal', 'castle', 'imperial']);

export function technologyArtKey(id: string): string | undefined {
  return hasGeneratedIcon('technology', id) ? id : undefined;
}

export function eraArtKey(id: string): string | undefined {
  return ages.has(id) ? 'age-' + id : undefined;
}

export function technologyLineArtMarkup(key: string): string {
  if (hasGeneratedIcon('technology', key)) return generatedIcon('technology', key, cardInk, key);
  const age = key.slice(4);
  return key.startsWith('age-') && ages.has(age) ? generatedUiArt('era', age, cardInk) : '';
}
