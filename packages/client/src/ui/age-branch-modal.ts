import { AGE_ORDER, type AgeBranchDef, type AgeId, type EntityDef, type PlayerHudState } from '@empire/contracts';
import { AGE_ROMAN, RESOURCE_ZH } from '../app/entity-presentation.js';
import { game, registry, sendCommand, setAttackOrder, setFlareMode, showToast } from '../app/game-state.js';
import { campaignDialog, summarizeBuildingAura } from './campaign-heraldry.js';
import { generatedUiArt } from './generated-ui-art.js';
import { fieldProductionIconMarkup } from './production-icon.js';
import { hudIcon } from './svg-icons.js';
import './age-branch.css';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
let dialog: HTMLDialogElement | undefined;

export function ageAdvanceIssue(buildingId: number, targetAge: AgeId, landmark?: EntityDef): string | undefined {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === snapshot.viewerPlayerId);
  if (!snapshot || !player || game.matchEnded || player.defeated) return '当前无法晋升时代';
  if (AGE_ORDER[AGE_ORDER.indexOf(player.age) + 1] !== targetAge) return '只能晋升至下一时代';
  const buildings = snapshot.entities.filter(e => e.ownerId === player.playerId && e.kind === 'building' &&
    e.action !== 'dead' && e.hp > 0);
  const complete = buildings.filter(b => (b.constructionProgress ?? 1) >= 1);
  const town = complete.find(b => b.id === buildingId);
  if (!town || !registry.getEntity(town.defId).production?.canAdvanceAge) return '需要一座已建成的城镇中心';
  if (buildings.some(b => ((b.constructionProgress ?? 1) < 1 && b.landmarkAgeTarget) ||
      b.productionQueue?.some(q => q.kind === 'age'))) return '正在晋升时代';
  if (landmark && registry.getCivilization(player.civId).disabledEntityIds.includes(landmark.id)) return '本文明无法兴建该地标';
  const age = registry.getAge(targetAge);
  if (resources.some(r => player.resources[r] < age.advanceCost[r])) return '晋升资源不足';
  const current = complete.map(b => registry.getEntity(b.defId)).filter(b => b.age === player.age);
  const castleShortcut = !landmark && player.age === 'castle' && current.some(b => b.tags.includes('castle'));
  if (current.length < age.requiredPreviousAgeBuildings && !castleShortcut) {
    return `需要 ${age.requiredPreviousAgeBuildings} 座${registry.getAge(player.age).displayName}建筑（已建 ${current.length} 座）`;
  }
}

export function closeAgeBranchModal(): void {
  if (dialog?.open) dialog.close();
}

function branchCard(branch: AgeBranchDef, player: PlayerHudState, buildingId: number, targetAge: AgeId,
                    choose: (branchId: string, landmark?: EntityDef) => void): HTMLElement {
  const card = document.createElement('article');
  card.className = 'age-branch-card';
  card.dataset.branchId = branch.id;
  card.innerHTML = `<div class="branch-head">
      <span class="branch-emblem">${generatedUiArt('policy', branch.focus === 'economy' ? 'granary' : 'armament')}</span>
      <div class="branch-titles"><strong class="branch-name"></strong><span class="branch-subtitle"></span></div>
    </div>
    <ul class="branch-benefits"></ul>`;
  card.querySelector('.branch-name')!.textContent = branch.displayName;
  card.querySelector('.branch-subtitle')!.textContent = branch.subtitle;
  const landmark = branch.landmarkBuildingId ? registry.getEntity(branch.landmarkBuildingId) : undefined;
  const benefitsText = landmark ? branch.description.replace(`可选址兴建地标「${landmark.displayName}」。`, '') : branch.description;
  const benefitsList = card.querySelector('.branch-benefits')!;
  for (const part of benefitsText.split(/[；;]/).map(s => s.trim().replace(/[。.]$/, '')).filter(Boolean)) {
    const li = document.createElement('li');
    li.textContent = part;
    benefitsList.append(li);
  }
  const civ = registry.getCivilization(player.civId);
  if (branch.fallbackUnitDefId && branch.grantUnits.some(u => civ.disabledEntityIds.includes(u.defId))) {
    const reinforcement = document.createElement('span');
    reinforcement.className = 'branch-fallback';
    reinforcement.textContent = '本文明增援 · ' + branch.grantUnits.map(({ defId, count }) => {
      const id = civ.disabledEntityIds.includes(defId) ? branch.fallbackUnitDefId! : defId;
      return `${registry.getEntity(id).displayName} ×${count}`;
    }).join('、');
    card.append(reinforcement);
  }
  const footer = document.createElement('footer');
  footer.className = 'branch-actions';
  if (landmark) {
    const box = document.createElement('div');
    box.className = 'branch-landmark-box';
    const head = document.createElement('div');
    head.className = 'branch-landmark-head';
    head.innerHTML = fieldProductionIconMarkup({ kind: 'building', id: landmark.id });
    const title = document.createElement('strong');
    title.textContent = landmark.displayName;
    const tag = document.createElement('span');
    tag.className = 'branch-landmark-tag';
    tag.textContent = '时代地标';
    head.append(title, tag);
    box.append(head);
    if (landmark.buildingAura) {
      const aura = document.createElement('p');
      aura.className = 'branch-aura';
      aura.textContent = summarizeBuildingAura(landmark.buildingAura, registry);
      box.append(aura);
    }
    footer.append(box);
    const place = document.createElement('button');
    place.type = 'button';
    place.dataset.action = 'landmark';
    place.textContent = '选址兴建';
    const issue = ageAdvanceIssue(buildingId, targetAge, landmark);
    place.disabled = !!issue;
    if (issue) {
      const note = document.createElement('p');
      note.className = 'branch-issue';
      note.id = `branch-issue-${branch.id}`;
      note.textContent = issue;
      place.setAttribute('aria-describedby', note.id);
      place.title = issue;
      box.append(note);
    } else {
      place.dataset.tipTitle = `兴建「${landmark.displayName}」`;
      place.dataset.tip = '在地图选址，村民建成地标后晋升时代并永久保留地标光环';
    }
    place.addEventListener('click', () => choose(branch.id, landmark));
    footer.append(place);
  }
  const quick = document.createElement('button');
  quick.type = 'button';
  quick.dataset.action = 'quick';
  quick.textContent = '城镇中心直升';
  quick.dataset.tipTitle = '城镇中心直升';
  quick.dataset.tip = '无需额外建造地标，直接在城镇中心研发完成晋升';
  quick.addEventListener('click', () => choose(branch.id));
  footer.append(quick);
  card.append(footer);
  return card;
}

export function openAgeBranchModal(buildingId: number, targetAge: AgeId): void {
  const issue = ageAdvanceIssue(buildingId, targetAge);
  if (issue) { showToast(issue, 'warn'); return; }
  const snapshot = game.latestSnapshot!;
  const player = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId)!;
  const age = registry.getAge(targetAge);
  const choose = (branchId?: string, landmark?: EntityDef) => {
    const issue = ageAdvanceIssue(buildingId, targetAge, landmark);
    closeAgeBranchModal();
    if (issue) { showToast(issue, 'warn'); return; }
    const advance = { type: 'advance_age' as const, playerId: player.playerId, buildingId, targetAge, branchId };
    setFlareMode(false);
    setAttackOrder(null);
    game.world?.updateBuildGhost(0, 0, 1, 1, false);
    if (landmark) {
      game.pendingPlacement = { defId: landmark.id, advance };
      showToast(`为${landmark.displayName}选址 · 左键兴建，Shift 点选村民，右键或 Esc 取消`);
    } else {
      game.pendingBuildDefId = null;
      sendCommand(advance);
    }
  };
  if (age.branches.length < 2 && !age.branches[0]?.landmarkBuildingId) { choose(age.branches[0]?.id); return; }
  dialog ??= campaignDialog('age-branch-modal', 'age-branch-title', closeAgeBranchModal);
  dialog.innerHTML = `<section class="campaign-book age-branch-book">
    <header class="campaign-header">
      <div class="campaign-heading"><span class="campaign-header-mark">${targetAge === 'castle'
        ? generatedUiArt('policy', 'bastion') : fieldProductionIconMarkup({ kind: 'age', id: targetAge })}</span>
        <h2 id="age-branch-title"></h2></div>
      <button type="button" class="campaign-close" aria-label="取消晋升" data-tip-title="取消晋升" data-tip-key="Esc">${hudIcon('close')}</button>
    </header>
    <div class="branch-terms"><div class="branch-cost"><span>晋升费用</span><span class="branch-price"></span></div></div>
    <div class="age-branch-choices"></div></section>`;
  dialog.querySelector('#age-branch-title')!.textContent = `${AGE_ROMAN[targetAge]} · 晋升至${age.displayName}`;
  dialog.querySelector('.branch-price')!.innerHTML = resources.filter(r => age.advanceCost[r] > 0)
    .map(r => `<span class="cost-item" data-resource="${r}">${hudIcon(r)}<b>${age.advanceCost[r]}</b><i>${RESOURCE_ZH[r]}</i></span>`).join('');
  dialog.querySelector('.campaign-close')!.addEventListener('click', closeAgeBranchModal);
  const choices = dialog.querySelector('.age-branch-choices')!;
  for (const branch of age.branches) choices.append(branchCard(branch, player, buildingId, targetAge, choose));
  if (!dialog.open) {
    dialog.tabIndex = -1;
    dialog.showModal();
    dialog.focus({ preventScroll: true });
  }
}
