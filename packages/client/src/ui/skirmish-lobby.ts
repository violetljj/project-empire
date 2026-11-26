import type { AIDifficulty } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

export interface SkirmishLaunchConfig {
  playerCivId: string;
  enemyCivId: string;
  aiDifficulty: AIDifficulty;
  templateId: string;
  mapSize: number;
  seed: number;
}

const ARCHETYPE_BADGES: Record<string, { label: string; color: string }> = {
  aegis_kingdom: { label: '铁壁重骑', color: '#3b82f6' },
  steppe_khanate: { label: '游牧弓骑', color: '#f59e0b' },
  xuanyao_dynasty: { label: '连弩科技', color: '#ef4444' },
  crescent_sultanate: { label: '骆驼商贸', color: '#10b981' },
  frostwolf_jarldom: { label: '狂战步兵海', color: '#38bdf8' },
  aurelian_empire: { label: '帝都反制', color: '#a855f7' },
  solaris_dominion: { label: '无马神权', color: '#eab308' },
  ironforge_guild: { label: '重工火药', color: '#f97316' },
};

const DIFFICULTIES: Array<{ id: AIDifficulty; name: string; desc: string }> = [
  { id: 'casual', name: '休闲', desc: '温和发育节奏，适合轻松体验' },
  { id: 'standard', name: '标准', desc: '均衡经济与侦察，标准遭遇战' },
  { id: 'hard', name: '困难', desc: '紧凑升级节奏与动态转兵反制' },
  { id: 'grandmaster', name: '宗师', desc: '高强度多线袭扰与拉扯微操' },
];

/**
 * Skirmish Lobby Modal allowing players to inspect all 8 asymmetric civilizations,
 * pick enemy civ, AI difficulty, random map template, map size, and deterministic seed.
 */
export class SkirmishLobbyModal {
  private readonly root: HTMLDivElement;
  private open = false;
  private config: SkirmishLaunchConfig;

  constructor(
    private readonly registry: ContentRegistry,
    initial: SkirmishLaunchConfig,
    private readonly onLaunch: (cfg: SkirmishLaunchConfig) => void,
    private readonly onOpenTechTree: (civId: string) => void,
  ) {
    this.config = { ...initial };
    this.root = document.createElement('div');
    this.root.id = 'skirmish-lobby-modal';
    this.root.className = 'modal-backdrop hidden';
    this.root.addEventListener('click', (ev) => {
      if (ev.target === this.root) this.hide();
    });
    document.body.appendChild(this.root);
  }

  isOpen(): boolean {
    return this.open;
  }

  show(current: SkirmishLaunchConfig): void {
    this.config = { ...current };
    this.open = true;
    this.render();
    this.root.classList.remove('hidden');
  }

  hide(): void {
    this.open = false;
    this.root.classList.add('hidden');
  }

  private render(): void {
    const civs = Array.from(this.registry.civilizations.values());
    const maps = Array.from(this.registry.mapTemplates.values());

    const civCardsHtml = civs
      .map((c) => {
        const selected = c.id === this.config.playerCivId ? 'selected' : '';
        const badge = ARCHETYPE_BADGES[c.id] ?? { label: '特色文明', color: '#d4af5f' };
        const uniqueUnit = this.registry.entities.get(c.uniqueUnitId)?.displayName ?? c.uniqueUnitId;
        const banNote =
          c.disabledEntityIds.length > 0
            ? `禁用：${c.disabledEntityIds
                .slice(0, 3)
                .map((id) => this.registry.entities.get(id)?.displayName ?? id)
                .join('/')}`
            : '全建筑与兵系通达';

        return `
          <div class="lobby-civ-card ${selected}" data-civ="${c.id}">
            <div class="lobby-civ-top">
              <strong>${c.displayName}</strong>
              <span class="lobby-badge" style="border-color:${badge.color};color:${badge.color}">${badge.label}</span>
            </div>
            <p class="lobby-civ-tag">${c.tagline}</p>
            <div class="lobby-civ-meta">
              <span>精锐：<b>${uniqueUnit}</b></span>
              <span class="lobby-ban">${banNote}</span>
            </div>
          </div>
        `;
      })
      .join('');

    const enemyOptions = [
      `<option value="random" ${this.config.enemyCivId === 'random' ? 'selected' : ''}>随机宿敌文明</option>`,
      ...civs.map(
        (c) =>
          `<option value="${c.id}" ${this.config.enemyCivId === c.id ? 'selected' : ''}>${c.displayName} (${ARCHETYPE_BADGES[c.id]?.label ?? ''})</option>`,
      ),
    ].join('');

    const diffButtons = DIFFICULTIES.map(
      (d) =>
        `<button class="lobby-opt-btn ${this.config.aiDifficulty === d.id ? 'active' : ''}" data-diff="${d.id}" title="${d.desc}">${d.name}</button>`,
    ).join('');

    const mapButtons = maps
      .map(
        (m) =>
          `<button class="lobby-map-btn ${this.config.templateId === m.id ? 'active' : ''}" data-map="${m.id}"><strong>${m.displayName}</strong><span>${m.description}</span></button>`,
      )
      .join('');

    this.root.innerHTML = `
      <div class="lobby-dialog">
        <div class="tt-header">
          <div>
            <h2>⚔️ 帝国遭遇战大厅 <span class="tt-en">Skirmish Setup · 8 大非对称文明</span></h2>
            <p class="tt-tagline">选择你的帝国、宿敌 AI 难度与随机战场地形，体验截然不同的兵种克制与科技路线。</p>
          </div>
          <div style="display:flex;gap:8px;">
            <button id="lobby-inspect-tt" class="hud-chip">查看所选文明科技树</button>
            <button id="lobby-close" class="hud-chip">取消 [Esc]</button>
          </div>
        </div>

        <div class="lobby-body">
          <div class="lobby-left">
            <div class="lobby-section-title">1. 选择你的文明（8 大差异化阵营）</div>
            <div class="lobby-civ-grid">${civCardsHtml}</div>
          </div>

          <div class="lobby-right">
            <div class="lobby-section-title">2. 对手与智能 AI 难度</div>
            <label class="lobby-field">
              <span>敌方文明</span>
              <select id="lobby-enemy-select">${enemyOptions}</select>
            </label>
            <div class="lobby-diff-row">${diffButtons}</div>

            <div class="lobby-section-title" style="margin-top:10px;">3. 战场地图与规模</div>
            <div class="lobby-map-list">${mapButtons}</div>

            <div class="lobby-row-inline">
              <label class="lobby-field">
                <span>地图尺寸</span>
                <select id="lobby-size-select">
                  <option value="64" ${this.config.mapSize === 64 ? 'selected' : ''}>紧凑 (64×64)</option>
                  <option value="80" ${this.config.mapSize === 80 ? 'selected' : ''}>标准 (80×80)</option>
                  <option value="96" ${this.config.mapSize === 96 ? 'selected' : ''}>宏大 (96×96)</option>
                </select>
              </label>
              <label class="lobby-field">
                <span>地图种子</span>
                <div style="display:flex;gap:4px;">
                  <input id="lobby-seed-input" type="number" value="${this.config.seed}" />
                  <button id="lobby-rand-seed" class="hud-chip" title="随机新种子">🎲</button>
                </div>
              </label>
            </div>

            <button id="lobby-launch-btn" class="lobby-launch-btn">⚔️ 开启帝国征程</button>
          </div>
        </div>
      </div>
    `;

    this.root.querySelector('#lobby-close')?.addEventListener('click', () => this.hide());
    this.root.querySelector('#lobby-inspect-tt')?.addEventListener('click', () => {
      this.onOpenTechTree(this.config.playerCivId);
    });

    this.root.querySelectorAll<HTMLElement>('.lobby-civ-card').forEach((card) => {
      card.addEventListener('click', () => {
        const id = card.dataset.civ;
        if (id) {
          this.config.playerCivId = id;
          this.render();
        }
      });
    });

    this.root.querySelectorAll<HTMLButtonElement>('.lobby-opt-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const d = btn.dataset.diff as AIDifficulty | undefined;
        if (d) {
          this.config.aiDifficulty = d;
          this.render();
        }
      });
    });

    this.root.querySelectorAll<HTMLButtonElement>('.lobby-map-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const m = btn.dataset.map;
        if (m) {
          this.config.templateId = m;
          this.render();
        }
      });
    });

    this.root.querySelector<HTMLSelectElement>('#lobby-enemy-select')?.addEventListener('change', (e) => {
      this.config.enemyCivId = (e.target as HTMLSelectElement).value;
    });
    this.root.querySelector<HTMLSelectElement>('#lobby-size-select')?.addEventListener('change', (e) => {
      this.config.mapSize = Number((e.target as HTMLSelectElement).value) || 64;
    });
    this.root.querySelector<HTMLInputElement>('#lobby-seed-input')?.addEventListener('change', (e) => {
      const v = Number((e.target as HTMLInputElement).value);
      if (Number.isFinite(v)) this.config.seed = Math.floor(v);
    });
    this.root.querySelector('#lobby-rand-seed')?.addEventListener('click', () => {
      this.config.seed = Math.floor(100000 + Math.random() * 899999);
      this.render();
    });

    this.root.querySelector('#lobby-launch-btn')?.addEventListener('click', () => {
      const civIds = civs.map((c) => c.id);
      const resolvedEnemy =
        this.config.enemyCivId === 'random'
          ? civIds[(Math.abs(this.config.seed) + 3) % civIds.length]! === this.config.playerCivId
            ? civIds[(Math.abs(this.config.seed) + 4) % civIds.length]!
            : civIds[(Math.abs(this.config.seed) + 3) % civIds.length]!
          : this.config.enemyCivId;
      this.hide();
      this.onLaunch({ ...this.config, enemyCivId: resolvedEnemy });
    });
  }
}
