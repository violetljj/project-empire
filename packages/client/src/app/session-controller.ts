import { FogState, MILLI_TILE, type RenderSnapshot, type ReplayDocument } from '@empire/contracts';
import { Material, Mesh, Texture, type BufferGeometry, type Object3D } from 'three';
import { SnapshotAudio } from '../audio/snapshot-audio.js';
import { SANDBOX_SCENARIOS, type SandboxScenarioId } from '@empire/sim';
import { MinimapRenderer } from '../render/minimap.js';
import { WorldRenderer } from '../render/world-renderer.js';
import { DevDrawer } from '../ui/dev-drawer.js';
import { closeAgeBranchModal } from '../ui/age-branch-modal.js';
import { DiplomacyModal } from '../ui/diplomacy-modal.js';
import { PostmatchModal } from '../ui/postmatch-modal.js';
import { MATCH_FORMAT_LABELS, restoreSkirmishConfig, SkirmishLobbyModal, type SkirmishLaunchConfig } from '../ui/skirmish-lobby.js';
import { HomeScreen } from '../ui/home-screen.js';
import { mountSettingsMenu } from '../ui/settings-menu.js';
import { TechTreeModal } from '../ui/tech-tree-modal.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../worker/sim.worker.js';
import { assets, canvas, dismissBootSplash, game, minimapCanvas, placeMapFlare, registry, sendCommand, setAttackMoveMode, setFlareMode, showAgeBanner, showToast, sound } from './game-state.js';
import { AGE_ROMAN } from './entity-presentation.js';
import { invalidateCommands, resetHudForSession, updateHud } from './hud-controller.js';
import { advanceWallConstruction, resetBattlefieldInput } from './input-controller.js';
import { issueMinimapOrder } from './minimap-orders.js';
import { UnderAttackTracker } from './under-attack-tracker.js';

// Cached models share CPU geometry and images across matches. Release their renderer-specific
// WebGL buffers/listeners while the old renderer still owns them, including off-screen models.
function sessionAssets() {
  type Resource = BufferGeometry | Material | Texture;
  const seen = new WeakSet<Resource>();
  const resources = new Set<WeakRef<Resource>>();
  function remember(resource: Resource) {
    if (seen.has(resource)) return;
    seen.add(resource);
    resources.add(new WeakRef(resource));
    if (resource instanceof Material) {
      for (const value of Object.values(resource)) if (value instanceof Texture) remember(value);
    }
  }
  function rememberModel(model: Object3D) {
    model.traverse(node => {
      if (!(node instanceof Mesh)) return;
      remember(node.geometry);
      if (Array.isArray(node.material)) node.material.forEach(remember);
      else remember(node.material);
    });
  }
  const shared: typeof assets = Object.create(assets);
  shared.createEntityVisual = (...args) => {
    const visual = assets.createEntityVisual(...args);
    rememberModel(visual.group);
    return visual;
  };
  shared.createPropVisual = key => {
    const model = assets.createPropVisual(key);
    if (model) rememberModel(model);
    return model;
  };
  shared.getTexture = key => {
    const texture = assets.getTexture(key);
    if (texture) remember(texture);
    return texture;
  };
  shared.getTeamMaterial = index => {
    const material = assets.getTeamMaterial(index);
    remember(material);
    return material;
  };
  return {
    shared,
    release() {
      for (const ref of resources) ref.deref()?.dispose();
      resources.clear();
    },
  };
}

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
  readonly underAttack = new UnderAttackTracker();
  private currentMatchConfig = restoreSkirmishConfig(registry, {
    playerCivId: 'aegis_kingdom',
    enemyCivId: 'steppe_khanate',
    aiDifficulty: 'standard',
    templateId: 'open_plains',
    mapSize: 64,
    seed: 202611,
    matchFormat: '1v1',
    victoryMode: 'standard',
  });
  private readonly home: HomeScreen;
  private readonly settings: ReturnType<typeof mountSettingsMenu>;
  private currentSpeed = 1;
  private scenarioId?: SandboxScenarioId;
  private readonly audio = new SnapshotAudio(sound);
  private worldAssets?: ReturnType<typeof sessionAssets>;
  readonly techTreeModal = new TechTreeModal(registry, assets);
  readonly diplomacyModal = new DiplomacyModal(registry, sendCommand, sound);
  readonly postmatchModal = new PostmatchModal(registry, sound, () => {
    if (this.scenarioId) this.startScenario(this.scenarioId);
    else this.startMatch(this.currentMatchConfig);
  }, () => this.openHome());

  readonly lobbyModal = new SkirmishLobbyModal(
    registry,
    this.currentMatchConfig,
    (cfg) => {
      this.currentMatchConfig = cfg;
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
    this.settings = mountSettingsMenu(() => this.openHome());
    this.home = new HomeScreen(document.getElementById('home-screen')!, {
      lobby: () => this.openLobby(),
      quickPlay: () => this.startMatch(this.currentMatchConfig),
      encyclopedia: () => {
        const civ = registry.civilizations.has(this.currentMatchConfig.playerCivId)
          ? this.currentMatchConfig.playerCivId : registry.civilizations.keys().next().value;
        if (civ) this.techTreeModal.inspect(civ);
      },
      settings: () => this.settings.show(),
      scenario: id => this.startScenario(id),
    });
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

  get atHome(): boolean {
    return !this.home.root.hidden;
  }

  openTechTree(): void {
    const player = game.latestSnapshot?.players.find((p) => p.playerId === 0);
    if (player && game.latestSnapshot) this.techTreeModal.toggle(player, game.latestSnapshot.entities);
  }

  openLobby(): void {
    this.lobbyModal.show(this.currentMatchConfig);
  }

  setSpeed(speed: number): void {
    if (!game.worker) return;
    this.currentSpeed = speed;
    if (speed === 0) this.audio.resetCombat();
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
    const developer = devParam === '1' || devParam === 'true';
    if (developer) this.devDrawer.show();
    const scenarioId = SANDBOX_SCENARIOS.find((s) => s.id === params.get('scenario'))?.id;
    if (scenarioId) this.startScenario(scenarioId);
    else if (developer || params.has('scenario') || params.get('play') === '1') this.startMatch(this.currentMatchConfig);
    else this.openHome();
  }

  private changeView(view: 'home' | 'play' | SandboxScenarioId): void {
    const home = view === 'home';
    game.world?.cameraRig.setShowcaseOrbit(false);
    this.settings.hide();
    this.techTreeModal.hide();
    this.lobbyModal.hide();
    this.devDrawer.cancelBrush();
    document.body.classList.toggle('at-home', home);
    document.getElementById('hud')!.hidden = home;
    if (home) this.home.show();
    else this.home.hide();
    const url = new URL(location.href);
    url.searchParams.delete('scenario');
    url.searchParams.delete('play');
    if (home) url.searchParams.delete('dev');
    else if (view === 'play') url.searchParams.set('play', '1');
    else url.searchParams.set('scenario', view);
    if (url.href !== location.href) history.replaceState(null, '', url);
  }

  openHome(): void {
    if (this.atHome) return;
    this.changeView('home');
    this.scenarioId = undefined;
    this.devDrawer.hide();
    this.devDrawer.setScenario(null);
    this.launchWorkerSession({ type: 'init_scenario', scenarioId: 'age_evolution', seed: 202611, showcase: true }, '');
  }

  startMatch(cfg: SkirmishLaunchConfig): void {
    this.changeView('play');
    this.scenarioId = undefined;
    this.devDrawer.setScenario(null);
    const civName = registry.civilizations.get(cfg.playerCivId)?.displayName ?? '随机文明';
    const enemyName = registry.civilizations.get(cfg.enemyCivId)?.displayName ?? '随机文明';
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
      `${MATCH_FORMAT_LABELS[cfg.matchFormat]} · ${civName} 对阵 ${enemyName} · ${difficulty}`,
    );
  }

  startScenario(scenarioId: SandboxScenarioId): void {
    this.changeView(scenarioId);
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
    this.underAttack.reset();
    resetBattlefieldInput();
    closeAgeBranchModal();
    this.diplomacyModal.hide();
    this.postmatchModal.hide();
    this.audio.resetCombat();
    game.matchEnded = false;
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = false;
    game.worker?.terminate();
    game.minimap?.dispose();
    game.minimap = null;
    if (game.world) {
      const gl = game.world.renderer.getContext();
      this.worldAssets?.release();
      this.worldAssets = undefined;
      game.world.dispose();
      // Three reuses this canvas context and allocates array/3D textures during construction.
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    }
    game.world = null;
    game.selectedIds.clear();
    game.controlGroups.clear();
    game.currentHoverBadge = null;
    game.currentMap = null;
    game.latestSnapshot = null;
    game.lastCursorWorld = null;
    game.pendingBuildDefId = null;
    setAttackMoveMode(false);
    setFlareMode(false);
    resetHudForSession();
    document.getElementById('age-banner')?.remove();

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
          if (!game.matchEnded) this.audio.update(msg.snapshot, game.latestSnapshot, game.world?.cameraRig.camera, this.currentSpeed > 0);
          game.latestSnapshot = msg.snapshot;
          this.techTreeModal.sync(msg.snapshot);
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
    if (!result && !game.matchEnded && !this.atHome) this.underAttack.receive(snapshot);
    if (!result || game.matchEnded) return;
    game.matchEnded = true;
    this.underAttack.reset();
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = true;
    this.audio.resetCombat();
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

  private onReady(msg: Extract<WorkerToClientMsg, { type: 'ready' }>, label: string): void {
    const { map, snapshot } = msg;
    game.currentMap = map;
    game.latestSnapshot = snapshot;
    this.worldAssets = sessionAssets();
    const world = new WorldRenderer(canvas, map, this.worldAssets.shared, registry);
    game.world = world;
    if (this.atHome) {
      // The diorama keeps its first revealed snapshot. Only the camera and scenery keep moving.
      game.worker?.terminate();
      game.worker = null;
      const wonder = snapshot.entities.find(e => e.defId === 'wonder');
      const anchor = wonder && snapshot.entities.find(e => e.ownerId === wonder.ownerId && e.defId === 'town_center');
      const x = wonder && anchor ? (wonder.x + anchor.x) / (2 * MILLI_TILE) : map.width / 2;
      const z = wonder && anchor ? (wonder.y + anchor.y) / (2 * MILLI_TILE) : map.height / 2;
      world.cameraRig.focusOnTile(x - 2, z + 2);
      world.cameraRig.zoomBy(-1);
      world.cameraRig.setShowcaseOrbit(true);
      world.syncSnapshot(snapshot, game.selectedIds);
      dismissBootSplash();
      return;
    }
    this.audio.update(snapshot, null);
    world.onCombatHitFeedback = kind => this.audio.combatHit(kind);
    world.onDepositFeedback = () => sound.playDepositResource();
    world.onWorkTickFeedback = (kind) => sound.playWorkTick(kind);
    world.onGunpowder = kind => sound.playGunpowder(kind);
    game.minimap = new MinimapRenderer(minimapCanvas, map, (tx, ty) => {
      if (game.flareMode) placeMapFlare(tx, ty);
      else game.world?.cameraRig.focusOnTile(tx, ty);
    }, issueMinimapOrder, registry.mapTemplates.get(map.templateId)?.biome);
    const tc = snapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'town_center');
    const transport = msg.scenarioId && snapshot.entities.find((e) => e.ownerId === 0 && e.defId === 'transport_ship');
    const centralBattle = msg.scenarioId === 'slope_march' || msg.scenarioId === 'siege_battle';
    const focus = transport ?? (centralBattle ? undefined : tc);
    const focusTarget = focus ? { x: focus.x / MILLI_TILE, y: focus.y / MILLI_TILE } :
      { x: map.width * 0.5, y: map.height * 0.5 };
    if (tc && !msg.scenarioId) {
      game.selectedIds.add(tc.id);
    } else if (msg.scenarioId) {
      const firstUnit = transport ?? snapshot.entities.find((e) => e.ownerId === 0 && e.kind === 'unit');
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
