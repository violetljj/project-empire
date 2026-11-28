import { EventEmitter } from 'node:events';
import { writeFile } from 'node:fs/promises';

// One connection to the isolated browser keeps page and dedicated worker events
// ordered with the commands that caused them.
export async function connectCdp(url) {
  const socket = new WebSocket(url);
  const events = new EventEmitter();
  const pending = new Map();
  let nextId = 0;
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => { socket.close(); reject(new Error('CDP connection timed out')); }, 8000);
    socket.addEventListener('open', () => { clearTimeout(timer); resolve(); }, { once: true });
    socket.addEventListener('error', () => { clearTimeout(timer); reject(new Error('CDP connection failed')); }, { once: true });
  });
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(data);
    if (!message.id) {
      events.emit(message.sessionId || 'browser', message.method, message.params);
      return;
    }
    const call = pending.get(message.id);
    if (!call) return;
    pending.delete(message.id);
    clearTimeout(call.timer);
    if (message.error) call.reject(new Error(`${call.method}: ${message.error.message}`));
    else call.resolve(message.result);
  });
  socket.addEventListener('close', () => {
    for (const call of pending.values()) {
      clearTimeout(call.timer);
      call.reject(new Error(`Browser disconnected during ${call.method}`));
    }
    pending.clear();
  });
  const send = (method, params = {}, sessionId, timeoutMs = 30000) => new Promise((resolve, reject) => {
    if (socket.readyState !== WebSocket.OPEN) return reject(new Error(`CDP disconnected: ${method}`));
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timed out: ${method}`)); }, timeoutMs);
    pending.set(id, { method, resolve, reject, timer });
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });
  return { events, send, close: () => socket.close() };
}

const shaderFailure = /(?:webgl|shader|gl_invalid|context_lost_webgl).*(?:error|fail|invalid|context.?lost)|(?:error|failed).*(?:webgl|shader)/i;

function exceptionText(details) {
  return details.exception?.description || details.exception?.value || details.text;
}

export async function createPage(cdp, width, height) {
  // Keep the home and game renderers visible when the other target is activated.
  const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank', newWindow: true });
  const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
  const send = (method, params, timeoutMs) => cdp.send(method, params, sessionId, timeoutMs);
  const setViewport = (width, height) => send('Emulation.setDeviceMetricsOverride', {
    width, height, deviceScaleFactor: 1, mobile: false,
  });
  const subscriptions = new Map();
  const observedWorkers = new Set();
  const issueListeners = new Set();
  const loads = new EventEmitter();
  let closed = false;
  let pageUrl = 'about:blank';
  function report(kind, message, url) {
    for (const listener of issueListeners) listener({ kind, message, url: url || pageUrl });
  }
  function unsubscribe(session) {
    const listener = subscriptions.get(session);
    if (listener) cdp.events.off(session, listener);
    subscriptions.delete(session);
  }
  function subscribe(session, targetUrl) {
    const requests = new Map();
    const listener = (method, p) => {
      switch (method) {
        case 'Target.attachedToTarget': {
          const child = p.sessionId;
          if (p.targetInfo.type === 'worker') observedWorkers.add(p.targetInfo.targetId);
          subscribe(child, p.targetInfo.url);
          // The worker is paused before its first instruction. Enable diagnostics
          // before resuming it so errors during worker module import are visible.
          Promise.all([cdp.send('Runtime.enable', {}, child), cdp.send('Network.enable', {}, child)])
            .then(() => cdp.send('Runtime.runIfWaitingForDebugger', {}, child))
            .catch(error => { if (!closed && subscriptions.has(child)) report('pageerror', error.message, p.targetInfo.url); });
          break;
        }
        case 'Target.detachedFromTarget': unsubscribe(p.sessionId); break;
        case 'Inspector.targetCrashed': report('pageerror', 'Chromium renderer crashed', targetUrl); break;
        case 'Runtime.exceptionThrown': {
          const details = p.exceptionDetails;
          report('pageerror', exceptionText(details), details.url || details.stackTrace?.callFrames[0]?.url || targetUrl);
          break;
        }
        case 'Runtime.consoleAPICalled': {
          const message = p.args.map(arg => arg.description ?? arg.value ?? arg.type).join(' ');
          const webgl = shaderFailure.test(message);
          if (p.type === 'error' || p.type === 'assert' || (p.type === 'warning' && webgl)) {
            report(webgl ? 'webgl' : 'console', message, p.stackTrace?.callFrames[0]?.url || targetUrl);
          }
          break;
        }
        case 'Log.entryAdded': {
          const { level, text, source, url, workerId } = p.entry;
          // Chrome mirrors worker runtime exceptions and console calls into the page log.
          if (source === 'worker' && observedWorkers.has(workerId)) break;
          if (source !== 'network' && (level === 'error' || (level === 'warning' && shaderFailure.test(text)))) {
            report(shaderFailure.test(text) ? 'webgl' : 'console', text, url || targetUrl);
          }
          break;
        }
        case 'Network.requestWillBeSent': requests.set(p.requestId, p.request.url); break;
        case 'Network.responseReceived':
          if (p.response.status >= 400) report('network', `HTTP ${p.response.status} ${p.response.statusText}`, p.response.url);
          break;
        case 'Network.loadingFailed':
          report('network', p.errorText || p.blockedReason || 'Network request failed', requests.get(p.requestId) || targetUrl);
          requests.delete(p.requestId);
          break;
        case 'Network.loadingFinished': requests.delete(p.requestId); break;
        case 'Network.webSocketCreated': requests.set(p.requestId, p.url); break;
        case 'Network.webSocketHandshakeResponseReceived':
          if (p.response.status >= 400) report('network', `WebSocket HTTP ${p.response.status}`, requests.get(p.requestId));
          break;
        case 'Network.webSocketFrameError': report('network', p.errorMessage, requests.get(p.requestId)); break;
        case 'Network.webSocketClosed': requests.delete(p.requestId); break;
        case 'Page.lifecycleEvent':
          if (session === sessionId && p.name === 'load') loads.emit('load', p);
          break;
      }
    };
    subscriptions.set(session, listener);
    cdp.events.on(session, listener);
  }
  subscribe(sessionId, '');
  await Promise.all([
    send('Page.enable'), send('Runtime.enable'), send('Log.enable'), send('Network.enable'),
    send('Page.setLifecycleEventsEnabled', { enabled: true }),
    send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true }),
    setViewport(width, height),
  ]);
  await send('Page.bringToFront');
  async function evaluate(fn, arg, timeoutMs) {
    const expression = `(${fn.toString()})(${JSON.stringify(arg) ?? 'undefined'})`;
    const result = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true }, timeoutMs);
    if (result.exceptionDetails) throw new Error(exceptionText(result.exceptionDetails));
    return result.result.value;
  }
  const move = (x, y) => send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
  async function clickAt(x, y, button = 'left') {
    await move(x, y);
    for (const type of ['mousePressed', 'mouseReleased']) {
      await send('Input.dispatchMouseEvent', { type, x, y, button, clickCount: 1 });
    }
  }
  return {
    onIssue(listener) { issueListeners.add(listener); return () => issueListeners.delete(listener); },
    addInitScript(fn) { return send('Page.addScriptToEvaluateOnNewDocument', { source: `(${fn.toString()})();` }); },
    async goto(url) {
      pageUrl = String(url);
      let resolveLoad;
      const loaded = new Promise(resolve => { resolveLoad = resolve; });
      const seen = new Set();
      let loaderId;
      const onLoad = event => {
        seen.add(event.loaderId);
        if (event.loaderId === loaderId) resolveLoad();
      };
      loads.on('load', onLoad);
      let timer;
      try {
        const nav = await send('Page.navigate', { url: String(url) });
        if (nav.errorText) throw new Error(`Navigation failed: ${nav.errorText} (${url})`);
        loaderId = nav.loaderId;
        if (loaderId && !seen.has(loaderId)) {
          await Promise.race([loaded, new Promise((_, reject) => {
            timer = setTimeout(() => reject(new Error(`Timed out loading ${url}`)), 30000);
          })]);
        }
      } finally {
        clearTimeout(timer);
        loads.off('load', onLoad);
      }
    },
    evaluate,
    async resize(width, height) {
      await setViewport(width, height);
      await evaluate(() => {
        window.dispatchEvent(new Event('resize'));
        return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      });
    },
    move,
    clickAt,
    async click(selector) {
      const point = await evaluate(selector => {
        const el = document.querySelector(selector);
        if (!el) throw new Error(`Missing click target: ${selector}`);
        el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        const rect = el.getBoundingClientRect();
        const x = rect.x + rect.width / 2;
        const y = rect.y + rect.height / 2;
        if (!el.contains(document.elementFromPoint(x, y))) throw new Error(`Click target is hidden or covered: ${selector}`);
        return { x, y };
      }, selector);
      await clickAt(point.x, point.y);
    },
    async press(key, holdMs = 0) {
      const letter = /^[a-z]$/i.test(key);
      const code = letter ? `Key${key.toUpperCase()}` : key;
      const keyCode = letter ? key.toUpperCase().charCodeAt(0) :
        ({ Escape: 27, Enter: 13, Tab: 9, ArrowLeft: 37, ArrowRight: 39 }[key] || 0);
      const event = { key, code, windowsVirtualKeyCode: keyCode };
      await send('Input.dispatchKeyEvent', { ...event, type: 'keyDown' });
      try {
        if (holdMs > 0) await new Promise(resolve => setTimeout(resolve, holdMs));
      } finally {
        await send('Input.dispatchKeyEvent', { ...event, type: 'keyUp' });
      }
    },
    async screenshot(path) {
      const { data } = await send('Page.captureScreenshot', {
        format: 'png', fromSurface: true, captureBeyondViewport: false, optimizeForSpeed: true,
      });
      await writeFile(path, Buffer.from(data, 'base64'));
    },
    async close() {
      if (closed) return;
      closed = true;
      for (const session of subscriptions.keys()) unsubscribe(session);
      issueListeners.clear();
      await cdp.send('Target.closeTarget', { targetId });
    },
  };
}
