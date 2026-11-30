import type { SandboxScenarioId } from '@empire/sim';
import { BASE_CONTENT_PACK } from '@empire/data';
import { matchArchive } from '../storage/match-archive.js';
import { campaignPortrait } from './campaign-heraldry.js';
import { generatedIcon } from './generated-ui-art.js';
import { MATCH_FORMAT_LABELS, SKIRMISH_STORAGE_KEY, type SkirmishLaunchConfig } from './lobby-roster.js';
import { formatMatchTime } from './postmatch-charts.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import './home-screen.css';

interface HomeActions {
  lobby(): void;
  multiplayer(): void;
  quickPlay(): void;
  archive(): void;
  resumeSave(id: string): void;
  encyclopedia(civId?: string): void;
  settings(): void;
  scenario(id: SandboxScenarioId): void;
}

const scenarios = [
  { id: 'age_evolution', title: '时代跃迁与奇观', detail: '四个时代的城镇与奇观演进', civ: 'aegis_kingdom' },
  { id: 'civ_parade', title: '八大文明阅兵', detail: '八国建筑、旗帜与专属精锐', civ: 'solaris_dominion' },
  { id: 'm10a_duel', title: '帝国深度对决', detail: '苍穹与紫宸争夺商驿和富矿', civ: 'aurelian_empire' },
  { id: 'siege_battle', title: '铁蹄与城墙攻防战', detail: '骑兵、冲车与投石车攻打山堡', civ: 'ironforge_guild' },
  { id: 'ai_watch', title: 'AI 宗师自动观战', detail: '宗师与困难 AI 的平原对局', civ: 'steppe_khanate' },
  { id: 'slope_march', title: '高低坡行军', detail: '六支部队过浅滩、登四级台地', civ: 'crescent_sultanate' },
] as const satisfies ReadonlyArray<{ id: SandboxScenarioId; title: string; detail: string; civ: string }>;

const primary = [
  ['lobby', '遭遇战', '自选文明、战场与对手'],
  ['quickPlay', '快速开始', '使用默认对局设置'],
  ['multiplayer', '多人联机', '创建或加入房间'],
] as const satisfies ReadonlyArray<[keyof Omit<HomeActions, 'scenario'>, string, string]>;

const secondary = [
  ['archive', '存档与录像'],
  ['encyclopedia', '文明百科'],
  ['gallery', '沙盒阅兵场'],
  ['settings', '游戏设置'],
] as const satisfies ReadonlyArray<[keyof Omit<HomeActions, 'scenario' | 'resumeSave'> | 'gallery', string]>;

const dialogFor: Partial<Record<string, string>> = {
  lobby: 'skirmish-lobby-modal', gallery: 'home-gallery', archive: 'archive-modal',
  encyclopedia: 'tech-tree-modal', settings: 'settings-dialog', multiplayer: 'multiplayer-lobby',
};

function quickPlaySummary(): string {
  const fallback = primary[1][2];
  try {
    const saved: Partial<SkirmishLaunchConfig> | null = JSON.parse(localStorage.getItem(SKIRMISH_STORAGE_KEY) ?? 'null');
    if (!saved) return fallback;
    const civId = saved.seats?.[0]?.civId ?? saved.playerCivId;
    const civ = civId === 'random' ? '随机文明' : BASE_CONTENT_PACK.civilizations.find(c => c.id === civId)?.displayName;
    const map = BASE_CONTENT_PACK.mapTemplates.find(m => m.id === saved.templateId)?.displayName;
    const format = saved.matchFormat;
    if (!civ || !map || !format || !Object.hasOwn(MATCH_FORMAT_LABELS, format)) return fallback;
    return [civ, map, format.startsWith('ffa') ? MATCH_FORMAT_LABELS[format] : format].join(' · ');
  } catch {
    return fallback;
  }
}

export class HomeScreen {
  readonly root: HTMLElement;
  private readonly gallery: HTMLDialogElement;
  private readonly menuButtons: HTMLButtonElement[];
  private readonly quickSummary: HTMLElement;
  private readonly resumeButton: HTMLButtonElement;
  private latestRequest = 0;

  constructor(host: HTMLElement, actions: HomeActions) {
    this.root = host.id === 'home-screen' ? host : document.createElement('section');
    this.root.id = 'home-screen';
    this.root.hidden = true;
    this.root.setAttribute('aria-labelledby', 'home-title');
    const popup = (action: string) => dialogFor[action] ? ` aria-controls="${dialogFor[action]}" aria-haspopup="dialog"` : '';
    this.root.innerHTML = `
      <img class="home-key-art" src="/assets/ui/xuanyao-river-gate.webp" alt="玄曜军队沿江上浮桥向山城关门行进" fetchpriority="high">
      <div class="home-start">
        <header class="home-identity">
          <h1 id="home-title" aria-label="代号：帝国"><span aria-hidden="true">代号</span><strong aria-hidden="true">帝国</strong></h1>
          <p class="home-wordmark" lang="en">Project Empire</p>
        </header>
        <nav class="home-nav" aria-label="主菜单">
          <div class="home-primary">
            ${primary.map(([action, label, detail]) => `
              <button type="button" data-home-action="${action}"${popup(action)}>
                ${generatedIcon('identity', action)}
                <span class="home-cta-text"><b>${label}</b><small>${detail}</small></span>
                <i class="home-arrow" aria-hidden="true"></i>
              </button>`).join('')}
          </div>
          <button class="home-resume" type="button" data-home-action="resumeSave" hidden>
            ${generatedIcon('identity', 'resumeSave')}<span class="home-cta-text"><b>继续上次进度</b><small></small></span><i class="home-arrow" aria-hidden="true"></i>
          </button>
          <div class="home-secondary">
            ${secondary.map(([action, label]) => `
              <button type="button" data-home-action="${action}"${popup(action)}>
                ${generatedIcon('identity', action)}<span>${label}</span>
              </button>`).join('')}
          </div>
        </nav>
      </div>
      <button class="home-scene-link" type="button" data-home-feature="xuanyao_dynasty"${popup('encyclopedia')} aria-label="查看玄曜皇朝文明百科">
        ${getCivCrestSvg('xuanyao_dynasty', 'home-scene-crest')}
        <strong>玄曜皇朝</strong>
        <i class="home-arrow" aria-hidden="true"></i>
      </button>
      <dialog id="home-gallery" aria-labelledby="home-gallery-title">
        <header><h2 id="home-gallery-title">沙盒阅兵场</h2>
          <button class="home-gallery-close" type="button" aria-label="关闭沙盒阅兵场">${hudIcon('close')}</button>
        </header>
        <div class="home-gallery-grid">${scenarios.map(({id, title, detail, civ}) => `
          <button type="button" data-scenario="${id}" class="home-gallery-card">
            <span class="home-scene-art">${campaignPortrait(civ)}</span>
            <span class="home-scene-caption"><strong>${title}</strong><small>${detail}</small><i class="home-arrow" aria-hidden="true"></i></span>
          </button>`).join('')}
        </div>
      </dialog>`;
    if (this.root !== host) host.appendChild(this.root);
    this.menuButtons = Array.from(this.root.querySelectorAll<HTMLButtonElement>('button[data-home-action], button[data-home-feature]'));
    this.quickSummary = this.root.querySelector<HTMLElement>('[data-home-action="quickPlay"] small')!;
    this.resumeButton = this.root.querySelector<HTMLButtonElement>('[data-home-action="resumeSave"]')!;
    this.resumeButton.addEventListener('click', () => {
      const id = this.resumeButton.dataset.saveId;
      if (id) actions.resumeSave(id);
    });
    this.gallery = this.root.querySelector<HTMLDialogElement>('#home-gallery')!;
    for (const action of [...primary.map(([a]) => a), ...secondary.map(([a]) => a)]) {
      const button = this.root.querySelector<HTMLButtonElement>(`[data-home-action="${action}"]`)!;
      button.addEventListener('click', action === 'gallery' ? () => this.gallery.showModal() : () => actions[action]());
    }
    this.root.querySelector<HTMLButtonElement>('[data-home-feature="xuanyao_dynasty"]')!
      .addEventListener('click', () => actions.encyclopedia('xuanyao_dynasty'));
    this.gallery.querySelector('button')!.addEventListener('click', () => this.gallery.close());
    for (const { id } of scenarios) {
      this.gallery.querySelector(`[data-scenario="${id}"]`)!.addEventListener('click', () => {
        this.gallery.close();
        actions.scenario(id);
      });
    }
    this.gallery.addEventListener('click', event => {
      if (event.target !== this.gallery) return;
      const bounds = this.gallery.getBoundingClientRect();
      if (event.clientX < bounds.left || event.clientX > bounds.right ||
          event.clientY < bounds.top || event.clientY > bounds.bottom) this.gallery.close();
    });
  }

  show(): void {
    this.quickSummary.textContent = quickPlaySummary();
    this.root.hidden = false;
    void this.refreshRecentSave();
    document.addEventListener('close', this.onArchiveClose, true);
    document.addEventListener('keydown', this.navigateMenu);
  }

  private readonly onArchiveClose = (event: Event): void => {
    if (event.target instanceof HTMLElement && event.target.id === 'archive-modal') void this.refreshRecentSave();
  };

  private async refreshRecentSave(): Promise<void> {
    const request = ++this.latestRequest;
    const save = await matchArchive.latestSave().catch(() => null);
    if (request !== this.latestRequest || this.root.hidden) return;
    this.resumeButton.hidden = !save;
    if (!save) {
      delete this.resumeButton.dataset.saveId;
      return;
    }
    this.resumeButton.dataset.saveId = save.id;
    const map = BASE_CONTENT_PACK.mapTemplates.find(m => m.id === save.mapTemplateId)?.displayName ?? save.mapTemplateId;
    const civ = BASE_CONTENT_PACK.civilizations.find(c => c.id === save.playerCivId)?.displayName ?? save.playerCivId;
    this.resumeButton.querySelector('small')!.textContent = [map, civ, formatMatchTime(save.finalTick)].join(' · ');
  }

  private readonly navigateMenu = (event: KeyboardEvent): void => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
        document.querySelector('dialog[open]')) return;
    const buttons = this.menuButtons.filter(button => !button.hidden);
    const current = buttons.findIndex(button => button === document.activeElement);
    const initialEnter = event.key === 'Enter' && document.activeElement === document.body;
    if (initialEnter || (current >= 0 && (event.key === 'Enter' || event.key === ' '))) {
      event.preventDefault();
      event.stopPropagation();
      if (!event.repeat) {
        const button = buttons[Math.max(0, current)];
        if (initialEnter) button?.focus({ preventScroll: true });
        button?.click();
      }
      return;
    }
    if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
    const forward = event.key === 'ArrowDown';
    const count = buttons.length;
    const next = current < 0 ? (forward ? 0 : count - 1) : (current + (forward ? 1 : -1) + count) % count;
    event.preventDefault();
    buttons[next]?.focus();
  };

  hide(): void {
    document.removeEventListener('close', this.onArchiveClose, true);
    document.removeEventListener('keydown', this.navigateMenu);
    if (this.gallery.open) this.gallery.close();
    this.root.hidden = true;
  }
}
