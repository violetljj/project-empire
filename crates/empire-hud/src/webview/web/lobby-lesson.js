import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { facade } from './facades.js';
import { engraving } from './engraving.js';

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
  brief.querySelector('p:last-of-type').textContent = '开田立城，带守军走出黑林。先占旗位，还是护送商车？';
  brief.querySelector('small').textContent = '左上角查看下一步。两段练习都可跳过，随时续战。';
  button.insertAdjacentHTML('afterbegin', engraving('controls', 'advisor'));
  const [kingdom] = settings.civs;
  $('.lesson-arms').innerHTML = regalia(kingdom) + seal(kingdom, 84);
  route.innerHTML = [
    [facade('farm', kingdom, 'dark'), '开田'],
    [facade('lumber_camp', kingdom, 'dark'), '伐木'],
    [facade('house', kingdom, 'dark'), '安家'],
    [facade('barracks', kingdom, 'dark'), '募兵'],
    [engraving('controls', 'realms'), '出征'],
  ].map(([art, label]) => '<li>' + art + '<span>' + label + '</span></li>').join('');
  return {
    settings,
    strategy(map) { return mapOpenings[map.id] ?? map.question; },
    get active() { return !brief.hidden; },
    load({ maps, civilizations }) {
      button.hidden = !maps.find(m => m.id === settings.skeleton)?.sizes.some(s => s.seats === settings.seats)
        || !settings.civs.every(id => civilizations.some(c => c.id === id));
    },
    show(active) {
      button.setAttribute('aria-pressed', String(active));
      $('#solo').setAttribute('aria-pressed', String(!active));
      brief.hidden = route.hidden = !active;
      for (const node of document.querySelectorAll('.atlas, .muster > .sizes, .roster, .terms')) node.hidden = active;
      $('#start span').textContent = active ? '开始引导' : '开战';
    },
  };
}
