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
];
