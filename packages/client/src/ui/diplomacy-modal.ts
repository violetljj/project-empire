import { TEAM_COLORS, type DiplomaticStance, type PlayerHudState, type RenderSnapshot, type ResourceType, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { RESOURCE_ZH } from '../app/entity-presentation.js';
import { game, getMarketFeePercent } from '../app/game-state.js';
import type { SoundEngine } from '../audio/sound-engine.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';

const STANCES: Record<DiplomaticStance, string> = { ally: '同盟', neutral: '中立', enemy: '敌对' };
const RESOURCES: readonly ResourceType[] = ['food', 'wood', 'gold', 'stone'];

export function stanceToward(from: PlayerHudState, to: PlayerHudState): DiplomaticStance {
  return from.diplomacy?.[to.playerId] ?? (from.team === to.team ? 'ally' : 'enemy');
}

export class DiplomacyModal {
  private readonly root = campaignDialog('diplomacy-modal', 'diplomacy-title', () => this.hide());
  private snapshot: RenderSnapshot | null = null;

  constructor(
    private readonly registry: ContentRegistry,
    private readonly send: (cmd: SimCommand) => void,
    private readonly sound: Pick<SoundEngine, 'playDiplomacyHorn' | 'playTributeCoins'>,
  ) {
    this.root.innerHTML = `
      <section class="campaign-book diplomacy-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('diplomacy')}</span><h2 id="diplomacy-title">外交</h2></div>
          <button type="button" class="campaign-close" aria-label="关闭外交面板" data-tip-title="关闭" data-tip-key="Esc">${hudIcon('close')}</button>
        </header>
        <div class="dip-body" tabindex="0" role="region" aria-label="参战势力列表">
          <ul class="dip-roster" aria-label="参战势力"></ul>
        </div>
        <p class="dip-fee"></p>
      </section>`;
    this.root.querySelector('.campaign-close')!.addEventListener('click', () => this.hide());
    this.root.addEventListener('click', (ev) => {
      const button = ev.target instanceof Element ? ev.target.closest<HTMLButtonElement>('button[data-stance], button[data-resource]') : null;
      const row = button?.closest<HTMLElement>('[data-player-id]');
      if (!button || !row || button.matches(':disabled') || !this.snapshot) return;
      const playerId = this.snapshot.viewerPlayerId;
      const targetPlayerId = Number(row.dataset.playerId);
      const stance = button.dataset.stance as DiplomaticStance | undefined;
      const resource = button.dataset.resource as ResourceType | undefined;
      if (stance && button.getAttribute('aria-pressed') !== 'true') {
        this.send({ type: 'set_diplomacy', playerId, targetPlayerId, stance });
        this.sound.playDiplomacyHorn(stance);
      } else if (resource) {
        this.send({ type: 'tribute', playerId, targetPlayerId, resource, amount: 100 });
        this.sound.playTributeCoins();
      }
    });
  }

  isOpen(): boolean { return this.root.open; }

  toggle(snapshot: RenderSnapshot, diplomacyLocked: boolean): void {
    if (this.root.open) { this.hide(); return; }
    const roster = this.root.querySelector('.dip-roster')!;
    roster.replaceChildren(...snapshot.players.map(p => this.makeRow(p, p.playerId === snapshot.viewerPlayerId, diplomacyLocked)));
    this.root.showModal();
    this.root.querySelector('.dip-body')!.scrollTop = 0;
    this.update(snapshot);
  }

  hide(): void {
    this.root.close();
    this.snapshot = null;
  }

  private makeRow(player: PlayerHudState, self: boolean, diplomacyLocked: boolean): HTMLLIElement {
    const row = document.createElement('li');
    row.className = `dip-row${self ? ' dip-self' : ''}`;
    row.dataset.playerId = String(player.playerId);
    row.style.setProperty('--seat-color', TEAM_COLORS[player.colorIndex] ?? 'var(--gold)');
    row.innerHTML = `<div class="dip-identity">
      <h3><i class="seat-dot" aria-hidden="true"></i><span></span>${self ? '<span class="dip-self-pill">我方</span>' : ''}</h3>
      <p class="dip-seat"></p><p class="dip-score"></p>
    </div>`;
    row.querySelector('h3 > span')!.textContent = this.registry.civilizations.get(player.civId)?.displayName ?? player.civId;
    row.querySelector('.dip-seat')!.textContent = `${player.playerId + 1} 号 · 第 ${player.team + 1} 队${self ? '' : ' · ' + player.name}`;
    if (!self) {
      row.insertAdjacentHTML('beforeend', `
        <fieldset class="dip-actions"${diplomacyLocked ? ' disabled' : ''}>
          <legend class="dip-legend-row"><span>${diplomacyLocked ? '我方立场 · 已锁定' : '我方立场'}</span><span class="dip-incoming"></span></legend>
          <div class="dip-choices">
            ${Object.entries(STANCES).map(([id, label]) => `<button type="button" data-stance="${id}">${label}</button>`).join('')}
          </div>
        </fieldset>
        <fieldset class="dip-actions">
          <legend class="dip-legend-row"><span>进贡资源</span></legend>
          <div class="dip-choices dip-resources">
            ${RESOURCES.map(id => `<button type="button" data-resource="${id}" aria-label="进贡 100 ${RESOURCE_ZH[id]}">${hudIcon(id)}<span>100</span></button>`).join('')}
          </div>
        </fieldset>`);
    }
    return row;
  }

  update(snapshot: RenderSnapshot): void {
    if (!this.root.open) return;
    this.snapshot = snapshot;
    const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
    if (!viewer) return;
    const hasMarket = snapshot.entities.some(e => e.ownerId === viewer.playerId && e.action !== 'dead' &&
      e.constructionProgress === 1 && this.registry.entities.get(e.defId)?.tags.includes('market'));
    const fee = hasMarket ? getMarketFeePercent(viewer) : 30;
    const note = hasMarket ? '市场已建成' : '无市场时仅可向双向同盟进贡';
    this.root.querySelector('.dip-fee')!.textContent = `${note}。进贡税率 ${fee}%，每送出 100，对方实收 ${100 - fee}。`;
    for (const player of snapshot.players) {
      const row = this.root.querySelector<HTMLElement>(`[data-player-id="${player.playerId}"]`)!;
      const age = this.registry.ages.get(player.age)?.displayName ?? player.age;
      row.querySelector('.dip-score')!.textContent = `${age} · ${player.score} 分 · ${player.defeated ? '已淘汰' : '存活'}`;
      if (player.playerId === viewer.playerId) continue;
      const outgoing = stanceToward(viewer, player), incoming = stanceToward(player, viewer);
      const canTribute = hasMarket || (outgoing === 'ally' && incoming === 'ally');
      const incomingEl = row.querySelector<HTMLElement>('.dip-incoming')!;
      incomingEl.textContent = `对方：${STANCES[incoming]}`;
      incomingEl.className = `dip-incoming stance-${incoming}`;
      for (const btn of row.querySelectorAll<HTMLButtonElement>('button[data-stance]')) {
        btn.setAttribute('aria-pressed', String(btn.dataset.stance === outgoing));
        btn.disabled = game.matchEnded || viewer.defeated || player.defeated;
      }
      for (const btn of row.querySelectorAll<HTMLButtonElement>('button[data-resource]')) {
        const resource = btn.dataset.resource as ResourceType;
        const disabled = game.matchEnded || viewer.defeated || player.defeated || !canTribute || viewer.resources[resource] < 100;
        btn.disabled = disabled;
        const reason = game.matchEnded ? '对局已结束' : viewer.defeated || player.defeated ? '势力已淘汰' : !canTribute ? '需要市场或双向同盟'
          : viewer.resources[resource] < 100 ? `${RESOURCE_ZH[resource]}不足 100` : '';
        if (disabled) {
          btn.title = `进贡 100 ${RESOURCE_ZH[resource]} · ${reason}`;
          delete btn.dataset.tipTitle;
          delete btn.dataset.tip;
        } else {
          btn.removeAttribute('title');
          btn.dataset.tipTitle = `进贡 100 ${RESOURCE_ZH[resource]}`;
          btn.dataset.tip = `税率 ${fee}% · 对方实收 ${100 - fee}`;
        }
      }
    }
  }
}
