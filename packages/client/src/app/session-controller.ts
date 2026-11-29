import { MILLI_TILE, type ArchStyleId, type MapDocument, type MatchAnalytics, type RenderSnapshot } from '@empire/contracts';
import { SnapshotAudio } from '../audio/snapshot-audio.js';
import { SANDBOX_SCENARIOS, type SandboxScenarioId } from '@empire/sim';
import { MinimapRenderer } from '../render/minimap.js';
import { WorldRenderer } from '../render/world-renderer.js';
import { setBuildingRuinsSource } from '../render/living-economy-visuals.js';
import { gateBattlefieldAudio } from '../render/battlefield-feedback.js';
import { DevDrawer } from '../ui/dev-drawer.js';
import { AdvisorGuide } from '../ui/advisor-guide.js';
import { closeAgeBranchModal } from '../ui/age-branch-modal.js';
import { DiplomacyModal } from '../ui/diplomacy-modal.js';
import { PostmatchModal } from '../ui/postmatch-modal.js';
import { MultiplayerSession } from './multiplayer-session.js';
import { defaultRelayAddress } from '../ui/multiplayer-lobby.js';
import { mountFlareWheel } from '../ui/flare-wheel.js';
import { ObserverBar } from '../ui/observer-bar.js';
import { PowerScoreboard } from '../ui/power-scoreboard.js';
import { ProductionStrip } from '../ui/production-strip.js';
import { AUTOSAVE_ID, saveArchiveEntry, type ArchiveEntry, type ArchiveMeta } from '../storage/match-archive.js';
import { describeSkirmish, restoreSkirmishConfig, type SkirmishLaunchConfig } from '../ui/lobby-roster.js';
import { SkirmishLobbyModal } from '../ui/skirmish-lobby.js';
import { HomeScreen } from '../ui/home-screen.js';
import { LoadingCurtain, type SessionInit } from '../ui/loading-curtain.js';
import { mountSettingsMenu } from '../ui/settings-menu.js';
import { TechTreeModal } from '../ui/tech-tree-modal.js';
import type { ClientToWorkerMsg, WorkerToClientMsg } from '../worker/sim.worker.js';
import { SnapshotFrames } from '../worker/snapshot-frames.js';
import { resumedPlayerId } from '../worker/replay-seat.js';
export { SnapshotFrames };
import { assets, canvas, dismissBootSplash, game, minimapCanvas, placeMapFlare, playSelectionSound, registry, sendCommand, setAttackMoveMode, setFlareMode, setSessionContent, showToast, sound, updateBootProgress } from './game-state.js';
import { sessionAssets } from './session-assets.js';
import { playSnapshotEvents } from './snapshot-events.js';
import { invalidateCommands, resetHudForSession, updateHud } from './hud-controller.js';
import { advanceWallConstruction, resetBattlefieldInput } from './input-controller.js';
import { issueMinimapOrder } from './minimap-orders.js';
import { MatchRecordings } from './match-recordings.js';
import { captureArchiveMeta, restoreArchiveView, SaveLoadController, showRestoreProgress } from './save-load-controller.js';
import { UnderAttackTracker } from './under-attack-tracker.js';
import { clearBuildingRuins, getActiveBuildingRuins, recordBuildingRuins, syncReinforcementControlGroups } from './building-ruins.js';

setBuildingRuinsSource(getActiveBuildingRuins);

function postToWorker(msg: ClientToWorkerMsg): void { game.worker?.postMessage(msg); }

export function bindAnalyticsEvents(request: () => void, deliver: (analytics: MatchAnalytics) => void) {
  window.addEventListener('empire:request-analytics', request);
  return (analytics: MatchAnalytics): void => {
    deliver(analytics);
    window.dispatchEvent(new CustomEvent('empire:analytics', { detail: analytics }));
  };
}

function debugOverlaysEnabled(options: ReturnType<DevDrawer['getOverlayOptions']>): boolean {
  return options.showWaypoints || options.showRanges || options.showGrid || options.showCursor;
}

export class SessionController {
  private snapshotFrames?: SnapshotFrames;
  readonly underAttack = new UnderAttackTracker();
  private readonly advisor = new AdvisorGuide(game, registry);
  private currentMatchConfig = restoreSkirmishConfig(registry);
  private readonly home: HomeScreen;
  private readonly curtain = new LoadingCurtain();
  private homeRequested = false;
  private seekRequest = 0;
  private pendingSeek = 0;
  private muteSnapshot = false;
  private readonly settings: ReturnType<typeof mountSettingsMenu>;
  private currentSpeed = 1;
  private resumeSpeed = 1;
  private menuPaused = false;
  private scenarioId?: SandboxScenarioId;
  private playback?: { endTick: number; speed: number };
  private diplomacyLocked = false;
  private readonly online = new MultiplayerSession(msg => {
    this.changeView('multiplayer');
    this.scenarioId = undefined;
    this.devDrawer.hide();
    this.devDrawer.setScenario(null);
    const init: Extract<SessionInit, { type: 'init_lockstep' }> = {
      type: 'init_lockstep', room: msg.room, localPlayerId: msg.yourSeatIndex,
      initialSeats: msg.initialSeats, paused: !!msg.room.paused, speed: msg.room.speed ?? 1,
      catchUpBundles: msg.type === 'reconnect_snapshot' ? msg.bundles : undefined,
    };
    this.launchWorkerSession(init, `${msg.type === 'reconnect_snapshot' ? '重返战局' : '联机开局'} · 你是 ${msg.yourSeatIndex + 1} 号席位`);
  }, (paused, speed) => {
    postToWorker({ type: 'match_control', paused, speed });
    this.resumeSpeed = speed;
    this.displaySpeed(paused ? 0 : speed);
  }, tick => postToWorker({ type: 'export_replay', requestId: -(tick + 1), asFile: true }));
  private readonly recordings = new MatchRecordings();
  private readonly scoreboard = new PowerScoreboard(registry);
  private readonly production = new ProductionStrip(id => {
    const entity = game.latestSnapshot?.entities.find(e => e.id === id);
    if (!entity || !game.world) return;
    game.selectedIds.clear();
    game.selectedIds.add(id);
    game.world.cameraRig.focusOnTile(entity.x / MILLI_TILE, entity.y / MILLI_TILE);
    invalidateCommands();
    playSelectionSound(entity);
    updateHud();
  });
  private readonly archive = new SaveLoadController(this.recordings, entry => this.openArchiveEntry(entry));
  private readonly observer = new ObserverBar({
    onPlay: playing => {
      if (!this.playback) return;
      if (playing && game.latestSnapshot && game.latestSnapshot.tick >= this.playback.endTick) {
        this.seek(0);
      }
      this.setSpeed(playing ? this.playback.speed : 0);
    },
    onSpeed: speed => {
      if (!this.playback) return;
      this.playback.speed = speed;
      if (this.currentSpeed > 0) this.setSpeed(speed);
      else this.syncObserver();
    },
    onSeek: tick => this.seek(tick),
    onView: playerId => postToWorker({ type: 'set_viewer', playerId }),
    onTakeover: playerId => this.takeoverSeat(playerId),
    onRelease: () => postToWorker({ type: 'release_to_observer' }),
    onExit: () => this.openHome(),
  }, registry);
  private readonly audio = new SnapshotAudio(sound);
  private worldAssets?: ReturnType<typeof sessionAssets>;
  readonly techTreeModal = new TechTreeModal(registry, assets);
  readonly diplomacyModal = new DiplomacyModal(registry, sendCommand, sound);
  readonly postmatchModal = new PostmatchModal(registry, sound, () => {
    if (game.multiplayer) { this.openHome(); this.online.lobby.show(); return; }
    if (this.scenarioId) this.startScenario(this.scenarioId);
    else this.startMatch(this.currentMatchConfig);
  }, () => this.openHome(), download => this.recordings.saveReplay(download, message => this.postmatchModal.setSaveStatus(message)), () => {
    game.readOnly = true;
    postToWorker({ type: 'set_viewer', playerId: -1 });
    this.syncObserver();
  }, () => this.continueSandbox());

  readonly lobbyModal = new SkirmishLobbyModal(registry, this.currentMatchConfig,
    cfg => this.startMatch(cfg), civId => this.techTreeModal.inspect(civId));
  private readonly receiveAnalytics = bindAnalyticsEvents(
    () => postToWorker({ type: 'get_analytics' }), report => this.postmatchModal.setAnalytics(report));

  readonly devDrawer = new DevDrawer(registry, {
    onLaunchScenario: (id) => this.startScenario(id),
    onReturnToSkirmish: () => this.startMatch(this.currentMatchConfig),
    onGrantResources: (amount) => {
      const resources = { food: amount, wood: amount, gold: amount, stone: amount };
      sendCommand({ type: 'debug_grant_resources', playerId: game.localPlayerId, resources });
      showToast(`神模式：已注入 +${amount} 全资源`);
    },
    onSetAge: (age) => {
      sendCommand({ type: 'debug_set_age', playerId: game.localPlayerId, age });
      showToast(`神模式：已切换时代至【${registry.ages.get(age)?.displayName ?? age}】`);
    },
    onSetFlags: partial => sendCommand({ type: 'debug_set_flags', playerId: game.localPlayerId, ...partial }),
    onKillSelected: () => {
      const ids = Array.from(game.selectedIds);
      if (ids.length === 0) return;
      sendCommand({ type: 'debug_kill_entities', playerId: game.localPlayerId, entityIds: ids });
      game.selectedIds.clear();
      updateHud();
    },
    onSetSpeed: (spd) => this.setSpeed(spd),
    onStepTicks: (ticks) => {
      if (game.readOnly) return;
      if (this.currentSpeed !== 0) this.setSpeed(0);
      postToWorker({ type: 'step_ticks', ticks });
    },
    onExportReplay: () => postToWorker({ type: 'export_replay', asFile: true }),
    onOverlayChange: opts => postToWorker({ type: 'set_debug_overlays', enabled: debugOverlaysEnabled(opts) }),
    onBrushChange: (brush) => {
      if (brush.active) {
        void assets.preloadAll();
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
    this.settings = mountSettingsMenu({
      onHome: () => this.openHome(),
      onSave: () => this.openSaveMenu(),
      onNewMatch: () => this.openLobby(),
      onMenuOpen: () => {
        this.menuPaused = !game.multiplayer && !this.playback && !game.matchEnded && this.currentSpeed > 0;
        if (this.menuPaused) this.setSpeed(0);
        return this.menuPaused;
      },
      onMenuClose: () => {
        if (this.menuPaused && !this.atHome && this.currentSpeed === 0) this.setSpeed(this.resumeSpeed);
        this.menuPaused = false;
      },
    });
    mountFlareWheel(intent => { game.flareIntent = intent; });
    this.home = new HomeScreen(document.getElementById('home-screen')!, {
      lobby: () => this.openLobby(),
      multiplayer: () => this.online.lobby.show(),
      archive: () => this.openArchive(),
      resumeSave: id => { void this.archive.load(id); },
      quickPlay: () => this.startMatch(this.currentMatchConfig),
      encyclopedia: (featuredCivId?: string) => {
        const requested = featuredCivId ?? this.currentMatchConfig.playerCivId;
        const civ = registry.civilizations.has(requested) ? requested : registry.civilizations.keys().next().value;
        if (civ) this.techTreeModal.inspect(civ);
      },
      settings: () => this.settings.show(),
      scenario: id => this.startScenario(id),
    });
    document.getElementById('btn-diplomacy')!.addEventListener('click', () => {
      if (!game.latestSnapshot || this.postmatchModal.isOpen()) return;
      setFlareMode(false);
      this.diplomacyModal.toggle(game.latestSnapshot, this.diplomacyLocked);
    });
    document.getElementById('btn-flare')!.addEventListener('click', () => {
      if (!game.latestSnapshot || game.matchEnded || game.readOnly || game.latestSnapshot.viewerPlayerId !== game.localPlayerId || this.isModalOpen()) return;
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

  isModalOpen(): boolean { return document.querySelector('dialog[open]') !== null; }

  get atHome(): boolean { return !this.home.root.hidden; }
  get paused(): boolean { return this.currentSpeed === 0; }

  openTechTree(): void {
    const player = game.latestSnapshot?.players.find((p) => p.playerId === game.localPlayerId);
    if (player && game.latestSnapshot) this.techTreeModal.toggle(player, game.latestSnapshot.entities);
  }

  openLobby(): void { this.lobbyModal.show(this.currentMatchConfig); }

  quickSave(): void { this.archive.quickSave(); }
  quickLoad(): void { void this.archive.load(); }
  openArchive(): void { this.archive.show(); }
  openSaveMenu(): void { this.archive.show(true); }

  togglePowerScoreboard(): void {
    if (!this.observer.toggleRoster()) this.scoreboard.toggle();
  }

  togglePause(): void {
    if (!game.worker || this.atHome || (game.matchEnded && !this.playback)) return;
    if (game.multiplayer) { this.online.requestSpeed(0); return; }
    if (this.playback && this.currentSpeed === 0 && (game.latestSnapshot?.tick ?? 0) >= this.playback.endTick) {
      this.seek(0);
    }
    this.setSpeed(this.currentSpeed > 0 ? 0 : this.playback?.speed ?? this.resumeSpeed);
  }

  setSpeed(speed: number): void {
    if (!game.worker) return;
    if (game.multiplayer) {
      if (!game.matchEnded) this.online.requestSpeed(speed);
      return;
    }
    postToWorker({ type: 'set_speed', speed });
    this.displaySpeed(speed);
  }

  private seek(tick: number): void {
    if (!this.playback) return;
    this.pendingSeek = ++this.seekRequest;
    postToWorker({ type: 'seek_replay', tick, requestId: this.pendingSeek });
  }

  private battlefieldAudible(): boolean {
    if (this.muteSnapshot || this.pendingSeek || this.currentSpeed <= 0) return false;
    return this.playback ? this.currentSpeed <= 1 : !game.matchEnded;
  }

  private displaySpeed(speed: number): void {
    if (this.playback && speed > 0) this.playback.speed = speed;
    if (speed > 0) this.resumeSpeed = speed;
    this.currentSpeed = speed;
    game.world?.setPlaybackSpeed(speed);
    this.devDrawer.syncState(game.latestSnapshot, speed);
    document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((b) => {
      const active = Number(b.dataset.speed) === speed;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    });
    this.syncObserver();
  }

  startFromUrl(params: URLSearchParams): void {
    const code = params.get('room')?.trim().toUpperCase();
    if (code && /^[A-Z0-9]{6}$/.test(code)) {
      this.openHome();
      this.online.lobby.show();
      const relay = params.get('mp') ?? '';
      const address = URL.canParse(relay) && ['ws:', 'wss:'].includes(new URL(relay).protocol) ? relay : defaultRelayAddress();
      for (const [id, value] of [['mp-code-input', code], ['mp-address', address]] as const) {
        const input = document.getElementById(id);
        if (input instanceof HTMLInputElement) {
          input.value = value;
          input.dispatchEvent(new Event('input', { bubbles: true }));
        }
      }
      return;
    }
    const devParam = params.get('dev');
    const developer = devParam === '1' || devParam === 'true';
    if (developer) this.devDrawer.show();
    const scenarioId = SANDBOX_SCENARIOS.find((s) => s.id === params.get('scenario'))?.id;
    if (scenarioId) this.startScenario(scenarioId);
    else if (developer || params.has('scenario') || params.get('play') === '1') this.startMatch(this.currentMatchConfig);
    else this.openHome();
  }

  private changeView(view: 'home' | 'play' | 'archive-match' | 'multiplayer' | SandboxScenarioId): void {
    const home = view === 'home';
    this.homeRequested = home;
    game.world?.cameraRig.setShowcaseOrbit(false);
    this.settings.hide();
    this.archive.hide();
    this.closeMatchDialogs();
    this.devDrawer.cancelBrush();
    (sound as { setHomeMode?: (value: boolean) => void }).setHomeMode?.(home);
    const url = new URL(location.href);
    url.searchParams.delete('scenario');
    url.searchParams.delete('play');
    if (home) url.searchParams.delete('dev');
    else if (view === 'play') url.searchParams.set('play', '1');
    else if (view !== 'archive-match' && view !== 'multiplayer') url.searchParams.set('scenario', view);
    if (url.href !== location.href) history.replaceState(null, '', url);
  }

  private presentView(): void {
    document.body.classList.toggle('at-home', this.homeRequested);
    document.getElementById('hud')!.hidden = this.homeRequested;
    if (this.homeRequested) this.home.show();
    else this.home.hide();
  }

  openHome(): void {
    if (this.homeRequested) return;
    this.changeView('home');
    this.scenarioId = undefined;
    this.devDrawer.hide();
    this.devDrawer.setScenario(null);
    this.curtain.hide();
    if (game.multiplayer) this.online.leave();
    game.network = null;
    game.localPlayerId = 0;
    document.body.classList.remove('multiplayer');
    document.querySelector('.speed-btn[data-speed="1.5"]')?.remove();
    this.resetSession();
    this.disposeWorld();
    this.presentView();
    dismissBootSplash();
  }

  startMatch(cfg: SkirmishLaunchConfig): void {
    this.currentMatchConfig = cfg;
    this.changeView('play');
    this.scenarioId = undefined;
    this.devDrawer.setScenario(null);
    this.launchWorkerSession({ type: 'init', ...cfg }, describeSkirmish(registry, cfg));
  }

  startScenario(scenarioId: SandboxScenarioId): void {
    this.changeView(scenarioId);
    this.scenarioId = scenarioId;
    const meta = SANDBOX_SCENARIOS.find((s) => s.id === scenarioId);
    this.devDrawer.setScenario(scenarioId);
    this.launchWorkerSession({ type: 'init_scenario', scenarioId, seed: this.currentMatchConfig.seed },
      `沙盒场景：${meta?.name ?? scenarioId}（按 F9 开关调试台）`);
  }

  private openArchiveEntry(entry: ArchiveEntry): void {
    this.changeView('archive-match');
    this.scenarioId = SANDBOX_SCENARIOS.find(s => s.id === entry.replay.mapTemplateId)?.id;
    this.devDrawer.setScenario(this.scenarioId ?? null);
    const restore = entry.kind === 'save' ? { camera: entry.camera, controlGroups: entry.controlGroups } : undefined;
    this.launchWorkerSession({ type: 'init_replay', replay: entry.replay, resume: !!restore }, entry.name, restore);
    if (entry.kind === 'replay' && !this.homeRequested) this.playback = { endTick: entry.finalTick, speed: 1 };
  }

  takeoverSeat(playerId: number): void {
    const snapshot = game.latestSnapshot;
    if (!snapshot || snapshot.viewerPlayerId !== playerId || game.multiplayer || this.playback || game.matchEnded || game.sandboxContinued) return;
    if (snapshot.players.some(p => p.playerId === playerId && !p.defeated)) postToWorker({ type: 'takeover_seat', playerId });
  }

  continueSandbox(): void {
    if (!this.playback && game.canContinueSandbox()) postToWorker({ type: 'continue_sandbox' });
  }

  private syncObserver(): void {
    const snapshot = game.latestSnapshot;
    const local = snapshot?.players.find(p => p.playerId === game.localPlayerId);
    const viewable = game.readOnly || !!local?.autopilotEnabled || !!local?.defeated;
    const visible = !!snapshot && !game.multiplayer && !this.atHome && viewable;
    const canChangeSeat = !this.playback && !game.matchEnded && !game.sandboxContinued;
    const releaseAvailable = !!local && !local.defeated && !this.atHome && !game.multiplayer && canChangeSeat && !game.readOnly;
    this.observer.sync(snapshot, {
      visible,
      viewable,
      releaseAvailable,
      takeoverAvailable: visible && canChangeSeat,
      replay: this.playback && { ...this.playback, playing: this.currentSpeed > 0 },
    });
    this.scoreboard.setSuppressed(visible);
  }

  private closeMatchDialogs(): void {
    this.diplomacyModal.hide();
    this.techTreeModal.hide();
    closeAgeBranchModal();
    this.lobbyModal.hide();
  }

  private resetSession(): void {
    setSessionContent();
    this.snapshotFrames?.cancel();
    this.snapshotFrames = undefined;
    this.advisor.reset();
    this.playback = undefined;
    this.pendingSeek = 0;
    this.muteSnapshot = true;
    this.resumeSpeed = this.currentSpeed = 1;
    this.recordings.clear();
    this.observer.sync(null);
    this.scoreboard.setSuppressed(false);
    this.scoreboard.sync(null);
    this.production.sync(null);
    this.underAttack.reset();
    clearBuildingRuins();
    resetBattlefieldInput();
    this.postmatchModal.hide();
    this.audio.resetCombat();
    game.readOnly = false;
    game.matchEnded = false;
    game.sandboxContinued = false;
    game.worker?.terminate();
    game.worker = null;
    game.selectedIds.clear();
    game.controlGroups.clear();
    game.currentHoverBadge = null;
    game.currentMap = null;
    game.latestSnapshot = null;
    game.lastCursorWorld = null;
    game.pendingBuildDefId = null;
    setAttackMoveMode(false);
    setFlareMode(false);
    document.getElementById('age-banner')?.remove();
  }

  private launchWorkerSession(initMsg: SessionInit, label: string, restore?: ArchiveMeta): void {
    const reconnect = initMsg.type === 'init_lockstep' && initMsg.catchUpBundles !== undefined;
    const target = reconnect && game.multiplayer ? game.world?.cameraRig.target : undefined;
    const previousView = target && { x: target.x, z: target.z, selected: new Set(game.selectedIds) };
    const curtain = this.curtain.startSession(initMsg, label, registry);
    if (game.multiplayer && initMsg.type !== 'init_lockstep') this.online.leave();
    game.network = initMsg.type === 'init_lockstep' ? this.online.client : null;
    game.localPlayerId = initMsg.type === 'init_lockstep' ? initMsg.localPlayerId
      : initMsg.type === 'init_replay' && initMsg.resume ? resumedPlayerId(initMsg.replay) : 0;
    document.body.classList.toggle('multiplayer', game.multiplayer);
    const fractional = document.querySelector('.speed-btn[data-speed="1.5"]');
    if (!game.multiplayer) fractional?.remove();
    else if (!fractional) {
      const button = document.createElement('button');
      button.className = 'speed-btn';
      button.dataset.speed = '1.5';
      button.textContent = '1.5×';
      button.onclick = () => this.setSpeed(1.5);
      document.querySelector('.speed-btn[data-speed="2"]')?.before(button);
    }
    this.resetSession();
    const isPlayback = initMsg.type === 'init_replay' && !initMsg.resume;
    game.readOnly = isPlayback || (initMsg.type === 'init_scenario' && initMsg.scenarioId === 'ai_watch') ||
      (initMsg.type === 'init' && initMsg.observerStart === true);
    game.matchEnded = isPlayback;
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = game.readOnly;
    this.diplomacyLocked = (initMsg.type === 'init' ? initMsg.diplomacyLocked
      : initMsg.type === 'init_lockstep' ? initMsg.room.config.diplomacyLocked
      : initMsg.type === 'init_replay' ? initMsg.replay.diplomacyLocked : false) ?? false;

    const fail = (message: string, initializing = !game.latestSnapshot) => {
      this.recordings.clear();
      curtain?.dismiss();
      if (initializing) {
        game.worker?.terminate();
        game.worker = null;
        if (!this.homeRequested) this.openHome();
        else { this.presentView(); dismissBootSplash(); }
      }
      showToast(message, 'error');
    };
    let worker: Worker;
    try {
      worker = new Worker(new URL('../worker/sim.worker.ts', import.meta.url), { type: 'module' });
      game.worker = worker;
      worker.postMessage({ type: 'enable_frame_sync' } satisfies ClientToWorkerMsg);
      worker.postMessage(initMsg);
      curtain?.requested();
    } catch (error) {
      fail(String(error));
      return;
    }
    worker.onerror = event => { if (worker === game.worker) fail(event.message); };
    // A later delta may replace the handoff packet before the next animation frame.
    let confirmedSeat: number | undefined;
    const frames = this.snapshotFrames = new SnapshotFrames((msg, rebuild, changes) => {
      if (worker !== game.worker) return;
      const released = confirmedSeat === -1;
      const tookControl = !released && confirmedSeat !== undefined && confirmedSeat === msg.snapshot.viewerPlayerId;
      if (released || tookControl) {
        if (released) {
          game.readOnly = true;
          game.controlGroups.clear();
          game.clearSubgroupFocus();
        } else game.takeoverSeat(msg.snapshot.viewerPlayerId);
        confirmedSeat = undefined;
        this.devDrawer.cancelBrush();
        clearBuildingRuins();
        resetBattlefieldInput();
        this.underAttack.reset();
        this.advisor.reset();
        resetHudForSession();
        document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = released;
      }
      this.muteSnapshot = rebuild || !!msg.discontinuity;
      if ((rebuild && !tookControl) || msg.snapshot.viewerPlayerId !== game.latestSnapshot?.viewerPlayerId) {
        this.rebuildObserverView(msg.snapshot);
      }
      if (this.battlefieldAudible()) this.audio.update(msg.snapshot, game.latestSnapshot, game.world?.cameraRig.camera);
      else this.audio.observeMuted(msg.snapshot.tick);
      if (!game.readOnly && !msg.discontinuity && !tookControl) playSnapshotEvents(msg.snapshot, game.latestSnapshot);
      game.latestSnapshot = msg.snapshot;
      recordBuildingRuins(msg.snapshot);
      syncReinforcementControlGroups(msg.snapshot);
      this.techTreeModal.sync(msg.snapshot);
      game.world?.syncSnapshot(msg.snapshot, game.selectedIds, changes);
      this.devDrawer.syncState(msg.snapshot, this.currentSpeed);
      this.handleMatchEvents(msg.snapshot, msg.analytics);
      if (msg.seekRequestId === this.pendingSeek) this.pendingSeek = 0;
      this.muteSnapshot = false;
      if (!game.readOnly && msg.snapshot.viewerPlayerId === game.localPlayerId) advanceWallConstruction(msg.snapshot);
      if (this.playback && this.currentSpeed > 0 && msg.snapshot.tick >= this.playback.endTick) this.setSpeed(0);
      this.syncObserver();
      this.scoreboard.sync(msg.snapshot);
      this.production.sync(msg.snapshot);
      updateHud();
      if (tookControl) {
        const country = msg.snapshot.players.find(p => p.playerId === game.localPlayerId)!;
        showToast(`御驾亲征 · 已接管${registry.civilizations.get(country.civId)?.displayName ?? country.name}`, 'success');
      } else if (released) showToast('已退居观战 · 原国家已交还 AI', 'success');
    }, sequence => worker.postMessage({ type: 'snapshot_consumed', sequence } satisfies ClientToWorkerMsg));
    worker.onmessage = ({ data: msg }: MessageEvent<WorkerToClientMsg>) => {
      if (worker !== game.worker) return;
      switch (msg.type) {
        case 'capture_autosave':
          postToWorker({ type: 'autosave_context', requestId: msg.requestId, meta: captureArchiveMeta() });
          break;
        case 'autosave_fallback':
          void saveArchiveEntry(msg.replay, 'save', { id: AUTOSAVE_ID, name: '自动存档', meta: msg.meta }).then(entry => {
            if (worker === game.worker && entry.volatile) showToast('自动存档仅保存在当前页面，请导出备份。', 'warn');
          }).catch(() => { if (worker === game.worker) showToast('自动存档失败，请导出当前对局。', 'error'); });
          break;
        case 'restore_progress':
          showRestoreProgress(this.curtain, msg.done, msg.total);
          break;
        case 'fast_forward_progress': {
          const progress = Math.round(msg.done / msg.total * 100);
          const overall = 33 + Math.round(.34 * progress);
          const status = `沙盘推演中 · ${progress}%`;
          const root = this.curtain.root;
          if (root.hidden) updateBootProgress(overall, status);
          else {
            root.querySelector('.lc-stage')!.textContent = status;
            root.querySelector('.lc-percent')!.textContent = `总进度 ${overall}%`;
            root.querySelector('.lc-track')!.setAttribute('aria-valuenow', String(overall));
            root.querySelector<HTMLElement>('.lc-track i')!.style.transform = `scaleX(${overall / 100})`;
          }
          break;
        }
        case 'ready': {
          if (msg.legacyContentPack) setSessionContent(msg.legacyContentPack);
          if (initMsg.type === 'init_replay' && initMsg.resume && msg.snapshot.viewerPlayerId === -1) {
            game.readOnly = true;
            document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = true;
          }
          frames.baseline = msg.snapshot.entities;
          curtain?.rendering(msg.map, msg.snapshot, game.localPlayerId);
          const styles = new Set<ArchStyleId>();
          for (const p of msg.snapshot.players) {
            const style = registry.civilizations.get(p.civId)?.archStyle;
            if (style) styles.add(style);
          }
          for (const e of msg.snapshot.entities) styles.add(e.archStyle);
          updateBootProgress(56, '正在载入参战模型');
          const models = assets.ensureArchStylesLoaded(styles, this.devDrawer.isOpen(), (loaded, total) => {
            const pct = 56 + Math.round((loaded / Math.max(1, total)) * 34);
            updateBootProgress(pct, `正在载入参战模型（${loaded}/${total}）`);
          }, true, msg.snapshot);
          void Promise.all([assets.ensureTerrainTextures(), models]).then(async () => {
            if (worker !== game.worker) return;
            updateBootProgress(94, '正在绘制地形与迷雾');
            // Keep the outgoing world on screen until its replacement has a snapshot.
            this.disposeWorld();
            this.presentView();
            resetHudForSession();
            await this.onReady(msg, label, worker, previousView, restore);
            if (worker !== game.worker) return;
            this.muteSnapshot = false;
            frames.start();
            if (initMsg.type === 'init_lockstep') this.online.openingReady();
            curtain?.reveal();
          }).catch(error => {
            if (worker === game.worker) fail(String(error), true);
          });
          break;
        }
        case 'snapshot':
          if (msg.sandboxContinued && game.matchEnded) {
            game.continueSandbox();
            this.postmatchModal.hide();
            this.displaySpeed(1);
            document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = false;
            invalidateCommands();
            showToast('战事已定，继续经营你的帝国');
          }
          if (msg.takenOverSeat !== undefined) confirmedSeat = msg.takenOverSeat;
          if (msg.releasedToObserver) confirmedSeat = -1;
          return frames.receive(msg);
        case 'replay':
          return this.recordings.receive(msg.replay, msg.requestId);
        case 'replay_file':
          return this.recordings.receiveFile(msg.file, msg.name, msg.requestId);
        case 'lockstep_catchup':
          return this.online.catchUp(msg.done, msg.total);
        case 'hash_report':
          return game.network?.send(msg);
        case 'analytics':
          return this.receiveAnalytics(msg.analytics);
        case 'error':
          return fail(msg.message);
      }
    };
  }

  private handleMatchEvents(snapshot: RenderSnapshot, analytics?: MatchAnalytics): void {
    this.advisor.sync(snapshot, !this.scenarioId && !this.playback);
    this.diplomacyModal.update(snapshot);
    if (this.playback) return;
    const result = snapshot.events.find(e => e.type === 'game_over');
    if (!result && !game.matchEnded && !this.atHome) this.underAttack.receive(snapshot);
    if (!result || game.matchEnded || game.sandboxContinued) return;
    game.matchEnded = true;
    this.underAttack.reset();
    document.querySelector<HTMLButtonElement>('#btn-flare')!.disabled = true;
    this.audio.resetCombat();
    setAttackMoveMode(false);
    setFlareMode(false);
    game.pendingBuildDefId = null;
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
    this.closeMatchDialogs();
    if (game.multiplayer) { this.online.matchEnded(); this.displaySpeed(0); }
    else this.setSpeed(0);
    this.postmatchModal.show(snapshot, result, analytics);
    if (!analytics) postToWorker({ type: 'get_analytics' });
    invalidateCommands();
  }

  private disposeWorld(): void {
    game.minimap?.dispose();
    game.minimap = null;
    if (!game.world) return;
    const gl = game.world.renderer.getContext();
    this.worldAssets?.release();
    this.worldAssets = undefined;
    game.world.dispose();
    game.world = null;
    // The next renderer reuses the context and allocates 3D and array textures.
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  }

  private createWorld(map: MapDocument): WorldRenderer {
    this.worldAssets = sessionAssets(assets);
    return game.world = new WorldRenderer(canvas, map, this.worldAssets.shared, registry);
  }

  private attachBattlefield(world: WorldRenderer, map: MapDocument): void {
    Object.assign(world, gateBattlefieldAudio({
      onCombatHitFeedback: kind => this.audio.combatHit(kind), onGunpowder: kind => sound.playGunpowder(kind),
      onDepositFeedback: () => sound.playDepositResource(), onWorkTickFeedback: kind => sound.playWorkTick(kind),
    }, () => this.battlefieldAudible()));
    game.minimap = new MinimapRenderer(minimapCanvas, map, (tx, ty) => {
      if (game.flareMode) placeMapFlare(tx, ty);
      else game.world?.cameraRig.focusOnTile(tx, ty);
    }, issueMinimapOrder, registry.mapTemplates.get(map.templateId)?.biome);
  }

  private rebuildObserverView(snapshot: RenderSnapshot): void {
    const map = game.currentMap;
    if (!map) return;
    const target = game.world?.cameraRig.target;
    const viewerChanged = game.latestSnapshot?.viewerPlayerId !== snapshot.viewerPlayerId;
    const start = viewerChanged ? map.playerStarts[snapshot.viewerPlayerId] : undefined;
    this.disposeWorld();
    game.selectedIds.clear();
    game.pendingBuildDefId = null;
    setAttackMoveMode(false);
    setFlareMode(false);
    this.underAttack.reset();
    clearBuildingRuins();
    resetBattlefieldInput();
    resetHudForSession();
    const world = this.createWorld(map);
    this.attachBattlefield(world, map);
    world.cameraRig.focusOnTile(start?.tileX ?? target?.x ?? map.width / 2, start?.tileY ?? target?.z ?? map.height / 2);
    world.setPlaybackSpeed(this.currentSpeed);
  }

  private async onReady(msg: Extract<WorkerToClientMsg, { type: 'ready' }>, label: string, worker: Worker,
    previousView?: { x: number; z: number; selected: ReadonlySet<number> }, restore?: ArchiveMeta): Promise<void> {
    const { map, snapshot } = msg;
    game.currentMap = map;
    game.latestSnapshot = snapshot;
    const world = this.createWorld(map);
    this.audio.setMap(map);
    this.audio.update(snapshot, null, undefined, true, !this.playback && snapshot.tick === 0);
    this.attachBattlefield(world, map);
    const tc = snapshot.entities.find((e) => e.ownerId === game.localPlayerId && e.defId === 'town_center');
    const transport = msg.scenarioId && snapshot.entities.find((e) => e.ownerId === game.localPlayerId && e.defId === 'transport_ship');
    const centralBattle = msg.scenarioId === 'slope_march' || msg.scenarioId === 'siege_battle';
    const focus = transport ?? (centralBattle ? undefined : tc);
    const openingSelection = msg.scenarioId
      ? transport ?? snapshot.entities.find(e => e.ownerId === game.localPlayerId && e.kind === 'unit')
      : tc;
    if (previousView) {
      for (const entity of snapshot.entities) if (previousView.selected.has(entity.id)) game.selectedIds.add(entity.id);
      world.cameraRig.focusOnTile(previousView.x, previousView.z);
    } else {
      if (openingSelection && !game.readOnly) game.selectedIds.add(openingSelection.id);
      world.cameraRig.focusOnTile(focus ? focus.x / MILLI_TILE : map.width / 2, focus ? focus.y / MILLI_TILE : map.height / 2);
    }
    if (restore) restoreArchiveView(restore, snapshot, msg.garrisonedUnitIds);
    world.syncSnapshot(snapshot, game.selectedIds);
    updateBootProgress(96, '正在预热参战材质与水面光影');
    const isCurrent = () => worker === game.worker && game.world === world;
    await world.prepareOpening(isCurrent);
    if (!isCurrent()) return;
    this.handleMatchEvents(snapshot, msg.analytics);
    this.scoreboard.sync(snapshot);
    this.production.sync(snapshot);
    updateHud();

    const scenarioMeta = SANDBOX_SCENARIOS.find(s => s.id === msg.scenarioId);
    const mapName = scenarioMeta?.name ?? registry.mapTemplates.get(map.templateId)?.displayName ?? map.templateId;
    document.getElementById('map-name')!.textContent = mapName;
    document.getElementById('map-scale')!.textContent = `${map.width} × ${map.height}`;
    showToast(restore && !game.matchEnded ? `${label} · 已暂停，按 P 继续` : label);
    if (msg.compatibilityNote) showToast(msg.compatibilityNote, 'warn');
    dismissBootSplash();
    if (game.multiplayer) this.displaySpeed(this.currentSpeed);
    else this.setSpeed(restore || this.playback || game.matchEnded ? 0 : 1);
    if (debugOverlaysEnabled(this.devDrawer.getOverlayOptions())) postToWorker({ type: 'set_debug_overlays', enabled: true });
  }
}
