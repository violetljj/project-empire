import { ContentPackSchema, type ContentPack, type EntityDef } from '@empire/contracts';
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
import { BASE_MAP_SKELETONS } from './map-skeletons.js';
import { M21_TECHS } from './m21-techs.js';
import { M21_TRAINING, M21_UNITS } from './m21-units.js';
import { M23_BUILDING_TECHS } from './m23-building-techs.js';
import { M23_LANDMARK_CIV_TECHS } from './m23-landmark-civ-techs.js';
import { MARITIME_CHARTER, SACRED_RELIC_ORDER } from './m24-policies-doctrines.js';
import { NAVAL_TECHS } from './naval-techs.js';
import { M10B_ENTITIES, M10B_TURRET_UPGRADES } from './tactics.js';
import { BASE_TECHS } from './techs.js';

// Extend completed building definitions after all content waves have registered their original rosters.
const packResearch = [...M21_TECHS, ...M23_BUILDING_TECHS, ...M23_LANDMARK_CIV_TECHS];

function withPackProduction(def: EntityDef): EntityDef {
  if (def.kind !== 'building') return def;
  const units = M21_TRAINING[def.id] ?? [];
  const techs = packResearch.filter(tech => tech.researchedAtIds.includes(def.id)).map(tech => tech.id);
  if (!units.length && !techs.length) return def;
  const production = def.production;
  return { ...def, production: {
    canAdvanceAge: production?.canAdvanceAge ?? false,
    trainableIds: [...new Set([...(production?.trainableIds ?? []), ...units])],
    researchableIds: [...new Set([...(production?.researchableIds ?? []), ...techs])],
  } };
}

export const BASE_CONTENT_PACK: ContentPack = ContentPackSchema.parse({
  id: 'base',
  version: '0.1.0',
  displayName: '《代号：帝国》官方基础内容包',
  dependencies: [],
  ages: BASE_AGES,
  entities: [...BASE_ENTITIES, ...M10A_ENTITIES, ...M10B_ENTITIES, ...M21_UNITS].map(withPackProduction),
  techs: [...BASE_TECHS, ...EXPANDED_TECHS, ...M10A_TECHS, ...FUNCTIONAL_BUILDING_TECHS, ...NAVAL_TECHS, ...packResearch],
  civilizations: BASE_CIVILIZATIONS.map((civ) => ({
    ...civ,
    aiProfile: civ.aiProfile ?? CIV_AI_PROFILES[civ.id],
  })),
  mapTemplates: BASE_MAP_TEMPLATES,
  mapSkeletons: BASE_MAP_SKELETONS,
  triggers: [],
  abilities: BASE_ABILITIES,
  edicts: BASE_EDICTS,
  economicPolicies: [...M10A_ECONOMIC_POLICIES, MARITIME_CHARTER],
  doctrines: [...M10A_DOCTRINES, SACRED_RELIC_ORDER],
  prosperityTiers: M10A_PROSPERITY_TIERS,
  turretUpgrades: M10B_TURRET_UPGRADES,
});
