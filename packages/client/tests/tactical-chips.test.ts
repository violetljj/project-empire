import { FogState, type EntityRenderState, type TerrainType } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { describe, expect, it } from 'vitest';
import { tacticalChips, weaponStats } from '../src/app/selection-tactics.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const spearman = registry.getEntity('spearman');
const actor: EntityRenderState = {
  id: 1, ownerId: 0, defId: 'spearman', kind: 'unit', archStyle: 'generic', age: 'feudal',
  x: 1500, y: 2500, z: 0, facingMilliDeg: 0, hp: 40, maxHp: 40, action: 'moving', formation: 'box',
};
const map = { width: 3, elevation: Array<number>(9).fill(0), terrain: Array<TerrainType>(9).fill('grass'), placements: [] };
map.elevation[7] = 2;
map.terrain[7] = 'shallow_water';
const snapshot = { entities: [], fogGrid: new Uint8Array(9).fill(FogState.VISIBLE), viewerPlayerId: 0 };

describe('selection dossier', () => {
  it('separates conditional damage from the base attack of spears, rams and fire ships', () => {
    const spear = weaponStats(spearman.combat!.weapons[0]!);
    expect(spear.base).toBe(3);
    expect(spear.bonusLabels).toContain(`+${spearman.combat!.weapons[0]!.damageByClass.cavalry} 对骑`);
    const ram = weaponStats(registry.getEntity('battering_ram').combat!.weapons[0]!);
    expect(ram.base).toBe(2);
    expect(ram.bonusLabels.some(bonus => bonus.endsWith('拆城'))).toBe(true);
    expect(weaponStats(registry.getEntity('fire_ship').combat!.weapons[0]!)).toMatchObject({ base: 6, range: '3.2' });
  });

  it('tracks tile, active formation, visibility and freezing rather than a unit’s initial stance', () => {
    const unit = { ...actor, stealthed: true, stakeSlowed: true };
    const activeFormations = new Map([[unit.id, 'staggered' as const]]);
    const chips = tacticalChips(unit, spearman, { ...snapshot, activeFormations }, map);
    expect(chips.map(c => c.label)).toEqual(['高地', '密林隐蔽', '涉水', '拒马减速', '散阵']);
    expect(chips.map(c => c.icon)).toEqual(['highGround', 'forestCover', 'ford', 'fieldStakes', 'formationStaggered']);
    expect(tacticalChips(actor, spearman, { ...snapshot, waterFrozen: true }, map).map(c => c.label)).toEqual(['高地']);
    const bridge = { defId: 'prop_bridge_wood', tileX: 1, tileY: 2, ownerId: -1, facingMilliDeg: 0 };
    expect(tacticalChips(actor, spearman, snapshot, { ...map, placements: [bridge] }).map(c => c.label)).toEqual(['高地']);
    const unknown = { ...snapshot, viewerPlayerId: 1, fogGrid: new Uint8Array(9).fill(FogState.EXPLORED) };
    expect(tacticalChips(unit, spearman, unknown, map)).toEqual([]);
    const ship = registry.getEntity('fire_ship');
    expect(tacticalChips({ ...actor, frozenLocked: true }, ship, { ...snapshot, waterFrozen: true }, map)
      .map(c => c.icon)).toContain('icebound');
    expect(tacticalChips(actor, ship, snapshot, map).some(c => c.label.includes('涉水'))).toBe(false);
  });

  it('applies seasonal chips to unsheltered non-Nordic units and autumn farms', () => {
    const winter = { ...snapshot, season: 'winter' as const };
    const shelter = { ...actor, id: 2, kind: 'building' as const, x: actor.x + 10000 };
    const isCold = (e: EntityRenderState, entities: EntityRenderState[] = []) =>
      tacticalChips(e, spearman, { ...winter, entities }, map).some(c => c.label.includes('严寒'));
    expect(isCold(actor)).toBe(true);
    expect(isCold(actor, [shelter])).toBe(false);
    expect(isCold(actor, [{ ...shelter, x: shelter.x + 1 }])).toBe(true);
    expect(isCold({ ...actor, archStyle: 'nordic_viking' })).toBe(false);
    expect(isCold({ ...actor, influenceBonusPct: 10 })).toBe(false);
    expect(tacticalChips(shelter, registry.getEntity('farm'), { ...snapshot, season: 'autumn' }, map)
      .some(c => c.label.includes('秋收 +20%'))).toBe(true);
  });

  it('changes turret installation progress into an installed secondary weapon badge', () => {
    const tower = registry.getEntity('watch_tower');
    const turret = registry.turretUpgrades.get('springald')!;
    const building = { ...actor, kind: 'building' as const };
    const pending = tacticalChips({ ...building, pendingTurretUpgrade: turret.id, turretUpgradeProgress: 0.375 },
      tower, snapshot, map, turret);
    expect(pending.at(-1)).toMatchObject({ label: '安装 37%' });
    const installed = tacticalChips({ ...building, turretUpgrade: turret.id }, tower, snapshot, map, turret);
    expect(installed.at(-1)).toMatchObject({ label: '已装·扭力弩台', hint: expect.stringContaining('射程 2–10 格') });
  });
});
