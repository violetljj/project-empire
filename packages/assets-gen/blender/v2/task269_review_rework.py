"""Review the royal gait and the steppe knight against their immediately preceding releases.

Under the task-269 lock: blender -b -t 2 -P task269_review_rework.py -- --only v2_king_west_europe
The publish step is pixel-only: python task269_review_rework.py --publish
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from task269_review_queue_index import SavedFacts, gallery, read_metrics
from task269_sources import review_baseline
from task269_review_expansion import source_digest

TICKET = HERE.parents[3] / "tmp" / "task-269"
ROOT = TICKET / "rework-final"
PREVIEWS = HERE / "previews"
INDEX = PREVIEWS / "task269-rework-index.html"
# This snapshot contains the approved B6 kings AND the approved B7 knight.
REVISION = "dc5b7da3"
UNITS = {"v2_king_west_europe": 6, "v2_king_steppe_nomad": 6, "v2_knight_steppe_nomad": 7}


def files(key):
    donor = TICKET / ("king-fix" if UNITS[key] == 6 else "knight-fix")
    current = donor / "packed"
    if not current.is_dir():
        current = HERE / "authoring" / "desktop"
    return current, donor / "metrics.json"


def previous(key):
    archive = SavedFacts()
    archive.feed((PREVIEWS / f"task269-batch{UNITS[key]}-index.html").read_text(encoding="utf-8"))
    return archive.units[key]


def dyed_bind_vertices(model):
    """The exported COLOR_0 mask is a normalized U8 VEC4, not a material name."""
    import numpy as np
    glb = model.glb
    points, dye = [], []
    for binding in model.meta["primitives"]:
        attrs = glb.document["meshes"][binding["mesh"]]["primitives"][binding["primitive"]]["attributes"]
        bind = glb.array(attrs["POSITION"])
        c = glb.source_accessors[attrs["COLOR_0"]]
        if (c["componentType"], c["type"], c.get("normalized")) != (5121, "VEC4", True):
            raise ValueError("Expected the packed desktop COLOR_0 mask")
        view = glb.source_views[c["bufferView"]]
        red = np.ndarray((c["count"],), dtype=np.uint8, buffer=glb.view(c["bufferView"]),
                         offset=c.get("byteOffset", 0), strides=(view.get("byteStride", 4),))
        points.append(bind)
        dye.append(red > 127)
    return np.concatenate(points), np.concatenate(dye)


def trace_hem(model):
    """Follow both rear panels: fixed team-dyed vertices, chosen in the bind pose."""
    import numpy as np
    bind, dye = dyed_bind_vertices(model)
    hem=dye & (bind[:,1]>.17) & (bind[:,1]<.28) & (bind[:,2]<0)
    groups=[np.flatnonzero(hem & (side*bind[:,0]>.015)) for side in (1,-1)]
    if any(len(g) == 0 for g in groups):
        raise ValueError("No rear hem found on one side of the royal mantle")
    clip = model.vat.clips["walk"]
    delta = []
    for f in range(clip["frameCount"]):
        # Blender +Y is aft. The difference cancels translation of the body.
        y = model.vat.points(clip["firstFrame"] + f)[:, 1]
        delta.append(float(y[groups[0]].mean() - y[groups[1]].mean()))
    return delta


def detail_row(scene, scratch, models, entries, direction, width, tile_height, label, subtitle, common=None):
    """Render one row at fixed world scale; crop each tile separately to contain long weapons."""
    import numpy as np
    import task264_review as studio
    import task269_review_inspect as inspect
    from task264_fleet_review import blank, PLATE
    from task264_land_review_vat import axes, render

    view = axes(direction)
    poses = [(model, model.vat.pose(clip, frame), text) for model, clip, frame, text in entries]
    count = len(poses)
    cell = (width-40) // count
    # On both sides of the knight, frame the horse, not the lance. Identical
    # side crops keep the saddle region large enough to inspect its needlework.
    subset = []
    for model, pose, _ in poses:
        ids = slice(None)
        if models == "horse":
            ids = np.flatnonzero(np.isin(model.vat.bones, ("Withers", "HorseNeck", "HorseHead",
                "Front.L.lower", "Front.R.lower", "Hind.L.lower", "Hind.R.lower", "Torso",
                "Neck", "Head", "ForeLHoof", "ForeRHoof", "HindLHoof", "HindRHoof")))
        elif models == "saddle":
            _,dye=dyed_bind_vertices(model)
            ids=np.flatnonzero(dye & (model.vat.bones=="Withers"))
        subset.append((pose[0], pose[1][ids], pose[2][ids]))
    frame = studio.measured_frame(common if common is not None else subset, view, cell-50, tile_height-18)
    stride = cell+390
    for i, (model, pose, _) in enumerate(poses):
        studio.add_pose(scene, model.parts, pose, model.paint["蓝方"], view, frame,
                        (stride*(i+.5), tile_height/2), tile_height)
    rgba = render(scene, scratch / (scene.name + ".png"), stride*count, tile_height)
    board = blank(tile_height+102, width)
    board[0:1,20:width-20,:3] = studio.RULE
    labels = [(23,22,34,studio.INK,label),(14,385,32,studio.SUB,subtitle)]
    for i, (_, pose, text) in enumerate(poses):
        x = 20+i*cell
        board[52:-8,x:x+cell-7,:3] = PLATE
        cut = int(stride*(i+.5))-(cell-8)//2
        inspect.paste(board, rgba[:,cut:cut+cell-8], x, 52)
        labels.append((15,x+12,tile_height+78,studio.INK,f"{text}　 F{pose[0]:03d}"))
    return board, labels


def gait_labels(old, new, rates, mounted):
    import task264_review as studio
    labels = [(23,22,655,studio.INK,"单骑步态　walk" if mounted else "国王步态　walk")]
    for i,(model,speed) in enumerate(zip((old,new),rates)):
        duration=model.vat.clips["walk"]["durationSeconds"]
        suffix = "" if mounted else f"　／　{120/duration:.0f} 步/分"
        text=f"{('上轮','返修')[i]}　{speed:.2f} 格/秒 × {duration:.3f} 秒 = {speed*duration:.3f} 格/圈{suffix}"
        labels.append((16,22+i*657,688,studio.SUB,text))
    return labels


def render_one(key, current, metric, old_record):
    import bpy
    import numpy as np
    import task264_review as studio
    import task269_review as cards
    import task269_review_core as facts
    import task269_review_inspect as photo
    from task269_review_queue import identity, seat_counts
    from task264_fleet_review import blank
    from task264_land_review_vat import render

    baseline = ROOT / "baseline"
    if not (baseline/"vat"/key/"vat.json").exists():
        review_baseline(key,baseline,REVISION)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    role,name,civ=identity(key)
    mounted=role=="knight"
    width,height=cards.W,1060
    with TemporaryDirectory(dir=ROOT) as d:
        scratch=Path(d)
        old,new=(cards.Model(key,folder,scratch) for folder in (baseline,current))
        if old.digest!=old_record["sourceSha256"] or old.digest==new.digest or new.digest!=metric["sha256"]:
            raise ValueError(f"{key}: previous review or replacement digest mismatch")
        if old.vat.clips.keys()!=new.vat.clips.keys():
            raise ValueError(f"{key}: replacement lost or added action slots")
        camera=photo.framing(new,old)
        photos=[photo.readback(key,m,ROOT/"readback",camera) for m in (new,old)]
        board=blank(height,width)
        labels=[(36,20,51,studio.INK,civ+name),(17,22,82,studio.SUB,"返修复审　／　上轮已审成品对照"),
                (15,740,44,studio.SUB,key),(14,740,74,studio.SUB,f"{REVISION} · 旧 {old.digest[:12]}　→　新 {new.digest[:12]}")]
        unit=SimpleNamespace(view=(-1.17,-.76,.53) if mounted else (.90,-1.60,.52))
        cards.heroes(scene,board,labels,unit,old,new,canvas_height=height)
        cards.native_silhouettes(board,labels,old,new)
        cards.horizontal_rule(board,625)
        rates=(old_record["motion"]["speed"],metric["speed"])
        labels.extend(gait_labels(old,new,rates,mounted))
        phases=(0,.25,.5,.75)
        cards.motion_rows(scene,board,labels,(old,new),"walk",(phases,phases),(1,-.04,.04),712,canvas_height=height)
        slip=f"支撑脚最大滑移　上轮 {old_record['motion']['slide']:.4f} 格　／　返修 {metric['slide']:.4f} 格"
        note="默认四骑方阵冲锋仍为 2.74 格/秒。 " if mounted else "帧号从各自 walk 首帧起算。"
        labels.append((15,22,1035,studio.SUB,slip+"　　"+note))
        rgba=render(scene,scratch/"poses.png",width,height)
        photo.paste(board,rgba,0,0)
        seats,copy=photo.panel(name,name,photos,width,same_unit=True,revision=REVISION)
        board=np.concatenate((board[:440],seats,board[440:]))
        labels=[(s,x,y+(len(seats) if y>=440 else 0),c,t) for s,x,y,c,t in labels]
        labels.extend((s,x,y+440,c,t) for s,x,y,c,t in copy)
        rows=[]
        hem_values={}
        if not mounted:
            rear=[]
            for i,m in enumerate((old,new)):
                curve=trace_hem(m)
                hem_values[m.digest]=curve
                # Opposite extrema and the crossing between them, in the actual walk.
                a,b=sorted((int(np.argmin(curve)),int(np.argmax(curve))))
                frames=(a,(a+b)//2,b)
                poses=[(m,"walk",f,title) for f,title in zip(frames,("一侧后摆","中间步相","另一侧后摆"))]
                spread=max(curve)-min(curve)
                rear.append((poses,spread))
            all_poses=[m.vat.pose(clip,f) for entries,_ in rear for m,clip,f,_ in entries]
            for i,(poses,spread) in enumerate(rear):
                rows.append(detail_row(bpy.data.scenes.new(f"Hem{i}"),scratch,"person",poses,(.52,1.1,.27),
                    width,211,("上轮","返修")[i]+"　／　披风背视",
                    f"同尺度：左右后摆前后间距变化 {spread:.3f} 格；取本循环间距的两个极值和中间帧。",common=all_poses))
        else:
            poses=[(old,"idle",0,"上轮　栗色马／长马衣"),(new,"idle",0,"返修　浅色马／短鞍褥")]
            for i,side in enumerate((1,-1)):
                rows.append(detail_row(bpy.data.scenes.new(f"Saddle{i}"),scratch,("horse","saddle")[i],poses,(side,.22,.23),
                    width,286,("左侧　／　马色与鞍褥","右侧近摄　／　鞍褥下摆")[i],
                    ("同尺比较两匹马的底色、肩、腹与后胯。","两版共用近摄装框；比较鞍褥侧面的长度和浅色人字纹。")[i]))
        rows.append(facts.data_panel((new,old),photos,width))
        for row,copy in rows:
            labels.extend((s,x,y+len(board),c,t) for s,x,y,c,t in copy)
            board=np.concatenate((board,row))
        target=ROOT/"components"/key/new.digest
        target.mkdir(exist_ok=True,parents=True)
        path=target/"card.png"
        studio.write_board(board,labels,path)
        record={"id":key,"label":civ+name,"role":role,"baselineRevision":REVISION,"oldSha256":old.digest,
            "sourceSha256":new.digest,"oldSpeed":rates[0],"walkSeconds":new.vat.clips["walk"]["durationSeconds"],
            "oldWalkSeconds":old.vat.clips["walk"]["durationSeconds"],"height":len(board),"triangles":len(new.geometry),
            "motion":{k:metric[k] for k in ("source","speed","slide")},"oldColor":seat_counts(photos[1]),
            "newColor":seat_counts(photos[0]),"cardSha256":sha256(path.read_bytes()).hexdigest()}
        if hem_values:
            record["hemLeftMinusRightAftTiles"]=hem_values
        (target/"stamp.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
        print(key,new.digest,path,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only",nargs="+",choices=UNITS)
    p.add_argument("--publish",action="store_true")
    params=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:])
    if params.publish and params.only:
        p.error("The final index must include all three units")
    ROOT.mkdir(exist_ok=True,parents=True)
    plates=[]
    for key in params.only or UNITS:
        current,measurements=files(key)
        metric=read_metrics(measurements,INDEX,[key],current)[key]
        old_record=previous(key)
        if not params.publish:
            render_one(key,current,metric,old_record)
            continue
        source=ROOT/"components"/key/source_digest(current,key)
        signed=json.loads((source/"stamp.json").read_text(encoding="utf-8"))
        card=source/"card.png"
        if (sha256(card.read_bytes()).hexdigest()!=signed["cardSha256"] or signed["sourceSha256"]!=metric["sha256"]
                or signed["oldSha256"]!=old_record["sourceSha256"] or signed["oldSpeed"]!=old_record["motion"]["speed"]
                or signed["motion"]!={f:metric[f] for f in ("source","speed","slide")}):
            raise ValueError(f"{key}: source changed after rendering")
        name="task269-rework-"+key.removeprefix("v2_").replace("_","-")+".png"
        plates.append((name,card,[signed]))
    if params.publish:
        for name,card,_ in plates:
            shutil.copyfile(card,PREVIEWS/name)
        INDEX.write_text(gallery(None,[(n,p) for n,_,p in plates],
                         title="两国国王与苍穹骑士 · 返修复审",revision=REVISION),encoding="utf-8")
        print(INDEX,flush=True)


if __name__=="__main__":
    main()
