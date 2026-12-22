// A different map can spend seconds waiting for its landscape and units.
// Report actual hand-off stages; elapsed time never dismisses the cover.
let interval;
export function coverRestore(cover) {
  if (cover.dataset.restore) return;
  cover.dataset.restore = 'true';
  const heading = document.createElement('strong');
  heading.textContent = '正在切换战场';
  const stage = document.createElement('span');
  stage.textContent = '读取舆图';
  const elapsed = document.createElement('small');
  elapsed.setAttribute('aria-hidden', 'true');
  cover.replaceChildren(heading, stage, elapsed);
  const start = performance.now();
  clearInterval(interval);
  interval = setInterval(() => {
    if (!cover.isConnected) return clearInterval(interval);
    elapsed.textContent = Math.floor((performance.now() - start) / 1000) + ' 秒';
  }, 1000);
}

export function restoreMap(name) {
  const cover = document.getElementById('first-frame');
  if (!cover?.dataset.restore) return;
  cover.querySelector('strong').textContent = name;
  cover.querySelector('span').textContent = '正在确认地景与部队';
}

export function uncover(cover) {
  clearInterval(interval);
  cover.remove();
}

// The first snapshot is a historical baseline, including notices from an
// earlier branch. Never infer the load outcome from its text, tick or slot.
export function createLoadFeedback(toast) {
  const covered = () => !!document.getElementById('first-frame')?.dataset.restore;
  let generation = 0, pending;
  function flush() {
    if (!pending?.ready || covered()) return;
    const { receipt, switched, paused, ended, branch } = pending;
    pending = null;
    if (receipt === 'invalid') return toast('录像校验未通过，已停止回看', 'warn');
    // The replay and practice bars already announce the new mode.
    if (receipt === 'practice' || receipt === 'review') return;
    const resume = switched && paused && !branch && !ended;
    const title = receipt === 'migrate' ? '旧档按当前规则续局'
      : receipt === 'return' ? '已返回切换前的进度'
      : receipt === 'read' ? '已读档' : '';
    if (resume) toast((title || '战场已切换') + '并暂停 · 点时钟左侧继续');
    else if (title) toast(title + (receipt === 'read' ? ' · 可在读档页返回' : ''));
  }
  return {
    begin(message) {
      if (Number.isSafeInteger(message.loadGeneration)) {
        if (message.loadGeneration <= generation) return false;
        generation = message.loadGeneration;
      }
      pending = { receipt: message.receipt, switched: covered(), branch: message.review || message.practice };
      return true;
    },
    frame(state) {
      if (!pending || pending.ready) return;
      pending.ready = true;
      pending.paused = state.paused;
      pending.ended = state.matchEnded;
      flush();
    },
    flush,
  };
}
