import type { SandboxScenarioId } from '@empire/sim';
import { campaignPortrait } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon, type HudIconKey } from './svg-icons.js';
import './home-screen.css';

interface HomeActions {
  lobby(): void;
  multiplayer(): void;
  quickPlay(): void;
  archive(): void;
  encyclopedia(): void;
  settings(): void;
  scenario(id: SandboxScenarioId): void;
}

const scenarios = [
  { id: 'age_evolution', title: '时代跃迁与奇观阅兵场', detail: '沿检阅道看城镇从黑暗时代走向帝王时代。', civ: 'aegis_kingdom' },
  { id: 'civ_parade', title: '八大文明大阅兵', detail: '检阅八国建筑、阵营军旗与文明专属精锐。', civ: 'solaris_dominion' },
  { id: 'm10a_duel', title: 'M10A 帝国深度对决', detail: '看苍穹汗国与紫宸拜占庭争夺商驿与富矿。', civ: 'aurelian_empire' },
  { id: 'siege_battle', title: '铁蹄与城墙攻防战', detail: '跟随骑兵、冲车与投石车进攻山堡。', civ: 'ironforge_guild' },
  { id: 'ai_watch', title: 'AI 宗师自动观战', detail: '俯瞰平原上的宗师 AI 与困难 AI 交锋。', civ: 'steppe_khanate' },
  { id: 'slope_march', title: '高低坡行军', detail: '跟随六支部队穿过浅滩，攀上四级台地。', civ: 'crescent_sultanate' },
] as const satisfies ReadonlyArray<{ id: SandboxScenarioId; title: string; detail: string; civ: string }>;

const navigation = [
  ['lobby', '遭遇战部署', 'lobby'],
  ['quickPlay', '快速开局', 'sword'],
  ['multiplayer', '多人联机房间', 'multiplayer'],
  ['archive', '存档与录像', 'archives'],
  ['encyclopedia', '文明百科与科技树', 'codex'],
  ['gallery', '沙盒阅兵场', 'parade'],
  ['settings', '游戏设置', 'gear'],
] as const satisfies ReadonlyArray<[keyof Omit<HomeActions, 'scenario'> | 'gallery', string, HudIconKey]>;

export class HomeScreen {
  readonly root: HTMLElement;
  private readonly gallery: HTMLDialogElement;

  constructor(host: HTMLElement, actions: HomeActions) {
    this.root = host.id === 'home-screen' ? host : document.createElement('section');
    this.root.id = 'home-screen';
    this.root.hidden = true;
    this.root.setAttribute('aria-labelledby', 'home-title');
    this.root.innerHTML = `
      <div class="home-start">
        <header class="home-identity">
          <div class="home-insignia" aria-hidden="true">
            <span class="home-filigree"></span>${getCivCrestSvg('aegis_kingdom', 'home-crest')}<span class="home-filigree"></span>
          </div>
          <h1 id="home-title" aria-label="代号：帝国"><span>代号</span><span class="home-colon">：</span><span>帝国</span></h1>
          <p class="home-english" lang="en">PROJECT EMPIRE</p>
          <p class="home-tagline">确定性实时战略 · 八大文明史诗争霸</p>
        </header>
        <nav class="home-nav" aria-label="主菜单">
          ${navigation.map(([action, label, icon]) => `
            <button type="button" data-home-action="${action}"${action === 'gallery' ? ' aria-controls="home-gallery" aria-haspopup="dialog"' :
              action === 'archive' ? ' aria-controls="archive-modal" aria-haspopup="dialog"' :
              action === 'settings' ? ' aria-label="游戏设置" aria-describedby="home-settings-hint" aria-controls="settings-dialog" aria-haspopup="dialog"' :
              action === 'multiplayer' ? ' aria-controls="multiplayer-lobby" aria-haspopup="dialog"' : ''}>
              ${hudIcon(icon)}<span>${label}</span>${action === 'settings' ? '<small id="home-settings-hint">音画与主题设置</small>' : ''}<i class="home-arrow" aria-hidden="true"></i>
            </button>`).join('')}
        </nav>
      </div>
      <footer class="home-foot">
        <div class="home-edition"><span class="home-orbit-mark" aria-hidden="true"></span>实景巡航<i></i><span lang="en">M14.7</span></div>
        <div class="home-hints" aria-label="战场操作提示"><span>滚轮缩放 · 按住滚轮旋转</span><span><kbd>F6</kbd> AI 副官</span><span><kbd>F9</kbd> 调试台</span></div>
      </footer>
      <dialog id="home-gallery" aria-labelledby="home-gallery-title">
        <header><h2 id="home-gallery-title">沙盒阅兵场</h2>
          <button class="home-gallery-close" type="button" aria-label="关闭沙盒阅兵场">${hudIcon('close')}</button>
        </header>
        <div class="home-gallery-grid">${scenarios.map(({id, title, detail, civ}) => `
          <button type="button" data-scenario="${id}" class="home-gallery-card">
            <span class="home-scene-art">${campaignPortrait(civ)}</span>
            <span class="home-scene-caption"><strong>${title}</strong><small>${detail}</small></span>
          </button>`).join('')}
        </div>
      </dialog>`;
    if (this.root !== host) host.appendChild(this.root);
    this.gallery = this.root.querySelector<HTMLDialogElement>('#home-gallery')!;
    for (const [action] of navigation) {
      const button = this.root.querySelector<HTMLButtonElement>(`[data-home-action="${action}"]`)!;
      button.addEventListener('click', action === 'gallery' ? () => this.gallery.showModal() : () => actions[action]());
    }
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
    this.root.hidden = false;
  }

  hide(): void {
    if (this.gallery.open) this.gallery.close();
    this.root.hidden = true;
  }
}
