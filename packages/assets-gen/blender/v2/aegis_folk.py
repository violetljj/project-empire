"""Saint's morning: tailor a pinned villager, then bake the animation atlas.

From repo root: blender -b --factory-startup -t 4 --python-exit-code 1
  --python packages/assets-gen/blender/v2/aegis_folk.py
"""
from pathlib import Path
import sys
from hashlib import sha256
import json
import shutil

import bpy

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from artisan_people import OUT, Glb, retain_streams, bake_vat
from aegis_folk_motion import author
from aegis_patterns import STAGE as BAKE_ROOT, original

ID="v2_villager_west_europe"
ROOT=BAKE_ROOT/"folk"
STAGE=ROOT/"current"


def cut(folder, fit=None):
    folder.mkdir(parents=True,exist_ok=True)
    donor, _ = original(ID)
    model=Glb(donor)
    retain_streams(model)
    model.document['bufferViews']=[i.copy() for i in model.source_views]
    author(model, **(fit.posture if fit else {}))
    from aegis_folk_cloth import tailor
    tailor(model,folder,linen=fit is not None)
    from aegis_folk_mantle import workshirt
    temp=folder/'sewn.glb'
    model.write(temp)
    model=Glb(temp)
    model.document['accessors']=[i.copy() for i in model.source_accessors]
    workshirt(model, beard=fit.beard if fit else 0, hat=fit.hat if fit else 'straw',
              linen=fit is not None)
    if fit:
        model.write(temp)
        model=Glb(temp)
        retain_streams(model)
        fit.apply(model,folder)
    return model


def bake():
    STAGE.mkdir(parents=True,exist_ok=True)
    model=cut(ROOT)
    target=STAGE/(ID+".glb")
    model.write(target)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.threads_mode,bpy.context.scene.render.threads="FIXED",4
    destination=STAGE/"vat"/ID
    bake_vat(target,destination,30,False)
    meta=json.loads((destination/"vat.json").read_text("utf8"))
    _, baseline = original(ID)
    for field in ("fps","frames","atlas","gpuBytesRgba16PlusRg16"):
        assert meta[field]==baseline[field],field
    assert meta["sourceSha256"]==sha256(target.read_bytes()).hexdigest()
    print(meta["bounds"],meta["maxBakedPositionErrorMm"])
    shutil.copytree(destination,ROOT/"assets/vat"/ID,dirs_exist_ok=True)


if __name__=="__main__":
    bake()
