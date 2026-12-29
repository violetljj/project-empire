// Signs use the same 48-unit plate. Ivory is the current object; gold is
// the action or outcome. No painted backdrop or scripted progress.
import { facade } from './facades.js';

const ivory = '#fffae9', gold = '#ffda8f', danger = '#ff9878';
const at = (x, y, art, size=1) => `<g transform="translate(${x} ${y}) scale(${size})">${art}</g>`;
const pen = (d, w=2.3) => `<path d="${d}" stroke="currentColor" stroke-width="${w}"/>`;
const solid = (d, opacity=1) => `<path d="${d}" fill="currentColor" opacity="${opacity}"/>`;
const tint = (color, art) => `<g color="${color}">${art}</g>`;
const circle = (x,y,r) => `<circle cx="${x}" cy="${y}" r="${r}" stroke="currentColor" stroke-width="2.3"/>`;
const coin = circle(24,24,18) + circle(24,24,13) +
  solid('M24 14L27 21L33 24L27 27L24 34L21 27L15 24L21 21Z');
const wheel = x => circle(x,36,6) + solid(`M${x-2} 36l2 -2 2 2 -2 2Z`);
const cart = pen('M5 26V20Q5 7 15 7H31Q40 7 41 21V26ZM14 7Q24 7 24 26M25 7Q34 8 34 26M3 26H44M6 26L8 31M40 26L38 31M19 36H27M39 35H46') +
  solid('M8 23Q8 11 14 11Q20 11 21 23Z',.4) + wheel(13)+wheel(33);
const market = pen('M5 19L10 7H38L43 19Q43 28 33 23Q29 28 24 23Q19 28 15 23Q5 28 5 19ZM15 19L18 7M24 19V7M33 19L30 7M9 26V41H39V26M9 32H33') +
  solid('M5 19L10 7H18L15 19Q15 24 10 24Q5 24 5 19M24 7H30L33 19Q33 24 28 24Q24 24 24 19Z',.54);
const grain = pen('M24 44V15M24 17Q14 10 24 2Q34 10 24 17ZM24 29Q10 28 8 14Q21 15 24 29Q27 15 40 14Q38 28 24 29ZM8 27Q18 28 24 39Q30 28 40 27') +
  solid('M24 17Q14 10 24 2Q34 10 24 17Z');
const log = circle(13,34,8)+circle(13,34,3)+pen('M7 28L28 7C35 1 47 11 41 19L19 40M18 27L31 14M25 29L35 19');
const shield = pen('M24 4Q15 10 7 10V22Q8 36 24 44Q40 36 41 22V10Q33 10 24 4Z') +
  solid('M24 10V38Q13 31 13 22V15Z',.62);
const flag = pen('M10 43V6M11 9Q18 5 26 10T43 10L37 19L42 27Q33 31 26 26T11 26') +
  solid('M10 1L14 5L10 9L6 5ZM12 11Q18 7 25 12V24Q19 20 12 23Z');
const tick = pen('M6 24L19 37L43 10',3.6);
const target = pen('M4 11V4H12M36 4H44V11M4 37V44H12M36 44H44V37') + at(9,9,shield,.625);
const crown = pen('M9 32L4 13L16 21L24 7L32 21L44 13L39 32ZM10 38H38') + solid('M24 16L29 24L24 29L19 24Z');
const arrow = pen('M2 24H43',1.5)+solid('M34 18L47 24L34 30L37 24Z');
const turn = art => `<g transform="translate(48 0) scale(-1 1)">${art}</g>`;
const plot = '<path d="M2 25L24 12L46 25L24 38Z" stroke="currentColor" stroke-width="2.4" stroke-dasharray="5 4"/>';
const mouse = right => '<g class="dawn-mouse"><rect x="10" y="3" width="28" height="42" rx="14" stroke="currentColor" stroke-width="2.4"/>' +
  pen('M10 22H38M24 4V22') + solid(right?'M25 4Q37 5 37 17V21H25Z':'M23 4Q11 5 11 17V21H23Z') + '</g>';
const helm = pen('M4 25H44M8 25Q8 8 24 8Q40 8 40 25M10 30V39L19 43V32M38 30V39L29 43V32M24 5V34') +
  solid('M12 21Q12 14 20 12V21Z',.65);
const watch = pen('M2 24Q24 -4 46 24Q24 52 2 24Z') + circle(24,24,8) + solid('M21 24L24 20L27 24L24 28Z');
const tree = pen('M24 4L11 21H17L6 35H42L31 21H37ZM24 36V44');
const cross = pen('M11 11L37 37M11 37L37 11',3.2);
const die = (x,art,size=1,y=32) => at(x-size*24,y-size*24,art,size);
const link = (x, reverse=false) => die(x,tint(gold,reverse?turn(arrow):arrow),.69);
const pair = (a,b) => die(64,a)+die(136,tint(gold,arrow),1.24)+die(208,tint(gold,b));
const chain = (a,b,c) => die(36,a)+link(86)+die(136,b)+link(186)+die(236,tint(gold,c));

// A trip may pay one resource plus a food bonus. Never replace a sealed
// receipt with the balance of the wallet or a later, unrelated delivery.
function receipt(trip) {
  const icons = {gold:coin,wood:log,food:grain,stone:pen('M3 33L15 10L32 6L45 29L34 41H12ZM3 33L20 25L32 6M20 25L34 41M15 10L20 25')};
  if (!trip || !Object.hasOwn(icons,trip.resource)) return chain(cart,market,tick);
  const items = [[trip.resource,trip.amount]];
  if (trip.bonusFood>0) {
    if (trip.resource==='food') items[0][1]+=trip.bonusFood;
    else items.push(['food',trip.bonusFood]);
  }
  const gains = items.filter(([,n])=>Number.isFinite(n)&&n>0);
  if (!gains.length) return '';
  const stamped = gains.map(([key,n],i) => {
    const y = gains.length===2 ? 17+i*30 : 32;
    const size = gains.length===2 ? .62 : .84;
    const font = Math.min(gains.length===2?22:27,106/(1+String(n).length));
    return die(185,icons[key],size,y) +
      `<text x="210" y="${y}" dominant-baseline="central" font-family="var(--font-number,serif)" font-size="${font}" font-weight="600" fill="currentColor">+${n}</text>`;
  }).join('');
  return die(30,cart) + link(74) + die(118,market) + tint(gold,'<g id="guide-earned">'+stamped+'</g>');
}

// Pick a scene by the current objective, never by matching localised text.
export function lessonScene(plan) {
  if (plan.sketch) return plan.sketch;
  if (plan.action?.enabled && plan.action.kind === 'build') {
    const id = plan.action.id.slice(6);
    if (['farm','lumber_camp','house','barracks','market'].includes(id)) return id;
    if (plan.opening && plan.building === id) return 'opener';
  }
  if (plan.branch === 'flag') return plan.done ? 'secured' : plan.part === 1 ? 'scout' : plan.part === 2 ? 'capture' : 'hold';
  if (plan.branch === 'trade') {
    if (plan.part === 3 && plan.done) return 'paid';
    if (plan.part === 2) return 'scout';
    if (plan.open === 'chooser' || plan.open === 'ledger') return 'upgrade';
  }
  return '';
}

// Installing a foundation may immediately advance the next hint. Do not
// stamp any site "finished" until the host actually says it is complete.
export function siteProgress(lesson) {
  return lesson ? ['farm','lumber_camp','house','barracks'].map(id => lesson.sites[id]?.built ?? -1) : [];
}

export function miniature(scene, civ, age, site, trip) {
  const roof = id => facade(id,civ,age)?.replace('<svg ','<svg x="0" y="1" width="48" height="45" ') ?? '';
  const hall = () => roof('town_center');
  function action() {
    switch (scene) {
      case 'farm': return chain(hall(), grain, pen('M23 14C1 5 2 45 18 43L24 41L30 43C46 45 49 6 26 14M24 18L20 5')+solid('M24 12Q24 2 37 3Q35 13 24 12Z'));
      case 'lumber_camp': return chain(tree,roof(scene),log);
      case 'timber': return pair(roof('lumber_camp'),log);
      case 'house': return pair(roof(scene),circle(19,15,8)+pen('M4 40Q4 27 19 27Q34 27 34 40ZM38 10V24M31 17H45'));
      case 'barracks': return pair(roof(scene),helm);
      case 'train': return chain(mouse(false),roof('barracks'),helm);
      case 'opener':
      case 'place': return roof(site) && chain(roof(site),plot,mouse(false));
      case 'work': {
        const building = roof(site);
        return building && pair(pen('M7 41L29 19M14 9L22 3L43 24L36 31ZM5 34L14 43'),
          `<g opacity=".25">${building}</g><g class="dawn-built">${building}</g>`);
      }
      case 'blocked':
      case 'cliff':
      case 'outside': {
        const obstruction = scene==='blocked'?tree:scene==='outside'?plot:pen('M2 39L13 14L21 24L31 4L46 39Z');
        return pair(tint(danger,obstruction+at(29,-4,cross,.52)),plot+at(13,1,tick,.56));
      }
      case 'box': return pair(mouse(false),target);
      case 'move': return chain(target,mouse(true),plot+solid('M24 18L35 25L24 32L13 25Z'));
      case 'fork': return die(36,flag)+link(86)+die(136,tint(gold,crown))+link(186,true)+die(236,cart);
      case 'scout': return pair(helm,watch);
      case 'contested': return pair(tint(danger,pen('M6 5L14 9L41 39M39 31L31 39M42 5L34 9L7 39M9 31L17 39')),flag);
      case 'capture': return pair(helm,flag);
      case 'hold': return pair(flag,shield);
      case 'secured': return chain(flag,shield,tick);
      case 'upgrade': return chain(hall(),crown,market);
      case 'market': return pair(market,cart);
      case 'choose-cart': return pair(mouse(false),cart);
      case 'dispatch': return chain(cart,mouse(true),market);
      case 'escort': return chain(shield,mouse(true),cart);
      case 'convoy': return die(48,shield)+die(104,cart)+link(161)+die(222,tint(gold,market));
      case 'jam': return pair(cart,tint(danger,circle(24,24,20)+cross));
      case 'return': return pair(cart,market);
      case 'paid': return receipt(trip);
      default: return '';
    }
  }
  const art = action();
  return art ? `<svg viewBox="0 0 272 64" color="${ivory}" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${art}</svg>` : '';
}
