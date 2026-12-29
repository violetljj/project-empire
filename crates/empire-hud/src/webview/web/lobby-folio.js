import { seal } from './heraldry.js';
import { regalia } from './lobby-regalia.js';
import { stageRealms } from './skyline.js';
import { facade } from './facades.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { playstyles } from './realm-start.js';
import { tableau } from './folio-games.js';
import { stories } from './folio-stories.js';
import { warrior } from './folio-warrior.js';

const glyph = (id, civ) => facade(id, civ, 'feudal')
  ?? engraving('units', id) ?? engraving('controls', id) ?? engraving('controls','rally');
const pages = [['hammer','试玩'], ['army','兵种'], ['banner','开局']];
const advance = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M13 5L20 12L13 19M3 12H20"/></svg>';

function itinerary(id, step) {
  const stops = stories[id].path;
  const next = (step + 1) % stops.length;
  const go = next ? '下一步' : '回到起点';
  const points = [[634,528],[897,342],[1150,508],[1391,308]];
  const scene = `<div class="folio-road"><svg viewBox="0 0 1600 900" preserveAspectRatio="none" aria-hidden="true">
    <path d="M634 528C710 542 801 341 897 342S1057 510 1150 508S1269 309 1391 308" stroke="var(--gold)" stroke-dasharray="4 10" stroke-width="4" stroke-linecap="round" fill="none"/>
    </svg>${stops.map(([key, name], i) => `<button type="button" data-stop="${i}" aria-pressed="${i === step}"
      aria-label="第 ${i + 1} 步，${name}" style="left:${points[i][0]/16}%;top:${points[i][1]/9}%">
      <i>${glyph(key, id)}</i><span>${name}</span></button>`).join('')}
    </div>`;
  const note = `<h3>${stops[step][1]}</h3><p>${stops[step][2]}</p>
    <div class="folio-count" role="img" aria-label="第 ${step + 1} 步，共 ${stops.length} 步">${stops.map((_,i)=>`<i class="${i<=step?'filled':''}"></i>`).join('')}</div>
    <button type="button" class="folio-try" data-next aria-label="${go}，${stops[next][1]}" data-ink="${go}">
      ${next ? advance : engraving('controls','patrol')}${stops[next][1]}</button>`;
  return {scene,note};
}

function hero(id) {
  const [model, name, role, tip] = stories[id].unit;
  const scene=`<div class="folio-figure" data-warrior="${model}" aria-hidden="true">${warrior(model)}</div>`;
  const note=`<h3>${name}</h3>
    <div class="folio-tally">${glyph(model,id)}${role}</div>
    <div class="fy-controls">
      <button class="fy-rule" type="button" aria-expanded="false" aria-controls="fy-tip"
        data-ink="战术建议" aria-label="战术建议">${engraving('controls','advisor')}</button>
    </div>
    <p id="fy-tip" hidden>${tip}</p>`;
  return {scene,note};
}

export function installFolio({ current, choose, closePicker }) {
  const dialog = document.querySelector('#folio');
  const rail = dialog.querySelector('.folio-rail');
  const title = dialog.querySelector('h2');
  const rise = dialog.querySelector('.folio-rise');
  rise.tabIndex = 0;
  rise.setAttribute('role','img');
  rise.innerHTML = engraving('controls','ageUp');
  const condition = document.createElement('span');
  rise.append(condition);
  const page = dialog.querySelector('.folio-page');
  const illustration = dialog.querySelector('.folio-scene');
  const apply = dialog.querySelector('.folio-apply');
  const entrance = document.querySelector('#explore');
  const fromSeat = document.querySelector('#inspect-civ');
  let setScene, index, leaf, trial, step, seat, nations=[];
  function paint(next, focus = false, opening = false) {
    leaf = next;
    for (const button of dialog.querySelectorAll('.folio-leaves button')) {
      button.setAttribute('aria-pressed', String(+button.dataset.leaf === leaf));
    }
    const {id} = nations[index];
    setScene(leaf===1 ? 'unit:'+id : id, opening);
    const { scene, note } = leaf === 0 ? tableau(id,trial) : leaf === 1 ? hero(id) : itinerary(id,step);
    dialog.dataset.leafPage = leaf;
    dialog.classList.toggle('folio-complete', trial && leaf===0);
    illustration.innerHTML = scene;
    page.innerHTML = note;
    // The trial vignette supplies native titles. Use the same caption as
    // the rest of the book, including keyboard access to numeric yields.
    for (const item of page.querySelectorAll('[title]')) {
      item.dataset.ink = item.title;
      item.removeAttribute('title');
      if (item.matches('.fy-topic')) item.tabIndex = 0;
    }
    const action = illustration.querySelector('.folio-site');
    if (action) action.setAttribute('aria-label', action.textContent.trim());
    if (focus) (page.querySelector('.folio-try') ?? illustration.querySelector('.folio-site'))?.focus({preventScroll:true});
  }
  function select(i, opening = false) {
    index = i;
    trial = false;
    step = 0;
    const {id, displayName} = nations[i];
    title.textContent = displayName;
    condition.textContent = playstyles[id]?.[0] ?? stories[id].rise;
    rise.dataset.ink = stories[id].rise;
    rise.setAttribute('aria-label', stories[id].rise);
    dialog.querySelector('.folio-seal').innerHTML = regalia(id)+seal(id,72);
    apply.setAttribute('aria-label', '选用' + displayName);
    apply.dataset.ink = '选用' + displayName;
    for (const [j, b] of [...rail.children].entries()) {
      b.setAttribute('aria-pressed', String(j === index));
      b.tabIndex = j === index ? 0 : -1;
    }
    paint(leaf,false,opening);
  }
  function open(i, id) {
    if (!nations.length || dialog.open || document.querySelector('#table').dataset.session) return;
    seat = i;
    leaf = 0;
    setScene ??= stageRealms(dialog.querySelector('.theatre'));
    select(Math.max(0,nations.findIndex(c=>c.id === id)), true);
    dialog.showModal();
    rail.children[index].focus({preventScroll:true});
  }
  entrance.addEventListener('click',()=>open(0,current()));
  fromSeat.addEventListener('click',()=>open(+fromSeat.dataset.seat,
    document.querySelector('#picker .previewing')?.dataset.civ));
  dialog.querySelector('.folio-leaves').innerHTML = pages.map(([icon,text],i) =>
    `<button type="button" data-leaf="${i}" aria-label="${text}" data-ink="${text}">${medal(icon)}<span>${text}</span></button>`).join('');
  dialog.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.matches('[data-nation]')) select(+b.dataset.nation);
    if (b.matches('[data-leaf]')) paint(+b.dataset.leaf);
    if (b.matches('[data-trial]')) { trial = !trial; paint(0, e.detail === 0); }
    if (b.matches('.fy-rule')) {
      const note = page.querySelector('#fy-tip');
      note.hidden = !note.hidden;
      b.setAttribute('aria-expanded', String(!note.hidden));
    }
    if (b.matches('[data-stop], [data-next]')) {
      const advance = b.hasAttribute('data-next');
      step = advance ? (step + 1) % stories[nations[index].id].path.length : +b.dataset.stop;
      paint(2, advance);
      if (!advance && !e.detail) illustration.querySelector('[aria-pressed=true]').focus();
    }
    if (b.matches('.folio-back')) dialog.close();
    if (b === apply) {
      const id = nations[index].id;
      dialog.close();
      if (fromSeat.closest('#picker:not([hidden])')) closePicker();
      choose(seat,id);
      document.querySelector(`[data-pick="${seat}"]`)?.focus({preventScroll:true});
    }
  });
  dialog.addEventListener('close', () => { if (!dialog.open) { page.replaceChildren(); illustration.replaceChildren(); } });
  dialog.addEventListener('keydown', e => {
    e.stopPropagation(); // Escape dismisses just this page, not its underlying mode.
    if (e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
    const step = { ArrowLeft:-1, ArrowRight:1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const row = e.target.closest('.folio-road, .folio-leaves');
    if (row) {
      const buttons=[...row.querySelectorAll('button')];
      const next = buttons[(buttons.indexOf(e.target)+buttons.length+step)%buttons.length];
      next.focus(); next.click();
    } else {
      select((index+nations.length+step)%nations.length);
      rail.children[index].focus({preventScroll:true});
    }
  });
  return catalog => {
    if (dialog.open) dialog.close();
    nations = catalog.civilizations.filter(c=>Object.hasOwn(stories, c.id));
    entrance.hidden = fromSeat.hidden = !nations.length;
    rail.replaceChildren(...nations.map(({id,displayName}, i) => {
      const b = document.createElement('button');
      b.type='button'; b.dataset.nation = i;
      b.innerHTML = seal(id,58)+'<b></b>';
      b.dataset.ink = stories[id].motif;
      b.setAttribute('aria-label', displayName + '，' + stories[id].motif);
      b.querySelector('b').textContent = displayName;
      return b;
    }));
  };
}
