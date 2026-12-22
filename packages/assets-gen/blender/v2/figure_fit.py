"""Fit the three reviewed people on f859eb25; preserve joints, clocks and UV1.

Blender 5.3: --python figure_fit.py -- --work tmp/fit <ids>. Review the
candidate, then repeat with --publish and rebuild those desktop assets.
"""
from pathlib import Path
import argparse
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artisan_people import Glb, OUT, bake_vat, publish, same_bundle
from field_kit import check
from figure_surfaces import tailor
from task269_sources import review_baseline
from task271_foot_mesh import components

BASE = "f859eb25c587aac5e76167c530d84da3e05018e5"
# First triangle of each welded piece on this pinned revision. These are
# not ranges: armour and lining may interleave in the same index buffer.
PARTS = {
    "v2_militia_west_europe": {
        "face": [24, 4270], "jerkin": [3458], "belt": [2714], "mantle": [5888],
        "trousers": [2833, 2959], "boots": [4680, 4813], "sleeves": [2168, 2281],
    },
    "v2_spearman_nordic_viking": {
        "kirtle": [2818], "trousers": [3114, 3308], "boots": [986, 1119],
        "girdle": [5298], "cap": [3994, 4086], "nose": [4104], "rim": [5202],
        "pads": [5090, 5146], "sleeves": [3018, 3212], "collar": [4136, 4142],
    },
    "v2_knight_west_europe": {
        "visor": [3693], "trim": [3929, 3937, 5923, 5943, 5953],
        "cuirass": [4911], "gorget": [5583],
        "pauldrons": [5359, 5499], "mail": [5303, 5443], "vambrace": [2813, 2879],
        "riding_boot": [2983, 3117],
    },
}


def smooth(x, lo, hi):
    t = np.clip((x-lo)/(hi-lo), 0., 1.)
    return t*t*(3.-2.*t)


def bell(x, c, w):
    return np.exp(-((x-c)/w)**2)


def form(part, p, side, north):
    x, y, z = p.T
    a = np.arctan2(x, z+6.)
    if part == "face":
        # Hair and facial mesh must meet at the same brow even in profile.
        crown = smooth(y, 606., 666.)
        x = x*(1.+.084*crown)
        z = z*(1.+.046*crown)
    elif part == "mantle":
        # Open the neckline, tuck the leather in at the ribs and put the
        # weight at the outer shoulder. No straight, horizontal lower rim.
        hem = 1.-smooth(y, 553., 630.)
        pleat = np.cos(8*a) + .28*np.sin(5*a)
        y = y+5.-hem*(14.+5.*np.sin(a)**2+3.6*pleat)
        x = x*(1.+.065*np.sin(a)**2+.023*pleat*hem)
        z = z*(1.015+.027*pleat*hem)
    elif part in ("jerkin", "kirtle"):
        waist = bell(y, 427., 46.)
        chest = bell(y, 526., 59.)
        hem = 1.-smooth(y, 297., 426.)
        flute = .032*np.sin(a*9+.007*y)+.021*np.cos(a*13)
        size = 1.+.057*chest-.082*waist+hem*(flute-.045)
        if north:
            size = 1.+.082*waist+.05*chest+flute*hem
            y = y-19.*hem
        else:
            y = y+hem*(10.+3.*np.cos(5*a))
            # The neckline stays under the mantle during the forward cut.
            size -= .09*smooth(y,545.,602.)
        x, z = x*size, z*(size-.042*hem)
    elif part == "belt":
        x, z = x*.926, z*.932
    elif part == "girdle":
        x, z, y = .798*x, .704*z, 404.+.64*(y-402.)
    elif part == "trousers":
        # Calf mass is high and behind the shin. Narrow the fold at the
        # knee without shrinking the thigh or moving the ankle into the shoe.
        cx = side*(63. - .122*np.maximum(0., y-138.))
        cz = -25.+.085*np.maximum(0., y-116.)
        calf, knee = bell(y, 150., 32.), bell(y, 200., 19.)
        size = 1.+.125*calf-.082*knee+.035*bell(y, 257., 46.)
        x = cx+(x-cx)*size
        z = cz+(z-cz)*size-4.2*calf+3.2*knee
    elif part == "boots":
        shaft = smooth(y, 64., 113.)
        x = side*64.+(x-side*64.)*(1.08+.108*shaft-.08*bell(y, 50., 18.))
        z = z*(1.08+.065*shaft)+4.*smooth(z, 0., 45.)
    elif part == "sleeves" and not north:
        # The Nordic thrust closes the inner elbow gusset at frame 162.
        # Keep its fitted sleeve unchanged rather than folding it through.
        swell = bell(y, 505., 46.)
        cx = side*(117.+(513.-y)*.425)
        x = cx+(x-cx)*(1.+.088*swell)
        z = z*(1.+.074*swell)
    elif part in ("cap", "nose", "rim"):
        # Keep the nose bar in front of the face. Lower the deep rear lip
        # and bring both the steel shell and the rim in over the temples.
        x, z = x*.849, (z+9.)*.883-6.
        y = y-3.+smooth(y, 692., 737.)*4.
        if part == "rim":
            x, z = 1.085*x, 1.078*z
            y = 682.+(y-683.)*.75-3.
    elif part in ("pads", "collar"):
        x, z = x*.92, z*.966
        y = y-6.*smooth(np.abs(x), 69., 123.)
    elif part in ("visor", "trim"):
        x = x*(1.06-.06*bell(y, 898., 23.))
        z = z+6.*smooth(z, 5., 42.)*bell(y, 924., 31.)
        y = y-10.
    elif part == "gorget":
        x, z = x*1.05, z*1.07
        y = y-4.
    elif part == "cuirass":
        shape = 1.+.083*bell(y, 772., 55.)-.04*bell(y, 676., 30.)
        x, z = x*shape, (z+45.)*shape-45.
    elif part in ("pauldrons", "mail"):
        x, z = x*1.045, z*1.07
        y = y-6.*smooth(np.abs(x), 85., 135.)
    elif part == "vambrace":
        z = 96.+(z-96.)*1.06
        y = 761.+(y-761.)*1.12
    elif part == "riding_boot":
        z = z*1.13
    return np.column_stack((x,y,z))


def sculpt(key, model, target):
    g = Glb(model)
    part, = g.document["meshes"][0]["primitives"]
    a = part["attributes"]
    faces = g.array(part["indices"]).reshape(-1,3)
    p = g.array(a["POSITION"]).astype(np.float64)*1000.
    rest = p.copy()
    n = g.array(a["NORMAL"]).astype(np.float64)
    t = g.array(a["TANGENT"]).copy()
    uv = g.array(a["TEXCOORD_0"]).copy()
    pieces = {min(gr): np.unique(faces[gr]) for gr in components(p/1000., faces)}
    regions = {}
    north = "nordic" in key

    def unit(v):
        return v/np.maximum(1.e-12, np.linalg.norm(v, axis=1, keepdims=True))

    for label, starts in PARTS[key].items():
        for idx in starts:
            ids = pieces[idx]
            pts = rest[ids]
            side = np.sign(pts[:,0].mean())
            def change(q):
                return form(label, q, side, north)
            p[ids] = change(pts)
            jac = np.stack([(change(pts+e)-change(pts-e))/.1 for e in .05*np.eye(3)], axis=2)
            if np.linalg.det(jac).min() < .18:
                raise ValueError(f"{label}: folded surface")
            n[ids] = unit(np.linalg.solve(jac.transpose(0,2,1), n[ids,:,None])[:,:,0])
            t[ids,:3] = unit((jac @ t[ids,:3,None])[:,:,0])
        regions[label] = np.concatenate([pieces[k] for k in starts])
    # Repack views in place: preserve every skin and animation accessor.
    changes = tailor(g, regions, rest, uv, north, target.parent)
    for name,values in (("POSITION",p/1000.),("NORMAL",n),("TANGENT",t),("TEXCOORD_0",uv)):
        acc = g.source_accessors[a[name]]
        data = values.astype("<f4")
        if data.nbytes != len(g.view(acc["bufferView"])) or not np.isfinite(data).all():
            raise ValueError(f"{key}: unexpected layout for {name}")
        if "min" in acc:
            acc.update(min=data.min(0).tolist(),max=data.max(0).tolist())
        changes[acc["bufferView"]] = data.tobytes()
    g.document["accessors"] = g.source_accessors
    for i, view in enumerate(g.source_views):
        props = {k:v for k,v in view.items() if k not in ("buffer","byteOffset","byteLength")}
        g.append(changes.get(i,g.view(i)), **props)
    g.write(target)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--publish", action="store_true")
    cli.add_argument("--previous", type=Path)
    cli.add_argument("ids", choices=PARTS, nargs="+")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    stage = args.work/"current"
    stage.mkdir(parents=True,exist_ok=True)
    for key in args.ids:
        old = review_baseline(key, args.work/"before", BASE)
        model = stage/(key+".glb")
        vat = stage/"vat"/key
        if not args.publish:
            sculpt(key,old/model.name,model)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = "FIXED", 2
            bake_vat(model,vat,30,False)
        data = check(key,old,stage)
        if args.publish and not same_bundle(key,stage):
            if not same_bundle(key,old) and not (args.previous and same_bundle(key,args.previous)):
                raise ValueError(f"{key}: base changed since review")
            publish(model,vat,OUT)
        print(key,data["vertices"],data["frames"],flush=True)


if __name__=="__main__":
    main()
