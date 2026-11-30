import type { EntityDef, EntityRenderState } from '@empire/contracts';
import { commandSubjectIcon } from './command-icon-art.js';
import { selectionImageName } from './generated-ui-art.js';
import { productionIconMarkup } from './production-icon.js';
import { hudIcon } from './svg-icons.js';

export function selectionArtMarkup({ defId, kind }: Pick<EntityRenderState, 'defId' | 'kind'>, def?: EntityDef): string {
  const image = selectionImageName(defId);
  if (image) {
    return productionIconMarkup({
      url: `/assets/hud/selection/${image}.png`,
      glyph: kind === 'building' ? 'home' : 'sword',
    }, 'selection-art');
  }
  return commandSubjectIcon(kind, defId, def?.tags ?? []) ?? hudIcon(def?.resourceNode?.resourceType ?? 'home');
}
