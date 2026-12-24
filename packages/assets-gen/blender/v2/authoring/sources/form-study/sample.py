"""Sample isolated MPFB surface and the game skeleton. No render, no helper geometry."""

import os

from pathlib import Path

import addon_utils
import bpy
import numpy as np

OUT = Path(os.environ["FORM_OUT"])
addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService

targets = Path(LocationService.get_mpfb_data("targets"))
COUNT = 13380


def sample(female, profile):
    info = TargetService.get_default_macro_info_dict()
    age = 0.46 if female else 0.52
    muscle, weight = {
        "base": (0.54, 0.49) if female else (0.64, 0.53),
        "power": (0.95, 0.74),
        "lean": (0.48, 0.26),
        "stout": (0.49, 0.89),
        "veteran": (0.32, 0.43),
    }[profile]
    info.update(
        gender=float(not female),
        age=0.94 if profile == "veteran" else age,
        muscle=muscle,
        weight=weight,
        height=0.54,
        proportions=0.57,
        race=dict(caucasian=0.78, african=0.10, asian=0.12),
    )
    human = HumanService.create_human(mask_helpers=False, macro_detail_dict=info)
    for name, value in (
        ("head/head-square", 0.11 if female else 0.22),
        ("chin/chin-width-incr", 0.09 if female else 0.22),
        ("nose/nose-volume-incr", 0.06 if female else 0.15),
    ):
        TargetService.load_target(human, str(targets / (name + ".target.gz")), weight=value)
    bpy.context.view_layer.update()
    mesh = human.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    v = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", v.ravel())
    v = v[:COUNT].copy()
    bottom = v[:, 2].min()
    v[:, 2] -= bottom
    scale = (1.67 if female else 1.78) / v[:, 2].max()
    v *= scale
    print("sample", female, profile, len(v), v.min(0), v.max(0), flush=True)
    out = {"v": v}
    if profile == "base":
        rig = HumanService.add_builtin_rig(human, "game_engine")
        bpy.context.view_layer.update()
        print("transforms", human.matrix_world, rig.matrix_world)
        bones = list(rig.data.bones)
        names = [b.name for b in bones]
        joints = np.array([[b.head_local[:], b.tail_local[:]] for b in bones])
        joints[:, :, 2] -= bottom
        joints *= scale
        print(
            "joints",
            [
                (n, p.round(3).tolist())
                for n, p in zip(names, joints)
                if n in ("head", "upperarm_l", "neck_01", "pelvis", "Root")
            ],
        )
        normals = np.array([b.matrix_local.col[2].xyz[:] for b in bones])
        parents = np.array([names.index(b.parent.name) if b.parent else -1 for b in bones])
        source = human.data
        polys = [p for p in source.polygons if max(p.vertices) < COUNT]
        uv = source.uv_layers.active.data
        weights = np.zeros((COUNT, len(names)), np.float32)
        lookup = {g.index: names.index(g.name) for g in human.vertex_groups if g.name in names}
        for vert in source.vertices[:COUNT]:
            for g in vert.groups:
                if g.group in lookup:
                    weights[vert.index, lookup[g.group]] = g.weight
        print(
            "weight stats",
            weights.sum(1).min(),
            weights.sum(1).max(),
            len(polys),
            set(len(p.vertices) for p in polys),
        )
        out.update(
            names=names,
            joints=joints,
            parents=parents,
            normals=normals,
            weights=weights,
            faces=[i for p in polys for i in p.vertices],
            counts=[len(p.vertices) for p in polys],
            uv=[uv[i].uv[:] for p in polys for i in p.loop_indices],
        )
        bpy.data.objects.remove(rig, do_unlink=True)
    bpy.data.objects.remove(human, do_unlink=True)
    np.savez_compressed(OUT / (("F" if female else "M") + "-" + profile + ".npz"), **out)


for name in ("base", "power", "lean", "stout", "veteran"):
    for sex in (False, True):
        sample(sex, name)
