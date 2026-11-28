import { FogState, MILLI_TILE, type RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { game } from '../app/game-state.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import { hudIcon } from './svg-icons.js';
import './advisor-guide.css';

const lessons = [
  ['兴建帝国', '选中村民，右键资源开始采集。再从建造栏放下一座房屋或兵营，等它完工。'],
  ['统御视角与编队', '空选时按住右键拖动镜头。也可选兵按 Ctrl+1 建队，或选中生产建筑按 G 后点地设置集结点。'],
  ['时代跃迁', '选中城镇中心晋升封建时代。选定一条地标路线，再派村民完成地标。'],
  ['战术攻防', '选陆军按住 Alt 拖动右键展开阵线，或切换战斗姿态。步弓手也可右键登上己方石墙。'],
  ['决胜帝国', '派斥候探明神圣遗址，或点威望吊牌颁布敕令。率军攻取战局胜利也能完成此步。'],
] as const;
const preferenceKey = 'empire.advisor.dismissed';
type PreferenceStore = Pick<Storage, 'getItem' | 'setItem'>;

export class AdvisorProgress {
  private readonly marks = lessons.map(() => false);
  private readonly openingBuildings = new Set<number>();
  private readonly rallies = new Map<number, { x?: number; y?: number; target?: number }>();
  private gathered = false;
  private built = false;
  private closed = false;

  constructor(private readonly registry: ContentRegistry, private readonly store: PreferenceStore | null) {
    try { this.closed = store?.getItem(preferenceKey) === '1'; } catch { /* Page-only preference. */ }
  }

  get completed(): readonly boolean[] { return this.marks; }
  get dismissed(): boolean { return this.closed; }
  dismiss(): void { this.setClosed(true); }
  reopen(): void { this.setClosed(false); }
  notePan(): void { this.marks[1] = true; }

  private setClosed(value: boolean): void {
    this.closed = value;
    try { this.store?.setItem(preferenceKey, value ? '1' : '0'); } catch { /* Keep it for this visit. */ }
  }

  reset(): void {
    this.marks.fill(false);
    this.openingBuildings.clear();
    this.rallies.clear();
    this.gathered = this.built = false;
  }

  private teachesBuilding(id: string): boolean {
    const tags = this.registry.entities.get(id)?.tags;
    return !!(tags?.includes('house') || tags?.includes('barracks'));
  }

  update(snapshot: RenderSnapshot, playerId: number, hasGroup = false): void {
    if (snapshot.viewerPlayerId !== playerId || this.closed || this.marks.every(Boolean)) return;
    const player = snapshot.players.find(p => p.playerId === playerId);
    if (!player || player.autopilotEnabled) return;
    const workers = player.gatherersByResource;
    this.gathered ||= !!workers && workers.food + workers.wood + workers.gold + workers.stone > 0;
    this.marks[1] ||= hasGroup;
    this.marks[2] ||= player.age !== 'dark';
    this.marks[4] ||= !!player.activeEdict;
    for (const event of snapshot.events) {
      if (event.type === 'building_completed' && event.ownerId === playerId && this.teachesBuilding(event.defId)) this.built = true;
      if ((event.type === 'edict_enacted' && event.playerId === playerId) ||
          (event.type === 'sacred_site_captured' && event.ownerId === playerId) ||
          (event.type === 'game_over' && event.winnerTeam === player.team)) this.marks[4] = true;
    }
    const formations = (snapshot as ClientBattleSnapshot).activeFormations;
    for (const unit of snapshot.entities) {
      if (!this.marks[4] && unit.sacredCaptureProgress !== undefined) {
        const cell = Math.floor(unit.y / MILLI_TILE) * snapshot.mapWidth + Math.floor(unit.x / MILLI_TILE);
        this.marks[4] = unit.sacredOwnerId === playerId || snapshot.fogGrid[cell] === FogState.VISIBLE;
      }
      if (unit.ownerId !== playerId || unit.hp <= 0) continue;
      if (unit.kind === 'building') {
        if (!this.marks[1]) {
          const previous = this.rallies.get(unit.id);
          if (!previous) this.rallies.set(unit.id, { x: unit.rallyX, y: unit.rallyY, target: unit.rallyTargetEntityId });
          else if (unit.rallyX !== undefined && unit.rallyY !== undefined) {
            this.marks[1] = unit.rallyX !== previous.x || unit.rallyY !== previous.y || unit.rallyTargetEntityId !== previous.target;
          }
        }
        if (!this.built && unit.constructionProgress === 1 && this.teachesBuilding(unit.defId)) {
          if (snapshot.tick === 0) this.openingBuildings.add(unit.id);
          else if (!this.openingBuildings.has(unit.id)) this.built = true;
        }
      } else if (unit.kind === 'unit') {
        this.gathered ||= unit.action === 'gathering';
        if (!this.marks[3] && (unit.mountedOnWallId !== undefined || formations?.has(unit.id) ||
            (unit.stance && unit.stance !== 'aggressive') || (unit.formation && unit.formation !== 'box'))) {
          this.marks[3] = this.registry.entities.get(unit.defId)?.tags.includes('military') ?? false;
        }
      }
    }
    this.marks[0] = this.gathered && this.built;
  }
}

export class AdvisorGuide {
  private readonly progress: AdvisorProgress;
  private readonly root = document.createElement('aside');
  private readonly toggle: HTMLButtonElement;
  private readonly detail: HTMLElement;
  private readonly title: HTMLElement;
  private readonly instruction: HTMLElement;
  private readonly tally: HTMLElement;
  private readonly steps: HTMLElement[];
  private available = false;
  private opened = false;
  private requested = false;
  private rendered = '';

  constructor(private readonly state: typeof game, registry: ContentRegistry) {
    let store: Storage | null = null;
    try { store = window.localStorage; } catch { /* Private browsing may deny access. */ }
    this.progress = new AdvisorProgress(registry, store);
    this.root.id = 'advisor-guide';
    this.root.hidden = true;
    this.root.setAttribute('aria-label', '帝国幕僚');
    this.root.innerHTML = `<div class="advisor-bar"><button class="advisor-toggle" type="button" aria-controls="advisor-detail" aria-expanded="false">
        ${hudIcon('archives')}<span>帝国幕僚</span><small></small><i aria-hidden="true"></i></button>
        <button class="advisor-dismiss" type="button" aria-label="关闭帝国幕僚引导" title="关闭引导，可从 ? 帮助重新开启">×</button></div>
      <section id="advisor-detail" hidden><div class="advisor-heading" aria-live="polite"></div>
        <p></p><ol aria-label="五步上手">${lessons.map(([name]) => `<li aria-label="${name}" title="${name}"></li>`).join('')}</ol></section>`;
    this.toggle = this.root.querySelector('button')!;
    this.detail = this.root.querySelector('section')!;
    this.title = this.root.querySelector('.advisor-heading')!;
    this.instruction = this.root.querySelector('p')!;
    this.tally = this.toggle.querySelector('small')!;
    this.steps = [...this.detail.querySelectorAll('li')];
    this.toggle.addEventListener('click', () => { this.opened = !this.opened; this.draw(); });
    this.root.querySelector('.advisor-dismiss')!.addEventListener('click', () => {
      this.progress.dismiss();
      this.opened = this.requested = false;
      this.root.hidden = true;
      document.getElementById('btn-hotkey-help')?.focus({ preventScroll: true });
    });
    document.getElementById('hud')!.append(this.root);
    this.mountHelp();
    this.watchPan();
  }

  private mountHelp(): void {
    const mount = (): boolean => {
      const dialog = document.querySelector<HTMLDialogElement>('#hotkey-help-modal');
      const book = dialog?.querySelector('.hotkey-book');
      if (!dialog || !book) return false;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'advisor-help';
      button.textContent = '开启帝国幕僚引导';
      button.addEventListener('click', () => {
        this.progress.reopen();
        this.opened = this.requested = true;
        dialog.close();
        if (this.available) { this.root.hidden = false; this.draw(); this.toggle.focus({ preventScroll: true }); }
      });
      book.append(button);
      return true;
    };
    if (!mount()) {
      // Keyboard help is created after the asynchronous asset manifest load.
      const observer = new MutationObserver(() => { if (mount()) observer.disconnect(); });
      observer.observe(document.body, { childList: true });
    }
  }

  private watchPan(): void {
    const canvas = document.getElementById('game-canvas')!;
    let drag: { id: number; px: number; py: number; x: number; z: number } | undefined;
    canvas.addEventListener('pointerdown', e => {
      const at = this.state.world?.cameraRig.target;
      if (e.button === 2 && at && !this.root.hidden && !this.progress.completed[1]) {
        drag = { id: e.pointerId, px: e.clientX, py: e.clientY, x: at.x, z: at.z };
      }
    });
    canvas.addEventListener('pointercancel', () => { drag = undefined; });
    window.addEventListener('pointerup', e => {
      const start = drag;
      if (!start || e.pointerId !== start.id || e.button !== 2) return;
      drag = undefined;
      if (Math.hypot(e.clientX - start.px, e.clientY - start.py) < 6) return;
      queueMicrotask(() => {
        const at = this.state.world?.cameraRig.target;
        if (this.available && at && (at.x !== start.x || at.z !== start.z)) { this.progress.notePan(); this.draw(); }
      });
    });
  }

  reset(): void {
    this.progress.reset();
    this.available = false;
    this.root.hidden = true;
    this.opened = this.requested;
    this.rendered = '';
  }

  sync(snapshot: RenderSnapshot, regularMatch: boolean): void {
    const playerId = this.state.localPlayerId;
    this.available = !this.state.readOnly && !this.state.matchEnded && snapshot.viewerPlayerId === playerId &&
      !snapshot.players.some(p => p.playerId === playerId && (p.defeated || p.autopilotEnabled));
    const visible = this.available && !this.progress.dismissed && (this.requested || (regularMatch && !navigator.webdriver));
    if (this.root.hidden === visible) this.root.hidden = !visible;
    if (!visible) return;
    this.progress.update(snapshot, playerId, [...this.state.controlGroups.values()].some(ids => ids.length > 0));
    this.draw();
  }

  private draw(): void {
    const marks = this.progress.completed;
    const key = marks.join('') + this.opened;
    if (this.rendered === key) return;
    this.rendered = key;
    const next = marks.indexOf(false);
    this.toggle.setAttribute('aria-expanded', String(this.opened));
    this.detail.hidden = !this.opened;
    this.tally.textContent = `${marks.filter(Boolean).length}/5`;
    this.title.textContent = next < 0 ? '五项训练已完成' : lessons[next]![0];
    this.instruction.hidden = next < 0;
    this.instruction.textContent = next < 0 ? '' : lessons[next]![1];
    this.steps.forEach((item, i) => {
      item.dataset.state = marks[i] ? 'done' : i === next ? 'current' : 'pending';
      item.textContent = marks[i] ? '✓' : String(i + 1);
      item.setAttribute('aria-label', `${lessons[i]![0]}，${marks[i] ? '已完成' : i === next ? '进行中' : '待完成'}`);
    });
  }
}
