// The match itself remains native-owned. Neither seats, seed nor parameters
// can be customised from the page, and the current skirmish stays intact.
import { standard, sandglass } from './ford-art.js';
import { river } from './ford-river.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { seal } from './heraldry.js';

export function chapterBook($, start) {
  const open = $('#challenges'), dialog = $('#chapters'), list = $('#chapter-list');
  dialog.querySelector('header').insertAdjacentHTML('afterbegin', river);
  const close = $('#close-chapters');
  close.dataset.ink = close.textContent;
  close.setAttribute('aria-label', close.textContent);
  close.innerHTML = engraving('controls', 'close');
  const rule = $('#chapters-rule');
  rule.innerHTML = `<span class="chapter-seat" role="img" tabindex="0" aria-label="圣盾王国 · 单人"
      data-ink="圣盾王国 · 单人">${seal('aegis_kingdom', 36)}${engraving('controls','idle')}</span>
    <span class="chapter-goal">${engraving('controls','aim')}限时完成目标或全歼敌军</span>
    <span class="chapter-ban" role="img" tabindex="0" data-ink="无霸业竞赛" aria-label="无霸业竞赛">${medal('crown')}</span>
    <span class="chapter-ban" role="img" tabindex="0" data-ink="不可议和" aria-label="不可议和">${medal('peace')}</span>`;
  let embark = null;
  open.onclick = () => {
    dialog.showModal();
    list.firstElementChild?.focus({ preventScroll: true });
  };
  close.onclick = () => dialog.close();
  dialog.addEventListener('close', () => { if (!embark) open.focus({ preventScroll: true }); });
  dialog.addEventListener('click', event => {
    if (event.target === dialog && !dialog.matches(':hover')) dialog.close();
  });
  return {
    load(chapters) {
      embark = null;
      list.replaceChildren();
      open.hidden = !chapters?.length;
      for (const c of chapters ?? []) {
        const button = document.createElement('button');
        button.type = 'button';
        button.innerHTML = `${standard(c.id)}
          <span><strong></strong><span></span></span>
          <span class="chapter-time">${sandglass}<b></b><i aria-hidden="true"></i></span>`;
        const duration = `${Math.floor(c.limitSeconds / 60)}:${String(c.limitSeconds % 60).padStart(2, '0')}`;
        button.dataset.ink = c.kind + ' · 开始挑战';
        button.setAttribute('aria-label', `${c.title} · ${c.kind} · ${c.brief} 限时 ${duration} · 开始挑战`);
        button.querySelector('strong').textContent = c.title;
        button.querySelector('span span').textContent = c.brief;
        button.querySelector('b').textContent = duration;
        button.onclick = () => { embark = c; dialog.close(); start(c); };
        list.append(button);
      }
    },
    retry() { embark = null; },
    depart() {
      if (!embark) return;
      $('#map-name').textContent = '风磨渡 · ' + embark.title;
      $('#map-tile-count').textContent = '短局挑战 · ' + embark.kind;
      $('#map-preview').hidden = true;
    },
  };
}
