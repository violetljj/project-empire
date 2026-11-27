import { ContentPackSchema, type ContentPack } from '@empire/contracts';
import { BASE_ABILITIES } from './abilities.js';
import { BASE_AGES } from './ages.js';
import { CIV_AI_PROFILES } from './civ-ai-profiles.js';
import { BASE_CIVILIZATIONS } from './civilizations.js';
import { BASE_EDICTS } from './edicts.js';
import { BASE_ENTITIES } from './entities.js';
import { EXPANDED_TECHS } from './expanded-techs.js';
import { FUNCTIONAL_BUILDING_TECHS } from './functional-building-techs.js';
import {
  M10A_DOCTRINES,
  M10A_ECONOMIC_POLICIES,
  M10A_ENTITIES,
  M10A_PROSPERITY_TIERS,
  M10A_TECHS,
} from './m10a-progression.js';
import { BASE_MAP_TEMPLATES } from './maps.js';
import { NAVAL_TECHS } from './naval-techs.js';
import { M10B_ENTITIES, M10B_TURRET_UPGRADES } from './tactics.js';
import { BASE_TECHS } from './techs.js';

export const BASE_CONTENT_PACK: ContentPack = ContentPackSchema.parse({
  id: 'base',
  version: '0.1.0',
  displayName: '《代号：帝国》官方基础内容包',
  dependencies: [],
  ages: BASE_AGES,
  entities: [...BASE_ENTITIES, ...M10A_ENTITIES, ...M10B_ENTITIES],
  techs: [...BASE_TECHS, ...EXPANDED_TECHS, ...M10A_TECHS, ...FUNCTIONAL_BUILDING_TECHS, ...NAVAL_TECHS],
  civilizations: BASE_CIVILIZATIONS.map((civ) => ({
    ...civ,
    aiProfile: civ.aiProfile ?? CIV_AI_PROFILES[civ.id],
  })),
  mapTemplates: BASE_MAP_TEMPLATES,
  triggers: [],
  abilities: BASE_ABILITIES,
  edicts: BASE_EDICTS,
  economicPolicies: M10A_ECONOMIC_POLICIES,
  doctrines: M10A_DOCTRINES,
  prosperityTiers: M10A_PROSPERITY_TIERS,
  turretUpgrades: M10B_TURRET_UPGRADES,
});
