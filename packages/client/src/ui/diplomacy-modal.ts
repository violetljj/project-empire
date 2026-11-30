import { DiplomaticPersonalitySchema, TEAM_COLORS, type CivAIProfile, type DiplomaticPersonality, type DiplomaticStance, type PlayerHudState, type RenderSnapshot, type ResourceType, type SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { StateHasher } from '@empire/math';
import { RESOURCE_ZH } from '../app/entity-presentation.js';
import { game, getMarketFeePercent, showToast } from '../app/game-state.js';
import type { SoundEngine } from '../audio/sound-engine.js';
import { campaignDialog } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon, type HudIconKey } from './svg-icons.js';
import { selfTermsMarkup, termsCommand, termsFieldset, updateSelfRow, updateTermsRow, wearinessLabel } from './endgame-terms.js';

const STANCES: Record<DiplomaticStance, string> = { ally: '同盟', neutral: '中立', enemy: '敌对' };
const STANCE_ICONS: Record<DiplomaticStance, HudIconKey> = { ally: 'shield', neutral: 'policy', enemy: 'sword' };
const RESOURCES: readonly ResourceType[] = ['food', 'wood', 'gold', 'stone'];
const PERSONALITIES: Record<DiplomaticPersonality, readonly [string, string]> = {
  ambitious: ['雄心扩张', '国力占优时，倾向向弱邻扩张。'],
  guardian: ['秩序守护', '重视攻守同盟，遇强敌时联合抗衡。'],
  opportunist: ['见风使舵', '紧盯强弱变化，趁对手衰弱时出兵。'],
  mercantile: ['商道务实', '善用物资盈余进贡，扶持盟友、缓和敌意。'],
  vengeful: ['睚眦必报', '遭受进攻时，优先向来犯之国宣战。'],
  balancer: ['均势纵横', '警惕一家独大，倾向结盟牵制霸主。'],
};

export function diplomacyPersonalityOf(player: Pick<PlayerHudState, 'civId' | 'playerId'>,
  registry: Pick<ContentRegistry, 'civilizations'> & { civAIProfiles?: ReadonlyMap<string, CivAIProfile> }): DiplomaticPersonality {
  const configured = registry.civAIProfiles?.get(player.civId)?.diplomacyPersonality ??
    registry.civilizations.get(player.civId)?.aiProfile?.diplomacyPersonality;
  if (configured) return configured;
  // Use the same civ/seat seed and personality order as the simulation's diplomacy agent.
  const hash = new StateHasher();
  hash.writeString(player.civId);
  hash.writeInt(player.playerId);
  const ids = DiplomaticPersonalitySchema.options;
  return ids[hash.digest() % ids.length]!;
}

// The note also appears verbatim in human allies' battle reports.
export const homeSignals = {
  food: { intent: 'resources', note: '请求粮食', icon: 'food', short: '求粮' },
  wood: { intent: 'resources', note: '请求木材', icon: 'wood', short: '求木' },
  gold: { intent: 'resources', note: '请求黄金', icon: 'gold', short: '求金' },
  stone: { intent: 'resources', note: '请求石料', icon: 'stone', short: '求石' },
  hold: { intent: 'defend', note: '固守防线', icon: 'shield', short: '固守防线' },
  free: { intent: 'attack', note: '自由进攻', icon: 'statAtk', short: '自由进攻' },
} as const;
export type HomeSignal = keyof typeof homeSignals;

export function stanceToward(from: PlayerHudState, to: PlayerHudState): DiplomaticStance {
  return from.diplomacy?.[to.playerId] ?? (from.team === to.team ? 'ally' : 'enemy');
}

/** Alliances require agreement. Either participant can start hostilities. */
export function diplomacyRelations(player: PlayerHudState, players: readonly PlayerHudState[]) {
  const allies: PlayerHudState[] = [], enemies: PlayerHudState[] = [];
  if (!player.defeated) for (const other of players) {
    if (other.playerId === player.playerId || other.defeated) continue;
    const outgoing = stanceToward(player, other), incoming = stanceToward(other, player);
    if (outgoing === 'ally' && incoming === 'ally') allies.push(other);
    else if (outgoing === 'enemy' || incoming === 'enemy') enemies.push(other);
  }
  return { allies, enemies };
}

export function canIssueDiplomacy(snapshot: RenderSnapshot): boolean {
  return !game.readOnly && !game.matchEnded && snapshot.viewerPlayerId === game.localPlayerId &&
    snapshot.players.some(player => player.playerId === snapshot.viewerPlayerId && !player.defeated);
}

export function canSignalAllies(snapshot: RenderSnapshot): boolean {
  const viewer = snapshot.players.find(player => player.playerId === snapshot.viewerPlayerId);
  return !!viewer && !viewer.defeated && !game.readOnly && !game.matchEnded && viewer.playerId === game.localPlayerId &&
    snapshot.players.some(other => !other.defeated && other !== viewer &&
      stanceToward(viewer, other) === 'ally' && stanceToward(other, viewer) === 'ally');
}

/** Non-positional requests pin the sender's settlement, in snapshot milli-tiles. */
export function sendHomeSignal(snapshot: RenderSnapshot, key: HomeSignal, registry: ContentRegistry, send: (cmd: SimCommand) => void): void {
  if (!canSignalAllies(snapshot)) return;
  const playerId = snapshot.viewerPlayerId;
  const own = snapshot.entities.filter(e => e.ownerId === playerId && e.action !== 'dead');
  const home = own.find(e => e.kind === 'building' && e.constructionProgress === 1 && registry.entities.get(e.defId)?.production?.canAdvanceAge)
    ?? own.find(e => e.kind === 'building') ?? own[0];
  if (!home) { showToast('暂无可标记的己方据点或部队'); return; }
  const { intent, note } = homeSignals[key];
  send({ type: 'map_flare', playerId, intent, note, target: { x: home.x, y: home.y } });
  showToast(`已通知盟友 · ${note}`);
}

export class DiplomacyModal {
  private readonly root = campaignDialog('diplomacy-modal', 'diplomacy-title', () => this.hide());
  private snapshot: RenderSnapshot | null = null;
  private diplomacyLocked = false;
  private rowKey = '';

  constructor(
    private readonly registry: ContentRegistry,
    private readonly send: (cmd: SimCommand) => void,
    private readonly sound: Pick<SoundEngine, 'playDiplomacyHorn' | 'playTributeCoins' | 'playError'>,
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
        <p class="dip-fee"><span class="dip-terms"></span> <span class="dip-response" role="status"></span></p>
      </section>`;
    this.root.querySelector('.campaign-close')!.addEventListener('click', () => this.hide());
    this.root.addEventListener('click', (ev) => {
      const button = ev.target instanceof Element ? ev.target.closest<HTMLButtonElement>('button') : null;
      const row = button?.closest<HTMLElement>('[data-player-id]');
      if (!button || !row || button.matches(':disabled') || !this.snapshot) return;
      const playerId = this.snapshot.viewerPlayerId;
      if (!canIssueDiplomacy(this.snapshot)) return;
      const aim = button.dataset.aim;
      if (aim === 'attack' || aim === 'defend' || button.dataset.homeSignal) {
        const snapshot = this.snapshot;
        if (!canSignalAllies(snapshot)) return;
        this.hide();
        if (aim === 'attack' || aim === 'defend') {
          game.flareIntent = aim;
          document.getElementById('btn-flare')!.click();
        } else {
          sendHomeSignal(snapshot, button.dataset.homeSignal as HomeSignal, this.registry, this.send);
        }
        return;
      }
      const targetPlayerId = Number(row.dataset.playerId);
      const terms = termsCommand(button, playerId, targetPlayerId);
      if (terms) {
        this.send(terms);
        this.sound.playDiplomacyHorn('neutral');
        this.root.querySelector<HTMLElement>('.dip-response')!.textContent = '条款已送出，等待对方答复。';
        return;
      }
      const stance = button.dataset.stance as DiplomaticStance | undefined;
      const resource = button.dataset.resource as ResourceType | undefined;
      if (stance && button.getAttribute('aria-pressed') !== 'true') {
        this.send({ type: 'set_diplomacy', playerId, targetPlayerId, stance });
        this.sound.playDiplomacyHorn(stance);
      } else if (resource) {
        const viewer = this.snapshot.players.find(p => p.playerId === playerId);
        if (!viewer) return;
        const response = this.root.querySelector<HTMLElement>('.dip-response')!;
        if (viewer.resources[resource] < 100) {
          this.sound.playError();
          response.textContent = `还差 ${100 - viewer.resources[resource]} ${RESOURCE_ZH[resource]}。`;
          return;
        }
        response.textContent = '';
        this.send({ type: 'tribute', playerId, targetPlayerId, resource, amount: 100 });
        this.sound.playTributeCoins();
      }
    });
  }

  isOpen(): boolean { return this.root.open; }

  toggle(snapshot: RenderSnapshot, diplomacyLocked: boolean): void {
    if (this.root.open) { this.hide(); return; }
    this.diplomacyLocked = diplomacyLocked;
    this.rowKey = '';
    this.root.querySelector('.dip-response')!.textContent = '';
    this.root.showModal();
    this.root.querySelector('.dip-body')!.scrollTop = 0;
    this.update(snapshot);
  }

  hide(): void {
    this.root.close();
    this.snapshot = null;
  }

  private makeRow(player: PlayerHudState, self: boolean, observing: boolean, showGraph: boolean): HTMLLIElement {
    const row = document.createElement('li');
    row.className = `dip-row${self ? ' dip-self' : ''}`;
    row.dataset.playerId = String(player.playerId);
    row.style.setProperty('--seat-color', TEAM_COLORS[player.colorIndex] ?? 'var(--gold)');
    row.innerHTML = `<div class="dip-identity">
      ${getCivCrestSvg(player.civId, 'dip-civ')}
      <h3><i class="seat-dot" aria-hidden="true"></i><span></span>${self ? `<span class="dip-self-pill">${observing ? '观察中' : '我方'}</span>` : ''}</h3>
      <p class="dip-seat"></p><p class="dip-score"></p><span class="dip-personality"></span>
    </div>`;
    row.querySelector('h3 > span')!.textContent = this.registry.civilizations.get(player.civId)?.displayName ?? player.civId;
    const badge = row.querySelector<HTMLElement>('.dip-personality')!;
    const [label, tip] = PERSONALITIES[diplomacyPersonalityOf(player, this.registry)];
    badge.textContent = label;
    badge.title = tip;
    row.querySelector('.dip-seat')!.textContent = `${player.playerId + 1} 号 · 第 ${player.team + 1} 队${self ? '' : ' · ' + player.name}`;
    if (self) {
      row.insertAdjacentHTML('beforeend', selfTermsMarkup());
      row.insertAdjacentHTML('beforeend', `
        <fieldset class="dip-actions" data-allied-orders hidden>
          <legend class="dip-legend-row"><span>向全体盟友下令</span></legend>
          <div class="dip-choices" style="grid-template-columns:repeat(2,minmax(0,1fr))">
            <button type="button" data-aim="attack" title="点选战场或小地图，指定集结总攻的目标">集结总攻</button>
            <button type="button" data-aim="defend" title="点选战场或小地图，指定需要援军的位置">紧急协防</button>
            <button type="button" data-home-signal="hold" title="请盟友驻守我方据点">固守防线</button>
            <button type="button" data-home-signal="free" title="解除固守，由盟友自行选择进攻目标">自由进攻</button>
          </div>
        </fieldset>
        <fieldset class="dip-actions" data-allied-orders hidden>
          <legend class="dip-legend-row"><span>向全体盟友求援</span></legend>
          <div class="dip-choices dip-resources">
            ${RESOURCES.map(id => `<button type="button" data-home-signal="${id}" aria-label="${homeSignals[id].note}">${hudIcon(id)}${homeSignals[id].short}</button>`).join('')}
          </div>
        </fieldset>`);
    } else {
      row.insertAdjacentHTML('beforeend', `
        <fieldset class="dip-actions"${this.diplomacyLocked ? ' disabled' : ''}>
          <legend class="dip-legend-row"><span>${observing ? '外交立场' : this.diplomacyLocked ? '我方立场 · 已锁定' : '我方立场'}</span><span class="dip-incoming"></span></legend>
          <div class="dip-choices">
            ${(Object.keys(STANCES) as DiplomaticStance[]).map(stance => `<button type="button" data-stance="${stance}">${hudIcon(STANCE_ICONS[stance])}<span>${STANCES[stance]}</span></button>`).join('')}
          </div>
        </fieldset>
        <fieldset class="dip-actions">
          <legend class="dip-legend-row"><span>进贡资源</span></legend>
          <div class="dip-choices dip-resources">
            ${RESOURCES.map(id => `<button type="button" data-resource="${id}" aria-label="进贡 100 ${RESOURCE_ZH[id]}">${hudIcon(id)}<span>100</span></button>`).join('')}
          </div>
        </fieldset>`);
      if (!observing) row.insertAdjacentHTML('beforeend', termsFieldset());
    }
    if (showGraph) row.insertAdjacentHTML('beforeend', '<div class="dip-relations" aria-label="合纵连横关系"></div>');
    return row;
  }

  private updateRelations(node: HTMLElement, player: PlayerHudState, players: PlayerHudState[]): void {
    const { allies, enemies } = diplomacyRelations(player, players);
    const key = [allies, enemies].map(group => group.map(p => p.playerId).join(',')).join('/');
    if (node.dataset.members === key) return;
    node.dataset.members = key;
    const chips: HTMLElement[] = [];
    for (const [kind, label, peers] of [['ally', '盟', allies], ['enemy', '战', enemies]] as const) {
      const group = document.createElement('span');
      group.className = `dip-pact dip-pact-${kind}`;
      group.title = kind === 'ally' ? '双方均承认同盟' : '至少一方已宣告敌对';
      const mark = document.createElement('b');
      mark.textContent = label;
      group.append(mark);
      if (!peers.length) group.append('—');
      for (const peer of peers) {
        const name = this.registry.civilizations.get(peer.civId)?.displayName ?? peer.name;
        const chip = document.createElement('span');
        chip.className = 'dip-peer';
        chip.style.setProperty('--seat-color', TEAM_COLORS[peer.colorIndex] ?? 'var(--gold)');
        chip.textContent = Array.from(name).slice(0, 2).join('');
        chip.title = `${peer.playerId + 1} 号 · ${name}`;
        group.append(chip);
      }
      chips.push(group);
    }
    node.replaceChildren(...chips);
  }

  update(snapshot: RenderSnapshot): void {
    if (!this.root.open) return;
    this.snapshot = snapshot;
    const viewer = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId);
    const observing = !viewer || game.readOnly || snapshot.viewerPlayerId !== game.localPlayerId;
    const showGraph = snapshot.players.length >= 3;
    const key = [snapshot.viewerPlayerId, observing, ...snapshot.players.map(p => `${p.playerId}/${p.civId}/${p.colorIndex}`)].join(':');
    if (this.rowKey !== key) {
      this.rowKey = key;
      this.root.querySelector('.dip-response')!.textContent = '';
      this.root.querySelector('.dip-roster')!.replaceChildren(...snapshot.players.map(p =>
        this.makeRow(p, p.playerId === snapshot.viewerPlayerId, observing, showGraph)));
    }
    const canAct = canIssueDiplomacy(snapshot);
    const canSignal = canSignalAllies(snapshot);
    for (const controls of this.root.querySelectorAll<HTMLElement>('[data-allied-orders]')) controls.hidden = !canSignal;
    const hasMarket = !!viewer && !observing && snapshot.entities.some(e => e.ownerId === viewer.playerId && e.action !== 'dead' &&
      e.constructionProgress === 1 && this.registry.entities.get(e.defId)?.tags.includes('market'));
    const fee = hasMarket && viewer ? getMarketFeePercent(viewer) : 30;
    const note = hasMarket ? '市场已建成' : '无市场时仅可向双向同盟进贡';
    this.root.querySelector('.dip-terms')!.textContent = observing ? '观战席 · 仅查看各国外交关系。' :
      `${note}。进贡税率 ${fee}%，每送出 100，对方实收 ${100 - fee}。`;
    for (const player of snapshot.players) {
      const row = this.root.querySelector<HTMLElement>(`[data-player-id="${player.playerId}"]`)!;
      const age = this.registry.ages.get(player.age)?.displayName ?? player.age;
      const power = player.powerRating?.total;
      const lord = player.overlordId !== undefined ? snapshot.players.find(p => p.playerId === player.overlordId) : undefined;
      const fealty = lord ? ` · ${this.registry.civilizations.get(lord.civId)?.displayName ?? lord.name}藩属` : '';
      const weary = wearinessLabel(player);
      // A fallen realm keeps its line in the roster as history, without controls that can no longer apply.
      if (player.defeated) row.dataset.fallen = '';
      else delete row.dataset.fallen;
      row.querySelector('.dip-score')!.textContent =
        `${age} · ${power !== undefined ? `国力 ${power}` : `${player.score} 分`}${weary ? ` · ${weary}` : ''}${fealty}${player.defeated ? ' · 已淘汰' : ''}`;
      if (player.playerId === viewer?.playerId) updateSelfRow(row, player, snapshot.players, canAct, this.registry);
      else updateTermsRow(row, viewer, player, canAct, this.diplomacyLocked);
      if (showGraph) this.updateRelations(row.querySelector('.dip-relations')!, player, snapshot.players);
      if (player.playerId === viewer?.playerId) continue;
      const outgoing = viewer && stanceToward(viewer, player), incoming = viewer && stanceToward(player, viewer);
      const canTribute = hasMarket || (outgoing === 'ally' && incoming === 'ally');
      const incomingEl = row.querySelector<HTMLElement>('.dip-incoming')!;
      incomingEl.textContent = incoming ? `对方：${STANCES[incoming]}` : '';
      incomingEl.className = incoming ? `dip-incoming stance-${incoming}` : 'dip-incoming';
      for (const btn of row.querySelectorAll<HTMLButtonElement>('button[data-stance]')) {
        btn.setAttribute('aria-pressed', String(btn.dataset.stance === outgoing));
        btn.disabled = this.diplomacyLocked || !canAct || player.defeated;
      }
      for (const btn of row.querySelectorAll<HTMLButtonElement>('button[data-resource]')) {
        const resource = btn.dataset.resource as ResourceType;
        const disabled = !canAct || player.defeated || !canTribute;
        const amount = viewer?.resources[resource] ?? 0;
        const short = amount < 100;
        btn.disabled = disabled;
        btn.classList.toggle('cant-afford', !disabled && short);
        const reason = observing ? '观战席无法进贡' : game.matchEnded ? '对局已结束' : viewer?.defeated || player.defeated ? '势力已淘汰' : !canTribute ? '需要市场或双向同盟'
          : short ? `${RESOURCE_ZH[resource]}不足 100` : '';
        if (disabled) {
          btn.title = `进贡 100 ${RESOURCE_ZH[resource]} · ${reason}`;
          delete btn.dataset.tipTitle;
          delete btn.dataset.tip;
        } else {
          btn.removeAttribute('title');
          btn.dataset.tipTitle = `进贡 100 ${RESOURCE_ZH[resource]}`;
          btn.dataset.tip = short ? `库存 ${amount} / 100 · ${reason}` : `税率 ${fee}% · 对方实收 ${100 - fee}`;
        }
      }
    }
  }
}
