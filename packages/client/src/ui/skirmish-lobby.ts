import type { AIDifficulty, VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { MatchFormat } from '../worker/sim.worker.js';
import { campaignDialog, campaignPortrait, specialty } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';

export interface SkirmishLaunchConfig {
  matchFormat: MatchFormat;
  victoryMode: VictoryMode;
  playerCivId: string;
  enemyCivId: string;
  aiDifficulty: AIDifficulty;
  templateId: string;
  mapSize: number;
  seed: number;
}

const DIFFICULTIES: Array<{ id: AIDifficulty; name: string; desc: string }> = [
  { id: 'casual', name: '休闲', desc: '敌军发展缓慢，适合熟悉战场。' },
  { id: 'standard', name: '标准', desc: '敌军兼顾经济发展与侦察。' },
  { id: 'hard', name: '困难', desc: '敌军加快升级，按战况转换兵种。' },
  { id: 'grandmaster', name: '宗师', desc: '敌军发起多线袭扰，频繁拉扯部队。' },
];

export class SkirmishLobbyModal {
  private readonly root: HTMLDialogElement;
  private config: SkirmishLaunchConfig;

  constructor(
    private readonly registry: ContentRegistry,
    initial: SkirmishLaunchConfig,
    private readonly onLaunch: (cfg: SkirmishLaunchConfig) => void,
    private readonly onOpenTechTree: (civId: string) => void,
  ) {
    this.config = { ...initial };
    this.root = campaignDialog('skirmish-lobby-modal', 'lobby-title', () => this.hide());
  }

  isOpen(): boolean {
    return this.root.open;
  }

  show(current: SkirmishLaunchConfig): void {
    this.config = { ...current };
    this.render();
    if (!this.root.open) this.root.showModal();
  }

  hide(): void {
    this.root.close();
  }

  private render(): void {
    const civs = Array.from(this.registry.civilizations.values());
    const maps = Array.from(this.registry.mapTemplates.values());
    const chosen = this.registry.getCivilization(this.config.playerCivId);
    const map = this.registry.mapTemplates.get(this.config.templateId);
    const cards = civs.map((c) => `
      <button type="button" class="lobby-civ-card" data-civ="${c.id}" aria-pressed="${chosen.id === c.id}">
        <span class="lobby-plate">${campaignPortrait(c.id)}</span>
        <span class="lobby-caption">
          <strong>${c.displayName}</strong><small>${specialty(c.id)}</small>
        </span>
      </button>`).join('');
    const difficulty = DIFFICULTIES.find((d) => d.id === this.config.aiDifficulty);
    this.root.innerHTML = `
      <section class="campaign-book lobby-dialog">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('lobby')}</span><h2 id="lobby-title">遭遇战大厅</h2></div>
          <button class="campaign-close" id="lobby-close" aria-label="关闭遭遇战大厅" title="关闭 · Esc">${hudIcon('close')}</button>
        </header>
        <div class="lobby-body">
          <section class="lobby-atlas">
            <div class="campaign-section"><h3>选择文明</h3><span>专属兵种图鉴</span></div>
            <div class="lobby-civ-grid" aria-label="我方文明">${cards}</div>
            <div class="lobby-dossier" id="lobby-dossier"></div>
          </section>
          <section class="lobby-orders">
            <div class="campaign-section"><h3>出征部署</h3>${hudIcon('compass')}</div>
            <div class="lobby-row-inline">
              <label class="lobby-field">对战规模
                <select id="lobby-format-select">
                  <option value="1v1">1v1 单挑</option><option value="2v2">2v2 同盟战</option><option value="ffa4">4 人混战 (FFA)</option>
                </select>
              </label>
              <label class="lobby-field">胜利规则
                <select id="lobby-victory-select">
                  <option value="standard">标准（奇观/圣物）</option><option value="conquest">纯征服</option><option value="regicide">弑君模式</option>
                </select>
              </label>
            </div>
            <label class="lobby-field">首位对手文明
              <select id="lobby-enemy-select"><option value="random">随机文明</option>
                ${civs.map((c) => `<option value="${c.id}">${c.displayName} · ${specialty(c.id)}</option>`).join('')}
              </select>
            </label>
            <fieldset class="lobby-field"><legend>AI 难度</legend>
              <div class="lobby-diff-row">${DIFFICULTIES.map((d) => `<button class="lobby-opt-btn" data-diff="${d.id}" aria-pressed="${this.config.aiDifficulty === d.id}" title="${d.desc}">${d.name}</button>`).join('')}</div>
              <p class="lobby-help" id="lobby-diff-note">${difficulty?.desc ?? ''}</p>
            </fieldset>
            <fieldset class="lobby-field"><legend>战场地图</legend>
              <div class="lobby-map-list">${maps.map((m) => `<button class="lobby-map-btn" data-map="${m.id}" aria-pressed="${this.config.templateId === m.id}" title="${m.description}">${m.displayName}</button>`).join('')}</div>
              <p class="lobby-help" id="lobby-map-note">${map?.description ?? ''}</p>
            </fieldset>
            <div class="lobby-row-inline">
              <label class="lobby-field">地图尺寸
                <select id="lobby-size-select"><option value="64">紧凑 · 64 × 64</option><option value="80">标准 · 80 × 80</option><option value="96">宏大 · 96 × 96</option></select>
              </label>
              <div class="lobby-field"><label for="lobby-seed-input">地图种子</label><div class="lobby-seed">
                <input id="lobby-seed-input" type="number" step="1" value="${this.config.seed}"/>
                <button id="lobby-rand-seed" aria-label="随机地图种子" title="随机地图种子">${hudIcon('dice')}</button>
              </div></div>
            </div>
            <button id="lobby-launch-btn" class="lobby-launch-btn">${hudIcon('lobby')}<span>开始遭遇战</span></button>
          </section>
        </div>
      </section>`;

    const updateDossier = () => {
      const civ = this.registry.getCivilization(this.config.playerCivId);
      const uniqueUnit = this.registry.entities.get(civ.uniqueUnitId);
      const bans = [...civ.disabledEntityIds.map((id) => this.registry.entities.get(id)?.displayName ?? id),
        ...civ.disabledTechIds.map((id) => this.registry.techs.get(id)?.displayName ?? id)];
      this.root.querySelector<HTMLElement>('#lobby-dossier')!.innerHTML = `
        <div class="lobby-seal">${getCivCrestSvg(civ.id)}</div>
        <div class="lobby-dossier-text">
          <div class="lobby-dossier-title"><h3>${civ.displayName}</h3><i lang="en">${civ.englishName}</i></div>
          <p>${civ.tagline}</p>
          <small>专属兵种 <b>${uniqueUnit?.displayName ?? civ.uniqueUnitId}</b></small>
        </div>
        <button class="campaign-leaf" id="lobby-inspect-tt" title="${bans.length ? '禁用路线 · ' + bans.join('、') : '完整科技路线'}">${hudIcon('techTree')}<span>科技树</span></button>`;
      this.root.querySelector('#lobby-inspect-tt')!.addEventListener('click', () => this.onOpenTechTree(civ.id));
    };
    updateDossier();

    this.root.querySelector('#lobby-close')!.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('[data-civ]').forEach((card) => {
      card.addEventListener('click', () => {
        this.config.playerCivId = card.dataset.civ!;
        this.markSelection('[data-civ]', card);
        updateDossier();
      });
    });
    this.root.querySelectorAll<HTMLButtonElement>('[data-diff]').forEach((button) => {
      button.addEventListener('click', () => {
        const level = DIFFICULTIES.find((d) => d.id === button.dataset.diff)!;
        this.config.aiDifficulty = level.id;
        this.markSelection('[data-diff]', button);
        this.root.querySelector('#lobby-diff-note')!.textContent = level.desc;
      });
    });
    this.root.querySelectorAll<HTMLButtonElement>('[data-map]').forEach((button) => {
      button.addEventListener('click', () => {
        const template = this.registry.mapTemplates.get(button.dataset.map!)!;
        this.config.templateId = template.id;
        this.markSelection('[data-map]', button);
        this.root.querySelector('#lobby-map-note')!.textContent = template.description;
      });
    });
    const format = this.root.querySelector<HTMLSelectElement>('#lobby-format-select')!;
    format.value = this.config.matchFormat;
    format.addEventListener('change', () => { this.config.matchFormat = format.value as MatchFormat; });
    const victory = this.root.querySelector<HTMLSelectElement>('#lobby-victory-select')!;
    victory.value = this.config.victoryMode;
    victory.addEventListener('change', () => { this.config.victoryMode = victory.value as VictoryMode; });
    const enemy = this.root.querySelector<HTMLSelectElement>('#lobby-enemy-select')!;
    enemy.value = this.config.enemyCivId;
    enemy.addEventListener('change', () => { this.config.enemyCivId = enemy.value; });
    const size = this.root.querySelector<HTMLSelectElement>('#lobby-size-select')!;
    size.value = String(this.config.mapSize);
    size.addEventListener('change', () => { this.config.mapSize = Number(size.value); });
    const seed = this.root.querySelector<HTMLInputElement>('#lobby-seed-input')!;
    seed.addEventListener('input', () => {
      if (Number.isFinite(seed.valueAsNumber)) this.config.seed = Math.floor(seed.valueAsNumber);
    });
    this.root.querySelector('#lobby-rand-seed')!.addEventListener('click', () => {
      this.config.seed = Math.floor(100000 + Math.random() * 899999);
      seed.value = String(this.config.seed);
    });
    this.root.querySelector('#lobby-launch-btn')!.addEventListener('click', () => {
      let enemyId = this.config.enemyCivId;
      if (enemyId === 'random') {
        const index = (Math.abs(this.config.seed) + 3) % civs.length;
        const candidate = civs[index]!;
        enemyId = candidate.id === this.config.playerCivId ? civs[(index + 1) % civs.length]!.id : candidate.id;
      }
      this.hide();
      this.onLaunch({ ...this.config, enemyCivId: enemyId });
    });
  }

  private markSelection(selector: string, selected: Element): void {
    for (const item of this.root.querySelectorAll(selector)) {
      item.setAttribute('aria-pressed', String(item === selected));
    }
  }
}
