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

export function mountDial(clock) {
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
