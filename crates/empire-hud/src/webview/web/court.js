// A new die is struck once per seat, not once per presentation frame.
import { seal, palette } from './heraldry.js';

export const civName = s => s.diplomacy?.seats?.find(r => r.playerId === s.playerId)?.civ
  || s.names?.[s.civId] || '';

function enamel(id) {
  const root = document.documentElement;
  const shades = palette(id);
  for (const [key, value] of Object.entries(shades)) root.style.setProperty('--court-' + key, value);
  const channels = shades.accent.slice(1).match(/../g).map(s => parseInt(s, 16));
  root.style.setProperty('--court-rgb', channels.join(' '));
  document.getElementById('civ-crest-slot').innerHTML = seal(id, 36);
}

export function createCourt({ ages, roman, names }) {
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
    line.textContent = [civName(s), '晋升'].filter(Boolean).join('  ·  ');
    title.textContent = roman[s.age] + ' ' + names[s.age];
    copy.append(line, title);
    notice.append(medal, copy);
    notice.hidden = false;
    expiry = setTimeout(close, 2600);
  }
  return {
    render(next, previous) {
      if (!previous || next.civId !== previous.civId) enamel(next.civId || 'empire');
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
