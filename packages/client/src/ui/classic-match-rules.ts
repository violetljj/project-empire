import { AgeIdSchema, RevealModeSchema, StartingResourcesModeSchema } from '@empire/contracts';
import type { SimInitConfig } from '@empire/sim';

export type ClassicMatchRules = Required<Pick<SimInitConfig,
  'startingAge' | 'startingResourcesMode' | 'revealMode' | 'treatyMinutes' | 'seasonsEnabled'>>;

export function restoreClassicMatchRules(saved: Partial<ClassicMatchRules>): ClassicMatchRules {
  return {
    startingAge: AgeIdSchema.safeParse(saved.startingAge).data ?? 'dark',
    startingResourcesMode: StartingResourcesModeSchema.safeParse(saved.startingResourcesMode).data ?? 'standard',
    revealMode: RevealModeSchema.safeParse(saved.revealMode).data ?? 'normal',
    treatyMinutes: saved.treatyMinutes === 5 || saved.treatyMinutes === 10 ? saved.treatyMinutes : 0,
    seasonsEnabled: saved.seasonsEnabled === true,
  };
}

const fields = {
  startingAge: { label: '起始时代', options: { dark: '黑暗', feudal: '封建', castle: '城堡', imperial: '帝王' } },
  startingResourcesMode: { label: '起始资源', options: { standard: '标准', high: '富足', deathmatch: '死亡竞赛' } },
  revealMode: { label: '地图探索', options: { normal: '标准迷雾', explored: '已探索', visible: '全图可见' } },
  treatyMinutes: { label: '停战期', options: { 0: '关闭', 5: '5 分钟', 10: '10 分钟' } },
};
type RuleSelect = keyof typeof fields;
const selectKeys = Object.keys(fields) as RuleSelect[];

export function renderClassicMatchRules(): string {
  return `<fieldset class="lobby-field"><legend class="lobby-visually-hidden">进阶规则</legend>
    <div class="lobby-row-inline">${selectKeys.map(key => {
      const { label, options } = fields[key];
      return `<label class="lobby-field">${label}<select data-classic-rule="${key}">${Object.entries(options).map(
        ([value, name]) => `<option value="${value}">${name}</option>`,
      ).join('')}</select></label>`;
    }).join('')}</div>
    <label class="lobby-toggle" data-tip-title="动态四季循环" data-tip="战场按春霖/盛夏/金秋/霜冬轮转：金秋农田增产 +20%，霜冬浅滩封冻且野外部队受严寒减速"><input type="checkbox" id="lobby-dynamic-seasons"> 动态四季循环</label>
  </fieldset>`;
}

export function bindClassicMatchRules(root: HTMLElement, config: ClassicMatchRules): void {
  for (const key of selectKeys) {
    const select = root.querySelector<HTMLSelectElement>(`[data-classic-rule="${key}"]`)!;
    select.value = String(config[key]);
    select.addEventListener('change', () => {
      const value = key === 'treatyMinutes' ? Number(select.value) : select.value;
      Object.assign(config, restoreClassicMatchRules({ ...config, [key]: value }));
    });
  }
  const seasons = root.querySelector<HTMLInputElement>('#lobby-dynamic-seasons')!;
  seasons.checked = config.seasonsEnabled;
  seasons.addEventListener('change', () => { config.seasonsEnabled = seasons.checked; });
}
