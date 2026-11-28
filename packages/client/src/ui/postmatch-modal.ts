import { AGE_ORDER, type MatchAnalytics, type RenderSnapshot, type SimEvent } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { SoundEngine } from '../audio/sound-engine.js';
import { game } from '../app/game-state.js';
import { campaignDialog } from './campaign-heraldry.js';
import { bindTimelineCursor, buildTimelineSvg, CHART_METRICS, factionColor, formatMatchTime, type ChartMetric } from './postmatch-charts.js';
import { getCivCrestSvg } from './svg-icons.js';
import './postmatch-analytics.css';

const REASONS: Record<string, string> = {
  conquest: '征服胜利', regicide: '弑君胜利', wonder: '奇观胜利', relics: '圣物胜利', sacred_sites: '圣地胜利',
};
const TABS = { overview: '总览排名', timeline: '时间轴曲线', economy: '经济统计', losses: '战损明细' } as const;
type Tab = keyof typeof TABS;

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
  private analytics?: MatchAnalytics;

  constructor(
    private readonly registry: ContentRegistry,
    private readonly sound: Pick<SoundEngine, 'playVictoryFanfare'>,
    onRematch: () => void,
    onHome: () => void,
    onSaveReplay?: (download: boolean) => void,
    onStay?: () => void,
  ) {
    this.root.innerHTML = `
      <section class="campaign-book postmatch-book">
        <header class="postmatch-banner">
          <span class="postmatch-seal"></span><h2 id="postmatch-title"></h2>
          <p class="postmatch-outcome"></p>
        </header>
        <div class="postmatch-tabs" role="tablist" aria-label="对局复盘">
          ${Object.entries(TABS).map(([id, label]) => `<button type="button" role="tab" id="postmatch-tab-${id}" data-postmatch-tab="${id}"
            aria-controls="postmatch-${id}">${label}</button>`).join('')}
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
            <thead><tr><th scope="col">势力</th><th scope="col">累计食物</th><th scope="col">累计木材</th>
              <th scope="col">累计黄金</th><th scope="col">累计石料</th><th scope="col">村民峰值（采样）</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <div id="postmatch-losses" class="postmatch-scores" tabindex="0" role="tabpanel" aria-labelledby="postmatch-tab-losses" hidden>
          <p class="postmatch-empty" hidden>本局暂无战损统计。</p>
          <table aria-label="各势力详细战损">
            <thead><tr><th scope="col">势力</th><th scope="col">击杀</th><th scope="col">阵亡</th>
              <th scope="col">拆毁建筑</th><th scope="col">损失建筑</th><th scope="col">贸易黄金</th><th scope="col">巅峰人口</th></tr></thead><tbody></tbody>
          </table>
        </div>
        <p class="postmatch-save-status" role="status"></p>
        <footer class="postmatch-actions">
          <button type="button" data-home>返回主页</button><button type="button" data-watch>留场观战</button>
          ${onSaveReplay ? '<button type="button" data-save-replay>保存录像</button><button type="button" data-download-replay>保存并下载</button>' : ''}
          <button type="button" data-rematch>再来一局</button>
        </footer>
      </section>`;
    this.root.querySelector('[data-watch]')!.addEventListener('click', () => { this.hide(); onStay?.(); });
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
    const winner = snapshot.players.find(p => !p.defeated && p.team === event.winnerTeam);
    // In conquest and timed victories the simulation also keeps cross-team allied winners alive.
    const won = !viewer.defeated && (viewer.team === event.winnerTeam || !!(winner &&
      viewer.diplomacy?.[winner.playerId] === 'ally' && winner.diplomacy?.[viewer.playerId] === 'ally'));
    this.root.dataset.result = won ? 'victory' : 'defeat';
    this.root.querySelector('.postmatch-seal')!.innerHTML = getCivCrestSvg(viewer.civId);
    this.root.querySelector('#postmatch-title')!.textContent = won ? '胜利' : '战败';
    this.root.querySelector('.postmatch-outcome')!.textContent =
      `${REASONS[event.reason] ?? event.reason} · 对局时长 ${formatMatchTime(event.tick)}`;
    this.snapshot = snapshot;
    this.analytics = analytics;
    this.metric = 'score';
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
    else this.renderStatistics(this.activeTab);
  }

  private civName(civId: string): string {
    return this.registry.civilizations.get(civId)?.displayName ?? civId;
  }

  private renderOverview(): void {
    const snapshot = this.snapshot;
    if (!snapshot) return;
    const scores = [...snapshot.players].sort((a, b) => b.score - a.score || a.playerId - b.playerId);
    const data = new Map(this.analytics?.players.map(player => [player.playerId, player.ageReachedTicks]));
    const tbody = this.root.querySelector<HTMLTableSectionElement>('#postmatch-overview tbody')!;
    tbody.replaceChildren();
    for (const [index, player] of scores.entries()) {
      const row = tbody.insertRow();
      row.insertCell().textContent = String(index + 1);
      const faction = row.insertCell();
      const seat = document.createElement('small');
      const home = snapshot.viewerPlayerId < 0 ? game.localPlayerId : snapshot.viewerPlayerId;
      seat.textContent = `${player.playerId + 1} 号 · 第 ${player.team + 1} 队${player.playerId === home ? ' · 我方' : ''}`;
      faction.append(factionLabel(this.civName(player.civId), player.colorIndex), seat);
      row.insertCell().textContent = this.registry.ages.get(player.age)?.displayName ?? player.age;
      row.insertCell().textContent = String(player.score);
      const statusCell = row.insertCell();
      const statusPill = document.createElement('span');
      statusPill.className = `postmatch-status-pill ${player.defeated ? 'is-defeated' : 'is-alive'}`;
      statusPill.textContent = player.defeated ? '已淘汰' : '存活';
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
