// The Windows user's persistent WebView profile is this device's identity.
// The signing key is non-exportable. Room invitations never enter storage.
const preference = 'empire.lobby.friends.v1';
const encode = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes)))
  .replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');

async function identity(origin) {
  const db = await new Promise((resolve, reject) => {
    const req = indexedDB.open('empire.friends', 1);
    req.onupgradeneeded = () => req.result.createObjectStore('keys');
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve(req.result);
  });
  try {
    // Concurrent first launches must agree on a single identity.
    const fresh = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign', 'verify']);
    return await new Promise((resolve, reject) => {
      const tx = db.transaction('keys', 'readwrite'), store = tx.objectStore('keys');
      const read = store.get(origin);
      read.onsuccess = () => { if (!read.result) store.add(fresh, origin); };
      tx.oncomplete = () => resolve(read.result || fresh);
      tx.onabort = () => reject(tx.error);
    });
  } finally { db.close(); }
}

export function friendSession(url, onStatus, receive, name) {
  let socket, retry, timeout, attempt = 0, serial = 0, signedIn = false, wanted = false;
  function remember(on) {
    try {
      if (on) localStorage.setItem(preference, url);
      else localStorage.removeItem(preference);
    } catch { /* This visit can still be online. */ }
  }
  function stop() {
    serial++;
    clearTimeout(timeout);
    clearTimeout(retry);
    signedIn = false;
    socket?.close();
    socket = null;
  }
  function fail() {
    stop();
    if (!wanted) return;
    onStatus('离线 · 正在重连');
    retry = setTimeout(connect, Math.min(45000, 2500 * 2 ** Math.min(attempt++, 5)));
  }
  async function connect() {
    stop();
    wanted = true;
    const current = serial;
    onStatus('正在连接');
    try {
      const pair = await identity(url);
      const key = encode(await crypto.subtle.exportKey('raw', pair.publicKey));
      if (current !== serial) return;
      const ws = socket = new WebSocket(url);
      timeout = setTimeout(fail, 20000);
      let challenged = false;
      ws.onclose = () => { if (current === serial) fail(); };
      ws.onmessage = async event => {
        if (current !== serial) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'challenge' && !challenged && /^[\w-]{20,128}$/.test(msg.nonce)) {
            challenged = true;
            const payload = new TextEncoder().encode('empire-friends-v1:' + msg.nonce);
            const signature = encode(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, pair.privateKey, payload));
            if (current === serial) ws.send(JSON.stringify({ type: 'auth', key, signature, name: name() }));
          } else if (msg.type === 'state' && challenged) {
            clearTimeout(timeout);
            attempt = 0;
            signedIn = true;
            remember(true);
            receive(msg);
          } else if (signedIn || msg.type === 'error') receive(msg);
          else fail();
        } catch { if (current === serial) fail(); }
      };
    } catch {
      if (current !== serial) return;
      stop();
      onStatus('暂不可用 · 请检查本机存储');
    }
  }
  function offline() {
    stop();
    wanted = false;
    remember(false);
    onStatus('已下线');
  }
  // Online in the lobby only, and only after the player has opted in.
  window.addEventListener('pagehide', () => { wanted = false; stop(); });
  window.addEventListener('online', () => { if (wanted && !socket) connect(); });
  return {
    restore() {
      try { if (localStorage.getItem(preference) === url) connect(); } catch { /* no opt-in */ }
    },
    connect, offline,
    send(type, data = {}) {
      if (!signedIn || socket?.readyState !== WebSocket.OPEN) return false;
      try {
        socket.send(JSON.stringify({ ...data, type }));
        return true;
      } catch { fail(); return false; }
    },
  };
}
