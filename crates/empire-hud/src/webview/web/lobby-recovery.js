// Keep version-copy deliberately independent from invite-copy. Only an allowlisted
// compatibility tuple may be copied, never room state, an endpoint or a diagnostic.
export function identity(data) {
  return typeof data?.protocol === 'string' && /^\d{1,6}$/.test(data.protocol)
    && typeof data.simulation === 'string' && /^desktop-\d{1,6}(?:\.r\d{1,5})?$/.test(data.simulation)
    && typeof data.content === 'string' && /^[a-f0-9]{16}$/i.test(data.content)
    ? `协议 ${data.protocol} · ${data.simulation} · 内容 ${data.content}` : '';
}

export function mismatch(local, remote) {
  if (!identity(local) || !identity(remote)) return '';
  if (local.protocol !== remote.protocol) return '协议不同';
  if (local.simulation !== remote.simulation) return '规则不同';
  if (local.content !== remote.content) return '内容不同';
  return '';
}

export function createRecovery({ fallback }) {
  const panel = document.createElement('div');
  panel.id = 'net-recovery';
  panel.innerHTML = `<div class="net-retry" hidden></div>
    <div class="net-version" hidden>
      <span></span><button type="button" title="仅复制协议、模拟和内容版本，不含房间码或地址">复制版本</button>
    </div>
    <input type="text" aria-label="手动复制联机版本" readonly hidden>`;
  document.getElementById('net-note').after(panel);
  const actions = panel.querySelector('.net-retry');
  const version = panel.querySelector('.net-version');
  const title = version.querySelector('span');
  const copy = version.querySelector('button');
  const manual = panel.querySelector('input');
  let local, restore;
  function clear() {
    actions.hidden = manual.hidden = true;
    copy.textContent = '复制版本';
    clearTimeout(restore);
  }
  copy.addEventListener('click', async () => {
    const text = identity(local);
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      copy.textContent = '已复制';
    } catch {
      manual.value = text;
      manual.hidden = false;
      manual.focus();
      manual.select();
      copy.textContent = '按 Ctrl+C';
    }
    clearTimeout(restore);
    restore = setTimeout(() => { copy.textContent = '复制版本'; }, 1900);
  });
  manual.addEventListener('blur', () => { manual.hidden = true; });
  actions.addEventListener('click', event => {
    const action = event.target.closest('button')?.dataset.next;
    if (!action) return;
    clear();
    fallback(action);
  });

  return {
    clear,
    receive(info) {
      if (!identity(info)) return;
      local = info;
      version.hidden = false;
      title.textContent = `协议 ${info.protocol} · ${info.simulation} · ${info.content.slice(0, 8)}`;
      title.title = identity(info);
    },
    mismatch(other) { return mismatch(local, other); },
    choices(route, provider, creating) {
      const options = [];
      if (route === 'quick' && creating) {
        const other = provider === 'cloudflare' ? 'localhost.run' : 'cloudflare';
        options.push([other, other === 'cloudflare' ? '改用 Cloudflare' : '改用 localhost.run']);
      }
      if (route !== 'manual') options.push(['manual', '自定义中继']);
      if (route !== 'lan') options.push(['lan', '局域网']);
      actions.innerHTML = options.map(([key, label]) =>
        `<button type="button" data-next="${key}">${label}</button>`).join('');
      actions.hidden = !options.length;
    },
  };
}
