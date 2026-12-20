// Discovery and invitation material stay inside the active page. In particular,
// never send network traffic during solo play or persist a temporary invitation.
const $ = id => document.getElementById(id);
const shortCode = /^[A-Z0-9]{6}$/;
const invitation = /^EM[12]:[A-Z0-9]{6}:[a-z0-9.-]{1,67}:[0-9a-fA-F]{32}$/;

export function createLink({ live, submit, esc, maps, mapPrint, join, invalid, message }) {
  const code = $('net-code'), relay = $('net-relay'), service = $('net-service');
  const routes = $('net-routes'), results = $('net-results'), nearby = $('nearby');
  const contact = $('net-contact'), fallback = $('net-clipboard');
  let channel, route, mode, active, pending, poll, publicAvailable, rooms;
  let key, localOwner, copyTimer, originalLabel;
  let provider = 'localhost.run';

  function discover() {
    if (!live || !channel || active || pending) return;
    submit({ action: 'lan', request: { action: 'discover', scope: channel } });
  }

  function draw() {
    const joining = mode === 'join', quick = route === 'quick', local = channel === 'lan';
    const choices = local ? [['lan', '自动发现']] : [['quick', '临时邀请']];
    if (!local && publicAvailable) choices.push(['public', '短码服务']);
    choices.push(['manual', '自定义中继']);
    const html = choices.map(([id, name]) =>
      `<button type="button" role="radio" data-route="${id}" aria-checked="${id === route}" tabindex="${id === route ? 0 : -1}">${name}</button>`).join('');
    if (routes.dataset.content !== html) {
      routes.innerHTML = html;
      routes.dataset.content = html;
    }
    $('net-address').hidden = route !== 'manual';
    $('net-tunnel').hidden = joining || !quick;
    $('net-code-label').textContent = quick ? '邀请码' : '房间码';
    code.placeholder = quick ? '粘贴完整邀请码' : '6 位房间码';
    code.classList.toggle('long', quick);
    $('net-destination').textContent = local ? '局域网' : '公网联机';
    $('net-title').textContent = quick ? '受邀出征' : route === 'lan' ? '附近的战局' : '凭码会合';
    $('net-caption').textContent = quick ? inviteHint() : route === 'lan'
      ? '点选同一网络中的房间，或输入房间码。' : '请与房主使用相同的中继服务。';
    service.textContent = quick ? tunnelNote(joining)
      : !joining && route === 'lan' ? '自动在本机开房，同一网络的玩家可发现房间。房主离开即结束。'
      : route === 'public' ? '使用预设的公网服务，凭 6 位房间码加入。' : '';
    service.hidden = !service.textContent;
    nearby.hidden = !joining || route !== 'lan';
    if (nearby.hidden || pending || active) {
      clearInterval(poll);
      poll = undefined;
    } else if (!poll) {
      if (rooms === undefined) $('net-search').textContent = live ? '正在查找房间…' : '请在桌面客户端中联机。';
      discover();
      poll = setInterval(() => { if (!document.hidden) discover(); }, 5000);
    }
  }

  function inviteHint() {
    return invitation.test(code.value) ? '受邀加入房间 ' + code.value.split(':')[1] : '粘贴朋友发来的完整邀请码。';
  }

  function tunnelNote(joining) {
    if (joining) {
      const via = code.value.startsWith('EM2:') ? 'localhost.run' : code.value.startsWith('EM1:') ? 'Cloudflare' : '第三方服务';
      return `仅接受朋友的邀请。对局通过 ${via} 临时转发，房主离开即结束。`;
    }
    const setup = provider === 'cloudflare' ? '经 Cloudflare 转发，首次下载约 56 MB。'
      : '通过 Windows OpenSSH 连接 localhost.run 转发；如有本地 HTTP 代理则使用。';
    return setup + '房主离开即结束，请只把邀请码发给朋友。';
  }

  function choose(next) {
    if (route === 'quick' && next !== 'quick' && !shortCode.test(code.value.toUpperCase())) code.value = '';
    route = next;
    message();
    code.removeAttribute('aria-invalid');
    relay.removeAttribute('aria-invalid');
    draw();
  }
  function receive(reply) {
    if (!channel || active || pending) return;
    if (typeof reply.publicAvailable === 'boolean') publicAvailable = reply.publicAvailable;
    if (channel === 'lan' && reply.scope !== 'public') {
      rooms = reply.rooms ?? [];
      $('net-search').textContent = reply.unavailable ? '无法搜索房间，请选择自定义中继并填写房主的地址。'
        : !rooms.length ? '尚未发现房间。请确认与房主在同一网络。' : '';
      const html = rooms.map((r, index) => {
        const available = r.occupied < r.seats || r.allowCoRule;
        return `<button type="button" data-room="${index}"${available ? '' : ' disabled'}>
          <span class="nearby-map" aria-hidden="true">${maps(r.templateId) ? mapPrint(r.templateId) : ''}</span>
          <span class="nearby-host"><strong>${esc(r.hostName)}</strong>
            <small>${esc(maps(r.templateId) ?? '未知地图')} · ${esc(r.code)}</small></span>
          <span class="nearby-seats">${esc(r.occupied)} / ${esc(r.seats)}
            <small>${!available ? '已满' : r.allowCoRule ? '可共管' : '加入'}</small></span>
        </button>`;
      }).join('');
      if (html !== results.dataset.content) {
        results.dataset.content = html;
        results.innerHTML = html;
      }
    }
    draw();
  }

  function details(selected) {
    const data = { scope: route };
    if (route === 'quick' && mode === 'create') data.provider = provider;
    if (route === 'manual') {
      try {
        const url = new URL(relay.value.trim());
        if (!['ws:', 'wss:'].includes(url.protocol) || !url.host || url.hash || url.password || url.username) throw Error();
        data.relay = relay.value.trim();
      } catch {
        return invalid(relay, '请填写以 ws:// 或 wss:// 开头的中继地址。');
      }
    }
    if (mode === 'join') {
      if (selected && route === 'lan') {
        code.value = selected.code;
        data.relay = selected.relay;
      }
      data.code = code.value.trim();
      if (route === 'quick') {
        if (!invitation.test(data.code)) return invalid(code, '请粘贴以 EM1: 或 EM2: 开头的完整邀请码，不能只填 6 位房间码。');
      } else {
        data.code = data.code.toUpperCase();
        if (!shortCode.test(data.code)) return invalid(code, '请输入 6 位房间码。');
      }
    }
    return data;
  }

  function entered(reply) {
    const quick = route === 'quick';
    const roomCode = reply.status.room.roomCode;
    key = quick ? (reply.invite || (mode === 'join' ? code.value.trim() : '')) : roomCode;
    localOwner = reply.localOwner ?? (mode === 'create' && (quick || route === 'lan'));
    const addresses = reply.addresses ?? [];
    $('net-key-label').textContent = quick ? '公网房间' : '房间码';
    $('net-copy-hint').textContent = !key ? '请联系房主' : quick ? '复制邀请码' : '复制';
    $('net-copy').setAttribute('aria-label', quick ? '复制完整邀请码' : '复制房间码');
    $('net-copy').disabled = !key;
    $('net-address-copy').hidden = !addresses.length;
    $('net-interfaces').hidden = !addresses.length;
    $('net-interface').replaceChildren(...addresses.map(url => new Option(url, url)));
    const note = quick ? key ? '请只把完整邀请码发给朋友，仅房间码无法加入。' : '请向房主索取完整邀请码。' :
      route === 'lan' && localOwner ? (reply.discoverable === false ? '未能广播房间。' : '局域网内可自动发现。') : '';
    $('net-contact-note').textContent = addresses.length ? (reply.discoverable === false ? '广播失败' : '备用地址') : note;
    contact.hidden = !note && !addresses.length;
  }

  async function copy(value, label) {
    clearTimeout(copyTimer);
    originalLabel?.();
    fallback.hidden = true;
    const normal = label === $('net-copy-hint') ? (route === 'quick' ? '复制邀请码' : '复制') : '复制地址';
    try {
      await navigator.clipboard.writeText(value);
      if (!active) return;
      label.textContent = '已复制';
    } catch {
      if (!active) return;
      fallback.hidden = false;
      fallback.value = value;
      fallback.focus();
      fallback.select();
      label.textContent = '按 Ctrl+C';
    }
    originalLabel = () => { label.textContent = normal; };
    copyTimer = setTimeout(originalLabel, 2000);
  }

  routes.addEventListener('click', e => {
    const button = e.target.closest('[data-route]');
    if (!button) return;
    choose(button.dataset.route);
    routes.querySelector('[aria-checked=true]').focus();
  });
  $('net-providers').addEventListener('click', e => {
    const button = e.target.closest('[data-provider]');
    if (!button) return;
    provider = button.dataset.provider;
    for (const el of $('net-providers').children) {
      el.setAttribute('aria-checked', String(el === button));
      el.tabIndex = el === button ? 0 : -1;
    }
    message();
    draw();
    button.focus();
  });
  code.addEventListener('input', () => {
    code.value = code.value.replace(/\s/g, '');
    if (channel === 'public') {
      if (route !== 'quick' && /^EM[12]:/.test(code.value)) choose('quick');
      else if (route === 'quick' && publicAvailable && shortCode.test(code.value.toUpperCase())) choose('public');
      if (route === 'quick') {
        $('net-caption').textContent = inviteHint();
        service.textContent = tunnelNote(true);
      }
    }
  });
  $('net-refresh').addEventListener('click', discover);
  results.addEventListener('click', event => {
    const row = event.target.closest('[data-room]');
    if (row && !row.disabled) join(rooms[+row.dataset.room]);
  });
  $('net-copy').addEventListener('click', () => copy(key, $('net-copy-hint')));
  $('net-address-copy').addEventListener('click', () => copy($('net-interface').value, $('net-address-copy')));
  fallback.addEventListener('blur', () => { fallback.hidden = true; fallback.value = ''; });

  function close() {
    clearInterval(poll);
    clearTimeout(copyTimer);
    channel = rooms = poll = key = originalLabel = undefined;
    pending = active = localOwner = false;
    $('net-interface').replaceChildren();
    code.value = relay.value = fallback.value = '';
    fallback.hidden = true;
    $('net-address-copy').textContent = '复制地址';
    results.innerHTML = results.dataset.content = '';
  }

  return {
    // After a native WebView reload the mailbox can restore a live room.
    // The owner can copy its invitation again; guests never persist one locally.
    restore(reply) {
      route = reply.scope || (reply.invite ? 'quick' : 'lan');
      channel = ['quick', 'public'].includes(route) ? 'public' : 'lan';
      return channel;
    },
    open(scope) {
      close();
      channel = scope;
      route = scope === 'lan' ? 'lan' : 'quick';
      if (scope === 'public') discover();
    },
    draw(kind, inRoom, waiting) {
      mode = kind;
      active = inRoom;
      pending = waiting;
      draw();
    },
    close, receive, details, entered,
    get owner() { return localOwner; },
  };
}
