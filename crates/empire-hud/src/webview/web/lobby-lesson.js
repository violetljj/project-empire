import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { facade } from './facades.js';
import { engraving } from './engraving.js';
import { miniature } from './first-light.js';

export const mapOpenings = {
  blackwood_pass: '隘口之外，两翼牧场也能夺旗。小地图问号标出搜索方向。',
  twin_river_crossings: '分兵看住渡口；只守一座桥，侧翼可能被切断。',
  golden_basin_highlands: '先占坡口再下盆地采金；撤路比金矿更要紧。',
  grass_sea: '伐木场靠城便于送木；草原开阔，留心敌骑绕后。',
  longwater_demesne: '沿河分城，或重兵守王桥；两线兼顾最怕断援。',
  six_rivers: '六国各自为政。先夺两岸商埠，还是过内桥争会盟原？',
};

// Changing modes never edits the solo roster, map, level or seed draft.
export function openingLesson() {
  const settings = { skeleton: 'blackwood_pass', seed: 1000, seats: 2, competitive: false,
    civs: ['aegis_kingdom', 'xuanyao_dynasty'], difficulties: ['casual'] };
  const $ = selector => document.querySelector(selector);
  const button = $('#guided'), brief = $('#lesson-brief'), route = $('#lesson-route');
  button.insertAdjacentHTML('afterbegin', engraving('controls', 'advisor'));
  const [kingdom] = settings.civs;
  const crest = $('.lesson-arms');
  crest.innerHTML = regalia(kingdom) + seal(kingdom, 84);
  const preview = document.createElement('div');
  preview.className = 'lesson-cut';
  preview.hidden = true;
  crest.after(preview);
  const scenes = [
    ['farm', '开田', '城边建田，居民会自动来种粮。'],
    ['lumber_camp', '伐木', '靠城伐木，便于送回木材。'],
    ['house', '安家', '建房提高人口上限，为招兵留位置。'],
    ['barracks', '募兵', '选中兵营，就能训练第一队民兵。'],
    ['move', '出征', '框选部队，右键地面让他们出发。'],
  ];
  route.innerHTML = scenes.map(([scene, label, tip],i) => {
    const art = scene === 'move' ? engraving('controls','realms') : facade(scene,kingdom,'dark');
    return `<li><button type="button" data-preview="${i}" title="${tip}" aria-pressed="false">${art}<span>${label}</span></button></li>`;
  }).join('');
  function showStep(active) {
    for (const b of route.querySelectorAll('button')) b.setAttribute('aria-pressed',String(b === active));
    const step = active && scenes[+active.dataset.preview];
    crest.hidden = !!step;
    preview.hidden = !step;
    preview.innerHTML = step ? miniature(step[0],kingdom,'dark') : '';
  }
  route.addEventListener('click', e=>{
    const b = e.target.closest('button');
    if (b) showStep(b.getAttribute('aria-pressed') === 'true' ? null : b);
  });
  return {
    settings,
    strategy(map) { return mapOpenings[map.id] ?? map.question; },
    get active() { return !brief.hidden; },
    load({ maps, civilizations }) {
      button.hidden = !maps.find(m => m.id === settings.skeleton)?.sizes.some(s => s.seats === settings.seats)
        || !settings.civs.every(id => civilizations.some(c => c.id === id));
    },
    show(active) {
      if (!active) showStep(null);
      button.setAttribute('aria-pressed', String(active));
      $('#solo').setAttribute('aria-pressed', String(!active));
      brief.hidden = route.hidden = !active;
      for (const node of document.querySelectorAll('.atlas, .muster > .sizes, .roster, .terms')) node.hidden = active;
      $('#start span').textContent = active ? '开始引导' : '开战';
    },
  };
}
