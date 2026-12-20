// Saves (save_menu / archive, main agent): the browser client's archive-modal.ts, cut to the desktop host's
// save store and set as the pause menu's scroll unrolled sideways.
//
// In:  state.saves (sent once per list_saves) = [{ slot, name, savedAt ms, tick, mapName, civs: ids,
//      autosave }], state.civNames = { id: name } alongside; state.notices of kind save_done / rejected
//      answer each request.
// Out: {type:'action', actionId: list_saves | save_game {slot, name} | load_game {slot} | delete_save {slot}}.

import { seal } from './heraldry.js';
import { sprig } from './sheets.js';
import { engraving } from './engraving.js';

const TPS = 20;
const QUICK = 'quick';
const pad = n => String(n).padStart(2, '0');
const MODE = {
  save: { title: '存档', label: '存档与读档' },
  load: { title: '读档', label: '读取存档' },
};
const GROUPS = [['manual', '我的存档'], ['kept', '快速与自动存档']];
const kindOf = save => (save.autosave ? 'auto' : save.slot === QUICK ? 'quick' : 'manual');
const gameTime = ticks => {
  const s = Math.floor(ticks / TPS), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return `${h ? h + ':' : ''}${pad(m)}:${pad(s % 60)}`;
};
const prompts = {
  load: ['确认读取', '读取后，当前未保存的进度将丢失'],
  overwrite: ['确认覆盖', '覆盖后，原进度无法恢复'],
  delete: ['确认删除', '删除后无法恢复'],
};

export function createArchive({ esc, send, onLayout, onClose }) {
  const root = document.getElementById('archive');
  root.innerHTML = `<div class="archive-scroll">
      <div class="archive-sheet">
        <h2 id="archive-title" class="archive-title" tabindex="-1">${sprig}<span></span>${sprig}</h2>
        <form class="archive-save">
          <label for="archive-name">存档名称</label>
          <input id="archive-name" class="archive-name" required maxlength="40" autocomplete="off" spellcheck="false" placeholder="输入存档名称">
          <button type="submit" class="archive-primary">${engraving('controls', 'unload')}新建存档</button>
        </form>
        <p class="archive-status" role="status"></p>
        <ul class="archive-list" aria-label="存档"></ul>
        <footer class="archive-foot"><span class="archive-count"></span>
          <span class="archive-preview" aria-hidden="true"></span><span class="archive-receipt" role="status"></span>
          <button type="button" class="archive-close">关闭<kbd>Esc</kbd></button></footer>
      </div>
    </div>`;
  const $ = sel => root.querySelector(sel);
  const form = $('.archive-save'), nameInput = $('.archive-name'), list = $('.archive-list');
  const status = $('.archive-status'), count = $('.archive-count'), title = $('.archive-title');
  const receipt = $('.archive-receipt'), preview = $('.archive-preview');
  const submit = $('.archive-primary'), closeButton = $('.archive-close');
  nameInput.pattern = '.*\\S.*';

  let mode = 'save', saves = null, civNames = {}, state = null;
  let asking = null;        // { slot, savedAt, verb }: the revision awaiting confirmation
  let seen = 0;             // the last notice id before our latest request
  let waiting = null;       // request in flight; its notice refreshes the list
  let returnSlot = null;    // the written slot, or a neighbouring slot after deletion
  let suggested = '';

  // A mirror match names its civilization once and counts the seats.
  const civs = ids => {
    const names = [...new Set(ids.map(id => civNames[id] ?? id))];
    return names.join('、') + (ids.length > names.length ? `，共 ${ids.length} 国` : '');
  };
  const defaultName = () => `对局 ${gameTime(state?.tick ?? 0)}`;

  function syncActions() {
    root.setAttribute('aria-busy', String(!!waiting));
    submit.disabled = !!waiting || !!asking || !nameInput.value.trim();
    nameInput.disabled = !!asking;
    for (const button of list.querySelectorAll('button')) {
      button.disabled = !!waiting || (!!asking && !button.dataset.do);
    }
  }
  function request(actionId, extra = {}) {
    seen = Math.max(0, ...(state?.notices ?? []).map(n => n.id));
    waiting = actionId;
    receipt.removeAttribute('data-tone');
    if (actionId === 'save_game') {
      receipt.textContent = '正在保存…';
      returnSlot = extra.slot;
    } else if (actionId === 'delete_save') receipt.textContent = '正在删除…';
    syncActions();
    send({ type: 'action', actionId, ...extra });
  }

  function row(save) {
    const kind = kindOf(save), slot = esc(save.slot);
    const confirm = asking?.slot === save.slot ? asking.verb : null;
    const actions = confirm ? `<button type="button" class="archive-go${confirm === 'load' ? '' : ' grave'}"
            data-do="${confirm}" data-slot="${slot}" aria-describedby="archive-question">${prompts[confirm][0]}</button>
          <button type="button" data-do="cancel">取消</button>`
      : `<button type="button" class="archive-go" data-ask="load" data-slot="${slot}">读取</button>`
        + (mode === 'save' && kind === 'manual' ? `<button type="button" data-ask="overwrite" data-slot="${slot}">覆盖</button>` : '')
        + `<button type="button" class="quiet" data-ask="delete" data-slot="${slot}">删除</button>`;
    // Automatic slots share a name. Lead with the map so the matches can be told apart.
    const manual = kind === 'manual', date = new Date(save.savedAt);
    const map = save.mapName ?? '';
    const seed = map.match(/\s+#\d+$/)?.[0].trim();
    const name = esc(manual ? save.name : map.replace(/\s+#\d+$/, '') || save.name);
    const tag = [!manual && seed, kind === 'quick' && map && save.name].filter(Boolean).join(' · ');
    const ids = save.civs ?? [];
    const parties = esc(civs(ids));
    const details = [manual && esc(map), parties].filter(Boolean).join('　');
    const marks = !manual && ids.length === 2 && ids[0] !== ids[1];
    const line = marks ? ids.map(id => `${seal(id, 22)}${esc(civNames[id] ?? id)}`).join('　') : details;
    return `<li data-kind="${kind}"${confirm ? ` data-asking="${confirm}"` : ''}>
        <div class="archive-what">
          <div><b>${name}</b>${tag ? `<small>${esc(tag)}</small>` : ''}</div>
          ${confirm ? `<span class="archive-ask" id="archive-question" role="alert">${prompts[confirm][1]}</span>`
            : `<span>${line}</span>`}
        </div>
        <time class="archive-played">${gameTime(save.tick)}</time>
        <div class="archive-when"><time>${pad(date.getHours())}:${pad(date.getMinutes())}</time>
          <span>${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())}</span></div>
        <div class="archive-actions" role="group" aria-label="${name}，对局 ${gameTime(save.tick)}">${actions}</div></li>`;
  }

  function draw() {
    preview.textContent = '';
    title.querySelector('span').textContent = MODE[mode].title;
    root.setAttribute('aria-label', MODE[mode].label);
    form.hidden = mode !== 'save';
    if (!saves) {
      status.textContent = '正在读取存档…';
      list.innerHTML = '';
      count.textContent = '';
      syncActions();
      return;
    }
    const rows = [...saves].sort((a, b) => b.savedAt - a.savedAt);
    status.innerHTML = rows.length ? '' : `${engraving('controls', 'techTab')}<strong>还没有存档</strong>
      <span>${mode === 'save' ? '新建存档，留住当前进度。' : '在战场按 F5 快速存档，或在菜单里新建存档。'}</span>`;
    let columns = '<span>对局时长</span><span>保存时间</span><span>操作</span>';
    list.innerHTML = GROUPS.map(([group, title]) => {
      const mine = rows.filter(save => (kindOf(save) === 'manual') === (group === 'manual'));
      if (!mine.length) return '';
      const groupTitle = group !== 'kept' ? title : mine.every(s => s.autosave) ? '自动存档'
        : mine.every(s => !s.autosave) ? '快速存档' : title;
      const header = `<li class="archive-group"><h3>${groupTitle}</h3>${columns}</li>`;
      columns = '';
      return header + mine.map(row).join('');
    }).join('');
    count.textContent = rows.length ? `共 ${rows.length} 个存档` : '';
    syncActions();
  }

  // Native WebView tooltips may not appear. Reuse the footer to reveal a
  // clipped name without shifting a confirmation under the pointer.
  function inspect(target) {
    const row = asking ? list.querySelector('[data-asking]') : target?.closest('[data-kind]');
    const text = row?.querySelectorAll('.archive-what :is(b, small), .archive-what > span');
    preview.textContent = [...(text ?? [])].filter(el => el.scrollWidth > el.clientWidth)
      .map(el => el.textContent).join('\n');
  }
  list.addEventListener('pointerover', e => inspect(e.target));
  list.addEventListener('pointerleave', () => inspect(list.querySelector(':focus-visible')));
  list.addEventListener('focusin', e => inspect(e.target));
  list.addEventListener('focusout', () => inspect(list.querySelector('[data-kind]:hover')));

  // Restoring focus to Cancel (never Confirm) makes a held Enter harmless.
  function question(next) {
    const previous = asking, scroll = list.scrollTop;
    asking = next;
    receipt.textContent = '';
    draw();
    list.scrollTop = scroll;
    const target = next ? '[data-do="cancel"]'
      : `[data-ask="${previous.verb}"][data-slot="${CSS.escape(previous.slot)}"]`;
    ($(target) ?? title).focus({ preventScroll: true });
  }

  nameInput.addEventListener('focus', () => { if (nameInput.value === suggested) nameInput.select(); });
  nameInput.addEventListener('input', () => {
    submit.disabled = !!waiting || !nameInput.value.trim();
    if (!waiting) receipt.textContent = '';
  });
  form.addEventListener('submit', e => {
    e.preventDefault();
    const name = nameInput.value.trim();
    if (!name || waiting || asking) return;
    request('save_game', { slot: `manual-${Date.now().toString(36)}`, name });
    title.focus();
  });
  root.addEventListener('click', e => {
    if (e.target === root || e.target.closest('.archive-close')) { close(); return; }
    if (waiting || e.detail > 1) return;
    const ask = e.target.closest('[data-ask]');
    if (ask) {
      const { slot, ask: verb } = ask.dataset;
      question({ slot, verb, savedAt: saves.find(s => s.slot === slot).savedAt });
      return;
    }
    const act = e.target.closest('[data-do]');
    if (!act || !asking) return;
    if (act.dataset.do === 'cancel') { question(null); return; }
    const slot = act.dataset.slot, save = saves?.find(s => s.slot === slot);
    if (!save || asking.slot !== slot || asking.verb !== act.dataset.do) return;
    asking = null;
    if (act.dataset.do === 'load') { request('load_game', { slot }); close({ loading: true }); return; }
    if (act.dataset.do === 'overwrite') request('save_game', { slot, name: save.name });
    if (act.dataset.do === 'delete') {
      const slots = [...list.querySelectorAll('[data-ask="load"], [data-do="delete"]')].map(b => b.dataset.slot);
      const i = slots.indexOf(slot);
      returnSlot = slots[i + 1] ?? slots[i - 1] ?? null;
      request('delete_save', { slot });
    }
    draw();
    title.focus();
  });
  // Keys typed into the name stay with the page; Esc first backs out of a question.
  root.addEventListener('keydown', e => {
    e.stopPropagation();
    if (e.isComposing) return;
    if ((e.repeat && e.key === 'Enter') || ['F1','F5','F8'].includes(e.key) || (e.ctrlKey && ['KeyL', 'KeyS'].includes(e.code))) {
      e.preventDefault();
      return;
    }
    if (e.key === 'Escape' || e.key === 'F10') { e.preventDefault(); if (!e.repeat) close(); }
    if (e.key === 'Tab') {
      const first = asking ? $('[data-do].archive-go') : form.hidden ? list.querySelector('button:enabled') ?? closeButton : nameInput;
      const last = asking ? $('[data-do="cancel"]') : closeButton;
      if (e.target === title || (e.shiftKey ? e.target === first : e.target === last)) {
        e.preventDefault(); (e.shiftKey ? last : first).focus();
      }
    }
  });

  function open(next = 'save') {
    mode = next;
    asking = null;
    const fresh = root.hidden;
    root.hidden = false;
    if (fresh) {
      saves = null;
      nameInput.value = suggested = defaultName();
      receipt.textContent = '';
      list.scrollTop = 0;
      request('list_saves');
    }
    draw();
    title.focus();
    onLayout();
  }

  // keepPaused: the menu is taking over, so the match stays paused.
  function close({ keepPaused = false, loading = false } = {}) {
    if (root.hidden) return;
    if (asking && !keepPaused) { question(null); return; }
    root.hidden = true;
    asking = null;
    waiting = returnSlot = null;
    if (root.contains(document.activeElement)) document.activeElement.blur();
    onClose({ keepPaused, loading });
    onLayout();
  }

  return {
    open,
    close,
    isOpen: () => !root.hidden,
    isWaiting: () => !!waiting,
    render(next) {
      state = next;
      if (root.hidden) return;
      if (next.saves) {
        // A refreshed slot is a different decision. Never carry a destructive
        // confirmation over to a replacement save with the same slot name.
        if (asking && asking.savedAt !== next.saves.find(s => s.slot === asking.slot)?.savedAt) {
          asking = null;
          title.focus();
        }
        saves = next.saves;
        civNames = next.civNames ?? civNames;
        if (waiting === 'list_saves') waiting = null;
        const current = document.activeElement;
        const slot = returnSlot ?? (list.contains(current) ? current.dataset.slot : null);
        const verb = returnSlot ? 'load' : current.dataset?.ask;
        draw();
        if (asking) $('[data-do="cancel"]')?.focus({ preventScroll: true });
        else if (slot && verb && (current === title || !current.isConnected)) {
          const button = $(`[data-ask="${verb}"][data-slot="${CSS.escape(slot)}"]`);
          (button ?? title).focus();
        }
        returnSlot = null;
      }
      if (!waiting) return;
      const answer = (next.notices ?? []).find(n => n.id > seen && (n.kind === 'save_done' || n.kind === 'rejected'));
      if (answer?.kind === 'rejected') {
        if (!saves) status.textContent = '无法读取存档列表，请重新打开。';
        receipt.textContent = answer.text;
        receipt.dataset.tone = 'warning';
        returnSlot = waiting = null;
        syncActions();
      } else if (answer && waiting !== 'list_saves') {
        receipt.textContent = answer.text;
        request('list_saves');
      }
    },
  };
}
