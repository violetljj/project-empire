import { AGE_ORDER, SIM_TPS, type ImperialDoctrineDef, type PlayerHudState } from '@empire/contracts';
import { game, registry, sendCommand } from '../app/game-state.js';
import { campaignDialog } from './campaign-heraldry.js';
import { generatedUiArt } from './generated-ui-art.js';
import { hudIcon } from './svg-icons.js';
import { tradeoffMarkup } from './tradeoff-text.js';
import './imperial-policy.css';

function canAdopt(player: PlayerHudState, doctrine: ImperialDoctrineDef): boolean {
  return !player.doctrineId && AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(doctrine.minAge)
    && (player.prestige ?? 0) >= doctrine.prestigeCost;
}

function makeChoice(name: string, description: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'imperial-choice';
  button.innerHTML = `<strong></strong><div class="imperial-description">${tradeoffMarkup(description)}</div><small></small>`;
  button.querySelector('strong')!.textContent = name;
  return button;
}

function setChoice(button: HTMLButtonElement, selected: boolean, enabled: boolean, label: string): void {
  button.disabled = !enabled;
  button.setAttribute('aria-pressed', String(selected));
  button.querySelector('small')!.textContent = label;
}

export class ImperialPolicyPanel {
  private readonly trigger = document.querySelector<HTMLButtonElement>('#btn-imperial-policy')!;
  private readonly dialog = campaignDialog('imperial-policy-modal', 'imperial-policy-title', () => this.dialog.close());
  private readonly policies = new Map<string, HTMLButtonElement>();
  private readonly doctrines = new Map<string, HTMLButtonElement>();
  private readonly policyCooldowns = new Set(Array.from(registry.economicPolicies.values(),
    policy => Math.ceil(policy.cooldownTicks / SIM_TPS)));
  private lastState = '';

  constructor() {
    this.trigger.querySelector('.policy-seal')!.innerHTML = hudIcon('policy');
    this.trigger.querySelector('.policy-stars')!.innerHTML = `${hudIcon('prestige')}<span></span>`;
    this.dialog.innerHTML = `
      <article class="campaign-book imperial-book">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark" aria-hidden="true">${generatedUiArt('policy', 'edict')}</span>
            <h2 id="imperial-policy-title">帝国国政</h2></div>
          <button type="button" class="campaign-close" aria-label="关闭国政面板" autofocus>${hudIcon('close')}</button>
        </header>
        <div class="imperial-pages">
          <section class="imperial-prosperity" aria-labelledby="prosperity-level">
            <div class="prosperity-summary"><h3 id="prosperity-level"></h3><strong id="prosperity-score"></strong></div>
            <progress id="prosperity-progress" aria-label="城镇繁荣度"></progress>
            <p id="prosperity-next"></p>
            <dl id="prosperity-benefits">
              <div><dt>${hudIcon('gold')}税赋</dt><dd id="prosperity-tax"></dd></div>
              <div><dt>${hudIcon('pop')}村民训练</dt><dd id="prosperity-training"></dd></div>
              <div><dt>${hudIcon('sword')}城镇中心火力</dt><dd id="prosperity-attack"></dd></div>
            </dl>
            <p id="prosperity-empty">提升至首档可获得税金、村民训练与城镇中心火力加成。</p>
            <details class="prosperity-help"><summary>如何提升繁荣度</summary>
              <p>在城镇中心 9 格内建造民居、磨坊、粮仓、市场、行会、大学或文明地标。</p>
            </details>
          </section>
          <section aria-labelledby="policy-heading">
            <div class="imperial-section-head"><h3 id="policy-heading">${hudIcon('techEconomy')}经济政策</h3><span id="policy-cooldown"></span></div>
            <div id="economic-policy-choices" class="imperial-choices"></div>
          </section>
          <section id="doctrine-section" aria-labelledby="doctrine-heading">
            <div class="imperial-section-head"><h3 id="doctrine-heading">${generatedUiArt('policy', 'covenant')}帝国信条</h3>
              <span class="imperial-doctrine-note">择一采纳，永久生效</span>
              <span class="imperial-prestige">${hudIcon('prestige')}<b id="doctrine-prestige"></b></span>
            </div>
            <p class="doctrine-sealed-note"></p>
            <div id="imperial-doctrine-choices" class="imperial-choices"></div>
          </section>
        </div>
      </article>`;
    this.dialog.querySelector('.campaign-close')!.addEventListener('click', () => this.dialog.close());
    this.dialog.addEventListener('keydown', event => event.stopPropagation());
    this.trigger.addEventListener('keydown', event => {
      if (event.code === 'Space') event.stopPropagation();
    });
    this.trigger.addEventListener('click', () => this.dialog.showModal());

    for (const policy of registry.economicPolicies.values()) {
      const button = makeChoice(policy.displayName, policy.description);
      button.dataset.policyId = policy.id;
      button.addEventListener('click', () => {
        const player = this.player;
        if (player && !button.disabled && !game.matchEnded) {
          sendCommand({ type: 'set_economic_policy', playerId: player.playerId, policyId: policy.id });
        }
      });
      this.policies.set(policy.id, button);
      this.dialog.querySelector('#economic-policy-choices')!.append(button);
    }
    for (const doctrine of registry.doctrines.values()) {
      const button = makeChoice(doctrine.displayName, doctrine.description.replace(/(^|[。！？])\s*永久生效。?\s*$/, '$1'));
      button.dataset.doctrineId = doctrine.id;
      button.addEventListener('click', () => {
        const player = this.player;
        if (player && !button.disabled && !game.matchEnded) {
          sendCommand({ type: 'adopt_doctrine', playerId: player.playerId, doctrineId: doctrine.id });
        }
      });
      this.doctrines.set(doctrine.id, button);
      this.dialog.querySelector('#imperial-doctrine-choices')!.append(button);
    }
  }

  private player?: PlayerHudState;

  reset(): void {
    if (this.dialog.open) this.dialog.close();
    this.trigger.disabled = true;
    this.player = undefined;
    this.lastState = '';
  }

  update(player: PlayerHudState): void {
    this.player = player;
    const cooldown = Math.ceil((player.policyCooldownTicks ?? 0) / SIM_TPS);
    const tier = player.prosperityTier ?? 0;
    const score = player.prosperityScore ?? 0;
    const prestige = player.prestige ?? 0;
    const canIssue = !game.matchEnded && !player.defeated;
    const state = [player.playerId, player.age, player.economicPolicyId, cooldown, tier, score,
      prestige, player.doctrineId, canIssue].join('|');
    if (state === this.lastState) return;
    this.lastState = state;

    const policy = player.economicPolicyId ? registry.economicPolicies.get(player.economicPolicyId) : undefined;
    const title = policy?.displayName ?? '未定国策';
    const ready = canIssue && Array.from(registry.doctrines.values()).some(doctrine => canAdopt(player, doctrine));
    this.trigger.disabled = false;
    const summary = `帝国国政 · ${title} · 繁荣 ${tier} 档${ready ? ' · 可采纳帝国信条' : ''}`;
    this.trigger.removeAttribute('title');
    this.trigger.dataset.tipTitle = '帝国国政';
    this.trigger.dataset.tipMeta = `${title} · 繁荣 ${tier} 档`;
    this.trigger.dataset.tip = ready ? '可采纳永久帝国信条，点击打开国政面板' : '查看城镇繁荣度、切换经济政策或采纳帝国信条';
    this.trigger.setAttribute('aria-label', summary);
    this.trigger.querySelector('.policy-abbr')!.textContent = policy ? title.match(/重农|兴商|战备/)?.[0] ?? title.slice(0, 2) : '国策';
    this.trigger.querySelector('.policy-stars > span:last-child')!.textContent = String(tier);
    this.trigger.classList.toggle('doctrine-ready', ready);

    const tiers = registry.prosperityTiers;
    const current = tiers.find(entry => entry.tier === tier);
    const next = tiers.find(entry => entry.tier > tier);
    this.dialog.querySelector('#prosperity-level')!.textContent = `城镇繁荣 · ${current?.label ?? '初建聚落'}`;
    const pointsLeft = next ? next.minScore - score : 0;
    const nextStep = pointsLeft > 0 ? `还需 ${pointsLeft} 点` : '分数已足，需增加建筑种类';
    this.dialog.querySelector('#prosperity-score')!.textContent = next
      ? `${score} / ${next.minScore}`
      : `${score} 点 · 最高档`;
    const nextLabel = this.dialog.querySelector<HTMLElement>('#prosperity-next')!;
    nextLabel.hidden = !next;
    nextLabel.textContent = next ? `${next.label} · ${nextStep}` : '';
    const progress = this.dialog.querySelector<HTMLProgressElement>('#prosperity-progress')!;
    progress.max = next?.minScore ?? current?.minScore ?? 1;
    progress.value = Math.min(score, progress.max);
    const tax = Math.floor((current?.taxGoldPer60Ticks ?? 0) * (100 + (policy?.prosperityTaxBonusPct ?? 0)) / 100);
    this.dialog.querySelector<HTMLElement>('#prosperity-benefits')!.hidden = !current;
    this.dialog.querySelector<HTMLElement>('#prosperity-empty')!.hidden = !!current;
    if (current) {
      this.dialog.querySelector('#prosperity-tax')!.textContent = `+${tax} 金 / ${60 / SIM_TPS} 秒`;
      this.dialog.querySelector('#prosperity-training')!.textContent = `+${current.villagerTrainPct}%`;
      this.dialog.querySelector('#prosperity-attack')!.textContent = `+${current.tcAttackBonusPct}%`;
    }

    const sharedCooldown = this.policyCooldowns.size === 1 ? this.policyCooldowns.values().next().value : undefined;
    this.dialog.querySelector('#policy-cooldown')!.textContent = cooldown
      ? `冷却剩余 ${cooldown} 秒` : sharedCooldown ? `更换后冷却 ${sharedCooldown} 秒` : '';
    for (const [id, button] of this.policies) {
      const active = id === player.economicPolicyId;
      const duration = Math.ceil(registry.economicPolicies.get(id)!.cooldownTicks / SIM_TPS);
      setChoice(button, active, canIssue && !active && !cooldown,
        active ? '施行中' : cooldown ? '冷却中' : sharedCooldown !== undefined ? '施行' : `施行 · 冷却 ${duration} 秒`);
    }
    this.dialog.querySelector('#doctrine-prestige')!.textContent = `威望 ${prestige}`;
    // Doctrines are a castle-age decision: before then the section is one quiet line, not four locked cards.
    const firstAge = Math.min(...Array.from(registry.doctrines.values(), d => AGE_ORDER.indexOf(d.minAge)));
    const sealed = !player.doctrineId && AGE_ORDER.indexOf(player.age) < firstAge;
    const section = this.dialog.querySelector<HTMLElement>('#doctrine-section')!;
    section.toggleAttribute('data-sealed', sealed);
    section.querySelector('.doctrine-sealed-note')!.textContent = sealed
      ? `${registry.getAge(AGE_ORDER[firstAge]!).displayName}开放 · ${registry.doctrines.size} 项信条择一，持续到终局` : '';
    for (const [id, button] of this.doctrines) {
      const doctrine = registry.doctrines.get(id)!;
      const active = player.doctrineId === id;
      const oldEnough = AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(doctrine.minAge);
      let label = `采纳 · ${doctrine.prestigeCost} 威望`;
      if (player.doctrineId) label = active ? '已采纳' : '已择他典';
      else if (!oldEnough) label = `${registry.getAge(doctrine.minAge).displayName}解锁 · ${doctrine.prestigeCost} 威望`;
      else if (prestige < doctrine.prestigeCost) label = `需 ${doctrine.prestigeCost} 威望${prestige ? ` · 缺 ${doctrine.prestigeCost - prestige}` : ''}`;
      button.classList.toggle('lacks-prestige', !player.doctrineId && oldEnough && prestige < doctrine.prestigeCost);
      setChoice(button, active, canIssue && canAdopt(player, doctrine), label);
    }
  }
}
