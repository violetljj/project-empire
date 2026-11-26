import { AGE_ORDER, SIM_TPS, type AIDifficulty, type CivilizationDef, type EffectHook, type VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { MatchFormat } from '../worker/sim.worker.js';
import { campaignDialog, campaignPortrait, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';

export interface SkirmishLaunchConfig {
  matchFormat: MatchFormat;
  victoryMode: VictoryMode;
  playerCivId: string;
  enemyCivId: string;
  aiDifficulty: AIDifficulty;
  templateId: string;
  mapSize: number;
  seed: number;
}

const DIFFICULTIES: Array<{ id: AIDifficulty; name: string; desc: string }> = [
  { id: 'casual', name: '休闲', desc: '敌军发展缓慢，适合熟悉战场。' },
  { id: 'standard', name: '标准', desc: '敌军兼顾经济发展与侦察。' },
  { id: 'hard', name: '困难', desc: '敌军加快升级，按战况转换兵种。' },
  { id: 'grandmaster', name: '宗师', desc: '敌军发起多线袭扰，频繁拉扯部队。' },
];

const ruleTargets: Record<string, string> = {
  unit: '单位', farm: '农田', cavalry: '骑兵', defense: '城防', villager: '村民', camel: '骆驼',
  infantry: '步兵', building: '建筑', anti_cavalry: '反骑部队', anti_archer: '反弓部队', siege: '攻城器械',
  barracks: '兵营', tower: '哨塔', outpost: '哨站',
};

function summarizeHook({ event, params: p }: EffectHook, registry: ContentRegistry): string[] {
  const rules: string[] = [];
  const target = String(p.tagFilter ?? p.targetKind ?? '');
  const subject = ruleTargets[target] ?? target;
  switch (event) {
    case 'onMatchStart':
      if (typeof p.influenceMultiplier === 'number') rules.push(`军事生产与烽火协同 ×${p.influenceMultiplier}`);
      if (typeof p.chargeBonusPct === 'number') rules.push(`冲锋额外附加 ${p.chargeBonusPct}% 基础攻击`);
      if (typeof p.bonusSheep === 'number') rules.push(`开局额外获得 ${p.bonusSheep} 只绵羊`);
      if (typeof p.marketFeePercent === 'number') rules.push(`市场手续费 ${p.marketFeePercent}%`);
      if (typeof p.tradeBonusGoldPct === 'number') rules.push(`商车单趟黄金 +${p.tradeBonusGoldPct}%`);
      if (typeof p.tradeBonusFood === 'number') rules.push(`商车单趟带回 ${p.tradeBonusFood} 食物`);
      if (typeof p.fieldBuilderTag === 'string' && Array.isArray(p.fieldBuildableTags)) {
        const sites = p.fieldBuildableTags.filter((tag): tag is string => typeof tag === 'string');
        if (sites.length) rules.push(`${ruleTargets[p.fieldBuilderTag] ?? p.fieldBuilderTag}可直接建造前线${sites.map(tag => ruleTargets[tag] ?? tag).join('、')}`);
      }
      break;
    case 'onAgeUp': {
      const discounts: string[] = [];
      for (const age of AGE_ORDER) {
        const factor = p[age];
        if (typeof factor === 'number') discounts.push(`${registry.getAge(age).displayName.replace('时代', '')}省 ${Math.round((1 - factor) * 100)}%`);
      }
      if (discounts.length) rules.push('科技研发' + discounts.join('、'));
      if (typeof p.ageUpGoldBonus === 'number') rules.push(`每次升时代获 ${p.ageUpGoldBonus} 黄金`);
      break;
    }
    case 'onBuildingComplete':
      if (typeof p.flatWoodRefund === 'number') rules.push(`${subject || '建筑'}建成返还 ${p.flatWoodRefund} 木材`);
      if (typeof p.refundPercent === 'number') rules.push(`${subject || '建筑'}建成返还 ${p.refundPercent}% 造价`);
      break;
    case 'onUnitSpawn':
      if (typeof p.woodRefund === 'number') rules.push(`训练${subject || '单位'}返还 ${p.woodRefund} 木材`);
      break;
    case 'onKill': {
      const trigger = p.victimKind === 'building' ? '摧毁敌方建筑' : typeof p.everyNKills === 'number' ? `每击杀 ${p.everyNKills} 敌` : '击杀敌兵';
      const gains = [];
      for (const [key, name] of Object.entries({ food: '食物', wood: '木材', gold: '黄金', stone: '石料' })) {
        if (typeof p[key] === 'number') gains.push(`${p[key]} ${name}`);
      }
      if (gains.length) rules.push(`${trigger}获 ${gains.join('、')}`);
      if (typeof p.attackBuffPct === 'number' && typeof p.buffTicks === 'number') {
        rules.push(`${trigger}触发${p.buffLabel ?? '赐福'}，全军攻击 +${p.attackBuffPct}%，持续 ${p.buffTicks / SIM_TPS} 秒`);
      }
      break;
    }
    case 'periodicAura':
      if (typeof p.intervalTicks === 'number' && typeof p.healAmount === 'number') {
        rules.push(`${subject}${p.outOfCombatOnly ? '脱战后' : ''}每 ${p.intervalTicks / SIM_TPS} 秒恢复 ${p.healAmount} 生命`);
      }
      break;
  }
  return rules;
}

export function renderCivRules(list: HTMLElement, civ: CivilizationDef, registry: ContentRegistry): void {
  const add = (label: string, passive = false) => {
    const chip = document.createElement('li');
    if (passive) chip.className = 'civ-passive';
    chip.textContent = label;
    list.append(chip);
  };
  for (const hook of civ.hooks) for (const label of summarizeHook(hook, registry)) add(label);
  for (const mod of civ.modifiers) add(summarizeModifier(mod, registry), true);
}

function summarizeModifier(mod: CivilizationDef['modifiers'][number], registry: ContentRegistry): string {
  const target = mod.target.defIds?.map((id) => registry.entities.get(id)?.displayName ?? id).join('、')
    ?? mod.target.tags?.map((tag) => ruleTargets[tag] ?? tag).join('、') ?? '全单位';
  const statMap: Record<string, string> = {
    'resourceNode.initialAmount': '储量',
    'health.armorByClass.melee': '近防',
    'health.armorByClass.pierce': '远防',
    'health.maxHp': '生命',
    'locomotion.speedMilliPerTick': '移速',
    populationProvided: '人口上限',
    visionRadiusTiles: '视野',
    trainTicks: '训练耗时',
    'cost.food': '食物成本',
    'cost.wood': '木材成本',
    'combat.primaryAttack.melee': '近攻',
    'combat.primaryAttack.pierce': '远攻',
    'combat.primaryMaxRangeMilli': '射程',
    'gatherer.gatherPerTickMilli.food': '采食速率',
    'gatherer.gatherPerTickMilli.wood': '伐木速率',
    'gatherer.gatherPerTickMilli.gold': '采金速率',
    'gatherer.gatherPerTickMilli.stone': '采石速率',
  };
  const label = statMap[mod.stat] ?? mod.stat;
  let valStr = String(mod.value);
  if (mod.op === 'mul') {
    const pct = Math.round((mod.value - 1) * 100);
    valStr = `${pct >= 0 ? '+' : ''}${pct}%`;
  } else if (mod.op === 'add') {
    valStr = `${mod.value >= 0 ? '+' : ''}${mod.value}`;
  } else {
    valStr = `=${mod.value}`;
  }
  const ageCond = mod.condition?.minAge ? `（${registry.getAge(mod.condition.minAge).displayName}起）` : '';
  const value = mod.stat === 'combat.primaryMaxRangeMilli' && mod.op === 'add'
    ? `${mod.value >= 0 ? '+' : ''}${mod.value / 1000} 格` : valStr;
  return `${target}${label} ${value}${ageCond}`;
}

export class SkirmishLobbyModal {
  private readonly root: HTMLDialogElement;
  private config: SkirmishLaunchConfig;

  constructor(
    private readonly registry: ContentRegistry,
    initial: SkirmishLaunchConfig,
    private readonly onLaunch: (cfg: SkirmishLaunchConfig) => void,
    private readonly onOpenTechTree: (civId: string) => void,
  ) {
    this.config = { ...initial };
    this.root = campaignDialog('skirmish-lobby-modal', 'lobby-title', () => this.hide());
  }

  isOpen(): boolean {
    return this.root.open;
  }

  show(current: SkirmishLaunchConfig): void {
    this.config = { ...current };
    this.render();
    if (!this.root.open) this.root.showModal();
  }

  hide(): void {
    this.root.close();
  }

  private render(): void {
    const civs = Array.from(this.registry.civilizations.values());
    const maps = Array.from(this.registry.mapTemplates.values());
    const chosen = this.registry.getCivilization(this.config.playerCivId);
    const map = this.registry.mapTemplates.get(this.config.templateId);
    const cards = civs.map((c) => `
      <button type="button" class="lobby-civ-card" data-civ="${c.id}" aria-pressed="${chosen.id === c.id}">
        <span class="lobby-plate">${campaignPortrait(c.id)}</span>
        <span class="lobby-caption">
          <strong>${c.displayName}</strong><small>${specialty(c.id)}</small>
        </span>
      </button>`).join('');
    const difficulty = DIFFICULTIES.find((d) => d.id === this.config.aiDifficulty);
    this.root.innerHTML = `
      <section class="campaign-book lobby-dialog">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('lobby')}</span><h2 id="lobby-title">遭遇战大厅</h2></div>
          <button class="campaign-close" id="lobby-close" aria-label="关闭遭遇战大厅" title="关闭 · Esc">${hudIcon('close')}</button>
        </header>
        <div class="lobby-body">
          <section class="lobby-atlas">
            <div class="campaign-section"><h3>选择文明</h3><span>专属兵种图鉴</span></div>
            <div class="lobby-civ-grid" aria-label="我方文明">${cards}</div>
            <div class="lobby-dossier" id="lobby-dossier"></div>
          </section>
          <section class="lobby-orders">
            <div class="campaign-section"><h3>出征部署</h3>${hudIcon('compass')}</div>
            <div class="lobby-row-inline">
              <label class="lobby-field">对战规模
                <select id="lobby-format-select">
                  <option value="1v1">1v1 单挑</option><option value="2v2">2v2 同盟战</option><option value="ffa4">4 人混战 (FFA)</option>
                </select>
              </label>
              <label class="lobby-field">胜利规则
                <select id="lobby-victory-select">
                  <option value="standard">标准（奇观/圣物）</option><option value="conquest">纯征服</option><option value="regicide">弑君模式</option>
                </select>
              </label>
            </div>
            <label class="lobby-field">首位对手文明
              <select id="lobby-enemy-select"><option value="random">随机文明</option>
                ${civs.map((c) => `<option value="${c.id}">${c.displayName} · ${specialty(c.id)}</option>`).join('')}
              </select>
            </label>
            <fieldset class="lobby-field"><legend>AI 难度</legend>
              <div class="lobby-diff-row">${DIFFICULTIES.map((d) => `<button class="lobby-opt-btn" data-diff="${d.id}" aria-pressed="${this.config.aiDifficulty === d.id}" title="${d.desc}">${d.name}</button>`).join('')}</div>
              <p class="lobby-help" id="lobby-diff-note">${difficulty?.desc ?? ''}</p>
            </fieldset>
            <fieldset class="lobby-field"><legend>战场地图</legend>
              <div class="lobby-map-list">${maps.map((m) => `<button class="lobby-map-btn" data-map="${m.id}" aria-pressed="${this.config.templateId === m.id}" title="${m.description}">${m.displayName}</button>`).join('')}</div>
              <p class="lobby-help" id="lobby-map-note">${map?.description ?? ''}</p>
            </fieldset>
            <div class="lobby-row-inline">
              <label class="lobby-field">地图尺寸
                <select id="lobby-size-select"><option value="64">紧凑 · 64 × 64</option><option value="80">标准 · 80 × 80</option><option value="96">宏大 · 96 × 96</option></select>
              </label>
              <div class="lobby-field"><label for="lobby-seed-input">地图种子</label><div class="lobby-seed">
                <input id="lobby-seed-input" type="number" step="1" value="${this.config.seed}"/>
                <button id="lobby-rand-seed" aria-label="随机地图种子" title="随机地图种子">${hudIcon('dice')}</button>
              </div></div>
            </div>
            <button id="lobby-launch-btn" class="lobby-launch-btn">${hudIcon('lobby')}<span>开始遭遇战</span></button>
          </section>
        </div>
      </section>`;

    const updateDossier = () => {
      const civ = this.registry.getCivilization(this.config.playerCivId);
      const building = civ.uniqueBuildingId && this.registry.entities.get(civ.uniqueBuildingId);
      const units = [...(civ.extraUniqueUnitIds ?? []), civ.uniqueUnitId].map(id => {
        const unit = this.registry.getEntity(id);
        const replaces = Object.entries(civ.replacesEntities).find(([, replacement]) => replacement === id)?.[0];
        const role = replaces ? `替换${this.registry.getEntity(replaces).displayName}` : id === civ.uniqueUnitId ? '城堡精锐' : '早期兵种';
        return `<span><b>${unit.displayName}</b>（${this.registry.getAge(unit.age).displayName} · ${role}）</span>`;
      });
      const bans = [...civ.disabledEntityIds.map((id) => this.registry.entities.get(id)?.displayName ?? id),
        ...civ.disabledTechIds.map((id) => this.registry.techs.get(id)?.displayName ?? id)];
      this.root.querySelector<HTMLElement>('#lobby-dossier')!.innerHTML = `
        <div class="lobby-seal">${getCivCrestSvg(civ.id)}</div>
        <div class="lobby-dossier-text">
          <div class="lobby-dossier-title"><h3>${civ.displayName}</h3><i lang="en">${civ.englishName}</i></div>
          <p>${civ.tagline}</p>
        </div>
        <button class="campaign-leaf" id="lobby-inspect-tt" title="${bans.length ? '禁用路线 · ' + bans.join('、') : '完整科技路线'}">${hudIcon('techTree')}<span>科技树</span></button>
        <dl class="lobby-signatures">
          ${building ? `<dt>专属建筑</dt><dd><b>${building.displayName}</b>（${this.registry.getAge(building.age).displayName}）${building.buildingAura ? `<small>${summarizeBuildingAura(building.buildingAura, this.registry)}</small>` : ''}</dd>` : ''}
          <dt>专属兵种</dt><dd>${units.join('　')}</dd>
        </dl>
        <ul class="civ-rule-list" aria-label="文明规则"></ul>`;
      renderCivRules(this.root.querySelector('.civ-rule-list')!, civ, this.registry);
      this.root.querySelector('#lobby-inspect-tt')!.addEventListener('click', () => this.onOpenTechTree(civ.id));
    };
    updateDossier();

    this.root.querySelector('#lobby-close')!.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('[data-civ]').forEach((card) => {
      card.addEventListener('click', () => {
        this.config.playerCivId = card.dataset.civ!;
        this.markSelection('[data-civ]', card);
        updateDossier();
      });
    });
    this.root.querySelectorAll<HTMLButtonElement>('[data-diff]').forEach((button) => {
      button.addEventListener('click', () => {
        const level = DIFFICULTIES.find((d) => d.id === button.dataset.diff)!;
        this.config.aiDifficulty = level.id;
        this.markSelection('[data-diff]', button);
        this.root.querySelector('#lobby-diff-note')!.textContent = level.desc;
      });
    });
    this.root.querySelectorAll<HTMLButtonElement>('[data-map]').forEach((button) => {
      button.addEventListener('click', () => {
        const template = this.registry.mapTemplates.get(button.dataset.map!)!;
        this.config.templateId = template.id;
        this.markSelection('[data-map]', button);
        this.root.querySelector('#lobby-map-note')!.textContent = template.description;
      });
    });
    const format = this.root.querySelector<HTMLSelectElement>('#lobby-format-select')!;
    format.value = this.config.matchFormat;
    format.addEventListener('change', () => { this.config.matchFormat = format.value as MatchFormat; });
    const victory = this.root.querySelector<HTMLSelectElement>('#lobby-victory-select')!;
    victory.value = this.config.victoryMode;
    victory.addEventListener('change', () => { this.config.victoryMode = victory.value as VictoryMode; });
    const enemy = this.root.querySelector<HTMLSelectElement>('#lobby-enemy-select')!;
    enemy.value = this.config.enemyCivId;
    enemy.addEventListener('change', () => { this.config.enemyCivId = enemy.value; });
    const size = this.root.querySelector<HTMLSelectElement>('#lobby-size-select')!;
    size.value = String(this.config.mapSize);
    size.addEventListener('change', () => { this.config.mapSize = Number(size.value); });
    const seed = this.root.querySelector<HTMLInputElement>('#lobby-seed-input')!;
    seed.addEventListener('input', () => {
      if (Number.isFinite(seed.valueAsNumber)) this.config.seed = Math.floor(seed.valueAsNumber);
    });
    this.root.querySelector('#lobby-rand-seed')!.addEventListener('click', () => {
      this.config.seed = Math.floor(100000 + Math.random() * 899999);
      seed.value = String(this.config.seed);
    });
    this.root.querySelector('#lobby-launch-btn')!.addEventListener('click', () => {
      let enemyId = this.config.enemyCivId;
      if (enemyId === 'random') {
        const index = (Math.abs(this.config.seed) + 3) % civs.length;
        const candidate = civs[index]!;
        enemyId = candidate.id === this.config.playerCivId ? civs[(index + 1) % civs.length]!.id : candidate.id;
      }
      this.hide();
      this.onLaunch({ ...this.config, enemyCivId: enemyId });
    });
  }

  private markSelection(selector: string, selected: Element): void {
    for (const item of this.root.querySelectorAll(selector)) {
      item.setAttribute('aria-pressed', String(item === selected));
    }
  }
}
