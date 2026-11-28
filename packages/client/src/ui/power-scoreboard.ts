import type { PlayerHudState, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { AGE_ROMAN } from '../app/entity-presentation.js';
import { factionColor } from './postmatch-charts.js';
import './power-scoreboard.css';

type ScoredPlayer = Pick<PlayerHudState, 'playerId' | 'team' | 'score' | 'powerRating' | 'defeated' | 'colorIndex'>;
interface TeamPower { team: number; total: number; members: number; captain: number; colorIndex: number }

export function rankPowers<T extends ScoredPlayer>(players: readonly T[]) {
  const byTeam = new Map<number, TeamPower>();
  const standings = players.map(player => {
    const total = player.powerRating?.total ?? player.score;
    let team = byTeam.get(player.team);
    if (!team) {
      team = { team: player.team, total: 0, members: 0, captain: player.playerId, colorIndex: player.colorIndex };
      byTeam.set(player.team, team);
    }
    if (player.playerId < team.captain) {
      team.captain = player.playerId;
      team.colorIndex = player.colorIndex;
    }
    team.total += total;
    team.members++;
    return { player, total };
  }).sort((a, b) => Number(a.player.defeated) - Number(b.player.defeated)
    || b.total - a.total || a.player.playerId - b.player.playerId);
  const teams = [...byTeam.values()].sort((a, b) => a.team - b.team);
  return { standings, multipleTeams: teams.length > 1,
    comparison: teams.length > 1 && teams.some(team => team.members > 1) ? teams : [] };
}

const points = new Intl.NumberFormat('zh-CN');
function put(el: HTMLElement, text: string): void {
  if (el.textContent !== text) el.textContent = text;
}

function createRow() {
  const el = document.createElement('li');
  el.className = 'power-row';
  el.tabIndex = 0;
  el.innerHTML = '<small></small><i class="power-dot" aria-hidden="true"></i><b></b><strong></strong>';
  return { el, rank: el.querySelector('small')!, name: el.querySelector('b')!, value: el.querySelector('strong')! };
}

export class PowerScoreboard {
  private readonly root = document.createElement('section');
  private readonly atlas = document.getElementById('minimap-panel')!;
  private readonly title: HTMLButtonElement;
  private readonly leader: HTMLElement;
  private readonly body: HTMLElement;
  private readonly list: HTMLOListElement;
  private readonly teams: HTMLElement;
  private readonly tip: HTMLElement;
  private readonly rows = new Map<number, ReturnType<typeof createRow>>();
  private expanded = false;
  private visible = true;
  private suppressed = false;
  private latest: RenderSnapshot | null = null;
  private lastSync = -Infinity;
  private teamKey = '';
  private obstacles?: HTMLElement[];
  private activeTip?: HTMLElement;

  constructor(private readonly registry: Pick<ContentRegistry, 'civilizations'>) {
    this.root.id = 'power-scoreboard';
    this.root.hidden = true;
    this.root.setAttribute('aria-label', '各国国力榜');
    this.root.innerHTML = `
      <button type="button" class="power-heading" aria-controls="power-body" data-tip-title="国力榜" data-tip="点击展开排名；F4 隐藏或显示榜单">
        <span>国力榜</span><b class="power-leader"></b><i aria-hidden="true"></i>
      </button>
      <div id="power-body"><ol aria-label="各国综合国力排名"></ol><div class="power-teams" hidden></div></div>
      <aside id="power-details" role="tooltip" hidden></aside>`;
    this.atlas.append(this.root);
    this.title = this.root.querySelector('button')!;
    this.leader = this.root.querySelector('.power-leader')!;
    this.body = this.root.querySelector('#power-body')!;
    this.list = this.root.querySelector('ol')!;
    this.teams = this.root.querySelector('.power-teams')!;
    this.tip = this.root.querySelector('#power-details')!;
    // Break on the separators, even where CJK wrapping would split a two-character stat name.
    this.tip.style.wordBreak = 'keep-all';
    this.setExpanded(this.expanded);
    this.title.addEventListener('click', () => this.setExpanded(!this.expanded));
    for (const event of ['pointerover', 'focusin', 'click']) this.list.addEventListener(event, e => {
      const row = (e.target as HTMLElement).closest<HTMLElement>('.power-row');
      if (row) this.showTip(row);
    });
    this.list.addEventListener('pointerleave', () => this.closeTip());
    this.list.addEventListener('focusout', () => this.closeTip());
    this.list.addEventListener('keydown', event => {
      if (event.key === 'Escape' && this.activeTip) {
        event.stopPropagation();
        this.closeTip();
      }
    });
    this.list.addEventListener('scroll', () => this.closeTip(), { passive: true });
  }

  toggle(): void {
    this.visible = !this.visible;
    this.lastSync = -Infinity;
    this.sync(this.latest);
  }

  setSuppressed(suppressed: boolean): void {
    if (this.suppressed === suppressed) return;
    this.suppressed = suppressed;
    this.lastSync = -Infinity;
    this.sync(this.latest);
  }

  sync(snapshot: RenderSnapshot | null): void {
    this.latest = snapshot;
    this.root.hidden = this.suppressed || !this.visible || !snapshot?.players.length;
    if (this.root.hidden || !snapshot) {
      this.lastSync = -Infinity;
      this.closeTip();
      return;
    }
    const now = performance.now();
    if (now - this.lastSync < 300) return;
    this.lastSync = now;
    if (!this.obstacles) this.watchSpace();

    const { standings, comparison, multipleTeams } = rankPowers(snapshot.players);
    const lead = standings[0]!;
    const civName = (player: PlayerHudState) => this.registry.civilizations.get(player.civId)?.displayName ?? player.name;
    const ownRank = standings.findIndex(({ player }) => player.playerId === snapshot.viewerPlayerId);
    const own = standings[ownRank];
    const summary = own ? `${own.player.defeated ? '我方已淘汰' : '我方第' + (ownRank + 1)} · ${points.format(own.total)}分` : `${civName(lead.player)}领先`;
    put(this.leader, summary);
    this.title.setAttribute('aria-label', `国力榜，${summary}`);
    if (!this.expanded) return;
    for (const [id, row] of this.rows) {
      if (!standings.some(({ player }) => id === player.playerId)) {
        row.el.remove();
        this.rows.delete(id);
        if (row.el === this.activeTip) this.closeTip();
      }
    }
    standings.forEach(({ player, total }, i) => {
      let row = this.rows.get(player.playerId);
      if (!row) {
        row = createRow();
        row.el.dataset.playerId = String(player.playerId);
        this.rows.set(player.playerId, row);
      }
      // Preserve hover/focus and built-in list semantics while a player holds rank.
      const position = this.list.children[i] ?? null;
      if (row.el !== position) this.list.insertBefore(row.el, position);
      const name = civName(player);
      const value = points.format(total);
      put(row.rank, String(i + 1));
      put(row.name, name);
      put(row.value, value);
      const rating = player.powerRating;
      const detail = rating ? `经济\u00a0${points.format(rating.economy)} · 军事\u00a0${points.format(rating.military)} · 科技\u00a0${points.format(rating.technology)} · 疆域\u00a0${points.format(rating.expansion)}`
        : '旧版快照使用积分，未记录强度分项';
      const context = [multipleTeams ? `第${player.team + 1}队` : '', `${AGE_ROMAN[player.age]} 时代`].filter(Boolean).join(' · ');
      row.el.dataset.detail = `${name} · ${value} 分${player.defeated ? '（已淘汰）' : ''}\n${context}\n${detail}`;
      row.el.setAttribute('aria-label', `第${i + 1}名，${row.el.dataset.detail}`);
      row.el.classList.toggle('power-defeated', player.defeated);
      row.el.style.setProperty('--faction', factionColor(player.colorIndex));
    });
    if (this.activeTip) this.showTip(this.activeTip);
    this.updateTeams(comparison);
  }

  private setExpanded(expanded: boolean): void {
    this.expanded = expanded;
    this.title.setAttribute('aria-expanded', String(expanded));
    this.body.hidden = !expanded;
    this.lastSync = -Infinity;
    this.closeTip();
    if (this.latest) this.sync(this.latest);
  }

  private showTip(row: HTMLElement): void {
    this.activeTip?.removeAttribute('aria-describedby');
    this.activeTip = row;
    put(this.tip, row.dataset.detail ?? '');
    row.setAttribute('aria-describedby', this.tip.id);
    this.tip.hidden = false;
  }

  private closeTip(): void {
    if (!this.activeTip) return;
    this.activeTip.removeAttribute('aria-describedby');
    this.activeTip = undefined;
    this.tip.hidden = true;
  }

  private updateTeams(teams: TeamPower[]): void {
    const key = teams.map(t => `${t.team}/${t.total}/${t.colorIndex}`).join(';');
    if (key === this.teamKey) return;
    this.teamKey = key;
    this.teams.replaceChildren();
    this.teams.hidden = !teams.length;
    const bar = document.createElement('div');
    bar.className = 'power-team-bar';
    for (const team of teams) {
      const label = document.createElement('span');
      const total = document.createElement('b');
      total.textContent = points.format(team.total);
      label.append(`第${team.team + 1}队`, total);
      const color = factionColor(team.colorIndex);
      label.style.setProperty('--faction', color);
      this.teams.append(label);
      const segment = document.createElement('i');
      segment.style.flexGrow = String(Math.max(0, team.total));
      segment.style.background = color;
      bar.append(segment);
    }
    this.teams.append(bar);
  }

  private watchSpace(): void {
    // Only changes to surrounding HUD geometry need layout reads.
    this.obstacles = [...document.querySelectorAll<HTMLElement>('#top-bar, #event-ticker, #observer-bar, #victory-countdown')];
    const fit = () => {
      const atlas = this.atlas.getBoundingClientRect();
      let top = 0;
      for (const obstacle of this.obstacles!) {
        const box = obstacle.getBoundingClientRect();
        if (box.right > atlas.left && box.left < atlas.right) top = Math.max(top, box.bottom);
      }
      this.root.style.maxHeight = `${Math.max(28, Math.floor(atlas.top - top - 18))}px`;
    };
    const observer = new ResizeObserver(fit);
    for (const el of [this.atlas, ...this.obstacles]) observer.observe(el);
    window.addEventListener('resize', fit);
    fit();
  }
}
