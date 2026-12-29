// Reading a vignette should only need the objects, their positions and counts.
// The second half of the meter changes with the picture, not before the action.
import { engraving } from './engraving.js';
import { facade } from './facades.js';

const lamb = `<svg viewBox="0 0 44 40" aria-hidden="true" fill="currentColor">
  <path d="M3 23C0 20 1 13 6 12Q7 7 14 8Q19 4 24 8Q32 6 32 12L26 12L30 21L33 20Q32 27 28 27L29 34H25L22 27Q16 30 12 27L9 34H5L7 25Z"/>
  <path d="M29 11L35 10L42 17L39 21L32 18L28 13L23 11Z"/></svg>`;
const arrow=`<svg viewBox="0 0 50 16" class="fy-arrow" aria-hidden="true"><path d="M1 8H46L37 2M46 8L37 14" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>`;
const repeat=(n,draw)=>Array.from({length:n},(_,i)=>draw(i)).join('');
function icon(key,id) {
  return engraving('controls',key) ?? engraving('units',key)
    ?? facade(key,id,'feudal') ?? engraving('buildings',key);
}
function line(image,label,value='') {
  return `<div class="fy-topic" role="img" title="${label}" aria-label="${label} ${value}"><div>${image}</div>
    <span>${value ? `<b>${value}</b>` : label}</span></div>`;
}
function scale(id,key,amount,n) {
  return `<span class="fy-scale">${icon(key,id)}<i>${repeat(n,i=>`<em class="${i<amount?'fg':''}"></em>`)}</i></span>`;
}
function counter(key,n,id) {
  return `<span class="fy-many">${repeat(n,i=>`<i>${icon(key,id)}</i>`)}</span>`;
}
function sealOfPower(done) {
  return `<svg viewBox="0 0 132 50" aria-hidden="true">
    ${repeat(4,i=>`<g transform="translate(${i*32} 3)">
      <path fill="#304359" d="M1 2H29V22Q29 34 15 41Q1 34 1 22Z"/>
      <path fill="currentColor" d="M1 2H15V41Q1 34 1 22Z"/>
      <path fill="currentColor" opacity="${done?1:0}" d="M15 2H29V22Q29 34 15 41Z"/>
      <path stroke="#eacc96" fill="none" d="M1 2H29V22Q29 34 15 41Q1 34 1 22Z"/>
      <path fill="#163049" d="M15 7L20 18L15 29L10 18Z"/></g>`)}
  </svg>`;
}

export function yieldStory(id, done) {
  const one = k => icon(k,id);
  const trade = (a,b) => a+arrow+b;
  const gain = (key,subject) => line(scale(id,key,done?5:4,5),subject,done?'125%':'100%');
  switch(id) {
    case 'steppe_khanate':
      return trade(line(`<span class="fy-herd">${lamb.repeat(5)}</span>`,'羊群',done?'4':'5'),
        line(one('food'),'粮食',done?'+60':'0'));
    case 'frostwolf_jarldom':
      return trade(line(one('farm'),'袭掠',done?'+8':''),
        line(scale(id,'prestige',done?3:2,3),done?'可晋升':'名望',done?'16':'8 / 12'));
    case 'aegis_kingdom':
      return trade(line(one('estate_manor'),done?'圈内农田':'圈外农田'),gain('food','采集'));
    case 'xuanyao_dynasty':
      return trade(line(`<span class="fy-ward">${one('house')+one('ward_workshop')+one('market')}</span>`,
        done?'匠作坊':'缺市场'),gain('gear','采集'));
    case 'ironforge_guild':
      return trade(line(`<span class="fy-ward">${one('bellows_foundry')+one('guild_armory')}</span>`,
        done?'两坊相邻':'缺军械坊'),gain('gear','冶炼'));
    case 'crescent_sultanate':
      return trade(line(one('gold'),'黄金',done?'165':'300'),
        line(`<span class="fy-contract">${counter('spearman',3,id)}</span>`,'枪兵',done?'× 3':'0'));
    case 'aurelian_empire':
      return trade(line(one('theme_barracks'),done?'军区内':'军区外'),line(sealOfPower(done),'攻击',done?'100%':'50%'));
    case 'solaris_dominion':
      return trade(line(one('militia'),done?'俘虏 × 1':'重伤步兵'),line(one('sun_pyramid'),done?'押送途中':'神殿'));
  }
}
