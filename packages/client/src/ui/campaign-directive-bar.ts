import { MILLI_TILE, type CampaignDirective, type CampaignDirectiveKind, type PlayerHudState, type SimCommand, type Vec2i } from '@empire/contracts';
import { hudIcon } from './svg-icons.js';

export const campaignDirectiveLabels: Record<CampaignDirectiveKind, string> = {
  seize_hold: '夺取驻守', raid_economy: '袭扰经济', feint_pressure: '牵制佯攻', defend_zone: '固守防区',
};

type Placement = Pick<CampaignDirective, 'kind' | 'x' | 'y' | 'radiusTiles' | 'retreatLossPct' | 'avoidCastles'>;
let preview: Placement | null = null;
export const getCampaignDirectivePreview = (): Readonly<Placement> | null => preview;

interface Actions {
  send(command: SimCommand): void;
  pickWorld(clientX: number, clientY: number): Vec2i | null;
  prepare(): void;
  notify(message: string): void;
}

const style = `
  #campaign-directive-bar { display:grid; grid-template-columns:repeat(4,max-content); gap:4px;
    position:absolute; inset:auto 0 calc(100% + 5px) auto; z-index:2; padding:6px;
    border:1px solid var(--field-rim); border-radius:5px; background:var(--field-surface);
    box-shadow:var(--field-shadow); color:var(--ivory); }
  #campaign-directive-bar[hidden], #btn-campaign-directive[hidden] { display:none }
  #campaign-directive-bar button, #btn-campaign-directive { border:1px solid var(--line);
    border-radius:3px; padding:3px 6px; color:var(--ivory-dim); background:var(--folio-tile);
    font:500 11px/1.3 var(--font-sans); white-space:nowrap; }
  #btn-campaign-directive { flex:none; padding:2px 4px; color:var(--gold-hi) }
  #campaign-directive-bar button:is(:hover,:focus-visible,[aria-pressed=true]),
  #btn-campaign-directive:is(:hover,:focus-visible,[aria-expanded=true],[data-issued]) {
    color:var(--gold-hi); border-color:var(--gold); background:var(--field-selected); }
  #campaign-directive-bar :is([data-directive-retreat],[data-directive-deputy]) { grid-column:span 2 }
  #campaign-directive-bar [hidden] { display:none }
  @media(max-width:580px) { #campaign-directive-bar { grid-template-columns:repeat(2,max-content) }
    #campaign-directive-bar [data-directive-retreat] { grid-column:auto } }
`;

export class CampaignDirectiveBar {
  private readonly toggle = document.createElement('button');
  private readonly panel = document.createElement('section');
  private readonly kinds = new Map<CampaignDirectiveKind, HTMLButtonElement>();
  private readonly avoid = document.createElement('button');
  private readonly retreat = document.createElement('button');
  private readonly deputy = document.createElement('button');
  private readonly stopDeputy = document.createElement('button');
  private autoDeputy = true;
  private deputyAvailable = true;
  private player?: PlayerHudState;
  private width = 0;
  private height = 0;
  private kind: CampaignDirectiveKind | null = null;
  private avoidCastles = true;
  private retreatLossPct = 35;

  constructor(anchor: HTMLElement, world: HTMLCanvasElement, minimap: HTMLCanvasElement, private actions: Actions) {
    const css = document.createElement('style');
    css.textContent = style;
    this.toggle.id = 'btn-campaign-directive';
    this.toggle.type = 'button';
    this.toggle.innerHTML = hudIcon('statRange');
    this.toggle.setAttribute('aria-label', '战役军令');
    this.toggle.dataset.tipTitle = '战役军令';
    this.toggle.dataset.tip = '向副官下达驻守、进攻或撤退等战役级军令';
    this.toggle.setAttribute('aria-controls', 'campaign-directive-bar');
    this.toggle.addEventListener('click', () => {
      if (!this.panel.hidden) this.cancel();
      this.expand(this.panel.hidden);
    });
    this.panel.id = 'campaign-directive-bar';
    this.panel.setAttribute('aria-label', '战役军令');
    for (const kind of Object.keys(campaignDirectiveLabels) as CampaignDirectiveKind[]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = campaignDirectiveLabels[kind];
      button.dataset.directiveKind = kind;
      button.addEventListener('click', () => {
        if (!this.player) return;
        if (kind === this.kind) { this.cancel(); return; }
        this.actions.prepare();
        this.kind = kind;
        preview = null;
        this.refresh();
        this.actions.notify(`请点选战区 · ${campaignDirectiveLabels[kind]}（右键或 Esc 取消）`);
      });
      this.kinds.set(kind, button);
      this.panel.append(button);
    }
    this.avoid.type = this.retreat.type = 'button';
    this.avoid.dataset.directiveAvoid = '';
    this.avoid.textContent = '避开城堡';
    this.avoid.addEventListener('click', () => { this.avoidCastles = !this.avoidCastles; this.refresh(); });
    this.retreat.dataset.directiveRetreat = '';
    this.retreat.addEventListener('click', () => {
      this.retreatLossPct = this.retreatLossPct === 25 ? 35 : this.retreatLossPct === 35 ? 50 : 25;
      this.refresh();
    });
    const revoke = document.createElement('button');
    revoke.type = 'button';
    revoke.dataset.directiveRevoke = '';
    revoke.textContent = '撤销军令';
    revoke.addEventListener('click', () => {
      if (!this.player) return;
      this.actions.send({ type: 'set_campaign_directive', playerId: this.player.playerId, directive: null });
      this.cancel();
      this.expand(false);
    });
    this.panel.append(this.avoid, this.retreat, revoke);
    this.deputy.type = this.stopDeputy.type = 'button';
    this.deputy.dataset.directiveDeputy = '';
    this.deputy.title = '下达军令时自动启用军团副官';
    this.deputy.addEventListener('click', () => {
      this.autoDeputy = !this.autoDeputy;
      this.refreshDeputy();
    });
    this.stopDeputy.dataset.directiveStop = '';
    this.stopDeputy.textContent = '停用副官';
    this.stopDeputy.addEventListener('click', () => {
      if (!this.player || !this.deputyAvailable || !this.militaryActive()) return;
      this.actions.send({ type: 'set_player_autopilot', playerId: this.player.playerId, enabled: false });
      this.autoDeputy = false;
      this.cancel();
      this.expand(false);
      this.actions.notify('副官已停用 · 部队交由手动指挥');
    });
    this.panel.append(this.deputy, this.stopDeputy);
    anchor.append(css, this.toggle, this.panel);
    this.reset();

    for (const canvas of [world, minimap]) {
      const point = (event: PointerEvent) => canvas === world
        ? this.actions.pickWorld(event.clientX, event.clientY)
        : this.minimapPoint(minimap, event);
      canvas.addEventListener('pointermove', event => {
        if (this.kind) preview = this.placement(point(event));
      });
      canvas.addEventListener('pointerleave', () => { if (this.kind) preview = null; });
      // Capture before the ordinary selection, order and minimap-navigation handlers.
      canvas.addEventListener('pointerdown', event => {
        if (!this.kind || !this.player || (event.button !== 0 && event.button !== 2)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.button === 2) { this.cancel(); return; }
        const directive = this.placement(point(event));
        if (!directive) return;
        const military = this.militaryActive();
        const engage = !military && this.autoDeputy && this.deputyAvailable;
        if (engage) this.actions.send({ type: 'set_player_autopilot', playerId: this.player.playerId,
          enabled: true, mode: 'military', difficulty: this.player.autopilotDifficulty ?? 'grandmaster' });
        this.actions.send({ type: 'set_campaign_directive', playerId: this.player.playerId, directive });
        const label = campaignDirectiveLabels[directive.kind];
        this.actions.notify(engage ? `军团副官已接令 · ${label}（F6 可接管）` :
          military ? `军令已下达 · ${label}` : `战区已标定 · ${label}`);
        this.cancel();
        this.expand(false);
      }, true);
    }
    window.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || this.panel.hidden) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      this.cancel();
      this.expand(false);
      this.toggle.focus();
    }, true);
  }

  private minimapPoint(canvas: HTMLCanvasElement, event: PointerEvent): Vec2i {
    const rect = canvas.getBoundingClientRect(), w = canvas.clientWidth, h = canvas.clientHeight;
    const scale = Math.min(w / this.width, h / this.height);
    // The north-up minimap centres rectangular maps inside its drawing area.
    const tx = ((event.clientX - rect.left) * w / rect.width - (w - this.width * scale) / 2) / scale;
    const ty = ((event.clientY - rect.top) * h / rect.height - (h - this.height * scale) / 2) / scale;
    return { x: Math.floor(tx * MILLI_TILE), y: Math.floor(ty * MILLI_TILE) };
  }

  private placement(point: Vec2i | null): Placement | null {
    if (!this.kind || !point || !(point.x >= 0 && point.x < this.width * MILLI_TILE &&
        point.y >= 0 && point.y < this.height * MILLI_TILE)) return null;
    return { kind: this.kind, ...point, radiusTiles: 10, retreatLossPct: this.retreatLossPct, avoidCastles: this.avoidCastles };
  }

  private expand(open: boolean): void {
    this.panel.hidden = !open;
    this.toggle.setAttribute('aria-expanded', String(open));
  }

  private refresh(): void {
    this.refreshDeputy();
    this.avoid.setAttribute('aria-pressed', String(this.avoidCastles));
    this.retreat.textContent = `撤退线 ${this.retreatLossPct}%`;
    for (const [kind, button] of this.kinds) button.setAttribute('aria-pressed', String(kind === this.kind));
    if (preview) preview = this.placement(preview);
  }

  private cancel(): void { this.kind = null; preview = null; this.refresh(); }

  close(): void {
    if (this.panel.hidden) return;
    this.cancel();
    this.expand(false);
  }

  private militaryActive(): boolean {
    return !!this.player?.autopilotEnabled && this.player.autopilotMode !== 'economy';
  }

  private refreshDeputy(): void {
    const linked = this.autoDeputy && this.deputyAvailable;
    this.deputy.textContent = linked ? '军团副官 · 联动' : '仅标定战区';
    this.deputy.setAttribute('aria-pressed', String(linked));
    this.deputy.disabled = !this.deputyAvailable;
    this.stopDeputy.hidden = !this.deputyAvailable || !this.militaryActive();
  }

  update(player: PlayerHudState | undefined, width: number, height: number, enabled: boolean, deputyAvailable = true): void {
    const wasMilitary = this.militaryActive(), availabilityChanged = deputyAvailable !== this.deputyAvailable;
    this.player = enabled && !player?.defeated ? player : undefined;
    this.deputyAvailable = deputyAvailable;
    if (availabilityChanged || wasMilitary !== this.militaryActive()) this.refreshDeputy();
    this.width = width;
    this.height = height;
    this.toggle.hidden = !this.player;
    this.toggle.toggleAttribute('data-issued', !!this.player?.campaignDirective);
    if (!this.player && !this.panel.hidden) { this.cancel(); this.expand(false); }
  }

  reset(): void {
    this.player = undefined;
    this.autoDeputy = true;
    this.deputyAvailable = true;
    this.toggle.hidden = true;
    this.avoidCastles = true;
    this.retreatLossPct = 35;
    this.cancel();
    this.expand(false);
  }
}
