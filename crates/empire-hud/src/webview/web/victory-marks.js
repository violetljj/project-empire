import { engraving } from './engraving.js';
import { sandglass } from './ford-art.js';
import { province } from './race-reading.js';
import { fmt } from './realm-parts.js';

// The same short caption serves the pointer, keyboard and accessibility tree.
// All labels below come from local strings and numeric readings, never player names.
export const mark = (key, label, art, done = false) =>
  `<span class="heg-mark" tabindex="0" role="img" data-mark="${key}" data-met="${done}" aria-label="${label}">${art}</span>`;
const count = (have, goal) => `<b>${have}<i>/${goal}</i></b>`;
const fraction = (have, goal) => goal > 0 ? Math.max(0, Math.min(have / goal, 1)) : 0;

export function duration(key, time, bank) {
  const credit = bank ? '<time class="heg-credit"></time>/' : '';
  return mark(key + '-time', (bank ? '累计净领先 ' : '连续维持 ') + time + ' 即胜',
    `${sandglass}<span>${credit}${time}</span>`);
}

export function spoils(rule, report, held, total) {
  const { troops = 0, buildings = 0, flags = 0, points = 0 } = report ?? {};
  const item = (id, label, n, value) => mark(id, `${label} ${n} × ${value} = ${n*value} 战功`,
    engraving('controls', id) + '<b>' + n + '</b>', n > 0);
  const required = province(total * rule.regionPermille);
  const tip = `战功 ${points}/${rule.target} · 旗权 ${province(held)}/${required}，须领先`;
  return `<div class="heg-spoils">
    ${item('swords','歼敌',troops,rule.unit)}
    ${item('breach','破营',buildings,rule.building)}
    ${item('lowerFlag','夺敌旗',flags,rule.flag)}
    <span class="heg-to" aria-hidden="true"></span>
    ${mark('points',tip,count(points,rule.target),points >= rule.target)}</div>
    <div class="heg-blade" aria-hidden="true"><i style="--fill:${fraction(points,rule.target)}"></i></div>`;
}

export function account(key, icon, label, have, goal) {
  const tip = `${label} ${fmt(have)} / ${fmt(goal)}`;
  return mark(key, tip, icon + count(fmt(have),fmt(goal)) +
    `<span class="heg-gauge" style="--fill:${fraction(have,goal)}"></span>`, have >= goal);
}

// A banner is one *weighted* region, not an identified or scouted location.
// Clip both the last occupied flag and the quota marker at the true fractions.
export function standards({ held, total, needRegions, t }, status) {
  if (!total || !needRegions) return '';
  const flags = Array.from({length:total}, (_, i) =>
    `<i style="--share:${100*fraction(held-i*1000,1000)}%"></i>`).join('');
  const band = `<span class="heg-standards" style="--quota:${t.regionPermille/10}%">${flags}</span>`;
  const tip = `旗权 ${province(held)}/${total} 区 · ${t.regionPermille/10}% · ${status}`;
  return mark('land', tip, band + count(province(held),province(needRegions)), held >= needRegions);
}

export function bindCaption(ledger) {
  const cue = document.createElement('div');
  cue.className = 'heg-cue';
  ledger.append(cue);
  let action = '';
  function read() {
    const over = ledger.querySelector('.heg-mark:hover') || ledger.querySelector('.heg-mark:focus-visible');
    const line = over?.getAttribute('aria-label') || action;
    if (cue.textContent !== line) cue.textContent = line;
    cue.toggleAttribute('data-peek', !!over);
  }
  for (const event of ['pointerover','pointerout','focusin','focusout']) ledger.addEventListener(event, read);
  return next => { action = next; read(); };
}
