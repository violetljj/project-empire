"""Render ticketed VATs for one TASK-269 batch; publish relative, offline review sheets.

Under the task-269 job lock: blender -b -t 2 -P task269_review_queue.py -- --batch 3
Use --only ID to stage individual signed sheets; --assemble-only publishes a finished batch.
To rebuild after scratch cleanup, point --current at authoring/desktop; the published HTML
retains the signed movement and source facts and the old GLB/VAT can be recovered from git.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))

import bpy
import numpy as np

import task264_review as studio
from task264_fleet_review import blank, PLATE
from task264_land_review_vat import axes, render
import task269_review as cards
import task269_review_core as facts
import task269_review_inspect as photo
from task269_review_queue_index import assemble, read_metrics
from task269_queue import BASELINE, BATCHES
from task269_sources import review_baseline

NAMES = {
    "villager":"村民","field_pioneer":"战垒工兵","hospitaller_standard":"掌旗医官",
    "halberdier":"戟兵","pavise_warden":"大盾守卫","petard":"爆破兵",
    "heavy_crossbowman":"重弩手","hand_cannoneer":"手铳兵","royal_longbowman":"皇家长弓手",
    "monk":"僧侣","king":"国王","hussar_raider":"轻骑兵","knight":"骑士",
    "templar_paladin":"圣殿骑士","carbine_dragoon":"骑铳兵","cavalry_archer":"骑射手",
    "nomad_horse_archer":"游骑弓手","camel_rider":"驼骑",
    "standard_bearer_archer":"弓兵旗手","standard_bearer_spearman":"长矛旗手",
    "standard_bearer_heavy_cavalry":"重骑旗手","standard_bearer_light_cavalry":"轻骑旗手",
}
CLIP_NAMES = {"idle":"待机","run":"疾行","gather":"采集","build":"建造",
              "attack":"攻击","death":"倒地","brace":"架矛","charge":"冲锋","recoil":"后仰"}
ARCHERS = {"royal_longbowman","heavy_crossbowman","nomad_horse_archer","cavalry_archer","standard_bearer_archer"}
# VAT-local samples from the fitted weapon actions; both crossbow variants share timing.
WEAPON_FRAMES = {"heavy_crossbowman":((3,12,19,24),("预备","瞄准","击发","回收")),
                 "hand_cannoneer":((3,12,20,27),("预备","举铳","后坐","回收")),
                 "royal_longbowman":((4,16,20,30),("搭箭","满弓","撒放","收箭")),
                 "standard_bearer_archer":((4,16,20,30),("搭箭","满弓","撒放","收箭")),
                 "carbine_dragoon":((8,15,18,34),("举枪","瞄准","后坐","复位"))}
MOUNTED_BOWS=("cavalry_archer","nomad_horse_archer")
for _role in MOUNTED_BOWS:
    WEAPON_FRAMES[_role]=((6,16,20,33),("搭箭","满弓","撒放","回收"))
WEAPON_SOURCE = {"heavy_crossbowman":"程序建模重弩；独立木、金属与皮革 PBR 贴图。人物与军服沿用本国底模。",
                 "hand_cannoneer":"程序建模手铳；铁、黄铜、木与皮革 PBR 贴图。人物与军服沿用本国底模。",
                 "carbine_dragoon":"人体、马体和骑装来自底模；双手配合程序建模的 PBR 短铳。",
                 "royal_longbowman":"人体、军服取自本国底模；复合弓源改造的长弓，实际弓臂、弦与搭箭随动作变形。"}
W = cards.W


def identity(key):
    east = key.endswith("_steppe_nomad")
    role = key.removeprefix("v2_").removesuffix("_steppe_nomad" if east else "_west_europe")
    return role,NAMES[role],("苍穹" if east else "圣盾")


def seat_counts(path):
    result = {}
    for field,suffix in (("inspect37",""),("native24","-24")):
        a,b = (photo.load_image(path/(s+suffix+".png")).astype(np.int16) for s in ("blue","red"))
        shared = (a[:,:,3]>=192)&(b[:,:,3]>=192)
        colored = shared&(a[:,:,2]-b[:,:,2]>=10)&(b[:,:,0]-a[:,:,0]>=10)
        result[field] = [int(colored.sum()),int(shared.sum())]
    return result


def direction(role,mounted):
    if role in ARCHERS or role in ("carbine_dragoon","hand_cannoneer"):
        return (-1,-.65,.45)
    if "spear" in role or role in ("halberdier","knight","templar_paladin"):
        return (1,-.28,.32)
    return (-.8,-1.5,.45) if not mounted else (-1,-.46,.38)


def detail_view(role,mounted):
    if role=="hand_cannoneer":
        return (0,-1,-.25)
    return direction(role,mounted)


def weapon_detail(new,role,mounted,scratch):
    frames,titles=WEAPON_FRAMES[role]
    details={
        "heavy_crossbowman":("弩机与弓臂","固定取景：查看弩臂、弦与箭槽的动作。"),
        "hand_cannoneer":("枪托与双手","固定低角度看双手与木托；枪身侧向轮廓见上方攻击横排。"),
        "carbine_dragoon":("短铳与双手","同机位观察骑姿下的举枪、瞄准、后坐与复位。"),
        "royal_longbowman":("弓弦与搭箭","弦深取自两弓梢连线到实际弦中点的距离。"),
        "standard_bearer_archer":("背旗与射击","沿用本体弓弦与搭箭，旗架不占持弓和拉弦的双手。"),
    }
    feature,caption=("骑姿弓弦与搭箭","保持同一机位，比较实物弦深和左右手。") if role in MOUNTED_BOWS else details[role]
    bow=role in ("royal_longbowman","standard_bearer_archer",*MOUNTED_BOWS)
    groups=() if bow else ("CarbineProp","DisplayStock","Prod.L","Prod.R","Cord.L","Cord.R","DisplayBolt","Hand.R","Hand.L")
    return facts.detail_row(new,"attack",frames,titles,detail_view(role,mounted),scratch,W,
                      feature+"　／　attack",caption,bow=bow,focus_groups=groups)


def special_frames(model,clip):
    end = model.vat.clips[clip]["frameCount"]-1
    return (0,end if clip=="death" else model.vat.peak(clip))


def camel_hoof_phases(model):
    clip=model.vat.clips["walk"]
    feet=[]
    for bone in ("ForeLHoof","HindLHoof","ForeRHoof","HindRHoof"):
        ids=model.vat.indices([bone])
        series=[model.vat.points(clip["firstFrame"]+f)[ids,2].min() for f in range(clip["frameCount"]-1)]
        feet.append(f"F{np.argmax(series):03d}")
    return "实测蹄底抬高峰：左前／左后 "+"、".join(feet[:2])+"；右前／右后 "+"、".join(feet[2:])


def additional_poses(scene,board,labels,model,role,view,top,height):
    names = [c for c in model.vat.clips if c not in ("walk","attack")]
    for i,clip in enumerate(names):
        y=top+(i//3)*184
        x=20+(i%3)*436
        board[y:y+178,x:x+427,:3] = PLATE
        poses = [model.vat.pose(clip,f) for f in special_frames(model,clip)]
        frame = studio.measured_frame(poses,view,190,118)
        zh = CLIP_NAMES[clip]
        if role=="king" and clip=="run":
            zh="慢步（兼容槽）"
        if role=="hospitaller_standard":
            zh = {"gather":"取药","build":"敷药"}.get(clip,zh)
        labels.append((16,x+10,y+23,studio.INK,f"{zh}　{clip}"))
        for j,pose in enumerate(poses):
            cx = x+110+j*207
            studio.add_pose(scene,model.parts,pose,model.paint["蓝方"],view,frame,(cx,y+94),height)
            labels.append((13,cx-21,y+166,studio.SUB,f"F{pose[0]:03d}"))


def render_card(key,batch,models,base,work,metric,inspect_only):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    role,name,civ = identity(key)
    mounted = batch in (7,8) or (batch==9 and "cavalry" in role)
    hero = (-1.17,-.76,.53) if mounted else (.90,-1.60,.52)
    unit = SimpleNamespace(name=name,view=hero,walk_cycles=1)
    with TemporaryDirectory(dir=work,prefix="frames-") as temp:
        scratch = Path(temp)
        new,old = (cards.Model(key,folder,scratch) for folder in (models,base))
        if new.digest==old.digest:
            raise ValueError(f"{key}: selected new source is the archived baseline")
        if not inspect_only and new.digest!=metric["sha256"]:
            raise ValueError(f"{key}: packed input changed after loading its movement measurement")
        before,after=set(old.vat.clips),set(new.vat.clips)
        allowed_extra={"charge","recoil"} if role in ("templar_paladin","knight","standard_bearer_heavy_cavalry") else set()
        if not before<=after or not (after-before)<=allowed_extra or (allowed_extra and not allowed_extra<=after):
            raise ValueError(f"{key}: unsupported change in VAT slots: {sorted(before)} → {sorted(after)}")
        frame = photo.framing(new,old)
        photos = [photo.readback(key,m,work/"readback",frame) for m in (new,old)]
        measured = [seat_counts(p) for p in photos]
        if inspect_only:
            print(key,new.digest,measured,flush=True)
            return
        clips = new.vat.clips
        rows = (len(clips)-2+2)//3
        height = 1520+rows*184
        board = blank(height,W)
        labels=[(36,20,51,studio.INK,name),(17,22,82,studio.SUB,f"{civ}　／　第 {batch} 批"),
                (15,740,44,studio.SUB,key),(14,740,74,studio.SUB,f"GLB / VAT　旧 {old.digest[:12]}　→　新 {new.digest[:12]}")]
        # The shared helpers originally used a fixed-height viewport; place their geometry
        # at the same top-origin pixels even when this unit contains extra actions.
        cards.heroes(scene,board,labels,unit,old,new,canvas_height=height)
        cards.native_silhouettes(board,labels,old,new)
        cards.horizontal_rule(board,625)
        cards.gait_text(labels,(old,new),{"speedTilesPerSecond":metric["speed"]},unit,mounted)
        phases = (0,.25,.5,.75) if mounted or role=="king" else (.15,.45,.65,.95)
        cards.motion_rows(scene,board,labels,(old,new),"walk",(phases,phases),(1,-.04,.04),708,
                          canvas_height=height)
        cards.horizontal_rule(board,1012)
        attack_title = "治疗示意" if role=="hospitaller_standard" else "攻击"
        labels.extend([(23,21,1048,studio.INK,attack_title+"　attack"),(15,320,1046,studio.SUB,
                       "固定机位、共同比例；从起势到动作结束各取四个真实 VAT 采样。")])
        fractions = []
        for model in (old,new):
            n = model.vat.clips["attack"]["frameCount"]-1
            peak = model.vat.peak("attack")/n
            fractions.append((0,.5*peak,peak,1))
        attack_labels=()
        if role in WEAPON_FRAMES:
            frames,attack_labels=WEAPON_FRAMES[role]
            duration=clips["attack"]["durationSeconds"]
            fractions[1]=[f/(new.meta["fps"]*duration) for f in frames]
        cards.motion_rows(scene,board,labels,(old,new),"attack",fractions,direction(role,mounted),1062,
                          attack_labels,canvas_height=height)
        cards.horizontal_rule(board,1372)
        labels.extend([(23,21,1414,studio.INK,"其余动作"),(15,247,1412,studio.SUB,
                "新版各动作首帧与最大位移帧；倒地取稳定末帧。帧号从各自动作首帧起算。")])
        additional_poses(scene,board,labels,new,role,axes(hero),1430,height)
        end = 1430+rows*184+23
        slide = metric.get("slide")
        slide_text = f"实测支撑滑移　{slide:.4f} 格" if isinstance(slide,(int,float)) else "步相按实际 VAT 抽取"
        if role=="camel_rider":
            slide_text+="　　"+camel_hoof_phases(new)
        labels.append((14,22,end,studio.SUB,slide_text))
        source=metric["source"] if isinstance(metric["source"],str) else json.dumps(metric["source"],ensure_ascii=False)
        # Preserve the full provenance in the index even when the footer needs a short caption.
        caption=WEAPON_SOURCE.get(role,source if len(source)<=99 else source[:96]+"…")
        if batch==3:
            caption="沿用本国已审人体、工作服与手持装备；本件步态重新拟合到脚底，采集、建造和支援动作沿用。"
        labels.append((14,22,end+25,studio.SUB,"模型／装备来源："+caption))
        raw = render(scene,scratch/"poses.png",W,height)
        a=raw[:,:,3:4]/255.
        board[:,:,:3]=np.rint(a*raw[:,:,:3]+(1-a)*board[:,:,:3])
        section,copy=photo.panel(name,name,photos,W,same_unit=True,revision=BASELINE[:8])
        board=np.concatenate((board[:440],section,board[440:]))
        labels=[(s,x,y+(len(section) if y>=440 else 0),col,t) for s,x,y,col,t in labels]
        labels.extend((s,x,y+440,col,t) for s,x,y,col,t in copy)
        if role in WEAPON_FRAMES:
            detail,copy=weapon_detail(new,role,mounted,scratch)
            labels.extend((s,x,y+len(board),col,t) for s,x,y,col,t in copy)
            board=np.concatenate((board,detail))
        data,copy=facts.data_panel((new,old),photos,W)
        labels.extend((s,x,y+len(board),col,t) for s,x,y,col,t in copy)
        board=np.concatenate((board,data))
        target=work/"components"/key/new.digest
        target.mkdir(parents=True,exist_ok=True)
        path=target/"card.png"
        studio.write_board(board,labels,path)
        stamp={"id":key,"role":role,"label":civ+name,"sourceSha256":new.digest,"oldSha256":old.digest,
               "baselineRevision":BASELINE,"height":len(board),"newColor":measured[0],"oldColor":measured[1],
               "triangles":len(new.geometry),"oldBytes":len(old.glb.raw),"newBytes":len(new.glb.raw),
               "walkSeconds":clips["walk"]["durationSeconds"],"motion":{f:metric[f] for f in ("speed","slide","source")},
               "cardSha256":hashlib.sha256(path.read_bytes()).hexdigest()}
        if "variant" in metric:
            stamp["variant"]=metric["variant"]
        (target/"stamp.json").write_text(json.dumps(stamp,ensure_ascii=False,indent=2),encoding="utf-8")
        print(key,new.digest,measured,path,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch",type=int,choices=BATCHES,required=True)
    p.add_argument("--only",nargs="+");p.add_argument("--current",type=Path)
    p.add_argument("--metrics",type=Path);p.add_argument("--baseline",type=Path)
    p.add_argument("--inspect-only",action="store_true");p.add_argument("--assemble-only",action="store_true")
    p.add_argument("--output",type=Path,default=HERE/"previews")
    p.add_argument("--work",type=Path,help="Location for source-signed component cards and readbacks")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    batch=args.batch
    ids=BATCHES[batch]
    keys=args.only or ids
    if not set(keys)<=set(ids):
        p.error("--only must select IDs from this batch")
    root=cards.TMP/f"batch{batch}"
    work=(args.work or root/"plates").resolve()
    work.mkdir(parents=True,exist_ok=True)
    out=args.output.resolve()
    current=args.current or (root/"packed" if (root/"packed").is_dir() else cards.MODELS)
    index=out/f"task269-batch{batch}-index.html"
    selected=read_metrics(args.metrics or root/"metrics.json",index,ids if args.assemble_only else keys,current) if not args.inspect_only else {}
    if not args.assemble_only:
        for key in keys:
            base=args.baseline or work/"baseline"
            if not args.baseline and not (base/"vat"/key/"vat.json").is_file():
                review_baseline(key,base,BASELINE)
            render_card(key,batch,current,base,work,selected.get(key),args.inspect_only)
    if args.assemble_only or (not args.only and not args.inspect_only):
        def stack(paths,target):
            studio.write_board(np.concatenate([photo.load_image(p) for p in paths]),[],target)
        assemble(batch,ids,current,work,out,index,selected,stack)


if __name__=="__main__":
    main()
