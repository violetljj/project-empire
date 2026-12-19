import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, it } from 'vitest';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { desktopRosters, lintDesktopModels } from '../src/desktop-models.js';

it('prefers each regional tree pose and reports only the missing pose falling back to oak or birch', () => {
  const tmp = fileURLToPath(new URL('../../../tmp/', import.meta.url));
  mkdirSync(tmp, { recursive: true });
  const root = mkdtempSync(join(tmp, 'lint-groves-'));
  try {
    const dir = join(root, 'models/v2');
    mkdirSync(dir, { recursive: true });
    const species = ['palm_tree', 'sakura_tree', 'bamboo_grove'];
    const entities = BASE_CONTENT_PACK.entities.filter(def => species.includes(def.id));
    const data = desktopRosters({ entities, civilizations: [], ageBranches: [] }, {
      entities: [], civilizations: [], triggers: [{ actions: [
        { type: 'civilization_mechanics', params: { civilizations: {} } },
        { type: 'resident_economy', params: {} },
      ] }],
    });
    const pose = (stem: string) => writeFileSync(join(dir, 'v2_' + stem + '.glb'), '');
    for (const key of species) for (const suffix of ['', '_v2', '_v3']) {
      if (key !== 'palm_tree' || suffix !== '_v2') pose(key + suffix);
    }
    pose('oak_tree_v2');
    pose('birch_tree_v2');
    const partial = lintDesktopModels(root, data);
    expect(partial.errors).toEqual([]);
    expect(partial.warnings).toHaveLength(2);
    expect(partial.warnings.join(' ')).toContain('v2_birch_tree_v2.glb');
    expect(partial.warnings.join(' ')).toContain('v2_oak_tree_v2.glb');
    pose('palm_tree_v2');
    expect(lintDesktopModels(root, data)).toEqual({ checked: 3, errors: [], warnings: [] });
  } finally {
    rmSync(root, { recursive: true });
  }
});
