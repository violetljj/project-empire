import { seatTitle } from './court.js';
// A letter describes a *particular* exchange. Its subject pays the tribute,
// but in a peace treaty each occupied province goes to its own occupier.
// A remembered flag can be stale. It is never evidence for assigning a side.
import { engraving } from './engraving.js';
import { province, ticksPerSecond } from './race-reading.js';

// Only the host knows all public affiliations. A hidden capital, the visible
// flags or the number of panels in the embassy cannot establish victory.
export function fealtyDecision(d, offer) {
  if (offer.kind !== 'vassalage') return '';
  if (offer.theyYield) return d?.uniteIfAccepted?.includes(offer.from) ? '按当前局势，接受即可统一。' : '';
  return d?.concedeIfAccepted?.includes(offer.from) ? '按当前局势，接受将结束本局，胜利归宗主。' : '';
}

export function treatyTime(state) {
  const d = state?.diplomacy ?? {};
  const tps = ticksPerSecond(state);
  const truce = Number.isSafeInteger(d.truceTicks) && d.truceTicks >= 0 ? d.truceTicks : null;
  const offer = Number.isSafeInteger(d.offerTicks) && d.offerTicks > 0 ? d.offerTicks : null;
  return { tps, truce, offer, duration: truce == null ? '期限待核' : interval(truce, tps) };
}

function interval(ticks, tps) {
  const seconds = ticks / tps;
  return seconds % 60 === 0 ? `${seconds / 60} 分钟` : `${seconds} 秒`;
}

export function exchange(state, o) {
  const me = state.playerId, them = o.from;
  const subject = o.theyYield ? them : me;
  const result = { gain: [], loss: [], unknown: [], tribute: [] };
  // A change of title restores each currently visible occupation to a
  // full region. This comparison is about the named flags, not an estimate
  // of hidden land, team totals, or a projected winner.
  let adjustment = o.kind === 'peace' && o.cede?.length ? { gain: 0, loss: 0 } : null;
  const find = id => state.regions?.find(g => g.id === id);
  for (const id of o.cede ?? []) {
    const g = find(id);
    const owner = g?.ownerPlayerId;
    const taking = owner === me ? them : me;
    const valid = !!g?.capture && (owner === me || owner === them)
      && (o.kind === 'peace' || owner === subject)
      && (o.kind === 'surrender' || g.controllerPlayerId === taking);
    const side = !valid ? 'unknown' : taking === me ? 'gain' : 'loss';
    const weight = g?.occupiedValuePermille;
    if (!valid || !Number.isSafeInteger(weight) || weight < 0 || weight > 1000) adjustment = null;
    if (adjustment) adjustment[side] += 1000 - weight;
    result[side].push(g?.name ?? '未确认地区');
  }
  if (adjustment) result.adjustment = adjustment;
  // A second flag may have fallen while the letter was in flight. An
  // omitted occupation stays outside the transfer and its score change.
  if (o.kind === 'peace' && result.loss.length && !result.gain.length) {
    const held = (state.regions ?? []).filter(g => g.capture && g.ownerPlayerId === them
      && g.controllerPlayerId === me && !o.cede.includes(g.id)).map(g => g.name);
    if (held.length) result.held = held;
  }
  const { tps } = treatyTime(state);
  for (const t of o.tribute ?? []) {
    const name = find(t.regionId)?.name ?? '未确认地区';
    const period = interval(t.ticks ?? t.seconds * tps, tps);
    result.tribute.push(`${name} 每 ${period} ${t.gold} 金`);
  }
  if (Number.isFinite(o.oneOffGold)) result.tribute.push(`一次付清 ${o.oneOffGold} 金`);
  return result;
}

// Use known, current flags only. The simulation quotes again when the order
// arrives. No hidden regions, or even their count, are inferred from the draft.
export function draftPeace(state, rival) {
  const d = state.diplomacy;
  const me = state.playerId;
  const o = { kind: 'peace', from: rival, theyYield: false, cede: [], tribute: [], oneOffGold: d.peaceGold };
  for (const g of state.regions ?? []) {
    if (!g.capture) continue;
    const owner = g.ownerPlayerId, held = g.controllerPlayerId;
    if ((owner === me && held === rival) || (owner === rival && held === me)) o.cede.push(g.id);
    if (owner === me && held === me && d.tributeGold > 0 && d.tributeTicks > 0) {
      o.tribute.push({ regionId: g.id, gold: d.tributeGold, ticks: d.tributeTicks });
    }
  }
  return o;
}

export function peaceReading(state, rival, lands) {
  const clock = state.hegemony?.clocks?.find(c => c.playerId === rival && c.relation === 'enemy');
  const { tps, truce } = treatyTime(state);
  const times = [];
  for (const [key, label] of [['economy', '经济'], ['diplomacy', '控地']]) {
    const left = clock?.[key];
    if (!Number.isFinite(left) || left < 0) continue;
    const s = Math.ceil(left / tps);
    const time = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    times.push({ label: `${label} ${time}`, during: truce != null && left <= truce });
  }
  const both = times.length > 1 && times.every(c => c.during);
  const intro = both ? '对方若保持优势，可在停战期内称霸' : '对方若保持优势，最快称霸';
  const races = times.map(c => c.label + (!both && c.during ? '（停战内）' : ''));
  return { intro, races, change: flagChange(lands) };
}

function flagChange({ gain, loss, unknown, adjustment }) {
  if (unknown?.length) return '';
  const both = gain.length && loss.length;
  if (!adjustment) return both ? '互割后，所列旗地按整区计入'
    : loss.length ? '让地后，对方的旗权可能增加'
    : gain.length ? '得地后，我方的旗权可能增加' : '';
  const { gain: us, loss: them } = adjustment;
  if (!us && !them) return both ? '互割后，双方旗权不变' : '交割不改变旗权';
  if (us === them) return `互割后，双方旗权各增 ${province(us)} 区`;
  if (both) return `互割后旗权　我方 +${province(us)} 区　对方 +${province(them)} 区`;
  return `${us ? '我方' : '对方'}旗权增加 ${province(us || them)} 区`;
}

export function peaceRisk(state, rival, lands) {
  const { intro, races, change } = peaceReading(state, rival, lands);
  return [races.length ? `${intro}：${races.join(' · ')}` : '', change].filter(Boolean).join('。');
}

export function treatyRows(o, lands, esc, preview = false) {
  const rows = [];
  const row = (name, values, key) => {
    if (!values.length) return;
    const swap = key === 'loss' && lands.gain.length && !preview ? engraving('controls', 'trade', 'swap') : '';
    const list = values.map(s => `<span class="stake">${esc(s)}</span>`).join('');
    rows.push(`<div data-stake="${key}"><dt>${swap}${name}</dt><dd>${list}</dd></div>`);
  };
  row('我方获得', lands.gain, 'gain');
  if (!preview && lands.held) row('未列入和约', lands.held, 'held');
  row('我方让出', lands.loss, 'loss');
  if (lands.unknown.length) row('归属待核', lands.unknown, 'unknown');
  row(o.theyYield ? '对方纳贡' : '我方纳贡', lands.tribute, 'tribute');
  if (rows.length) return `<dl class="terms-stakes">${rows.join('')}</dl>`;
  return preview ? '<p>暂未见割地或纳贡条款</p>' : '';
}

export function decisionText(d, receipt) {
  const name = seatTitle(d, receipt.rival, d.rivals.find(r => r.playerId === receipt.rival)?.civ ?? '他国');
  const kind = { peace: '和约', vassalage: '称臣书', surrender: '降书' }[receipt.kind] ?? '国书';
  const result = { expired: '已过期', changed: '条件已变，未成交', accepted: '已接受', rejected: '已拒绝' };
  return `${receipt.incoming ? name + '来信' : '致' + name} · ${kind}${result[receipt.decision] ?? '未确认'}`;
}
