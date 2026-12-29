// Each place has its own geography, not a survey of an undisclosed seed.
import { landscape } from './plates.js';
import { pass } from './atlas-pass.js';
import { crossing } from './atlas-crossing.js';
import { basin } from './atlas-basin.js';
import { grass } from './atlas-grass.js';
import { river } from './atlas-river.js';
import { council } from './atlas-council.js';
import { voyage } from './ink-chart.js';

const places = { blackwood_pass: pass, twin_river_crossings: crossing,
  golden_basin_highlands: basin, grass_sea: grass, longwater_demesne: river, six_rivers: council };

export function stageMaps(stage) {
  return landscape(stage, (b, id) => (places[id] ?? voyage)(b));
}
