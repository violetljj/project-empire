import { AGE_ORDER, SIM_TPS, type CivilizationDef, type EffectHook, type MapTemplateDef, type VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import type { MatchFormat } from '../worker/roster-builder.js';
import { campaignDialog, campaignPortrait, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { bindClassicMatchRules, renderClassicMatchRules } from './classic-match-rules.js';
import { LobbyRoster, MAP_SIZES, MATCH_FORMAT_LABELS, renderDeployment, SKIRMISH_STORAGE_KEY, type SkirmishLaunchConfig } from './lobby-roster.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import './skirmish-lobby.css';

const RECOMMENDED_SIZE: Record<MatchFormat, number> = {
  '1v1': 64, '2v2': 80, '3v3': 128, '4v4': 160, ffa4: 80, ffa6: 128, ffa8: 160,
};

const mapTags: Record<MapTemplateDef['biome'], string> = {
  temperate: '草原驿道', forest: '林间隘口', golden_highland: '高地争金', riverlands: '浅滩渡河',
  alpine: '山口控矿', desert: '沙海商路', archipelago: '海战登陆', mineral_crater: '富矿争夺',
  east_asia_jiangnan: '水乡运河', japanese_sakura: '樱林参道', european_valley: '河谷城堡',
  desert_oasis: '绿洲驼道', nordic_fjord: '冰海两栖',
};
const cultureBiomes = new Set<MapTemplateDef['biome']>([
  'east_asia_jiangnan', 'japanese_sakura', 'european_valley', 'desert_oasis', 'nordic_fjord',
]);
function mapGroup(map: MapTemplateDef): string {
  if (cultureBiomes.has(map.biome)) return '文明风貌';
  if (map.biome === 'archipelago' || map.biome === 'mineral_crater' || map.id === 'black_forest_maze') return '极端地形';
  return '经典战场';
}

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

export function renderCivRules(list: HTMLElement, civ: CivilizationDef, registry: ContentRegistry, passiveList = list): void {
  const add = (targetList: HTMLElement, label: string, className: string) => {
    const chip = document.createElement('li');
    chip.className = className;
    chip.textContent = label;
    targetList.append(chip);
  };
  for (const hook of civ.hooks) {
    for (const label of summarizeHook(hook, registry)) add(list, label, 'civ-signature-rule');
  }
  for (const mod of civ.modifiers) {
    const economic = /^(cost\.|gatherer\.|resourceNode\.|populationProvided$)/.test(mod.stat);
    add(passiveList, summarizeModifier(mod, registry), economic ? 'civ-passive civ-economic' : 'civ-passive');
  }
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
    this.config = { ...current, seats: current.seats.map(seat => ({ ...seat })) };
    this.render();
    if (!this.root.open) this.root.showModal();
  }

  hide(): void {
    this.root.close();
  }

  private render(): void {
    const civs = Array.from(this.registry.civilizations.values());
    const maps = Array.from(this.registry.mapTemplates.values());
    const map = this.registry.mapTemplates.get(this.config.templateId);
    const groups = ['经典战场', '极端地形', '文明风貌'].filter(group => maps.some(m => mapGroup(m) === group));
    const currentGroup = map ? mapGroup(map) : groups[0];
    const cards = civs.map((c) => `
      <button type="button" class="lobby-civ-card" data-civ="${c.id}" aria-pressed="${this.config.playerCivId === c.id}">
        <span class="lobby-plate">${campaignPortrait(c.id)}</span>
        <span class="lobby-caption">
          <strong>${c.displayName}</strong><small>${specialty(c.id)}</small>
        </span>
      </button>`).join('');
    this.root.innerHTML = `
      <section class="campaign-book lobby-dialog">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('lobby')}</span><h2 id="lobby-title">遭遇战大厅</h2></div>
          <button class="campaign-close" id="lobby-close" aria-label="关闭遭遇战大厅" title="关闭 · Esc">${hudIcon('close')}</button>
        </header>
        <div class="lobby-body">
          <section class="lobby-atlas" aria-labelledby="lobby-civ-heading" tabindex="0">
            <div class="campaign-section"><h3 id="lobby-civ-heading">选择文明</h3><label class="lobby-random-civs"><input type="checkbox" id="lobby-random-civs"> 全随机八国</label></div>
            <div class="lobby-civ-grid" aria-label="我方文明">${cards}</div>
            <div class="lobby-dossier" id="lobby-dossier"></div>
          </section>
          <section class="lobby-orders" aria-labelledby="lobby-orders-heading">
            <div class="lobby-order-fields" tabindex="0" role="region" aria-labelledby="lobby-orders-heading">
              <div class="campaign-section"><h3 id="lobby-orders-heading">出征部署</h3>${hudIcon('compass')}</div>
              <div class="lobby-row-inline">
                <label class="lobby-field">对战规模
                  <select id="lobby-format-select">
                    ${Object.entries(MATCH_FORMAT_LABELS).map(([id, label]) => `<option value="${id}">${label}</option>`).join('')}
                  </select>
                </label>
                <label class="lobby-field">胜利规则
                  <select id="lobby-victory-select">
                    <option value="standard">标准（奇观/圣物）</option><option value="conquest">纯征服</option><option value="regicide">弑君模式</option>
                  </select>
                </label>
              </div>
              ${renderClassicMatchRules()}
              ${renderDeployment()}
              <fieldset class="lobby-field" aria-describedby="lobby-map-note"><legend>战场地图</legend>
                <div class="lobby-map-filters" role="group" aria-label="地图分类">
                  ${groups.map(group => `<button type="button" data-map-group="${group}" aria-pressed="${group === currentGroup}">${group}</button>`).join('')}
                </div>
                ${groups.map(group => `<div class="lobby-map-list" data-map-list="${group}" ${group === currentGroup ? '' : 'hidden'}>
                  ${maps.filter(m => mapGroup(m) === group).map(m => `<button class="lobby-map-btn" data-map="${m.id}" aria-pressed="${this.config.templateId === m.id}" title="${m.description}"><span>${m.displayName}</span><small>${mapTags[m.biome]}</small></button>`).join('')}
                </div>`).join('')}
                <p class="lobby-help" id="lobby-map-note">${map?.description ?? ''}</p>
              </fieldset>
              <div class="lobby-row-inline">
                <label class="lobby-field">地图尺寸
                  <select id="lobby-size-select">${Array.from(MAP_SIZES, ([size, name]) =>
                    `<option value="${size}">${name} · ${size} × ${size}</option>`).join('')}</select>
                </label>
                <div class="lobby-field"><label for="lobby-seed-input">地图种子</label><div class="lobby-seed">
                  <input id="lobby-seed-input" type="number" step="1" min="${Number.MIN_SAFE_INTEGER}" max="${Number.MAX_SAFE_INTEGER}" required value="${this.config.seed}"/>
                  <button id="lobby-rand-seed" aria-label="随机地图种子" title="随机地图种子">${hudIcon('dice')}</button>
                </div></div>
              </div>
              <p class="lobby-help" id="lobby-size-note" role="status" hidden></p>
            </div>
            <footer class="lobby-launch">
              <p class="lobby-help" id="lobby-roster-error" role="status" hidden>请至少安排两个不同队伍。</p>
              <button type="button" id="lobby-launch-btn" class="lobby-launch-btn">${hudIcon('lobby')}<span>开始遭遇战</span></button>
            </footer>
          </section>
        </div>
      </section>`;

    const updateDossier = () => {
      if (this.config.playerCivId === 'random') {
        this.root.querySelector<HTMLElement>('#lobby-dossier')!.innerHTML = `
          <div class="lobby-dossier-text lobby-random-dossier"><h3>随机文明</h3>
          <p>按地图种子抽取我方文明。点选上方肖像可指定文明。</p></div>`;
        return;
      }
      const civ = this.registry.getCivilization(this.config.playerCivId);
      const signatures = (ids: string[]) => ids.map(id => {
        const def = this.registry.getEntity(id);
        const age = this.registry.getAge(def.age).displayName;
        const replaces = Object.entries(civ.replacesEntities).find(([, replacement]) => replacement === id)?.[0];
        const role = replaces ? `替换${this.registry.getEntity(replaces).displayName}`
          : def.tags.includes('ship') ? '海上旗舰' : id === civ.uniqueUnitId ? '城堡精锐' : '专属兵种';
        const detail = def.kind === 'building'
          ? def.buildingAura && summarizeBuildingAura(def.buildingAura, this.registry)
          : role;
        return `<div class="lobby-signature" data-entity="${id}" title="${[def.displayName, age, detail].filter(Boolean).join(' · ')}">
          <b>${def.displayName}</b><small>${age}${def.kind === 'unit' ? ' · ' + role : ''}</small></div>`;
      }).join('');
      const buildings = uniqueBuildingsOf(civ);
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
          ${buildings.length ? `<dt>专属建筑</dt><dd>${signatures(buildings)}</dd>` : ''}
          <dt>专属兵种</dt><dd>${signatures(uniqueUnitsOf(civ))}</dd>
        </dl>
        <section class="lobby-traits" aria-label="文明特性">
          <ul class="civ-rule-list lobby-core-rules" aria-label="专属特性"></ul>
          <ul class="civ-rule-list lobby-passives" aria-label="常规加成"></ul>
        </section>`;
      const coreRules = this.root.querySelector<HTMLUListElement>('.lobby-core-rules')!;
      const passiveRules = this.root.querySelector<HTMLUListElement>('.lobby-passives')!;
      renderCivRules(coreRules, civ, this.registry, passiveRules);
      this.root.querySelector('#lobby-inspect-tt')!.addEventListener('click', () => this.onOpenTechTree(civ.id));
    };
    bindClassicMatchRules(this.root, this.config);
    const roster = new LobbyRoster(this.root, this.registry, this.config, () => {
      this.markSelection('[data-civ]', this.root.querySelector(`[data-civ="${this.config.playerCivId}"]`));
      updateDossier();
    });
    this.root.querySelector('#lobby-close')!.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('[data-civ]').forEach((card) => {
      card.addEventListener('click', () => roster.setPlayerCiv(card.dataset.civ!));
    });
    const lastInGroup = new Map<string, HTMLButtonElement>();
    this.root.querySelectorAll<HTMLButtonElement>('[data-map]').forEach((button) => {
      if (button.getAttribute('aria-pressed') === 'true' && currentGroup) lastInGroup.set(currentGroup, button);
      button.addEventListener('click', () => {
        const template = this.registry.mapTemplates.get(button.dataset.map!)!;
        this.config.templateId = template.id;
        lastInGroup.set(mapGroup(template), button);
        this.markSelection('[data-map]', button);
        this.root.querySelector('#lobby-map-note')!.textContent = template.description;
      });
    });
    this.root.querySelectorAll<HTMLButtonElement>('[data-map-group]').forEach(button => {
      button.addEventListener('click', () => {
        const group = button.dataset.mapGroup!;
        this.markSelection('[data-map-group]', button);
        for (const list of this.root.querySelectorAll<HTMLElement>('[data-map-list]')) {
          list.hidden = list.dataset.mapList !== group;
          if (!list.hidden) (lastInGroup.get(group) ?? list.querySelector<HTMLButtonElement>('[data-map]')!).click();
        }
      });
    });
    const format = this.root.querySelector<HTMLSelectElement>('#lobby-format-select')!;
    format.value = this.config.matchFormat;
    const victory = this.root.querySelector<HTMLSelectElement>('#lobby-victory-select')!;
    victory.value = this.config.victoryMode;
    victory.addEventListener('change', () => { this.config.victoryMode = victory.value as VictoryMode; });
    const size = this.root.querySelector<HTMLSelectElement>('#lobby-size-select')!;
    const sizeNote = this.root.querySelector<HTMLElement>('#lobby-size-note')!;
    size.value = String(this.config.mapSize);
    format.addEventListener('change', () => {
      roster.setMatchFormat(format.value as MatchFormat);
      const recommendation = RECOMMENDED_SIZE[this.config.matchFormat];
      sizeNote.hidden = this.config.mapSize >= recommendation;
      if (!sizeNote.hidden) {
        this.config.mapSize = recommendation;
        size.value = String(recommendation);
        sizeNote.textContent = `已按对战规模调整至 ${recommendation} × ${recommendation}。`;
      }
    });
    size.addEventListener('change', () => {
      this.config.mapSize = Number(size.value);
      sizeNote.hidden = true;
    });
    const seed = this.root.querySelector<HTMLInputElement>('#lobby-seed-input')!;
    seed.addEventListener('input', () => {
      if (Number.isSafeInteger(seed.valueAsNumber)) this.config.seed = seed.valueAsNumber;
    });
    this.root.querySelector('#lobby-rand-seed')!.addEventListener('click', () => {
      this.config.seed = Math.floor(100000 + Math.random() * 899999);
      seed.value = String(this.config.seed);
    });
    this.root.querySelector('#lobby-launch-btn')!.addEventListener('click', () => {
      if (!seed.reportValidity()) return;
      try { localStorage.setItem(SKIRMISH_STORAGE_KEY, JSON.stringify(this.config)); } catch { /* Storage can be disabled. */ }
      this.hide();
      this.onLaunch({ ...this.config });
    });
  }

  private markSelection(selector: string, selected: Element | null): void {
    for (const item of this.root.querySelectorAll(selector)) {
      item.setAttribute('aria-pressed', String(item === selected));
    }
  }
}
