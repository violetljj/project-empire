import { AGE_ORDER, SIM_TPS, type ChronicleEntry, type MatchAnalytics, type PlayerHudState, type RenderSnapshot,
  type SimEvent } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SoundEngine } from '../audio/sound-engine.js';
import { game } from '../app/game-state.js';
import { campaignDialog } from './campaign-heraldry.js';
import { generatedUiArt } from './generated-ui-art.js';
import { renderHeroicRoster } from './chronicle-drawer.js';
import { bindTimelineCursor, buildTimelineSvg, CHART_METRICS, factionColor, formatMatchTime, type ChartMetric } from './postmatch-charts.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import './postmatch-analytics.css';

const REASONS: Record<string, string> = {
  conquest: '征服', regicide: '弑君', wonder: '奇观', relics: '圣物', sacred_sites: '圣地', surrender: '受降',
};
const TABS = { overview: '总览排名', timeline: '时间轴曲线', economy: '经济统计', losses: '战损明细', chronicle: '帝国编年史' } as const;
type Tab = keyof typeof TABS;
const CHRONICLE_LABELS: Record<ChronicleEntry['kind'], string> = {
  age: '时代晋升', diplomacy: '外交', tribute: '进贡', battle: '战役', raid: '商道劫掠',
  landmark: '城防陷落', wonder: '胜利倒计时', defeat: '势力灭亡', season: '季节', edict: '敕令',
  capitulation: '称臣议和', independence: '藩属自立',
};
const ECONOMY_COLUMNS = [['food', '食物'], ['wood', '木材'], ['gold', '黄金'], ['stone', '石料']] as const;

function factionLabel(name: string, colorIndex: number): HTMLSpanElement {
  const label = document.createElement('span');
  label.className = 'faction-label';
  const dot = document.createElement('i');
  dot.className = 'seat-dot';
  dot.style.setProperty('--seat-color', factionColor(colorIndex));
  label.append(dot, name);
  return label;
}

export class PostmatchModal {
  private readonly root = campaignDialog('postmatch-modal', 'postmatch-title', () => this.hide());
  private activeTab: Tab = 'overview';
  private metric: ChartMetric = 'score';
  private snapshot?: RenderSnapshot;
  private winnerTeam = -1;
  private analytics?: MatchAnalytics;

  constructor(
    private readonly registry: ContentRegistry,
    private readonly sound: Pick<SoundEngine, 'playVictoryFanfare'>,
    onRematch: () => void,
    onHome: () => void,
    onSaveReplay?: (download: boolean) => void,
    onStay?: () => void,
    private readonly onContinue?: () => void,
  ) {
    this.root.innerHTML = `
      <section class="campaign-book postmatch-book">
        <header class="postmatch-banner">
          <span class="postmatch-seal"></span>
          <div class="postmatch-result"><h2 id="postmatch-title"></h2><p class="postmatch-outcome"></p></div>
        </header>
        <div class="postmatch-tabs" role="tablist" aria-label="对局复盘">
          ${Object.entries(TABS).map(([id, label]) => `<button type="button" role="tab" id="postmatch-tab-${id}" data-postmatch-tab="${id}"
            aria-controls="postmatch-${id}">${id === 'chronicle' ? generatedUiArt('policy', 'manual') : ''}${label}</button>`).join('')}
        </div>
        <div id="postmatch-overview" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-overview">
          <table aria-label="各势力最终积分排名">
            <thead><tr><th scope="col">名次</th><th scope="col">势力</th><th scope="col">时代</th>
              <th scope="col">积分</th><th scope="col">状态</th><th scope="col">时代节点</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <div id="postmatch-timeline" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-timeline" hidden>
          <div class="postmatch-metrics" role="group" aria-label="曲线指标">
            ${Object.entries(CHART_METRICS).map(([key,label]) => `<button type="button" data-chart-metric="${key}">${label}</button>`).join('')}
          </div>
          <div id="postmatch-chart"></div>
          <div id="postmatch-series-legend" aria-label="图例"></div>
        </div>
        <div id="postmatch-economy" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-economy" hidden>
          <p class="postmatch-empty" hidden>本局暂无经济统计。</p>
          <table aria-label="各势力累计采集资源与村民峰值">
            <thead><tr><th scope="col">势力</th>${ECONOMY_COLUMNS.map(([resource, label]) =>
              `<th scope="col"><span class="postmatch-column-icon">${hudIcon(resource)}累计${label}</span></th>`).join('')}
              <th scope="col">村民峰值（采样）</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <div id="postmatch-losses" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-losses" hidden>
          <p class="postmatch-empty" hidden>本局暂无战损统计。</p>
          <table aria-label="各势力详细战损">
            <thead><tr><th scope="col">势力</th><th scope="col">击杀</th><th scope="col">阵亡</th>
              <th scope="col">拆毁建筑</th><th scope="col">损失建筑</th><th scope="col">贸易黄金</th><th scope="col">巅峰人口</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <div id="postmatch-chronicle" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-chronicle" hidden>
          <div class="chronicle-scroll">
            <div class="chronicle-toolbar">
              <label for="postmatch-chronicle-filter">纪事分类</label>
              <select id="postmatch-chronicle-filter">
                <option value="">全部纪事</option>
                ${Object.entries(CHRONICLE_LABELS).map(([kind, label]) => `<option value="${kind}">${label}</option>`).join('')}
              </select>
              <small id="postmatch-chronicle-count" role="status"></small>
            </div>
            <ol id="postmatch-chronicle-entries" aria-label="战局纪事"></ol>
            <p id="postmatch-chronicle-empty" class="postmatch-empty" hidden></p>
            <details class="postmatch-hero-roster">
              <summary>功勋与英灵</summary>
              <ul id="postmatch-heroes" aria-label="功勋与英灵"></ul>
            </details>
          </div>
        </div>
        <footer class="postmatch-actions">
          <p class="postmatch-save-status" role="status"></p>
          <div class="postmatch-leave">
            <button type="button" data-home>返回主页</button><button type="button" data-watch>留场观战</button>
            <button type="button" data-continue-sandbox hidden>继续经营帝国</button>
          </div>
          ${onSaveReplay ? `<div class="postmatch-replay"><button type="button" data-save-replay>保存录像</button>
            <button type="button" data-download-replay data-tip-title="下载录像" data-tip="保存到档案，同时下载录像文件">下载录像</button></div>` : ''}
          <button type="button" data-rematch>再来一局</button>
        </footer>
      </section>`;
    this.root.querySelector('[data-watch]')!.addEventListener('click', () => { this.hide(); onStay?.(); });
    this.root.querySelector('[data-continue-sandbox]')!.addEventListener('click', () => this.onContinue?.());
    this.root.querySelector('[data-home]')!.addEventListener('click', () => { this.hide(); onHome(); });
    this.root.querySelector('[data-rematch]')!.addEventListener('click', () => { this.hide(); onRematch(); });
    const save = (download: boolean) => {
      this.setSaveStatus('正在保存录像…');
      onSaveReplay?.(download);
    };
    this.root.querySelector('[data-save-replay]')?.addEventListener('click', () => save(false));
    this.root.querySelector('[data-download-replay]')?.addEventListener('click', () => save(true));
    const tabs = Array.from(this.root.querySelectorAll<HTMLButtonElement>('[data-postmatch-tab]'));
    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => this.selectTab(tab.dataset.postmatchTab as Tab));
      tab.addEventListener('keydown', event => {
        const positions: Record<string, number> = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: tabs.length - 1 };
        const position = positions[event.key];
        if (position === undefined) return;
        event.preventDefault();
        const next = tabs[(position + tabs.length) % tabs.length]!;
        this.selectTab(next.dataset.postmatchTab as Tab);
        next.focus();
      });
    });
    for (const button of this.root.querySelectorAll<HTMLButtonElement>('[data-chart-metric]')) {
      button.addEventListener('click', () => {
        this.metric = button.dataset.chartMetric as ChartMetric;
        this.renderTimeline();
      });
    }
    this.root.querySelector('#postmatch-chronicle-filter')!.addEventListener('change', () => this.renderChronicle());
    this.selectTab('overview');
  }

  isOpen(): boolean { return this.root.open; }
  hide(): void {
    this.root.close();
    this.snapshot = undefined;
    this.analytics = undefined;
  }

  show(snapshot: RenderSnapshot, event: Extract<SimEvent, { type: 'game_over' }>, analytics?: MatchAnalytics): void {
    if (this.root.open) return;
    const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId)
      ?? snapshot.players.find(p => p.playerId === game.localPlayerId);
    if (!viewer) return;
    this.root.querySelector<HTMLButtonElement>('[data-continue-sandbox]')!.hidden =
      !this.onContinue || !game.canContinueSandbox();
    const winner = snapshot.players.find(p => !p.defeated && p.team === event.winnerTeam);
    // In conquest and timed victories the simulation also keeps cross-team allied winners alive.
    const won = !viewer.defeated && (viewer.team === event.winnerTeam || !!(winner &&
      viewer.diplomacy?.[winner.playerId] === 'ally' && winner.diplomacy?.[viewer.playerId] === 'ally'));
    // A sworn vassal of the victor survives on the winning side, but the crown is not theirs (GDD §1.1).
    const fealty = won && viewer.overlordId !== undefined;
    const vassals = snapshot.players.filter(p => !p.defeated && p.overlordId === viewer.playerId).length;
    this.root.dataset.result = fealty ? 'fealty' : won ? 'victory' : 'defeat';
    this.root.querySelector('.postmatch-seal')!.innerHTML = getCivCrestSvg(viewer.civId);
    this.root.querySelector('#postmatch-title')!.textContent = fealty ? '称臣保全' : won ? '胜利' : '战败';
    this.root.querySelector('.postmatch-outcome')!.textContent = [REASONS[event.reason] ?? event.reason,
      won && !fealty && vassals ? `收服 ${vassals} 国为藩属` : '', `用时 ${formatMatchTime(event.tick)}`].filter(Boolean).join(' · ');
    this.snapshot = snapshot;
    this.winnerTeam = event.winnerTeam;
    this.analytics = analytics;
    this.metric = 'score';
    this.root.querySelector<HTMLSelectElement>('#postmatch-chronicle-filter')!.value = '';
    this.root.querySelector<HTMLDetailsElement>('.postmatch-hero-roster')!.open = false;
    this.setSaveStatus('');
    this.selectTab('overview');
    for (const btn of this.root.querySelectorAll<HTMLButtonElement>('[data-save-replay], [data-download-replay], [data-watch]')) {
      btn.hidden = game.multiplayer;
    }
    this.root.querySelector('[data-rematch]')!.textContent = game.multiplayer ? '返回联机大厅' : '再来一局';
    this.root.showModal();
    this.sound.playVictoryFanfare(won);
  }

  setAnalytics(analytics: MatchAnalytics): void {
    if (!this.root.open) return;
    this.analytics = analytics;
    this.renderTab();
  }

  setSaveStatus(message: string): void {
    this.root.querySelector('.postmatch-save-status')!.textContent = message;
  }

  private selectTab(tab: Tab): void {
    this.activeTab = tab;
    for (const button of this.root.querySelectorAll<HTMLButtonElement>('[data-postmatch-tab]')) {
      const selected = button.dataset.postmatchTab === tab;
      button.setAttribute('aria-selected', String(selected));
      button.tabIndex = selected ? 0 : -1;
      const pane = this.root.querySelector<HTMLElement>(`#postmatch-${button.dataset.postmatchTab}`)!;
      pane.hidden = !selected;
      if (selected) pane.scrollTop = 0;
    }
    this.renderTab();
  }

  private renderTab(): void {
    if (this.activeTab === 'overview') this.renderOverview();
    else if (this.activeTab === 'timeline') this.renderTimeline();
    else if (this.activeTab === 'chronicle') this.renderChronicle();
    else this.renderStatistics(this.activeTab);
  }

  private civName(civId: string): string {
    return this.registry.civilizations.get(civId)?.displayName ?? civId;
  }

  private renderOverview(): void {
    const snapshot = this.snapshot;
    if (!snapshot) return;
    // The standings read victors, then their vassals, then other survivors, then the fallen; score breaks ties.
    const winner = snapshot.players.find(p => !p.defeated && p.team === this.winnerTeam);
    const victor = (p: PlayerHudState) => !p.defeated && p.overlordId === undefined && (p.team === this.winnerTeam ||
      !!(winner && p.diplomacy?.[winner.playerId] === 'ally' && winner.diplomacy?.[p.playerId] === 'ally'));
    const tier = (p: PlayerHudState) => p.defeated ? 3 : victor(p) ? 0 : p.overlordId !== undefined ? 1 : 2;
    const scores = [...snapshot.players].sort((a, b) => tier(a) - tier(b) || b.score - a.score || a.playerId - b.playerId);
    const data = new Map(this.analytics?.players.map(player => [player.playerId, player.ageReachedTicks]));
    const tbody = this.root.querySelector<HTMLTableSectionElement>('#postmatch-overview tbody')!;
    tbody.replaceChildren();
    for (const [index, player] of scores.entries()) {
      const row = tbody.insertRow();
      row.insertCell().textContent = String(index + 1);
      const faction = row.insertCell();
      const seat = document.createElement('small');
      const home = snapshot.viewerPlayerId < 0 ? game.localPlayerId : snapshot.viewerPlayerId;
      if (player.playerId === home) row.dataset.viewer = 'true';
      seat.textContent = `${player.playerId + 1} 号 · 第 ${player.team + 1} 队${player.playerId === home ? ' · 我方' : ''}`;
      faction.append(factionLabel(this.civName(player.civId), player.colorIndex), seat);
      row.insertCell().textContent = this.registry.ages.get(player.age)?.displayName ?? player.age;
      row.insertCell().textContent = String(player.score);
      const statusCell = row.insertCell();
      const statusPill = document.createElement('span');
      const lord = player.overlordId !== undefined && snapshot.players.find(p => p.playerId === player.overlordId);
      const status = player.defeated ? ['is-defeated', '已淘汰'] : lord ? ['is-vassal', `${this.civName(lord.civId)}藩属`]
        : victor(player) ? ['is-victor', '胜者'] : ['is-alive', '存活'];
      statusPill.className = `postmatch-status-pill ${status[0]}`;
      statusPill.textContent = status[1]!;
      statusCell.append(statusPill);
      const ticks = data.get(player.playerId);
      row.insertCell().textContent = AGE_ORDER.flatMap(age => {
        const tick = ticks?.[age];
        return tick === undefined ? [] : [`${this.registry.ages.get(age)?.displayName ?? age} ${formatMatchTime(tick)}`];
      }).join(' / ') || '—';
    }
  }

  private renderTimeline(): void {
    for (const button of this.root.querySelectorAll<HTMLButtonElement>('[data-chart-metric]')) {
      button.setAttribute('aria-pressed', String(button.dataset.chartMetric === this.metric));
    }
    const chart = this.root.querySelector<HTMLElement>('#postmatch-chart')!;
    chart.innerHTML = buildTimelineSvg(this.analytics, this.metric);
    bindTimelineCursor(chart, this.analytics, this.metric, id => this.civName(id));
    const legend = this.root.querySelector('#postmatch-series-legend')!;
    legend.replaceChildren(...(this.analytics?.players.filter(player => player.timeline.length)
      .map(player => factionLabel(`${player.playerId + 1} 号 · ${this.civName(player.civId)}`, player.colorIndex)) ?? []));
  }

  private renderChronicle(): void {
    const heroes = this.analytics?.heroicDossiers ?? this.snapshot?.heroicDossiers ?? [];
    this.root.querySelector<HTMLElement>('.postmatch-hero-roster')!.hidden = !heroes.length;
    renderHeroicRoster(this.root.querySelector<HTMLElement>('#postmatch-heroes')!, heroes);
    const filter = this.root.querySelector<HTMLSelectElement>('#postmatch-chronicle-filter')!;
    const list = this.root.querySelector<HTMLOListElement>('#postmatch-chronicle-entries')!;
    const empty = this.root.querySelector<HTMLElement>('#postmatch-chronicle-empty')!;
    const entries = this.analytics?.chronicle ?? [];
    const visible = entries.filter(entry => !filter.value || entry.kind === filter.value)
      .sort((a, b) => a.tick - b.tick);
    const players = new Map(this.snapshot?.players.map(player => [player.playerId, player]));
    const summaries = new Map(this.analytics?.players.map(player => [player.playerId, player]));
    this.root.querySelector<HTMLElement>('.chronicle-toolbar')!.hidden = !entries.length;
    filter.disabled = !entries.length;
    this.root.querySelector('#postmatch-chronicle-count')!.textContent =
      entries.length ? `${visible.length} / ${entries.length} 条` : '';
    list.hidden = !visible.length;
    empty.hidden = !!visible.length;
    empty.textContent = entries.length ? '此分类暂无纪事。' : '这局暂无编年史记录。';
    list.replaceChildren(...visible.map(entry => {
      const item = document.createElement('li');
      item.className = 'chronicle-entry';
      item.dataset.kind = entry.kind;
      const meta = document.createElement('div');
      meta.className = 'chronicle-meta';
      const time = document.createElement('time');
      time.dateTime = `PT${entry.tick / SIM_TPS}S`;
      time.textContent = formatMatchTime(entry.tick);
      const badge = document.createElement('span');
      badge.className = 'chronicle-badge';
      badge.textContent = CHRONICLE_LABELS[entry.kind];
      meta.append(time, badge);
      const content = document.createElement('div');
      content.className = 'chronicle-content';
      const title = document.createElement('h3'), detail = document.createElement('p');
      title.textContent = entry.title;
      detail.textContent = entry.detail;
      content.append(title, detail);
      if (entry.playerIds.length) {
        const factions = document.createElement('div');
        factions.className = 'chronicle-factions';
        for (const id of entry.playerIds) {
          const player = summaries.get(id) ?? players.get(id);
          factions.append(factionLabel(player ? `${id + 1} 号 · ${this.civName(player.civId)}` : `${id + 1} 号势力`,
            player?.colorIndex ?? id));
        }
        content.append(factions);
      }
      item.append(meta, content);
      return item;
    }));
  }

  private renderStatistics(tab: 'losses' | 'economy'): void {
    const pane = this.root.querySelector(`#postmatch-${tab}`)!;
    const table = pane.querySelector('table')!;
    const players = this.analytics?.players ?? [];
    table.hidden = players.length === 0;
    pane.querySelector<HTMLElement>('.postmatch-empty')!.hidden = players.length > 0;
    const tbody = table.tBodies[0]!;
    tbody.replaceChildren();
    for (const player of players) {
      const row = tbody.insertRow();
      row.insertCell().append(factionLabel(`${player.playerId + 1} 号 · ${this.civName(player.civId)}`, player.colorIndex));
      const collected = player.resourcesCollected;
      const counters = tab === 'economy' ? [collected.food, collected.wood, collected.gold, collected.stone,
        player.timeline.length ? player.timeline.reduce((peak, sample) => Math.max(peak, sample.villagers), 0) : '—'] :
        [player.unitsKilled, player.unitsLost, player.buildingsDestroyed, player.buildingsLost, player.tradeGoldEarned, player.peakPopulation];
      for (const count of counters) row.insertCell().textContent = String(count);
    }
  }
}
