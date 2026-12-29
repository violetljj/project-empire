// A new die is struck once per seat, not once per presentation frame.
import { seal } from './heraldry.js';

export const civName = s => s.diplomacy?.seats?.find(r => r.playerId === s.playerId)?.civ
  || s.names?.[s.civId] || '';

// Keep the national name in ordinary games. A second identical crest
// cannot identify a side. Count seats, not running timers or visible armies.
export function seatTitle(roster, id, fallback, role) {
  const seats = roster?.seats;
  const name = seats?.find(s => s.playerId === id)?.civ || fallback;
  if (!name || !seats?.some(s => s.playerId !== id && s.civ === name)) return name;
  if (seats.length === 2 || role === '我方') return role || '对方';
  return (role ? role + ' ' : '第 ') + (id + 1) + ' 席';
}

// These are seat-local headings, never substitutions in the entity name
// table: "castle" is also a building. Starting in the third age doesn't imply an oath.
const agesZh = { dark: '黑暗时代', feudal: '封建时代', castle: '城堡时代', imperial: '帝王时代' };
const courts = {
  aegis_kingdom: {
    ages: { dark: '钟下乡约', feudal: '诸庄联契', castle: '修会誓约', imperial: '王冠共誓' },
    oaths: { knightly_order: '马刺誓约', monastic_order: '白榆誓约' },
  },
};
const ranks = { dark: '一', feudal: '二', castle: '三', imperial: '四' };
export const era = age => '第' + ranks[age] + '时代';
export const ageName = (s, age) => courts[s?.civId]?.ages?.[age] ?? agesZh[age] ?? age;
export const oathName = (s, id, fallback) => {
  const oath = courts[s?.civId]?.oaths?.[id];
  return oath && fallback ? `${oath} · ${fallback}` : oath ?? fallback;
};
export const ageOrder = (s, item) => oathName(s, item.branchId) ?? ageName(s, item.id);

export function unlockEntities(s, target, branch) {
  const stage = s.civMechanics?.ageBranch?.transitions?.find(t => t.targetAge === target);
  const choice = stage?.choices.find(c => c.id === branch);
  return (choice?.unlockEntityDefIds ?? []).filter(id => s.names?.[id]);
}
export function unlockNames(s, target, branch) {
  return unlockEntities(s, target, branch).map(id => s.names[id]);
}

function updateSeal(id) {
  document.getElementById('civ-crest-slot').innerHTML = seal(id, 36);
}
export { mountDial } from './astrolabe.js';

export function createCourt({ ages }) {
  const notice = document.getElementById('age-proclamation');
  let expiry;
  function close() {
    clearTimeout(expiry);
    notice.hidden = true;
    notice.replaceChildren();
  }
  function announce(s) {
    close();
    const medal = document.createElement('span');
    medal.innerHTML = seal(s.civId, 54);
    const copy = document.createElement('div');
    const title = document.createElement('strong'), line = document.createElement('small');
    line.textContent = [civName(s), '晋升' + era(s.age)].filter(Boolean).join('  ·  ');
    title.textContent = ageName(s, s.age);
    copy.append(line, title);
    notice.append(medal, copy);
    notice.hidden = false;
    expiry = setTimeout(close, 2600);
  }
  return {
    render(next, previous) {
      if (!previous || next.civId !== previous.civId) updateSeal(next.civId || 'empire');
      // A save load, spectator switch, late attachment or end of play must never award an age.
      const elapsed = next.tick - previous?.tick;
      if (!previous || next.playerId !== previous.playerId || next.civId !== previous.civId
        || next.matchEnded || next.outcome || next.defeated || elapsed < 0 || elapsed > 100) {
        if (!notice.hidden) close();
        return;
      }
      if (elapsed > 0 && ages.includes(previous.age) && ages.indexOf(next.age) === ages.indexOf(previous.age) + 1) {
        announce(next);
      }
    },
  };
}
