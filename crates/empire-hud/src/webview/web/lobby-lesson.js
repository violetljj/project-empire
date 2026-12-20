import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { facade } from './facades.js';
import { engraving } from './engraving.js';

// Changing modes never edits the solo roster, map, level or seed draft.
export function openingLesson() {
  const settings = { skeleton: 'blackwood_pass', seed: 1000, seats: 2, competitive: false,
    civs: ['aegis_kingdom', 'xuanyao_dynasty'], difficulties: ['casual'] };
  const $ = selector => document.querySelector(selector);
  const button = $('#guided'), brief = $('#lesson-brief'), route = $('#lesson-route');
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
