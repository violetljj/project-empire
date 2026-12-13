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
// The simulated clock drives the arc. Pause, speed changes and loading a
// save need no separate animation loop or wall time.
export function mountDial(clock) {
  const angle = i => 68 - i * 136 / 60;
  const arc = 'M-72.32 9.22A78 78 0 0 0 72.32 9.22';
  const strokes = Array.from({ length: 61 }, (_, i) =>
    `<path transform="rotate(${angle(i)} 0 -20)" d="M0 60v${i % 5 ? 2 : 5}" opacity="${i % 5 ? .29 : .7}"/>`
  ).join('');
  clock.insertAdjacentHTML('beforebegin', `<svg class="minute-scale" aria-hidden="true" viewBox="-80 0 160 68" fill="none">
    <g stroke="#d6e1ef">${strokes}<path d="${arc}" opacity=".35"/></g>
    <path class="sweep" d="${arc}" pathLength="60" stroke="#fff" stroke-width="1.25"/>
    <path class="needle" d="M0 53l3 5-3 5-3-5Z" fill="#fff"/>
  </svg>`);
  const dial = clock.previousElementSibling;
  const sweep = dial.querySelector('.sweep'), needle = dial.querySelector('.needle');
  let second;
  return elapsed => {
    if (second === elapsed % 60) return;
    second = elapsed % 60;
    sweep.setAttribute('stroke-dasharray', `${second} 60`);
    needle.setAttribute('transform', `rotate(${angle(second)} 0 -20)`);
  };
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
