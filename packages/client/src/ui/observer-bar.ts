import { SIM_TPS, type AgeId, type PlayerHudState, type RenderSnapshot, type ResourceType } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { diplomacyRelations } from './diplomacy-modal.js';
import { factionColor, formatMatchTime } from './postmatch-charts.js';
import { rankPowers } from './power-scoreboard.js';
import { hudIcon } from './svg-icons.js';
import './observer-bar.css';

export interface ObserverControls {
  onPlay(playing: boolean): void;
  onSpeed(speed: number): void;
  onSeek(tick: number): void;
  onView(playerId: number): void;
  onTakeover?(playerId: number): void;
  onRelease?(): void;
  onExit(): void;
}

export interface ObserverBarState {
  visible: boolean;
  viewable: boolean;
  takeoverAvailable?: boolean;
  releaseAvailable?: boolean;
  replay?: { endTick: number; playing: boolean; speed: number };
}

const AGES: Record<AgeId, string> = { dark: '黑暗', feudal: '封建', castle: '城堡', imperial: '帝王' };
const RESOURCES = { food: '食物', wood: '木材', gold: '黄金', stone: '石料' } satisfies Record<ResourceType, string>;
const RESOURCE_KEYS = Object.keys(RESOURCES) as ResourceType[];
const SPEEDS = [0.5, 1, 2, 4, 8, 16];
const POINTS = new Intl.NumberFormat('zh-CN');

export function createIntentBadge() {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = 'observer-intent';
  element.hidden = true;
  let active: PlayerHudState['strategicIntent'];
  element.addEventListener('click', () => {
    if (active?.x === undefined || active.y === undefined) return;
    window.dispatchEvent(new CustomEvent('empire:focus-world', { detail: { x: active.x, y: active.y } }));
  });
  return {
    element,
    update(player: Pick<PlayerHudState, 'strategicIntent' | 'defeated'>, tick: number): void {
      const intent = player.strategicIntent;
      active = !player.defeated && intent && intent.sinceTick <= tick ? intent : undefined;
      if (element.hidden !== !active) element.hidden = !active;
      if (!active) return;
      const headline = `谋划：${active.headline}`;
      const detail = `战略判断：${active.rationale}\n备选方案：${active.fallback}`;
      if (element.textContent !== headline) element.textContent = headline;
      if (element.title !== detail) element.title = detail;
      const readOnly = active.x === undefined || active.y === undefined;
      if (element.getAttribute('aria-disabled') !== String(readOnly)) {
        element.setAttribute('aria-disabled', String(readOnly));
      }
    },
  };
}

type SeatRow = {
  group: HTMLElement;
  row: HTMLButtonElement;
  intent: ReturnType<typeof createIntentBadge>;
  team: HTMLElement;
  age: HTMLElement;
  score: HTMLElement;
  population: HTMLElement;
  resources: HTMLElement[];
  relations: HTMLElement;
};

export class ObserverBar {
  private readonly root = document.createElement('aside');
  private readonly toggle: HTMLButtonElement;
  private readonly roster: HTMLElement;
  private readonly teams: HTMLElement;
  private readonly viewer: HTMLSelectElement;
  private readonly takeover: HTMLButtonElement;
  private readonly release: HTMLButtonElement;
  private readonly transport: HTMLElement;
  private readonly togglePlayback: HTMLButtonElement;
  private readonly speed: HTMLSelectElement;
  private readonly scrubber: HTMLInputElement;
  private readonly time: HTMLElement;
  private readonly rows = new Map<number, SeatRow>();
  private rosterKey = '';
  private controlsKey = '';
  private teamKey = '';
  private expanded = true;
  private scrubbing = false;
  private lastRefresh = -Infinity;
  private latestSnapshot: RenderSnapshot | null = null;
  private state?: ObserverBarState;
  private pendingView?: number;

  constructor(
    private readonly actions: ObserverControls,
    private readonly registry?: Pick<ContentRegistry, 'civilizations'>,
  ) {
    this.root.id = 'observer-bar';
    this.root.className = 'glass';
    this.root.hidden = true;
    this.root.setAttribute('aria-label', '观战总览与国力榜');
    this.root.innerHTML = `
      <div class="observer-header">
        <button type="button" class="observer-expand" aria-controls="observer-roster" aria-expanded="true" title="展开或收起观战总览（F4）">观战总览</button>
        <select id="observer-view" aria-label="观战视角" hidden></select>
      </div>
      <button id="observer-takeover" type="button" hidden disabled>御驾亲征 · 接管此国</button>
      <button id="observer-release" type="button" hidden data-tip-title="退居观战" data-tip="把本国交还 AI 继续作战，你转为观战视角">交还 AI</button>
      <div id="observer-roster" aria-label="各势力强度与经济总览"></div>
      <div class="observer-teams" hidden></div>
      <div id="replay-controls" aria-label="录像回放控制" hidden>
        <button id="replay-toggle" type="button" data-tip-title="播放 / 暂停录像" data-tip-key="Space">暂停</button>
        <select id="replay-speed" aria-label="回放倍速" data-tip-title="回放倍速" data-tip-key="[ / ]">
          ${SPEEDS.map(speed => `<option value="${speed}">${speed}×</option>`).join('')}
        </select>
        <button type="button" data-replay-step="-5" aria-label="快退 5 秒" data-tip-title="快退 5 秒" data-tip-key="←">−5秒</button>
        <button type="button" data-replay-step="5" aria-label="快进 5 秒" data-tip-title="快进 5 秒" data-tip-key="→">+5秒</button>
        <span id="replay-time"></span>
        <button id="replay-exit" type="button">退出回放</button>
        <input id="replay-seek" aria-label="录像进度" type="range" min="0" max="0" value="0">
      </div>`;
    document.getElementById('hud')!.append(this.root);
    this.toggle = this.root.querySelector('.observer-expand')!;
    this.roster = this.root.querySelector('#observer-roster')!;
    this.teams = this.root.querySelector('.observer-teams')!;
    this.viewer = this.root.querySelector('#observer-view')!;
    this.takeover = this.root.querySelector('#observer-takeover')!;
    this.release = this.root.querySelector('#observer-release')!;
    this.transport = this.root.querySelector('#replay-controls')!;
    this.togglePlayback = this.root.querySelector('#replay-toggle')!;
    this.speed = this.root.querySelector('#replay-speed')!;
    this.scrubber = this.root.querySelector('#replay-seek')!;
    this.time = this.root.querySelector('#replay-time')!;

    this.toggle.addEventListener('click', () => this.toggleRoster());
    this.viewer.addEventListener('change', () => this.selectView(Number(this.viewer.value)));
    this.takeover.addEventListener('click', () => {
      if (!this.takeover.disabled && this.latestSnapshot) actions.onTakeover?.(this.latestSnapshot.viewerPlayerId);
    });
    this.release.addEventListener('click', () => {
      if (this.state?.releaseAvailable) actions.onRelease?.();
    });
    this.togglePlayback.addEventListener('click', () => {
      if (this.state?.replay) actions.onPlay(!this.state.replay.playing);
    });
    this.speed.addEventListener('change', () => actions.onSpeed(Number(this.speed.value)));
    for (const button of this.transport.querySelectorAll<HTMLButtonElement>('[data-replay-step]')) {
      button.addEventListener('click', () => this.seekBySeconds(Number(button.dataset.replayStep)));
    }
    this.scrubber.addEventListener('input', () => {
      this.scrubbing = true;
      this.updateTime(this.scrubber.valueAsNumber);
    });
    this.scrubber.addEventListener('change', () => {
      this.scrubbing = false;
      this.lastRefresh = -Infinity;
      actions.onSeek(this.scrubber.valueAsNumber);
    });
    this.scrubber.addEventListener('pointercancel', () => {
      this.scrubbing = false;
      this.lastRefresh = -Infinity;
    });
    this.root.querySelector('#replay-exit')!.addEventListener('click', actions.onExit);
    window.addEventListener('keydown', event => this.replayHotkey(event), { capture: true });
  }

  private selectView(playerId: number): void {
    if (this.pendingView === undefined && this.latestSnapshot?.viewerPlayerId === playerId) return;
    this.pendingView = playerId;
    this.takeover.disabled = true;
    this.actions.onView(playerId);
  }

  private seekBySeconds(seconds: number): void {
    const replay = this.state?.replay;
    if (!replay || !this.latestSnapshot) return;
    this.actions.onSeek(Math.max(0, Math.min(replay.endTick, this.latestSnapshot.tick + seconds * SIM_TPS)));
  }

  private replayHotkey(event: KeyboardEvent): void {
    const replay = this.state?.replay;
    if (!replay || !this.isVisible() || event.defaultPrevented || event.isComposing ||
        event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || document.querySelector('dialog[open]')) return;
    const target = event.target;
    if (target instanceof HTMLElement && target !== this.scrubber) {
      if (target.isContentEditable || target.closest('input,select,textarea') ||
          (event.code === 'Space' && target.closest('button,summary,a[href],[role="button"]'))) return;
    }
    switch (event.code) {
      case 'Space':
        if (!event.repeat) this.actions.onPlay(!replay.playing);
        break;
      case 'ArrowLeft':
      case 'ArrowRight':
        if (!event.repeat) this.seekBySeconds(event.code === 'ArrowRight' ? 5 : -5);
        break;
      case 'BracketRight':
      case 'BracketLeft': {
        const next = event.code === 'BracketRight' ? SPEEDS.find(n => n > replay.speed) : SPEEDS.findLast(n => n < replay.speed);
        if (next !== undefined && !event.repeat) this.actions.onSpeed(next);
        break;
      }
      default: return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
  }

  isVisible(): boolean {
    return !this.root.hidden;
  }

  toggleRoster(): boolean {
    if (!this.state?.visible) return false;
    this.expanded = !this.expanded;
    this.toggle.setAttribute('aria-expanded', String(this.expanded));
    this.roster.hidden = !this.expanded;
    if (!this.expanded) this.teams.hidden = true;
    this.lastRefresh = -Infinity;
    if (this.expanded) this.sync(this.latestSnapshot, this.state);
    return true;
  }

  sync(snapshot: RenderSnapshot | null, state?: ObserverBarState): void {
    if (!snapshot || !state || !(state.visible || state.releaseAvailable)) {
      if (!this.root.hidden) {
        this.root.hidden = true;
        this.lastRefresh = -Infinity;
        this.scrubbing = false;
        this.controlsKey = '';
      }
      this.latestSnapshot = null;
      this.pendingView = undefined;
      this.state = undefined;
      return;
    }
    if (this.root.hidden) this.root.hidden = false;
    this.latestSnapshot = snapshot;
    this.state = state;
    this.release.hidden = !state.releaseAvailable || !this.actions.onRelease;
    this.root.classList.toggle('observer-release-only', !state.visible);
    if (!state.visible) {
      this.pendingView = undefined;
      this.lastRefresh = -Infinity;
      return;
    }
    if (snapshot.viewerPlayerId === this.pendingView) this.pendingView = undefined;
    this.takeover.hidden = !state.takeoverAvailable || !this.actions.onTakeover;
    if (!this.takeover.hidden) {
      const country = snapshot.players.find(player => player.playerId === snapshot.viewerPlayerId);
      this.takeover.disabled = this.pendingView !== undefined || !country || country.defeated;
      this.takeover.title = !country ? '先选择一个国家的视角' : country.defeated ? '该国已经灭亡' : '亲自指挥该国的军队与建设';
    }
    const rosterKey = snapshot.players.map(player => `${player.playerId}/${player.civId}/${player.colorIndex}`).join(';');
    const rosterChanged = this.rosterKey !== rosterKey;
    if (rosterChanged) {
      this.rosterKey = rosterKey;
      this.rebuildRoster(snapshot.players);
    }
    if (this.expanded) {
      for (const player of snapshot.players) this.rows.get(player.playerId)!.intent.update(player, snapshot.tick);
    }
    const replay = state.replay;
    const controlsKey = `${snapshot.viewerPlayerId}:${state.viewable}:${replay?.endTick}:${replay?.playing}:${replay?.speed}`;
    if (rosterChanged || controlsKey !== this.controlsKey) {
      this.controlsKey = controlsKey;
      this.updateControls(snapshot.viewerPlayerId, state);
      this.lastRefresh = -Infinity;
    }
    const now = performance.now();
    if (now - this.lastRefresh < 250) return;
    this.lastRefresh = now;
    if (this.expanded) {
      const { standings, comparison, multipleTeams } = rankPowers(snapshot.players);
      standings.forEach(({ player, total }, index) => {
        const seat = this.rows.get(player.playerId)!;
        const slot = this.roster.children[index] ?? null;
        if (seat.group !== slot) this.roster.insertBefore(seat.group, slot);
        this.updateRow(seat, player, total, multipleTeams);
      });
      this.updateTeams(comparison);
    } else {
      this.teams.hidden = true;
    }
    if (replay && !this.scrubbing) {
      const tick = Math.min(snapshot.tick, replay.endTick);
      this.scrubber.value = String(tick);
      this.updateTime(tick);
    }
  }

  private rebuildRoster(players: readonly PlayerHudState[]): void {
    const all = new Option('上帝全图视角', '-1');
    this.viewer.replaceChildren(all);
    this.rows.clear();
    this.roster.replaceChildren();
    for (const player of players) {
      const name = this.registry?.civilizations.get(player.civId)?.displayName ?? player.name;
      this.viewer.add(new Option(`${player.playerId + 1} 号 · ${name}`, String(player.playerId)));
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'observer-seat';
      row.style.setProperty('--seat-color', factionColor(player.colorIndex));
      row.innerHTML = `
        <strong class="observer-name"></strong><small data-team></small><span data-age></span><span data-score></span><span data-pop></span>
        <span class="observer-resources">
          ${RESOURCE_KEYS.map(key => `<span class="observer-res" aria-label="${RESOURCES[key]}" data-tip-title="${RESOURCES[key]}">${hudIcon(key)}<span data-amount></span></span>`).join('')}
          <small data-relations hidden></small>
        </span>`;
      row.querySelector('.observer-name')!.textContent = `${player.playerId + 1} · ${name}`;
      row.addEventListener('click', () => this.selectView(player.playerId));
      // Selecting a country's view and focusing its battle plan are independent keyboard actions.
      const group = document.createElement('div');
      group.className = 'observer-country';
      const intent = createIntentBadge();
      group.append(row, intent.element);
      this.roster.append(group);
      this.rows.set(player.playerId, {
        group, row, intent,
        team: row.querySelector('[data-team]')!,
        age: row.querySelector('[data-age]')!,
        score: row.querySelector('[data-score]')!,
        population: row.querySelector('[data-pop]')!,
        resources: [...row.querySelectorAll<HTMLElement>('[data-amount]')],
        relations: row.querySelector('[data-relations]')!,
      });
    }
  }

  private updateControls(playerId: number, state: ObserverBarState): void {
    this.viewer.hidden = !state.viewable;
    this.viewer.value = String(playerId);
    for (const [id, seat] of this.rows) {
      seat.row.disabled = !state.viewable;
      if (state.viewable) seat.row.setAttribute('aria-pressed', String(id === playerId));
      else seat.row.removeAttribute('aria-pressed');
    }
    const replay = state.replay;
    this.transport.hidden = !replay;
    if (!replay) return;
    this.speed.value = String(replay.speed);
    this.togglePlayback.textContent = replay.playing ? '暂停' : '播放';
    this.scrubber.max = String(replay.endTick);
    this.scrubber.disabled = replay.endTick === 0;
  }

  private updateTime(tick: number): void {
    const time = formatMatchTime(tick);
    const total = formatMatchTime(this.state?.replay?.endTick ?? 0);
    this.time.textContent = `${time} / ${total}`;
    this.scrubber.setAttribute('aria-valuetext', `${time}，总时长 ${total}`);
  }

  private updateRow(seat: SeatRow, player: PlayerHudState, powerTotal: number, multipleTeams: boolean): void {
    const players = this.latestSnapshot!.players;
    seat.relations.hidden = players.length < 3;
    if (!seat.relations.hidden) {
      const { allies, enemies } = diplomacyRelations(player, players);
      const counts = `盟${allies.length} · 战${enemies.length}`;
      if (seat.relations.textContent !== counts) seat.relations.textContent = counts;
    }
    seat.team.textContent = multipleTeams ? `${player.team + 1}队` : '';
    seat.age.textContent = AGES[player.age];
    seat.score.textContent = POINTS.format(powerTotal);
    seat.population.textContent = `${player.population}/${player.populationCap}`;
    seat.population.title = '人口 / 人口上限';
    const r = player.powerRating;
    seat.row.title = r
      ? `综合强度 ${POINTS.format(powerTotal)}（经济 ${POINTS.format(r.economy)} · 军事 ${POINTS.format(r.military)} · 科技 ${POINTS.format(r.technology)} · 疆域 ${POINTS.format(r.expansion)}）· 点击切换视角`
      : `积分 ${POINTS.format(powerTotal)} · 点击切换视角`;
    seat.row.classList.toggle('observer-eliminated', player.defeated);
    RESOURCE_KEYS.forEach((key, index) => { seat.resources[index]!.textContent = String(player.resources[key]); });
  }

  private updateTeams(teams: readonly { team: number; total: number; colorIndex: number }[]): void {
    const key = teams.map(t => `${t.team}/${t.total}/${t.colorIndex}`).join(';');
    if (key === this.teamKey) {
      this.teams.hidden = !teams.length;
      return;
    }
    this.teamKey = key;
    this.teams.replaceChildren();
    this.teams.hidden = !teams.length;
    if (!teams.length) return;
    const bar = document.createElement('div');
    bar.className = 'observer-team-bar';
    for (const team of teams) {
      const label = document.createElement('span');
      label.textContent = `第${team.team + 1}队 ${POINTS.format(team.total)}`;
      const color = factionColor(team.colorIndex);
      label.style.setProperty('--seat-color', color);
      this.teams.append(label);
      const seg = document.createElement('i');
      seg.style.flexGrow = String(Math.max(0, team.total));
      seg.style.background = color;
      bar.append(seg);
    }
    this.teams.append(bar);
  }
}
