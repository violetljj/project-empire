"""Blender 5.3: from v2, run blender -b -P task280_unit_review.py -- IU01 [IU02 ...].

--only accepts individual IDs in one batch. --trio creates the fixed-scale comparison.
"""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy

import task271_review_studio as art
from task269_review_inspect import area24
from task274_batch_review import CELL, image_set, image_at, motions
from task280_review import count_colours
from task280_unit_review_data import (BASE, CURRENT, ROOT, TRIO, WORK, archived, dump, photo_dir,
                                      roster, sha, signature, timing)

TAGS = ("old-blue", "new-blue", "new-red", "old-red")


def photograph(group, key, name, scratch):
    old_root = archived(key)
    old_sha, old_vat, old_info = signature(old_root, key)
    new_sha, new_vat, new_info = signature(CURRENT, key)
    if old_sha == new_sha:
        raise ValueError(f"{key}: no revision relative to {BASE}")
    if new_info["fps"] != old_info["fps"] or timing(old_info) != timing(new_info):
        raise ValueError(f"{key}: clip timing changed")
    folder = photo_dir(group, key)
    folder.mkdir(parents=True, exist_ok=True)
    receipt = folder/"measurement.json"
    if receipt.exists():
        last = json.loads(receipt.read_text(encoding="utf-8"))
        if (last["sha256"], last["vat"], last["oldSha256"], last["oldVat"]) == (new_sha, new_vat, old_sha, old_vat):
            if all((folder/f).is_file() and sha(folder/f) == h for f,h in last["raw"].items()):
                return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    old = art.animated(old_root/(key+".glb"), scratch)
    new = art.animated(CURRENT/(key+".glb"), scratch)
    before, now = art.pose(old, "idle", 0), art.pose(new, "idle", 0)
    scene = bpy.data.scenes.new("Matched old/new unit")
    pixels = image_set(scene, [[(before,"blue"), (now,"blue"), (now,"red"), (before,"red")]],
                       art.GAME_DIRECTION, folder/"row.png")
    tiles = [image_at(pixels, 0, i) for i in range(4)]
    digests = {}
    for label, tile in zip(TAGS, tiles, strict=True):
        opaque = tile[:, :, 3] >= 192
        if not opaque.any() or opaque[[0,-1],:].any() or opaque[:,[0,-1]].any():
            raise ValueError(f"Invalid framing: {key} {label}")
        for suffix, rgba in (("", tile), ("-24", area24(tile))):
            path = folder/(label+suffix+".png")
            art.studio.write_board(rgba, [], path)
            digests[path.name] = sha(path)
    walking = bpy.data.scenes.new("Four actual VAT phases")
    motion = motions(walking, [(key, new)], folder/"motion-row.png")[key]
    digests[motion["file"]] = motion["sha256"]
    new_counts, old_counts = count_colours(tiles[1], tiles[2]), count_colours(tiles[0], tiles[3])
    if signature(CURRENT, key)[:2] != (new_sha, new_vat):
        raise ValueError(f"Updated during photography, retry {key}")
    dump(receipt, dict(id=key, name=name, source=(CURRENT/(key+".glb")).relative_to(ROOT).as_posix(),
         sha256=new_sha, oldSha256=old_sha, vat=new_vat, oldVat=old_vat, counts=new_counts,
         pct=100*new_counts[0]/new_counts[1], oldCounts=old_counts, oldPct=100*old_counts[0]/old_counts[1],
         triangles=len(new.geometry), fps=new_info["fps"], clips=timing(new_info), motion=motion, raw=digests))
    print(f"PHOTOGRAPHED {group} {key} {new_sha[:12]} {new_counts}", flush=True)


def photograph_trio(scratch):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    shapes, sources = [], []
    out = WORK/"trio"
    out.mkdir(parents=True,exist_ok=True)
    for key in TRIO:
        new_sha, new_vat, _ = signature(CURRENT, key)
        if new_sha == signature(archived(key), key)[0]:
            raise ValueError(f"Unrevised {key} in silhouette comparison")
        model = art.animated(CURRENT/(key+".glb"), scratch)
        shapes.append(art.pose(model,"idle",0))
        sources.append(dict(id=key, sha256=new_sha, vat=new_vat))
    frame = art.view_frame([shape.points for shape in shapes], art.GAME_DIRECTION, 1, 1, .81)
    scene = bpy.data.scenes.new("Unscaled silhouette comparison")
    pixels = image_set(scene, [[(shape, "blue") for shape in shapes]], art.GAME_DIRECTION, out/"row.png")
    masks, raws = [], {}
    for i, key in enumerate(TRIO):
        tile = image_at(pixels, 0, i)
        small = area24(tile)
        shadow = small.copy()
        shadow[:,:,:3] = (33,33,28)
        masks.append(small[:,:,3] >= 128)
        for mode, data in (("portrait",tile),("colour",small),("mask",shadow)):
            path = out/f"{key}-{mode}.png"
            art.studio.write_board(data, [], path)
            raws[path.name] = sha(path)
    pairs = []
    for i,j in ((0,1),(0,2),(1,2)):
        pairs.append(dict(ids=[TRIO[i],TRIO[j]], intersection=int((masks[i]&masks[j]).sum()),
                          union=int((masks[i]|masks[j]).sum())))
    for item in sources:
        if signature(CURRENT,item["id"])[:2] != (item["sha256"],item["vat"]):
            raise ValueError("Updated during shared silhouette photography")
    dump(out/"measurement.json",dict(sources=sources,frameCentre=list(frame[0]),frameSpan=frame[1],
         camera=list(art.GAME_DIRECTION),clip="idle",sampleFrame=0,pairs=pairs,raw=raws))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups",nargs="*")
    parser.add_argument("--only",nargs="+")
    parser.add_argument("--trio",action="store_true")
    parser.add_argument("--cpu",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not args.groups and not args.trio:
        parser.error("Select a batch or --trio")
    if not args.cpu:
        os.environ["TASK271_REVIEW_GPU"]="1"
    WORK.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=WORK) as scratch:
        for group in args.groups:
            entries=roster(group)
            if args.only and not set(args.only)<=dict(entries).keys():
                raise ValueError("Requested model not in selected group")
            for key,name in entries:
                if not args.only or key in args.only:
                    photograph(group,key,name,Path(scratch))
        if args.trio or ("IU01" in args.groups and not args.only):
            photograph_trio(Path(scratch))


if __name__=="__main__":
    main()
