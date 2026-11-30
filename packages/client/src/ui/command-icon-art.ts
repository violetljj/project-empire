import { generatedIcon, generatedUiArt, hasGeneratedIcon, selectionImageName } from './generated-ui-art.js';

const cardInk = 'hud-svg field-command-icon';

export function commandSubjectIcon(kind: string, id: string, tags: readonly string[]): string | undefined {
  if (kind === 'building') {
    const name = hasGeneratedIcon('buildings', id) ? id
      : tags.includes('defense') ? 'watch_tower' : tags.includes('military') ? 'barracks' : 'house';
    return generatedIcon('buildings', name, cardInk);
  }
  if (kind === 'unit') {
    const image = selectionImageName(id);
    if (image) return generatedUiArt('selection', image, cardInk);
    const name = hasGeneratedIcon('units', id) ? id
      : tags.includes('ship') || tags.includes('naval') ? 'war_galley'
        : tags.includes('siege') ? 'mangonel'
          : tags.includes('cavalry') ? 'scout_cavalry'
            : tags.includes('trade') ? 'trade_cart' : undefined;
    if (name) return generatedIcon('units', name, cardInk);
    const role = tags.includes('anti_cavalry') ? 'spearman' : tags.includes('ranged') ? 'archer' : 'infantry';
    return generatedUiArt('selection', role, cardInk);
  }
  if (kind === 'turret') {
    const name = 'turret-' + id;
    return generatedIcon('units', hasGeneratedIcon('units', name) ? name : 'turret-cannon', cardInk);
  }
  return undefined;
}
