// The match itself remains native-owned. Neither seats, seed nor parameters
// can be customised from the page, and the current skirmish stays intact.
import { standard, sandglass } from './ford-art.js';
import { river } from './ford-river.js';

export function chapterBook($, start) {
  const open = $('#challenges'), dialog = $('#chapters'), list = $('#chapter-list');
  dialog.querySelector('header').insertAdjacentHTML('afterbegin', river);
  let embark = null;
  open.onclick = () => {
    dialog.showModal();
    list.firstElementChild?.focus({ preventScroll: true });
  };
  $('#close-chapters').onclick = () => dialog.close();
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
          <span><small></small><strong></strong><span></span></span>
          <span class="chapter-time">${sandglass}<b></b><i aria-hidden="true"></i></span>`;
        button.querySelector('small').textContent = c.kind;
        button.querySelector('strong').textContent = c.title;
        button.querySelector('span span').textContent = c.brief;
        button.querySelector('b').textContent = `${Math.floor(c.limitSeconds / 60)}:${String(c.limitSeconds % 60).padStart(2, '0')}`;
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
