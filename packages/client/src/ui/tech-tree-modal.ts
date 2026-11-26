import { AGE_ORDER, type AgeId, type CivilizationDef, type EntityDef, type TechDef } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import type { AssetManager } from '../assets/asset-manager.js';

interface MatrixRow {
  label: string;
  items: Array<{ kind: 'entity' | 'tech'; id: string }>;
}

const ARCHETYPE_BADGES: Record<string, string> = {
  aegis_kingdom: '铁壁重骑',
  steppe_khanate: '游牧弓骑',
  xuanyao_dynasty: '连弩科技',
  crescent_sultanate: '骆驼商贸',
  frostwolf_jarldom: '狂战步兵海',
  aurelian_empire: '帝都反制',
  solaris_dominion: '无马神权',
  ironforge_guild: '重工火药',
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

function summarizeModifier(mod: CivilizationDef['modifiers'][number]): string {
  const target = mod.target.defIds?.join('/') ?? mod.target.tags?.join('+') ?? '全单位';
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
  const ageCond = mod.condition?.minAge ? `(${mod.condition.minAge}+)` : '';
  return `${target} ${label} ${valStr}${ageCond}`;
}

/**
 * 100% Data-Driven 8-Civilization Matrix DAG Tech Tree Modal.
 * Supports switching across all civilizations live, shows red banned marks,
 * purple-gold unique unit/tech cards, prerequisite chains, and rich hover inspection.
 */
export class TechTreeModal {
  private readonly root: HTMLDivElement;
  private open = false;
  private viewingCivId = 'aegis_kingdom';
  private activeCivId = 'aegis_kingdom';
  private activeAge: AgeId = 'dark';
  private researchedIds: readonly string[] = [];

  constructor(
    private readonly registry: ContentRegistry,
    private readonly assets: AssetManager,
  ) {
    this.root = document.createElement('div');
    this.root.id = 'tech-tree-modal';
    this.root.className = 'modal-backdrop hidden';
    this.root.addEventListener('click', (ev) => {
      if (ev.target === this.root) this.hide();
    });
    document.body.appendChild(this.root);
  }

  isOpen(): boolean {
    return this.open;
  }

  hide(): void {
    this.open = false;
    this.root.classList.add('hidden');
  }

  toggle(civId: string, currentAge: AgeId, researchedTechIds: readonly string[]): void {
    if (this.open) this.hide();
    else this.show(civId, currentAge, researchedTechIds);
  }

  show(civId: string, currentAge: AgeId, researchedTechIds: readonly string[]): void {
    this.open = true;
    this.activeCivId = civId;
    this.viewingCivId = civId;
    this.activeAge = currentAge;
    this.researchedIds = researchedTechIds;
    this.render();
    this.root.classList.remove('hidden');
  }

  private buildRowsForCiv(civ: CivilizationDef): MatrixRow[] {
    return [
      {
        label: '城镇与经济',
        items: [
          { kind: 'entity', id: 'town_center' },
          { kind: 'entity', id: 'house' },
          { kind: 'entity', id: 'mill' },
          { kind: 'entity', id: 'farm' },
          { kind: 'entity', id: 'lumber_camp' },
          { kind: 'entity', id: 'mining_camp' },
          { kind: 'entity', id: 'market' },
          { kind: 'tech', id: 'loom' },
          { kind: 'tech', id: 'wheelbarrow' },
          { kind: 'tech', id: 'hand_cart' },
          { kind: 'tech', id: 'double_bit_axe' },
          { kind: 'tech', id: 'bow_saw' },
          { kind: 'tech', id: 'two_man_saw' },
          { kind: 'tech', id: 'horse_collar' },
          { kind: 'tech', id: 'heavy_plow' },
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
        ],
      },
      {
        label: '远程 · 靶场',
        items: [
          { kind: 'entity', id: 'archery_range' },
          { kind: 'entity', id: 'archer' },
          { kind: 'entity', id: 'skirmisher' },
          { kind: 'entity', id: 'cavalry_archer' },
        ],
      },
      {
        label: '骑兵 · 马厩',
        items: [
          { kind: 'entity', id: 'stable' },
          { kind: 'entity', id: 'scout_cavalry' },
          { kind: 'entity', id: 'knight' },
        ],
      },
      {
        label: '铁匠铺四维攻防',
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
        label: '大学 · 攻城 · 宗教',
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
        label: '城防 · 城堡 · 文明专属',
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
          .map(([k, v]) => `${k}:${v}`)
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
    return `${status}<strong>${tech.displayName}</strong>（${formatCostShort(tech.cost)}）· ${req}${tech.description}`;
  }

  private render(): void {
    const civ = this.registry.getCivilization(this.viewingCivId);
    const isOwnCiv = this.viewingCivId === this.activeCivId;
    const researchedSet = isOwnCiv ? new Set(this.researchedIds) : new Set<string>();
    const curAgeIdx = isOwnCiv ? AGE_ORDER.indexOf(this.activeAge) : 3;

    const civTabsHtml = Array.from(this.registry.civilizations.values())
      .map((c) => {
        const active = c.id === this.viewingCivId ? 'active' : '';
        const ownMark = c.id === this.activeCivId ? ' ★' : '';
        const badge = ARCHETYPE_BADGES[c.id] ?? '';
        return `<button class="tt-civ-tab ${active}" data-civ="${c.id}"><span>${c.displayName}${ownMark}</span><small>${badge}</small></button>`;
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
      .map((m) => `<span class="tt-passive-pill">${summarizeModifier(m)}</span>`)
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
                  <div class="tt-card ${cls}" data-kind="entity" data-id="${def.id}" data-disabled="${disabled ? '1' : '0'}">
                    ${icon ? `<img class="tt-mini-icon" src="${icon}" alt="" />` : ''}
                    <div class="tt-card-body">
                      <span class="tt-card-name">${def.displayName}</span>
                      <span class="tt-card-sub">${disabled ? '禁用' : isUnique ? '专属精锐' : formatCostShort(def.cost)}</span>
                    </div>
                  </div>
                `;
              } else {
                const tech = this.registry.techs.get(ref.id);
                if (!tech || tech.age !== ageId) return '';
                const disabled = civ.disabledTechIds.includes(tech.id);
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
                  <div class="tt-card ${cls}" data-kind="tech" data-id="${tech.id}" data-disabled="${disabled ? '1' : '0'}">
                    <div class="tt-card-body">
                      <span class="tt-card-name">${hasReq ? '↳ ' : ''}${tech.displayName}</span>
                      <span class="tt-card-sub">${disabled ? '禁用' : done ? '已研发 ✓' : isUnique ? '独特科技' : formatCostShort(tech.cost)}</span>
                    </div>
                  </div>
                `;
              }
            })
            .filter(Boolean)
            .join('');

          return `<div class="tt-cell ${unlocked ? 'unlocked' : ''}">${nodesHtml || '<span class="tt-dash">—</span>'}</div>`;
        }).join('');

        return `
          <div class="tt-matrix-row">
            <div class="tt-row-label">${row.label}</div>
            ${ageCells}
          </div>
        `;
      })
      .join('');

    this.root.innerHTML = `
      <div class="tt-dialog tt-dialog-wide">
        <div class="tt-header">
          <div>
            <h2>${civ.displayName} <span class="tt-en">${civ.englishName}</span> <span class="tt-arch-tag">${ARCHETYPE_BADGES[civ.id] ?? ''}</span></h2>
            <p class="tt-tagline">${civ.tagline} · 建筑风格：<code>${civ.archStyle}</code></p>
          </div>
          <button id="tt-close-btn" class="hud-chip primary">关闭 [Esc / T]</button>
        </div>

        <div class="tt-civ-strip">${civTabsHtml}</div>

        <div class="tt-civ-banner">
          <div class="tt-banner-row">
            <div><strong>专属精锐：</strong><span class="hl-purple">${uniqueUnit?.displayName ?? civ.uniqueUnitId}</span></div>
            <div><strong>独特科技：</strong>${uniqueTechs.map((t) => `<span class="hl-purple">${t.displayName}</span>`).join(' / ')}</div>
            ${
              disabledLabels.length > 0
                ? `<div><strong>禁用路线：</strong><span class="hl-red">${disabledLabels.join('、')}</span></div>`
                : '<div><strong>科技完整性：</strong><span class="hl-gold">全系通达</span></div>'
            }
          </div>
          <div class="tt-passives-row">${passiveChips}</div>
        </div>

        <div class="tt-matrix-head">
          <div class="tt-row-label">发展分支</div>
          ${AGE_ORDER.map((id, i) => `<div class="tt-age-head ${i <= curAgeIdx ? 'unlocked' : ''}">${this.registry.getAge(id).displayName}</div>`).join('')}
        </div>

        <div class="tt-matrix-body">${matrixHtml}</div>

        <div id="tt-inspector" class="tt-inspector">将鼠标悬停在任意建筑、兵种或科技卡片上，查看完整属性、护甲克制与前置关系。</div>
      </div>
    `;

    this.root.querySelector('#tt-close-btn')?.addEventListener('click', () => this.hide());
    this.root.querySelectorAll<HTMLButtonElement>('.tt-civ-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextCiv = btn.dataset.civ;
        if (nextCiv) {
          this.viewingCivId = nextCiv;
          this.render();
        }
      });
    });

    const inspector = this.root.querySelector('#tt-inspector')!;
    this.root.querySelectorAll<HTMLElement>('.tt-card').forEach((card) => {
      card.addEventListener('mouseenter', () => {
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
      });
    });
  }
}
