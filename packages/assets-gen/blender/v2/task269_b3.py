"""Reissue the six civilian rigs without changing the authored bodies or work/heal clips."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1]/"vat")]

from regiment_rig import append_action, retain_streams
from single_mesh import Glb
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_b3_motion import DURATION, jog_frames
from task269_sources import _read_blob
from vat_bake import run as bake_vat


REFERENCE = "fd7589b26bb41bfa391e3f6551f6e68a26b1a470"
SPEED = {f"v2_{role}_{civ}": speed for role,speed in (
    ("villager",1.70),("field_pioneer",2.06),("hospitaller_standard",2.10))
    for civ in ("west_europe","steppe_nomad")}
SCRATCH = HERE.parents[3]/"tmp/task-269/batch3"


def prepared_geometry(identity, stage):
    path = stage/(identity+"-released.glb")
    path.write_bytes(_read_blob(REFERENCE, f"packages/assets-gen/blender/v2/authoring/desktop/{identity}.glb"))
    glb = Glb(path)
    retain_streams(glb)
    part, = glb.document["meshes"][0]["primitives"]
    attrs = part["attributes"]
    nfront = part["extras"]["empireFrontVertices"]
    triangles = part["extras"]["empireFrontTriangles"]
    indices = glb.array(part["indices"]).ravel()
    # These contiguous ranges are the complete original mantle, sleeves and
    # apron/overlap cloth slices in the pinned packed mesh. Re-dye the
    # existing panels, never the underlying skin, tools or belt fittings.
    livery = {
        "v2_villager_west_europe": ((590,1115), (2397,2894)),
        "v2_villager_steppe_nomad": ((570,1021), (1679,2239), (2303,2569)),
        "v2_field_pioneer_steppe_nomad": ((2768,3171), (3171,3444), (3444,4289)),
    }
    changes = {}
    if identity in livery:
        color = glb.source_accessors[attrs["COLOR_0"]]
        mask = np.frombuffer(glb.view(color["bufferView"]), np.uint8).reshape((-1,4)).copy()
        for beg,end in livery[identity]:
            mask[beg:end,0] = 255
        # Keep each triangle in one dye region, including where the mantle joins
        # the coat. This is the same discrete red-channel rule used by vat-bounds.
        front = indices[:3*triangles].reshape((-1,3))
        pigment = mask[front,0]
        if np.any(pigment != pigment[:,:1]):
            raise ValueError(f"{identity}: a triangle crosses the source cloth livery")
        changes[color["bufferView"]] = mask[:nfront].tobytes()
    if len(indices) > 3*triangles:
        # The released packer stored original vertices/faces first and appended
        # reversed duplicates. Trim those views in place; never weld UV or skin seams.
        if indices[:3*triangles].max() >= nfront or indices[3*triangles:].min() < nfront:
            raise ValueError(f"{identity}: reversed-side layout changed")
        shrink = {i: nfront for i in attrs.values()}
        shrink[part["indices"]] = 3*triangles
        for i,n in shrink.items():
            a = glb.source_accessors[i].copy()
            a["count"] = n
            if a.get("normalized"):
                # COLOR_0 is a normalized byte-vector; keep its stored bytes.
                data = np.frombuffer(glb.view(a["bufferView"]), np.uint8).reshape((-1,4))[:n]
            else:
                data = glb.array(i)[:n]
            if "min" in a:
                a["min"],a["max"] = data.min(axis=0).tolist(),data.max(axis=0).tolist()
            glb.document["accessors"][i] = a
            changes.setdefault(a["bufferView"],data.tobytes())
    if changes:
        glb.binary.clear()
        glb.document["bufferViews"] = []
        for i,v in enumerate(glb.source_views):
            props = {k:x for k,x in v.items() if k not in ("buffer","byteOffset","byteLength")}
            glb.append(changes.get(i,glb.view(i)),**props)
    if "TEXCOORD_1" not in attrs:
        # The villagers' ORM already contains baked AO on the original mapped UV
        # islands. Bind that exact layout as UV1 too, without repacking their paint.
        attrs["TEXCOORD_1"] = attrs["TEXCOORD_0"]
        glb.document["materials"][part["material"]]["occlusionTexture"]["texCoord"] = 1
    prepared = stage/(identity+"-fronts.glb")
    glb.write(prepared)
    return Glb(prepared)


def author(identity, stage, donor=None):
    glb = prepared_geometry(identity,stage)
    retain_streams(glb)
    clips = glb.document["animations"]
    old = next(i for i,a in enumerate(clips) if a["name"]=="walk")
    append_action(glb,"walk",DURATION,lambda times: jog_frames(glb,donor,SPEED[identity],times,
                  carries_standard=identity.startswith("v2_hospitaller_standard_")))
    clips[old] = clips.pop()
    path = stage/(identity+".glb")
    glb.write(path)
    limit_material_atlases(path)
    return path


def build_packed(identity,raw_dir,threads=2):
    """Return the finished, already single-primitive skinned GLB; do not combine again."""
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads = "FIXED",threads
    role = "v2_villager_"
    if identity.startswith(role):
        return author(identity,raw_dir)
    civ = "west_europe" if identity.endswith("west_europe") else "steppe_nomad"
    # The actual corresponding villager action, not the former slow worker loop, is
    # the retarget source. Recreating it locally also makes each ID build standalone.
    donor = Glb(author(role+civ,raw_dir))
    return author(identity,raw_dir,donor)


build_unit = build_packed


def pack_unit(identity,output,threads=2):
    """Publish a matching GLB and three VAT files without a redundant material bake."""
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=SCRATCH,prefix=identity+"-") as directory:
        stage = Path(directory)
        model = build_packed(identity,stage,threads)
        bake_vat(model,stage/"vat",30,False)
        publish(model,stage/"vat",output)
    return output/(identity+".glb")
