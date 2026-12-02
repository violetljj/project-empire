import { ContentPackSchema, type ContentPack } from '@empire/contracts';
import { BASE_CONTENT_PACK } from '../base/index.js';

/** Expand content.json into standard entity overrides before registering [base, desktop]. */
export function buildDesktopContentPack(source: unknown): ContentPack {
  const pack = ContentPackSchema.parse(source);
  const doctrine = pack.triggers.flatMap(trigger => trigger.actions)
    .find(action => action.type === 'regiment_doctrine');
  const profiles: unknown = doctrine?.params.profiles;
  if (!Array.isArray(profiles)) throw new Error('Desktop pack is missing its regiment profiles');
  const entities = profiles.map((row: unknown) => {
    if (typeof row !== 'object' || row === null || !('defId' in row) || !('regiment' in row)
      || !('archetype' in row) || !('memberCost' in row)) throw new Error('Incomplete regiment profile');
    const base = BASE_CONTENT_PACK.entities.find(def => def.id === row.defId);
    if (!base) throw new Error('Unknown desktop regiment unit ' + row.defId);
    return { ...base, archetype: row.archetype, regiment: row.regiment, cost: row.memberCost };
  });
  return ContentPackSchema.parse({ ...pack, entities: [...pack.entities, ...entities] });
}
