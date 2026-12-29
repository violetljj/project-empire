import { medal } from './field-icons.js';
import { engraving } from './engraving.js';

// Lobby cutouts follow the field's silver engravings. Only constant shapes
// and captions enter this module; room identities and addresses stay in the view.
const cuts = {
  link: 'M10 17 5 22a4 4 0 0 0 6 6l7-7a4 4 0 0 0 0-6M22 15l5-5a4 4 0 0 0-6-6l-7 7a4 4 0 0 0 0 6M11 21 21 11',
  copy: 'M10 10h17v19H10zM20 5V3H4v20h1M15 16h7m-7 6h5',
  paste: 'M10 6H5v22h21V6h-5M11 3h9v6h-9zM15 13v10m-4-4 4 4 4-4',
  relay: 'M3 16h5m16 0h5M11 6h10v7H11zM11 19h10v7H11zM16 13v6',
  code: 'M5 11 8 6h16l4 5v11l-4 4H8l-4-4ZM11 14v4m5-4v4m5-4v4',
  signal: 'M4 28v-3m6 3v-9m6 9V13m6 15V8m6 20V3',
  waiting: 'M6 3h20M6 29h20M9 4v6l14 12v6M23 4v6L9 22v6M13 10h6m-6 15h6',
  out: 'M15 4H5v24h10m-2-12h16m-6-6 6 6-6 6',
};

export function mark(name) {
  if (!Object.hasOwn(cuts, name)) return engraving('controls', name, 'net-mark');
  return `<span class="net-mark" aria-hidden="true"><svg viewBox="0 0 32 32" fill="none"
    stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"
    focusable="false"><path d="${cuts[name]}"/></svg></span>`;
}

export function caption(node, title) {
  node.setAttribute('aria-label', title);
  node.dataset.ink = title;
}

export function mountMarks(page) {
  const $ = id => document.getElementById(id);
  for (const [button, art, text] of [
    [page.querySelector('[data-network="create"]'), 'castle', '创建'],
    [page.querySelector('[data-network="join"]'), 'peace', '加入'],
    [$('show-seats'), 'banner', '席位'], [$('show-rules'), 'scroll', '房规'],
  ]) {
    caption(button, button.textContent);
    button.innerHTML = medal(art) + text;
  }
  for (const [id, glyph, hint] of [
    ['net-routes', 'relay', '连接方式'], ['net-seats', 'realms', '我的席位'],
    ['net-providers', 'network', '临时转发服务'], ['net-name', 'idle', '玩家名'],
  ]) {
    const input = $(id);
    const label = input.previousElementSibling;
    caption(input, hint);
    label.dataset.ink = hint;
    label.innerHTML = glyph === 'network' ? medal(glyph) : mark(glyph);
  }
  for (const [id, glyph, title] of [
    ['share-rule', 'pop', '共管'], ['deputy-rule', 'steward', '副官'],
  ]) {
    const toggle = $(id);
    const name = toggle.getAttribute('aria-label');
    const note = toggle.querySelector('small');
    toggle.dataset.ink = name + ' · ' + note.textContent;
    toggle.setAttribute('aria-description', note.textContent);
    toggle.firstElementChild.innerHTML = mark(glyph) + title;
  }
  for (const [id, glyph] of [
    ['net-direct', 'link'], ['net-leave', 'out'], ['leave-no', 'home'],
    ['net-disconnect', 'close'], ['net-paste', 'paste'],
  ]) $(id).insertAdjacentHTML('afterbegin', mark(glyph));
  const hint = $('net-copy-hint');
  const wrap = document.createElement('span');
  wrap.className = 'net-copy-title';
  wrap.innerHTML = mark('copy');
  hint.replaceWith(wrap);
  wrap.append(hint);
  const refresh = $('net-refresh');
  caption(refresh, '刷新附近的房间');
  refresh.replaceChildren(refresh.querySelector('svg'));
}
