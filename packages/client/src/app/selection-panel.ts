import { GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { hudIcon } from '../ui/svg-icons.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import { summarizeBuildingAura } from '../ui/campaign-heraldry.js';
import { assets, game, registry } from './game-state.js';
import { ACTION_ZH, RESOURCE_ZH, roleName, stationOwner, strategicStatus } from './entity-presentation.js';
import { weaponStats, tacticalChips } from './selection-tactics.js';
import '../ui/tactical-chips.css';

const selTitleEl = document.getElementById('sel-title')!;
const selSubEl = document.getElementById('sel-sub')!;
const selInspectorEl = document.getElementById('sel-inspector')!;
const selQueueEl = document.getElementById('sel-queue')!;
const selGridEl = document.getElementById('sel-grid')!;

export function renderSelectionDetails(sel: EntityRenderState[], p0: PlayerHudState, snapshot: ClientBattleSnapshot,
  setMarkup: (el: HTMLElement, html: string) => void): void {
  const first = sel[0]!;
  const def = registry.entities.get(first.defId);

  if (sel.length === 1) {
    const owner = snapshot.players.find(p => p.playerId === first.ownerId);
    const resolvedDef = owner
      ? registry.resolveEntityDef(first.defId, owner.civId, owner.age, new Set(owner.researchedTechIds),
          new Set(Object.values(owner.chosenAgeBranches ?? {})), owner.economicPolicyId, owner.doctrineId)
      : def;
    const iconUrl = assets.getIconUrl(first.defId, first.archStyle, first.age);
    selTitleEl.textContent = resolvedDef?.displayName ?? first.defId;
    const ownerId = resolvedDef?.isTradeWaystation ? first.waystationOwnerId ?? GAIA_PLAYER_ID : first.ownerId;
    const other = ownerId !== p0.playerId && ownerId !== GAIA_PLAYER_ID;
    const stance = other ? p0.diplomacy?.[ownerId] : undefined;
    const faction = other ? { ally: '盟方', neutral: '中立', enemy: '敌方' }[stance ?? 'enemy'] : '';
    const role = roleName(resolvedDef, first);
    const aura = resolvedDef?.buildingAura && summarizeBuildingAura(resolvedDef.buildingAura, registry);
    const rank = ['', '★ 老兵', '★★ 百战统领', '★★★ 王牌老兵'][first.veteranRank ?? 0];
    selSubEl.textContent = resolvedDef?.isTradeWaystation ? stationOwner(first, snapshot)
      : (faction ? `${faction} · ` : '') + (rank || role);
    selSubEl.title = aura ? `${role}\n${aura}` : role;
    selSubEl.className = `faction-badge ${faction === '敌方' ? 'enemy' : 'ally'}${first.veteranRank === 3 ? ' ace' : ''}`;

    const pct = Math.max(0, Math.min(100, Math.round((first.hp / Math.max(1, first.maxHp)) * 100)));
    const hpCls = pct > 55 ? '' : pct > 28 ? 'warn' : 'crit';
    const actionLabel = ACTION_ZH[first.action] ?? first.action;

    const chips: string[] = [];
    const primaryWeapon = resolvedDef?.combat?.weapons[0];
    if (primaryWeapon) {
      const { base, bonusLabels, description, range } = weaponStats(primaryWeapon);
      chips.push(`<span class="stat-chip" title="${description}">${hudIcon('sword')}<span>${base}</span>${bonusLabels[0] ? `<small>${bonusLabels[0]}</small>` : ''}</span>`);
      if (range) chips.push(`<span class="stat-chip" title="基础射程 ${range} 格">射程 ${range} 格</span>`);
    }
    if (resolvedDef?.health && first.kind !== 'resource') {
      const mArm = resolvedDef.health.armorByClass.melee ?? 0;
      const pArm = resolvedDef.health.armorByClass.pierce ?? 0;
      chips.push(`<span class="stat-chip" title="近战护甲 / 远程护甲">${hudIcon('shield')}<span>${mArm}/${pArm}</span></span>`);
    }
    if (resolvedDef?.locomotion) {
      const tilesPerSec = ((resolvedDef.locomotion.speedMilliPerTick * SIM_TPS) / MILLI_TILE).toFixed(1);
      chips.push(`<span class="stat-chip" title="移动速度">${hudIcon('speed')}<span>${tilesPerSec}</span></span>`);
    }
    if (first.resourceRemaining !== undefined) {
      const resType = resolvedDef?.resourceNode?.resourceType;
      const resName = resType ? RESOURCE_ZH[resType] ?? resType : '资源';
      chips.push(`<span class="stat-chip" title="剩余资源储量">${hudIcon(resType ?? 'gold')}<span>${first.resourceRemaining} ${resName}</span></span>`);
    }
    if (resolvedDef?.tags.includes('rich_resource')) {
      chips.push(`<span class="stat-chip rich-vein">⚡ ${resolvedDef.gatherRateMultiplierPct ?? 100}% 极速采集 · 富矿脉</span>`);
    }
    if (first.influenceBonusPct) {
      chips.push(`<span class="stat-chip">协同加成 +${first.influenceBonusPct}%</span>`);
    }
    if (first.carryAmount && first.carryAmount > 0 && first.carryType) {
      const resName = RESOURCE_ZH[first.carryType] ?? first.carryType;
      chips.push(`<span class="stat-chip" title="当前携带资源">${hudIcon('carry')}<span>${first.carryAmount} ${resName}</span></span>`);
    }

    let statusText = strategicStatus(resolvedDef, first, snapshot);
    if (first.constructionProgress !== undefined && first.constructionProgress < 1) {
      const target = first.landmarkAgeTarget && registry.ages.get(first.landmarkAgeTarget);
      const action = target ? `升至${target.displayName}` : '建造进度';
      statusText = `${action}：<strong>${Math.round(first.constructionProgress * 100)}%</strong>`;
    } else if (resolvedDef?.resourceNode?.isFarm && first.maxGatherers !== undefined) {
      const count = first.activeGatherers ?? 0;
      statusText = `<strong>${count ? '耕作中' : '空闲农田'} (${count}/${first.maxGatherers})</strong>`;
    } else if (resolvedDef?.garrison && resolvedDef.tags.includes('transport')) {
      const capacity = snapshot.garrisonCapacities?.get(first.id) ?? resolvedDef.garrison.capacity;
      statusText = `<strong>载员 ${first.garrisonCount ?? 0} / ${capacity}</strong> · ${first.garrisonCount ? '右键海岸登陆' : '可接载陆军'}`;
    } else if (first.kind === 'unit' && resolvedDef?.garrison?.speedBonusPerUnitPercent) {
      const crew = first.garrisonCount ?? 0;
      statusText = `<strong>进驻 ${crew}/${resolvedDef.garrison.capacity}</strong> · +${crew * resolvedDef.garrison.speedBonusPerUnitPercent}% 移速 / +${crew * 20} 攻城`;
    } else if (first.kind === 'resource') {
      statusText = resolvedDef?.tags.includes('deep_fish') ? '派渔船右键捕鱼，满载后返回己方码头' :
        resolvedDef?.tags.includes('shore_fish') ? '渔船或村民可采集浅滩鱼群' : '右键派遣村民即可开始采集';
    } else if (aura && !statusText) {
      // The dossier fits the range and one effect; its role badge carries the full list.
      statusText = aura.split(' · ', 2).join(' · ');
    } else if (!statusText) {
      statusText = `<strong>${actionLabel}</strong>`;
    }

    const turretId = first.turretUpgrade ?? first.pendingTurretUpgrade;
    const tactics = resolvedDef ? tacticalChips(first, resolvedDef, snapshot, game.currentMap,
      turretId && registry.turretUpgrades.get(turretId)) : [];
    const portraitHtml = iconUrl
      ? `<img class="sel-portrait-img" src="${iconUrl}" alt="" />`
      : hudIcon(first.kind === 'building' ? 'home' : 'sword');

    setMarkup(selInspectorEl, `
      <div class="sel-portrait-frame">${portraitHtml}</div>
      <div class="sel-detail-col">
        <div class="sel-hp-row">
          <span>生命值</span>
          <strong>${first.hp} / ${first.maxHp}</strong>
        </div>
        <div class="hp-track"><div class="hp-fill ${hpCls}" style="width:${pct}%"></div></div>
        <div class="sel-stat-grid">${chips.join('')}</div>
        <div class="sel-status-line">${statusText}</div>
      </div>
      ${tactics.length ? `<div class="sel-tactics">${tactics.map(chip =>
        `<span class="stat-chip tactic-${chip.tone}" title="${chip.hint}">${chip.label}</span>`).join('')}</div>` : ''}
    `);

    const queue = first.productionQueue ?? [];
    const queueLabel = (q: (typeof queue)[number]) =>
      q.kind === 'unit'
        ? registry.entities.get(q.id)?.displayName ?? q.id
        : q.kind === 'tech'
          ? registry.techs.get(q.id)?.displayName ?? q.id
          : registry.ages.get(q.id as 'feudal')?.displayName ?? q.id;
    const queueIcon = (q: (typeof queue)[number]) => {
      if (q.kind !== 'unit') return hudIcon(q.kind === 'tech' ? 'research' : 'ageUp');
      const url = assets.getIconUrl(q.id, first.archStyle, first.age);
      return url ? `<img src="${url}" alt="" />` : hudIcon('sword');
    };
    const head = queue[0];
    const headPct = head ? Math.round((head.progressTicks / Math.max(1, head.totalTicks)) * 100) : 0;
    setMarkup(selQueueEl, head ? `
      <div class="queue-head">
        <span class="queue-icon">${queueIcon(head)}</span>
        <div class="queue-body">
          <div class="queue-row"><b>${queueLabel(head)}</b><span>${headPct}%</span></div>
          <div class="queue-track"><i style="width:${headPct}%"></i></div>
        </div>
      </div>
      ${queue.length > 1 ? `<div class="queue-rest"><small>等候</small>${queue.slice(1).map((q) => `<span class="queue-chip" title="${queueLabel(q)}">${queueIcon(q)}</span>`).join('')}</div>` : ''}` : '');
    setMarkup(selGridEl, '');
  } else {
    selTitleEl.textContent = '已选队伍';
    selSubEl.textContent = `${sel.length} 个目标`;
    selSubEl.title = '';
    selSubEl.className = 'faction-badge ally';
    setMarkup(selInspectorEl, '');
    setMarkup(selQueueEl, '');
    setMarkup(selGridEl, sel
      .map((u) => {
        const d = registry.entities.get(u.defId);
        const uIcon = assets.getIconUrl(u.defId, u.archStyle, u.age);
        const hpPct = Math.max(0, Math.min(100, Math.round((u.hp / Math.max(1, u.maxHp)) * 100)));
        return `
          <button class="unit-tile" data-eid="${u.id}" title="${d?.displayName ?? u.defId} (${u.hp}/${u.maxHp})">
            ${uIcon ? `<img src="${uIcon}" alt="" />` : hudIcon('sword')}
            <div class="unit-tile-hp"><div style="width:${hpPct}%"></div></div>
          </button>
        `;
      })
      .join(''));
  }
}
