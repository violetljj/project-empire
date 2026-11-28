import { FogState, MILLI_TILE, type RenderSnapshot, type SeasonId } from '@empire/contracts';
import { AGE_ROMAN } from './entity-presentation.js';
import { game, registry, showAgeBanner, showToast, sound } from './game-state.js';

const seasonNames: Record<SeasonId, string> = { spring: '春霖', summer: '盛夏', autumn: '金秋', winter: '霜冬' };

export function playSnapshotEvents(snapshot: RenderSnapshot, previous: RenderSnapshot | null): void {
  const { world } = game;
  const reports: string[] = [];
  for (const e of snapshot.events) {
    if (e.type === 'treaty_ended') {
      reports.push('停战结束！全军开战');
    } else if (e.type === 'season_changed') {
      reports.push(`进入${seasonNames[e.season]}`);
    } else if (e.type === 'turret_upgraded' && e.ownerId === game.localPlayerId) {
      const turret = registry.turretUpgrades.get(e.turretId);
      reports.push(`${turret?.displayName ?? '炮塔'}安装完工`);
    } else if (e.type === 'age_advanced' && e.playerId === game.localPlayerId) {
      sound.playAgeUpHorn();
      const tc = snapshot.entities.find((x) => x.ownerId === game.localPlayerId && x.defId === 'town_center');
      if (tc && world) {
        const wx = tc.x / MILLI_TILE;
        const wz = tc.y / MILLI_TILE;
        world.vfx.spawnAgeUpCelebration(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
      }
      const ageName = registry.ages.get(e.newAge)?.displayName ?? e.newAge;
      showAgeBanner(AGE_ROMAN[e.newAge] ?? '', ageName);
      showToast(`号角吹响！帝国晋升至【${ageName}】`, 'success');
    } else if (e.type === 'building_completed' && e.ownerId === game.localPlayerId) {
      sound.playBuildComplete();
      const bEnt = snapshot.entities.find((x) => x.id === e.entityId);
      if (bEnt && world) {
        const wx = bEnt.x / MILLI_TILE;
        const wz = bEnt.y / MILLI_TILE;
        world.vfx.spawnBuildingComplete(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
      }
    } else if (e.type === 'entity_spawned' && e.ownerId === game.localPlayerId && snapshot.tick > 5) {
      const d = registry.entities.get(e.defId);
      if (d?.kind === 'unit') sound.playTrainComplete();
    } else if (e.type === 'resource_depleted' && world) {
      if (snapshot.fogGrid[e.tileY * snapshot.mapWidth + e.tileX] !== FogState.VISIBLE) continue;
      const wx = e.tileX + 0.5;
      const wz = e.tileY + 0.5;
      world.vfx.spawnBurst(wx, world.terrain.getHeightAtWorld(wx, wz), wz, 0x2f855a, 10, 1.5, 0.7);
    } else if (e.type === 'entity_died' && e.defId !== 'petard' && world) {
      const wx = e.x / MILLI_TILE;
      const wz = e.y / MILLI_TILE;
      if (snapshot.fogGrid[Math.floor(wz) * snapshot.mapWidth + Math.floor(wx)] !== FogState.VISIBLE) continue;
      world.vfx.spawnBurst(wx, world.terrain.getHeightAtWorld(wx, wz), wz, 0xdc2626, 12, 1.8, 0.8);
    } else if (e.type === 'command_rejected' && e.playerId === game.localPlayerId && snapshot.viewerPlayerId === game.localPlayerId) {
      sound.playError();
      showToast(e.reason === 'treaty_zone' ? '停战期间禁止在敌方 16 格内建造'
        : e.reason === 'insufficient_resources' ? '资源不足' : '目标位置无法建造', 'error');
    }
  }
  if (snapshot.waterFrozen && !previous?.waterFrozen) reports.push('霜冬河面结冰，浅滩可供步行，受困舰船须等候解冻');
  if (reports.length) showToast(reports.join('　·　'));
}
