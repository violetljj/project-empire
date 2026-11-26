import { AGE_ORDER, type AgeBranchDef, type AgeId, type PlayerHudState } from '@empire/contracts';
import { AGE_ROMAN, RESOURCE_ZH } from '../app/entity-presentation.js';
import { game, registry, sendCommand, showToast } from '../app/game-state.js';
import { campaignDialog } from './campaign-heraldry.js';
import { hudIcon } from './svg-icons.js';

const resources = ['food', 'wood', 'gold', 'stone'] as const;
let dialog: HTMLDialogElement | undefined;

export function ageAdvanceIssue(buildingId: number, targetAge: AgeId): string | undefined {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === snapshot.viewerPlayerId);
  if (!snapshot || !player || game.matchEnded || player.defeated) return '当前无法晋升时代';
  if (AGE_ORDER[AGE_ORDER.indexOf(player.age) + 1] !== targetAge) return '只能晋升至下一时代';
  const buildings = snapshot.entities.filter(e => e.ownerId === player.playerId && e.kind === 'building' &&
    e.action !== 'dead' && (e.constructionProgress ?? 1) >= 1);
  const town = buildings.find(b => b.id === buildingId);
  if (!town || !registry.getEntity(town.defId).production?.canAdvanceAge) return '需要一座已建成的城镇中心';
  if (buildings.some(b => b.productionQueue?.some(q => q.kind === 'age'))) return '正在晋升时代';
  const age = registry.getAge(targetAge);
  if (resources.some(r => player.resources[r] < age.advanceCost[r])) return '晋升资源不足';
  const current = buildings.map(b => registry.getEntity(b.defId)).filter(b => b.age === player.age);
  if (current.length < age.requiredPreviousAgeBuildings &&
      !(player.age === 'castle' && current.some(b => b.tags.includes('castle')))) {
    return `需要 ${age.requiredPreviousAgeBuildings} 座${registry.getAge(player.age).displayName}建筑（已建 ${current.length} 座）`;
  }
}

export function closeAgeBranchModal(): void {
  if (dialog?.open) dialog.close();
}

function branchCard(branch: AgeBranchDef, player: PlayerHudState, choose: () => void): HTMLButtonElement {
  const card = document.createElement('button');
  card.type = 'button';
  card.className = 'age-branch-card';
  card.dataset.branchId = branch.id;
  card.innerHTML = `<span class="branch-emblem">${hudIcon(branch.focus === 'economy' ? 'ecoTab' : 'milTab')}</span>
    <strong class="branch-name"></strong><span class="branch-subtitle"></span><span class="branch-description"></span>`;
  card.querySelector('.branch-name')!.textContent = branch.displayName;
  card.querySelector('.branch-subtitle')!.textContent = branch.subtitle;
  // Preserve authored benefits and break long descriptions at their clause boundaries.
  card.querySelector('.branch-description')!.textContent = branch.description.replaceAll('；', '；\n');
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
  card.addEventListener('click', choose);
  return card;
}

export function openAgeBranchModal(buildingId: number, targetAge: AgeId): void {
  const issue = ageAdvanceIssue(buildingId, targetAge);
  if (issue) { showToast(issue, 'warn'); return; }
  const snapshot = game.latestSnapshot!;
  const player = snapshot.players.find(p => p.playerId === snapshot.viewerPlayerId)!;
  const age = registry.getAge(targetAge);
  const choose = (branchId?: string) => {
    const issue = ageAdvanceIssue(buildingId, targetAge);
    closeAgeBranchModal();
    if (issue) { showToast(issue, 'warn'); return; }
    sendCommand({ type: 'advance_age', playerId: player.playerId, buildingId, targetAge, branchId });
  };
  if (age.branches.length < 2) { choose(age.branches[0]?.id); return; }
  dialog ??= campaignDialog('age-branch-modal', 'age-branch-title', closeAgeBranchModal);
  dialog.innerHTML = `<section class="campaign-book age-branch-book">
    <header class="campaign-header">
      <div class="campaign-heading"><span class="campaign-header-mark">${hudIcon('ageUp')}</span>
        <h2 id="age-branch-title">时代晋升抉择</h2></div>
      <button type="button" class="campaign-close" aria-label="取消晋升" title="取消晋升 · Esc">${hudIcon('close')}</button>
    </header>
    <div class="branch-terms"><strong class="branch-age"></strong><span class="branch-price"></span></div>
    <div class="age-branch-choices"></div></section>`;
  dialog.querySelector('.branch-age')!.textContent = `${AGE_ROMAN[targetAge]} · ${age.displayName}`;
  dialog.querySelector('.branch-price')!.textContent = resources.filter(r => age.advanceCost[r] > 0)
    .map(r => `${age.advanceCost[r]} ${RESOURCE_ZH[r]}`).join('　');
  dialog.querySelector('.campaign-close')!.addEventListener('click', closeAgeBranchModal);
  const choices = dialog.querySelector('.age-branch-choices')!;
  for (const branch of age.branches) choices.append(branchCard(branch, player, () => choose(branch.id)));
  if (!dialog.open) dialog.showModal();
  choices.querySelector('button')?.focus();
}
