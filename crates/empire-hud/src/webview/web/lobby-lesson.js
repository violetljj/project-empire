import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { miniature } from './first-light.js';

export const mapOpenings = {
  blackwood_pass: '隘口之外，两翼牧场也能夺旗。小地图问号标出搜索方向。',
  twin_river_crossings: '分兵看住渡口；只守一座桥，侧翼可能被切断。',
  golden_basin_highlands: '先占坡口再下盆地采金；撤路比金矿更要紧。',
  grass_sea: '伐木场靠城便于送木；草原开阔，留心敌骑绕后。',
  longwater_demesne: '沿河分城，或重兵守王桥；两线兼顾最怕断援。',
  six_rivers: '六国各自为政。先夺两岸商埠，还是过内桥争会盟原？',
};

// The lumber camp gets a log rather than the smith's hammer. Inside
// the preview the diagrams still use the actual in-game buildings.
const timber = `<svg class="field-medal" viewBox="0 0 112 108" aria-hidden="true">
  <circle cx="56" cy="53" r="40" fill="#151515" stroke="var(--brass)"/>
  <circle cx="56" cy="53" r="36" fill="none" stroke="var(--silver)" stroke-dasharray="1 4.65"/>
  <path fill="var(--ink)" d="M9 61 51 16Q67 4 82 18L39 60Q24 50 9 61Z"/>
  <path fill="var(--silver)" d="M41 63 85 20Q102 37 89 52L46 94Q53 76 41 63Z"/>
  <path fill="#646464" d="M42 69 94 33 89 52 46 94Z"/>
  <circle cx="25" cy="79" r="20" fill="var(--ink)" stroke="#181818" stroke-width="3"/>
  <circle cx="25" cy="79" r="10" fill="#494949" stroke="var(--brass)" stroke-width="5"/>
  <path fill="var(--gold)" d="M91 54 79 72H85L72 90H88V99H94V90H109L97 72H103Z"/>
</svg>`;

// Changing modes never edits the solo roster, map, level or seed draft.
export function openingLesson() {
  const settings = { skeleton: 'blackwood_pass', seed: 1000, seats: 2, competitive: false,
    civs: ['aegis_kingdom', 'xuanyao_dynasty'], difficulties: ['casual'] };
  const $ = selector => document.querySelector(selector);
  const button = $('#guided'), brief = $('#lesson-brief'), route = $('#lesson-route');
  const [kingdom] = settings.civs;
  const crest = $('.lesson-arms');
  crest.innerHTML = regalia(kingdom) + seal(kingdom, 84);
  const preview = document.createElement('div');
  preview.className = 'lesson-cut';
  preview.hidden = true;
  crest.after(preview);
  const profile = brief.querySelector('p');
  profile.className = 'lesson-profile';
  profile.innerHTML = `圣盾王国
    <span role="img" tabindex="0" aria-label="单人对战" data-ink="单人对战">${engraving('controls','idle')}</span>
    <span>${engraving('controls','laurel')}休闲</span>`;
  const tip = document.createElement('p');
  tip.className = 'lesson-tip';
  tip.setAttribute('role', 'status');
  brief.append(tip);
  const scenes = [
    ['farm', medal('food'), '开田', '在城边建农田，居民会自动来种粮。'],
    ['lumber_camp', timber, '伐木', '把伐木场建在城边，缩短运木路程。'],
    ['house', medal('homes'), '安家', '建房提高人口上限，为招兵留位置。'],
    ['barracks', medal('army'), '募兵', '选中兵营，训练第一队民兵。'],
    ['move', medal('banner'), '出征', '框选部队，右键点击地面让他们出发。'],
  ];
  route.innerHTML = scenes.map(([, art, label, text],i) =>
    `<li><button type="button" data-preview="${i}" aria-label="预览${label}" aria-controls="lesson-brief"
      data-ink="${text}" aria-pressed="false">${art}<span>${label}</span></button></li>`).join('');
  function showStep(active) {
    for (const b of route.querySelectorAll('button')) b.setAttribute('aria-pressed',String(b === active));
    const step = active && scenes[+active.dataset.preview];
    crest.hidden = !!step;
    preview.hidden = !step;
    preview.innerHTML = step ? miniature(step[0],kingdom,'dark') : '';
    tip.textContent = step ? step[3] : '点击下方图标，预览建城与出征。';
  }
  showStep(null);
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
      for (const node of document.querySelectorAll('.atlas, .muster > .sizes, .roster, #picker, .terms')) node.hidden = active;
      $('#start span').textContent = active ? '开始引导' : '开战';
    },
  };
}
