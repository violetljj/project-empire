"""Build the three persistent TASK-264 land pilot plates and their 24 px sheets."""

import argparse
from html import escape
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
from gen_portraits import resize
from task264_fleet_review import blank, CIVS, PLATE, idle_geometry
from task264_land_review_flag import flag_geometry, check_flag
from task264_land_review_vat import LandVat, axes, mask, render

MODELS = HERE/"authoring/desktop"
W,H = 1344,1280
CART = "v2_trade_cart_steppe_nomad"
PIONEER = "v2_field_pioneer_west_europe"
MEDIC = "v2_hospitaller_standard_steppe_nomad"
SWORD = "v2_shield_swordsman_west_europe"
SPEAR = "v2_spearman_west_europe"
STANDARD = "v2_standard_bearer_spearman_steppe_nomad"
VILLAGER = "v2_villager_steppe_nomad"
NAMES = {CART:"毡篷商队牛车", PIONEER:"战垒工兵", MEDIC:"赭衣掌旗医官", SWORD:"重盾剑士",
         SPEAR:"长矛兵", STANDARD:"掌旗长矛兵", VILLAGER:"村民"}
HERO = {CART:(1.25,-.63,.52), PIONEER:(-.93,-1.20,.38), MEDIC:(.85,-1.40,.41)}
CLIPS = {"idle":"待机","walk":"行进","gather":"采集","build":"建造","attack":"攻击","death":"倒地"}
NOTES = {
    CART:("负重休息，牛耳和尾巴轻动。","挽牛交替落蹄，车轮随步伐向前滚。",
          "停驻等候，牛低头嚼草。","牛抬头，挽具随身姿牵动。","受惊缩颈低头。","牛屈膝卧倒，货车停住。"),
    PIONEER:("肩扛工具，站立呼吸。","扛镐迈步，木桩随背架起伏。",
             "用镐翻土。","以镐背向下夯地。","举镐并向下挥落。","携背架与工具一同跌倒。"),
    MEDIC:("持旗站立，扫视四周。","旗随步幅轻摆，药囊贴身。",
           "左手探向药囊取绷带。","俯身向前下方敷药。","左手摊掌，示意伤者靠拢。","侧身倒下，旗杆落地。"),
}
REFS = {"west_europe":[PIONEER,SWORD,SPEAR], "steppe_nomad":[CART,MEDIC,STANDARD,VILLAGER]}
INK,SUB,RULE = studio.INK,studio.SUB,studio.RULE


def image_name(key):
    return "task264-land-"+key.removeprefix("v2_").replace("_","-")+".png"


def projection(pose,view,frame,center):
    origin,gain = frame
    return (pose[1] @ np.asarray(view).T-np.asarray(origin))[:,:2]*(gain*studio.UNIT)*[1,-1]+center


def window(projected,ids,output,source_size):
    points = np.concatenate([xy[ids] for xy in projected])
    lo,hi = points.min(axis=0),points.max(axis=0)
    dimensions = np.asarray(output)*max((hi-lo)/output)*1.12
    dimensions *= min(1.,min(np.asarray(source_size)/dimensions))
    dimensions = np.maximum(1,np.rint(dimensions).astype(int))
    start = np.clip(np.floor((hi+lo-dimensions)/2).astype(int),0,np.asarray(source_size)-dimensions)
    return tuple(start)+tuple(start+dimensions)


def thumbnail(tile,rectangle,output):
    x,y,end_x,end_y = rectangle
    return resize(tile[y:end_y,x:end_x],*output)


def flatten(raw):
    alpha = raw[:,:,3:4]/255.
    result = raw.copy()
    result[:,:,:3] = np.rint(raw[:,:,:3]*alpha+np.asarray(PLATE)*(1-alpha))
    result[:,:,3] = 255
    return result


def focus(key,vat,parts,blue,scratch,board,labels):
    cart = key==CART
    if cart:
        last = vat.clips["walk"]["frameCount"]-1
        # The authored travel loop contains five complete bovine strides.
        samples = [("walk",round(last*f/5),f"步态 {i+1}") for i,f in enumerate((0,.25,.5,.75))]
        labels.append((21,23,475,INK,"牛步与转轮　/　同一段行进"))
        labels.append((15,616,474,SUB,"上排为牛腿，下排的青色圆环标出同一车轮顶点。"))
        direction = (1,-.22,.22)
    else:
        names = ("翻土","夯地","挥镐") if key==PIONEER else ("取绷带","俯身敷药","摊掌示意")
        groups = ("WorkTool","Hand.R","Fore.R") if key==PIONEER else ("Fore.L","Hand.L")
        def sample(c):
            if key==PIONEER:
                return vat.lowest_tool(c)
            if c=="gather":
                # The hand is inside the pouch at 40%; its larger later motion lifts it back out.
                return round((vat.clips[c]["frameCount"]-1)*.40)
            return vat.peak(c,groups)
        samples = [(c,sample(c),n) for c,n in zip(("gather","build","attack"),names,strict=True)]
        labels.append((21,23,475,INK,"工具与握姿" if key==PIONEER else "医护手势"))
        text = "取工具最低点，青圈标出握镐手。" if key==PIONEER else "固定近景，青色圆环标出操作手位置。"
        labels.append((15,760,474,SUB,text))
        direction = HERO[key] if key==PIONEER else (1.40,-.68,.52)
    view = axes(direction)
    poses = [vat.pose(c,i) for c,i,_ in samples]
    native = (820,540)
    frame = studio.measured_frame(poses,view,794,514)
    center = np.asarray(native)/2
    pixels = [projection(p,view,frame,center) for p in poses]
    scene = bpy.data.scenes.new("Land motion detail")
    for j,p in enumerate(poses):
        studio.add_pose(scene,parts,p,blue,view,frame,(center[0]+j*native[0],center[1]),native[1])
    source = flatten(render(scene,scratch/"details.png",native[0]*len(poses),native[1]))
    if cart:
        # Select the wheel facing the review camera using its baked position.
        wheels = [vat.indices([n]) for n in ("WheelL","WheelR")]
        wheel = max(wheels,key=lambda ids:poses[0][1][ids,0].mean())
        rim_point = wheel[np.argmax(poses[0][1][wheel,2]+.035*poses[0][1][wheel,0])]
        legs = vat.indices([n for n in np.unique(vat.bones) if "hoof" in n.lower() or "shin" in n.lower()])
        zones = [(window(pixels,legs,(310,108),native),(310,108),518),
                 (window(pixels,wheel,(310,115),native),(310,115),635)]
    else:
        interest = ("Fore.R","WorkTool","Hand.R") if key==PIONEER else ("Chest","Head","Fore.L","Hand.L","Pelvis")
        ids = vat.indices(interest)
        hand = vat.palm_vertices("R" if key==PIONEER else "L")
        crop = window(pixels,ids,(416,229),native)
        # Keep the complete blade or extended fingertips clear of the lower edge.
        left,top,right,bottom = crop
        tips = vat.indices(["WorkTool"] if key==PIONEER else ["Hand.L","Fingers.L","Fore.L"])
        lowest = max(xy[tips,1].max() for xy in pixels)
        pad = 18*(bottom-top)/229
        shift = max(0,min(native[1]-bottom,int(np.ceil(lowest+pad-bottom))))
        crop = left,top+shift,right,bottom+shift
        zones = [(crop,(416,229),518)]
    for j,(_,f,caption) in enumerate(samples):
        x=21+j*(328 if cart else 435)
        tile = source[:,j*native[0]:(j+1)*native[0]]
        labels.append((16,x,508,INK,f"{caption}   F{f:03d}"))
        for rect,size,y in zones:
            board[y:y+size[1],x:x+size[0]] = thumbnail(tile,rect,size)
        rect,size,top = zones[-1]
        start = np.asarray(rect[:2])
        extent = np.asarray(rect[2:])-start
        if cart:
            tracked = pixels[j][rim_point]
            inner,outer = 5,7
        else:
            tracked = pixels[j][hand].mean(axis=0)
            inner,outer = 12,14
        px,py = (tracked-start)*size/extent+[x,top]
        yy,xx = np.ogrid[:H,:W]
        radius = (xx-px)**2+(yy-py)**2
        board[(radius>=inner**2)&(radius<outer**2),:3] = (57,178,171)


def card(key,out,workspace):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    view = axes(HERO[key])
    board = blank(H,W)
    board[447:448,20:-20,:3]=RULE
    subtitle = {CART:"苍穹汗国   ·   贸易马车的牛车造型",PIONEER:"圣盾王国",
                MEDIC:"苍穹汗国   ·   医护掌旗手　／　三列共用机位、比例与地线"}[key]
    labels=[(33,23,50,INK,NAMES[key]),(16,23,79,SUB,subtitle)]
    with TemporaryDirectory(prefix="land-card-",dir=workspace) as directory:
        scratch = Path(directory)
        folder,meta,glb,faces,parts = studio.ship_meshes(key,MODELS,scratch)
        vat = LandVat(folder,meta,glb)
        if set(vat.clips)!=set(CLIPS):
            raise ValueError(f"{key}: expected the six VAT clips, got {list(vat.clips)}")
        idle = vat.pose("idle",0)
        geometry = idle[1][faces]
        paints = studio.seat_palettes(parts)
        info = f"{len(faces):,} 三角面   ·   {meta['fps']} 帧/秒   ·   待机高 {np.ptp(idle[1][:,2]):.2f} 格"
        labels.append((16,792,47,SUB,info))
        views = [("蓝方 · 待机",parts,idle,paints["蓝方"],view),
                 ("红方 · 待机",parts,idle,paints["红方"],view)]
        if key==PIONEER:
            views.append(("背架 · 待机",parts,idle,paints["蓝方"],axes((-.68,1.32,.41))))
        reference = {PIONEER:SWORD,MEDIC:STANDARD}.get(key)
        if reference:
            folder,ref_meta,ref_glb,_,ref_parts = studio.ship_meshes(reference,MODELS,scratch)
            ref_pose = LandVat(folder,ref_meta,ref_glb).pose("idle",0)
            views.append(("步兵参照 · "+NAMES[reference],ref_parts,ref_pose,studio.seat_palettes(ref_parts)["蓝方"],view))
        columns = len(views)
        width = (W-32)//columns
        frame = studio.measured_frame([idle,ref_pose] if reference else [idle],view,width-41,288)
        for j,(caption,models,pose,paint,facing) in enumerate(views):
            x=16+j*width
            board[98:423,x:x+width-8,:3] = PLATE
            # Front views share their world origin (and thus the ground plane), zoom and camera.
            fit = frame if facing is view else (studio.measured_frame([pose],facing,width-41,288)[0],frame[1])
            studio.add_pose(scene,models,pose,paint,facing,fit,(x+(width-8)/2,264),H)
            labels.append((17,x+10,125,INK,caption))
            if key==MEDIC:
                ground_y = round(264+frame[0][1]*frame[1]*studio.UNIT)
                board[ground_y:ground_y+1,x+9:x+width-17,:3] = RULE
        for j,(clip,label) in enumerate(CLIPS.items()):
            x,y = 19+(j%3)*438,773+(j//3)*229
            board[y:y+1,x:x+421,:3]=RULE
            labels.extend([(18,x+4,y+26,INK,f"{label}   {clip}"),(15,x+4,y+51,SUB,NOTES[key][j])])
            peak = vat.clips[clip]["frameCount"]-1 if key==MEDIC and clip=="death" else vat.peak(clip)
            poses = [vat.pose(clip,i) for i in (0,peak)]
            motion = studio.measured_frame(poses,view,194,129)
            for k,p in enumerate(poses):
                center = (x+108+204*k,y+125)
                studio.add_pose(scene,parts,p,paints["蓝方"],view,motion,center,H)
                labels.append((13,x+71+204*k,y+204,SUB,f"F{p[0]:03d}"))
        image = render(scene,scratch/"card.png",W,H)
        a=image[130:422,16:16+width-8].astype(np.int16)
        b=image[130:422,16+width:16+2*width-8].astype(np.int16)
        colored=(a[:,:,2]>b[:,:,2]+10)&(b[:,:,0]>a[:,:,0]+10)&(a[:,:,3]>155)&(b[:,:,3]>155)
        if np.count_nonzero(colored)<8:
            raise ValueError(f"{key}: blue and red are indistinguishable in the idle panels")
        alpha = image[:,:,3:4]/255.
        board[:,:,:3] = np.rint(board[:,:,:3]*(1-alpha)+image[:,:,:3]*alpha)
        focus(key,vat,parts,paints["蓝方"],scratch,board,labels)
    labels.append((14,23,1256,SUB,"帧号从各 VAT 动作起点计。每组共用一个固定机位与取景。"))
    studio.write_board(board,labels,out/image_name(key))
    print(f"Reviewed {key}: {len(faces)} tris, {int(colored.sum())} red/blue pixels",flush=True)
    return geometry


def sheets(geometry,out,styles):
    for ids in ([CART],*(REFS[s] for s in styles)):
        for key in ids:
            if key not in geometry:
                geometry[key] = idle_geometry(key,MODELS)
    views = [axes((.85,-1.45,.57)),axes((1,0,.01))]
    limits = {}
    for key,triangles in geometry.items():
        limits[key] = []
        for view in views:
            screen_y = triangles @ np.asarray(view[1])
            limits[key].append((float(screen_y.min()),float(screen_y.max())))
    # This unchanged ox cart set both extrema in the first review. Keep its
    # camera calibration even when rendering just one civ or revising a unit.
    low = min(lo for lo,_ in limits[CART])
    high = max(hi for _,hi in limits[CART])
    shared = 23.6/(high-low)
    for style in styles:
        ids = REFS[style]
        board = blank(180+158*len(ids),1344)
        flag_checks = []
        labels = [(32,21,48,INK,f"{CIVS[style]}   陆上单位轮廓"),
                  (16,22,81,SUB,f"待机 VAT 首帧　·　前两列共同比例 {shared:.2f} 像素/格　·　后两列按身形投影定高 24 像素，保留原宽高比。")]
        for col,name in enumerate(("共同比例 · 斜视","共同比例 · 侧视","定高 24 px · 斜视","定高 24 px · 侧视")):
            labels.append((18,234+col*273,130,INK,name))
        for row,key in enumerate(ids):
            y=146+row*158
            board[y:y+1,20:-20,:3] = RULE
            labels.extend([(20,22,y+46,INK,NAMES[key]),(14,23,y+74,SUB,"本轮样片" if key in HERO else "现役对照"),
                           (14,23,y+101,SUB,f"待机高 {np.ptp(geometry[key][:,:,2]):.2f} 格")])
            flag_parts = flag_geometry(key,MODELS) if key==MEDIC else None
            for col in range(4):
                idx = col%2
                lo,hi = limits[key][idx]
                gain = shared if col<2 else 23.6/(hi-lo)
                floor = low-.2/gain if col<2 else lo-.2/gain
                bitmap = mask(geometry[key],views[idx],gain,floor)
                if flag_parts is not None and idx==0:
                    measured = check_flag(flag_parts,geometry[key],views[idx],gain,floor,bitmap,
                                          "common" if col<2 else "fit-24")
                    flag_checks.append(measured["8"]["reachesPoleBase"] and measured["8"]["reachesBearer"])
                rgb = np.where(bitmap[:,:,None],INK,studio.PAPER).astype(np.uint8)
                x=234+col*273
                scale = min(4,253//rgb.shape[1])
                enlarged = rgb.repeat(scale,axis=0).repeat(scale,axis=1)
                bottom = y+103
                board[bottom-enlarged.shape[0]:bottom,x:x+enlarged.shape[1],:3] = enlarged
                board[y+113:y+137,x:x+rgb.shape[1],:3] = rgb
        labels.append((14,22,board.shape[0]-12,SUB,"每格上方为整数倍就近放大，下方为原尺寸。侧视共用水平镜头。"))
        if flag_checks:
            shared_result,fitted_result = ["连通" if value else "未连通" for value in flag_checks]
            labels.append((14,525,board.shape[0]-12,SUB,
                           f"斜视：旗面至杖端与持旗人（8 邻域）　共同比例：{shared_result}　定高 24 px：{fitted_result}"))
        studio.write_board(board,labels,out/f"task264-land-{style.replace('_','-')}-24px.png")


def website(out,workspace,keys,styles,medic_rework):
    rows=[]
    for key in keys:
        name=NAMES[key]
        file=image_name(key)
        rows.append((name,file))
    rows.extend((CIVS[style]+" · 24 px 轮廓",f"task264-land-{style.replace('_','-')}-24px.png") for style in styles)
    entries=[]
    for name,file in rows:
        path=out/file
        if path.exists():
            url=escape(os.path.relpath(path,workspace).replace(os.sep,"/"))
            entries.append(f'<section><h2>{name}</h2><a href="{url}"><img src="{url}" alt="{name}审片图"></a></section>')
    title = "赭衣掌旗医官复审" if medic_rework else "陆上单位首审"
    intro = ("蓝红待机与现役掌旗长矛兵共用尺度、机位和地线。轮廓来自真实待机 VAT 首帧。" if medic_rework else
             "第二批六件中的三件样片。每张单卡包含红蓝待机、六个动作与专项近景。")
    html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-264 {title}</title>""" + """<style>*{box-sizing:border-box}body{margin:32px auto;max-width:1350px;padding:0 16px;
color:#1f2f2f;background:#f6f3ea;font:16px/1.6 "Microsoft YaHei",sans-serif}h1{font-size:clamp(28px,4vw,42px);margin:0}
h2{font-size:24px;margin:0 0 12px}p{color:#4b5853}img{width:100%;height:auto;display:block}section{border-top:1px solid #adb5a8;padding-top:16px;margin:32px 0}</style>"""
    html += f"<h1>{title}</h1><p>{intro}点击图片可打开原图。</p>"
    (workspace/"index.html").write_text(html+"".join(entries)+"</html>",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only",nargs="+",choices=list(HERO),default=list(HERO))
    parser.add_argument("--styles",nargs="+",choices=list(REFS),default=list(REFS))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--no-sheets",action="store_true")
    mode.add_argument("--sheets-only",action="store_true",help="Update the two silhouettes from published idle VAT without re-rendering cards.")
    parser.add_argument("--output",type=Path,default=HERE/"previews")
    parser.add_argument("--workspace",type=Path,default=HERE.parents[3]/"tmp/task-264/land/review")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out,workspace=args.output.resolve(),args.workspace.resolve()
    out.mkdir(parents=True,exist_ok=True)
    workspace.mkdir(parents=True,exist_ok=True)
    geometry={} if args.sheets_only else {key:card(key,out,workspace) for key in args.only}
    if not args.no_sheets:
        sheets(geometry,out,args.styles)
    medic_rework = args.only==[MEDIC] and args.styles==["steppe_nomad"]
    website(out,workspace,[MEDIC] if medic_rework else HERO,args.styles,medic_rework)


if __name__=="__main__":
    main()
