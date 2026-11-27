import type { MapDocument, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS } from '@empire/sim';
import type { ClientToWorkerMsg } from '../worker/sim.worker.js';
import { MATCH_FORMAT_LABELS } from './lobby-roster.js';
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
  '弓手从高处向低处放箭，射程多一格。让敌军来爬坡。',
  '选中陆军，按住右键拖出至少一格半：拖多宽，阵线就铺多宽。',
  '选中步弓手，右击己方已建成的石墙，让弓手登上城垛。',
  '把拒马铺在骑兵必经的隘口，再用长矛兵守住两翼。',
  '霜冬河面结冰，步兵可借冰面过浅滩；水上的舰船要等解冻。',
  '按 F4 查看文明强度榜。领先的是谁，不只看眼前这一队兵。',
  '单人对局按 F6 把事务交给 AI 副官；再按一次，收回指挥权。',
  '按 Alt + F 选择集火或求援信号，再点地图，让盟友知道打哪里。',
  '在 F10 设置中可切换中、英、日三种语音，不必退出对局。',
  '按住 Shift 连点右键，可给斥候排好一整条探路路线。',
  '遇袭时按 Tab 跳到事发地点，再按一次可巡看其他战线。',
  '多选同类军营，按住 Shift 训练，一次排入五名新兵并分摊队列。',
];
const stages = [['推演山川地形', 14], ['集结诸国军马', 46], ['渲染战场光影', 81], ['万事俱备', 100]] as const;

// Engraved brass limb, turning chapter ring and a stationary two-tone compass rose.
const compass = `<svg class="lc-compass" viewBox="-112 -112 224 224" fill="none" aria-hidden="true">
  <circle r="88" fill="#251713" stroke="#92683f"/><circle r="84" stroke="#d6af70"/>
  <g class="lc-orbit" stroke="#d2a769">
    <circle r="79" stroke-width="5" stroke-dasharray="0.9 4.1" pathLength="360"/>
    ${Array.from({ length: 12 }, (_, i) => `<path transform="rotate(${i * 30})" d="M0-76v7m-3-3 3 4 3-4"/>`).join('')}
  </g>
  <g stroke="#956d44" stroke-width=".8"><circle r="64"/><circle r="46"/>
    <path d="M0-64 64 0 0 64-64 0ZM-45-45h90v90h-90ZM0-91v182M-91 0H91"/></g>
  ${Array.from({ length: 4 }, (_, i) => `<g transform="rotate(${i * 90})">
    <path d="m0-62 10 51L0 0Z" fill="${i ? '#e3c18a' : '#e4774e'}"/>
    <path d="m0-62-10 51L0 0Z" fill="${i ? '#9a7449' : '#8e3126'}"/>
    <path d="m32-32-12 24L0 0Z" fill="#c29458"/><path d="m32-32-24 12L0 0Z" fill="#775436"/></g>`).join('')}
  <circle r="8" fill="#491f18" stroke="#e2be7d"/><circle r="3" fill="#ebcd94"/>
  <g fill="#cfaf80" font-size="10" text-anchor="middle" dominant-baseline="central">
    <text y="-101">北</text><text x="101">东</text><text y="101">南</text><text x="-101">西</text></g></svg>`;

// Static contour engraving; no bitmap fetch, texture or canvas to warm up during a hand-off.
const mountains = `<svg class="lc-horizon" viewBox="0 0 1440 270" preserveAspectRatio="none" aria-hidden="true">
  <defs><pattern id="lc-hatch" patternUnits="userSpaceOnUse" width="7" height="7">
    <path d="M0 7 7 0" stroke="#b48c59" opacity=".22" stroke-width=".7"/></pattern></defs>
  <path d="M0 40 46 75 58 73 106 109 155 83 186 107 202 108 299 175 350 160 408 189 430 187 463 201 520 184 616 224 721 211 792 223 886 176 926 185 1028 127 1081 142 1146 100 1165 98 1210 59 1254 75 1321 20 1344 35 1361 32 1440 80V270H0Z"
    fill="url(#lc-hatch)" stroke="#8e6742" stroke-width=".8"/>
  <path d="M0 105 94 133 148 115 275 197 335 187 437 221 542 219 646 246 811 237 928 206 1011 215 1179 127 1240 133 1330 68 1381 89 1440 61V270H0Z"
    fill="#211614" stroke="#78533b"/>
  <path d="M0 150 107 159 175 151 310 219 397 210 542 238M908 242 995 219 1042 226 1185 157 1247 166 1334 124 1370 140 1440 103"
    fill="none" stroke="#916b44" stroke-width=".8"/></svg>`;

export class LoadingCurtain {
  readonly root = document.createElement('section');
  private ticket = 0;
  private tipIndex = 0;
  private stageTimer = 0;
  private tipTimer = 0;
  private hideTimer = 0;
  private frame = 0;

  constructor() {
    this.root.className = 'loading-curtain';
    this.root.hidden = true;
    this.root.setAttribute('aria-labelledby', 'lc-title');
    this.root.innerHTML = `${mountains}<div class="lc-folio"><div class="lc-plate">${compass}</div>
      <div class="lc-brief"><span class="lc-mode"></span><h2 id="lc-title"></h2><p class="lc-meta"></p>
        <div class="lc-reading"><span class="lc-stage" role="status"></span><span class="lc-percent" aria-hidden="true"></span></div>
        <div class="lc-track" role="progressbar" aria-label="场景载入进度" aria-valuemin="0" aria-valuemax="100"><i></i></div>
      </div><aside class="lc-tip"><b>行军要诀</b><span></span></aside></div>`;
    document.body.append(this.root);
  }

  private field(selector: string): HTMLElement { return this.root.querySelector<HTMLElement>(selector)!; }

  private stopTimers(): void {
    window.clearTimeout(this.stageTimer);
    window.clearInterval(this.tipTimer);
    window.clearTimeout(this.hideTimer);
    window.cancelAnimationFrame(this.frame);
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
      reveal: trip.reveal, dismiss: trip.dismiss,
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
    this.stageTimer = window.setTimeout(() => this.stage(1), 180);
    this.tipTimer = window.setInterval(nextTip, 6500);

    const dismiss = () => {
      if (!current()) return;
      this.stopTimers();
      this.root.dataset.phase = 'leaving';
      this.hideTimer = window.setTimeout(() => { this.root.hidden = true; }, this.reducedMotion() ? 0 : 360);
    };
    return {
      rendering: (subtitle: string) => {
        if (!current()) return;
        window.clearTimeout(this.stageTimer);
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
