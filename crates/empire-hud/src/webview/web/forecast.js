// The engagement forecast (TASK-249 part 2, GDD §0.5): with own regiments selected and an enemy under
// the cursor, the host sends `engagementForecast` and a small slip rises above the order dock — a
// three-step scale (worse, even, better) with the verdict, who meets whom, and why. The WebView never
// sees the battlefield cursor, so the slip sits by the dock, where the selection already lives.

import { placeStrip, reading } from './field-reading.js';

const ARCHETYPE_ZH = { spear: '枪兵', archer: '弓兵', light_cavalry: '轻骑', heavy_cavalry: '重骑' };
const VERDICT_ZH = { advantage: '优势', even: '均势', disadvantage: '劣势' };
const STEP = { disadvantage: 0, even: 1, advantage: 2 };

function condition(squad, side) {
  if (!squad) return;
  if (squad.state === 'charge_blocked') return side ? '我方冲锋受阻 · 先拉开' : '敌军冲锋受阻 · 趁势接战';
  if (squad.state === 'routing') return side ? '我方溃退 · 先脱离' : '敌军溃退 · 注意援兵';
  if (squad.state === 'withdrawing') return side ? '我方后撤 · 先稳住' : '敌军后撤 · 避免孤追';
  if (squad.stance === 'no_attack' && squad.state !== 'engaged') return side ? '我方停火 · 调整姿态' : '敌方停火 · 留意变阵';
}

// A zero-versus-zero comparison is a tie in the numerical model, not
// a prediction that the two companies would trade evenly in combat.
export function unableToCompare(f, state) {
  if (f?.verdict !== 'even' || reading.field.mixed) return;
  const inactive = id => {
    const squad = state.regiments?.find(r => r.id === id);
    if (!squad) return;
    if (squad.state === 'routing' || squad.state === 'withdrawing') return '撤离';
    if (squad.stance === 'no_attack' && squad.state !== 'engaged') return '停火';
  };
  const ours = inactive(reading.field.company), theirs = inactive(reading.field.foe);
  if (ours && theirs) return ours === theirs ? '双方' + ours + ' · 交战前再看'
    : '我方' + ours + ' · 敌军' + theirs;
}

// A display name is a recognition aid, not a surrogate for the regiment
// model. Keep the actual names even when a visible unit has no archetype.
export function unrankedPair(field) {
  const { mixed, company, foe, ourName, enemyName } = field;
  if (foe == null || !enemyName || (!mixed && !ourName)) return;
  const meeting = (mixed ? '混编' : ourName) + ' 对 ' + enemyName;
  const why = mixed ? '请选一队' : company == null || foe === -1 ? '独立单位' : '资料不足';
  return { meeting, why };
}

export function reasonText({ verdict, reason, ourArchetype, theirArchetype }, state) {
  const them = ARCHETYPE_ZH[theirArchetype] ?? '对方';
  const better = verdict === 'advantage';
  const regiment = id => state.regiments?.find(r => r.id === id);
  switch (reason) {
    case 'counter':
      if (better) return '克制' + them + (ourArchetype === 'spear' ? ' · 正面架枪' : ' · 保持阵形');
      if (theirArchetype === 'spear') return '枪阵克骑 · 避开正面';
      if (ourArchetype === 'archer') return '被' + them + '克制 · 寻找掩护';
      return '被' + them + '克制 · 换兵迎战';
    case 'numbers': return better ? '兵力占优 · 防止分散' : '兵力不足 · 等援军';
    case 'condition':
      // The host compares readiness and approach angle, not hit points.
      return condition(regiment(better ? reading.field.foe : reading.field.company), !better)
        ?? (better ? '接敌态势有利 · 抓住侧翼' : '接敌态势不利 · 正面迎敌');
    default: return '野战估算 · 留意增援';
  }
}

export function createForecast({ esc, putHtml }) {
  const slip = document.getElementById('forecast-slip');
  let shown = '', frame = 0;
  function place() {
    if (!slip.hidden && !frame) frame = requestAnimationFrame(() => {
      frame = 0;
      if (!slip.hidden) placeStrip(slip);
    });
  }
  window.addEventListener('resize', place);
  new ResizeObserver(place).observe(document.getElementById('command-panel'));

  return {
    render(state) {
      const f = state?.engagementForecast;
      const { mixed, company, foe } = reading.field;
      if ((!f && foe == null) || state?.matchEnded || state?.observing) {
        if (!slip.hidden) slip.hidden = true;
        shown = '';
        return;
      }
      const unavailable = unableToCompare(f, state);
      if (unavailable || !f || !Object.hasOwn(ARCHETYPE_ZH, f.ourArchetype) || !Object.hasOwn(ARCHETYPE_ZH, f.theirArchetype)
          || !Object.hasOwn(STEP, f.verdict)) {
        // A chapter objective and a wavering banner take priority over
        // a non-result. A genuine forecast is still drawn in either case.
        if (state?.trial || reading.field.crisis) {
          slip.hidden = true;
          shown = '';
          return;
        }
        const pair = !unavailable && unrankedPair(reading.field);
        const why = unavailable || pair?.why || (mixed ? '混编 · 请只选一支编队' : !f && (company == null || foe === -1)
          ? '独立单位不作编队估算' : '此对阵暂无估算');
        const meeting = pair ? '<span class="fc-meet">' + esc(pair.meeting) + '</span>' : '';
        putHtml(slip, '<strong class="fc-verdict">暂不预判</strong>' + meeting + '<span class="fc-why">' + esc(why) + '</span>');
        slip.dataset.verdict = 'unknown';
        shown = 'unknown';
        slip.hidden = false;
        place();
        return;
      }
      const us = ARCHETYPE_ZH[f.ourArchetype], them = ARCHETYPE_ZH[f.theirArchetype];
      const meet = `${esc(us)} 对 ${esc(them)}`;
      const steps = [0, 1, 2].map(i => `<i${i === STEP[f.verdict] ? ' class="on"' : ''}></i>`).join('');
      putHtml(slip, `<span class="fc-scale" aria-hidden="true">${steps}</span>
        <strong class="fc-verdict">${VERDICT_ZH[f.verdict] ?? ''}</strong>
        <span class="fc-line"><span class="fc-meet">${meet}</span><span class="fc-why">${esc(reasonText(f, state))}</span></span>`);
      slip.dataset.verdict = f.verdict;
      const key = `${f.verdict}/${f.reason}/${f.ourArchetype}/${f.theirArchetype}`;
      if (key !== shown) { shown = key; slip.classList.remove('rise'); void slip.offsetWidth; slip.classList.add('rise'); }
      slip.hidden = false;
      place();
    },
  };
}
