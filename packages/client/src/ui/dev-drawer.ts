import type { AgeId, DebugFlags, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS, type SandboxScenarioId } from '@empire/sim';
import type { DebugOverlayOptions } from '../render/debug-overlay.js';
import { readFrameDiagnostics } from '../render/perf-governor.js';
import './dev-drawer.css';

export interface DevBrushState {
  active: boolean;
  defId: string;
  ownerId: number;
}

export interface DevDrawerCallbacks {
  onLaunchScenario: (id: SandboxScenarioId) => void;
  onReturnToSkirmish: () => void;
  onGrantResources: (amount: number) => void;
  onSetAge: (age: AgeId) => void;
  onSetFlags: (partial: Partial<DebugFlags>) => void;
  onKillSelected: () => void;
  onSetSpeed: (speed: number) => void;
  onStepTicks: (ticks: number) => void;
  onExportReplay: () => void;
  onOverlayChange: (opts: DebugOverlayOptions) => void;
  onBrushChange: (brush: DevBrushState) => void;
}

/**
 * Collapsible F9 / ?dev=1 God-Mode Debug & Sandbox Drawer.
 * Hidden by default so regular gameplay HUD remains 100% pure and uncluttered.
 */
export class DevDrawer {
  private readonly root: HTMLElement;
  private open = false;
  private activeScenario: SandboxScenarioId | null = null;
  private currentFlags: DebugFlags = { instantBuild: false, revealMode: 'normal' };
  private currentSpeed = 1;
  private readonly overlays: DebugOverlayOptions = {
    showWaypoints: false,
    showRanges: false,
    showGrid: false,
    showCursor: false,
  };
  private readonly brush: DevBrushState = {
    active: false,
    defId: 'knight',
    ownerId: 0,
  };
  private readoutEl: HTMLDivElement | null = null;
  private perfReadout: HTMLElement | null = null;
  private perfTimer = 0;
  private players: RenderSnapshot['players'] = [];
  private inspector: HTMLDetailsElement | null = null;
  private playerList: HTMLDivElement | null = null;

  constructor(
    private readonly registry: ContentRegistry,
    private readonly callbacks: DevDrawerCallbacks,
  ) {
    this.root = document.createElement('aside');
    this.root.id = 'dev-drawer';
    this.root.className = 'hidden';
    this.root.setAttribute('aria-label', '神模式极速调试台');
    document.body.appendChild(this.root);
    this.render();
  }

  isOpen(): boolean {
    return this.open;
  }

  toggle(): void {
    if (this.open) this.hide();
    else this.show();
  }

  show(): void {
    if (this.open) return;
    this.open = true;
    this.root.classList.remove('hidden');
    this.render();
    this.perfTimer = window.setInterval(() => this.updatePerfReadout(), 500);
  }

  hide(): void {
    this.open = false;
    window.clearInterval(this.perfTimer);
    this.root.classList.add('hidden');
    if (this.brush.active) {
      this.brush.active = false;
      this.callbacks.onBrushChange({ ...this.brush });
      this.render();
    }
  }

  getOverlayOptions(): DebugOverlayOptions {
    return this.overlays;
  }

  getBrush(): DevBrushState {
    return this.brush;
  }

  cancelBrush(): void {
    if (!this.brush.active) return;
    this.brush.active = false;
    this.callbacks.onBrushChange({ ...this.brush });
    this.render();
  }

  setScenario(id: SandboxScenarioId | null): void {
    this.activeScenario = id;
    this.players = [];
    this.render();
  }

  syncState(snapshot: RenderSnapshot | null, speed: number): void {
    this.players = snapshot?.players ?? [];
    let dirty = false;
    if (speed !== this.currentSpeed) {
      this.currentSpeed = speed;
      dirty = true;
    }
    const flags = snapshot?.debugFlags;
    if (
      flags &&
      (flags.instantBuild !== this.currentFlags.instantBuild ||
        flags.revealMode !== this.currentFlags.revealMode)
    ) {
      this.currentFlags = { ...flags };
      dirty = true;
    }
    if (!this.open) return;
    if (dirty) this.render();
    else this.updateInspector();
  }

  updateCursorReadout(text: string): void {
    if (this.open && this.readoutEl) {
      this.readoutEl.textContent = text;
    }
  }

  private updatePerfReadout(): void {
    if (!this.open || !this.perfReadout) return;
    const { fps, lowFps, spikeMs, drawCalls, triangles, snapshotMs } = readFrameDiagnostics();
    const text = `平均 ${fps.toFixed(1)} FPS · 1% Low ${lowFps.toFixed(1)} FPS\n` +
      `最近尖峰 ${spikeMs.toFixed(1)} ms · 快照 ${snapshotMs.toFixed(1)} ms\n` +
      `Draw Calls ${drawCalls} · 三角面 ${triangles.toLocaleString('zh-CN')}`;
    if (this.perfReadout.textContent !== text) this.perfReadout.textContent = text;
  }

  private updateInspector(): void {
    if (!this.open || !this.inspector?.open || !this.playerList) return;
    const list = this.playerList;
    this.players.forEach((player, index) => {
      let card = list.children.item(index);
      if (card?.getAttribute('data-player-id') !== String(player.playerId)) {
        const article = document.createElement('article');
        article.className = 'dev-player-card';
        article.dataset.playerId = String(player.playerId);
        article.innerHTML = `
          <header><strong data-field="player"></strong><span data-field="age"></span></header>
          <p data-field="totals"></p><p data-field="resources"></p>
          <dl>
            <dt>经济国策</dt><dd data-field="policy"></dd>
            <dt>繁荣度</dt><dd data-field="prosperity"></dd>
            <dt>帝国信条</dt><dd data-field="doctrine"></dd>
            <dt>最新行动</dt><dd data-field="action"></dd>
          </dl>`;
        if (card) card.replaceWith(article);
        else list.appendChild(article);
        card = article;
      }
      const { food, wood, gold, stone } = player.resources;
      const { economicPolicyId: policy, doctrineId: doctrine, prosperityTier: tier } = player;
      const fields = {
        player: `P${player.playerId} · ${this.registry.civilizations.get(player.civId)?.displayName ?? player.civId}`,
        age: `${this.registry.ages.get(player.age)?.displayName ?? player.age}${player.defeated ? ' · 已败' : ''}`,
        totals: `人口 ${player.population}/${player.populationCap}　得分 ${player.score}　已研科技 ${player.researchedTechIds.length}`,
        resources: `食 ${food}　木 ${wood}　金 ${gold}　石 ${stone}`,
        policy: policy ? this.registry.economicPolicies.get(policy)?.displayName ?? policy : '未推行',
        prosperity: `${tier === undefined ? '—' : `${tier} 档`} · ${player.prosperityScore ?? '—'} 分`,
        doctrine: doctrine ? this.registry.doctrines.get(doctrine)?.displayName ?? doctrine : '未采纳',
        action: player.autopilotStatus || '暂无行动记录',
      };
      for (const [field, value] of Object.entries(fields)) {
        const node = card.querySelector(`[data-field="${field}"]`)!;
        if (node.textContent !== value) node.textContent = value;
      }
    });
    while (list.childElementCount > this.players.length) list.lastElementChild!.remove();
  }

  private render(): void {
    const scrollTop = this.root.querySelector('.dev-body')?.scrollTop ?? 0;
    const inspectorOpen = this.inspector?.open ?? true;
    const units = Array.from(this.registry.entities.values()).filter((e) => e.kind === 'unit');
    const buildings = Array.from(this.registry.entities.values()).filter((e) => e.kind === 'building');
    const resources = Array.from(this.registry.entities.values()).filter((e) => e.kind === 'resource');

    const optGroup = (label: string, list: typeof units) =>
      `<optgroup label="${label}">${list
        .map(
          (d) =>
            `<option value="${d.id}" ${d.id === this.brush.defId ? 'selected' : ''}>${d.displayName} (${d.id})</option>`,
        )
        .join('')}</optgroup>`;

    const scenarioBtns = SANDBOX_SCENARIOS.map(
      (s) =>
        `<button type="button" class="dev-btn ${this.activeScenario === s.id ? 'active' : ''}" data-scenario="${s.id}" aria-pressed="${this.activeScenario === s.id}" title="${s.description}">${s.id === 'naval_clash' ? '海战登陆' : s.name}</button>`,
    ).join('');

    this.root.innerHTML = `
      <div class="dev-head">
        <strong>神模式极速调试台</strong>
        <button id="dev-close" class="dev-close-btn">关闭 [F9]</button>
      </div>
      <div class="dev-body">
        <div class="dev-section">
          <div class="dev-sec-title">帧性能</div>
          <div id="dev-perf-readout" class="dev-readout" style="white-space:pre-line"></div>
        </div>
        <div class="dev-section">
          <div class="dev-sec-title">一键沙盒场景</div>
          <div class="dev-grid-2">
            ${scenarioBtns}
            <button class="dev-btn ${this.activeScenario === null ? 'active' : ''}" id="dev-skirmish">返回正常遭遇战</button>
          </div>
        </div>

        <div class="dev-section">
          <div class="dev-sec-title">观战倍速与逐帧步进</div>
          <div class="dev-grid-5">
            ${[0, 1, 4, 8, 16].map((speed) =>
              `<button class="dev-btn ${this.currentSpeed === speed ? 'active' : ''}" data-spd="${speed}"
                aria-pressed="${this.currentSpeed === speed}">${speed === 0 ? '暂停' : `${speed}×`}</button>`,
            ).join('')}
          </div>
          <div class="dev-grid-2">
            <button class="dev-btn" id="dev-step-1">单步 +1 Tick</button>
            <button class="dev-btn" id="dev-step-20">快进 +20 Tick</button>
          </div>
        </div>

        <details id="dev-ai-inspector" ${inspectorOpen ? 'open' : ''}>
          <summary class="dev-sec-title">AI 实时策略透视</summary>
          <div id="dev-ai-players"></div>
          <p class="dev-await-players">等待玩家快照…</p>
        </details>

        <div class="dev-section">
          <div class="dev-sec-title">资源 / 时代 / 规则开关</div>
          <div class="dev-grid-2">
            <button class="dev-btn" id="dev-res-1k">+1000 全资源</button>
            <button class="dev-btn" id="dev-res-5k">+5000 全资源</button>
          </div>
          <div class="dev-grid-4">
            <button class="dev-btn" data-age="dark">黑暗</button>
            <button class="dev-btn" data-age="feudal">封建</button>
            <button class="dev-btn" data-age="castle">城堡</button>
            <button class="dev-btn" data-age="imperial">帝王</button>
          </div>
          <div class="dev-grid-2">
            <button class="dev-btn ${this.currentFlags.instantBuild ? 'active' : ''}" id="dev-instant">秒建秒训 (Aegis)</button>
            <button class="dev-btn danger" id="dev-kill-sel">清除选中目标</button>
          </div>
          <div class="dev-grid-4">
            <button class="dev-btn ${this.currentFlags.revealMode === 'normal' ? 'active' : ''}" data-reveal="normal">正常迷雾</button>
            <button class="dev-btn ${this.currentFlags.revealMode === 'explored' ? 'active' : ''}" data-reveal="explored">已探索</button>
            <button class="dev-btn ${this.currentFlags.revealMode === 'visible' ? 'active' : ''}" data-reveal="visible">全图视野</button>
            <button class="dev-btn" id="dev-export-replay" title="导出确定性录像给 pnpm replay:doctor">导录像</button>
          </div>
        </div>

        <div class="dev-section">
          <div class="dev-sec-title">点地刷兵 / 刷建筑笔刷</div>
          <select id="dev-brush-def" class="dev-select">
            ${optGroup('单位与精锐', units)}
            ${optGroup('建筑与奇观', buildings)}
            ${optGroup('资源与圣物', resources)}
          </select>
          <div class="dev-grid-2">
            <select id="dev-brush-owner" class="dev-select">
              <option value="0" ${this.brush.ownerId === 0 ? 'selected' : ''}>我方 (P0)</option>
              <option value="1" ${this.brush.ownerId === 1 ? 'selected' : ''}>敌方 (P1)</option>
              <option value="-1" ${this.brush.ownerId === -1 ? 'selected' : ''}>自然 (Gaia)</option>
            </select>
            <button class="dev-btn ${this.brush.active ? 'active' : ''}" id="dev-brush-toggle">
              ${this.brush.active ? '刷出中 (左键放)' : '开启点地刷出'}
            </button>
          </div>
        </div>

        <div class="dev-section">
          <div class="dev-sec-title">3D 调试叠加层</div>
          <div class="dev-check-list">
            <label class="dev-check"><input type="checkbox" id="ov-wp" ${this.overlays.showWaypoints ? 'checked' : ''} /> 寻路折线</label>
            <label class="dev-check"><input type="checkbox" id="ov-range" ${this.overlays.showRanges ? 'checked' : ''} /> 射程/最小射程</label>
            <label class="dev-check"><input type="checkbox" id="ov-grid" ${this.overlays.showGrid ? 'checked' : ''} /> 阻挡/高程格</label>
            <label class="dev-check"><input type="checkbox" id="ov-cursor" ${this.overlays.showCursor ? 'checked' : ''} /> 射线三维坐标</label>
          </div>
          <div id="dev-cursor-readout" class="dev-readout">移动鼠标至战场查看精确地形格与高程</div>
        </div>
      </div>
    `;

    this.perfReadout = this.root.querySelector('#dev-perf-readout');
    this.updatePerfReadout();
    this.inspector = this.root.querySelector('#dev-ai-inspector');
    this.playerList = this.root.querySelector('#dev-ai-players');
    this.inspector?.addEventListener('toggle', () => this.updateInspector());
    this.updateInspector();
    this.root.querySelector('.dev-body')!.scrollTop = scrollTop;
    this.readoutEl = this.root.querySelector('#dev-cursor-readout');
    this.root.querySelector('#dev-close')?.addEventListener('click', () => this.hide());
    this.root.querySelector('#dev-skirmish')?.addEventListener('click', () => {
      this.activeScenario = null;
      this.callbacks.onReturnToSkirmish();
      this.render();
    });

    this.root.querySelectorAll<HTMLButtonElement>('[data-scenario]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.dataset.scenario as SandboxScenarioId | undefined;
        if (id) {
          this.activeScenario = id;
          this.callbacks.onLaunchScenario(id);
          this.render();
        }
      });
    });

    this.root.querySelector('#dev-res-1k')?.addEventListener('click', () => this.callbacks.onGrantResources(1000));
    this.root.querySelector('#dev-res-5k')?.addEventListener('click', () => this.callbacks.onGrantResources(5000));
    this.root.querySelectorAll<HTMLButtonElement>('[data-age]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const age = btn.dataset.age as AgeId | undefined;
        if (age) this.callbacks.onSetAge(age);
      });
    });

    this.root.querySelector('#dev-instant')?.addEventListener('click', () => {
      this.currentFlags.instantBuild = !this.currentFlags.instantBuild;
      this.callbacks.onSetFlags({ instantBuild: this.currentFlags.instantBuild });
      this.render();
    });
    this.root.querySelector('#dev-kill-sel')?.addEventListener('click', () => this.callbacks.onKillSelected());
    this.root.querySelectorAll<HTMLButtonElement>('[data-reveal]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const mode = btn.dataset.reveal as DebugFlags['revealMode'] | undefined;
        if (mode) {
          this.currentFlags.revealMode = mode;
          this.callbacks.onSetFlags({ revealMode: mode });
          this.render();
        }
      });
    });
    this.root.querySelector('#dev-export-replay')?.addEventListener('click', () => this.callbacks.onExportReplay());

    this.root.querySelectorAll<HTMLButtonElement>('[data-spd]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const spd = Number(btn.dataset.spd);
        if (Number.isFinite(spd)) {
          this.currentSpeed = spd;
          this.callbacks.onSetSpeed(spd);
          this.render();
        }
      });
    });
    this.root.querySelector('#dev-step-1')?.addEventListener('click', () => this.callbacks.onStepTicks(1));
    this.root.querySelector('#dev-step-20')?.addEventListener('click', () => this.callbacks.onStepTicks(20));

    this.root.querySelector<HTMLSelectElement>('#dev-brush-def')?.addEventListener('change', (e) => {
      this.brush.defId = (e.target as HTMLSelectElement).value;
      this.callbacks.onBrushChange({ ...this.brush });
    });
    this.root.querySelector<HTMLSelectElement>('#dev-brush-owner')?.addEventListener('change', (e) => {
      this.brush.ownerId = Number((e.target as HTMLSelectElement).value);
      this.callbacks.onBrushChange({ ...this.brush });
    });
    this.root.querySelector('#dev-brush-toggle')?.addEventListener('click', () => {
      this.brush.active = !this.brush.active;
      this.callbacks.onBrushChange({ ...this.brush });
      this.render();
    });

    const bindOv = (id: string, key: keyof DebugOverlayOptions) => {
      this.root.querySelector<HTMLInputElement>(id)?.addEventListener('change', (e) => {
        this.overlays[key] = (e.target as HTMLInputElement).checked;
        this.callbacks.onOverlayChange({ ...this.overlays });
      });
    };
    bindOv('#ov-wp', 'showWaypoints');
    bindOv('#ov-range', 'showRanges');
    bindOv('#ov-grid', 'showGrid');
    bindOv('#ov-cursor', 'showCursor');
  }
}
