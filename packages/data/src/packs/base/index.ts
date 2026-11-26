import { ContentPackSchema, type ContentPack } from '@empire/contracts';
import { BASE_ABILITIES } from './abilities.js';
import { BASE_AGES } from './ages.js';
import { BASE_CIVILIZATIONS } from './civilizations.js';
import { BASE_EDICTS } from './edicts.js';
import { BASE_ENTITIES } from './entities.js';
import { EXPANDED_TECHS } from './expanded-techs.js';
import { BASE_MAP_TEMPLATES } from './maps.js';
import { BASE_TECHS } from './techs.js';

export const BASE_CONTENT_PACK: ContentPack = ContentPackSchema.parse({
  id: 'base',
  version: '0.1.0',
  displayName: '《代号：帝国》官方基础内容包',
  dependencies: [],
  ages: BASE_AGES,
  entities: BASE_ENTITIES,
  techs: [...BASE_TECHS, ...EXPANDED_TECHS],
  civilizations: BASE_CIVILIZATIONS,
  mapTemplates: BASE_MAP_TEMPLATES,
  triggers: [],
  abilities: BASE_ABILITIES,
  edicts: BASE_EDICTS,
});
