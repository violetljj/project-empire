// Tests the actual triangles, including diagonals crossing the eave plane.
// The sole, not the bounding box of a roof, is the construction rectangle.
import { readFileSync } from 'node:fs';
import { BASE_CONTENT_PACK } from '../../data/src/index.ts';

const clearance = 1.60;
const projection = .32;
const epsilon = .001;

function desktopLots() {
  const data = JSON.parse(readFileSync(new URL('../../data/src/packs/desktop/content.json', import.meta.url), 'utf8'));
  const styles = new Map([...BASE_CONTENT_PACK.civilizations, ...data.civilizations].map(c => [c.id, c.archStyle]));
  const rules = data.triggers.flatMap(t => t.actions).find(a => a.type === 'civilization_mechanics');
  const lots = new Map();
  for (const [id, civ] of Object.entries(rules.params.civilizations)) {
    for (const plot of civ.mechanics?.buildingPlots ?? []) {
      const key = `${styles.get(id)}/${plot.buildingDefId}`;
      if (plot.arcadeWidth) {
        lots.set(key + '/through', [plot.arcadeWidth, plot.tilesY]);
      } else {
        lots.set(key, [plot.tilesX, plot.tilesY]);
      }
    }
  }
  return lots;
}

let lots;
export function canopyPlan(entry, doc) {
  lots ??= desktopLots();
  const street = entry.id.endsWith('_through');
  const lot = lots.get(`${entry.archStyle}/${entry.logicalKey}${street ? '/through' : ''}`);
  const plan = doc.asset.extras.empireBuildingAtlas.canopy;
  if (!plan && !lot) return null;
  if (!plan || !lot || plan.projection !== projection || plan.clearance !== clearance ||
      lot.some((v, i) => v !== entry.footprintTiles[i] || v !== plan.footprintTiles[i]) ||
      doc.nodes.length !== 1 || doc.nodes[0].matrix || doc.nodes[0].rotation || doc.nodes[0].scale ||
      doc.nodes[0].translation?.some(v => v !== 0)) {
    throw new Error('Eave requires a declared desktop plot, matching dimensions and one untransformed building');
  }
  return { bounds: [lot[0] / 2, lot[1] / 2], street };
}

export function checkSection(bytes, position, indices, at, { bounds: half, street }) {
  if (position.componentType !== 5126 || position.type !== 'VEC3') throw new Error('Expected float XYZ');
  const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
  let ground = Infinity;
  const pos = i => bytes.readFloatLE(position.offset + i * 4);
  function test(x, y, z) {
    const extra = y > clearance ? projection : 0;
    if (!Number.isFinite(x + y + z) || Math.abs(x) > half[0] + extra + epsilon ||
        Math.abs(z) > half[1] + extra + epsilon) throw new Error('Projection outside buildable eave section');
    if (y < .08) {
      lo[0] = Math.min(lo[0], x); lo[1] = Math.min(lo[1], z);
      hi[0] = Math.max(hi[0], x); hi[1] = Math.max(hi[1], z);
    }
    ground = Math.min(ground, y);
  }
  // Clip the polygon at mounted height. A beam joining two legal
  // posts can itself cross the full-width public lane.
  const rider = 2.22;
  let min = Infinity, max = -Infinity;
  function span(x) {
    min = Math.min(min, x);
    max = Math.max(max, x);
  }
  // Each directed edge below -> above or above -> below is tested once.
  for (let i = 0; i < indices.count; i++) {
    const a = at(i) * 3, b = at(i % 3 === 2 ? i - 2 : i + 1) * 3;
    const x = pos(a), y = pos(a + 1), z = pos(a + 2);
    test(x, y, z);
    const end = pos(b + 1);
    if (street) {
      if (y < rider) span(x);
      if ((y < rider) !== (end < rider)) span(x + (pos(b)-x)*(rider-y)/(end-y));
      if (i % 3 === 2) {
        if (min < half[0]-1-epsilon && max > 1-half[0]+epsilon) {
          throw new Error(`Street blocked at triangle ${Math.floor(i/3)}: [${min},${max}]`);
        }
        min = Infinity;
        max = -Infinity;
      }
    }
    if ((y < clearance) !== (end < clearance)) {
      const t = (clearance - y) / (end - y);
      test(x + (pos(b) - x) * t, clearance, z + (pos(b + 2) - z) * t);
    }
  }
  if (Math.abs(ground) > epsilon || half.some((h, i) => Math.abs(hi[i] - h) > epsilon || Math.abs(lo[i] + h) > epsilon)) {
    throw new Error('Grounded apron does not match the registered foundation');
  }
}
