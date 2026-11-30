import './tradeoff.css';

/**
 * Turn a policy, doctrine or edict description into scannable benefit and cost lines.
 * Content descriptions are prose ("A +15%，B +30%；C −20%"); the panels show each clause on its own
 * line, gains in ink and costs in warm red, so a choice can be compared at a glance.
 */

export interface Tradeoff {
  gains: string[];
  costs: string[];
  /** "30 秒内" style duration lifted out of an edict sentence. */
  duration?: string;
  /** Bracketed exclusivity notes such as 【与「轻装奔袭」互斥】. */
  note?: string;
}

const COST_EASED = /(造价|用时|税率?|冷却)[^，、；]*?(降低|减少|缩短|减半)/;
const COST_WORSE = /降低|减慢|减少|更紧|代价|变慢|下降/;
const PRICE_UP = /(造价|用时|冷却)[^，、；]*?(提高|增加|延长)/;

function isCost(clause: string): boolean {
  if (COST_EASED.test(clause)) return false;
  return COST_WORSE.test(clause) || PRICE_UP.test(clause);
}

function clauses(text: string): string[] {
  return text.split(/[，、。；;]/).map(part => part.replace(/^(代价[:：]|并且|并|且)\s*/, '').trim()).filter(Boolean);
}

export function splitTradeoff(description: string): Tradeoff {
  let text = description.replace(/永久生效。?/g, '').trim();
  const note = text.match(/^【[^】]+】/)?.[0];
  if (note) text = text.slice(note.length);
  text = text.replace(/^消耗\s*\d+\s*威望[，。]?/, '');
  const duration = text.match(/(\d+)\s*秒内/);
  if (duration) text = text.replace(duration[0], '');
  text = text.replace(/[，,]?\s*代价[:：]/, '；');
  const [lead = '', ...rest] = text.split('；');
  const gains: string[] = [];
  const costs: string[] = [];
  // An explicit "；" marks the price; otherwise each clause is judged by what it does.
  for (const clause of clauses(lead)) (rest.length || !isCost(clause) ? gains : costs).push(clause);
  for (const clause of clauses(rest.join('；'))) costs.push(clause);
  // A clause after "；" that reads as a benefit (an explanatory aside) still belongs with the price.
  return { gains, costs, ...(duration && { duration: `${duration[1]} 秒` }), ...(note && { note: note.slice(1, -1) }) };
}

export function tradeoffMarkup(description: string): string {
  const { gains, costs, duration, note } = splitTradeoff(description);
  const esc = (s: string) => s.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
  const lines = [...gains.map(g => `<li class="gain">${esc(g)}</li>`), ...costs.map(c => `<li class="cost">${esc(c)}</li>`)];
  const meta = [duration && `持续 ${duration}`, note].filter(Boolean).map(m => `<span>${esc(m!)}</span>`).join('');
  return `${meta ? `<p class="tradeoff-meta">${meta}</p>` : ''}<ul class="tradeoff">${lines.join('')}</ul>`;
}
