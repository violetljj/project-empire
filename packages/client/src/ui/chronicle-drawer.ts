import { FogState, MILLI_TILE, type HeroicDossier, type MatchAnalytics, type RenderSnapshot } from '@empire/contracts';
import { formatMatchTime } from './postmatch-charts.js';
import { hudIcon } from './svg-icons.js';

const filters = { all: '全部', battle: '战役', diplomacy: '外交', age: '时代' } as const;
type Filter = keyof typeof filters;
const css = `
  #btn-chronicle-drawer, #chronicle-drawer button { color:var(--ivory-dim); font:500 11px/1.4 var(--font-sans);
    border:1px solid var(--line); border-radius:3px; background:var(--folio-tile); padding:2px 5px; }
  #btn-chronicle-drawer { flex:none; color:var(--gold-hi) }
  #chronicle-drawer { position:absolute; z-index:3; inset:auto 0 calc(100% + 5px) auto;
    width:min(290px,calc(100vw - 24px)); max-height:min(42vh,340px); box-sizing:border-box; overflow:auto;
    padding:9px 12px; border:1px solid var(--field-rim); border-radius:var(--radius-m);
    background:var(--field-surface); box-shadow:var(--field-shadow); color:var(--ivory); }
  #chronicle-drawer[hidden], #btn-chronicle-drawer[hidden] { display:none }
  #chronicle-drawer h3 { margin:4px 0; color:var(--gold-hi); font:600 14px/1.5 var(--font-display,serif) }
  #chronicle-drawer nav { display:flex; gap:4px; margin:5px 0 }
  #chronicle-drawer button:is(:hover,:focus-visible,[aria-pressed=true]) { color:var(--gold-hi); border-color:var(--gold) }
  #chronicle-drawer ul { list-style:none; margin:0 0 8px; padding:0 }
  #chronicle-drawer li { border-bottom:1px solid var(--line); color:var(--ivory-dim); font:12px/1.45 var(--font-sans) }
  #chronicle-drawer li > :is(button,span) { display:block; width:100%; box-sizing:border-box; padding:4px 2px;
    text-align:left; font:inherit; background:none; border:0 }
  #chronicle-drawer li button { cursor:pointer; color:var(--ivory) }
  #chronicle-drawer li button::after { content:"⌖"; margin-left:5px; color:var(--gold-hi) }
  #chronicle-drawer time { margin-right:7px; color:var(--slate); font-family:var(--figures); font-variant-numeric:tabular-nums }
`;

const rosterKeys = new WeakMap<HTMLElement, string>();

export function renderHeroicRoster(list: HTMLElement, dossiers: readonly HeroicDossier[]): void {
  const lines = dossiers.map(dossier => {
    const { title, kind, battles, kills, fallenTick } = dossier;
    const status = kind === 'citadel' ? (fallenTick === undefined ? '屹立' : '陷落') :
      (fallenTick === undefined ? '在役' : '阵亡');
    return { title, score: `${status} · 历战 ${battles} 场 · 斩敌 ${kills}` };
  });
  // The HUD can receive many snapshots with identical visible dossiers.
  const key = JSON.stringify(lines);
  if (key === rosterKeys.get(list)) return;
  rosterKeys.set(list, key);
  const rows = lines.map(({ title, score }) => {
    const row = document.createElement('li');
    const name = document.createElement('strong');
    name.textContent = title;
    row.append(name, ` · ${score}`);
    return row;
  });
  if (!rows.length) {
    const empty = document.createElement('li');
    empty.textContent = '尚无授勋记录';
    rows.push(empty);
  }
  list.replaceChildren(...rows);
}

export class ChronicleDrawer {
  private readonly toggle = document.createElement('button');
  private readonly panel = document.createElement('section');
  private readonly events = document.createElement('ul');
  private readonly places = document.createElement('ul');
  private readonly heroes = document.createElement('ul');
  private readonly choices = new Map<Filter, HTMLButtonElement>();
  private filter: Filter = 'all';
  private snapshot?: RenderSnapshot;
  private analytics?: MatchAnalytics;
  private nextRequest = 0;
  private requestedTick = -1;
  private signature = '';

  constructor(anchor: HTMLElement, private readonly jumpTo: (worldX: number, worldZ: number) => void) {
    const style = document.createElement('style');
    style.textContent = css;
    this.toggle.id = 'btn-chronicle-drawer';
    this.toggle.type = 'button';
    this.toggle.innerHTML = hudIcon('codex');
    this.toggle.setAttribute('aria-label', '帝国史册');
    this.toggle.dataset.tipTitle = '帝国史册';
    this.toggle.dataset.tip = '回顾本局战役、外交与时代大事';
    this.panel.id = 'chronicle-drawer';
    this.panel.setAttribute('aria-label', '帝国史册');
    this.toggle.setAttribute('aria-controls', this.panel.id);
    this.toggle.addEventListener('click', () => {
      const open = this.panel.hidden;
      this.show(open);
      if (open) { this.render(); this.request(); }
    });
    window.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !this.panel.hidden) {
        this.show(false);
        event.stopImmediatePropagation();
        this.toggle.focus();
      }
    }, true);
    window.addEventListener('pointerdown', event => {
      if (!this.panel.hidden && event.target instanceof Node &&
          !this.panel.contains(event.target) && !this.toggle.contains(event.target)) this.show(false);
    }, true);
    window.addEventListener('empire:analytics', event => {
      if (!this.snapshot || this.panel.hidden) return;
      this.analytics = (event as CustomEvent<MatchAnalytics>).detail;
      this.render();
    });
    const title = document.createElement('h3'), sites = document.createElement('h3'), rolls = document.createElement('h3');
    title.textContent = '帝国纪事';
    sites.textContent = '古战场地标';
    rolls.textContent = '功勋与英灵';
    const nav = document.createElement('nav');
    nav.setAttribute('aria-label', '纪事分类');
    for (const filter of Object.keys(filters) as Filter[]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = filters[filter];
      button.dataset.chronicleFilter = filter;
      button.addEventListener('click', () => { this.filter = filter; this.render(); });
      this.choices.set(filter, button);
      nav.append(button);
    }
    this.events.id = 'chronicle-drawer-events';
    this.places.id = 'chronicle-drawer-landmarks';
    this.heroes.id = 'chronicle-drawer-heroes';
    this.heroes.setAttribute('aria-label', '功勋与英灵');
    this.panel.append(title, nav, this.events, sites, this.places, rolls, this.heroes);
    anchor.append(style, this.toggle, this.panel);
    this.reset();
  }

  update(snapshot: RenderSnapshot): void {
    const rewind = this.snapshot && (snapshot.tick < this.snapshot.tick || snapshot.viewerPlayerId !== this.snapshot.viewerPlayerId);
    this.snapshot = snapshot;
    this.toggle.hidden = false;
    if (rewind) { this.analytics = undefined; this.signature = ''; this.nextRequest = 0; this.requestedTick = -1; }
    if (this.panel.hidden) return;
    if (rewind) this.render();
    else this.renderHeroes();
    if (snapshot.tick !== this.requestedTick && performance.now() >= this.nextRequest) this.request();
  }

  reset(): void {
    this.close();
    this.toggle.hidden = true;
    this.snapshot = undefined;
    this.analytics = undefined;
    this.filter = 'all';
    this.signature = '';
    this.requestedTick = -1;
    this.nextRequest = 0;
    this.events.replaceChildren();
    this.places.replaceChildren();
    renderHeroicRoster(this.heroes, []);
  }

  close(): void { this.show(false); }

  private show(open: boolean): void {
    this.panel.hidden = !open;
    this.toggle.setAttribute('aria-expanded', String(open));
  }

  private request(): void {
    this.requestedTick = this.snapshot?.tick ?? -1;
    this.nextRequest = performance.now() + 4000;
    window.dispatchEvent(new CustomEvent('empire:request-analytics'));
  }

  private explored(x: number, y: number): boolean {
    const snapshot = this.snapshot;
    if (!snapshot) return false;
    const tx = Math.floor(x / MILLI_TILE), ty = Math.floor(y / MILLI_TILE);
    return tx >= 0 && ty >= 0 && tx < snapshot.mapWidth && ty < snapshot.mapHeight &&
      (snapshot.fogGrid[ty * snapshot.mapWidth + tx] ?? FogState.UNEXPLORED) !== FogState.UNEXPLORED;
  }

  private row(tick: number, name: string, detail?: string, x?: number, y?: number): HTMLLIElement {
    const row = document.createElement('li');
    const target = x !== undefined && y !== undefined;
    const copy = target ? document.createElement('button') : document.createElement('span');
    const time = document.createElement('time');
    time.textContent = formatMatchTime(tick);
    copy.append(time, name);
    if (detail) copy.title = detail;
    if (target) {
      copy.setAttribute('type', 'button');
      copy.setAttribute('aria-label', `${time.textContent} ${name}，定位战场`);
      copy.addEventListener('click', () => { if (this.explored(x, y)) this.jumpTo(x / MILLI_TILE, y / MILLI_TILE); });
    }
    row.append(copy);
    return row;
  }

  private renderHeroes(): void {
    const snapshot = this.snapshot;
    if (!snapshot) return;
    const living = snapshot.heroicDossiers ?? [];
    const fallen = this.analytics?.heroicDossiers?.filter(dossier => dossier.fallenTick !== undefined &&
      (snapshot.viewerPlayerId < 0 || dossier.ownerId === snapshot.viewerPlayerId) &&
      !living.some(current => current.entityId === dossier.entityId)) ?? [];
    renderHeroicRoster(this.heroes, [...living, ...fallen]);
  }

  private render(): void {
    this.renderHeroes();
    for (const [key, choice] of this.choices) choice.setAttribute('aria-pressed', String(key === this.filter));
    const entries = (this.analytics?.chronicle ?? []).filter(entry =>
      (this.filter === 'all' || this.filter === entry.kind) &&
      (entry.x === undefined || entry.y === undefined || this.explored(entry.x, entry.y))).sort((a, b) => b.tick - a.tick);
    const places = (this.snapshot?.historicalLandmarks ?? this.analytics?.historicalLandmarks ?? [])
      .filter(site => this.explored(site.x, site.y)).sort((a, b) => b.tick - a.tick);
    const signature = JSON.stringify([entries, places]);
    if (signature === this.signature) return;
    this.signature = signature;
    const renderList = (list: HTMLElement, rows: HTMLLIElement[], empty: string) => {
      if (!rows.length) {
        const item = document.createElement('li');
        item.textContent = empty;
        rows.push(item);
      }
      list.replaceChildren(...rows);
    };
    renderList(this.events, entries.map(e => this.row(e.tick, e.title, e.detail, e.x, e.y)), '暂无纪事');
    renderList(this.places, places.map(p => this.row(p.tick, p.name, undefined, p.x, p.y)), '暂无地标');
  }
}
