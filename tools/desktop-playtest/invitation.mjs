// Fast, local interaction check. Fake mailbox and clipboard: never open a real room or log a code.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { launchBrowser } from '../qa-visual/browser.mjs';

const root = new URL('../../crates/empire-hud/src/webview/web/', import.meta.url);
const read = name => readFile(new URL(name, root), 'utf8');
const body = (await read('lobby.html')).split('<body class="lobby">')[1].split('<script')[0];
const css = await Promise.all(['tokens.css', 'lobby.css', 'lobby-standards.css', 'lobby-lan.css'].map(read));
css.push('* { animation: none !important; transition: none !important; }');
const { outputFiles } = await build({
  entryPoints: [fileURLToPath(new URL('lobby-lan.js', root))], write: false,
  bundle: true, format: 'iife', globalName: 'Lobby',
});
const browser = await launchBrowser();
try {
  const page = await browser.newPage(1280, 720);
  await page.evaluate(({ body, css }) => {
    document.body.className = 'lobby';
    document.body.innerHTML = body;
    document.head.appendChild(document.createElement('style')).textContent = css.join('\n');
  }, { body, css });
  await page.evaluate('() => { ' + outputFiles[0].text + '; window.Lobby = Lobby; }');
  await page.evaluate(() => {
    const $ = id => document.getElementById(id);
    window.invite = 'EM2:ABCDEF:sample.app:' + '0'.repeat(32);
    window.historyLog = [];
    window.clip = { reads: 0, writes: 0,
      async readText() { this.reads++; return this.text; },
      async writeText(text) { this.writes++; this.text = text; },
    };
    Object.defineProperty(navigator, 'clipboard', { value: clip });
    window.net = Lobby.createNetwork({
      live: true, submit: event => historyLog.push(event.request), present() {}, restore() {},
      config: () => ({ seats: 2 }), guestLimit: () => 6, names: String, esc: String,
      crest: () => '', picker: { close() {} }, levels: [['normal', '标准']],
    });
    $('start').addEventListener('click', () => net.begin());
    window.reply = { type: 'room', invite, localOwner: true, scope: 'quick',
      status: { you: 'host', yourSeat: 0, room: { hostClientId: 'host', roomCode: 'ABCDEF', config: {},
        seats: [{ seatIndex: 0, team: 0, clientId: 'host', occupant: 'human', connected: true, name: '我' },
          { seatIndex: 1, team: 1, occupant: 'open' }] } } };
    net.open('public');
  });
  assert.equal(await page.evaluate(() => document.querySelector('#start span').textContent), '邀请朋友');
  assert.equal(await page.evaluate(() => document.querySelector('#net-routes').getClientRects().length), 0);
  await page.click('#net-advanced');
  await page.click('[data-route=manual]');
  assert.equal(await page.evaluate(() => document.querySelector('#start span').textContent), '创建房间');
  await page.click('[data-route=quick]');
  await page.click('#net-advanced');
  await page.click('#start');
  assert.equal(await page.evaluate(() => historyLog.at(-1).action), 'create');
  await page.evaluate(() => { net.receive(reply); net.receive(reply); });
  assert.ok(await page.evaluate(() => clip.writes === 1 && clip.reads === 0 && clip.text === invite));
  await page.evaluate(() => {
    net.receive({ type: 'left' });
    net.receive(reply); // Restored WebView: never overwrite a newer clipboard.
    net.receive({ type: 'left' });
    net.open('public');
    clip.text = 'unrelated text';
  });
  await page.click('[data-network=join]');
  await page.click('#net-paste');
  assert.ok(await page.evaluate(() => clip.reads === 1 && clip.writes === 1 &&
    !document.querySelector('#net-code').value && !historyLog.some(r => r.action === 'join')));
  await page.evaluate(() => { clip.text = invite; });
  await page.click('#net-paste');
  assert.ok(await page.evaluate(() => historyLog.filter(r => r.action === 'join').length === 1 &&
    historyLog.at(-1).scope === 'quick' && historyLog.at(-1).code === invite));
  console.log('PASS: host copy once, manual route, restore, private clipboard, join by gesture');
} finally {
  await browser.close();
}
