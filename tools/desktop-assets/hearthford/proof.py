"""Fast visual iteration: python -B tools/desktop-assets/hearthford/proof.py row --bake lots
One client, two views. This does not substitute for the final gameplay or performance tests.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

from reach import ROOT, OUT
from wards import start

sys.path.insert(0, str(ROOT/'tools/desktop-probe'))
import win32
from PIL import Image, ImageStat

SHOTS = {
    'row': ('43,45,16.5', '43,48,9'),
    'court': ('43,45,16.5', '44,48,10'),
    'build': ('43,45,14', '43,47,8'),
}


def proof(layout, work, output):
    config = work/'match.json'
    config.write_text(json.dumps(start(layout)), 'utf8')
    assets = OUT/'harbour'
    request = work/'shot.req'
    run = work/'run.log'
    env = dict(os.environ, BEVY_ASSET_ROOT=str(assets), EMPIRE_WINDOW_BACKGROUND='1',
               EMPIRE_MATCH_CONFIG=str(config), EMPIRE_ASSET_WATCH='0', EMPIRE_WARDS='1',
               EMPIRE_CONTENT_REGISTRY=str(ROOT/'crates/empire-client/src/host/registry.generated.json'),
               EMPIRE_LOOK='harvest', EMPIRE_PROBE_SIZE='1600x900', EMPIRE_PROBE_FPS='1',
               EMPIRE_AUDIO='0', EMPIRE_AI='off', EMPIRE_WEBVIEW2_HUD='0',
               EMPIRE_LAB_FOCUS='43,45', EMPIRE_LAB_ZOOM='16.5', EMPIRE_SHOT_REQUEST=str(request),
               EMPIRE_LAB_SECONDS='30', EMPIRE_LAB_SHOT=str(work/'timeout.png'),
               NO_COLOR='1', RUST_LOG='warn,empire_client=info,empire_client::render::battlefield=debug')
    env.setdefault('WGPU_DEBUG', '0')
    env.pop('EMPIRE_FORD', None)
    lib = Path('E:/codex-tools/tools/rust/rustup/toolchains/stable-x86_64-pc-windows-msvc/lib/rustlib/x86_64-pc-windows-msvc/lib')
    env['PATH'] = os.pathsep.join((str(ROOT/'target/debug/deps'),str(lib),env['PATH']))
    with run.open('wb') as log:
        app = sp.Popen([ROOT/'target/debug/empire-client.exe'], cwd=work, env=env, stdout=log,
                       stderr=sp.STDOUT, creationflags=sp.CREATE_NO_WINDOW)
        deadline = time.monotonic()+25
        def wait_for(predicate):
            while not predicate():
                if app.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f'client status: {app.poll()}\n' + run.read_text('utf8',errors='replace')[-1400:])
                time.sleep(.05)

        try:
            # Avoid accepting the first, untextured frame when compiling shaders.
            wait_for(lambda: run.read_bytes().count(b'EMPIRE_FRAME_SAMPLE') >= 3)
            for i, camera in enumerate(SHOTS[layout]):
                shot = work/f'view-{i}.png'
                xy, zoom = camera.rsplit(',', 1)
                tmp = request.with_suffix('.tmp')
                while True:
                    tmp.write_text(f'{shot}|{xy}|{zoom}', 'utf8')
                    tmp.replace(request)
                    wait_for(lambda: shot.exists() and shot.read_bytes().endswith(b'IEND\xaeB\x60\x82'))
                    # A first present can still be in the fade from black.
                    with Image.open(shot) as img:
                        stats = ImageStat.Stat(img)
                        if stats.mean[1] > 80 and stats.stddev[1] > 18 and sum(img.histogram()[256:280]) < img.width * img.height // 40:
                            break
                    shot.unlink()
                    if time.monotonic() > deadline:
                        raise RuntimeError('No lit frame for '+camera)
            lines = run.read_text('utf8',errors='replace')
            if 'ward:' not in lines or re.search(r' ERROR |panicked|FORD_PAGE', lines):
                raise RuntimeError(lines[-1500:])
            print(lines.split('ward:')[-1].splitlines()[0])
            for i in range(len(SHOTS[layout])):
                (work/f'view-{i}.png').replace(output/f'{layout}-{i}.png')
        finally:
            if app.poll() is None:
                hwnd = win32.find_window(app.pid)
                if hwnd:
                    win32.close(hwnd)
                try:
                    app.wait(timeout=4)
                except sp.TimeoutExpired:
                    app.kill()
                    app.wait()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('layout', choices=SHOTS, default='row', nargs='?')
    parser.add_argument('--bake', nargs='+', metavar='GROUP')
    args = parser.parse_args()
    begin = time.monotonic()
    if args.bake:
        blender = os.getenv('BLENDER_BIN') or 'F:/SteamLibrary/steamapps/common/Blender/blender.exe'
        sp.run([blender if Path(blender).exists() else shutil.which('blender') or 'blender',
                '-b', '--factory-startup', '-t', '5', '--python-exit-code', '1',
                '-P', 'packages/assets-gen/blender/v2/ford_bake.py', '--', *args.bake],
               cwd=ROOT, check=True)
    output = ROOT/'tmp/ward-proof'
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        proof(args.layout, Path(temp), output)
    print(f'{time.monotonic()-begin:.2f}s | {output}')
