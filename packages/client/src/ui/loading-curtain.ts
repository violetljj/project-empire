import type { MapDocument, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS } from '@empire/sim';
import type { ClientToWorkerMsg } from '../worker/sim.worker.js';
import { MATCH_FORMAT_LABELS } from './lobby-roster.js';
import { hudIcon } from './svg-icons.js';
import './loading-curtain.css';

export type SessionInit = Extract<ClientToWorkerMsg, { type: 'init' | 'init_scenario' | 'init_replay' | 'init_lockstep' }>;
type Mode = '遭遇战' | '沙盒场景' | '录像回放' | '存档续战' | '多人联机' | '返回主城';
interface Briefing { mode: Mode; title: string; subtitle: string; format?: string }

function mapName(registry: ContentRegistry, id: string): string {
  return registry.mapTemplates.get(id)?.displayName ?? SANDBOX_SCENARIOS.find(s => s.id === id)?.name ?? id;
}

function sessionBriefing(init: SessionInit, label: string, registry: ContentRegistry): Briefing {
  const details = (civ: string | undefined, map: string, size: number, caption = mapName(registry, map)) =>
    battlefieldDetails(registry, civ, caption, size, size);
  switch (init.type) {
    case 'init': {
      const format = MATCH_FORMAT_LABELS[init.matchFormat ?? '1v1'];
      return { mode: '遭遇战', title: mapName(registry, init.templateId), format,
        subtitle: details(init.playerCivId, init.templateId, init.mapSize, format) };
    }
    case 'init_lockstep': {
      const { room, localPlayerId } = init;
      return { mode: '多人联机', title: `房间 ${room.roomCode}`,
        subtitle: details(room.seats.find(s => s.seatIndex === localPlayerId)?.civId, room.config.templateId, room.config.mapSize) };
    }
    case 'init_replay': {
      const { players, mapTemplateId, mapSizeTiles } = init.replay;
      return { mode: init.resume ? '存档续战' : '录像回放', title: label,
        subtitle: details(players.find(p => p.playerId === 0)?.civId, mapTemplateId, mapSizeTiles) };
    }
    case 'init_scenario': {
      const scene = SANDBOX_SCENARIOS.find(s => s.id === init.scenarioId)!;
      return init.showcase ? { mode: '返回主城', title: '帝国主城', subtitle: scene.name }
        : { mode: '沙盒场景', title: scene.name, subtitle: scene.description };
    }
  }
}

function battlefieldDetails(registry: ContentRegistry, civ: string | undefined, caption: string, width: number, height: number) {
  const civName = civ === 'random' ? '随机文明' : civ && (registry.civilizations.get(civ)?.displayName ?? civ);
  return [civName, caption, `${width}×${height}`].filter(Boolean).join(' · ');
}

const tips = [
  '弓手从高处向低处放箭，射程多一格。',
  '按住右键拖动，为部队拉开阵线。',
  '右击己方石墙，让选中的步弓手登上城垛。',
  '用拒马封住骑兵必经的隘口。',
  '霜冬浅滩结冰，步兵可踏冰过河。',
  '按 F4 查看各国的国力排行。',
  '按 F6 开关 AI 副官。',
  '按 Alt + F，在地图上标记求援或集火位置。',
  '按 F10 进入设置，可切换语音语言。',
  '按住 Shift 连点右键，为斥候规划路线。',
  '遇袭时按 Tab，跳转到事发地点。',
  '按住 Shift 训练，一次排入五名新兵。',
];
const stages = [['正在准备对局', 0], ['等待战场就绪', 33], ['正在载入战场画面', 67], ['载入完成', 100]] as const;

export class LoadingCurtain {
  readonly root = document.createElement('section');
  private ticket = 0;
  private tipIndex = 0;
  private tipTimer = 0;
  private hideTimer = 0;
  private frame = 0;

  constructor() {
    this.root.className = 'loading-curtain loading-scene';
    this.root.hidden = true;
    this.root.setAttribute('aria-labelledby', 'lc-title');
    this.root.innerHTML = `<div class="loading-art" aria-hidden="true"></div>
      <header class="loading-caption lc-brief">
        <div class="lc-brief-line">${hudIcon('compass')}<span class="lc-mode"></span></div>
        <h2 id="lc-title" class="loading-title"></h2><p class="lc-meta"></p>
      </header>
      <footer class="loading-footer">
        <p class="lc-tip loading-tip"><span></span></p>
        <div class="loading-progress">
          <div class="loading-reading"><span class="lc-stage" role="status" aria-atomic="true"></span><span class="lc-percent" aria-hidden="true"></span></div>
          <div class="lc-track loading-track" role="progressbar" aria-label="场景载入阶段进度" aria-valuemin="0" aria-valuemax="100"><i></i></div>
        </div>
      </footer>`;
    document.body.append(this.root);
  }

  private field(selector: string): HTMLElement { return this.root.querySelector<HTMLElement>(selector)!; }

  private stopTimers(): void {
    window.clearInterval(this.tipTimer);
    window.clearTimeout(this.hideTimer);
    window.cancelAnimationFrame(this.frame);
  }

  hide(): void {
    this.stopTimers();
    ++this.ticket;
    this.root.hidden = true;
    delete this.root.dataset.phase;
  }

  private reducedMotion(): boolean {
    return document.documentElement.dataset.motion === 'reduced' || window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  private stage(index: 0 | 1 | 2 | 3): void {
    const [label, value] = stages[index];
    this.field('.lc-stage').textContent = label;
    this.field('.lc-percent').textContent = `${value}%`;
    this.field('.lc-track').setAttribute('aria-valuenow', String(value));
    this.field('.lc-track i').style.transform = `scaleX(${value / 100})`;
  }

  startSession(init: SessionInit, label: string, registry: ContentRegistry) {
    const splash = document.getElementById('boot-splash');
    if (splash && !splash.classList.contains('done')) return;
    const brief = sessionBriefing(init, label, registry);
    const trip = this.show(brief);
    return {
      requested: trip.requested, reveal: trip.reveal, dismiss: trip.dismiss,
      rendering(map: MapDocument, snapshot: RenderSnapshot, playerId: number) {
        const civ = snapshot.players.find(p => p.playerId === playerId)?.civId;
        const name = mapName(registry, map.templateId);
        const caption = brief.format ?? (name === brief.title ? '' : name);
        trip.rendering(battlefieldDetails(registry, civ, caption, map.width, map.height));
      },
    };
  }

  show(briefing: Briefing) {
    this.stopTimers();
    const ticket = ++this.ticket;
    const current = () => ticket === this.ticket && this.root.dataset.phase === 'active';
    const nextTip = () => {
      this.field('.lc-tip span').textContent = tips[this.tipIndex]!;
      this.tipIndex = (this.tipIndex + 1) % tips.length;
    };
    this.field('.lc-mode').textContent = briefing.mode;
    this.field('#lc-title').textContent = briefing.title;
    this.field('.lc-meta').textContent = briefing.subtitle;
    this.root.dataset.phase = 'active';
    this.root.hidden = false;
    this.stage(0);
    nextTip();
    this.tipTimer = window.setInterval(nextTip, 6500);

    const dismiss = () => {
      if (!current()) return;
      this.stopTimers();
      this.root.dataset.phase = 'leaving';
      this.hideTimer = window.setTimeout(() => { this.root.hidden = true; }, this.reducedMotion() ? 0 : 180);
    };
    return {
      requested: () => { if (current()) this.stage(1); },
      rendering: (subtitle: string) => {
        if (!current()) return;
        this.field('.lc-meta').textContent = subtitle;
        this.stage(2);
      },
      reveal: () => {
        if (!current()) return;
        // The first frame draws the synchronized world/HUD; only the next one may uncover it.
        this.frame = window.requestAnimationFrame(() => {
          this.stage(3);
          this.frame = window.requestAnimationFrame(dismiss);
        });
      },
      dismiss,
    };
  }
}
