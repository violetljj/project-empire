import { FogState, MILLI_TILE, type EntityRenderState, type PlayerHudState, type SimEvent } from '@empire/contracts';
import { OrthographicCamera } from 'three';
import { describe, expect, it, vi } from 'vitest';
import { SnapshotAudio } from '../src/audio/snapshot-audio.js';
import { SoundEngine } from '../src/audio/sound-engine.js';

type Snapshot = Parameters<SnapshotAudio['update']>[0];
type Mix = { water: number; town: number; fire: number; battle: number };
type AudibleEntity = EntityRenderState & { carryingRelicId?: number; relicCount?: number };
type Callout = Extract<SimEvent, { type: 'tactical_callout' }>['kind'];

function camera(zoom = 1) {
  const result = new OrthographicCamera(-4, 4, 4, -4, .1, 100);
  result.position.set(10, 20, 10);
  result.up.set(0, 0, -1);
  result.lookAt(10, 0, 10);
  result.zoom = zoom;
  result.updateProjectionMatrix();
  result.updateMatrixWorld();
  return result;
}

function entity(id: number, defId: string, kind: EntityRenderState['kind'], x: number, fields: Partial<AudibleEntity> = {}): AudibleEntity {
  return { id, defId, kind, ownerId: 1, archStyle: 'generic', age: 'dark', action: 'idle',
    x: x * MILLI_TILE, y: 10 * MILLI_TILE, z: 0, hp: 100, maxHp: 100, facingMilliDeg: 0, ...fields };
}

function player(playerId: number, team: number): PlayerHudState {
  return { playerId, team, civId: 'xuanyao', name: String(playerId), archStyle: 'generic', age: 'dark',
    colorIndex: playerId, resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: 0,
    populationCap: 20, idleVillagerIds: [], researchedTechIds: [], score: 0, defeated: false };
}

function snapshot(tick: number, entities: AudibleEntity[] = [], events: SimEvent[] = []): Snapshot {
  return { tick, stateHash: 0, mapWidth: 24, mapHeight: 24, viewerPlayerId: 1,
    players: [player(0, 0), player(1, 1), player(2, 1)], entities, projectiles: [], events,
    fogGrid: new Uint8Array(24 * 24).fill(FogState.VISIBLE) };
}

function callout(kind: Callout, x: number, tick = 2): SimEvent {
  return { type: 'tactical_callout', kind, x: x * MILLI_TILE, y: 10 * MILLI_TILE, tick };
}

function death(victim: AudibleEntity): SimEvent {
  const { id: entityId, defId, ownerId, x, y } = victim;
  return { type: 'entity_died', tick: 2, entityId, defId, ownerId, x, y };
}

function harness() {
  const sound = Object.assign(new SoundEngine(), {
    playTacticalCallout: vi.fn<(kind: Callout, pan: number, gain: number) => void>(),
    playUnitFall: vi.fn(), playBuildingCollapse: vi.fn(), playTreeFall: vi.fn(),
    playWallMount: vi.fn(), playMonkChant: vi.fn(), playRelicChime: vi.fn(),
    setSceneAmbience: vi.fn((weights: Mix) => ({ ...weights })),
  });
  return { audio: new SnapshotAudio(sound), sound, view: camera() };
}

describe('M14.6 screen-space battle audio', () => {
  it('pans both ways, attenuates just outside the screen and ignores distant or fogged signals', () => {
    const { audio, sound, view } = harness();
    const previous = snapshot(1);
    const next = snapshot(2, [], [
      callout('wall_breach', 8), callout('charge', 12), callout('brace', 15),
      callout('ambush', 16), callout('stakes', 9),
    ]);
    next.fogGrid[10 * 24 + 9] = FogState.EXPLORED;
    audio.update(next, previous, view);
    audio.update(next, previous, view);
    audio.update({ ...next, tick: 3 }, next, view);
    const calls = sound.playTacticalCallout.mock.calls;
    expect(calls.map(([kind]) => kind).sort()).toEqual(['brace', 'charge', 'wall_breach']);
    const left = calls.find(([kind]) => kind === 'wall_breach')!;
    const right = calls.find(([kind]) => kind === 'charge')!;
    const margin = calls.find(([kind]) => kind === 'brace')!;
    expect(left[1]).toBeCloseTo(-.425);
    expect(right[1]).toBeCloseTo(.425);
    expect(right[2]).toBeCloseTo(left[2]);
    expect(left[2]).toBeGreaterThanOrEqual(.35);
    expect(left[2]).toBeLessThanOrEqual(1);
    expect(margin[1]).toBeCloseTo(.85);
    expect(margin[2]).toBeGreaterThanOrEqual(.18);
    expect(margin[2]).toBeLessThanOrEqual(.35);
  });

  it('gives a centered source more presence at close zoom', () => {
    const { audio, sound } = harness();
    const a = snapshot(1), b = snapshot(2, [], [callout('charge', 10)]);
    audio.update(b, a, camera(.5));
    audio.update(snapshot(3, [], [callout('charge', 10, 3)]), b, camera(2));
    const [far, close] = sound.playTacticalCallout.mock.calls;
    expect(close![2]).toBeGreaterThan(far![2]);
  });

  it('spatializes tree felling, a complete building collapse, heavy casualties and a visible chant', () => {
    const { audio, sound, view } = harness();
    const tree = entity(1, 'oak_tree', 'resource', 8);
    const boar = entity(2, 'wild_boar', 'resource', 8);
    const monk = entity(3, 'monk', 'unit', 12);
    const house = entity(4, 'house', 'building', 12, { constructionProgress: 1 });
    const foundation = { ...house, id: 5, x: 8000, constructionProgress: .4 };
    const knight = entity(6, 'knight', 'unit', 8);
    const previous = snapshot(1, [tree, boar, monk, house, foundation, knight]);
    const next = snapshot(2, [{ ...tree, resourceFelled: true }, { ...boar, resourceFelled: true },
      { ...monk, convertingTargetId: 9 }], [death(house), death(foundation), death(knight)]);
    audio.update(next, previous, view);
    audio.update(next, previous, view);
    expect(sound.playMonkChant).toHaveBeenCalledTimes(1);
    expect(sound.playMonkChant.mock.calls[0]![0]).toBeCloseTo(.425);
    audio.update({ ...next, tick: 3 }, next, view);
    expect(sound.playBuildingCollapse).toHaveBeenCalledTimes(1);
    expect(sound.playBuildingCollapse.mock.calls[0]![0]).toBeCloseTo(.425);
    expect(sound.playUnitFall).toHaveBeenCalledTimes(1);
    expect(sound.playUnitFall.mock.calls[0]!.slice(0, 2)).toEqual([true, expect.closeTo(-.425)]);
    expect(sound.playTreeFall).toHaveBeenCalledTimes(1);
    expect(sound.playTreeFall.mock.calls[0]![0]).toBeCloseTo(-.425);
  });

  it('chimes on local relic pickup and deposit, and sounds the viewing seat’s wall mount and dismount', () => {
    const { audio, sound, view } = harness();
    const monk = entity(1, 'monk', 'unit', 8), church = entity(2, 'monastery', 'building', 10);
    const archer = entity(3, 'archer', 'unit', 12);
    const opponent = { ...archer, id: 4, ownerId: 0 };
    const before = snapshot(1, [monk, church, archer, opponent]);
    const carrying = snapshot(2, [{ ...monk, carryingRelicId: 7 }, church,
      { ...archer, mountedOnWallId: 10 }, { ...opponent, mountedOnWallId: 11 }]);
    const deposited = snapshot(3, [monk, { ...church, relicCount: 1 }, archer, opponent]);
    audio.update(carrying, before, view);
    audio.update(deposited, carrying, view);
    audio.update(deposited, carrying, view);
    audio.update({ ...deposited, tick: 4 }, deposited, view);
    expect(sound.playRelicChime).toHaveBeenCalledTimes(2);
    expect(sound.playWallMount.mock.calls).toEqual([[true], [false]]);
  });

  it('recognizes a monk collecting and returning a relic using the current worker snapshot fields', () => {
    const { audio, sound, view } = harness();
    const monk = entity(1, 'monk', 'unit', 9);
    const church = entity(2, 'monastery', 'building', 10, { constructionProgress: 1 });
    const relic = entity(7, 'relic', 'gaia', 9, { ownerId: -1 });
    const gathering = snapshot(1, [{ ...monk, action: 'gathering', interactTargetId: relic.id }, church, relic]);
    const returning = snapshot(2, [{ ...monk, action: 'returning', interactTargetId: church.id }, church]);
    const done = snapshot(3, [{ ...monk, x: church.x }, church]);
    audio.update(returning, gathering, view);
    expect(sound.playRelicChime).toHaveBeenCalledTimes(1);
    audio.update(done, returning, view);
    expect(sound.playRelicChime).toHaveBeenCalledTimes(2);
  });

  it('keeps remembered trees, casualties and paused battle events silent', () => {
    const { audio, sound, view } = harness();
    const tree = entity(1, 'oak_tree', 'resource', 8);
    const house = entity(2, 'house', 'building', 8, { constructionProgress: 1 });
    const previous = snapshot(1, [tree, house]);
    const next = snapshot(2, [{ ...tree, resourceFelled: true }], [death(house), callout('charge', 8)]);
    next.fogGrid[10 * 24 + 8] = FogState.EXPLORED;
    audio.update(next, previous, view);
    const paused = snapshot(3, [], [callout('brace', 12, 3)]);
    audio.update(paused, next, view, false);
    expect(sound.playBuildingCollapse).not.toHaveBeenCalled();
    expect(sound.playTreeFall).not.toHaveBeenCalled();
    expect(sound.playTacticalCallout).not.toHaveBeenCalled();
  });

  it('samples visible allied towns, water, burning buildings and recent combat, then clears on freeze or reset', () => {
    const { audio, sound, view } = harness();
    const ally = entity(1, 'house', 'building', 8, { ownerId: 2, constructionProgress: 1 });
    const fish = entity(2, 'shore_fish', 'resource', 9);
    const before = snapshot(1, [ally, fish]);
    audio.update(before, null, view);
    const starting = sound.setSceneAmbience.mock.results.at(-1)!.value!;
    expect(starting.town).toBeGreaterThan(0);
    expect(starting.water).toBeGreaterThan(0);
    expect(starting.battle).toBe(0);
    const burning = snapshot(2, [{ ...ally, hp: 40 }, fish]);
    audio.update(burning, before, view);
    const mix = sound.setSceneAmbience.mock.results.at(-1)!.value!;
    for (const value of Object.values(mix)) {
      expect(value).toBeGreaterThan(0);
      expect(value).toBeLessThanOrEqual(1);
    }
    const enemy = { ...ally, id: 3, ownerId: 0 };
    const far = { ...ally, id: 4, x: 17000, hp: 20 };
    const frozen = { ...snapshot(3, [enemy, far, fish]), waterFrozen: true };
    audio.update(frozen, burning, view);
    expect(sound.setSceneAmbience.mock.results.at(-1)!.value).toMatchObject({ fire: 0, water: 0, town: 0 });
    audio.resetCombat();
    expect(sound.setSceneAmbience.mock.results.at(-1)!.value).toEqual({ water: 0, town: 0, fire: 0, battle: 0 });
  });
});
