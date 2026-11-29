import { GAIA_PLAYER_ID, MILLI_TILE, SIM_TPS, type EntityDef, type EntityRenderState, type HeroicDossier, type PlayerHudState } from '@empire/contracts';
import { hudIcon } from '../ui/svg-icons.js';
import { seatCapacity } from '../ui/garrison-capacity.js';
import { buildingProjects } from '../ui/production-strip.js';
import { bindProductionIconFallback, productionIconMarkup, productionName, resolveProductionIcon, type ProductionSubject } from '../ui/production-icon.js';
import type { ClientBattleSnapshot } from '../worker/sim.worker.js';
import { summarizeBuildingAura } from '../ui/campaign-heraldry.js';
import { formatMatchTime } from '../ui/postmatch-charts.js';
import { assets, game, getSelectedEntities, registry, sendCommand, sound } from './game-state.js';
import { invalidateCommands } from './command-panel.js';
import { updateHud } from './hud-controller.js';
import { ACTION_ZH, RESOURCE_ZH, roleName, stationOwner, strategicStatus } from './entity-presentation.js';
import { describeUnitRole, weaponStats, tacticalChips } from './selection-tactics.js';
import '../ui/tactical-chips.css';

const selTitleEl = document.getElementById('sel-title')!;
const selSubEl = document.getElementById('sel-sub')!;
const selInspectorEl = document.getElementById('sel-inspector')!;
const selQueueEl = document.getElementById('sel-queue')!;
const selGridEl = document.getElementById('sel-grid')!;
bindProductionIconFallback(selQueueEl);
bindProductionIconFallback(selInspectorEl);

const researchSites = new Set([...registry.techs.values()].flatMap(tech => tech.researchedAtIds));

let inspectedDef: { id: string; packIds: readonly string[]; owner: PlayerHudState; def: EntityDef } | undefined;

function sameModifiers(a: PlayerHudState, b: PlayerHudState): boolean {
  if (a.playerId !== b.playerId || a.civId !== b.civId || a.age !== b.age ||
      a.economicPolicyId !== b.economicPolicyId || a.doctrineId !== b.doctrineId ||
      a.researchedTechIds.length !== b.researchedTechIds.length) return false;
  for (let i = 0; i < a.researchedTechIds.length; i++) {
    if (a.researchedTechIds[i] !== b.researchedTechIds[i]) return false;
  }
  for (const age in a.chosenAgeBranches) {
    if (a.chosenAgeBranches[age] !== b.chosenAgeBranches?.[age]) return false;
  }
  for (const age in b.chosenAgeBranches) {
    if (a.chosenAgeBranches?.[age] === undefined) return false;
  }
  return true;
}

function resolveInspectedDef(id: string, owner: PlayerHudState): EntityDef {
  if (inspectedDef?.id === id && inspectedDef.packIds === registry.packIds && sameModifiers(inspectedDef.owner, owner)) {
    return inspectedDef.def;
  }
  const def = registry.resolveEntityDef(id, owner.civId, owner.age, new Set(owner.researchedTechIds),
    new Set(Object.values(owner.chosenAgeBranches ?? {})), owner.economicPolicyId, owner.doctrineId);
  inspectedDef = { id, packIds: registry.packIds, owner: { ...owner, researchedTechIds: [...owner.researchedTechIds],
    chosenAgeBranches: { ...owner.chosenAgeBranches } }, def };
  return def;
}

function updateHeading(title: string, subtitle: string, badgeClass: string): void {
  if (selTitleEl.textContent !== title) selTitleEl.textContent = title;
  if (selSubEl.textContent !== subtitle) selSubEl.textContent = subtitle;
  if (selSubEl.className !== badgeClass) selSubEl.className = badgeClass;
  selSubEl.removeAttribute('title');
}

function hasProduction(def: EntityDef | undefined): boolean {
  const production = def?.production;
  return Boolean(production?.trainableIds.length || production?.researchableIds.length || production?.canAdvanceAge ||
    (def && researchSites.has(def.id)));
}

const actionTone: Partial<Record<EntityRenderState['action'], string>> = {
  gathering: 'work', returning: 'work', trading: 'work', moving: 'march', building: 'march',
  repairing: 'march', attacking: 'combat', idle: 'idle',
};

function canCancelQueue(building: EntityRenderState, viewer: number): boolean {
  return !game.readOnly && !game.matchEnded && viewer === game.localPlayerId &&
    building.ownerId === viewer && building.kind === 'building';
}

function healthDetail(entity: EntityRenderState): string {
  const { hp, maxHp } = entity;
  const pct = Math.max(0, Math.min(100, Math.round(hp * 100 / Math.max(1, maxHp))));
  const tone = pct > 55 ? '' : pct > 28 ? 'warn' : 'crit';
  if (entity.kind === 'building') {
    if (hp >= maxHp) return '';
    return `<div class="sel-durability ${tone}" data-tip-title="建筑耐久" data-tip-meta="剩余 ${pct}%">
      <span>耐久</span><strong>${hp} / ${maxHp}</strong></div>`;
  }
  return `<div class="sel-durability ${tone}" data-tip-title="生命值" data-tip-meta="${hp} / ${maxHp}（${pct}%）">
    <span>生命</span><strong>${hp < maxHp ? hp + ' / ' + maxHp : hp}</strong></div>`;
}

function heroicScroll(dossier: HeroicDossier): string {
  const escape = (value: string) => value.replaceAll('&', '&amp;').replaceAll('"', '&quot;')
    .replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const deeds = [...dossier.deeds].sort((a, b) => b.tick - a.tick).slice(0, 3);
  return `<section class="sel-heroic-scroll" aria-label="功勋档案"
    style="grid-column:1/-1;min-width:0;max-width:100%;box-sizing:border-box;border-inline-start:2px solid var(--gold);padding-inline-start:6px;overflow-wrap:anywhere;font:11px/1.4 var(--font-sans)">
    <strong style="color:var(--gold-hi)">${escape(dossier.title)}</strong>
    <div>历战 ${dossier.battles} 场 · 斩敌 ${dossier.kills}</div>
    ${deeds.length ? `<ol aria-label="最近战绩" style="max-height:3em;overflow:auto;margin:2px 0 0;padding:0;list-style:none;scrollbar-width:thin;color:var(--ivory-dim)">${deeds.map(deed =>
      `<li data-tip-title="${escape(deed.title)}" data-tip="${escape(deed.detail)}"><time>${formatMatchTime(deed.tick)}</time> ${escape(deed.title)}</li>`).join('')}</ol>` : ''}
  </section>`;
}

selQueueEl.addEventListener('click', event => {
  const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-cancel-queue-index]') : null;
  const snapshot = game.latestSnapshot;
  if (!button || !snapshot || game.selectedIds.size !== 1) return;
  const building = getSelectedEntities()[0];
  const queueIndex = Number(button.dataset.cancelQueueIndex);
  const item = building?.productionQueue?.[queueIndex];
  if (!building || !canCancelQueue(building, snapshot.viewerPlayerId) || !item ||
      building.id !== Number(button.dataset.buildingId) || item.id !== button.dataset.queueItem || item.kind !== button.dataset.queueKind) return;
  sendCommand({ type: 'cancel_train', playerId: building.ownerId, buildingId: building.id, queueIndex });
  sound.playDepositResource();
});

selGridEl.addEventListener('click', event => {
  const chip = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-filter-def]') : null;
  if (!chip) return;
  const members = game.focusedSubgroup?.()?.members ?? getSelectedEntities();
  game.clearSubgroupFocus?.();
  game.selectedIds.clear();
  for (const entity of members) {
    if (event.shiftKey !== (entity.defId === chip.dataset.filterDef)) game.selectedIds.add(entity.id);
  }
  invalidateCommands();
  updateHud();
});

export function renderSelectionDetails(sel: EntityRenderState[], p0: PlayerHudState, snapshot: ClientBattleSnapshot,
  setMarkup: (el: HTMLElement, html: string) => void): void {
  const first = sel[0]!;
  const def = registry.entities.get(first.defId);

  const focus = game.focusedSubgroup?.();
  const queued = sel.reduce((n, e) => Math.max(n, e.queuedWaypoints?.length ?? 0), 0);
  const queueHint = queued ? `排队 +${queued} 项` : '';

  if (sel.length === 1 && !focus) {
    if (selInspectorEl.dataset.kind !== first.kind) selInspectorEl.dataset.kind = first.kind;
    delete selGridEl.dataset.kind;
    const isUnit = first.kind === 'unit';
    const owner = snapshot.players.find(p => p.playerId === first.ownerId);
    const resolvedDef = owner ? resolveInspectedDef(first.defId, owner) : def;
    const iconUrl = assets.getIconUrl(first.defId, first.archStyle, first.age);
    const ownerId = resolvedDef?.isTradeWaystation ? first.waystationOwnerId ?? GAIA_PLAYER_ID : first.ownerId;
    const other = ownerId !== p0.playerId && ownerId !== GAIA_PLAYER_ID;
    const stance = other ? p0.diplomacy?.[ownerId] : undefined;
    const faction = other ? { ally: '盟方', neutral: '中立', enemy: '敌方' }[stance ?? 'enemy'] : '';
    const role = roleName(resolvedDef, first);
    const aura = resolvedDef?.buildingAura && summarizeBuildingAura(resolvedDef.buildingAura, registry);
    const rank = ['', '★ 老兵', '★★ 百战统领', '★★★ 王牌老兵'][first.veteranRank ?? 0];
    const subtitle = resolvedDef?.isTradeWaystation ? stationOwner(first, snapshot)
      : (faction ? `${faction} · ` : '') + (rank || role);
    updateHeading(resolvedDef?.displayName ?? first.defId, subtitle,
      `faction-badge ${faction === '敌方' ? 'enemy' : 'ally'}${first.veteranRank === 3 ? ' ace' : ''}`);
    if (selSubEl.dataset.tipTitle !== role) selSubEl.dataset.tipTitle = role;
    if (selSubEl.dataset.tip !== (aura ?? '')) selSubEl.dataset.tip = aura ?? '';

    const actionLabel = ACTION_ZH[first.action] ?? first.action;

    const chips: string[] = [];
    const statLabel = (label: string) => first.kind === 'building' || isUnit ? `<small class="stat-label">${label}</small>` : '';
    const primaryWeapon = resolvedDef?.combat?.weapons[0];
    if (primaryWeapon) {
      const { base, bonusLabels, description, range } = weaponStats(primaryWeapon);
      chips.push(`<span class="stat-chip" data-tip-title="攻击力" data-tip="${description}">${hudIcon('statAtk')}${statLabel('攻击')}<span>${base}${bonusLabels.length ? '<sup class="atk-bonus" aria-hidden="true">+</sup>' : ''}</span></span>`);
      if (range) chips.push(`<span class="stat-chip" data-tip-title="射程" data-tip="基础攻击射程 ${range} 格">${hudIcon('statRange')}${statLabel('射程')}<span>${range}</span></span>`);
    }
    if (resolvedDef?.health && first.kind !== 'resource') {
      const mArm = resolvedDef.health.armorByClass.melee ?? 0;
      const pArm = resolvedDef.health.armorByClass.pierce ?? 0;
      chips.push(`<span class="stat-chip" data-tip-title="护甲" data-tip="近战护甲 ${mArm} · 远程护甲 ${pArm}">${hudIcon('shield')}${statLabel('护甲')}<span>${mArm}/${pArm}</span></span>`);
    }
    if (resolvedDef?.locomotion) {
      const tilesPerSec = ((resolvedDef.locomotion.speedMilliPerTick * SIM_TPS) / MILLI_TILE).toFixed(1);
      chips.push(`<span class="stat-chip" data-tip-title="移动速度" data-tip="${tilesPerSec} 格 / 秒">${hudIcon('speed')}${statLabel('移速')}<span>${tilesPerSec}</span></span>`);
    }
    if (first.resourceRemaining !== undefined) {
      const resType = resolvedDef?.resourceNode?.resourceType;
      const resName = resType ? RESOURCE_ZH[resType] ?? resType : '资源';
      const resIcon = resType && (resType === 'food' || resType === 'wood' || resType === 'gold' || resType === 'stone') ? resType : 'carry';
      chips.push(`<span class="stat-chip" data-tip-title="剩余储量" data-tip="当前资源点剩余 ${first.resourceRemaining} ${resName}">${hudIcon(resIcon)}<span>${first.resourceRemaining}</span></span>`);
    }
    if (resolvedDef?.tags.includes('rich_resource')) {
      chips.push(`<span class="stat-chip rich-vein" data-tip-title="富矿脉" data-tip="采集速率提升至 ${resolvedDef.gatherRateMultiplierPct ?? 100}%">${hudIcon('techMining', 'hud-svg', 'selection-vein')}${resolvedDef.gatherRateMultiplierPct ?? 100}%</span>`);
    }
    if (first.influenceBonusPct) {
      chips.push(`<span class="stat-chip" data-tip-title="协同加成" data-tip="受周边文明建筑影响，效率提升 +${first.influenceBonusPct}%">${hudIcon('boltSmall', 'hud-svg', 'selection-influence')}+${first.influenceBonusPct}%</span>`);
    }
    let carry = '';
    if (isUnit && resolvedDef?.gatherer) {
      const amount = first.carryAmount ?? 0;
      const capacity = resolvedDef.gatherer.carryCapacity;
      const resource = first.carryType && amount > 0 ? ` ${RESOURCE_ZH[first.carryType] ?? first.carryType}` : '';
      const full = amount >= capacity;
      carry = `<span class="stat-chip" data-stat="carry" data-tip-title="负重" data-tip="单趟最多携带 ${capacity}，返回经济建筑交纳">
        <meter aria-label="负重" min="0" max="${capacity}" value="${amount}" style="width:1.6em"><span>${amount}${resource}</span></meter>
        <span>${amount} / ${capacity}${resource}</span>${full ? '<strong>满载</strong>' : ''}</span>`;
    } else if (first.carryAmount && first.carryAmount > 0 && first.carryType) {
      const resName = RESOURCE_ZH[first.carryType] ?? first.carryType;
      carry = `<span class="stat-chip" data-stat="carry" data-tip-title="当前携带" data-tip="携带 ${first.carryAmount} ${resName}，返回经济建筑交纳">${hudIcon('carry')}<span>${first.carryAmount} ${resName}</span></span>`;
      if (!isUnit) chips.push(carry);
    }

    let statusText = strategicStatus(resolvedDef, first, snapshot);
    let tone = first.kind === 'unit' ? actionTone[first.action] : undefined;
    if (first.constructionProgress !== undefined && first.constructionProgress < 1) {
      const target = first.landmarkAgeTarget && registry.ages.get(first.landmarkAgeTarget);
      const action = target ? `升至${target.displayName}` : '建造进度';
      statusText = `${action}：<strong>${Math.round(first.constructionProgress * 100)}%</strong>`;
      tone = 'march';
    } else if (resolvedDef?.resourceNode?.isFarm && first.maxGatherers !== undefined) {
      const count = first.activeGatherers ?? 0;
      statusText = `<strong>${count ? '耕作中' : '空闲农田'} (${count}/${first.maxGatherers})</strong>`;
      tone = count ? 'work' : 'idle';
    } else if (resolvedDef?.garrison && resolvedDef.tags.includes('transport')) {
      const capacity = seatCapacity(first);
      statusText = `<strong>载员 ${first.garrisonCount ?? 0} / ${capacity}</strong> · ${first.garrisonCount ? '右键海岸登陆' : '可接载陆军'}`;
    } else if (first.kind === 'unit' && resolvedDef?.garrison?.speedBonusPerUnitPercent) {
      const crew = first.garrisonCount ?? 0;
      statusText = `<strong>进驻 ${crew}/${seatCapacity(first)}</strong> · +${crew * resolvedDef.garrison.speedBonusPerUnitPercent}% 移速 / +${crew * 20} 攻城`;
    } else if (first.kind === 'resource') {
      statusText = resolvedDef?.tags.includes('deep_fish') ? '派渔船右键捕鱼，满载后返回己方码头' :
        resolvedDef?.tags.includes('shore_fish') ? '渔船或村民可采集浅滩鱼群' : '右键派遣村民即可开始采集';
    } else if (aura && !statusText) {
      // The dossier fits the range and one effect; its role badge carries the full list.
      statusText = aura.split(' · ', 2).join(' · ');
    } else if (!isUnit && !statusText && first.action !== 'idle') {
      statusText = `<strong>${actionLabel}</strong>`;
    }
    // Trade status already includes its current action and cargo.
    if (isUnit && !resolvedDef?.tags.includes('trade')) {
      statusText = `<strong>${actionLabel}</strong>` + (statusText ? ` · ${statusText}` : '');
    }
    const idleVillager = isUnit && first.action === 'idle' && resolvedDef?.tags.includes('villager') &&
      first.ownerId === game.localPlayerId && first.ownerId === snapshot.viewerPlayerId && !game.readOnly && !game.matchEnded;
    const hint = idleVillager ? '<span class="sel-order-hint">右键资源开始采集</span>' : '';
    if (queueHint && isUnit) statusText += ' · ' + queueHint;
    const statusLine = statusText ? `<div class="sel-status-line"${tone ? ` data-tone="${tone}"` : ''}>${statusText}</div>` : '';
    const turretId = first.turretUpgrade ?? first.pendingTurretUpgrade;
    const tactics = resolvedDef ? tacticalChips(first, resolvedDef, snapshot, game.currentMap,
      turretId && registry.turretUpgrades.get(turretId)) : [];
    const portraitHtml = productionIconMarkup({ url: iconUrl, glyph: first.kind === 'building' ? 'home' : 'sword' }, 'sel-portrait-img', 'selection-portrait');
    const fieldRole = isUnit && owner && resolvedDef ? describeUnitRole(resolvedDef) : undefined;
    const dossier = snapshot.heroicDossiers?.find(record => record.entityId === first.id && record.ownerId === first.ownerId);
    const scroll = dossier ? heroicScroll(dossier) : '';

    setMarkup(selInspectorEl, `
      <div class="sel-portrait-frame"${dossier && !isUnit ? ' style="max-width:60px"' : ''}>${portraitHtml}</div>
      <div class="sel-detail-col">
        ${fieldRole ? `<span class="sel-role-line" tabindex="0" style="color:var(--gold-hi);font-size:11px;line-height:1.25"
          data-tip-title="${fieldRole.headline}" data-tip-meta="${resolvedDef?.tags.includes('military') ? '擅长对抗' : '擅长应对'}：${fieldRole.strongAgainst}"
          data-tip="需要小心：${fieldRole.watchFor}&#10;使用建议：${fieldRole.advice}">${fieldRole.headline}</span>` : ''}
        ${healthDetail(first)}
        <div class="sel-stat-grid"${dossier && isUnit ? ' style="grid-template-columns:repeat(auto-fit,minmax(min(96px,100%),1fr))"' : ''}>${chips.join('')}</div>
        ${isUnit ? '' : statusLine}
        ${isUnit ? '' : scroll}
      </div>
      ${tactics.length ? `<div class="sel-tactics">${tactics.map(chip =>
        `<span class="stat-chip tactic-${chip.tone}" data-tip-title="${chip.label}" data-tip="${chip.hint}">${chip.icon ? hudIcon(chip.icon, 'hud-svg', 'status-' + chip.icon) : ''}${chip.label}</span>`).join('')}</div>` : ''}
      ${isUnit ? `<div class="sel-unit-order"><span class="sel-order-label">当前任务</span>${statusLine}${carry}${hint}</div>` : ''}
      ${isUnit ? scroll : ''}
    `);

    const queue = first.productionQueue ?? [];
    const queueIcon = (job: ProductionSubject, slot: string) =>
      productionIconMarkup(resolveProductionIcon(job, first.archStyle, first.age), '', 'selection-queue-' + slot);
    const head = queue[0];
    const cancel = canCancelQueue(first, snapshot.viewerPlayerId);
    const headTag = cancel ? 'button' : 'div';
    const chipTag = cancel ? 'button' : 'span';
    const queueAttributes = (item: (typeof queue)[number], index: number) => cancel
      ? `type="button" data-cancel-queue-index="${index}" data-building-id="${first.id}" data-queue-item="${item.id}" data-queue-kind="${item.kind}" aria-label="取消${productionName(item)}" data-tip-title="${productionName(item)}" data-tip="点击取消"`
      : `data-tip-title="${productionName(item)}"`;
    const row = (job: ProductionSubject, slot: string, tag: string, attrs: string) => `
      <${tag} class="queue-head" ${attrs}>
        <span class="queue-icon">${queueIcon(job, slot)}</span>
        <span class="queue-body">
          <span class="queue-row"><b>${productionName(job)}</b><span></span></span>
          <span class="queue-track"><i></i></span>
        </span>
      </${tag}>`;
    const projects = buildingProjects(first);
    const current = head ? row(head, '0', headTag, queueAttributes(head, 0)) : '';
    const waiting = queue.length > 1 ? `<div class="queue-rest"><small>等候</small>${queue.slice(1).map((job, i) =>
      `<${chipTag} class="queue-chip" ${queueAttributes(job, i + 1)}>${queueIcon(job, String(i + 1))}</${chipTag}>`).join('')}</div>` : '';
    const idle = !head && !projects.length && cancel && first.action !== 'dead' && (first.constructionProgress ?? 1) >= 1 &&
      hasProduction(resolvedDef);
    setMarkup(selQueueEl, idle ? '<span class="queue-idle">队列空闲</span>' :
      current + waiting + projects.map(job => row(job, job.kind, 'div', '')).join(''));
    const updateProgress = (container: HTMLElement, fraction: number) => {
      const progress = Math.round(fraction * 100) + '%';
      const value = container.querySelector('.queue-row > span')!;
      if (value.textContent !== progress) {
        value.textContent = progress;
        container.querySelector<HTMLElement>('.queue-track > i')!.style.width = progress;
      }
    };
    if (head) updateProgress(selQueueEl, head.progressTicks / Math.max(1, head.totalTicks));
    if (projects.length) {
      const rows = selQueueEl.querySelectorAll<HTMLElement>('.queue-head');
      projects.forEach((project, i) => updateProgress(rows[i + (head ? 1 : 0)]!, project.progress));
    }
    setMarkup(selGridEl, '');
  } else {
    delete selInspectorEl.dataset.kind;
    const buildings = sel.every(entity => entity.kind === 'building');
    const kind = buildings ? 'buildings' : 'group';
    if (selGridEl.dataset.kind !== kind) selGridEl.dataset.kind = kind;
    updateHeading(buildings ? '已选建筑' : '已选队伍',
      buildings ? `${sel.length} 座` : [focus ? `${registry.getEntity(focus.defId).displayName} · ${sel.length}/${focus.members.length}` :
        `${sel.length} 个目标`, queueHint].filter(Boolean).join(' · '), 'faction-badge ally');
    delete selSubEl.dataset.tipTitle;
    delete selSubEl.dataset.tip;
    setMarkup(selInspectorEl, '');
    setMarkup(selQueueEl, '');
    const counts = new Map<string, number>();
    for (const entity of focus?.members ?? sel) counts.set(entity.defId, (counts.get(entity.defId) ?? 0) + 1);
    const filters = counts.size > 1 ? `<div class="sel-type-filters" role="group" aria-label="按兵种筛选">${Array.from(counts, ([id, count]) =>
      `<button type="button" class="sel-type-chip" data-filter-def="${id}" aria-pressed="${focus?.defId === id}" data-tip="点击仅选该类，Shift 点击移出该类">${registry.entities.get(id)?.displayName ?? id} ×${count}</button>`).join('')}</div>` : '';
    setMarkup(selGridEl, filters + sel
      .map((u, i) => {
        const d = registry.entities.get(u.defId);
        const name = d?.displayName ?? u.defId;
        const uIcon = assets.getIconUrl(u.defId, u.archStyle, u.age);
        const label = buildings && counts.get(u.defId)! > 1 ? `${name} ${i + 1}` : name;
        const showLoad = buildings && canCancelQueue(u, snapshot.viewerPlayerId) && (u.constructionProgress ?? 1) >= 1 &&
          u.action !== 'dead' && hasProduction(d);
        return `
          <button type="button" class="unit-tile" data-eid="${u.id}" data-tip-title="${label}" aria-label="${label}">
            ${uIcon ? `<img src="${uIcon}" alt="" />` : hudIcon('sword')}
            ${buildings ? `<span class="sel-building-name">${label}</span>` : ''}
            ${showLoad ? '<small class="sel-building-load"></small>' : ''}
            ${u.kind === 'building' ? '' : '<div class="unit-tile-hp"><div></div></div>'}
          </button>
        `;
      })
      .join(''));
    selGridEl.querySelectorAll<HTMLElement>('.unit-tile').forEach((tile, i) => {
      const u = sel[i]!;
      const load = buildings && tile.querySelector('.sel-building-load');
      if (load) {
        const count = u.productionQueue?.length ?? 0;
        const queue = count ? `排队 ${count}` : u.pendingTurretUpgrade ? '炮塔改装中' : '队列空闲';
        if (load.textContent !== queue) {
          load.textContent = queue;
          tile.setAttribute('aria-label', `${tile.dataset.tipTitle}，${queue}`);
        }
      }
      const label = `${u.kind === 'building' ? '耐久' : '生命'} ${u.hp} / ${u.maxHp}`;
      if (tile.dataset.tipMeta === label) return;
      tile.dataset.tipMeta = label;
      if (u.kind === 'building') return;
      const pct = Math.max(0, Math.min(100, 100*u.hp/Math.max(1,u.maxHp)));
      const fill = tile.querySelector<HTMLElement>('.unit-tile-hp > div')!;
      fill.style.width = `${pct}%`;
      fill.className = pct <= 28 ? 'crit' : pct <= 55 ? 'warn' : '';
    });
  }
}
