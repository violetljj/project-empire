// Only choices whose seat count and teams match the finished battle arrive
// here. The host revalidates the command against its own catalogue on click.
import { seal } from './heraldry.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { playstyles } from './realm-start.js';
import { civName } from './court.js';

function column(heading, kind, rows) {
  const part = document.createElement('section');
  const title = document.createElement('h3');
  title.innerHTML = medal(kind === 'civ' ? 'crown' : 'castle');
  title.append(heading);
  part.append(title);
  for (const [id, title, detail] of rows) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.id = `match/${kind}/${id}`;
    button.innerHTML = kind === 'civ' ? seal(id, 36) : engraving('controls', 'compass');
    const label = document.createElement('strong');
    label.textContent = title;
    const question = document.createElement('span');
    question.textContent = detail || playstyles[id]?.[2] || '';
    button.append(label, question);
    part.append(button);
  }
  return part;
}

export function createVariations(panel, rematch, onLayout) {
  const band = panel.querySelector('.match-end-band');
  const open = document.createElement('button');
  open.id = 'variate-open';
  open.type = 'button';
  open.innerHTML = engraving('controls', 'compass');
  open.setAttribute('aria-label', '换文明或地图');
  open.dataset.ink = '换文明或地图';
  open.setAttribute('aria-controls', 'variate');
  open.setAttribute('aria-expanded', 'false');
  open.hidden = true;
  rematch.append(open);
  const sheet = document.createElement('div');
  sheet.id = 'variate';
  sheet.hidden = true;
  panel.append(sheet);
  sheet.innerHTML = `<header><button type="button" id="variate-back" aria-label="返回战报" data-ink="返回战报">${engraving('controls', 'retreat')}<kbd>Esc</kbd></button>
    <span id="variate-setting"></span></header>
    <h2 id="variate-title">另选文明或地图</h2>
    <p id="variate-note">沿用原种子、席位、对手和难度。</p>
    <div id="variate-choices"></div>`;
  const back = sheet.querySelector('#variate-back');
  const choices = sheet.querySelector('#variate-choices');
  const current = sheet.querySelector('#variate-setting');
  let state, scroll = 0;

  function flip(show, restore) {
    band.hidden = show;
    sheet.hidden = !show;
    panel.setAttribute('aria-labelledby', show ? 'variate-title' : 'match-end-title');
    panel.setAttribute('aria-describedby', show ? 'variate-note' : 'match-end-reason');
    open.setAttribute('aria-expanded', String(show));
    panel.scrollTop = show ? 0 : scroll;
    if (restore) (show ? back : open).focus({ preventScroll: true });
    onLayout();
  }
  back.addEventListener('click', () => flip(false, true));
  open.addEventListener('click', () => {
    if (open.hidden || !state?.variations) return;
    const { current: field, seed, nations, fields } = state.variations;
    current.textContent = [civName(state), field, '#' + seed].filter(Boolean).join(' · ');
    choices.replaceChildren();
    if (nations.length) choices.append(column('换我的文明', 'civ', nations));
    if (fields.length) choices.append(column('换地图', 'map', fields));
    scroll = panel.scrollTop;
    flip(true, true);
  });
  return next => {
    if (!sheet.hidden && (!next || next.tick < state.tick || next.outcome.tick !== state.outcome.tick
        || next.civId !== state.civId || next.variations?.seed !== state.variations?.seed)) flip(false, false);
    state = next;
    const v = state?.variations;
    open.toggleAttribute('hidden', !(v?.nations?.length || v?.fields?.length));
    if (open.hidden && !sheet.hidden) flip(false, false);
  };
}
