import { AGE_ORDER, type AgeId } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

/**
 * 100% Data-Driven Civilization & 4-Age Tech Tree Modal.
 * Automatically reflects any new civilizations, units, buildings, techs, or DLC packs added to ContentRegistry.
 */
export class TechTreeModal {
  private readonly root: HTMLDivElement;
  private open = false;

  constructor(private readonly registry: ContentRegistry) {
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
    if (this.open) {
      this.hide();
    } else {
      this.show(civId, currentAge, researchedTechIds);
    }
  }

  show(civId: string, currentAge: AgeId, researchedTechIds: readonly string[]): void {
    this.open = true;
    const civ = this.registry.getCivilization(civId);
    const researchedSet = new Set(researchedTechIds);
    const curAgeIdx = AGE_ORDER.indexOf(currentAge);

    const uniqueUnit = this.registry.entities.get(civ.uniqueUnitId);
    const uniqueTechs = civ.uniqueTechIds
      .map((id) => this.registry.techs.get(id))
      .filter((t): t is NonNullable<typeof t> => Boolean(t));

    const ageColumnsHtml = AGE_ORDER.map((ageId, idx) => {
      const ageDef = this.registry.getAge(ageId);
      const unlocked = idx <= curAgeIdx;

      const buildings = Array.from(this.registry.entities.values()).filter(
        (e) => e.kind === 'building' && e.age === ageId && !civ.disabledEntityIds.includes(e.id),
      );
      const units = Array.from(this.registry.entities.values()).filter(
        (e) =>
          e.kind === 'unit' &&
          e.age === ageId &&
          !civ.disabledEntityIds.includes(e.id) &&
          (!e.tags.includes('unique') || e.id === civ.uniqueUnitId),
      );
      const techs = Array.from(this.registry.techs.values()).filter(
        (t) =>
          t.age === ageId &&
          !civ.disabledTechIds.includes(t.id) &&
          (!t.id.startsWith('ut_') || civ.uniqueTechIds.includes(t.id)),
      );

      const chip = (title: string, badge: string, extraCls = '') =>
        `<div class="tt-node ${extraCls}"><span class="tt-node-title">${title}</span><span class="tt-node-meta">${badge}</span></div>`;

      return `
        <div class="tt-col ${unlocked ? 'unlocked' : 'locked'}">
          <div class="tt-col-header">
            <span>${ageDef.displayName}</span>
            <span class="tt-badge">${unlocked ? '已解锁' : '未达到'}</span>
          </div>
          <div class="tt-section-label">建筑 (${buildings.length})</div>
          <div class="tt-list">
            ${buildings.map((b) => chip(b.displayName, `${b.footprint.tilesX ?? 2}×${b.footprint.tilesY ?? 2}`, 'node-bld')).join('')}
          </div>
          <div class="tt-section-label">兵种 (${units.length})</div>
          <div class="tt-list">
            ${units.map((u) => chip(u.displayName, u.id === civ.uniqueUnitId ? '文明专属' : `HP ${u.health?.maxHp ?? 0}`, u.id === civ.uniqueUnitId ? 'node-unique' : 'node-unit')).join('')}
          </div>
          <div class="tt-section-label">科技 (${techs.length})</div>
          <div class="tt-list">
            ${
              techs.length > 0
                ? techs
                    .map((t) =>
                      chip(
                        t.displayName,
                        researchedSet.has(t.id) ? '已研发 ✓' : t.id.startsWith('ut_') ? '独特科技' : '可研发',
                        researchedSet.has(t.id) ? 'node-done' : t.id.startsWith('ut_') ? 'node-unique' : 'node-tech',
                      ),
                    )
                    .join('')
                : '<div class="tt-empty">本时代无基础科技</div>'
            }
          </div>
        </div>
      `;
    }).join('');

    this.root.innerHTML = `
      <div class="tt-dialog">
        <div class="tt-header">
          <div>
            <h2>${civ.displayName} <span class="tt-en">${civ.englishName}</span></h2>
            <p class="tt-tagline">${civ.tagline} · 建筑风格：<code>${civ.archStyle}</code></p>
          </div>
          <button id="tt-close-btn" class="hud-chip primary">关闭 [Esc / T]</button>
        </div>
        <div class="tt-civ-banner">
          <div><strong>专属精锐兵种：</strong>${uniqueUnit?.displayName ?? civ.uniqueUnitId}</div>
          <div><strong>独特科技：</strong>${uniqueTechs.map((t) => `${t.displayName}（${t.description}）`).join('；')}</div>
        </div>
        <div class="tt-columns">${ageColumnsHtml}</div>
      </div>
    `;

    this.root.querySelector('#tt-close-btn')?.addEventListener('click', () => this.hide());
    this.root.classList.remove('hidden');
  }
}
