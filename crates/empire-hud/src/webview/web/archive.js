// Saves (save_menu / archive, main agent): the browser client's archive-modal.ts, cut to the desktop host's
// save store and set as the pause menu's scroll unrolled sideways.
//
// In:  state.saves (sent once per list_saves) = [{ slot, name, savedAt ms, tick, mapName, civs: ids,
//      autosave }], state.civNames = { id: name } alongside; state.notices of kind save_done / rejected
//      answer each request.
// Out: {type:'action', actionId: list_saves | save_game {slot, name} | load_game {slot} | delete_save {slot}}.

const TPS = 20;
const QUICK = 'quick';
const pad = n => String(n).padStart(2, '0');
const when = ms => { const d = new Date(ms); return `${d.getMonth() + 1}月${d.getDate()}日 ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const MODE = {
  save: { title: '存档', label: '存档与读档' },
  load: { title: '读档', label: '读取存档' },
};
// The list is grouped, so the kind reads from the heading, not a badge on every row.
const GROUPS = [['manual', '我的存档'], ['kept', '快速与自动存档']];
const kindOf = save => (save.autosave ? 'auto' : save.slot === QUICK ? 'quick' : 'manual');
const gameTime = ticks => {
  const s = Math.floor(ticks / TPS), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return (h ? `${h}:${String(m).padStart(2, '0')}` : String(m)) + `:${String(s % 60).padStart(2, '0')}`;
};

export function createArchive({ esc, send, onLayout, onClose }) {
  const root = document.getElementById('archive');
  root.innerHTML = `<div class="archive-scroll">
      <div class="archive-sheet">
        <h2 id="archive-title" class="archive-title"></h2>
        <form class="archive-save">
          <input class="archive-name" required maxlength="40" autocomplete="off" spellcheck="false" aria-label="存档名称">
          <button type="submit" class="archive-primary">保存</button>
        </form>
        <p class="archive-status" role="status"></p>
        <ul class="archive-list" aria-label="存档"></ul>
        <footer class="archive-foot"><span class="archive-count"></span><button type="button" class="archive-close">关闭<kbd>Esc</kbd></button></footer>
      </div>
    </div>`;
  const $ = sel => root.querySelector(sel);
  const form = $('.archive-save'), nameInput = $('.archive-name'), list = $('.archive-list');
  const status = $('.archive-status'), count = $('.archive-count');
  nameInput.pattern = '.*\\S.*';

  let mode = 'save', saves = null, civNames = {}, state = null;
  let asking = null;        // { slot, verb }: the row waiting for a second click
  let seen = 0;             // the last notice id before our latest request
  let waiting = false;      // a request is out; its notice refreshes the list

  // A mirror match names its civilization once and counts the seats.
  const civs = ids => {
    const names = [...new Set(ids.map(id => civNames[id] ?? id))];
    return names.join('、') + (ids.length > names.length ? `，共 ${ids.length} 国` : '');
  };
  const defaultName = () => `对局 ${gameTime(state?.tick ?? 0)}`;

  function request(actionId, extra = {}) {
    seen = Math.max(seen, ...(state?.notices ?? []).map(n => n.id));
    waiting = actionId !== 'list_saves';
    send({ type: 'action', actionId, ...extra });
  }

  function row(save) {
    const kind = kindOf(save), slot = esc(save.slot);
    const confirm = asking?.slot === save.slot ? asking.verb : null;
    const actions = confirm === 'load' ? `<span class="archive-ask">当前未保存的进度会丢失</span>
          <button type="button" class="archive-go" data-do="load" data-slot="${slot}">确认读取</button>
          <button type="button" data-do="cancel">取消</button>`
      : confirm === 'overwrite' ? `<span class="archive-ask">覆盖为当前进度</span>
          <button type="button" class="archive-go" data-do="overwrite" data-slot="${slot}">确认覆盖</button>
          <button type="button" data-do="cancel">取消</button>`
      : confirm === 'delete' ? `<span class="archive-ask">删除后无法恢复</span>
          <button type="button" class="archive-go grave" data-do="delete" data-slot="${slot}">确认删除</button>
          <button type="button" data-do="cancel">取消</button>`
      : `<button type="button" class="archive-go" data-ask="load" data-slot="${slot}">读取</button>`
        + (mode === 'save' && kind === 'manual' ? `<button type="button" data-ask="overwrite" data-slot="${slot}">覆盖</button>` : '')
        + `<button type="button" class="quiet" data-ask="delete" data-slot="${slot}">删除</button>`;
    return `<li data-kind="${kind}"${confirm ? ' data-asking=""' : ''}>
        <div class="archive-what"><b>${esc(save.name)}</b>
          <span>${esc(save.mapName)}${save.civs?.length ? `<i>${esc(civs(save.civs))}</i>` : ''}</span></div>
        <div class="archive-when"><time>${gameTime(save.tick)}</time><span>${when(save.savedAt)}</span></div>
        <div class="archive-actions">${actions}</div></li>`;
  }

  function draw() {
    $('.archive-title').textContent = MODE[mode].title;
    root.setAttribute('aria-label', MODE[mode].label);
    form.hidden = mode !== 'save';
    if (!saves) { status.textContent = '正在读取存档…'; list.innerHTML = ''; count.textContent = ''; return; }
    const rows = [...saves].sort((a, b) => b.savedAt - a.savedAt);
    status.textContent = rows.length ? '' : mode === 'save' ? '还没有存档。起个名字，保存当前进度。' : '还没有存档。对局中按 F5 快速存档，或在菜单里新建存档。';
    list.innerHTML = GROUPS.map(([group, title]) => {
      const mine = rows.filter(save => (kindOf(save) === 'manual') === (group === 'manual'));
      return mine.length ? `<li class="archive-group"><h3>${title}</h3></li>${mine.map(row).join('')}` : '';
    }).join('');
    count.textContent = rows.length ? `共 ${rows.length} 个存档` : '';
  }

  form.addEventListener('submit', e => {
    e.preventDefault();
    const name = nameInput.value.trim();
    if (!name) return;
    request('save_game', { slot: `manual-${Date.now().toString(36)}`, name });
    nameInput.blur();
  });
  root.addEventListener('click', e => {
    if (e.target === root || e.target.closest('.archive-close')) { close(); return; }
    const ask = e.target.closest('[data-ask]');
    if (ask) { asking = { slot: ask.dataset.slot, verb: ask.dataset.ask }; draw(); return; }
    const act = e.target.closest('[data-do]');
    if (!act) return;
    const slot = act.dataset.slot, save = saves?.find(s => s.slot === slot);
    asking = null;
    if (act.dataset.do === 'load') { request('load_game', { slot }); close(); return; }
    if (act.dataset.do === 'overwrite' && save) request('save_game', { slot, name: save.name });
    if (act.dataset.do === 'delete') request('delete_save', { slot });
    draw();
  });
  // Keys typed into the name stay with the page; Esc first backs out of a question.
  root.addEventListener('keydown', e => {
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); if (asking) { asking = null; draw(); } else close(); }
  });

  function open(next = 'save') {
    mode = next;
    asking = null;
    const fresh = root.hidden;
    root.hidden = false;
    if (fresh) {
      saves = null;
      nameInput.value = defaultName();
      request('list_saves');
    }
    draw();
    onLayout();
  }

  // keepPaused: the menu is taking over, so the match stays paused.
  function close({ keepPaused = false } = {}) {
    if (root.hidden) return;
    root.hidden = true;
    asking = null;
    waiting = false;
    document.activeElement?.blur();
    onClose({ keepPaused });
    onLayout();
  }

  return {
    open,
    close,
    isOpen: () => !root.hidden,
    render(next) {
      state = next;
      if (root.hidden) return;
      if (next.saves) {
        saves = next.saves;
        civNames = next.civNames ?? civNames;
        draw();
      }
      // Our request has been answered: a save, an overwrite or a deletion changed the list.
      if (waiting && (next.notices ?? []).some(n => n.id > seen && (n.kind === 'save_done' || n.kind === 'rejected'))) {
        request('list_saves');
      }
    },
  };
}
