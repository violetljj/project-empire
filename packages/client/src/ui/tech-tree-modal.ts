import { AGE_ORDER, type AgeId, type ArchStyleId, type ArmorClass, type CivilizationDef, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { campaignDialog, campaignPortrait, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon, techIconKey } from './svg-icons.js';
import { bindProductionIconFallback, productionIconMarkup, resolveProductionIcon } from './production-icon.js';
import { renderCivRules } from './skirmish-lobby.js';
import { exclusiveChoices, exclusiveLock } from './exclusive-research.js';
import './tech-tree.css';

const filters = { all: '全部', building: '建筑', unit: '兵种', tech: '科技', unique: '专属' } as const;
type Filter = keyof typeof filters;

interface MatrixRow {
  label: string;
  items: Array<{ kind: 'entity' | 'tech'; id: string; age?: AgeId }>;
}

interface TrainingSite {
  id: string;
  name: string;
  age: AgeId;
}

const AGE_ROMAN: Record<AgeId, string> = {
  dark: 'I',
  feudal: 'II',
  castle: 'III',
  imperial: 'IV',
};

const ARCHITECTURE: Record<ArchStyleId, string> = {
  generic: '传统城镇', west_europe: '西欧城镇', steppe_nomad: '草原毡帐', east_asia: '东方重檐',
  desert_oasis: '沙漠绿洲', nordic_viking: '北境木构', byzantine_med: '拜占庭穹顶', meso_sun: '丛林神庙',
  ironforge_guild: '钢铁工坊',
};

const DAMAGE_CLASS: Record<ArmorClass, string> = {
  melee: '近战', pierce: '穿刺', siege: '攻城', fire: '火焰', infantry: '步兵', archer: '弓兵',
  cavalry: '骑兵', camel: '骆驼', building: '建筑', stone_defense: '石制工事', wall: '城墙',
  monk: '僧侣', villager: '村民', ship: '舰船', hero: '英雄',
};

const resourceLabels = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']] as const;

function costMarkup(cost: EntityDef['cost']): string {
  const parts = resourceLabels.flatMap(([key, label]) => cost && cost[key] > 0
    ? [`<span class="tt-price" data-resource="${key}">${cost[key]} ${label}</span>`] : []);
  return parts.join(' ') || '免费';
}

function plainCost(cost: EntityDef['cost']): string {
  const parts = resourceLabels.flatMap(([key, label]) => cost && cost[key] > 0 ? [`${cost[key]}${label}`] : []);
  return parts.join(' ') || '免费';
}

function escapeAttr(text: string): string {
  return text.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

function researchesAt(tech: TechDef, building: EntityDef, civ: CivilizationDef): boolean {
  return tech.researchedAtIds.includes(building.id) || !!building.production?.researchableIds.includes(tech.id) ||
    (building.tags.includes('castle') && civ.uniqueTechIds.includes(tech.id));
}

export class TechTreeModal {
  private readonly root: HTMLDialogElement;
  private viewingCivId = 'aegis_kingdom';
  private activeCivId = 'aegis_kingdom';
  private activeAge: AgeId = 'dark';
  private researchedIds: readonly string[] = [];
  private queuedResearch = new Map<string, string>();
  private choices = new Map<string, TechDef>();
  private livePlayerId?: number;
  private researchKey = '';
  private filter: Filter = 'all';
  private query = '';
  private refreshInspector?: () => void;

  constructor(
    private readonly registry: ContentRegistry,
    private readonly assets: AssetManager,
  ) {
    this.root = campaignDialog('tech-tree-modal', 'tt-title', () => this.hide());
    bindProductionIconFallback(this.root);
    this.root.addEventListener('keydown', (event) => {
      if (event.code === 'KeyT' && !(event.target instanceof HTMLInputElement) && !event.isComposing) {
        event.preventDefault();
        event.stopPropagation();
        this.hide();
      }
    });
  }

  isOpen(): boolean {
    return this.root.open;
  }

  hide(): void {
    this.root.close();
  }

  toggle(player: PlayerHudState, entities: readonly EntityRenderState[]): void {
    if (this.root.open) this.hide();
    else {
      this.livePlayerId = player.playerId;
      this.activeCivId = player.civId;
      this.readResearch(player, entities);
      this.openCodex(player.civId);
    }
  }

  private readResearch(player: PlayerHudState, entities: readonly EntityRenderState[]): boolean {
    const choices = exclusiveChoices(this.registry, player, entities);
    const queued = new Map<string, string>();
    for (const entity of entities) {
      if (entity.ownerId !== player.playerId || entity.action === 'dead' || !entity.productionQueue) continue;
      entity.productionQueue.forEach((job, index) => {
        if (job.kind === 'tech') queued.set(job.id, index === 0 ? '研发中' : '已排队');
      });
    }
    const key = [player.age, ...player.researchedTechIds, '|', ...Array.from(choices.values(), tech => tech.id),
      '|', ...Array.from(queued, ([id, state]) => id + ':' + state)].join('/');
    if (key === this.researchKey) return false;
    this.researchKey = key;
    this.choices = choices;
    this.queuedResearch = queued;
    this.activeAge = player.age;
    this.researchedIds = player.researchedTechIds;
    return true;
  }

  sync(snapshot: RenderSnapshot): void {
    if (!this.root.open || this.livePlayerId === undefined) return;
    const player = snapshot.players.find(p => p.playerId === this.livePlayerId);
    if (player && this.readResearch(player, snapshot.entities) && this.viewingCivId === this.activeCivId) this.paintLiveState();
  }

  inspect(civId: string): void {
    this.activeCivId = '';
    this.livePlayerId = undefined;
    this.researchKey = '';
    this.researchedIds = [];
    this.queuedResearch.clear();
    this.choices.clear();
    this.openCodex(civId);
  }

  private openCodex(civId: string): void {
    this.viewingCivId = civId;
    this.filter = 'all';
    this.query = '';
    this.render();
    if (!this.root.open) this.root.showModal();
    this.root.querySelector('.tt-civ-tab[aria-pressed="true"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }

  private buildRowsForCiv(civ: CivilizationDef, ownEntities: ReadonlySet<string>, foreign: ReadonlySet<string>,
    sites: ReadonlyMap<string, TrainingSite[]>): MatrixRow[] {
    const branches: Array<[string, string[]]> = [
      ['城镇 · 商贸', ['town_center', 'house', 'market', 'guild_hall', 'treasury_vault']],
      ['封建 · 地标', ['landmark_feudal_eco', 'landmark_feudal_mil']],
      ['城堡 · 地标', ['landmark_castle_eco', 'landmark_castle_mil']],
      ['帝王 · 地标', ['landmark_imperial_eco', 'landmark_imperial_mil']],
      ['农业 · 林业', ['mill', 'farm', 'granary', 'lumber_camp']],
      ['矿业', ['mining_camp']],
      ['步兵 · 兵营', ['barracks', 'war_camp']],
      ['远程 · 靶场', ['archery_range']],
      ['骑兵 · 马厩', ['stable']],
      ['铁匠铺', ['blacksmith']],
      ['学术 · 信仰', ['university', 'monastery']],
      ['火药 · 攻城', ['arsenal', 'siege_workshop']],
      ['水师 · 船坞', ['dock', 'harbor_fort']],
      ['城墙 · 箭塔', ['field_stakes', 'outpost', 'palisade_wall', 'palisade_gate', 'watch_tower', 'stone_wall', 'stone_gate', 'keep_tower']],
      ['城堡 · 棱堡', ['castle', 'stone_bastion', 'wonder']],
    ];
    for (const id of uniqueBuildingsOf(civ)) branches.push([this.registry.getEntity(id).displayName, [id]]);
    const rows: MatrixRow[] = [{
      label: '文明 · 专属',
      items: [
        ...[...ownEntities].map(id => ({ kind: 'entity' as const, id })),
        ...civ.uniqueTechIds.map(id => ({ kind: 'tech' as const, id })),
      ],
    }];
    const coreBuildings = new Set<string>();
    for (const [label, ids] of [
      ['基础 · 建筑', ['town_center', 'house', 'farm']],
      ['经济 · 设施', ['mill', 'lumber_camp', 'mining_camp', 'market']],
      ['军事 · 设施', ['barracks', 'archery_range', 'stable', 'siege_workshop']],
    ] as const) {
      rows.push({ label, items: ids.map(id => ({ kind: 'entity', id })) });
      for (const id of ids) coreBuildings.add(id);
    }
    const rowsByHost = new Map<string, MatrixRow>();
    for (const [label, ids] of branches) {
      const buildings = ids.map(id => this.registry.entities.get(id)).filter((b): b is EntityDef => !!b && !foreign.has(b.id));
      const items: MatrixRow['items'] = buildings.filter(b => !coreBuildings.has(b.id)).map(b => ({ kind: 'entity', id: b.id }));
      for (const [id, origins] of sites) {
        const origin = origins.find(site => ids.includes(site.id));
        if (origin) items.push({ kind: 'entity', id, age: origin.age });
      }
      const row = { label, items };
      rows.push(row);
      for (const b of buildings) rowsByHost.set(b.id, row);
    }
    for (const tech of this.registry.techs.values()) {
      if (foreign.has(tech.id) || civ.uniqueTechIds.includes(tech.id)) continue;
      const hosts = tech.researchedAtIds.filter(id => rowsByHost.has(id));
      const host = hosts.find(id => !civ.disabledEntityIds.includes(id)) ?? hosts[0]
        ?? [...rowsByHost.keys()].find(id => this.registry.getEntity(id).production?.researchableIds.includes(tech.id));
      if (host) rowsByHost.get(host)!.items.push({ kind: 'tech', id: tech.id });
    }
    return rows;
  }

  private trainingSites(civ: CivilizationDef, foreign: ReadonlySet<string>): Map<string, TrainingSite[]> {
    const sites = new Map<string, TrainingSite[]>();
    for (const building of this.registry.entities.values()) {
      if (!building.production || foreign.has(building.id) || civ.disabledEntityIds.includes(building.id)) continue;
      const exclusive = building.tags.includes('unique_building');
      const units = new Set(building.production.trainableIds);
      if (building.tags.includes('castle')) units.add(civ.uniqueUnitId);
      for (const id of units) {
        if (foreign.has(id)) continue;
        const baseAge = AGE_ORDER.indexOf(this.registry.getEntity(id).age);
        const unitAge = exclusive ? Math.min(baseAge, AGE_ORDER.indexOf('castle')) : baseAge;
        const age = AGE_ORDER[Math.max(AGE_ORDER.indexOf(building.age), unitAge)]!;
        const entries = sites.get(id) ?? [];
        entries.push({ id: building.id, name: building.displayName, age });
        sites.set(id, entries);
      }
    }
    for (const entries of sites.values()) entries.sort((a, b) => AGE_ORDER.indexOf(a.age) - AGE_ORDER.indexOf(b.age));
    return sites;
  }

  private entitySummary(def: EntityDef): string {
    const hp = def.health ? `生命 ${def.health.maxHp}` : '';
    const armor = def.health
      ? `护甲 ${def.health.armorByClass.melee ?? 0}/${def.health.armorByClass.pierce ?? 0}`
      : '';
    const w = def.combat?.weapons[0];
    const atk = w
      ? `攻击 ${Object.entries(w.damageByClass)
          .map(([key, value]) => `${DAMAGE_CLASS[key as ArmorClass]} ${value}`)
          .join(' ')}`
      : '';
    const range = w && w.maxRangeMilli > 1500 ? `射程 ${(w.maxRangeMilli / 1000).toFixed(0)}格` : '';
    const regen = def.health?.regenPerMinute ? `自愈 +${def.health.regenPerMinute}/分` : '';
    const aura = def.buildingAura && summarizeBuildingAura(def.buildingAura, this.registry);
    const housing = def.populationProvided ? `人口上限 +${def.populationProvided}` : '';
    const capacity = def.garrison ? `可驻扎 ${def.garrison.capacity} 人` : '';
    const farm = def.resourceNode?.isFarm ? '生产食物' : '';
    return [aura, atk, range, regen, housing, farm, hp, armor, capacity].filter(Boolean).join(' · ');
  }

  private paintLiveState(): void {
    const own = this.viewingCivId === this.activeCivId;
    const age = AGE_ORDER.indexOf(this.activeAge);
    for (const cell of this.root.querySelectorAll<HTMLElement>('[data-age-index]')) {
      const index = Number(cell.dataset.ageIndex);
      const future = own && index > age;
      cell.classList.toggle('unlocked', own && !future);
      cell.classList.toggle('tt-future', future);
      const mark = cell.querySelector<HTMLElement>('.tt-age-mark');
      if (mark) {
        mark.hidden = !own;
        mark.textContent = future ? '' : '✦';
        mark.setAttribute('aria-label', future ? '尚待升代' : '时代已解锁');
      }
      for (const card of cell.querySelectorAll<HTMLButtonElement>('.tt-card')) {
        const tech = card.dataset.kind === 'tech' ? this.registry.getTech(card.dataset.id!) : undefined;
        const done = own && !!tech && this.researchedIds.includes(tech.id);
        const lock = own && tech ? exclusiveLock(tech, this.choices, this.researchedIds) : '';
        const queued = own && tech ? this.queuedResearch.get(tech.id) : undefined;
        const banned = card.classList.contains('node-banned');
        // The column header already carries the age lock; future cards only dim and keep it in the tooltip.
        const ageNeed = future ? `需${this.registry.getAge(AGE_ORDER[index]!).displayName}` : '';
        const missingPrerequisite = own && !future && tech?.requiresTechIds.some(id => !this.researchedIds.includes(id));
        const status = banned ? '本文明禁用' : lock ? '已互斥锁定' : done ? '已研发' : queued ?? (missingPrerequisite ? '需前置' : '');
        const badge = card.querySelector<HTMLElement>('.tt-card-state')!;
        const mark = status || (tech?.exclusiveGroup ? '专精' : '');
        badge.textContent = mark;
        badge.hidden = !mark;
        badge.classList.toggle('tt-locked', !banned && !!lock);
        card.classList.toggle('node-queued', !!queued && !done);
        card.classList.toggle('node-done', done);
        card.dataset.status = banned ? status : lock || status || ageNeed;
      }
    }
    this.refreshInspector?.();
  }

  private render(): void {
    this.refreshInspector = undefined;
    const civ = this.registry.getCivilization(this.viewingCivId);

    const civTabsHtml = Array.from(this.registry.civilizations.values())
      .map((c) => {
        return `<button class="tt-civ-tab" aria-pressed="${c.id === this.viewingCivId}" data-civ="${c.id}">
          ${getCivCrestSvg(c.id)}<span>${c.displayName}</span>${c.id === this.activeCivId ? '<small>我方</small>' : ''}
        </button>`;
      })
      .join('');

    const uniqueEntities = new Set([...uniqueBuildingsOf(civ), ...uniqueUnitsOf(civ)]);
    const foreign = new Set<string>();
    for (const other of this.registry.civilizations.values()) {
      for (const id of [...uniqueBuildingsOf(other), ...uniqueUnitsOf(other), ...other.uniqueTechIds]) {
        if (!uniqueEntities.has(id) && !civ.uniqueTechIds.includes(id)) foreign.add(id);
      }
    }
    const sites = this.trainingSites(civ, foreign);
    const uniqueTechs = civ.uniqueTechIds
      .map((id) => this.registry.techs.get(id))
      .filter((t): t is TechDef => Boolean(t));

    const disabledLabels = [
      ...civ.disabledEntityIds.filter(id => !foreign.has(id)).map((id) => this.registry.entities.get(id)?.displayName ?? id),
      ...civ.disabledTechIds.filter(id => !foreign.has(id)).map((id) => this.registry.techs.get(id)?.displayName ?? id),
    ];

    const rows = this.buildRowsForCiv(civ, uniqueEntities, foreign, sites);
    const matrixHtml = rows
      .map((row) => {
        const ageCells = AGE_ORDER.map((ageId, ageIdx) => {
          const nodesHtml = row.items
            .map((ref) => {
              if (ref.kind === 'entity') {
                const def = this.registry.entities.get(ref.id);
                if (!def) return '';
                const disabled = civ.disabledEntityIds.includes(def.id);
                const age = disabled ? def.age : ref.age ?? sites.get(def.id)?.[0]?.age ?? def.age;
                if (age !== ageId) return '';
                const isUnique = uniqueEntities.has(def.id);
                const icon = this.assets.getIconUrl(def.id, civ.archStyle, ageId);
                const cls = disabled
                  ? 'node-banned'
                  : isUnique
                    ? 'node-unique'
                    : def.kind === 'building'
                      ? 'node-bld'
                      : 'node-unit';
                return `
                  <button type="button" class="tt-card ${cls}" data-kind="entity" data-category="${def.kind}" data-search="${escapeAttr(def.displayName + ' ' + this.entitySummary(def))}" data-tip-title="${escapeAttr(def.displayName)}" data-id="${def.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${icon ? `<img class="tt-mini-icon" src="${icon}" alt="" />` : hudIcon(def.kind === 'building' ? 'home' : 'sword')}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${def.displayName}</span>
                      <span class="tt-card-marks">
                        <span class="tt-card-state" hidden></span>
                      </span>
                    </div>
                  </button>
                `;
              } else {
                const tech = this.registry.techs.get(ref.id);
                if (!tech || tech.age !== ageId) return '';
                const targets = Object.keys(tech.displayNameOverrides ?? {});
                const disabled = civ.disabledTechIds.includes(tech.id) ||
                  (targets.length > 0 && targets.every(id => civ.disabledEntityIds.includes(id)));
                const isUnique = civ.uniqueTechIds.includes(tech.id);
                const cardName = tech.exclusiveGroup ? tech.displayName.replace(/^专精\s*·\s*/, '') : tech.displayName;
                const domain = techIconKey(tech, this.registry.entities, isUnique);
                const icon = resolveProductionIcon({ kind: 'tech', id: tech.id }, civ.archStyle, ageId,
                  { registry: this.registry, assets: this.assets });
                const cls = disabled ? 'node-banned' : isUnique ? 'node-unique' : 'node-tech';
                return `
                  <button type="button" class="tt-card ${cls}" data-kind="tech" data-category="tech" data-search="${escapeAttr(tech.displayName + ' ' + tech.description)}" data-tip-title="${escapeAttr(tech.displayName)}" data-domain="${domain}" data-id="${tech.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${productionIconMarkup(icon, 'tt-mini-icon')}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${escapeAttr(cardName)}</span>
                      <span class="tt-card-marks">
                        <span class="tt-card-state" hidden></span>
                      </span>
                    </div>
                  </button>
                `;
              }
            })
            .filter(Boolean)
            .join('');

          return `<div class="tt-cell" data-age-index="${ageIdx}">${nodesHtml}<span class="tt-dash" hidden>—</span></div>`;
        }).join('');

        return `
          <div class="tt-matrix-row" data-unique-row="${row === rows[0]}">
            <div class="tt-row-label">${row.label.split(' · ').map((part) => `<span>${part}</span>`).join('')}</div>
            ${ageCells}
          </div>
        `;
      })
      .join('');

    const entityBadgeTip = (id: string) => {
      const def = this.registry.getEntity(id);
      const ageName = this.registry.getAge(def.age).displayName;
      const role = def.kind === 'building' ? '专属建筑' : def.tags.includes('ship') ? '海上旗舰'
        : def.id === civ.uniqueUnitId ? '城堡精锐' : '专属兵种';
      const meta = `${ageName} · ${role} · ${plainCost(def.cost)}`;
      const lines: string[] = [];
      if (def.kind === 'building') {
        const aura = def.buildingAura && summarizeBuildingAura(def.buildingAura, this.registry);
        const trained = def.production?.trainableIds
          .map(u => this.registry.entities.get(u)?.displayName).filter(Boolean).join('、');
        if (def.health) lines.push(`生命 ${def.health.maxHp} · 占地 ${def.footprint.tilesX ?? 2}×${def.footprint.tilesY ?? 2}`);
        if (aura) lines.push(aura);
        if (trained) lines.push(`可训练：${trained}`);
      } else {
        const w = def.combat?.weapons[0];
        const atk = w ? Object.entries(w.damageByClass).map(([k, v]) => `${DAMAGE_CLASS[k as ArmorClass]}${v}`).join(' / ') : '';
        const range = w && w.maxRangeMilli > 1500 ? ` · 射程 ${(w.maxRangeMilli / 1000).toFixed(0)} 格` : '';
        if (def.health) lines.push(`生命 ${def.health.maxHp} · 护甲 ${def.health.armorByClass.melee ?? 0}/${def.health.armorByClass.pierce ?? 0}`);
        if (atk) lines.push(`攻击 ${atk}${range}`);
      }
      return `<span class="tt-term-chip" tabindex="0" data-tip-title="${escapeAttr(def.displayName)}" data-tip-meta="${escapeAttr(meta)}" data-tip="${escapeAttr(lines.join('\n') || def.displayName)}">${def.displayName}</span>`;
    };
    const techBadgeTip = (t: TechDef) => {
      const ageName = this.registry.getAge(t.age).displayName;
      const meta = `${ageName} · 独特科技 · ${plainCost(t.cost)}`;
      return `<span class="tt-term-chip" tabindex="0" data-tip-title="${escapeAttr(t.displayName)}" data-tip-meta="${escapeAttr(meta)}" data-tip="${escapeAttr(t.description)}">${t.displayName}</span>`;
    };

    this.root.innerHTML = `
      <section class="campaign-book tt-dialog">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('codex')}</span><h2 id="tt-title">文明科技树</h2></div>
          <button id="tt-close-btn" class="campaign-close" aria-label="关闭科技树" data-tip-title="关闭科技树" data-tip-key="T / Esc">${hudIcon('close')}</button>
        </header>
        <div class="tt-folio">
          <nav class="tt-civ-strip" aria-label="切换文明">${civTabsHtml}</nav>
          <div class="tt-codex">
            <div class="tt-banner">
              <div class="tt-portrait">${campaignPortrait(civ.id)}</div>
              <div class="tt-biography">
                <div class="tt-name"><h3>${civ.displayName}</h3><i lang="en">${civ.englishName}</i></div>
                <p>${civ.tagline}</p>
                <div class="tt-distinction">
                  <strong class="tt-term-chip" tabindex="0" data-tip-title="${escapeAttr(specialty(civ.id))}" data-tip-meta="${escapeAttr(civ.displayName + ' · 核心定位')}" data-tip="${escapeAttr(civ.tagline)}">${specialty(civ.id)}</strong>
                </div>
              </div>
              <div class="tt-tradition" tabindex="0" data-tip-title="${escapeAttr(ARCHITECTURE[civ.archStyle])}" data-tip-meta="${escapeAttr(civ.displayName + ' · 建筑传统')}" data-tip="决定该文明各时代建筑群与地标奇观的造型风格">${hudIcon('home')}<small>建筑传统</small><b>${ARCHITECTURE[civ.archStyle]}</b></div>
            </div>
            <details class="tt-rules-fold">
              <summary>
                <span class="tt-rules-title">文明加成与禁用路线</span>
                <span class="tt-rules-meta"></span>
              </summary>
              <div class="tt-rules-panel">
                <div class="tt-distinction">${[...uniqueEntities].map(entityBadgeTip).join('')}${uniqueTechs.map(techBadgeTip).join('')}</div>
                <ul class="civ-rule-list" aria-label="文明规则"></ul>
                <p class="tt-disabled-note"><strong>禁用路线</strong><span>${disabledLabels.length > 0 ? disabledLabels.join('、') : '无'}</span></p>
              </div>
            </details>
            <div class="tt-tools">
              <div class="tt-filters" role="group" aria-label="条目类别">${Object.entries(filters).map(([key, label]) =>
                `<button type="button" data-filter="${key}" aria-pressed="${this.filter === key}">${label}</button>`).join('')}</div>
              <div class="tt-search"><input type="search" aria-label="搜索建筑、兵种或科技" placeholder="搜索建筑、兵种或科技…" value="${escapeAttr(this.query)}">
                <button type="button" class="tt-clear" aria-label="清空搜索" hidden>×</button></div>
            </div>
            <div class="tt-matrix-scroll" role="region" aria-label="四时代发展矩阵" tabindex="0">
              <div class="tt-matrix-head">
                <div class="tt-row-label">发展分支</div>
                ${AGE_ORDER.map((id, i) => `<div class="tt-age-head" data-age-index="${i}"><i>${AGE_ROMAN[id]}</i> ${this.registry.getAge(id).displayName}<span class="tt-age-mark" role="img" hidden></span></div>`).join('')}
              </div>
              <div class="tt-matrix-body">${matrixHtml}</div>
              <p class="tt-empty" role="status" hidden>没有匹配的条目。请更换关键词或类别。</p>
            </div>
          </div>
        </div>
        <details class="tt-inspector">
          <summary>${hudIcon('techTab')}<span id="tt-preview"></span><span class="tt-detail-toggle">详情</span></summary>
          <div id="tt-inspector"></div>
        </details>
      </section>
    `;

    this.paintLiveState();
    const ruleList = this.root.querySelector<HTMLElement>('.civ-rule-list')!;
    renderCivRules(ruleList, civ, this.registry);
    const sigCount = ruleList.querySelectorAll('.civ-signature-rule').length;
    const passiveCount = ruleList.querySelectorAll('.civ-passive').length;
    const metaParts = [
      sigCount ? `${sigCount} 项专属特性` : '',
      passiveCount ? `${passiveCount} 项常规加成` : '',
      disabledLabels.length ? `${disabledLabels.length} 项禁用路线` : '全路线开放',
    ].filter(Boolean);
    this.root.querySelector('.tt-rules-meta')!.textContent = metaParts.join(' · ');
    this.root.querySelector('#tt-close-btn')?.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('.tt-civ-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextCiv = btn.dataset.civ;
        if (nextCiv) {
          const scrollLeft = btn.parentElement!.scrollLeft;
          this.viewingCivId = nextCiv;
          this.render();
          const activeTab = this.root.querySelector<HTMLButtonElement>('.tt-civ-tab[aria-pressed="true"]')!;
          activeTab.parentElement!.scrollLeft = scrollLeft;
          activeTab.focus({ preventScroll: true });
        }
      });
    });

    const inspector = this.root.querySelector('#tt-inspector')!;
    const previewLine = this.root.querySelector('#tt-preview')!;
    const inspectorFold = this.root.querySelector<HTMLDetailsElement>('.tt-inspector')!;
    const foldControl = inspectorFold.querySelector('summary')!;
    foldControl.addEventListener('click', e => { if (inspectorFold.hasAttribute('data-empty')) e.preventDefault(); });
    const cards = Array.from(this.root.querySelectorAll<HTMLElement>('.tt-card'));
    const matrix = this.root.querySelector<HTMLElement>('.tt-matrix-scroll');
    // Hovering a technology traces its lineage: prerequisites glow green, what it unlocks glows gold.
    const trace = (focus?: HTMLElement) => {
      const tech = focus?.dataset.kind === 'tech' ? this.registry.techs.get(focus.dataset.id ?? '') : undefined;
      const before = new Set(tech?.requiresTechIds ?? []);
      const after = new Set(tech ? [...this.registry.techs.values()].filter(t => t.requiresTechIds.includes(tech.id)).map(t => t.id) : []);
      for (const other of cards) {
        const id = other.dataset.kind === 'tech' ? other.dataset.id ?? '' : '';
        other.classList.toggle('tt-before', before.has(id));
        other.classList.toggle('tt-after', after.has(id));
        other.classList.toggle('tt-focus', other === focus && (before.size + after.size) > 0);
      }
      matrix?.classList.toggle('tt-tracing', before.size + after.size > 0);
    };
    let selected: HTMLElement | undefined;
    let preview: HTMLElement | undefined;
    let paintedCard: HTMLElement | undefined;
    let paintedStatus = '';
    const show = (card?: HTMLElement) => {
      if (!card) {
        paintedCard = undefined;
        inspectorFold.open = false;
        inspectorFold.setAttribute('data-empty', '');
        foldControl.tabIndex = -1;
        previewLine.textContent = '选取条目查看造价与详情';
        inspector.textContent = '';
        return;
      }
      // Leaving the matrix to press the disclosure must keep its pressed text node mounted.
      const status = card.dataset.status ?? '';
      if (paintedCard === card && paintedStatus === status) return;
      paintedCard = card;
      paintedStatus = status;
      inspectorFold.removeAttribute('data-empty');
      foldControl.tabIndex = 0;
      const id = card.dataset.id!;
      const tech = card.dataset.kind === 'tech' ? this.registry.getTech(id) : undefined;
      const entity = tech ? undefined : this.registry.getEntity(id);
      const def = tech ?? entity!;
      const idx = Number(card.closest<HTMLElement>('.tt-cell')!.dataset.ageIndex);
      const era = this.registry.getAge(AGE_ORDER[idx]!).displayName;
      const unique = uniqueEntities.has(id) || civ.uniqueTechIds.includes(id);
      const conditions: string[] = [];
      if (tech) {
        const workshops = [...this.registry.entities.values()].filter(b => b.kind === 'building' && !foreign.has(b.id) &&
          !civ.disabledEntityIds.includes(b.id) && researchesAt(tech, b, civ));
        if (workshops.length) conditions.push('研究于 ' + workshops.map(b => b.displayName).join('、'));
        if (tech.requiresTechIds.length) conditions.push('前置 ' + tech.requiresTechIds.map(t => this.registry.getTech(t).displayName).join('、'));
        if (tech.exclusiveGroup) {
          const alternatives = [...this.registry.techs.values()].filter(t => t.id !== id && !foreign.has(t.id) && t.exclusiveGroup === tech.exclusiveGroup);
          if (alternatives.length) conditions.push('互斥 ' + alternatives.map(t => t.displayName).join('、'));
        }
      } else if (sites.has(id)) {
        conditions.push('训练于 ' + sites.get(id)!.map(site => site.name + '（' + this.registry.getAge(site.age).displayName + '）').join('、'));
      }
      if (status) conditions.unshift(status);
      const summary = tech?.description ?? this.entitySummary(entity!);
      const requirements = conditions.join(' · ');
      card.dataset.tipMeta = [era, plainCost(def.cost), status].filter(Boolean).join(' · ');
      card.dataset.tip = [summary, ...conditions.filter(line => line !== status)].filter(Boolean).join('\n');
      previewLine.innerHTML = `<strong>${escapeAttr(def.displayName)}</strong>
        <span class="tt-detail-cost" aria-label="花费">${costMarkup(def.cost)}</span>
        <span class="tt-detail-excerpt">${escapeAttr(summary)}</span>`;
      inspector.innerHTML = `<div class="tt-detail-meta">${era}${unique ? ' · 文明专属' : ''}${tech?.exclusiveGroup ? ' · 二选一专精' : ''}</div>
        <p>${escapeAttr(summary)}</p>${requirements ? `<p class="tt-detail-conditions">${escapeAttr(requirements)}</p>` : ''}`;
    };
    this.refreshInspector = () => show(preview ?? selected);
    for (const card of cards) {
      const inspect = () => { preview = card; trace(card); show(card); };
      card.addEventListener('mouseenter', inspect);
      const select = () => {
        selected?.classList.remove('tt-selected');
        selected = card;
        selected.classList.add('tt-selected');
        inspect();
      };
      card.addEventListener('focus', select);
      card.addEventListener('click', select);
    }
    const restore = () => { preview = undefined; trace(); show(selected); };
    matrix?.addEventListener('mouseleave', restore);
    matrix?.addEventListener('focusout', ev => {
      if (!matrix.contains(ev.relatedTarget as Node | null)) restore();
    });
    const search = this.root.querySelector<HTMLInputElement>('.tt-search input')!;
    const clear = this.root.querySelector<HTMLButtonElement>('.tt-clear')!;
    const buttons = this.root.querySelectorAll<HTMLButtonElement>('button[data-filter]');
    const apply = () => {
      const query = this.query.trim().toLocaleLowerCase();
      for (const btn of buttons) btn.setAttribute('aria-pressed', String(btn.dataset.filter === this.filter));
      let first: HTMLElement | undefined;
      for (const row of this.root.querySelectorAll<HTMLElement>('.tt-matrix-row')) {
        let visible = 0;
        for (const cell of row.querySelectorAll<HTMLElement>('.tt-cell')) {
          let count = 0;
          for (const card of cell.querySelectorAll<HTMLElement>('.tt-card')) {
            const match = this.filter === 'all' || this.filter === card.dataset.category ||
              (this.filter === 'unique' && row.dataset.uniqueRow === 'true');
            card.hidden = !match || !card.dataset.search!.toLocaleLowerCase().includes(query);
            if (!card.hidden) { count++; first ??= card; }
          }
          cell.querySelector<HTMLElement>('.tt-dash')!.hidden = count > 0;
          visible += count;
        }
        row.hidden = visible === 0;
      }
      clear.hidden = !this.query;
      this.root.querySelector<HTMLElement>('.tt-empty')!.hidden = !!first;
      if (selected?.hidden) {
        selected.classList.remove('tt-selected');
        selected = undefined;
      }
      restore();
      if (matrix) matrix.scrollTop = 0;
    };
    buttons.forEach(btn => btn.addEventListener('click', () => {
      this.filter = btn.dataset.filter as Filter;
      apply();
    }));
    search.addEventListener('input', () => { this.query = search.value; apply(); });
    clear.addEventListener('click', () => { this.query = search.value = ''; apply(); search.focus(); });
    apply();
  }
}
