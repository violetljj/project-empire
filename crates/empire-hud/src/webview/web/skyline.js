// Distant ranges are drawn once; only the architecture changes on inspection.
// The two transparent studies for each civilisation are renders of the actual
// desktop castle and town centre. Keep the same skyline behind both.
const study = id => `lobby/towns/${id}.webp`;

function landscape() {
  let seed = 132;
  const roll = () => (seed = seed * 48271 % 2147483647) / 2147483647;
  function range(heights, rough, trees) {
    const points = [];
    function ridge(x, y, w, end, jitter) {
      if (w < 3) {
        points.push(`${x},${Math.round(y)}`);
        if (trees && roll() < .46) {
          const height = Math.round(trees * (roll() * .86 + .14));
          const tip = Math.round(y)-height;
          const branch = Math.round(height*.13);
          points.push(`${x-branch},${tip+height*.9} ${x},${tip+height*.52} ${x-branch*.5},${tip+height*.55} ${x+1},${tip} ${x+1+branch},${Math.round(y)}`);
        }
        return;
      }
      const mid = (y + end) / 2 + (roll() - .5) * jitter;
      ridge(x, y, w/2, mid, jitter * .62);
      ridge(x + w/2, mid, w/2, end, jitter * .62);
    }
    heights.slice(1).forEach((h,i) => ridge(128*i, heights[i], 128, h, rough));
    return `<path d="M-2 900L${points.join(' ')} 1538 ${heights.at(-1)}V900Z"/>`;
  }
  const flight = [[638,283,1],[680,245,.7],[706,272,.47],[600,293,.46],[855,204,.46],[720,234,.4],[872,195,.65]];
  return `<svg class="ranges" viewBox="0 0 1536 900" preserveAspectRatio="none" aria-hidden="true">
    <g fill="var(--dawn-birds)" opacity=".84">${flight.map(([x,y,s])=>
      `<path transform="translate(${x},${y}) scale(${s}) rotate(${y%31-14})" d="M-16-4Q-4-4 0 0Q4-7 15-9Q4-4 1 3L-1 4Q-4-1-16-4"/>`).join('')}</g>
    <g fill="var(--dawn-haze)" opacity=".36">${range([305,350,449,408,487,315,430,492,417,348,422,278,184],94,0)}</g>
    <g fill="var(--dawn-range)" opacity=".54">${range([273,420,498,387,448,500,538,531,455,410,501,428,308],74,8)}</g>
    <g fill="var(--dawn-ridge)" opacity=".8">${range([338,501,540,504,573,585,546,536,602,600,504,469,437],58,16)}</g>
    <g fill="var(--dawn-tower)">${range([466,519,526,588,643,677,616,609,564,594,592,525,481],48,26)}</g>
  </svg>
  <svg class="headland" viewBox="0 0 1536 900" preserveAspectRatio="none" aria-hidden="true">
    <g fill="var(--dawn-gate)">${range([555,582,664,712,692,636,585,641,682,686,647,554,478],38,44)}</g>
  </svg>`;
}

function vignette(id) {
  return `<img class="keep" src="${study(id+'-keep')}" alt="">
    <img class="hall" src="${study(id)}" alt="">`;
}

export function stageRealms(stage, ids) {
  stage.addEventListener('error', e => {
    if (e.target.tagName !== 'IMG') return;
    e.target.hidden = true;
    console.warn('文明建筑未能加载：', e.target.className);
  }, true);
  stage.innerHTML = `<div class="horizon"></div><div class="orb"></div><div class="vapour"></div>${landscape()}
    <div class="skyline unknown">
      <img class="keep" src="${study('steppe_khanate-keep')}" alt="">
      <img class="keep" src="${study('aegis_kingdom-keep')}" alt="">
      <img class="keep" src="${study('xuanyao_dynasty-keep')}" alt="">
    </div>
    ${ids.map(id => `<div class="skyline">${vignette(id)}</div>`).join('')}`;
  const panoramas = stage.querySelectorAll('.skyline');
  const scenery = new Map(['', ...ids].map((key,i) => [key, panoramas[i]]));
  let current;
  return id => {
    const next = scenery.get(id) ?? scenery.get('');
    if (next === current) return;
    current?.classList.remove('revealed');
    next.classList.add('revealed');
    current = next;
  };
}
