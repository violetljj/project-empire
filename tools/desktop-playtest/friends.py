# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.50,<2"]
# ///
"""Two isolated Chromium profiles, actual packaged UI and opted-in WSS. Mock only the native mailbox."""
import argparse
from contextlib import ExitStack
import ipaddress
import mimetypes
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

# Deliberately an invalid test room, not an address a client should actually dial.
MAILBOX = """(() => {
  window.stats={create:0, join:0, valid:false, clipboard:0};
  let deliver;
  const test='EM2:ABCDEF:sample.app:'+'0'.repeat(32);
  Object.defineProperty(navigator, 'clipboard', {value:{
    readText: async()=>{stats.clipboard++},writeText:async()=>{stats.clipboard++}
  }});
  const reply = data=>setTimeout(()=>deliver({data}),5);
  window.chrome.webview={
    addEventListener:(kind, callback)=>{ if(kind==='message')deliver=callback; },
    postMessage(event) {
      if (event.type==='ready') reply({...DEMO, type:'lobby'});
      const r=event.request;
      if(!r || event.action!=='lan') return;
      if(r.action==='leave') reply({type:'lan',reply:{type:'left'}});
      if(!['join','create'].includes(r.action)) return;
      const owner=r.action==='create';
      stats[r.action]++;
      stats.valid=r.direct && r.scope==='quick' && (owner || r.code===test);
      const seats=[{seatIndex:0,team:0,clientId:'owner',occupant:'human',connected:true,name:'山岚'},
        {seatIndex:1,team:1,...(owner?{occupant:'open'}:{clientId:'guest',occupant:'human',connected:true,name:'渡舟'})}];
      const status={you:owner?'owner':'guest',yourSeat:owner?0:1,room:{
        hostClientId:'owner',roomCode:'ABCDEF',seats,config:{templateId:'blackwood_pass',mapSize:88,seed:1000}}};
      reply({type:'lan',reply:{type:'room',scope:'quick',localOwner:owner,status,invite:owner?test:undefined}});
    }
  };
})()"""


def exercise(package, overlay, review, channel):
    def file(name):
        if overlay and name.startswith("hud/") and (overlay / name[4:]).is_file():
            return (overlay / name[4:]).read_bytes()
        return package.read(name)

    script = file('hud/lobby.js').decode()
    demo = script[script.index('const DEMO ='):script.index('let catalog =')]
    errors = []

    def serve(route):
        url = urlsplit(route.request.url)
        prefix = {"hud.empire": "hud", "ui.empire": "ui"}.get(url.hostname)
        if not prefix or ".." in url.path or "\\" in url.path:
            return route.abort()
        try:
            content = file(prefix + url.path)
        except KeyError:
            return route.fulfill(status=404)
        mime = {".js": "text/javascript", ".html": "text/html", ".css": "text/css"}.get(Path(url.path).suffix)
        route.fulfill(body=content, content_type=(mime or mimetypes.guess_type(url.path)[0] or "application/octet-stream"))

    def profile(browser):
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        ctx.route("**/*", serve)
        page = ctx.new_page()
        page.set_default_timeout(35000)
        page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
        def inspect(msg):
            if msg.type == 'error' and 'websocket' in msg.text.lower():
                print('WSS:', re.sub(r"wss?://[^ '\"]+", "[endpoint]", msg.text)[:260], flush=True)
        page.on('console', inspect)
        page.on('websocket', lambda socket: socket.on('socketerror', lambda err: print('WSS:', str(err)[:130],flush=True)))
        page.add_init_script('(() => {' + demo + MAILBOX + '})();')
        page.goto("https://hud.empire/lobby.html")
        page.locator("#friends").wait_for()
        return page

    def open_book(page):
        page.click("#friends")
        expect(page.locator("#friend-status")).to_have_text("在线", timeout=35000)

    def change_name(page, name):
        page.fill('#friend-name', name)
        page.click('#friend-save')

    def capture(page, filename):
        if review:
            review.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=review / filename, style="#friend-id,.friend-label small { visibility:hidden }")

    with sync_playwright() as p, ExitStack() as stack:
        launch = ['--no-proxy-server']
        if edge := os.environ.get("EMPIRE_TEST_EDGE"):
            # Use the public Funnel DNS answer on a machine with private MagicDNS.
            # Test browser only; normal SNI, browser policy and TLS verification.
            host = re.search(rb'name="empire-friends" content="wss://([a-z0-9.-]+\.ts\.net)/mp/friends"', file("hud/lobby.html"))
            if not host or not ipaddress.ip_address(edge).is_global:
                raise ValueError("Expected a public edge and the packaged TLS host")
            launch.append("--host-resolver-rules=MAP " + host[1].decode() + " " + edge)
        browser = p.chromium.launch(channel=channel, headless=True, args=launch)
        stack.callback(browser.close)
        a, b = profile(browser), profile(browser)
        assert not errors
        open_book(a)
        open_book(b)
        aid, bid = [page.inner_text("#friend-id") for page in (a,b)]
        assert aid != bid
        change_name(a, "山岚")
        change_name(b, "渡舟")
        a.fill("#friend-code", bid)
        a.click("#friend-add button")
        b.locator(".incoming b", has_text="山岚").wait_for()
        b.click(".incoming .friend-primary")
        a.locator(".friend.online b", has_text="渡舟").wait_for()
        b.locator(".friend.online b", has_text="山岚").wait_for()
        print("PASS: two device keys, add, approve, online", flush=True)
        b.reload()
        a.reload()
        for page, expected in ((a, aid), (b,bid)):
            expect(page.locator("#friend-status")).to_have_text("在线", timeout=35000)
            assert page.text_content('#friend-id') == expected
        open_book(a)
        a.locator(".online [data-invite]").wait_for()
        capture(a, "roster.png")
        a.click("[data-invite]")
        a.locator('#assembly').wait_for()
        b.locator('#friend-toast #friend-accept').wait_for()
        capture(b, "incoming.png")
        assert b.evaluate('stats.join===0')
        b.locator('#friend-toast button', has_text="婉拒").click()
        expect(a.locator("#friend-toast")).to_contain_text("婉拒", timeout=15000)
        open_book(a)
        a.click("[data-invite]")
        b.click('#friend-accept')
        b.locator('#assembly').wait_for()
        assert a.evaluate('stats.create===1 && stats.valid && !stats.clipboard')
        assert b.evaluate('stats.join===1 && stats.valid && !stats.clipboard')
        assert not errors, errors[:2]
        print("PASS: reload, one click create, decline, re-invite same room, one accepted native join without clipboard", flush=True)
        open_book(b)
        b.click('#friend-power')
        open_book(a)
        expect(a.locator(".friend [data-invite]")).to_be_disabled(timeout=15000)
        b.click('#friend-power')
        a.locator('.online [data-invite]').wait_for()
        a.click('[aria-label^="管理好友"]')
        a.click('.friend-remove')
        b.locator('.friend-row').wait_for(state='detached')
        assert not errors, errors[:2]
        print("PASS: offline, online again, confirmed removal",flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--overlay', type=Path)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--channel', default='msedge')
    parser.add_argument('--live', action='store_true', required=True, help="Connect two fresh profiles to the package's real friends service")
    args = parser.parse_args()
    with ZipFile(args.zip) as source:
        exercise(source, args.overlay, args.review, args.channel)
