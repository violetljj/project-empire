import { clockwork } from './clockwork.js';

// An elliptical sector hung from the upper edge. Distribute the divisions
// by distance along the rim, not angle, so the escapement meets each mark.
const rx = 105, ry = 73, tilt = 1.38;
const point = t => [rx * Math.sin(t), ry * Math.cos(t) - 7];
const outline = Array.from({ length: 301 }, (_, i) => point(tilt * (i / 150 - 1)));
const lengths = [0];
for (let i = 1; i < outline.length; ++i) {
  const [x, y] = outline[i], [a, b] = outline[i - 1];
  lengths.push(lengths[i - 1] + Math.hypot(x - a, y - b));
}
const bearings = Array.from({ length: 61 }, (_, second) => {
  const travel = lengths.at(-1) * second / 60;
  const i = Math.max(1, lengths.findIndex(d => d >= travel));
  const t = tilt * ((i - 1 + (travel - lengths[i-1]) / (lengths[i] - lengths[i-1])) / 150 - 1);
  const [x, y] = point(t);
  const angle = Math.atan2(-ry * Math.sin(t), rx * Math.cos(t)) * 180 / Math.PI;
  return `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${angle.toFixed(2)})`;
});
const [right, top] = point(tilt);
const rail = `M-${right} ${top}A${rx} ${ry} 0 0 0 ${right} ${top}`;

function plate({ enamel, wing, pendant, accent, index, hand }) {
  const marks = bearings.map((transform, i) => {
    const d = i % 5 ? 'M0-2V1' : i % 15 ? 'M0-4V2' : index;
    return `<path transform="${transform}" stroke="${i % 5 ? '#bb9d67' : '#ffedb6'}"
      fill="${accent}" stroke-width="${i % 5 ? 1 : 1.5}" d="${d}"/>`;
  }).join('');
  return `<svg class="minute-scale" aria-hidden="true" viewBox="-164 0 328 84" fill="none">
    <defs>
      <linearGradient id="filigree" x2="1" y2=".2">
        <stop stop-color="#9b6937"/><stop offset=".32" stop-color="#fff1bd"/>
        <stop offset=".6" stop-color="#ce9553"/><stop offset="1" stop-color="#ffeabb"/>
      </linearGradient>
      <linearGradient id="bezel">
        <stop stop-color="#ffdd99"/><stop offset=".14" stop-color="#80522e"/>
        <stop offset=".34" stop-color="#ffe9a9"/><stop offset=".49" stop-color="#af763d"/>
        <stop offset=".65" stop-color="#f9d591"/><stop offset=".87" stop-color="#8f642e"/>
        <stop offset="1" stop-color="#ffe5a8"/>
      </linearGradient>
      <radialGradient id="enamel" cx=".5" cy="0" r=".57">
        <stop stop-color="#0a1420" stop-opacity=".25"/>
        <stop offset=".75" stop-color="${enamel}" stop-opacity=".67"/>
        <stop offset="1" stop-color="#08131e"/>
      </radialGradient>
      <g id="dial-ear">
        <g class="vanes">${wing}</g>
      </g>
      <g id="dial-pin" transform="translate(0 -65)">${pendant}</g>
    </defs>
    <use href="#dial-ear"/><use href="#dial-ear" transform="scale(-1 1)"/>
    <path d="M-105 0A105 74 0 0 0 105 0Z" fill="url(#enamel)"/>
    <path d="${rail}" stroke="url(#bezel)" stroke-width="14"/>
    <path d="${rail}" stroke="#101b24" stroke-width="11"/>
    <path d="${rail}" stroke="${enamel}" stroke-width="9" opacity=".8"/>
    <path d="M-92 0A92 56 0 0 0 92 0" stroke="url(#bezel)" opacity=".38"/>
    ${marks}
    <path class="sweep" d="${rail}" pathLength="1" stroke-dasharray="1" stroke="#ffe196" stroke-width="1.2"/>
    <use href="#dial-pin" transform="translate(101 38) scale(.78)"/>
    <use href="#dial-pin" transform="translate(-101 38) scale(.78)"/>
    <path d="M-15 72L0 75 15 72 0 82Z" fill="url(#sun-gilt)"/>
    <path d="M-6 74L0 79 6 74Z" fill="${accent}"/>
    <g class="needle">
      <path d="${hand}" fill="${accent}" stroke="#07121a" stroke-width="2.5" stroke-linejoin="round"/>
      <path d="${hand}" fill="${accent}" stroke="#fff5ce" stroke-width="1.3" stroke-linejoin="round"/>
    </g>
  </svg>`;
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
  let dial, sweep, needle, previous, carving;
  return (elapsed, civ) => {
    const next = clockwork(civ);
    if (carving !== next) {
      carving = next;
      dial?.remove();
      clock.insertAdjacentHTML('beforebegin', plate(carving));
      dial = clock.previousElementSibling;
      sweep = dial.querySelector('.sweep');
      needle = dial.querySelector('.needle');
      previous = undefined;
    }
    if (previous === elapsed) return;
    const second = elapsed % 60;
    // Never sweep backwards through a minute on wrap, seek or load.
    dial.classList.toggle('step', second > 0 && elapsed === previous + 1);
    sweep.setAttribute('stroke-dashoffset', 1 - second / 60);
    needle.setAttribute('transform', bearings[second]);
    previous = elapsed;
  };
}
