// The compass is part of the instrument, not a new (wall-time) clock.
// Mark seconds at equal angles on the ellipse; measure their actual arc
// lengths once so that the gold trail meets the point at every graduation.
const bearings = Array.from({ length: 61 }, (_, second) => {
  const t = (66 - 2.2 * second) * Math.PI / 180;
  const x = -112 * Math.sin(t), y = 69 * Math.cos(t) - 7;
  const angle = Math.atan2(69 * Math.sin(t), 112 * Math.cos(t)) * 180 / Math.PI;
  return { x, y, transform: `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${angle.toFixed(2)})` };
});
const distance = [0];
for (let i = 1; i < bearings.length; i++) {
  const a = bearings[i - 1], b = bearings[i];
  distance.push(distance[i - 1] + Math.hypot(b.x - a.x, b.y - a.y));
}

function plate() {
  const end = bearings[60];
  const rail = `M-${end.x} ${end.y}A112 69 0 0 0 ${end.x} ${end.y}`;
  const ticks = bearings.map(({ transform }, i) => {
    if (i % 5 || i % 60 === 0 || i === 30) return '';
    const notch = i % 15 ? 'M0 1.8v3.7' : 'M0 1.5 1.25 4.6 0 7.6-1.25 4.6Z';
    return `<path transform="${transform}" d="${notch}" stroke="var(--brass)" fill="var(--gold)"/>`;
  }).join('');
  return `<svg class="minute-scale" aria-hidden="true" viewBox="-120 0 240 77" fill="none">
    <path d="M-88 41C-40 77 40 77 88 41" stroke="var(--brass)" stroke-width=".8" opacity=".66"/>
    <path d="${rail}" stroke="var(--brass)" stroke-width="1.25"/>
    ${ticks}
    <use href="#dial-wing"/><use href="#dial-wing" transform="scale(-1 1)"/>
    <path d="M-22 67 0 66 22 67 0 69Z" fill="url(#sun-gilt)"/>
    <path d="M0 63.5 5.5 68 0 74.5 -5.5 68Z" stroke="var(--gold)" fill="var(--night)"/>
    <path d="M0 65.5 2.5 68 0 72 -2.5 68Z" fill="var(--gold)"/>
    <path class="sweep" d="${rail}" pathLength="1" stroke-dasharray="1" stroke="var(--gold)" stroke-width="1.8"/>
    <g class="needle">
      <path d="M0-5 3.8 0 0 3.5-3.8 0Z" stroke="var(--night)" stroke-width="1" fill="var(--gold)"/>
      <path d="M0-4 2.8 0 0 1 -2.8 0Z" fill="var(--bright)"/>
    </g>
  </svg>`;
}

export function mountLaurel() {
  // The archive and key reference borrow the dial's sprigs while the top
  // bar is display:none. Its paint server must live outside that subtree.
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
  clock.insertAdjacentHTML('beforebegin', plate());
  const dial = clock.previousElementSibling;
  const sweep = dial.querySelector('.sweep'), needle = dial.querySelector('.needle');
  let previous;
  return elapsed => {
    if (previous === elapsed) return;
    const second = elapsed % 60;
    // Never sweep backwards through a minute on wrap, seek or load.
    dial.classList.toggle('step', second > 0 && elapsed === previous + 1);
    sweep.setAttribute('stroke-dashoffset', 1 - distance[second] / distance[60]);
    needle.setAttribute('transform', bearings[second].transform);
    previous = elapsed;
  };
}
