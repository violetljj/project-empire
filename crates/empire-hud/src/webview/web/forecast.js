// The engagement forecast (TASK-249 part 2, GDD §0.5): with own regiments selected and an enemy under
// the cursor, the host sends `engagementForecast`. The same two figures always face inward;
// the arrow between them shows which side has the edge, not a predicted casualty ratio. The WebView never
// sees the battlefield cursor, so the slip sits by the dock, where the selection already lives.

import { placeStrip, reading } from './field-reading.js';

const ARCHETYPE_ZH = { spear: '枪兵', archer: '弓兵', light_cavalry: '轻骑', heavy_cavalry: '重骑' };
const VERDICT_ZH = { advantage: '优势', even: '均势', disadvantage: '劣势' };

// A braced pike and drawn bow have to differ at 36 px. The mounts
// share their gait; the heavy rider adds a lance, barding and a closed helm.
const horse = 'M13 23Q10 19 2 26Q4 20 13 19L30 19Q32 11 39 10L40 7L46 15L44 18L40 16L38 23L34 27L25 26L16 28L10 34L5 34ZM31 28L38 26L43 27L46 33H43L41 30H35L37 35H34ZM17 29L22 27L24 35H21Z';
const figures = {
  spear: `<path d="M11 13Q15 3 22 9L25 13ZM15 15H22L20 19L15 18ZM13 19L20 20L21 26L13 27L7 34H3L9 24ZM16 29L21 28L27 35H22Z"/>
    <path class="fc-trim" d="M20 15L38 7L39 9L21 18ZM37 6L47 4L40 11ZM9 17L14 19L5 24Z"/>
    <path d="M21 18L27 15L32 17L29 26L23 29Z"/><path class="fc-cut" d="M23 19L27 17L24 25Z"/>`,
  archer: `<path d="M8 13L15 7L21 12L18 17L14 14L9 16ZM9 18L18 17L19 23L14 27L6 34H2L10 23L5 19ZM15 28L20 24L26 34H22Z"/>
    <path d="M18 17L33 16L34 19L20 20ZM15 14H41L42 16H18ZM40 12L47 15L40 18Z"/>
    <path class="fc-trim" d="M28 1Q46 14 27 32L32 22Q37 14 28 1ZM4 9L8 11L13 22L10 23Z"/>
    <path d="M29 3L19 15L28 29" fill="none" stroke="currentColor" stroke-width="1.5"/>`,
  light_cavalry: `<path d="${horse}M16 8L21 3L27 7ZM20 9H25L22 12L17 11ZM16 13L23 12L27 18H14ZM24 12L32 14V16L26 15Z"/>
    <path class="fc-trim" d="M20 4L13 1L9 5L15 4L20 6ZM17 11L11 17H4ZM14 20H27L20 26Z"/>`,
  heavy_cavalry: `<path d="${horse}M16 6L20 3L25 5V8H16ZM17 9H25L22 13H17ZM15 13L24 14L28 19H11Z"/>
    <path class="fc-trim" d="M10 18L36 4L44 2L38 7L12 21ZM11 19L26 20L24 30L19 28L15 31L10 27ZM29 19L35 12L39 16L36 25L30 28Z"/>
    <path class="fc-cut" d="M13 21L21 22L16 26ZM31 20L36 15L33 23Z"/>`,
};
const pressure = '<path d="M1 3H36L32 0L46 5L32 10L36 7H1L6 5ZM43 0L55 5L43 10L48 5Z"/>';
const equal = '<path d="M0 4H16L14 1L25 5L14 9L16 6H0ZM56 4H40L42 1L31 5L42 9L40 6H56ZM27 0H29V10H27Z"/>';

export function matchup(f) {
  if (!f || !Object.hasOwn(VERDICT_ZH, f.verdict)
      || !Object.hasOwn(figures, f.ourArchetype) || !Object.hasOwn(figures, f.theirArchetype)) return;
  const flank = (type, ours) =>
    `<span class="fc-flank ${ours ? 'fc-left' : 'fc-right'}" role="img" aria-label="${ours ? '我方' : '敌方'}${ARCHETYPE_ZH[type]}">
      <svg viewBox="0 0 48 36" aria-hidden="true">${figures[type]}</svg>
    </span>`;
  return flank(f.ourArchetype, true) + `<strong class="fc-verdict">${VERDICT_ZH[f.verdict]}
    <svg viewBox="0 0 56 10" aria-hidden="true">${f.verdict === 'even' ? equal : pressure}</svg>
    </strong>` + flank(f.theirArchetype, false);
}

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
      const pairArt = !mixed && !unavailable && matchup(f);
      if (!pairArt) {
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
      const why = reasonText(f, state);
      const hint = f.reason==='condition' || f.reason==='numbers' ? why.split(' · ')[1] : '';
      putHtml(slip, pairArt + `<span class="fc-why" role="note" aria-label="${esc(why)}">${esc(hint || '')}</span>`);
      slip.dataset.verdict = f.verdict;
      const key = `${f.verdict}/${f.reason}/${f.ourArchetype}/${f.theirArchetype}`;
      if (key !== shown) { shown = key; slip.classList.remove('rise'); void slip.offsetWidth; slip.classList.add('rise'); }
      slip.hidden = false;
      place();
    },
  };
}
