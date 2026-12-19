"""Terrain for the Hearthford starts. Running this file writes the maps only.

The retired harbour study uses its own P0 bridge and preview, never the gameplay assets.
"""
from pathlib import Path
import json
import math
import os
import random
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'dist/hearthford'
WORK = ROOT/'tmp/saint/p0'
N, H = 96, 43


def border(x):
    # Tight throat at the crossing, slack water below the mill, then gravel bars.
    keys = [(-44, 1, 8), (-29, 6, 6), (-20, 12, 4), (-13, 12, 5), (-8, 9, 6),
            (-5, 9, 7), (-2, 11, 5), (1, 10, 5), (5, 10, 5), (8, 11, 4),
            (13, 10, 5), (17, 6, 7), (24, 3, 4), (33, -4, 6), (54, -2, 9)]
    for (a, k, w), (b, j, v) in zip(keys, keys[1:]):
        if a <= x <= b:
            t = (x-a)/(b-a)
            t *= t*(3-2*t)
            return round(k+(j-k)*t), round(w+(v-w)*t)
    raise ValueError(x)


def valley():
    rng = random.Random(1609)
    plots = []
    banks = {x: border(x) for x in range(-H, N-H)}
    def ground(x, y):
        first, width = banks[x]
        d = y-first
        if 1 <= d <= width:
            return ('shallow_water' if d in (1, width) else 'deep_water', 0)
        if d in (0, width+1) and not 1 <= x <= 5:
            return ('sand' if rng.random() < .37 else 'grass', 1)
        # The short cart approach from the dyers to the weigh-house.
        if (x, y) in ((4, 4), (5, 4), (6, 4), (5, 3), (-2, 4), (-1, 4)):
            rng.random()  # Keep all other meadow samples stable.
            return ('dirt', 1)
        # Uneven shoulders of the valley flatten into the water meadow.
        rise = max(-y-9, -x-14, x-16, y-24)
        roll = 1.7*math.sin(x*.46+y*.31) + 1.1*math.sin(x*.58-y*.45)
        height = 1 + max(0, min(3, math.floor((rise+roll+2)/4), int((abs(d-width*.5)-width*.5)/4)))
        grass = 'meadow' if math.sin(x*.52)+math.sin(y*.62)+rng.random() > .85 else 'grass'
        return grass, height

    surface = [ground(i%N-H, i//N-H) for i in range(N*N)]
    reserved = set()
    def plot(role, x, y, owner=0, yaw=90):
        plots.append(dict(defId=role, ownerId=owner, tileX=H+x, tileY=H+y, facingMilliDeg=yaw*1000))
        reserved.add((x, y))

    # A civic terrace facing the merchants. Houses turn their upper stories
    # alternately towards the street or the river, leaving the ford axis open.
    for role, x, y, yaw in [
        ('market', -6, 2, 90), ('mill', -4, 7, 90), ('granary', -1, 7, 90),
        ('stable', 7, -7, 90), ('lumber_camp', -12, -3, 0),
        ('watch_tower', -8, -6, 0), ('watch_tower', 0, 17, 0),
        ('market', 4, 20, 180), ('mill', 14, 17, 0),
    ]:
        plot(role, x, y, yaw=yaw)
    for x, y, yaw in [
        (-6, -2, 90), (-10, 1, 0), (6, 1, 90), (-5, -6, 0), (-2, -8, 90),
        (-12, 4, 0), (1, -7, 0), (10, 0, 90), (9, -3, 180), (5, -4, 90),
        (-15, 5, 90), (-17, 8, 0), (8, 18, 90), (10, 21, 180), (-4, 20, 0), (-8, 19, 0)
    ]:
        plot('house', x, y, 2 if x<0 or y>12 or (x,y) in [(6,1),(10,0)] else 0, yaw)
    # Land holdings are grouped in strips, not a picket line tracing the bank.
    for x, y, yaw in [(-8, 6, 0), (-12, 8, 90), (7, 6, 90), (10, 6, 90),
                      (13, 5, 0), (14, 1, 0), (13, 21, 180), (16, 21, 180)]:
        plot('farm', x, y, yaw=yaw)
    for x, y in [(-7, 4), (-2, 9), (5, 9), (11, 3), (-10, 5), (9, 16), (-8, 22)]:
        plot('berry_bush', x, y, -1)
    for x, y in [(-2, 5),(-4, 5),(-6, 5),(2, 6),(6, 4),(8, 4),(5, 7),(1, 6),
                 (2,1),(3,-1),(4,0),(2,3),(5,2),(4,5),(5,4),
                 (-3, 4),(-8, 3),(4, 2),(11, 4),(9, 19),(7, 20)]:
        plot('villager', x, y)
    for y in [9, 8, 7, 6]:
        plot('knight', 3, y)
    for x, y in [(-8,-2),(-8,-3),(-7,-2),(-14,0),(-15,1)]:
        plot('sheep', x, y, -1)

    def tree(x, y, oak=True):
        plot('oak_tree' if oak else 'pine_tree', x, y, -1, rng.randrange(360))
    for x, y in [(-8,0), (-13,2), (-4,-3), (4,-7), (12,-2), (13,-4), (-15,9),
                 (-2,18), (10,17), (12,9), (17,15), (-7,23), (8,24)]:
        tree(x, y)
    # Break tree crowns into islands. Broadleaf trees mark the lower ground,
    # darker conifers mark the higher ridge; leave the skyline behind the bell.
    for x,y,sx,sy,count in [
        (-16,-6,3,2,42),(-11,-10,4,2,48),(-3,-14,4,2,41),(9,-13,3,3,46),
        (16,-6,3,3,38),(-20,5,2,3,29),(-12,21,3,3,42),(4,26,3,2,18),
        (20,14,2,3,29),(24,1,4,2,21),(-25,-11,4,3,22),(24,24,3,4,21),
        (1,-23,7,2,29),(-23,23,3,4,17),(18,-18,3,4,18),(14,27,4,2,17)
    ]:
        for _ in range(count):
            u,v = round(rng.gauss(x,sx)), round(rng.gauss(y,sy))
            if (u,v) in reserved or max(abs(u),abs(v)) >= 32:
                continue
            bank,width = banks[u]
            if bank-1 <= v <= bank+width+1 or (-18<=u<=16 and -9<=v<=23):
                continue
            tree(u,v,rng.random() < (.42 if v < -9 else .86))

    scene = json.loads((OUT/'ford.json').read_text('utf8'))
    world = scene['map']
    world.update(id='hearthford_harvest', name='圣盾 · 风磨渡的麦收', width=N, height=N,
        elevation=[h for _,h in surface], terrain=[t for t,_ in surface], placements=plots)
    for s,t in zip(world['playerStarts'],(H,83,8)):
        s.update(tileX=t,tileY=t)
    world['bridges'][0].update(startTileX=H+3,startTileY=H+10,endTileX=H+3,endTileY=H+16)
    return scene


def stage():
    base = OUT/'game/assets'
    dest = OUT/'harbour/assets'
    bridge = Path('models/props/prop_stone_arch_bridge.glb')
    for directory, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        rel = Path(directory).relative_to(base)
        (dest/rel).mkdir(exist_ok=True, parents=True)
        for f in files:
            if rel/f == bridge or (dest/rel/f).exists():
                continue
            if f == 'texture-formats.json':
                shutil.copyfile(base/rel/f, dest/rel/f)
            else:
                os.link(base/rel/f, dest/rel/f)
    replacement = (dest/bridge).with_suffix('.staging')
    shutil.copyfile(WORK/'bridge/v2'/bridge.name, replacement)
    os.replace(replacement, dest/bridge)
    # The converter publishes fresh files, rather than writing through a link
    # into the original preview. Share only non-overridden runtime assets.
    src = WORK/'keel'
    (src/'desktop/vat').mkdir(exist_ok=True, parents=True)
    for f in ('desktop/animals.json', 'building-atlases/manifest.json'):
        (src/f).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT/'packages/assets-gen/blender/v2/authoring'/f, src/f)
    ids = sorted(p.stem for p in (src/'building-atlases').glob('v2_*.glb'))
    if not ids:
        raise RuntimeError('Bake the Bridgewrights first with aegis_keel.py')
    env = dict(os.environ, EMPIRE_AUTHORING_ROOT=str(src), EMPIRE_DESKTOP_ASSET_ROOT=str(dest))
    files = ','.join(f'models/v2/{n}.glb' for n in ids)
    subprocess.run(['node', '--import', 'tsx', 'tools/desktop-assets/src/convert.ts',
                    '--files', files, '--models-only'], env=env, cwd=ROOT, check=True)
    subprocess.run(['node', 'tools/job-lock/cli.mjs', 'run', '--name', 'bridgewrights', '--',
                    'pnpm', 'assets:validate', '--only', ','.join(ids)], env=env, cwd=ROOT, check=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', action='store_true', help='rebuild the retired harbour study from its P0 bakes')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage:
        if not (OUT / 'game/assets/texture-formats.json').is_file():
            parser.error('restore the game edition first: pwsh -File tools/desktop-assets/hearthford/editions.ps1 -Action Restore -Edition game')
        stage()
    scene = valley()
    (OUT/'reach.json').write_text(json.dumps(scene,ensure_ascii=False),encoding='utf8')
    scene['revealMode'] = 'normal'
    (OUT/'reach-play.json').write_text(json.dumps(scene,ensure_ascii=False),encoding='utf8')
