import type { AlliedFlareView, EntityDef, PlayerView, ResourceType } from '@empire/contracts';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { StrategyPlan } from './strategic-director.js';

const names = { food: '粮食', wood: '木材', gold: '黄金', stone: '石料' } as const;
type Arms = [number, number, number, number];

function arm(def?: EntityDef): number {
  if (def?.tags.includes('siege')) return 3;
  if (def?.tags.includes('cavalry')) return 0;
  if (def?.combat?.weapons.some(w => w.maxRangeMilli >= 2500)) return 1;
  return 2;
}

export function requestedResource(note?: string): ResourceType | undefined {
  return resourceKeys.find(k => note === '请求' + names[k]);
}

/** The inbox is team-only. Each field report describes the sender's own capital and actual army. */
export function fieldReport(frame: AIFrame, plan: Partial<StrategyPlan>): string {
  const count: Arms = [0, 0, 0, 0];
  for (const u of frame.army) count[arm(frame.defs.get(u.defId))]!++;
  const prices = frame.home && frame.defs.get(frame.home.defId)?.production?.trainableIds
    .map(id => frame.defs.get(id)).find(d => d?.gatherer)?.cost;
  const funds = frame.budget.funds;
  const house = frame.view.population >= frame.view.populationCap && frame.buildings.find(d => d.tags.includes('house'))?.cost;
  const project = plan.militaryBuilding?.cost ?? (!plan.advancing && plan.advance?.advanceCost);
  let needs = '无';
  for (const price of [house, prices, project]) {
    if (!price) continue;
    const missing = resourceKeys.filter(k => price[k] > funds[k]);
    if (missing.length === 1 && price[missing[0]!] - funds[missing[0]!] <= 250) {
      needs = names[missing[0]!];
      break;
    }
  }
  return `驻地军报：骑${count[0]} 射${count[1]} 步${count[2]} 械${count[3]}；短缺：${needs}`;
}

export function alliedReports(view: PlayerView) {
  const reports = new Map<number, { arms: Arms; need?: ResourceType; flare: AlliedFlareView }>();
  const allies = view.alliedPlayerIds;
  for (const f of view.alliedFlares ?? []) {
    if (!allies?.includes(f.playerId) || f.intent !== 'ping' || f.tick > view.tick || view.tick - f.tick > 900) continue;
    const m = /^驻地军报：骑(\d{1,4}) 射(\d{1,4}) 步(\d{1,4}) 械(\d{1,4})；短缺：(无|粮食|木材|黄金|石料)$/u.exec(f.note ?? '');
    if (!m || (reports.get(f.playerId)?.flare.tick ?? -1) > f.tick) continue;
    reports.set(f.playerId, { arms: [Number(m[1]), Number(m[2]), Number(m[3]), Number(m[4])],
      need: resourceKeys.find(k => names[k] === m[5]), flare: f });
  }
  return [...reports.values()].sort((a, b) => a.flare.playerId - b.flare.playerId);
}

export function alliedArms(view: PlayerView): Arms | undefined {
  if (!view.alliedFlares?.length) return;
  const tally: Arms = [0, 0, 0, 0];
  for (const report of alliedReports(view)) for (let i = 0; i < 4; i++) tally[i]! += report.arms[i]!;
  return tally.some(v => v > 0) ? tally : undefined;
}

/** Complement a substantially specialised allied army without displacing an observed enemy counter. */
export function allyCoverBonus(arms: Arms | undefined, unit: EntityDef): number {
  if (!arms || !unit.combat) return 0;
  const total = arms[0] + arms[1] + arms[2] + arms[3];
  const dominant = arms.indexOf(Math.max(...arms)), type = arm(unit);
  if (total < 4 || arms[dominant]! * 2 < total) return 0;
  if (type === dominant) return -10;
  if (dominant === 0 && type === 1 || dominant === 1 && type === 2 ||
      dominant === 2 && type === 3 || dominant === 3 && type === 2) return 20;
  return 6;
}
