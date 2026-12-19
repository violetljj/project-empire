"""Private fitting room for the Hearthford villagers, after stage.py and aegis_mpfb.py."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from stage import ROOT, MASTER, WORK, DEST as BASE

OUT = BASE.parents[1]
DEST = OUT / 'casting/assets'
SOURCE = WORK / 'mpfb/authoring'
SLOTS = [('reed', '青年', 'xuanyao_dynasty', 51, 9), ('oak', '壮年', 'steppe_khanate', 10, 50),
         ('ash', '长者', 'crescent_sultanate', 52, 28)]


def scenario():
    doc = json.loads((OUT/'ford.json').read_text('utf8'))
    world = doc['map']
    for i, (_, label, civ, x, y) in enumerate(SLOTS, start=3):
        doc['players'].append(dict(doc['players'][0], playerId=i, name=label, civId=civ))
        world['playerStarts'].append(dict(playerIndex=i, tileX=x, tileY=y))
    plots = world['placements']
    plots[:] = [p for p in plots if p['defId'] != 'villager' or p['tileX'] < 26]
    for i, owner in enumerate((3, 4, 5)):
        plots.append(dict(defId='villager', ownerId=owner, tileX=29+i, tileY=30-i, facingMilliDeg=0))
    (OUT/'harvest.json').write_text(json.dumps(doc, ensure_ascii=False), encoding='utf8')
    # The resident labour allocator sends them to separate workplaces.
    # Keep the same idle line-up for closer inspection in this second scene.
    doc['ruleset'] = 'legacy'
    (OUT/'casting.json').write_text(json.dumps(doc, ensure_ascii=False), encoding='utf8')


def pack():
    source = SOURCE/'desktop'
    names = []
    for key, *_ in SLOTS:
        folder = WORK/'mpfb'/key/'desktop'
        model, = folder.glob('v2_*.glb')
        names.append(model.stem)
        shutil.copytree(folder, source, dirs_exist_ok=True)
    # Never link a file we are about to overwrite.
    if not (DEST/'texture-formats.json').exists():
        for root, dirs, files in os.walk(BASE):
            rel = Path(root).relative_to(BASE)
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in names]
            (DEST/rel).mkdir(parents=True, exist_ok=True)
            for name in files:
                if name == 'texture-formats.json' or Path(name).stem in names:
                    continue
                if not (DEST/rel/name).exists():
                    os.link(BASE/rel/name, DEST/rel/name)
        shutil.copyfile(BASE/'texture-formats.json', DEST/'texture-formats.json')
    for rel in ('desktop/animals.json', 'building-atlases/manifest.json'):
        (SOURCE/rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(MASTER/rel, SOURCE/rel)
    env = dict(os.environ, EMPIRE_AUTHORING_ROOT=str(SOURCE), EMPIRE_DESKTOP_ASSET_ROOT=str(DEST))
    files = ','.join(f'models/v2/{name}.glb' for name in names)
    subprocess.run(['node', '--import', 'tsx', 'tools/desktop-assets/src/convert.ts',
                    '--files', files, '--models-only'], env=env, check=True, cwd=ROOT)
    subprocess.run(['node', 'tools/job-lock/cli.mjs', 'run', '--name', 'casting-assets', '--',
                    'pnpm', 'assets:validate', '--only', ','.join(names)], env=env, check=True, cwd=ROOT)


if __name__ == '__main__':
    if '--scene-only' not in sys.argv:
        pack()
    scenario()
