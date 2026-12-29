import { engraving } from './engraving.js';
import { facade } from './facades.js';
import { effigy } from './portraits.js';
import { orderGlyph } from './orders.js';

export const RESOURCE_ZH = { food: '食物', wood: '木材', gold: '黄金', stone: '石材' };
const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']];
const CARD = 'hud-svg field-command-icon';

// Always fall back within the same family of high-contrast vector marks.
const alternatives = { controls: 'helpBar', units: 'militia', buildings: 'house' };
export const glyph = (set, id, cls) => engraving(set, id, cls) ??
  engraving(set, alternatives[set], cls) ?? engraving('controls', 'research', cls);
const CONTROL_ALIASES = { statAtk: 'sword', stopTab: 'stop' };
export const hudIcon = (key, cls = 'hud-svg') => glyph('controls', CONTROL_ALIASES[key] ?? key, cls);

export function costHtml(cost, resources) {
  if (!cost) return '';
  const parts = COST_GLYPHS.filter(([k]) => cost[k] > 0).map(([k, glyph]) =>
    `<span class="cost-item${cost[k] > (resources?.[k] ?? 0) ? ' lack' : ''}" data-resource="${k}" aria-label="${cost[k]}${glyph}">${hudIcon(k, 'hud-svg cost-glyph')}${cost[k]}</span>`);
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}

// What is still missing for a price, said once: "还差 75 食物".
export function shortfall(cost, resources) {
  const missing = [];
  for (const [k] of COST_GLYPHS) {
    const n = (cost?.[k] ?? 0) - (resources?.[k] ?? 0);
    if (n > 0) missing.push(`${n} ${RESOURCE_ZH[k]}`);
  }
  return missing.length ? `<span class="age-short">还差 ${missing.join('、')}</span>` : '';
}

// What a command produces, from its id: train/<b>/<unit>, research/<b>/<tech>, build/<def>,
// advance/<b>/<Age>/<branch>[/landmark], target/<order>.
export function commandSubject(action) {
  const [verb, , subject, branch] = action.id.split('/');
  if (verb === 'train') return { kind: 'unit', id: subject };
  if (verb === 'research') return { kind: 'tech', id: subject };
  if (verb === 'build') return { kind: 'building', id: action.id.slice(6) };
  if (verb === 'advance') return { kind: 'age', id: subject.toLowerCase(), branch };
  return undefined;
}

const TARGET_ICONS = { rally: 'rally', attack_move: 'attackMove', patrol: 'patrol', bell: 'bell', garrison: 'garrison',
  pack: 'campPack', unpack: 'campUnpack', slaughter_1: 'slaughter', slaughter_5: 'slaughter' };
// Drafting residents (draft/militia, draft/repair, disband/<group>).
const DRAFT_ICONS = { militia: 'sword', repair: 'rebuild' };
// The eight civilisations' own orders (audit 4 P1-11): each its own glyph and a verb printed on the tile,
// since no one has learned these from another game. A refit shows the unit it becomes.
const MECHANIC_ICONS = { hire: 'gold', district: 'home', subvert: 'trade', reinforce: 'formationBox' };

// The deck, roster and research index share the same view of the current
// seat. Read it at use time, including during archive and observer changes.
export function createSubjects(current) {
  function nameOf(id, owner) {
    const state = current();
    const labels = state?.names;
    return (owner >= 0 && owner !== state?.playerId ? labels?.[`seen/${owner}/${id}`] : null)
      ?? labels?.[id] ?? id;
  }

  function subjectIcon(kind, id, owner) {
    if (kind === 'building') {
      const state = current();
      // Use the same roofline for a site and its finished building. Never
      // project our age onto another realm or infer a missing identity.
      const ours = owner === undefined || owner === state?.playerId;
      const civ = ours ? state?.civId : state?.diplomacy?.rivals?.find(r => r.playerId === owner)?.civId;
      return facade(id, civ, ours ? state?.age : undefined, CARD + ' elevation')
        ?? glyph('buildings', id, CARD);
    }
    if (kind === 'unit') {
      // Keep the profile from the train action through the queue to selection.
      return effigy(id) ?? engraving('units', id, CARD) ?? engraving('buildings', id, CARD) ?? glyph('units', 'militia', CARD);
    }
    if (kind === 'tech') return glyph('technology', id, CARD);
    if (kind === 'age') return glyph('technology', 'age-' + id, CARD);
    return hudIcon('research', CARD);
  }

  function portrait(item) {
    if (item.camp) return subjectIcon('building', item.camp.buildingDefId, item.ownerId);
    if (item.kind === 'resource' || item.kind === 'gaia') {
      return engraving('wild', item.defId, CARD) ?? hudIcon(item.stock?.resource ?? 'vision', CARD);
    }
    return subjectIcon(item.kind === 'building' ? 'building' : 'unit', item.defId, item.ownerId);
  }

  function commandIcon(action) {
    const subject = commandSubject(action);
    if (subject) return subjectIcon(subject.kind, subject.id);
    const [verb, order, , target] = action.id.split('/');
    const mark = orderGlyph(action.id);
    if (mark) return hudIcon(mark, CARD);
    if (verb === 'exchange') return hudIcon(target, CARD);
    if (verb === 'refit') return subjectIcon('unit', target);
    if (verb === 'redeem') return hudIcon(action.id.endsWith('/labor') ? 'rebuild' : 'carry', CARD);
    if (MECHANIC_ICONS[verb]) return hudIcon(MECHANIC_ICONS[verb], CARD);
    if (verb === 'draft') return hudIcon(DRAFT_ICONS[order] ?? 'regent', CARD);
    if (verb === 'disband') return hudIcon('retreat', CARD);
    return hudIcon(TARGET_ICONS[order] ?? (action.label.includes('警') ? 'bell' : 'move'), CARD);
  }

  return { nameOf, subjectIcon, portrait, commandIcon };
}
