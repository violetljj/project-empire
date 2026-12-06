"""Compare each TASK-269 army cohort with its archived desktop VATs and approved references."""

import argparse
from dataclasses import dataclass
from html import escape
from importlib import import_module
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import task264_review as studio
from task264_fleet_review import blank, PLATE
from task264_land_review_vat import LandVat, axes, mask, render
import task269_review_inspect as inspect
import task269_review_core as core
import task269_review_expansion as expand
from task269_sources import REVIEW_REVISION, review_baseline

ROOT = HERE.parents[3]
TMP = ROOT/"tmp/task-269"
W,H = 1344,1734
INK,SUB,LINE = studio.INK,studio.SUB,studio.RULE
MODELS = HERE/"authoring/desktop"


@dataclass(frozen=True)
class Unit:
    name: str
    civ: str
    view: tuple
    attack_view: tuple
    # Old and new local attack phases in their respective VAT clips.
    old_attack: tuple
    new_attack: tuple
    new_attack_labels: tuple
    walk_cycles: int = 1


UNITS = {
    "v2_militia_west_europe":Unit("民兵","圣盾王国",(.9,-1.6,.48),(-1.5,.25,.50),
                                  (0,.28,.57,1),(0,14/43,23/43,1),("起势","蓄势","挥击","归位")),
    "v2_skirmisher_steppe_nomad":Unit("投矛手（散兵）","苍穹汗国",(2.45,-3.2,1.15),(-1.3,-.83,.42),
                                      (0,.28,.57,1),(13/33,17/33,22/33,31/33),("蓄势","即将出手","离手随动","补矛归位")),
    "v2_scout_cavalry_steppe_nomad":Unit("斥候骑兵","苍穹汗国",(-1.25,-.76,.49),(-.38,-1.4,.43),
                                         (0,.28,.57,1),(0,11/33,17/33,1),("起势","蓄势","挥刀","归位")),
    "v2_militia_steppe_nomad":Unit("民兵","苍穹汗国",(.9,-1.6,.48),(-1.5,.25,.50),
                                  (0,.28,.57,1),(0,14/43,23/43,1),("起势","蓄势","挥击","归位")),
    "v2_skirmisher_west_europe":Unit("投矛手（散兵）","圣盾王国",(2.45,-3.2,1.15),(-1.3,-.83,.42),
                                    (0,.28,.57,1),(12/33,17/33,21/33,30/33),("蓄势","即将出手","离手随动","补矛归位")),
    "v2_scout_cavalry_west_europe":Unit("斥候骑兵","圣盾王国",(-1.25,-.76,.49),(-.38,-1.4,.43),
                                       (0,.28,.57,1),(0,11/33,17/33,1),("起势","蓄势","挥剑","归位")),
    "v2_spearman_west_europe":Unit("长矛兵","圣盾王国",(.9,-1.65,.57),(1,-.19,.28),
                                   (0,12/34,21/34,1),(0,12/34,21/34,1),("持矛","引矛","刺出","回位")),
    "v2_archer_steppe_nomad":Unit("弓手","苍穹汗国",(.95,-1.5,.56),(-3.3,-1.95,1.5),
                                  (0,.3,.60,1),(4/33,15/33,19/33,30/33),("搭箭","开弓","撒放","回收")),
    "v2_knight_west_europe":Unit("骑士","圣盾王国",(-1.15,-.72,.53),(-1,-.3,.36),
                                 (0,.3,.57,1),(0,10/33,17/33,1),("举枪","后蓄","刺出","回收")),
    expand.SPEAR:Unit("长矛兵","苍穹汗国",(.9,-1.65,.57),(1,-.19,.28),
                      (0,12/34,21/34,1),(0,12/34,21/34,1),("持矛","引矛","刺出","回位")),
    expand.WEST_SWORD:Unit("剑盾兵","圣盾王国",(.9,-1.65,.57),(-1.5,.25,.5),
                           (0,.3,.56,1),(0,.3,.56,1),("持盾","蓄势","挥剑","回位")),
    expand.EAST_SWORD:Unit("剑盾兵","苍穹汗国",(.9,-1.65,.57),(-1.5,.25,.5),
                           (0,.3,.56,1),(0,.3,.56,1),("持盾","蓄势","挥刀","回位")),
    expand.WEST_BOW:Unit("弓手","圣盾王国",(.95,-1.5,.56),(-3.3,-1.95,1.5),
                         (0,.3,.60,1),(4/33,15/33,19/33,30/33),("搭箭","开弓","撒放","回收")),
    expand.MANGUDAI:Unit("蒙古骑射手","苍穹汗国",(-1.2,-.72,.53),(-3.3,-1.95,1.5),
                         (0,.3,.6,1),(6/33,16/33,20/33,1),("搭箭","满弓","撒放","回收")),
}

OPPOSITE = {
    "v2_militia_steppe_nomad":"v2_militia_west_europe",
    "v2_skirmisher_west_europe":"v2_skirmisher_steppe_nomad",
    "v2_scout_cavalry_west_europe":"v2_scout_cavalry_steppe_nomad",
}
COHORTS = {"pilots":tuple(OPPOSITE.values()),"counterparts":tuple(OPPOSITE),"core":tuple(core.SPEEDS),
           "expansion":tuple(expand.RECORDS)}
COUNTERPART_REVISION = "ad6dbe23f048348bffca3413b40e027b2b816138"


class Model:
    def __init__(self,key,models,scratch):
        folder,self.meta,glb,faces,self.parts = studio.ship_meshes(key,models,scratch)
        self.folder,self.glb = folder,glb
        self.vat = LandVat(folder,self.meta,glb)
        self.paint = inspect.seat_palettes(self.parts)
        self.idle = self.vat.pose("idle",0)
        self.geometry = self.idle[1][faces]
        self.digest = self.meta["sourceSha256"]


def image_name(key):
    return "task269-"+key.removeprefix("v2_").replace("_","-")+".png"


def horizontal_rule(canvas,y,x=20,width=W-40):
    canvas[y:y+1,x:x+width,:3] = LINE


def heroes(scene,board,labels,unit,old,new,opposite=None,*,canvas_height=H):
    view = axes(unit.view)
    entries = [(old,"蓝方","旧版 · 蓝方"),(new,"蓝方","新版 · 蓝方")]
    if opposite:
        peer_key,peer = opposite
        entries.append((peer,"蓝方",f"{UNITS[peer_key].civ}已过审同兵种 · 蓝方"))
    else:
        entries.append((new,"红方","新版 · 红方"))
    frame = studio.measured_frame([model.idle for model,_,_ in entries],view,382,245)
    for i,(model,seat,title) in enumerate(entries):
        x = 18+i*437
        board[96:399,x:x+430,:3] = PLATE
        labels.append((17,x+12,122,INK,title))
        # Same scale, world origin and ground zero, without pose-specific re-centering.
        ground = round(262+frame[0][1]*frame[1]*studio.UNIT)
        horizontal_rule(board,ground,x+8,414)
        studio.add_pose(scene,model.parts,model.idle,model.paint[seat],view,frame,(x+215,262),canvas_height)
        if opposite and i==2:
            labels.append((12,x+12,390,SUB,f"参照 GLB　{model.digest[:10]}"))
    labels.extend([(15,21,423,SUB,"待机首帧　／　同机位、同地面原点、同一世界比例"),
                   (15,690,423,SUB,f"旧版 {len(old.geometry):,} 面　·　新版 {len(new.geometry):,} 面　·　新版 {new.meta['fps']} 帧/秒")])


def native_silhouettes(board,labels,old,new):
    views = (axes((.85,-1.45,.57)),axes((1,0,.01)))
    bounds = []
    for view in views:
        xy = np.concatenate([m.geometry.reshape(-1,3) @ np.asarray(view).T for m in (old,new)])
        bounds.append((xy.min(axis=0),xy.max(axis=0)))
    low = min(lo[1] for lo,hi in bounds)
    high = max(hi[1] for lo,hi in bounds)
    width = max(hi[0]-lo[0] for lo,hi in bounds)
    gain = min(21.99/width,23.6/(high-low))
    floor = low-(24.-(high-low)*gain)/(2*gain)
    horizontal_rule(board,440)
    labels.extend([(23,21,472,INK,"24 px 轮廓"),(15,345,470,SUB,
                   f"原图 24 × 24；右侧为最近邻 4 倍放大。四格共用 {gain:.2f} 像素/格，不单独拉伸。")])
    for i,(view,(lo,hi)) in enumerate(zip(views,bounds,strict=True)):
        center = (lo[0]+hi[0])/2
        # mask() reserves a one-pixel border on either side.
        extent = (center-10.995/gain,center+10.995/gain)
        for j,model in enumerate((old,new)):
            x = 22+(2*i+j)*326
            name = ("旧版","新版")[j]+" · "+("斜视","侧视")[i]
            labels.append((16,x,505,INK,name))
            native = mask(model.geometry,view,gain,floor,x_bounds=extent)
            if native.shape!=(24,24):
                raise ValueError(f"Unexpected silhouette size: {native.shape}")
            rgb = np.where(native[:,:,None],INK,studio.PAPER).astype(np.uint8)
            board[550:574,x+12:x+36,:3] = rgb
            board[516:612,x+69:x+165,:3] = rgb.repeat(4,0).repeat(4,1)


def local_frame(model,name,fraction):
    clip = model.vat.clips[name]
    # VAT has an explicit final sample, which may follow a short last interval.
    if fraction >= 1:
        return clip["frameCount"]-1
    return min(round(model.meta["fps"]*clip["durationSeconds"]*fraction),clip["frameCount"]-1)


def motion_rows(scene,board,labels,models,clip,phases,direction,y,new_labels=(),*,canvas_height=H):
    view = axes(direction)
    rows = [[model.vat.pose(clip,local_frame(model,clip,t)) for t in fractions]
            for model,fractions in zip(models,phases,strict=True)]
    frame = studio.measured_frame(rows[0]+rows[1],view,274,125)
    for r,(model,poses) in enumerate(zip(models,rows,strict=True)):
        top = y+r*144
        board[top:top+139,20:W-20,:3] = PLATE
        labels.append((17,30,top+27,INK,("旧版","新版")[r]))
        for i,pose in enumerate(poses):
            cx = 231+i*305
            if clip=="walk":
                ground = round(top+62+frame[0][1]*frame[1]*studio.UNIT)
                horizontal_rule(board,ground,cx-96,192)
            studio.add_pose(scene,model.parts,pose,model.paint["蓝方"],view,frame,(cx,top+62),canvas_height)
            caption = f"{new_labels[i]}　F{pose[0]:03d}" if r==1 and new_labels else f"F{pose[0]:03d}"
            labels.append((13,cx-(45 if r==1 and new_labels else 21),top+132,SUB,caption))


def gait_text(labels,models,rule,unit,mounted=False):
    speed = rule["speedTilesPerSecond"]
    formation_speed = rule.get("defaultRegimentSpeedTilesPerSecond")
    kind = "单骑行速" if mounted else "兵种行速"
    durations = [m.vat.clips["walk"]["durationSeconds"] for m in models]
    old_time,new_time = durations
    labels.extend([(23,21,655,INK,"步态　walk"),(16,280,652,SUB,
                   f"{kind} {speed:.2f} 格/秒　×　旧 {old_time:.3f} 秒 = {old_time*speed:.3f} 格/剪辑"
                   f"　／　新 {new_time:.3f} 秒 = {new_time*speed:.3f} 格/剪辑")])
    cycle = f"新版每段 {unit.walk_cycles} 个同足步态周期，每周期 {new_time*speed/unit.walk_cycles:.3f} 格。"
    if formation_speed and formation_speed!=speed:
        cycle += f"　六骑侧翼阵 {formation_speed:.2f} 格/秒，新版每剪辑 {formation_speed*new_time:.3f} 格。"
    elif not mounted:
        cycle += f"　每分钟 {120*unit.walk_cycles/new_time:.0f} 步。"
    labels.append((15,22,687,SUB,cycle+"　以下为四个步相；相机不随脚移动。"))


def other_clips(scene,board,labels,model,view):
    for j,name in enumerate(("idle","run","death")):
        x = 18+j*437
        board[1473:1669,x:x+429,:3] = PLATE
        clip = model.vat.clips[name]
        end = clip["frameCount"]-1 if name=="death" else model.vat.peak(name)
        poses = [model.vat.pose(name,i) for i in (0,end)]
        frame = studio.measured_frame(poses,view,197,118)
        labels.append((17,x+9,1502,INK,{"idle":"待机","run":"奔跑","death":"倒地"}[name]+"　"+name))
        for i,pose in enumerate(poses):
            cx=x+106+i*211
            studio.add_pose(scene,model.parts,pose,model.paint["蓝方"],view,frame,(cx,1577),H)
            labels.append((13,cx-17,1653,SUB,f"F{pose[0]:03d}"))


def archived_model(key,baseline,scratch,expansion=False):
    if baseline is None:
        if expansion:
            baseline,revision = TMP/"expansion/baseline",expand.REVISION
        elif key in core.SPEEDS:
            baseline,revision = TMP/"core/baseline",core.CORE_REVISION
        elif key in OPPOSITE:
            baseline,revision = TMP/"counterparts/baseline",COUNTERPART_REVISION
        else:
            baseline,revision = TMP/"baseline",REVIEW_REVISION
        archived = baseline/"vat"/key
        if not all(p.is_file() for p in (baseline/(key+".glb"),archived/"vat.json",archived/"positions.png",archived/"normals.png")):
            baseline = review_baseline(key,scratch/"baseline",revision)
    return Model(key,baseline,scratch)


def card(key,baseline,current,references,workspace,out,rule,inspect_only=False,*,expansion=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    unit = UNITS[key]
    scene = bpy.context.scene
    board = blank(H,W)
    core_unit = expansion or key in core.SPEEDS
    edition = "核心兵种打磨" if core_unit else "军队底模更换"
    if expansion:
        edition = {expand.EAST_BOW:"服饰补件",expand.KNIGHT:"贴图补件"}.get(key,"核心兵种扩展")
    labels = [(36,20,49,INK,unit.name),(16,22,82,SUB,f"{unit.civ}　／　{edition}"),
              (15,729,45,SUB,key)]
    with TemporaryDirectory(dir=workspace,prefix="army-card-") as directory:
        scratch = Path(directory)
        new = Model(key,current,scratch)
        peer_key = OPPOSITE.get(key)
        if core_unit:
            old = archived_model(key,baseline,scratch,expansion)
            ref_key,ref_name,reference = key,unit.name,old
            photo_frame = inspect.framing(new,old)
        else:
            ref_key,ref_name = inspect.reference_for(key)
            reference = Model(ref_key,references,scratch)
            photo_frame = None
        pictures = [inspect.readback(identity,model,workspace/"readback",photo_frame)
                    for identity,model in ((key,new),(ref_key,reference))]
        if inspect_only:
            return
        if not core_unit:
            old = archived_model(key,baseline,scratch)
        opposite = (peer_key,Model(peer_key,references,scratch)) if peer_key else None
        if old.digest==new.digest:
            raise ValueError(f"{key}: the current GLB is still the archived baseline {old.digest[:12]}")
        if old.vat.clips.keys()!=new.vat.clips.keys():
            raise ValueError(f"{key}: changed clips: {list(old.vat.clips)} → {list(new.vat.clips)}")
        labels.append((14,729,74,SUB,f"GLB / VAT　旧 {old.digest[:10]}　→　新 {new.digest[:10]}"))
        heroes(scene,board,labels,unit,old,new,opposite)
        native_silhouettes(board,labels,old,new)
        horizontal_rule(board,625)
        mounted = "cavalry" in key or "knight" in key or key==expand.MANGUDAI
        gait_text(labels,(old,new),rule,unit,mounted)
        phases = (0,.25,.5,.75)
        walk_labels = ()
        if not mounted:
            # Compare alternate support and actual flight. Flight heights are read
            # from the displayed VAT, not inferred from the intended keyframes.
            phases = (.15,.45,.65,.95)
            feet = new.vat.indices(["Foot.L","Foot.R"])
            walk_labels = []
            for fraction in phases:
                f = local_frame(new,"walk",fraction)
                h = new.vat.points(new.vat.clips["walk"]["firstFrame"]+f)[feet,2].min()
                walk_labels.append(f"腾空 {h:.3f} 格" if h>.002 else "支撑")
        motion_rows(scene,board,labels,(old,new),"walk",(phases,[t/unit.walk_cycles for t in phases]),
                    (1,0,0),708,walk_labels)
        horizontal_rule(board,1012)
        labels.extend([(23,21,1048,INK,"攻击　attack"),(15,282,1046,SUB,"旧、新各取同一段动作的四帧。每行使用同一台固定相机。")])
        motion_rows(scene,board,labels,(old,new),"attack",(unit.old_attack,unit.new_attack),unit.attack_view,1062,unit.new_attack_labels)
        horizontal_rule(board,1372)
        labels.extend([(23,21,1415,INK,"其他动作"),(15,282,1413,SUB,"新版待机起伏、奔跑姿态和稳定倒地末帧。"),
                       (14,21,1707,SUB,"帧号均从各自动作的 VAT 首帧开始；世界单位为逻辑格。轮廓直接投影实物三角面。")])
        other_clips(scene,board,labels,new,axes(unit.view))
        raw = render(scene,scratch/"poses.png",W,H)
        a,b = (inspect.load_image(pictures[0]/f"{s}.png").astype(np.int16) for s in ("blue","red"))
        seat = (a[:,:,2]>b[:,:,2]+10)&(b[:,:,0]>a[:,:,0]+10)&(a[:,:,3]>155)&(b[:,:,3]>155)
        if not seat.any():
            raise ValueError(f"{key}: red and blue idle panels do not show the team material")
        alpha = raw[:,:,3:4]/255.
        board[:,:,:3] = np.rint(raw[:,:,:3]*alpha+board[:,:,:3]*(1-alpha))
        section,section_labels = inspect.panel(unit.name,ref_name,pictures,W,same_unit=core_unit,
                                               revision=expand.REVISION[:8] if expansion else core.CORE_REVISION[:8])
        board = np.concatenate((board[:440],section,board[440:]))
        labels = [(s,x,y+(inspect.SECTION_H if y>=440 else 0),color,t) for s,x,y,color,t in labels]
        labels.extend((s,x,y+440,color,t) for s,x,y,color,t in section_labels)
        if core_unit:
            inserts = core.supplements(key,unit,new,scratch,W,local_frame)
            if expansion:
                inserts.insert(0,expand.source_strip(key,W,core.file_facts(new)[0]))
            inserts.append(core.data_panel((new,old),pictures,W))
            for plate,notes in inserts:
                offset = len(board)
                labels.extend((s,x,y+offset,color,t) for s,x,y,color,t in notes)
                board = np.concatenate((board,plate))
        studio.write_board(board,labels,out/image_name(key))
        print(f"{key}: old/new {old.digest[:12]}/{new.digest[:12]}; "
              f"triangles {len(old.geometry)}/{len(new.geometry)}; {seat.sum()} red/blue pixels",flush=True)


def gallery(out,workspace,keys):
    links = []
    for key in keys:
        unit = UNITS[key]
        image = out/image_name(key)
        if image.exists():
            url = escape(os.path.relpath(image,workspace).replace(os.sep,"/"))
            links.append(f'<section><h2>{unit.civ}　{unit.name}</h2><a href="{url}"><img src="{url}" alt="{unit.name}新旧审片卡"></a></section>')
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-269 军队样片</title><style>*{box-sizing:border-box}body{margin:32px auto;max-width:1376px;padding:0 16px;
color:#1f2f2f;background:#f6f3ea;font:16px/1.6 "Microsoft YaHei",sans-serif}h1{font-size:36px;margin:0}
h2{font-size:24px;margin:0 0 12px}img{width:100%;height:auto;display:block}section{border-top:1px solid #adb5a8;padding-top:16px;margin:28px 0}
</style>"""
    title = "核心兵种打磨" if tuple(keys)==COHORTS["core"] else "军队换装"
    html += f"<h1>{title} · 三件样片</h1><p>旧版来自归档，新版取自注明签名的 GLB 与对应 VAT。点击审片卡查看原图。</p>"
    (workspace/"index.html").write_text(html+"".join(links)+"</html>",encoding="utf-8")


def movement_rule(key):
    if key in core.SPEEDS:
        return {"speedTilesPerSecond":core.SPEEDS[key]}
    module,name = {
        "v2_militia_west_europe":("task269_militia","SPEED"),
        "v2_militia_steppe_nomad":("task269_militia","SPEED"),
        "v2_skirmisher_steppe_nomad":("task269_skirmisher_motion","SPEED"),
        "v2_skirmisher_west_europe":("task269_skirmisher_motion","SPEED"),
        "v2_scout_cavalry_steppe_nomad":("task269_scout_motion","SCOUT_SPEED"),
        "v2_scout_cavalry_west_europe":("task269_scout_west","SPEED"),
    }[key]
    speed = getattr(import_module(module),name)
    rule = {"speedTilesPerSecond":speed}
    if "scout_cavalry" in key:
        # Desktop flank formation: 108%, rounded down in integer milli-tiles/tick.
        base_milli_per_tick = round(speed*1000/20)
        rule["defaultRegimentSpeedTilesPerSecond"] = (base_milli_per_tick*108//100)*20/1000
    return rule


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cohort",choices=COHORTS,help="Default: pilots; inferred when individual IDs are supplied.")
    p.add_argument("--only",nargs="+",choices=UNITS)
    p.add_argument("--baseline",type=Path,help="Archived desktop layout; otherwise use the TASK-269 snapshot or recover it from git.")
    p.add_argument("--current",type=Path,default=MODELS)
    p.add_argument("--packed-root",type=Path,help="Expansion input root with line/archers/mangudai/knight packed directories.")
    p.add_argument("--assemble-only",action="store_true",help="Publish the expansion's five plates using seven already rendered SHA-matched components.")
    p.add_argument("--references",type=Path,default=MODELS,help="Desktop GLB/VAT directory for the approved core references.")
    p.add_argument("--workspace",type=Path)
    p.add_argument("--inspect-only",action="store_true",help="Render the isolated 37° RGBA readbacks without replacing a card.")
    p.add_argument("--output",type=Path,default=HERE/"previews")
    p.add_argument("--motion-contract",type=Path,help="Optionally cross-check the authoring speeds against an independent motion audit JSON.")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    audit = json.loads(args.motion_contract.read_text(encoding="utf-8"))["units"] if args.motion_contract else None
    cohort = args.cohort or next((c for c,ids in COHORTS.items() if args.only and args.only[0] in ids),"pilots")
    keys = args.only or COHORTS[cohort]
    if not set(keys)<=set(COHORTS[cohort]):
        p.error("Select one cohort per invocation; the baseline and gallery are specific to that batch.")
    default_work = TMP/("rework" if cohort=="pilots" else cohort)/"plates"
    out,workspace = args.output.resolve(),(args.workspace or default_work).resolve()
    workspace.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    if cohort=="expansion":
        return expand.run(args,keys,workspace,out,card,image_name,audit)
    if args.assemble_only or args.packed_root:
        p.error("--assemble-only and --packed-root apply only to the expansion cohort.")
    for key in keys:
        rule = movement_rule(key)
        if audit and any(not np.isclose(value,audit[key][field]) for field,value in rule.items()):
            raise ValueError(f"{key}: authored gait and independently audited movement speeds disagree")
        card(key,args.baseline,args.current,args.references,workspace,out,rule,args.inspect_only)
    if not args.inspect_only:
        gallery(out,workspace,COHORTS[cohort])


if __name__=="__main__":
    main()
