import { AGE_ORDER, type AgeId, type ArchStyleId, type ArmorClass, type CivilizationDef, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import { campaignDialog, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import { fieldProductionIconMarkup } from './production-icon.js';
import { generatedUiArt } from './generated-ui-art.js';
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
    ? [`<span class="tt-price" title="${cost[key]} ${label}">${hudIcon(key)} ${cost[key]}</span>`] : []);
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
  private compactAge = 0;
  private refreshInspector?: () => void;

  constructor(private readonly registry: ContentRegistry) {
    this.root = campaignDialog('tech-tree-modal', 'tt-title', () => this.hide());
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
    this.compactAge = this.activeCivId === civId ? AGE_ORDER.indexOf(this.activeAge) : 0;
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
        const current = own && index === age;
        cell.classList.toggle('tt-current-age', current);
        mark.hidden = !own || (!future && !current);
        mark.textContent = current ? '当前' : '未达';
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
        const mark = banned ? '禁用' : status || (tech?.exclusiveGroup ? '专精' : '');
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
        const own = c.id === this.activeCivId;
        return `<button type="button" class="tt-civ-tab" aria-label="${escapeAttr(c.displayName + (own ? '，我方' : ''))}" aria-pressed="${c.id === this.viewingCivId}" data-civ="${c.id}">
          ${getCivCrestSvg(c.id)}<span class="tt-civ-name">${escapeAttr(c.displayName)}</span>${own ? '<small aria-hidden="true">我方</small>' : ''}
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
                const icon = fieldProductionIconMarkup({ kind: def.kind === 'building' ? 'building' : 'unit', id: def.id }, this.registry);
                const cls = disabled
                  ? 'node-banned'
                  : isUnique
                    ? 'node-unique'
                    : def.kind === 'building'
                      ? 'node-bld'
                      : 'node-unit';
                return `
                  <button type="button" class="tt-card ${cls}" aria-pressed="false" data-kind="entity" data-category="${def.kind}" data-search="${escapeAttr(def.displayName + ' ' + this.entitySummary(def))}" data-tip-title="${escapeAttr(def.displayName)}" data-id="${def.id}">
                    ${icon}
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
                const icon = fieldProductionIconMarkup({ kind: 'tech', id: tech.id }, this.registry);
                const cls = disabled ? 'node-banned' : isUnique ? 'node-unique' : 'node-tech';
                return `
                  <button type="button" class="tt-card ${cls}" aria-pressed="false" data-kind="tech" data-category="tech" data-search="${escapeAttr(tech.displayName + ' ' + tech.description)}" data-tip-title="${escapeAttr(tech.displayName)}" data-id="${tech.id}">
                    ${icon}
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

    const ageHeader = (id: AgeId) => `
      ${generatedUiArt('era', id, 'tt-era-sprite')}
      <i aria-hidden="true">${AGE_ROMAN[id]}</i>
      <span>${this.registry.getAge(id).displayName}</span>`;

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
        <div class="tt-chrome">
          <header class="campaign-header">
            <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('codex')}</span><h2 id="tt-title">文明科技树</h2></div>
            <button id="tt-close-btn" type="button" class="campaign-close" aria-label="关闭科技树" data-tip-title="关闭科技树" data-tip-key="T / Esc">${hudIcon('close')}</button>
          </header>
          <div class="tt-banner">
            <div class="tt-civ-seal" aria-hidden="true">${getCivCrestSvg(civ.id)}</div>
            <div class="tt-biography">
              <div class="tt-name">
                <h3 title="${escapeAttr(civ.englishName)}">${civ.displayName}</h3>
                <small>${specialty(civ.id)}</small>
              </div>
              <p>${civ.tagline}</p>
            </div>
            <div class="tt-tradition" tabindex="0" data-tip-title="${escapeAttr(ARCHITECTURE[civ.archStyle])}" data-tip-meta="${escapeAttr(civ.displayName + ' · 建筑传统')}" data-tip="决定该文明各时代建筑群与地标奇观的造型风格">${hudIcon('home')}<small>建筑传统</small><b>${ARCHITECTURE[civ.archStyle]}</b></div>
          </div>
          <nav class="tt-civ-strip" aria-label="切换文明">${civTabsHtml}</nav>
          <div class="tt-tools">
            <div class="tt-filters" role="group" aria-label="条目类别">${Object.entries(filters).map(([key, label]) =>
              `<button type="button" data-filter="${key}" aria-pressed="${this.filter === key}">${label}</button>`).join('')}</div>
            <button type="button" class="tt-rules-toggle" aria-controls="tt-rules-panel" aria-expanded="false">文明规则</button>
            <div class="tt-search"><input type="search" aria-label="搜索建筑、兵种或科技" placeholder="搜索条目…" value="${escapeAttr(this.query)}">
              <button type="button" class="tt-clear" aria-label="清空搜索" hidden>${hudIcon('close')}</button></div>
          </div>
          <section id="tt-rules-panel" class="tt-rules-panel" aria-label="文明规则" hidden>
            <div class="tt-distinction">${[...uniqueEntities].map(entityBadgeTip).join('')}${uniqueTechs.map(techBadgeTip).join('')}</div>
            <ul class="civ-rule-list"></ul>
            ${disabledLabels.length ? `<p class="tt-disabled-note"><strong>禁用</strong><span>${escapeAttr(disabledLabels.join('、'))}</span></p>` : ''}
          </section>
          <nav class="tt-age-nav" aria-label="浏览时代">
            ${AGE_ORDER.map((id, i) => `<button type="button" data-view-age="${i}" aria-pressed="${i === this.compactAge}">${ageHeader(id)}</button>`).join('')}
          </nav>
        </div>
        <div class="tt-workspace">
          <div class="tt-matrix-scroll" role="region" aria-label="发展矩阵" tabindex="0">
            <div class="tt-matrix-head">
              <div class="tt-row-label">发展分支</div>
              ${AGE_ORDER.map((id, i) => `<div class="tt-age-head" data-age-index="${i}">${ageHeader(id)}<small class="tt-age-mark" hidden></small></div>`).join('')}
            </div>
            <div class="tt-matrix-body">${matrixHtml}</div>
            <p class="tt-empty" role="status" hidden>没有匹配的条目。</p>
            <p class="tt-compact-empty" role="status" hidden>这个时代没有匹配的条目。</p>
          </div>
          <aside class="tt-inspector" aria-label="条目详情" data-empty>
            <div class="tt-inspector-head">
              <div id="tt-preview"></div>
              <button type="button" class="tt-detail-toggle" aria-expanded="false" aria-controls="tt-inspector" hidden>详情</button>
            </div>
            <div id="tt-inspector"></div>
          </aside>
        </div>
      </section>
    `;

    this.paintLiveState();
    const ruleList = this.root.querySelector<HTMLElement>('.civ-rule-list')!;
    renderCivRules(ruleList, civ, this.registry);
    const rulesToggle = this.root.querySelector<HTMLButtonElement>('.tt-rules-toggle')!;
    const rulesPanel = this.root.querySelector<HTMLElement>('#tt-rules-panel')!;
    rulesToggle.addEventListener('click', () => {
      rulesPanel.hidden = !rulesPanel.hidden;
      rulesToggle.setAttribute('aria-expanded', String(!rulesPanel.hidden));
    });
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
    const inspectorPanel = this.root.querySelector<HTMLElement>('.tt-inspector')!;
    const foldControl = inspectorPanel.querySelector<HTMLButtonElement>('.tt-detail-toggle')!;
    const setExpanded = (expanded: boolean) => {
      inspectorPanel.toggleAttribute('data-expanded', expanded);
      foldControl.setAttribute('aria-expanded', String(expanded));
      foldControl.textContent = expanded ? '收起' : '详情';
    };
    foldControl.addEventListener('click', () => setExpanded(!inspectorPanel.hasAttribute('data-expanded')));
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
        inspectorPanel.setAttribute('data-empty', '');
        foldControl.hidden = true;
        setExpanded(false);
        previewLine.innerHTML = '<div><p>选取条目查看造价与使用条件。</p></div>';
        inspector.textContent = '';
        return;
      }
      // Leaving the matrix to press the disclosure must keep its pressed text node mounted.
      const status = card.dataset.status ?? '';
      if (paintedCard === card && paintedStatus === status) return;
      paintedCard = card;
      paintedStatus = status;
      inspectorPanel.removeAttribute('data-empty');
      foldControl.hidden = false;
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
      if (status && status !== '需前置') conditions.unshift(status);
      const summary = tech?.description ?? this.entitySummary(entity!);
      card.dataset.tipMeta = [era, plainCost(def.cost), status].filter(Boolean).join(' · ');
      card.dataset.tip = [summary, ...conditions.filter(line => line !== status)].filter(Boolean).join('\n');
      const kind = tech ? 'tech' : entity?.kind === 'building' ? 'building' : 'unit';
      const category = kind === 'tech' ? '科技' : kind === 'building' ? '建筑' : '兵种';
      const icon = fieldProductionIconMarkup({ kind, id }, this.registry);
      const meta = [era, category, unique ? '文明专属' : ''].filter(Boolean);
      previewLine.innerHTML = `<span class="tt-preview-art">${icon}</span>
        <div><strong>${escapeAttr(def.displayName)}</strong><p>${meta.join(' · ')}</p></div>`;
      inspector.innerHTML = `
        <div class="tt-detail-cost" role="group" aria-label="造价 ${plainCost(def.cost)}">${costMarkup(def.cost)}</div>
        ${summary ? `<p class="tt-detail-description">${escapeAttr(summary)}</p>` : ''}
        ${conditions.length ? '<ul class="tt-detail-conditions">' + conditions.map(line => '<li>' + escapeAttr(line) + '</li>').join('') + '</ul>' : ''}`;
    };
    this.refreshInspector = () => show(preview ?? selected);
    for (const card of cards) {
      const inspect = () => { preview = card; trace(card); show(card); };
      card.addEventListener('mouseenter', inspect);
      const select = () => {
        selected?.classList.remove('tt-selected');
        selected?.setAttribute('aria-pressed', 'false');
        selected = card;
        selected.classList.add('tt-selected');
        selected.setAttribute('aria-pressed', 'true');
        inspect();
      };
      card.addEventListener('focus', select);
      card.addEventListener('click', select);
    }
    const restore = () => { preview = undefined; trace(selected); show(selected); };
    matrix?.addEventListener('mouseleave', restore);
    matrix?.addEventListener('focusout', ev => {
      if (!matrix.contains(ev.relatedTarget as Node | null)) restore();
    });
    const search = this.root.querySelector<HTMLInputElement>('.tt-search input')!;
    const clear = this.root.querySelector<HTMLButtonElement>('.tt-clear')!;
    const buttons = this.root.querySelectorAll<HTMLButtonElement>('button[data-filter]');
    const ageButtons = this.root.querySelectorAll<HTMLButtonElement>('button[data-view-age]');
    const rowsInMatrix = this.root.querySelectorAll<HTMLElement>('.tt-matrix-row');
    const paintCompactAge = () => {
      for (const button of ageButtons) {
        button.setAttribute('aria-pressed', String(Number(button.dataset.viewAge) === this.compactAge));
      }
      for (const cell of this.root.querySelectorAll<HTMLElement>('[data-age-index]')) {
        cell.classList.toggle('tt-compact-age', Number(cell.dataset.ageIndex) === this.compactAge);
      }
      let anyInAge = false;
      for (const row of rowsInMatrix) {
        const hasCard = !!row.querySelector('.tt-compact-age .tt-card:not([hidden])');
        row.classList.toggle('tt-compact-row', hasCard);
        anyInAge ||= hasCard;
      }
      this.root.querySelector<HTMLElement>('.tt-compact-empty')!.hidden = anyInAge;
      if (matrix) matrix.scrollTop = 0;
    };
    ageButtons.forEach(button => button.addEventListener('click', () => {
      this.compactAge = Number(button.dataset.viewAge);
      paintCompactAge();
    }));
    const apply = () => {
      const query = this.query.trim().toLocaleLowerCase();
      for (const btn of buttons) btn.setAttribute('aria-pressed', String(btn.dataset.filter === this.filter));
      let firstAge: number | undefined;
      let hasMatchInAge = false;
      for (const row of rowsInMatrix) {
        let visible = 0;
        for (const cell of row.querySelectorAll<HTMLElement>('.tt-cell')) {
          let count = 0;
          for (const card of cell.querySelectorAll<HTMLElement>('.tt-card')) {
            const match = this.filter === 'all' || this.filter === card.dataset.category ||
              (this.filter === 'unique' && row.dataset.uniqueRow === 'true');
            card.hidden = !match || !card.dataset.search!.toLocaleLowerCase().includes(query);
            if (!card.hidden) count++;
          }
          cell.querySelector<HTMLElement>('.tt-dash')!.hidden = count > 0;
          if (count) {
            const age = Number(cell.dataset.ageIndex);
            firstAge ??= age;
            hasMatchInAge ||= age === this.compactAge;
          }
          visible += count;
        }
        row.hidden = visible === 0;
      }
      clear.hidden = !this.query;
      this.root.querySelector<HTMLElement>('.tt-empty')!.hidden = firstAge !== undefined;
      if (selected?.hidden) {
        selected.classList.remove('tt-selected');
        selected.setAttribute('aria-pressed', 'false');
        selected = undefined;
      }
      if (!hasMatchInAge && firstAge !== undefined) this.compactAge = firstAge;
      restore();
      paintCompactAge();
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
