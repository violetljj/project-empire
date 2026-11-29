import { AGE_ORDER, SIM_TPS, type CivilizationDef, type EffectHook, type MapTemplateDef, type VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { assets } from '../app/game-state.js';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import type { MatchFormat } from '../worker/roster-builder.js';
import { campaignDialog, campaignPortrait, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { bindClassicMatchRules, renderClassicMatchRules } from './classic-match-rules.js';
import {
  applyLobbyMode, applyLobbyPreset, LobbyRoster, LOBBY_MODES, LOBBY_PRESETS, MAP_SIZES, MATCH_FORMAT_LABELS, MIDGAME_TICKS,
  renderDeployment, renderPlacementRules, SKIRMISH_STORAGE_KEY, type LobbyMode, type LobbyPresetId, type SkirmishLaunchConfig,
} from './lobby-roster.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import type { MapPreview } from './map-preview.js';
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
    this.scrollObserver?.disconnect();
    this.previewGen++;
    this.preview?.dispose();
    this.preview = undefined;
    this.root.close();
  }

  private preview?: MapPreview;
  private previewGen = 0;
  private scrollObserver?: IntersectionObserver;

  private refreshPreview(): void {
    const template = this.registry.mapTemplates.get(this.config.templateId);
    if (!template || !this.preview) return;
    this.preview.request({ templateId: template.id, biome: template.biome, seed: this.config.seed,
      size: this.config.mapSize, playerCount: this.config.seats.length });
  }

  private render(): void {
    const mode = this.config.lobbyMode;
    const sandbox = mode === 'sandbox';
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
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('lobby')}</span><h2 id="lobby-title">遭遇战</h2></div>
          <button class="campaign-close" id="lobby-close" aria-label="关闭遭遇战设置" data-tip-title="关闭" data-tip-key="Esc">${hudIcon('close')}</button>
        </header>
        <div class="lobby-modes" role="group" aria-label="对局模式">
          ${Object.entries(LOBBY_MODES).map(([id, entry]) =>
            `<button type="button" data-lobby-mode="${id}" aria-pressed="${id === mode}">
              ${hudIcon(id === 'classic' ? 'shield' : 'diplomacy')}<strong>${entry.label}</strong><small>${entry.cue}</small>
            </button>`).join('')}
        </div>
        <div class="lobby-body">
          <section class="lobby-atlas" aria-labelledby="lobby-civ-heading" tabindex="0">
            <div class="campaign-section"><h3 id="lobby-civ-heading">选择你的文明</h3><label class="lobby-random-civs"><input type="checkbox" id="lobby-random-civs"> 全员随机文明</label></div>
            <div class="lobby-civ-grid" aria-label="我方文明">${cards}</div>
            <div class="lobby-dossier" id="lobby-dossier"></div>
          </section>
          <section class="lobby-orders" aria-labelledby="lobby-orders-heading">
            <div class="lobby-scroll-shell">
            <div class="lobby-scroll lobby-order-fields" tabindex="0" role="region" aria-labelledby="lobby-orders-heading">
              <h3 id="lobby-orders-heading" class="lobby-visually-hidden">对局设置</h3>
              <fieldset class="lobby-field"><legend>${sandbox ? '沙盘剧本' : '竞技预设'}</legend>
                <div class="lobby-presets${sandbox ? ' lobby-sandbox-presets' : ''}">${LOBBY_MODES[mode].presets.map(id =>
                  `<button type="button" class="lobby-opt-btn" data-lobby-preset="${id}">
                    ${LOBBY_PRESETS[id].label}<small>${LOBBY_PRESETS[id].cue}</small></button>`).join('')}</div>
              </fieldset>
              <div class="lobby-row-inline">
                <label class="lobby-field">对战规模
                  <select id="lobby-format-select">
                    ${Object.entries(MATCH_FORMAT_LABELS).map(([id, label]) => `<option value="${id}">${label}</option>`).join('')}
                  </select>
                </label>
                <label class="lobby-field">胜利条件
                  <select id="lobby-victory-select">
                    <option value="standard">标准（奇观 / 圣物）</option><option value="conquest">征服</option><option value="regicide">弑君</option>
                  </select>
                </label>
              </div>
              ${sandbox ? renderPlacementRules() : ''}
              <h4 class="lobby-step">战场地图</h4>
              <fieldset class="lobby-field lobby-map-field" aria-describedby="lobby-map-note"><legend class="lobby-visually-hidden">战场地图</legend>
                <div class="lobby-map-card" data-biome="${map?.biome ?? 'temperate'}">
                  <div class="lobby-map-text">
                    <small id="lobby-map-tag">${map ? mapTags[map.biome] : ''}</small>
                    <strong id="lobby-map-name">${map?.displayName ?? ''}</strong>
                    <p id="lobby-map-note">${map?.description ?? ''}</p>
                  </div>
                  <canvas id="lobby-map-preview" class="lobby-map-preview" width="128" height="128" aria-label="按当前种子生成的地图预览"></canvas>
                </div>
                <div class="lobby-map-filters" role="group" aria-label="地图分类">
                  ${groups.map(group => `<button type="button" data-map-group="${group}" aria-pressed="${group === currentGroup}">${group}</button>`).join('')}
                </div>
                ${groups.map(group => `<div class="lobby-map-list" data-map-list="${group}" ${group === currentGroup ? '' : 'hidden'}>
                  ${maps.filter(m => mapGroup(m) === group).map(m => `<button class="lobby-map-btn" data-map="${m.id}" aria-pressed="${this.config.templateId === m.id}" data-tip-title="${m.displayName}" data-tip-meta="${mapTags[m.biome]} · 推荐 ${m.defaultSizeTiles}×${m.defaultSizeTiles}" data-tip="${m.description}">${m.displayName}</button>`).join('')}
                </div>`).join('')}
              </fieldset>
              <div class="lobby-row-inline">
                <label class="lobby-field">地图尺寸
                  <select id="lobby-size-select">${Array.from(MAP_SIZES, ([size, name]) =>
                    `<option value="${size}">${name} · ${size} × ${size}</option>`).join('')}</select>
                </label>
                <div class="lobby-field"><label for="lobby-seed-input">地图种子</label><div class="lobby-seed">
                  <input id="lobby-seed-input" type="number" step="1" min="${Number.MIN_SAFE_INTEGER}" max="${Number.MAX_SAFE_INTEGER}" required value="${this.config.seed}"/>
                  <button id="lobby-rand-seed" aria-label="随机地图种子" data-tip-title="随机地图种子" data-tip="生成新的地形与资源分布">${hudIcon('dice')}</button>
                </div></div>
              </div>
              <p class="lobby-help" id="lobby-size-note" role="status" hidden></p>
              <h4 class="lobby-step">参战各方</h4>
              ${renderDeployment()}
              <details class="lobby-advanced">
                <summary><span>进阶规则</span><small>起始时代 · 资源 · 迷雾 · 停战 · 四季</small></summary>
                ${renderClassicMatchRules()}
                ${sandbox ? `<fieldset class="lobby-field lobby-director-rules"><legend class="lobby-visually-hidden">开局方式</legend>
                  <label class="lobby-toggle"><input type="checkbox" id="lobby-observer-start"> 开局入席观战</label>
                  <label class="lobby-toggle"><input type="checkbox" id="lobby-fast-forward"> 快进 4 分钟</label>
                  <label class="lobby-toggle"><input type="checkbox" id="lobby-auto-shelter"> 村民自动避难</label>
                </fieldset>` : renderPlacementRules()}
              </details>
              <div class="lobby-scroll-end" aria-hidden="true"></div>
            </div>
            <div class="lobby-scroll-hint" aria-hidden="true">向下展开进阶规则与席位 <span>↓</span></div>
            </div>
            <footer class="lobby-launch">
              <p class="lobby-help" id="lobby-roster-error" role="status" hidden>请至少安排两支不同的队伍。</p>
              <button type="button" id="lobby-launch-btn" class="lobby-launch-btn">${hudIcon('lobbyBar')}<span data-launch-label>开始对局</span></button>
            </footer>
          </section>
        </div>
      </section>`;

    // Keep match-wide difficulty above the variable-height roster, including 8-seat games.
    const seatsField = this.root.querySelector('#lobby-seats')!.closest('fieldset')!;
    seatsField.before(this.root.querySelector('[data-diff]')!.closest('fieldset')!);
    const scroll = this.root.querySelector<HTMLElement>('.lobby-scroll')!;
    const shell = scroll.parentElement!;
    this.scrollObserver?.disconnect();
    this.scrollObserver = new IntersectionObserver(([end]) => {
      if (end) shell.dataset.canScroll = String(!end.isIntersecting);
    }, { root: scroll });
    this.scrollObserver.observe(scroll.querySelector('.lobby-scroll-end')!);

    const updateDossier = () => {
      if (this.config.playerCivId === 'random') {
        this.root.querySelector<HTMLElement>('#lobby-dossier')!.innerHTML = `
          <div class="lobby-dossier-text lobby-random-dossier"><h3>随机文明</h3>
          <p>开局时按地图种子抽取我方文明。点选上方肖像即可指定文明。</p></div>`;
        return;
      }
      const civ = this.registry.getCivilization(this.config.playerCivId);
      const signatures = (ids: string[]) => ids.map(id => {
        const def = this.registry.getEntity(id);
        const age = this.registry.getAge(def.age).displayName;
        const replaces = Object.entries(civ.replacesEntities).find(([, replacement]) => replacement === id)?.[0];
        const role = replaces ? `替换${this.registry.getEntity(replaces).displayName}`
          : def.tags.includes('ship') ? '海上旗舰' : id === civ.uniqueUnitId ? '城堡精锐' : def.kind === 'building' ? '专属建筑' : '专属兵种';
        const costParts = ([['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']] as const)
          .filter(([k]) => (def.cost?.[k] ?? 0) > 0).map(([k, l]) => `${def.cost![k]}${l}`);
        const meta = [age, role, costParts.join(' ') || ''].filter(Boolean).join(' · ');
        const lines: string[] = [];
        if (def.kind === 'building') {
          const aura = def.buildingAura && summarizeBuildingAura(def.buildingAura, this.registry);
          if (def.health) lines.push(`生命 ${def.health.maxHp} · 占地 ${def.footprint.tilesX ?? 2}×${def.footprint.tilesY ?? 2}`);
          if (aura) lines.push(aura);
        } else {
          const w = def.combat?.weapons[0];
          const range = w && w.maxRangeMilli > 1500 ? ` · 射程 ${(w.maxRangeMilli / 1000).toFixed(0)} 格` : '';
          if (def.health) lines.push(`生命 ${def.health.maxHp} · 护甲 ${def.health.armorByClass.melee ?? 0}/${def.health.armorByClass.pierce ?? 0}${range}`);
          if (w) {
            const baseAtk = (w.damageByClass.melee ?? 0) + (w.damageByClass.pierce ?? 0) + (w.damageByClass.fire ?? 0) + (w.damageByClass.siege ?? 0);
            lines.push(`基础攻击 ${baseAtk || Object.values(w.damageByClass)[0] || 0}`);
          }
        }
        const tipBody = lines.join('\n') || role;
        return `<div class="lobby-signature" tabindex="0" data-entity="${id}" data-tip-title="${def.displayName}" data-tip-meta="${meta}" data-tip="${tipBody}">
          <span class="lobby-sig-icon" aria-hidden="true">${hudIcon(def.kind === 'building' ? 'techFortification' : 'shield')}</span>
          <b class="lobby-sig-copy">${def.displayName}</b></div>`;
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
        <button class="campaign-leaf" id="lobby-inspect-tt" data-tip-title="查看科技树" data-tip="${bans.length ? '禁用路线：' + bans.join('、') : '浏览该文明完整科技与兵种路线'}">${hudIcon('techTree')}<span>科技树</span></button>
        <section class="lobby-traits" aria-label="文明特性">
          <ul class="civ-rule-list lobby-core-rules" aria-label="专属特性"></ul>
          <details class="lobby-passives-fold">
            <summary>专属兵种、建筑与文明加成</summary>
            <dl class="lobby-signatures">
              ${buildings.length ? `<dt>专属建筑</dt><dd>${signatures(buildings)}</dd>` : ''}
              <dt>专属兵种</dt><dd>${signatures(uniqueUnitsOf(civ))}</dd>
            </dl>
            <ul class="civ-rule-list lobby-passives" aria-label="其余文明特性与加成"></ul>
          </details>
        </section>`;
      const coreRules = this.root.querySelector<HTMLUListElement>('.lobby-core-rules')!;
      for (const chip of this.root.querySelectorAll<HTMLElement>('.lobby-signature[data-entity]')) {
        const def = this.registry.getEntity(chip.dataset.entity!);
        const url = assets.getIconUrl(def.id, civ.archStyle, def.age);
        if (!url) continue;
        const fallback = chip.querySelector<HTMLElement>('.lobby-sig-icon')!;
        const icon = new Image();
        icon.className = fallback.className;
        icon.alt = '';
        icon.addEventListener('error', () => icon.replaceWith(fallback), { once: true });
        fallback.replaceWith(icon);
        icon.src = url;
      }
      const passiveRules = this.root.querySelector<HTMLUListElement>('.lobby-passives')!;
      renderCivRules(coreRules, civ, this.registry, passiveRules);
      passiveRules.prepend(...Array.from(coreRules.children).slice(1));
      this.root.querySelector('#lobby-inspect-tt')!.addEventListener('click', () => this.onOpenTechTree(civ.id));
    };
    const treaty = this.root.querySelector<HTMLSelectElement>('[data-classic-rule="treatyMinutes"]')!;
    if (sandbox) treaty.add(new Option('8 分钟', '8'), treaty.querySelector<HTMLOptionElement>('option[value="10"]'));
    bindClassicMatchRules(this.root, this.config);
    if (sandbox) {
      // The shared classic-rule binder normalizes its own treaty choices on every edit.
      // Keep the sandbox's eight-minute choice when another advanced field changes.
      treaty.closest('fieldset')!.addEventListener('change', () => { this.config.treatyMinutes = Number(treaty.value); });
      const shelter = this.root.querySelector<HTMLInputElement>('#lobby-auto-shelter')!;
      shelter.checked = this.config.autoShelterStart === true;
      shelter.addEventListener('change', () => { this.config.autoShelterStart = shelter.checked; });
    }
    const fastForward = this.root.querySelector<HTMLInputElement>('#lobby-fast-forward');
    if (fastForward) {
      fastForward.checked = !!this.config.fastForwardTicks;
      fastForward.addEventListener('change', () => { this.config.fastForwardTicks = fastForward.checked ? MIDGAME_TICKS : 0; });
    }
    for (const button of this.root.querySelectorAll<HTMLButtonElement>('[data-lobby-mode], [data-lobby-preset]')) {
      button.addEventListener('click', () => {
        const chosenMode = button.dataset.lobbyMode as LobbyMode | undefined;
        const preset = button.dataset.lobbyPreset as LobbyPresetId;
        if (chosenMode === mode) return;
        this.config = chosenMode ? applyLobbyMode(this.config, chosenMode) : applyLobbyPreset(this.config, preset);
        this.render();
        const selector = chosenMode ? `[data-lobby-mode="${chosenMode}"]` : `[data-lobby-preset="${preset}"]`;
        this.root.querySelector<HTMLButtonElement>(selector)!.focus({ preventScroll: true });
      });
    }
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
        this.root.querySelector('#lobby-map-name')!.textContent = template.displayName;
        this.root.querySelector('#lobby-map-tag')!.textContent = mapTags[template.biome];
        this.root.querySelector<HTMLElement>('.lobby-map-card')!.dataset.biome = template.biome;
        this.refreshPreview();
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
      this.refreshPreview();
    });
    size.addEventListener('change', () => {
      this.config.mapSize = Number(size.value);
      sizeNote.hidden = true;
      this.refreshPreview();
    });
    const seed = this.root.querySelector<HTMLInputElement>('#lobby-seed-input')!;
    seed.addEventListener('input', () => {
      if (!Number.isSafeInteger(seed.valueAsNumber)) return;
      this.config.seed = seed.valueAsNumber;
      this.refreshPreview();
    });
    this.root.querySelector('#lobby-rand-seed')!.addEventListener('click', () => {
      this.config.seed = Math.floor(100000 + Math.random() * 899999);
      seed.value = String(this.config.seed);
      this.refreshPreview();
    });
    const gen = ++this.previewGen;
    this.preview?.dispose();
    this.preview = undefined;
    const canvas = this.root.querySelector<HTMLCanvasElement>('#lobby-map-preview')!;
    void import('./map-preview.js').then(({ MapPreview }) => {
      if (gen !== this.previewGen || !this.root.open) return;
      this.preview = new MapPreview(canvas);
      this.refreshPreview();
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
