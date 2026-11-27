import { AGE_ORDER, type AgeId, type ArchStyleId, type ArmorClass, type CivilizationDef, type EntityDef, type EntityRenderState, type PlayerHudState, type RenderSnapshot, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import type { AssetManager } from '../assets/asset-manager.js';
import { campaignDialog, campaignPortrait, specialty, summarizeBuildingAura } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon, techIconKey } from './svg-icons.js';
import { renderCivRules } from './skirmish-lobby.js';
import { exclusiveChoices, exclusiveLock } from './exclusive-research.js';
import './tech-tree.css';
import './tech-tree-modal.css';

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
  private choices = new Map<string, TechDef>();
  private livePlayerId?: number;
  private researchKey = '';

  constructor(
    private readonly registry: ContentRegistry,
    private readonly assets: AssetManager,
  ) {
    this.root = campaignDialog('tech-tree-modal', 'tt-title', () => this.hide());
    this.root.addEventListener('keydown', (event) => {
      if (event.code === 'KeyT') {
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
    const key = [player.age, ...player.researchedTechIds, '|', ...Array.from(choices.values(), tech => tech.id)].join('/');
    if (key === this.researchKey) return false;
    this.researchKey = key;
    this.choices = choices;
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
    this.choices.clear();
    this.openCodex(civId);
  }

  private openCodex(civId: string): void {
    this.viewingCivId = civId;
    this.render();
    if (!this.root.open) this.root.showModal();
  }

  private buildRowsForCiv(civ: CivilizationDef, ownEntities: ReadonlySet<string>, foreign: ReadonlySet<string>,
    sites: ReadonlyMap<string, TrainingSite[]>): MatrixRow[] {
    const branches: Array<[string, string[]]> = [
      ['城镇 · 商贸', ['town_center', 'house', 'market', 'guild_hall', 'treasury_vault']],
      ['农业 · 林业', ['mill', 'farm', 'granary', 'lumber_camp']],
      ['矿业', ['mining_camp']],
      ['步兵 · 兵营', ['barracks', 'war_camp']],
      ['远程 · 靶场', ['archery_range']],
      ['骑兵 · 马厩', ['stable']],
      ['铁匠铺', ['blacksmith']],
      ['学术 · 信仰', ['university', 'monastery']],
      ['火药 · 攻城', ['arsenal', 'siege_workshop']],
      ['水师 · 船坞', ['dock', 'harbor_fort']],
      ['城防 · 工事', ['outpost', 'palisade_wall', 'palisade_gate', 'watch_tower', 'stone_wall', 'stone_gate', 'keep_tower', 'stone_bastion', 'castle', 'wonder']],
    ];
    for (const id of uniqueBuildingsOf(civ)) branches.push([this.registry.getEntity(id).displayName, [id]]);
    const rows: MatrixRow[] = [{
      label: '文明 · 专属',
      items: [
        ...[...ownEntities].map(id => ({ kind: 'entity' as const, id })),
        ...civ.uniqueTechIds.map(id => ({ kind: 'tech' as const, id })),
      ],
    }];
    for (const [label, ids] of branches) {
      const buildings = ids.map(id => this.registry.entities.get(id)).filter((b): b is EntityDef => !!b && !foreign.has(b.id));
      const items: MatrixRow['items'] = buildings.map(b => ({ kind: 'entity', id: b.id }));
      for (const [id, origins] of sites) {
        const origin = origins.find(site => ids.includes(site.id));
        if (origin) items.push({ kind: 'entity', id, age: origin.age });
      }
      for (const tech of this.registry.techs.values()) {
        if (!foreign.has(tech.id) && buildings.some(b => researchesAt(tech, b, civ))) items.push({ kind: 'tech', id: tech.id });
      }
      rows.push({ label, items });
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

  private describeEntity(def: EntityDef, disabled: boolean, sites: TrainingSite[]): string {
    const cost = costMarkup(def.cost);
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
    const status = disabled ? '【该文明禁用此路线】 ' : '';
    const origin = def.kind === 'unit' && !disabled && sites.length
      ? `训练地点　${sites.map(site => `${site.name}（${this.registry.getAge(site.age).displayName}）`).join('、')}`
      : this.registry.getAge(def.age).displayName;
    const aura = def.buildingAura && summarizeBuildingAura(def.buildingAura, this.registry);
    return [`${status}<strong>${def.displayName}</strong>`, origin, `成本 ${cost}`, hp, armor, atk, range, regen, aura].filter(Boolean).join(' · ');
  }

  private describeTech(tech: TechDef, disabled: boolean, civ: CivilizationDef, foreign: ReadonlySet<string>): string {
    const req =
      tech.requiresTechIds.length > 0
        ? `前置：${tech.requiresTechIds.map((id) => this.registry.techs.get(id)?.displayName ?? id).join(' + ')} · `
        : '';
    const status = disabled ? '【该文明禁用此科技】 ' : '';
    const workshops = [...this.registry.entities.values()].filter(b => b.kind === 'building' && !foreign.has(b.id) &&
      !civ.disabledEntityIds.includes(b.id) && researchesAt(tech, b, civ)).map(b => b.displayName).join('、');
    return `${status}<strong>${tech.displayName}</strong>（${costMarkup(tech.cost)}）· ${workshops} · ${req}${tech.description}`;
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
        const queued = own && tech?.exclusiveGroup && this.choices.get(tech.exclusiveGroup)?.id === tech.id;
        const banned = card.classList.contains('node-banned');
        const status = banned ? '本文明禁用' : lock ? '已互斥锁定' : done ? '已研发' : queued ? '研发中'
          : future ? `需${this.registry.getAge(AGE_ORDER[index]!).displayName}` : '';
        const badge = card.querySelector<HTMLElement>('.tt-card-state')!;
        badge.textContent = status;
        badge.hidden = !status;
        badge.classList.toggle('tt-locked', !banned && (!!lock || future && !done && !queued));
        const prerequisite = card.querySelector('.tt-prereq');
        if (prerequisite && tech) prerequisite.classList.toggle('tt-locked', own && !status &&
          tech.requiresTechIds.some(id => !this.researchedIds.includes(id)));
        card.classList.toggle('node-done', done);
        card.title = banned ? status : lock || status;
      }
    }
  }

  private render(): void {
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
                const role = def.kind === 'building' ? '专属建筑' : def.tags.includes('ship') ? '海上旗舰'
                  : def.id === civ.uniqueUnitId ? '城堡精锐' : '专属兵种';
                const icon = this.assets.getIconUrl(def.id, civ.archStyle, ageId);
                const cls = disabled
                  ? 'node-banned'
                  : isUnique
                    ? 'node-unique'
                    : def.kind === 'building'
                      ? 'node-bld'
                      : 'node-unit';
                return `
                  <button type="button" class="tt-card ${cls}" data-kind="entity" data-id="${def.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${icon ? `<img class="tt-mini-icon" src="${icon}" alt="" />` : hudIcon(def.kind === 'building' ? 'home' : 'sword')}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${def.displayName}</span>
                      <span class="tt-card-sub">${costMarkup(def.cost)}</span>
                      <span class="tt-card-marks">
                        ${isUnique ? `<small class="tt-specialization">${role}</small>` : ''}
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
                const domain = techIconKey(tech, this.registry.entities, isUnique);
                const prerequisites = tech.requiresTechIds.map(id => this.registry.getTech(id).displayName);
                const cls = disabled ? 'node-banned' : isUnique ? 'node-unique' : 'node-tech';
                return `
                  <button type="button" class="tt-card ${cls}" data-kind="tech" data-domain="${domain}" data-id="${tech.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${hudIcon(domain, 'hud-svg tt-domain-emblem')}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${tech.displayName}</span>
                      <span class="tt-card-sub">${costMarkup(tech.cost)}</span>
                      ${prerequisites.length ? `<span class="tt-prereq">前置 · ${prerequisites.join('、')}</span>` : ''}
                      <span class="tt-card-marks">
                        ${tech.exclusiveGroup || isUnique ? `<small class="tt-specialization">${tech.exclusiveGroup ? '二选一专精' : '独特科技'}</small>` : ''}
                        <span class="tt-card-state" hidden></span>
                      </span>
                    </div>
                  </button>
                `;
              }
            })
            .filter(Boolean)
            .join('');

          return `<div class="tt-cell" data-age-index="${ageIdx}">${nodesHtml || '<span class="tt-dash">—</span>'}</div>`;
        }).join('');

        return `
          <div class="tt-matrix-row">
            <div class="tt-row-label">${row.label.split(' · ').map((part) => `<span>${part}</span>`).join('')}</div>
            ${ageCells}
          </div>
        `;
      })
      .join('');

    this.root.innerHTML = `
      <section class="campaign-book tt-dialog">
        <header class="campaign-header">
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('codex')}</span><h2 id="tt-title">文明科技树</h2></div>
          <button id="tt-close-btn" class="campaign-close" aria-label="关闭科技树" title="关闭 · T / Esc">${hudIcon('close')}</button>
        </header>
        <div class="tt-folio">
          <nav class="tt-civ-strip" aria-label="切换文明">${civTabsHtml}</nav>
          <div class="tt-codex">
            <div class="tt-banner">
              <div class="tt-portrait">${campaignPortrait(civ.id)}</div>
              <div class="tt-biography">
                <div class="tt-name"><h3>${civ.displayName}</h3><i lang="en">${civ.englishName}</i></div>
                <p>${civ.tagline}</p>
                <div class="tt-distinction"><strong>${specialty(civ.id)}</strong>
                  ${[...uniqueEntities].map(id => `<span>${this.registry.getEntity(id).displayName}</span>`).join('')}
                  ${uniqueTechs.map((t) => `<span>${t.displayName}</span>`).join('')}
                </div>
              </div>
              <div class="tt-tradition">${hudIcon('home')}<small>建筑传统</small><b>${ARCHITECTURE[civ.archStyle]}</b></div>
            </div>
            <ul class="civ-rule-list" aria-label="文明规则"></ul>
            <details class="tt-civ-notes">
              <summary>禁用路线</summary>
              <p>禁用路线　${disabledLabels.length > 0 ? disabledLabels.join('、') : '无'}</p>
            </details>
            <div class="tt-matrix-scroll" role="region" aria-label="四时代发展矩阵" tabindex="0">
              <div class="tt-matrix-head">
                <div class="tt-row-label">发展分支</div>
                ${AGE_ORDER.map((id, i) => `<div class="tt-age-head" data-age-index="${i}"><i>${AGE_ROMAN[id]}</i> ${this.registry.getAge(id).displayName}<span class="tt-age-mark" role="img" hidden></span></div>`).join('')}
              </div>
              <div class="tt-matrix-body">${matrixHtml}</div>
            </div>
          </div>
        </div>
        <div class="tt-inspector">${hudIcon('research')}<div id="tt-inspector">指向或选取条目，查看造价、战斗属性与前置科技。</div></div>
      </section>
    `;

    this.paintLiveState();
    renderCivRules(this.root.querySelector('.civ-rule-list')!, civ, this.registry);
    this.root.querySelector('#tt-close-btn')?.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('.tt-civ-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextCiv = btn.dataset.civ;
        if (nextCiv) {
          this.viewingCivId = nextCiv;
          this.render();
          this.root.querySelector<HTMLButtonElement>('.tt-civ-tab[aria-pressed="true"]')?.focus({ preventScroll: true });
        }
      });
    });

    const inspector = this.root.querySelector('#tt-inspector')!;
    this.root.querySelectorAll<HTMLElement>('.tt-card').forEach((card) => {
      const inspect = () => {
        const kind = card.dataset.kind;
        const id = card.dataset.id ?? '';
        const disabled = card.dataset.disabled === '1';
        if (kind === 'entity') {
          const def = this.registry.entities.get(id);
          if (def) inspector.innerHTML = this.describeEntity(def, disabled, sites.get(id) ?? []);
        } else if (kind === 'tech') {
          const tech = this.registry.techs.get(id);
          if (tech) inspector.innerHTML = [this.describeTech(tech, disabled, civ, foreign), card.title].filter(Boolean).join(' · ');
        }
      };
      card.addEventListener('mouseenter', inspect);
      card.addEventListener('focus', inspect);
      card.addEventListener('click', inspect);
    });
  }
}
