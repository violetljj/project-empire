import { AGE_ORDER, type AgeId, type ArchStyleId, type ArmorClass, type CivilizationDef, type EntityDef, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';
import { campaignDialog, campaignPortrait, specialty } from './campaign-heraldry.js';
import { getCivCrestSvg, hudIcon } from './svg-icons.js';
import './tech-tree.css';

interface MatrixRow {
  label: string;
  items: Array<{ kind: 'entity' | 'tech'; id: string }>;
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
};

const DAMAGE_CLASS: Record<ArmorClass, string> = {
  melee: '近战', pierce: '穿刺', siege: '攻城', fire: '火焰', infantry: '步兵', archer: '弓兵',
  cavalry: '骑兵', camel: '骆驼', building: '建筑', stone_defense: '石制工事', wall: '城墙',
  monk: '僧侣', villager: '村民', ship: '舰船', hero: '英雄',
};

function formatCostShort(cost?: { food: number; wood: number; gold: number; stone: number }): string {
  if (!cost) return '免费';
  const parts: string[] = [];
  if (cost.food > 0) parts.push(`${cost.food}食`);
  if (cost.wood > 0) parts.push(`${cost.wood}木`);
  if (cost.gold > 0) parts.push(`${cost.gold}金`);
  if (cost.stone > 0) parts.push(`${cost.stone}石`);
  return parts.length > 0 ? parts.join(' ') : '免费';
}

function summarizeModifier(mod: CivilizationDef['modifiers'][number], registry: ContentRegistry): string {
  const tags: Record<string, string> = {
    farm: '农田', cavalry: '骑兵', defense: '城防', villager: '村民', camel: '骆驼',
    infantry: '步兵', building: '建筑', anti_cavalry: '反骑部队', anti_archer: '反弓部队', siege: '攻城器械',
  };
  const target = mod.target.defIds?.map((id) => registry.entities.get(id)?.displayName ?? id).join('、')
    ?? mod.target.tags?.map((tag) => tags[tag] ?? tag).join('、') ?? '全单位';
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

export class TechTreeModal {
  private readonly root: HTMLDialogElement;
  private viewingCivId = 'aegis_kingdom';
  private activeCivId = 'aegis_kingdom';
  private activeAge: AgeId = 'dark';
  private researchedIds: readonly string[] = [];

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

  toggle(civId: string, currentAge: AgeId, researchedTechIds: readonly string[]): void {
    if (this.root.open) this.hide();
    else this.show(civId, currentAge, researchedTechIds);
  }

  show(civId: string, currentAge: AgeId, researchedTechIds: readonly string[]): void {
    this.activeCivId = civId;
    this.activeAge = currentAge;
    this.researchedIds = researchedTechIds;
    this.openCodex(civId);
  }

  inspect(civId: string): void {
    this.activeCivId = '';
    this.researchedIds = [];
    this.openCodex(civId);
  }

  private openCodex(civId: string): void {
    this.viewingCivId = civId;
    this.render();
    if (!this.root.open) this.root.showModal();
  }

  private buildRowsForCiv(civ: CivilizationDef): MatrixRow[] {
    const unitUpgradesAt = (building: string) => Array.from(this.registry.techs.values())
      .filter(tech => tech.displayNameOverrides && tech.researchedAtIds.includes(building))
      .map(tech => ({ kind: 'tech' as const, id: tech.id }));
    return [
      {
        label: '城镇 · 民生',
        items: [
          { kind: 'entity', id: 'town_center' },
          { kind: 'entity', id: 'villager' },
          { kind: 'entity', id: 'house' },
          { kind: 'entity', id: 'market' },
          { kind: 'tech', id: 'loom' },
          { kind: 'tech', id: 'wheelbarrow' },
          { kind: 'tech', id: 'hand_cart' },
        ],
      },
      {
        label: '农业 · 林业',
        items: [
          { kind: 'entity', id: 'mill' },
          { kind: 'entity', id: 'farm' },
          { kind: 'entity', id: 'lumber_camp' },
          { kind: 'tech', id: 'double_bit_axe' },
          { kind: 'tech', id: 'bow_saw' },
          { kind: 'tech', id: 'two_man_saw' },
          { kind: 'tech', id: 'horse_collar' },
          { kind: 'tech', id: 'heavy_plow' },
        ],
      },
      {
        label: '矿业',
        items: [
          { kind: 'entity', id: 'mining_camp' },
          { kind: 'tech', id: 'gold_mining' },
          { kind: 'tech', id: 'gold_shaft_mining' },
          { kind: 'tech', id: 'stone_mining' },
        ],
      },
      {
        label: '步兵 · 兵营',
        items: [
          { kind: 'entity', id: 'barracks' },
          { kind: 'entity', id: 'militia' },
          { kind: 'entity', id: 'spearman' },
          ...unitUpgradesAt('barracks'),
        ],
      },
      {
        label: '远程 · 靶场',
        items: [
          { kind: 'entity', id: 'archery_range' },
          { kind: 'entity', id: 'archer' },
          { kind: 'entity', id: 'skirmisher' },
          { kind: 'entity', id: 'cavalry_archer' },
          ...unitUpgradesAt('archery_range'),
        ],
      },
      {
        label: '骑兵 · 马厩',
        items: [
          { kind: 'entity', id: 'stable' },
          { kind: 'entity', id: 'scout_cavalry' },
          { kind: 'entity', id: 'knight' },
          ...unitUpgradesAt('stable'),
        ],
      },
      {
        label: '铁匠铺',
        items: [
          { kind: 'entity', id: 'blacksmith' },
          { kind: 'tech', id: 'forging' },
          { kind: 'tech', id: 'iron_casting' },
          { kind: 'tech', id: 'blast_furnace' },
          { kind: 'tech', id: 'scale_mail_armor' },
          { kind: 'tech', id: 'chain_mail_armor' },
          { kind: 'tech', id: 'plate_mail_armor' },
          { kind: 'tech', id: 'fletching' },
          { kind: 'tech', id: 'bodkin_arrow' },
          { kind: 'tech', id: 'bracer' },
          { kind: 'tech', id: 'scale_barding' },
          { kind: 'tech', id: 'chain_barding' },
          { kind: 'tech', id: 'plate_barding' },
        ],
      },
      {
        label: '学术与攻城',
        items: [
          { kind: 'entity', id: 'university' },
          { kind: 'tech', id: 'masonry' },
          { kind: 'tech', id: 'ballistics' },
          { kind: 'tech', id: 'architecture' },
          { kind: 'tech', id: 'chemistry' },
          { kind: 'tech', id: 'siege_engineers' },
          { kind: 'entity', id: 'siege_workshop' },
          { kind: 'entity', id: 'battering_ram' },
          { kind: 'entity', id: 'mangonel' },
          { kind: 'entity', id: 'monastery' },
          { kind: 'entity', id: 'monk' },
        ],
      },
      {
        label: '城防与专属',
        items: [
          { kind: 'entity', id: 'palisade_wall' },
          { kind: 'entity', id: 'watch_tower' },
          { kind: 'entity', id: 'stone_wall' },
          { kind: 'entity', id: 'castle' },
          { kind: 'entity', id: civ.uniqueUnitId },
          ...civ.uniqueTechIds.map((id) => ({ kind: 'tech' as const, id })),
          { kind: 'entity', id: 'trebuchet' },
          { kind: 'entity', id: 'wonder' },
        ],
      },
    ];
  }

  private describeEntity(def: EntityDef, disabled: boolean): string {
    const cost = formatCostShort(def.cost);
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
    return `${status}<strong>${def.displayName}</strong> · 成本：${cost} ${[hp, armor, atk, range, regen].filter(Boolean).join(' · ')}`;
  }

  private describeTech(tech: TechDef, disabled: boolean): string {
    const req =
      tech.requiresTechIds.length > 0
        ? `前置：${tech.requiresTechIds.map((id) => this.registry.techs.get(id)?.displayName ?? id).join(' + ')} · `
        : '';
    const status = disabled ? '【该文明禁用此科技】 ' : '';
    const workshops = tech.researchedAtIds.map((id) => this.registry.entities.get(id)?.displayName ?? id).join('、');
    return `${status}<strong>${tech.displayName}</strong>（${formatCostShort(tech.cost)}）· ${workshops} · ${req}${tech.description}`;
  }

  private render(): void {
    const civ = this.registry.getCivilization(this.viewingCivId);
    const isOwnCiv = this.viewingCivId === this.activeCivId;
    const researchedSet = isOwnCiv ? new Set(this.researchedIds) : new Set<string>();
    const curAgeIdx = isOwnCiv ? AGE_ORDER.indexOf(this.activeAge) : 3;

    const civTabsHtml = Array.from(this.registry.civilizations.values())
      .map((c) => {
        return `<button class="tt-civ-tab" aria-pressed="${c.id === this.viewingCivId}" data-civ="${c.id}">
          ${getCivCrestSvg(c.id)}<span>${c.displayName}</span>${c.id === this.activeCivId ? '<small>我方</small>' : ''}
        </button>`;
      })
      .join('');

    const uniqueUnit = this.registry.entities.get(civ.uniqueUnitId);
    const uniqueTechs = civ.uniqueTechIds
      .map((id) => this.registry.techs.get(id))
      .filter((t): t is TechDef => Boolean(t));

    const disabledLabels = [
      ...civ.disabledEntityIds.map((id) => this.registry.entities.get(id)?.displayName ?? id),
      ...civ.disabledTechIds.map((id) => this.registry.techs.get(id)?.displayName ?? id),
    ];

    const passiveChips = civ.modifiers
      .map((m) => `<span>${summarizeModifier(m, this.registry)}</span>`)
      .join('');

    const rows = this.buildRowsForCiv(civ);
    const matrixHtml = rows
      .map((row) => {
        const ageCells = AGE_ORDER.map((ageId, ageIdx) => {
          const unlocked = ageIdx <= curAgeIdx;
          const nodesHtml = row.items
            .map((ref) => {
              if (ref.kind === 'entity') {
                const def = this.registry.entities.get(ref.id);
                if (!def || def.age !== ageId) return '';
                const disabled = civ.disabledEntityIds.includes(def.id);
                const isUnique = def.id === civ.uniqueUnitId;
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
                      <span class="tt-card-sub">${disabled ? '禁用' : isUnique ? '专属精锐' : formatCostShort(def.cost)}</span>
                    </div>
                  </button>
                `;
              } else {
                const tech = this.registry.techs.get(ref.id);
                if (!tech || tech.age !== ageId) return '';
                const targets = Object.keys(tech.displayNameOverrides ?? {});
                const disabled = civ.disabledTechIds.includes(tech.id) ||
                  (targets.length > 0 && targets.every(id => civ.disabledEntityIds.includes(id)));
                const done = researchedSet.has(tech.id);
                const isUnique = civ.uniqueTechIds.includes(tech.id);
                const hasReq = tech.requiresTechIds.length > 0;
                const cls = disabled
                  ? 'node-banned'
                  : done
                    ? 'node-done'
                    : isUnique
                      ? 'node-unique'
                      : 'node-tech';
                return `
                  <button type="button" class="tt-card ${cls}" data-kind="tech" data-id="${tech.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${hudIcon('techTree')}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${hasReq ? '↳ ' : ''}${tech.displayName}</span>
                      <span class="tt-card-sub">${disabled ? '禁用' : done ? '已研发' : isUnique ? '独特科技' : formatCostShort(tech.cost)}</span>
                    </div>
                  </button>
                `;
              }
            })
            .filter(Boolean)
            .join('');

          return `<div class="tt-cell ${unlocked ? 'unlocked' : ''}">${nodesHtml || '<span class="tt-dash">—</span>'}</div>`;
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
          <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('techTree')}</span><h2 id="tt-title">文明科技树</h2></div>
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
                <div class="tt-distinction"><strong>${specialty(civ.id)}</strong><span>${uniqueUnit?.displayName ?? civ.uniqueUnitId}</span>
                  ${uniqueTechs.map((t) => `<span>${t.displayName}</span>`).join('')}
                </div>
              </div>
              <div class="tt-tradition">${hudIcon('home')}<small>建筑传统</small><b>${ARCHITECTURE[civ.archStyle]}</b></div>
            </div>
            <details class="tt-civ-notes">
              <summary>文明加成与禁用路线</summary>
              <div class="tt-passives">${passiveChips}</div>
              <p>禁用路线　${disabledLabels.length > 0 ? disabledLabels.join('、') : '无'}</p>
            </details>
            <div class="tt-matrix-scroll" role="region" aria-label="四时代发展矩阵" tabindex="0">
              <div class="tt-matrix-head">
                <div class="tt-row-label">发展分支</div>
                ${AGE_ORDER.map((id, i) => `<div class="tt-age-head ${i <= curAgeIdx ? 'unlocked' : ''}"><i>${AGE_ROMAN[id]}</i> ${this.registry.getAge(id).displayName}</div>`).join('')}
              </div>
              <div class="tt-matrix-body">${matrixHtml}</div>
            </div>
          </div>
        </div>
        <div class="tt-inspector">${hudIcon('research')}<div id="tt-inspector">指向或选取条目，查看造价、战斗属性与前置科技。</div></div>
      </section>
    `;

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
          if (def) inspector.innerHTML = this.describeEntity(def, disabled);
        } else if (kind === 'tech') {
          const tech = this.registry.techs.get(id);
          if (tech) inspector.innerHTML = this.describeTech(tech, disabled);
        }
      };
      card.addEventListener('mouseenter', inspect);
      card.addEventListener('focus', inspect);
      card.addEventListener('click', inspect);
    });
  }
}
