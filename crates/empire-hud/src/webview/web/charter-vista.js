// Small narrative engravings for the field. A schematic route is never a
// camera target. Amounts are read from this seat; a diagram isn't a receipt.
import { facade } from './facades.js';
import { effigy } from './portraits.js';
import { engraving } from './engraving.js';
import { units } from './sigils-units.js';
import { wild } from './sigils-wild.js';
import { unlockEntities } from './court.js';
import { TAG } from './realm-parts.js';

// The host names the pending alternatives but deliberately omits e.g.
// unrevealed facilities. Don't manufacture names or choose a substitute die.
export function branchGifts(state, target, branch, esc) {
  const items = unlockEntities(state, target, branch).map(id => {
    const art = facade(id, state.civId, target, 'hud-svg') ?? effigy(id) ?? engraving('units', id) ?? '';
    return '<span>' + art + esc(state.names[id]) + '</span>';
  });
  return items.length ? '<small class="age-unlocks" aria-label="解锁"><i>解锁</i>' + items.join('') + '</small>' : '';
}

const path = (d, ink = 'ivory') => '<path class="' + ink + '" d="' + d + '"/>';
const thread = d => path(d, 'thread');
const trail = d => path(d, 'trail') + path(d, 'spark');
const group = (x, y, scale, ink, art) =>
  `<g transform="translate(${x} ${y}) scale(${scale})" class="${ink}">${art}</g>`;
const text = (x, y, s, ink = 'ivory') => `<text x="${x}" y="${y}" class="${ink}">${s}</text>`;
const count = value => String(Number(value ?? 0));
const range = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
const chevron = (x, y) => group(x, y, 1, 'lit', path('M-6 -4L3 0L-6 4L-3 0Z', 'lit'));
const hut = (s, id, x, y, size = 50, ink = 'ivory') =>
  group(x - size / 2, y - size * .88, size / 64, ink,
    (facade(id, s.civId, s.age, 'tower-die') ?? '').replace('<svg ', '<svg width="64" height="60" '));
const portrait = (id, x, y, size, ink = 'ivory') => {
  const head = effigy(id)?.replace('class="hud-svg effigy"', 'width="64" height="64"');
  const die = head ?? (Object.hasOwn(units, id) ? '<g transform="scale(2)">' + units[id] + '</g>' : '');
  return group(x - size / 2, y - size, size / 64, ink, die);
};
const coin = (x, y, s = 1) => group(x, y, s, 'lit',
  path('M-7 -6L5 -6L9 0L-11 0Z M-6 -15H5L8 -10H-9Z M-12 4H-1V8H-15Z M3 4H14L17 8H3Z','lit'));
const man = (x, y, scale = 1, ink = 'ivory') => group(x, y, scale, ink,
  '<circle cy="-14" r="2.6"/><path d="M-3 -10Q0 -13 3 -10L5 -3H2L3 0H1L0 -4L-2 0H-4L-3 -3H-5Z"/>');
const foot = (x, y, s = 1, ink = 'ivory') => man(x, y, s, ink) + group(x, y, s, ink,
  '<path d="M-5 -14L-2 -17H2L5 -14ZM-6 -11L0 -10Q1 -4 -3 -2Q-6 -4 -6 -11ZM5 0V-17L4 -18L6 -23L8 -18L6 -17V0Z"/>');
const flag = (x, y, ink = 'lit') => group(x, y, 1, ink,
  '<path d="M-1 0V-34H1V-31Q7 -34 14 -30T29 -31L24 -24L29 -19Q20 -16 14 -20T1 -19V0Z"/>');
const clash = (x, y) => group(x, y, 1, 'lit',
  '<path d="M-19 -22L-11 -20L9 6L13 2L15 4L11 9L16 14L13 17L8 11L4 15L2 13L6 9ZM19 -22L11 -20L3 -10L6 -6Z M-2 2L-7 8L-3 13L-5 15L-9 11L-14 17L-17 14L-12 9L-16 4L-14 2L-10 6L-5 0Z"/>');
const sun = (x, y, r) => group(x, y, r / 20, 'lit',
  '<circle r="20" opacity=".17"/><circle r="13" opacity=".38"/><circle r="9"/>' +
  range(16, i => `<path transform="rotate(${i * 22.5})" d="M0 -15V-22" stroke="currentColor"/>`));

// A shared horizon lets the marks read as one place, not separate buttons.
function strip(type, title, ink, height = 103) {
  const hills = path('M0 69L19 60L43 52L51 54L93 29L105 36L136 22L148 32L165 28L208 50L252 24L278 42L293 34L309 52L354 68L354 72H0Z','mist') +
    path('M0 64L25 52L47 56L68 47L121 64L138 60L175 41L197 50L213 43L248 57L313 48L354 64V72H0Z','mist') +
    thread('M2 73H352M35 76H80M256 76H323M52 14Q56 14 58 17Q60 13 65 13M70 10Q73 10 75 12Q77 9 81 9');
  const horizon = type === 'ward' ? '' : hills;
  return `<svg class="charter-strip" role="img" data-vista="${type}" aria-label="${title}" viewBox="0 0 354 ${height}">${horizon}${ink}</svg>`;
}

// A margin illustration for the existing first-contact hint. The facing,
// distances and figures are an example, never an estimate of enemy numbers.
function skirmish(tags) {
  const has = t => tags.includes(t);
  const screen = x => foot(x,64,1.6,'cool') + foot(x+17,70,1.7,'cool') + foot(x+34,64,1.6,'cool');
  const approach = '<path d="M299 50H202L212 44M202 50L212 56" fill="none" stroke="var(--danger)" stroke-width="2"/>';
  if (has('siege') || has('ranged') && !has('naval') && !has('anti_cavalry') && !has('cavalry')) {
    const siege = has('siege');
    const foe = portrait(siege ? 'battering_ram' : 'archer',235,71,44,'red');
    return strip('flank','绕开正面，从侧后切入',
      foot(31,66,1.4,'cool') + foot(65,66,1.3,'cool') + foe + group(-94,0,1,'red',approach) +
      trail('M69 43C115 -3 299 -2 303 34Q305 52 270 52') +
      group(268,52,-1,'lit',chevron(0,0)),79);
  }
  if (has('naval')) {
    return strip('inland','退到内陆，守住登陆口',
      path('M194 71Q220 52 213 40T234 9Q225 47 265 54T354 68V72Z','mist') +
      thread('M194 71Q220 52 213 40T234 9M230 62H260M311 60H340') +
      screen(44) + portrait('war_galley',288,66,56,'red') + trail('M201 43H99') +
      group(97,43,-1,'lit',chevron(0,0)),79);
  }
  const horse = has('cavalry') && !has('anti_cavalry');
  const bow = horse && has('ranged');
  const opponent = bow ? 'cavalry_archer' : horse ? 'scout_cavalry' : has('anti_cavalry') ? 'spearman' : 'militia';
  const front = horse
    ? path('M103 69L120 25L146 17L155 34L164 21L180 15L192 32L177 17L167 31L155 44L143 22L125 30Z','mist') +
      portrait('spearman',147,69,49,'cool')
    : screen(125);
  const flight = horse ? '' : trail('M56 36Q168 -16 271 34') + chevron(272,34);
  return strip('screen', horse ? '卡住路口，远程留在后排' : '前排拦截，远程在后集火',
    portrait('archer',35,64,36) + front + flight + approach +
    portrait(opponent,316,69,45,'red'),79);
}

function hearth(s) {
  return strip('hearth', '农田供粮，住宅入住、满足需求带动繁荣', sun(258,29,25) +
    hut(s,'farm',37,70,57) + hut(s,'house',137,69,46,'cool') + hut(s,'house',169,69,34,'cool') +
    hut(s,'town_center',288,71,65,'lit') + man(89,68) + man(198,70,.83) +
    trail('M62 43Q83 30 108 43M181 37Q214 20 246 37') + chevron(111,43) + chevron(249,37) +
    text(37,95,'供粮') + text(148,95,'住户') + text(286,95,'繁荣','lit'));
}

function steppe(s) {
  const x = s.civMechanics.plunder.rewards?.find(r => r.trigger === 'raid_resource');
  const target = x?.targetDefIds?.find(id => ['farm', 'lumber_camp'].includes(id));
  return strip('steppe','畜群供粮，袭掠敌方采集点，两者合力晋升',
    hut(s,'steppe_pasture',38,65,50,'cool') + hut(s,'steppe_slaughter_site',98,67,40) +
    (target ? hut({},target,204,65,43,'red') : '') + clash(166,43) +
    trail('M66 25Q156 -14 251 35M211 44H251') + chevron(254,35) + chevron(254,44) +
    hut(s,'town_center',298,70,67,'lit') + text(66,95,'牧场供粮') + text(192,95,'袭掠') + text(298,95,'晋升','lit'));
}

function gold(s) {
  const r = s.civMechanics;
  const due = r.ageProgress?.transitions?.find(t => t.targetAge === s.mechanics?.ageProgress?.targetAge)?.goldCost;
  return strip('gold','商队带回黄金；雇兵和晋升花同一笔钱',
    hut(s,r.mercenary.marketDefId ?? 'market',35,67,54) + trail('M64 58H125') + chevron(128,58) +
    '<g class="haul">' + group(76,30,.8,'cool',units.trade_cart) + '</g>' + coin(146,48,1.1) +
    trail('M171 44Q184 23 205 23H223M171 47Q184 68 205 68H223') + chevron(226,23) + chevron(226,68) +
    hut(s,'town_center',246,37,34,'lit') + foot(240,79,1.2) + foot(253,79,1.1,'cool') +
    text(306,29,due ? '晋升 '+count(due) : '晋升','lit') + text(306,74,'雇兵') +
    text(35,95,'市场') + text(146,95,'黄金','lit'));
}

function fame(s) {
  const f = s.mechanics?.fame, rule = s.civMechanics.fame;
  const earned = f ? '累计 '+count(f.earned) : '累计';
  const balance = f ? '可用 '+count(f.balance) : '可用';
  return strip('saga',`袭掠与击杀赚名望；晋升只看${earned}，召唤英雄只花${balance}`,
    hut({},'house',51,69,45,'red') + foot(14,71,1.14,'cool') + clash(30,34) +
    trail('M82 41Q88 22 110 22H124M82 41Q88 65 110 65H124M204 22H236M204 65H236') +
    chevron(239,22) + chevron(239,65) + text(164,27,earned,'lit') + text(164,70,balance,'cool') +
    hut(s,'town_center',261,39,40,'lit') + portrait(rule.heroDefId,261,82,35,'cool') +
    text(313,27,'晋升','lit') + text(313,70,'召唤','cool') + text(47,95,'袭掠 · 击杀'));
}

function temple(s) {
  const r = s.civMechanics;
  const limit = r.capture.hpThresholdBps;
  return strip('tribute',`猎手打伤敌步兵至生命不足 ${count(limit/100)}%，押回神殿，献贡加层`,
    portrait(r.capture.captorDefIds?.[0] ?? 'eagle_scout',25,64,37,'cool') +
    foot(76,66,1.28,'red') + thread('M49 26H103') +
    `<path stroke="var(--danger)" stroke-width="4" d="M49 26h${54 * limit / 10000}"/>` +
    trail('M105 59H242') + chevron(245,59) +
    '<g class="escort">' + foot(150,54,.96,'cool') + man(166,54,1,'red') + foot(182,54,.96,'cool') + '</g>' +
    sun(297,22,19) + hut(s,r.stagedBuilding.buildingDefId,297,71,60,'lit') +
    text(62,95,'步兵血量 &lt; '+count(limit / 100)+'%') + text(173,95,'押回') + text(297,95,'献贡加层','lit'));
}

function frontier(s) {
  const r=s.civMechanics.district;
  const area='<ellipse cx="101" cy="57" rx="97" ry="21" stroke="var(--cool)" stroke-width="1.4" fill="var(--cool)" fill-opacity=".08" stroke-dasharray="4 3"/>';
  return strip('frontier',`军区兵在本驻所 ${count(r.radiusTiles)} 格内作战；出圈或失去驻所，伤害降至 ${count(r.outsideAttackBps/100)}%`, area +
    hut(s,r.buildingDefIds?.[0],74,66,62,'cool') + foot(139,69,1.12) + foot(154,68,1.06) +
    trail('M162 50H252') + chevron(255,50) + flag(321,64,'red') + foot(277,66,1.1) +
    path('M272 13H282V24H288L277 35L266 24H272Z','red') +
    text(101,98,'军区兵 · 驻所 '+count(r.radiusTiles)+' 格内') +
    text(282,98,'圈外伤害 '+count(r.outsideAttackBps/100)+'%','red'));
}

function foundry(s) {
  const r = s.civMechanics.chain;
  const running = s.mechanics?.rails?.some(x => ['to_mine', 'to_foundry'].includes(x.status));
  const rail = '<g stroke="currentColor" fill="none"><path d="M63 61H203M63 68H203"/>' +
    range(17, i=>`<path d="M${66+i*8} 58v13"/>`)+'</g>';
  const cart = '<g class="' + (running ? 'haul' : 'absent') + '">' +
    group(109,17,1.5,'cool',units.horse_ore_cart)+'</g>';
  return strip('works','木轨连矿与炉坊，军械坊贴着炉坊才能入库',
    rail + group(14,15,1.8,'ivory',wild.stone_mine) + cart +
    hut(s,r?.foundryDefId ?? 'bellows_foundry',221,70,62,'lit') + hut(s,r?.armoryDefId ?? 'guild_armory',310,70,63) +
    thread('M267 24V72') + chevron(270,39) +
    text(44,95,'矿脉') + text(133,95,'木轨') + text(221,95,'炉坊','lit') + text(310,95,'军械坊'));
}

// These lots are a recipe, not claimed world positions: the view exposes only
// matched tags per ward. Never fill an empty lot using a neighbouring ward.
function wardPlan(s, ward, combo, tagName) {
  const m = ward?.combinations.find(c => c.id === combo.id);
  const slots = combo.requiredTags.map((tag, index) => {
    const present = m?.matchedTags.includes(tag);
    const x = 177 + (index - (combo.requiredTags.length - 1) / 2) * 110;
    const y = 52 + Math.abs(177 - x) * .17;
    const ink = present ? 'lit' : 'cool';
    const lot = group(x,y,1,ink, '<path class="plot" d="M-51 0L0 -14L51 0L0 14Z"/>');
    const roof = hut(s,tag,x,y,index === 1 ? 52 : 45, present ? 'lit' : 'absent');
    const label = (present ? '' : '缺') + tagName(tag);
    return lot + roof + text(x,102,label,ink);
  });
  const edge = thread('M8 66L177 18L346 66L177 115Z') + path('M13 66L177 22L341 66L177 111Z', 'mist');
  const road = m?.matchedTags.length === combo.requiredTags.length
    ? trail('M75 74L177 56L279 74Z') : '';
  const detail = combo.requiredTags.map(tag => (m?.matchedTags.includes(tag) ? '有' : '缺') + tagName(tag));
  return strip('ward','同一坊内：' + detail.join('、'),edge + road + slots.join(''),119);
}

export function recommendWard(wards) {
  // Prefer a nearly complete group over an already unlocked one.
  let choice, rank = -1;
  for (const ward of wards ?? []) {
    for (const combo of ward.combinations) {
      const have = combo.matchedTags.length, need = combo.requiredTags.length;
      const score = have > 0 && have < need ? 2 + have/need : have > 0 ? 1 : 0;
      if (score > rank) { choice = { ward, combo }; rank = score; }
    }
  }
  return choice;
}

export function branchVista(s, pick) {
  if (pick?.encounter) return skirmish(pick.encounter);
  const r=s.civMechanics;
  if (!r) return '';
  if (pick === 'age') {
    const uses = key => s.mechanics?.ageProgress?.sources.some(x => x.kind === key);
    if (uses('prosperity')) return hearth(s);
    if (uses('patent')) return strip('patent','完成研究获得专利，可用专利用于晋升',
      path('M9 29Q22 23 33 32V62Q20 55 9 60ZM37 32Q47 24 62 27V60Q49 55 37 62Z M4 34H7V63Q23 60 35 67Q45 61 64 63V34H67V68Q48 64 35 71Q20 65 4 68Z') +
      path('M38 41L43 23L56 14L52 20L68 11L65 25L51 34L57 33ZM35 50L51 24L38 50Z','lit') +
      trail('M75 47H131M199 47H260') + chevron(134,47) + chevron(263,47) +
      group(164,41,1,'lit',path('M-20 -23H17Q14 -18 14 -13V6H-4V14H-24Q-21 11 -21 5V-15Z M-15 -17V-14H10V-17Z M-15 -9V-6H6V-9Z M-15 -1V2H-2V-1Z','lit') +
        path('M4 15L8 8H19L23 15L16 14L13 22L9 14Z','cool') + '<circle cx="13" cy="7" r="8"/>') +
      hut(s,'town_center',299,68,60,'lit') + text(37,95,'完成研究') + text(170,95,'专利','lit') + text(299,95,'晋升'));
  }
  if (r.ward) {
    const { ward, combo } = pick ?? recommendWard(s.mechanics?.wards) ?? {};
    const recipe = r.ward.combinations.find(c => c.id === combo?.id) ?? r.ward.combinations[0];
    if (recipe?.requiredTags.length !== 3 || !recipe.requiredTags.every(t => Object.hasOwn(TAG,t))) return '';
    return wardPlan(s, ward, recipe, t => TAG[t].replace(/^坊区/, ''));
  }
  if (r.capture && r.stagedBuilding) return temple(s);
  if (r.fame) return fame(s);
  if (r.plunder) return steppe(s);
  if (r.district) return frontier(s);
  if (r.chain || s.mechanics?.chain) return foundry(s);
  if (r.mercenary) return gold(s);
  if (r.estate) return hearth(s);
  return '';
}

// The panel's timer may change ten times a second. Leave an unchanged
// drawing mounted so the caravan / escort can finish crossing the page.
const cache = new WeakMap();
export function paintVista(element, state, pick) {
  const html = state && branchVista(state, pick) || '';
  if (cache.get(element) === html) return;
  element.innerHTML = html;
  cache.set(element, html);
}
