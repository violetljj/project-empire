import { describe, expect, it } from 'vitest';
import { type AssetManifest } from '../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/src/index.js';
import { lintContent } from '../src/lint.js';

describe('data-lint', () => {
  it('identifies unresolved references by owner and field, including wrong object kinds', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const civ = pack.civilizations[0]!;
    civ.uniqueUnitId = 'house';
    civ.uniqueTechIds.push('missing_unique');
    civ.disabledEntityIds.push('missing_ban');
    civ.disabledTechIds.push('missing_tech_ban');
    civ.startingUnits.push({ defId: 'missing_start', count: 1 });
    const tech = pack.techs[0]!;
    tech.requiresTechIds.push('missing_pre');
    tech.researchedAtIds.push('villager');
    const tc = pack.entities.find(e => e.id === 'town_center')!;
    tc.production!.trainableIds.push('missing_recruit');
    tc.production!.researchableIds.push('missing_research');
    const errors = lintContent(pack).errors.join('\n');
    for (const field of ['uniqueUnitId', 'uniqueTechIds', 'disabledEntityIds', 'disabledTechIds', 'startingUnits',
      'requiresTechIds', 'researchedAtIds', 'production.trainableIds', 'production.researchableIds']) {
      expect(errors).toContain(field);
    }
  });

  it('reports a closed cycle and the actual transitive chain for a disabled prerequisite', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const civ = pack.civilizations[0]!;
    const [a, b, c, d, e] = pack.techs;
    a!.requiresTechIds = [b!.id];
    b!.requiresTechIds = [a!.id];
    c!.requiresTechIds = [d!.id];
    d!.requiresTechIds = [e!.id];
    civ.disabledTechIds.push(e!.id);
    const errors = lintContent(pack).errors.join('\n');
    expect(errors).toContain(`${a!.id} -> ${b!.id} -> ${a!.id}`);
    expect(errors).toContain(`${civ.id} 的科技前置不可用 — ${c!.id} -> ${d!.id} -> ${e!.id}`);
  });

  it('reports raw numeric schema errors and cross-field weapon and health rules', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const unit = pack.entities.find(e => e.kind === 'unit' && e.combat && e.cost)!;
    const weapon = unit.combat!.weapons[0]!;
    unit.health = undefined;
    unit.cost = undefined;
    weapon.minRangeMilli = weapon.maxRangeMilli + 1;
    expect(lintContent(pack).errors).toHaveLength(3);
    weapon.reloadTicks = 0;
    expect(lintContent(pack).errors.join('\n')).toContain('reloadTicks');
  });

  it('counts model IDs used by the renderer and applies the entity icon fallback across variants', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const entity = pack.entities.find(e => e.id === 'knight')!;
    const entry = {
      id: 'knight_style', url: '/m.glb', logicalKey: entity.id, archStyle: 'west_europe', category: 'cavalry_siege',
      footprintTiles: [1, 1], expectsTeamColor: true, expectedAnimations: [], scale: 1,
    } satisfies AssetManifest['models'][number];
    const manifest: AssetManifest = {
      formatVersion: 1, generatedAt: '', models: [entry, { ...entry, id: 'knight_east', archStyle: 'east_asia' }],
      textures: {}, icons: { knight_style: '/west.png' },
    };
    expect(lintContent(pack, manifest).warnings).toContain('图标缺口 knight — knight_east');
    manifest.icons.knight = '/generic.png';
    const report = lintContent(pack, manifest);
    expect(report.coverage?.models).toBe(1);
    expect(report.coverage?.icons).toBe(1);
    expect(report.warnings).toContain('模型缺口 templar_paladin');
  });
});
