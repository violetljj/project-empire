import type { EntityDef } from '@empire/contracts';
import { ECONOMIC_BUILDINGS, MARKET, MONASTERY, UNIVERSITY, WONDER } from './entities/eco-buildings.js';
import { MILITARY_BUILDINGS, SIEGE_WORKSHOP, WALLS } from './entities/mil-buildings.js';
import { REGULAR_UNITS } from './entities/units.js';
import { SUPPORT_UNITS, TREBUCHET } from './entities/siege-and-support.js';
import { CORE_UNIQUE_UNITS, EXPANSION_UNIQUE_UNITS } from './entities/unique-units.js';
import { GAIA_ENTITIES } from './entities/nature.js';
import { NAVAL_ENTITIES } from './entities/naval.js';
import { EXPANDED_BUILDINGS } from './entities/expanded-buildings.js';
import { EXPANDED_UNITS } from './entities/expanded-units.js';
import { CIV_UNIQUE_BUILDINGS } from './entities/civ-buildings.js';
import { M11W3_GENERIC_ENTITIES } from './entities/m11w3-generic.js';
import { M11W3_CIV_BUILDINGS } from './entities/m11w3-civ-buildings.js';
import { M11W3_CIV_UNITS } from './entities/m11w3-civ-units.js';
import { M10A_ENTITIES } from './m10a-progression.js';
import { M10B_ENTITIES } from './tactics.js';

// Preserve the base pack's registration order for registry iteration and deterministic consumers.
export const BASE_ENTITIES: EntityDef[] = [
  ...ECONOMIC_BUILDINGS, ...MILITARY_BUILDINGS,
  ...REGULAR_UNITS, TREBUCHET,
  ...CORE_UNIQUE_UNITS,
  ...GAIA_ENTITIES,
  ...WALLS, MARKET, MONASTERY, SIEGE_WORKSHOP, UNIVERSITY, WONDER,
  ...SUPPORT_UNITS,
  ...EXPANSION_UNIQUE_UNITS,
  ...EXPANDED_BUILDINGS,
  ...EXPANDED_UNITS,
  ...CIV_UNIQUE_BUILDINGS,
  ...NAVAL_ENTITIES,
  ...M11W3_GENERIC_ENTITIES,
  ...M11W3_CIV_UNITS,
  ...M11W3_CIV_BUILDINGS,
];

// All entity lists enter the base pack. Fire is a base damage channel for every living target.
for (const def of [...BASE_ENTITIES, ...M10A_ENTITIES, ...M10B_ENTITIES]) {
  if (def.health) def.health.armorByClass.fire ??= 0;
}
