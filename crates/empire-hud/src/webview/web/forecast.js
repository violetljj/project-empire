// The engagement forecast (TASK-249 part 2, GDD §0.5): with own regiments selected and an enemy under
// the cursor, the host sends `engagementForecast` and a small slip rises above the order dock — a
// three-step scale (worse, even, better) with the verdict, who meets whom, and why. The WebView never
// sees the battlefield cursor, so the slip sits by the dock, where the selection already lives.

const ARCHETYPE_ZH = { spear: '枪兵', archer: '弓兵', light_cavalry: '轻骑', heavy_cavalry: '重骑' };
const VERDICT_ZH = { advantage: '优势', even: '均势', disadvantage: '劣势' };
const STEP = { disadvantage: 0, even: 1, advantage: 2 };

function reasonText({ verdict, reason, theirArchetype }) {
  const them = ARCHETYPE_ZH[theirArchetype] ?? '对方';
  const better = verdict === 'advantage';
  switch (reason) {
    case 'counter': return verdict === 'even' ? '互有克制' : better ? `我方克制${them}` : `被${them}克制`;
    case 'numbers': return better ? '兵力占优' : verdict === 'even' ? '兵力相当' : '兵力不足';
    case 'condition': return better ? '状态更好' : verdict === 'even' ? '状态相当' : '伤亡较重';
    default: return '势均力敌';
  }
}

export function createForecast({ esc, putHtml }) {
  const slip = document.getElementById('forecast-slip');
  const dock = document.getElementById('orders-dock');
  let shown = '';

  function place() {
    const top = dock.getBoundingClientRect().top;
    slip.style.bottom = `${Math.max(8, (innerHeight - top) / dock.currentCSSZoom + 10)}px`;
  }

  return {
    render(state) {
      const f = state?.engagementForecast;
      if (!f) { slip.toggleAttribute('hidden', true); shown = ''; return; }
      const us = ARCHETYPE_ZH[f.ourArchetype], them = ARCHETYPE_ZH[f.theirArchetype];
      const meet = us && them ? `${esc(us)} 对 ${esc(them)}` : '对阵';
      const steps = [0, 1, 2].map(i => `<i${i === STEP[f.verdict] ? ' class="on"' : ''}></i>`).join('');
      putHtml(slip, `<span class="fc-scale" aria-hidden="true">${steps}</span>
        <strong class="fc-verdict">${VERDICT_ZH[f.verdict] ?? ''}</strong>
        <span class="fc-line"><span class="fc-meet">${meet}</span><span class="fc-why">${esc(reasonText(f))}</span></span>`);
      slip.dataset.verdict = f.verdict;
      const key = `${f.verdict}/${f.reason}/${f.ourArchetype}/${f.theirArchetype}`;
      if (key !== shown) { shown = key; slip.classList.remove('rise'); void slip.offsetWidth; slip.classList.add('rise'); }
      slip.hidden = false;
      requestAnimationFrame(place);
    },
  };
}
