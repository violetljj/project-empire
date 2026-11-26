import { FogState, MILLI_TILE, type ProjectileRenderState, type RenderSnapshot, type ReplayDocument } from '@empire/contracts';
import { Vector3 } from 'three';
import { SANDBOX_SCENARIOS, type SandboxScenarioId } from '@empire/sim';
import { MinimapRenderer } from '../render/minimap.js';
import { WorldRenderer } from '../render/world-renderer.js';
import { DevDrawer } from '../ui/dev-drawer.js';
import { closeAgeBranchModal } from '../ui/age-branch-modal.js';
import { DiplomacyModal } from '../ui/diplomacy-modal.js';
import { PostmatchModal } from '../ui/postmatch-modal.js';
import { SkirmishLobbyModal, type SkirmishLaunchConfig } from '../ui/skirmish-lobby.js';
import { TechTreeModal } from '../ui/tech-tree-modal.js';
import type { ClientBattleSnapshot, ClientToWorkerMsg, WorkerToClientMsg } from '../worker/sim.worker.js';
import { assets, canvas, dismissBootSplash, game, minimapCanvas, placeMapFlare, registry, sendCommand, setAttackMoveMode, setFlareMode, showAgeBanner, showToast, sound } from './game-state.js';
import { AGE_ROMAN } from './entity-presentation.js';
import { invalidateCommands, resetHudForSession, updateHud } from './hud-controller.js';
import { advanceWallConstruction } from './input-controller.js';

function playSnapshotEvents(snapshot: RenderSnapshot): void {
  const { world } = game;
  for (const e of snapshot.events) {
    if (e.type === 'age_advanced' && e.playerId === 0) {
      sound.playAgeUpHorn();
      const tc = snapshot.entities.find((x) => x.ownerId === 0 && x.defId === 'town_center');
      if (tc && world) {
        const wx = tc.x / MILLI_TILE;
        const wz = tc.y / MILLI_TILE;
        world.vfx.spawnAgeUpCelebration(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
      }
      const ageName = registry.ages.get(e.newAge)?.displayName ?? e.newAge;
      showAgeBanner(AGE_ROMAN[e.newAge] ?? '', ageName);
      showToast(`号角吹响！帝国晋升至【${ageName}】`, 'success');
    } else if (e.type === 'building_completed' && e.ownerId === 0) {
      sound.playBuildComplete();
      const bEnt = snapshot.entities.find((x) => x.id === e.entityId);
      if (bEnt && world) {
        const wx = bEnt.x / MILLI_TILE;
        const wz = bEnt.y / MILLI_TILE;
        world.vfx.spawnBuildingComplete(wx, world.terrain.getHeightAtWorld(wx, wz), wz);
      }
      const bName = registry.entities.get(e.defId)?.displayName ?? e.defId;
      showToast(`【${bName}】建造完成`, 'success');
    } else if (e.type === 'entity_spawned' && e.ownerId === 0 && snapshot.tick > 5) {
      const d = registry.entities.get(e.defId);
      if (d?.kind === 'unit') sound.playTrainComplete();
    } else if (
      e.type === 'resource_depleted' &&
      world &&
      snapshot.fogGrid[e.tileY * snapshot.mapWidth + e.tileX] === FogState.VISIBLE
    ) {
      world.vfx.spawnBurst(
        e.tileX + 0.5,
        world.terrain.getHeightAtWorld(e.tileX + 0.5, e.tileY + 0.5),
        e.tileY + 0.5,
        0x2f855a,
        10,
        1.5,
        0.7,
      );
    } else if (e.type === 'entity_died' && e.defId !== 'petard' && world) {
      const wx = e.x / MILLI_TILE;
      const wz = e.y / MILLI_TILE;
      if (snapshot.fogGrid[Math.floor(wz) * snapshot.mapWidth + Math.floor(wx)] !== FogState.VISIBLE) continue;
      world.vfx.spawnBurst(wx, world.terrain.getHeightAtWorld(wx, wz), wz, 0xdc2626, 12, 1.8, 0.8);
    } else if (e.type === 'command_rejected' && e.playerId === 0) {
      sound.playError();
      showToast(e.reason === 'insufficient_resources' ? '资源不足' : '目标位置无法建造', 'error');
    }
  }
}

function downloadReplay(replay: ReplayDocument): void {
  const blob = new Blob([JSON.stringify(replay, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `empire-replay-seed${replay.seed}-t${game.latestSnapshot?.tick ?? 0}.json`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('已导出确定性录像 JSON（可用 pnpm replay:doctor 诊断）');
}

export class SessionController {
  private currentMatchConfig: SkirmishLaunchConfig = {
    playerCivId: 'aegis_kingdom',
    enemyCivId: 'steppe_khanate',
    aiDifficulty: 'standard',
    templateId: 'open_plains',
    mapSize: 64,
    seed: 202611,
    matchFormat: '1v1',
    victoryMode: 'standard',
  };
  private currentSpeed = 1;
  private scenarioId?: SandboxScenarioId;
  private readonly battleBursts: Array<{ time: number; weight: number }> = [];
  private combatIntensity = 0;
  readonly techTreeModal = new TechTreeModal(registry, assets);
  readonly diplomacyModal = new DiplomacyModal(registry, sendCommand, sound);
  readonly postmatchModal = new PostmatchModal(registry, sound, () => {
    if (this.scenarioId) this.startScenario(this.scenarioId);
    else this.startMatch(this.currentMatchConfig);
  });

  readonly lobbyModal = new SkirmishLobbyModal(
    registry,
    this.currentMatchConfig,
    (cfg) => {
      this.currentMatchConfig = cfg;
      this.devDrawer.setScenario(null);
      this.startMatch(cfg);
    },
    (civId) => this.techTreeModal.inspect(civId),
  );

  readonly devDrawer = new DevDrawer(registry, {
    onLaunchScenario: (id) => this.startScenario(id),
    onReturnToSkirmish: () => this.startMatch(this.currentMatchConfig),
    onGrantResources: (amount) => {
      sendCommand({
        type: 'debug_grant_resources',
        playerId: 0,
        resources: { food: amount, wood: amount, gold: amount, stone: amount },
      });
      showToast(`神模式：已注入 +${amount} 全资源`);
    },
    onSetAge: (age) => {
      sendCommand({ type: 'debug_set_age', playerId: 0, age });
      showToast(`神模式：已切换时代至【${registry.ages.get(age)?.displayName ?? age}】`);
    },
    onSetFlags: (partial) => {
      sendCommand({ type: 'debug_set_flags', playerId: 0, ...partial });
    },
    onKillSelected: () => {
      const ids = Array.from(game.selectedIds);
      if (ids.length === 0) return;
      sendCommand({ type: 'debug_kill_entities', playerId: 0, entityIds: ids });
      game.selectedIds.clear();
      updateHud();
    },
    onSetSpeed: (spd) => this.setSpeed(spd),
    onStepTicks: (ticks) => {
      if (!game.worker) return;
      if (this.currentSpeed !== 0) this.setSpeed(0);
      const msg: ClientToWorkerMsg = { type: 'step_ticks', ticks };
      game.worker.postMessage(msg);
    },
    onExportReplay: () => {
      if (!game.worker) return;
      const msg: ClientToWorkerMsg = { type: 'export_replay' };
      game.worker.postMessage(msg);
    },
    onOverlayChange: (opts) => {
      if (!game.worker) return;
      const msg: ClientToWorkerMsg = {
        type: 'set_debug_overlays',
        enabled: opts.showWaypoints || opts.showRanges || opts.showGrid || opts.showCursor,
      };
      game.worker.postMessage(msg);
    },
    onBrushChange: (brush) => {
      if (brush.active) {
        game.pendingBuildDefId = null;
        setAttackMoveMode(false);
        setFlareMode(false);
        game.world?.updateBuildGhost(0, 0, 2, 2, false);
        const name = registry.entities.get(brush.defId)?.displayName ?? brush.defId;
        showToast(`神模式笔刷：左键战场刷出【${name}】，右键或 Esc 退出`);
      }
    },
  });

  constructor() {
    document.getElementById('btn-diplomacy')!.addEventListener('click', () => {
      if (game.latestSnapshot && !this.postmatchModal.isOpen()) {
        setFlareMode(false);
        this.diplomacyModal.toggle(game.latestSnapshot);
      }
    });
    document.getElementById('btn-flare')!.addEventListener('click', () => {
      if (!game.latestSnapshot || game.matchEnded || this.isModalOpen()) return;
      this.devDrawer.cancelBrush();
      setFlareMode(!game.flareMode);
      invalidateCommands();
      updateHud();
      if (game.flareMode) showToast('点选战场或小地图发送信号，Esc 取消');
    });
    const gesture = new AbortController();
    const startMusic = () => { gesture.abort(); sound.startMusic(); };
    for (const event of ['pointerdown', 'keydown']) {
      window.addEventListener(event, startMusic, { capture: true, signal: gesture.signal });
    }
  }

  isModalOpen(): boolean {
    return document.querySelector('dialog[open]') !== null;
  }

  openTechTree(): void {
    const player = game.latestSnapshot?.players.find((p) => p.playerId === 0);
    if (player) this.techTreeModal.toggle(player.civId, player.age, player.researchedTechIds);
  }

  openLobby(): void {
    this.lobbyModal.show(this.currentMatchConfig);
  }

  setSpeed(speed: number): void {
    if (!game.worker) return;
    this.currentSpeed = speed;
    if (speed === 0) this.resetBattleAudio();
    const msg: ClientToWorkerMsg = { type: 'set_speed', speed };
    game.worker.postMessage(msg);
    game.world?.setPlaybackSpeed(speed);
    this.devDrawer.syncState(game.latestSnapshot, speed);
    document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((b) => {
      const active = Number(b.dataset.speed) === speed;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    });
  }

  startFromUrl(params: URLSearchParams): void {
    const devParam = params.get('dev');
    if (devParam === '1' || devParam === 'true') this.devDrawer.show();
    const scenarioId = SANDBOX_SCENARIOS.find((s) => s.id === params.get('scenario'))?.id;
    if (scenarioId) this.startScenario(scenarioId);
    else this.startMatch(this.currentMatchConfig);
  }

  startMatch(cfg: SkirmishLaunchConfig): void {
    this.scenarioId = undefined;
    const civName = registry.civilizations.get(cfg.playerCivId)?.displayName ?? cfg.playerCivId;
    const enemyName = registry.civilizations.get(cfg.enemyCivId)?.displayName ?? cfg.enemyCivId;
    const difficulty = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' }[cfg.aiDifficulty];
    this.launchWorkerSession(
      {
        type: 'init',
        seed: cfg.seed,
        playerCivId: cfg.playerCivId,
        enemyCivId: cfg.enemyCivId,
        aiDifficulty: cfg.aiDifficulty,
        templateId: cfg.templateId,
        mapSize: cfg.mapSize,
        matchFormat: cfg.matchFormat,
        victoryMode: cfg.victoryMode,
      },
      `${{ '1v1': '单挑', '2v2': '双人同盟战', ffa4: '四人混战' }[cfg.matchFormat]} · ${civName} 对阵 ${enemyName} · ${difficulty}`,
    );
  }

  startScenario(scenarioId: SandboxScenarioId): void {
    this.scenarioId = scenarioId;
    const meta = SANDBOX_SCENARIOS.find((s) => s.id === scenarioId);
    this.devDrawer.setScenario(scenarioId);
    this.launchWorkerSession(
      {
        type: 'init_scenario',
        scenarioId,
        seed: this.currentMatchConfig.seed,
      },
      `沙盒场景：${meta?.name ?? scenarioId}（按 F9 开关调试台）`,
    );
  }

  private launchWorkerSession(initMsg: ClientToWorkerMsg, label: string): void {
    closeAgeBranchModal();
    this.diplomacyModal.hide();
    this.postmatchModal.hide();
    this.resetBattleAudio();
    game.matchEnded = false;
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = false;
    game.worker?.terminate();
    game.minimap?.dispose();
    game.minimap = null;
    game.world?.dispose();
    game.world = null;
    game.selectedIds.clear();
    game.controlGroups.clear();
    game.currentHoverBadge = null;
    game.currentMap = null;
    game.latestSnapshot = null;
    game.pendingBuildDefId = null;
    setAttackMoveMode(false);
    setFlareMode(false);
    resetHudForSession();

    const worker = new Worker(new URL('../worker/sim.worker.ts', import.meta.url), { type: 'module' });
    game.worker = worker;
    worker.onmessage = (ev: MessageEvent<WorkerToClientMsg>) => {
      if (worker !== game.worker) return;
      const msg = ev.data;
      switch (msg.type) {
        case 'ready':
          this.onReady(msg, label);
          break;
        case 'snapshot':
          if (!game.matchEnded) this.updateBattleAudio(msg.snapshot, game.latestSnapshot);
          game.latestSnapshot = msg.snapshot;
          playSnapshotEvents(msg.snapshot);
          game.world?.syncSnapshot(msg.snapshot, game.selectedIds);
          this.devDrawer.syncState(msg.snapshot, this.currentSpeed);
          this.handleMatchEvents(msg.snapshot);
          advanceWallConstruction(msg.snapshot);
          updateHud();
          break;
        case 'replay':
          downloadReplay(msg.replay);
          break;
      }
    };
    worker.postMessage(initMsg);
  }

  private handleMatchEvents(snapshot: RenderSnapshot): void {
    this.diplomacyModal.update(snapshot);
    const result = snapshot.events.find(e => e.type === 'game_over');
    if (!result || game.matchEnded) return;
    game.matchEnded = true;
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = true;
    this.resetBattleAudio();
    setAttackMoveMode(false);
    setFlareMode(false);
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
    this.diplomacyModal.hide();
    this.techTreeModal.hide();
    closeAgeBranchModal();
    this.lobbyModal.hide();
    this.postmatchModal.show(snapshot, result);
    invalidateCommands();
  }

  private resetBattleAudio(): void {
    this.battleBursts.length = 0;
    if (this.combatIntensity > 0) sound.setCombatIntensity(0);
    this.combatIntensity = 0;
  }

  private updateBattleAudio(snapshot: ClientBattleSnapshot, previous: ClientBattleSnapshot | null): void {
    if (!previous || this.currentSpeed === 0 || snapshot.tick <= previous.tick) return;
    const visible = (x: number, y: number) =>
      snapshot.fogGrid[Math.floor(y / MILLI_TILE) * snapshot.mapWidth + Math.floor(x / MILLI_TILE)] === FogState.VISIBLE;
    const remaining = new Map(previous.projectiles.map(p => [p.id, p]));
    const audibleCannon = (shot: ProjectileRenderState) => {
      if (shot.kind !== 'cannonball' || !game.world || !visible(shot.x, shot.y)) return false;
      const point = new Vector3(shot.x / MILLI_TILE, shot.z / MILLI_TILE, shot.y / MILLI_TILE)
        .project(game.world.cameraRig.camera);
      return Math.abs(point.x) <= 1 && Math.abs(point.y) <= 1 && Math.abs(point.z) <= 1;
    };
    const hp = new Map(previous.entities.map(e => [e.id, e.hp]));
    let weight = 0;
    let blast = false;
    for (const p of snapshot.projectiles) {
      if (remaining.delete(p.id) || !visible(p.x, p.y)) continue;
      weight++;
      if (!snapshot.matchlockProjectileIds?.has(p.id) && audibleCannon(p)) blast = true;
    }
    // Removed projectiles have reached their target. Use their last known position.
    for (const p of remaining.values()) if (!previous.matchlockProjectileIds?.has(p.id) && audibleCannon(p)) blast = true;
    if (blast) sound.playCannonBlast();
    for (const e of snapshot.entities) if (e.hp < (hp.get(e.id) ?? e.hp) && visible(e.x, e.y)) weight++;
    for (const e of snapshot.events) if (e.type === 'entity_died' && visible(e.x, e.y)) weight += 2;
    const now = performance.now();
    if (weight) this.battleBursts.push({ time: now, weight });
    while (this.battleBursts.length && this.battleBursts[0]!.time <= now - 5000) this.battleBursts.shift();
    const intensity = Math.min(1, this.battleBursts.reduce((sum, burst) => sum + burst.weight, 0) / 16);
    if (intensity !== this.combatIntensity) sound.setCombatIntensity(intensity);
    this.combatIntensity = intensity;
  }

  private onReady(msg: Extract<WorkerToClientMsg, { type: 'ready' }>, label: string): void {
    const { map, snapshot } = msg;
    game.currentMap = map;
    game.latestSnapshot = snapshot;
    const world = new WorldRenderer(canvas, map, assets, registry);
    game.world = world;
    world.onDepositFeedback = () => sound.playDepositResource();
    world.onWorkTickFeedback = (kind) => sound.playWorkTick(kind);
    world.onGunpowder = kind => kind === 'petard' ? sound.playPetardBlast() : sound.playMatchlock();
    game.minimap = new MinimapRenderer(minimapCanvas, map, (tx, ty) => {
      if (game.flareMode) placeMapFlare(tx, ty);
      else game.world?.cameraRig.focusOnTile(tx, ty);
    });
    const tc = snapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
    const focusTarget =
      msg.scenarioId === 'slope_march' || msg.scenarioId === 'siege_battle'
        ? { x: map.width * 0.5, y: map.height * 0.5 }
        : tc
          ? { x: tc.x / MILLI_TILE, y: tc.y / MILLI_TILE }
          : { x: map.width * 0.5, y: map.height * 0.5 };
    if (tc && !msg.scenarioId) {
      game.selectedIds.add(tc.id);
    } else if (msg.scenarioId) {
      const firstUnit = snapshot.entities.find((e) => e.ownerId === 0 && e.kind === 'unit');
      if (firstUnit) game.selectedIds.add(firstUnit.id);
    }
    world.cameraRig.focusOnTile(focusTarget.x, focusTarget.y);
    world.syncSnapshot(snapshot, game.selectedIds);
    this.devDrawer.syncState(snapshot, 1);
    this.handleMatchEvents(snapshot);
    updateHud();

    const scenarioMeta = msg.scenarioId
      ? SANDBOX_SCENARIOS.find((s) => s.id === msg.scenarioId)
      : undefined;
    const mapName =
      scenarioMeta?.name ??
      registry.mapTemplates.get(map.templateId)?.displayName ??
      map.templateId;
    document.getElementById('map-name')!.textContent = mapName;
    document.getElementById('map-scale')!.textContent = `${map.width} × ${map.height}`;
    showToast(label);
    dismissBootSplash();
    this.setSpeed(1);
    const ov = this.devDrawer.getOverlayOptions();
    if (ov.showWaypoints || ov.showRanges || ov.showGrid || ov.showCursor) {
      game.worker?.postMessage({ type: 'set_debug_overlays', enabled: true } satisfies ClientToWorkerMsg);
    }
  }
}
