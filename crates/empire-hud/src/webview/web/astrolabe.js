import { clockwork } from './clockwork.js';

function plate({ color, accent, body, rails, foot, hand, compact = .88 }) {
  const lift = rails.length === 1 ? 3 : 0;
  const tracks = rails.map(d => `<g>
    <path d="${d}" stroke="url(#bezel)" stroke-width="11" stroke-linejoin="round"/>
    <path d="${d}" stroke="#09141f" stroke-width="8" stroke-linejoin="round"/>
    <path class="sweep" d="${d}" stroke="${accent}" stroke-width="3.8" opacity=".56"
      pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
    <g class="graduations"></g>
  </g>`).join('');
  return `<svg class="minute-scale" style="--dial-fit:${compact}" aria-hidden="true" viewBox="-164 0 328 84" fill="none">
    <defs>
      <linearGradient id="filigree" x2=".28" y2="1">
        <stop stop-color="#ffde96"/><stop offset=".26" stop-color="#ae733e"/>
        <stop offset=".5" stop-color="#fff2c1"/><stop offset=".8" stop-color="#c99148"/>
        <stop offset="1" stop-color="#ffe4a3"/>
      </linearGradient>
      <linearGradient id="bezel" gradientUnits="userSpaceOnUse" x1="-140" y1="0" x2="140" y2="50">
        <stop stop-color="#f4d597"/><stop offset=".17" stop-color="#bd8444"/>
        <stop offset=".38" stop-color="#fff0ba"/><stop offset=".53" stop-color="#c49051"/>
        <stop offset=".68" stop-color="#ffebb0"/><stop offset=".84" stop-color="#bb8248"/>
        <stop offset="1" stop-color="#ffe7ad"/>
      </linearGradient>
      <radialGradient id="enamel" cx=".5" cy="0" r=".64">
        <stop stop-color="#0a1420" stop-opacity=".42"/>
        <stop offset=".72" stop-color="${color}" stop-opacity=".80"/>
        <stop offset="1" stop-color="#07131f"/>
      </radialGradient>
    </defs>
    ${body}
    ${tracks}
    ${foot}
    <g class="needle" stroke-linejoin="round">
      <g transform="translate(0 ${lift}) scale(.88)">
        <path d="${hand}" fill="${accent}" stroke="#07121a" stroke-width="3"/>
        <path d="${hand}" fill="${accent}" stroke="#fff5ce" stroke-width="1.3"/>
      </g>
    </g>
  </svg>`;
}

// Sample each engraving only when it is mounted. Even on the bends a
// second travels the same distance. The ticks and hand share transforms.
function graduate(track, count, { accent, index }) {
  const length = track.getTotalLength();
  const bearings = Array.from({ length: count + 1 }, (_, i) => {
    const s = length * i / count;
    const {x,y} = track.getPointAtLength(s);
    const a = track.getPointAtLength(s - 1), b = track.getPointAtLength(s + 1);
    const angle = Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI;
    return `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${angle.toFixed(2)})`;
  });
  track.nextElementSibling.innerHTML = bearings.map((transform,i) => {
    const d = i % 5 ? 'M0-1.6V1' : i % 15 ? 'M0-3.4V2.8' : index;
    return `<path transform="${transform}" stroke="${i % 5 ? '#dec394' : '#ffefba'}"
      fill="${accent}" stroke-width="${i % 5 ? 1 : 1.3}" d="${d}"/>`;
  }).join('');
  return { track, bearings };
}

export function mountLaurel() {
  // Paint servers for both the field and the other screens must
  // remain available when the top bar is hidden.
  document.body.insertAdjacentHTML('afterbegin', `<svg width="0" height="0" style="position:absolute" aria-hidden="true">
    <defs>
      <linearGradient id="sun-gilt" x2="0" y2="1">
        <stop stop-color="var(--ink)"/><stop offset=".38" stop-color="var(--gold)"/>
        <stop offset="1" stop-color="var(--brass)"/>
      </linearGradient>
      <g id="dial-wing" fill="url(#sun-gilt)">
        <path d="M80 47Q104 33 111 11Q106 34 80 47Z"/>
        <path d="M104 27Q106 19 117 15Q114 23 104 27Z"/>
        <path d="M104 24Q102 15 93 12Q96 21 104 24Z"/>
        <path d="M107 19Q105 8 113 4Q114 10 107 19Z"/>
        <path d="M92 39Q99 31 110 29Q103 36 92 39Z"/>
      </g>
    </defs>
  </svg>`);
}

// Tabular numerals cut for a 19 px cap height. The shoulders widen at
// small sizes; all stems and the two lozenges survive the 720p field scale.
const figures = [
  'M7 0C16 0 16 21 7 21S-2 0 7 0ZM7 1.6C2 1.6 2 19.4 7 19.4S12 1.6 7 1.6Z',
  'M2 4L8 .2H9V17Q9 19 12.5 19.5V20.6H2V19.5Q5.8 19 5.8 17V4L2 5.4Z',
  'M1 5Q3-.2 8 0C15 .4 15 8 9 13L4 17.9H10Q12 17.9 13 15.4H14L13 20.6H.6V19L6.5 12.7C14 3.8 7.2-1.9 2.2 5.8Z',
  'M1 4Q3 0 7.5 0C14 0 15 6 9 9C17 10 14.7 21 5.3 21Q1 21 .5 18L1.7 17.3C6.9 23.8 16.7 9.4 3.6 10.5V9C12.8 6.9 8.8-1.8 2 5Z',
  'M.3 13.4L9 .3H11V13H14V15.2H11V20.6H8V15.2H.3ZM2.6 13H8V5Z',
  'M2 .4H13L12 3.4H4L3.8 8C16.5 6.3 16.8 20.5 1 21V19.6C12.4 18.7 12.7 8.8 1.6 10.5Z',
  'M12.5 1.2Q5 3.4 4.1 9C15 3.4 17.3 21 7 21C-1.9 21-2.8 3 12 0ZM4 11C3.2 22.9 11.9 21.1 10.4 13C10 9.7 7 8.4 4 11Z',
  'M1 .4H13.7V2L6.4 20.6H3L10.9 3.3H4Q2 3.3 1 6H0Z',
  'M4 10.7C-3.4 5.7 2.1 0 7 0C13.5 0 15.6 6.6 10 9.6C20 16.8 8.8 24.4 2.4 19.4Q-2.3 15.2 4 10.7ZM5.5 11.5C-2 18.2 9 22.5 10.6 17.2Q11.5 14.8 5.5 11.5ZM8.5 8.7C14 3 6-1 4.1 3.4Q3.1 5.8 8.5 8.7Z',
  'M1.5 19.8Q9 17.6 9.9 12C-1 17.6-3.3 0 7 0C15.9 0 16.8 18 2 21ZM10 10C10.8-1.9 2.1-.1 3.6 8C4 11.3 7 12.6 10 10Z',
];

function mountReading(clock) {
  const label = document.createElement('span');
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('aria-hidden', 'true');
  clock.replaceChildren(label, svg);
  let cells = [];
  return (minutes, seconds) => {
    const text = String(minutes).padStart(2, '0') + ':' + String(seconds).padStart(2, '0');
    const old = label.textContent;
    if (old === text) return;
    label.textContent = text;
    if (cells.length !== text.length) {
      let x = 0;
      cells = Array.from(text, digit => {
        const cell = document.createElementNS(svg.namespaceURI, 'path');
        cell.setAttribute('transform', `translate(${x} 0)`);
        if (digit === ':') {
          cell.setAttribute('d', 'M2.5 4L5 6.5 2.5 9 0 6.5ZM2.5 12L5 14.5 2.5 17 0 14.5Z');
          cell.setAttribute('fill', 'var(--gold)');
        }
        x += digit === ':' ? 8 : 17;
        return cell;
      });
      svg.setAttribute('viewBox', `-1 -1 ${x - 1} 23`);
      svg.replaceChildren(...cells);
    }
    cells.forEach((cell, i) => {
      if (text[i] !== ':' && (old.length !== text.length || old[i] !== text[i])) {
        cell.setAttribute('d', figures[text[i]]);
      }
    });
  };
}

export function mountDial(clock) {
  const read = mountReading(clock);
  mountLaurel();
  let dial, tracks, needle, previous, carving;
  return (elapsed, civ) => {
    const next = clockwork(civ);
    const count = 60 / next.rails.length;
    if (carving !== next) {
      carving = next;
      dial?.remove();
      clock.insertAdjacentHTML('beforebegin', plate(carving));
      dial = clock.previousElementSibling;
      tracks = Array.from(dial.querySelectorAll('.sweep'), el => graduate(el, count, carving));
      needle = dial.querySelector('.needle');
      previous = undefined;
    }
    if (previous === elapsed) return;
    const second = elapsed % 60;
    read(Math.floor(elapsed / 60), second);
    // No interpolation across a seek, wrap, or transfer to another wheel.
    dial.classList.toggle('step', second % count !== 0 && elapsed === previous + 1);
    tracks.forEach(({ track, bearings }, i) => {
      const step = second - i * count;
      track.setAttribute('stroke-dashoffset', 1 - Math.max(0, Math.min(step / count, 1)));
      if (step >= 0 && step < count) needle.setAttribute('transform', bearings[step]);
    });
    previous = elapsed;
  };
}
