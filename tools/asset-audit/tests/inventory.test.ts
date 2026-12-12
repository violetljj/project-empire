import { expect, it } from 'vitest';
import { AssetManifestSchema } from '../../../packages/contracts/src/assets.js';
import { browserCoverage, desktopCoverage } from '../src/inventory.js';

const manifest = (...names: string[]) => AssetManifestSchema.parse({
  formatVersion: 1, generatedAt: 'test',
  models: names.map(name => ({
    id: name, logicalKey: name, category: 'resource', footprintTiles: [1, 1], url: '/assets/models/' + name + '.glb',
  })),
});
const wall = 'models/buildings/stone_wall_joints.glb';

it('recognizes both manifests and precise direct/LOD/review exceptions without hiding new GLBs', () => {
  const files = new Set([
    wall, 'models/bush.glb', 'models/v2/v2_oak_tree_v3.glb', 'models/v2/v2_oak_tree_v3_lod1.glb',
    'models/v2/review/v2_heraldry_west_europe.glb', 'models/v2/review/new.glb',
    'models/v2/v2_pine_tree_lod1.glb', 'models/new_lod1.glb',
  ]);
  const { report, models } = browserCoverage(files, manifest('bush'), manifest('v2/v2_oak_tree_v3'));
  expect(report.missing).toEqual([]);
  expect(report.orphans.models).toEqual(['new_lod1.glb', 'v2/review/new.glb', 'v2/v2_pine_tree_lod1.glb']);
  expect([...models.keys()]).toEqual(['models/bush.glb']); // Browser compression baseline only.
});

it('detects duplicates and missing references across both catalogues but allows portrait aliases', () => {
  const main = manifest('tree', 'bush'), vertical = manifest('bush', 'v2/rock');
  main.icons = { tree: '/assets/icons/tree.png', bush: '/assets/icons/tree.png' };
  vertical.textures = { rock: '/assets/textures/rock.png' };
  const { report } = browserCoverage(new Set([wall, 'icons/tree.png', 'models/bush.glb']), main, vertical);
  expect(report.missing).toEqual(['models/tree.glb', 'models/v2/rock.glb', 'textures/rock.png']);
  expect(report.duplicateIds).toEqual(['bush']);
  expect(report.duplicateUrls).toEqual(['/assets/models/bush.glb']);
  expect(report.orphans.icons).toEqual([]);
  expect(() => browserCoverage(new Set(), manifest('../outside'), vertical)).toThrow('Invalid models URL');
});

it('distinguishes a fresh checkout from a partially populated desktop deployment', () => {
  const upstream = new Set(['models/v2/v2_tree.glb']);
  expect(desktopCoverage([], [], upstream).missingLocal).toBeNull();
  const check = desktopCoverage(['desktop/v2_new.glb'], ['models/v2/v2_unknown.glb'], upstream);
  expect(check.unregistered).toEqual(['desktop/v2_new.glb']);
  expect(check.localOnly).toEqual(['models/v2/v2_unknown.glb']);
  expect(check.missingLocal).toContain('models/v2/v2_tree.glb');
});

it('checks animation bundles and physical texture dependencies without requiring loose GLB fallback PNGs', () => {
  const file = 'models/v2/v2_cargo_logs.glb';
  const model = { images: [{ png: 'embedded.png', ktx2: 'mapped.ktx2' }],
    auxiliary: [{ png: 'wind.png', ktx2: 'wind.ktx2' }] };
  const outputs = [file, file + '.meta', 'mapped.ktx2', 'wind.ktx2'];
  const report = desktopCoverage([], outputs, new Set(), { schemaVersion: 1, models: { [file]: model } });
  expect(report.missingTextureFiles).toEqual(['wind.png']);
  expect(report.unmapped).toEqual([]);
  expect(desktopCoverage([], outputs, new Set()).unmapped).toContain(file);
  expect(report.missingSourceVat).toContain('desktop/vat/v2_trebuchet_steppe_nomad/vat.json');
  expect(report.missingLocalVat).toContain('vat/v2_trebuchet_steppe_nomad/positions.png');
  expect(report.missingLocalVat).not.toContain('vat/v2_cargo_logs/positions.png');
});
