"""Render the TASK-264 land units and both civs' native-scale inspection sheets."""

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
from task264_land_review_data import (
    CALIBRATION_CART, CAMERAS, CART, CLIPS, MEDIC, NAMES, NOTES, PIONEER,
    REFERENCE, SHEET_UNITS, STYLES, UNITS, asset,
)
from task264_land_review_flag import flag_geometry, check_flag
from task264_land_review_vat import LandVat, axes, mask, render

MODELS = HERE/"authoring/desktop"
W,H = 1344,1280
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


def focus(role,vat,parts,blue,scratch,board,labels):
    cart = role==CART
    pioneer = role==PIONEER
    if cart:
        last = vat.clips["walk"]["frameCount"]-1
        # The authored travel loop contains five complete bovine strides.
        samples = [("walk",round(last*f/5),f"步态 {i+1}") for i,f in enumerate((0,.25,.5,.75))]
        labels.append((21,23,475,INK,"牛步与转轮　/　同一段行进"))
        labels.append((15,616,474,SUB,"上排为牛腿，下排的青色圆环标出同一车轮顶点。"))
        direction = (1,-.22,.22)
    else:
        names = ("翻土","夯地","挥镐") if pioneer else ("取绷带","俯身敷药","摊掌示意")
        groups = ("WorkTool","Hand.R","Fore.R") if pioneer else ("Fore.L","Hand.L")
        def sample(c):
            if pioneer:
                return vat.lowest_tool(c)
            if c=="gather":
                # The hand is inside the pouch at 40%; its larger later motion lifts it back out.
                return round((vat.clips[c]["frameCount"]-1)*.40)
            return vat.peak(c,groups)
        samples = [(c,sample(c),n) for c,n in zip(("gather","build","attack"),names,strict=True)]
        labels.append((21,23,475,INK,"工具与握姿" if pioneer else "医护手势"))
        text = "取工具最低点，青圈标出握镐手。" if pioneer else "固定近景，青色圆环标出操作手位置。"
        labels.append((15,760,474,SUB,text))
        direction = CAMERAS[role] if pioneer else (1.40,-.68,.52)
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
        interest = ("Fore.R","WorkTool","Hand.R") if pioneer else ("Chest","Head","Fore.L","Hand.L","Pelvis")
        ids = vat.indices(interest)
        hand = vat.palm_vertices("R" if pioneer else "L")
        crop = window(pixels,ids,(416,229),native)
        # Keep the complete blade or extended fingertips clear of the lower edge.
        left,top,right,bottom = crop
        tips = vat.indices(["WorkTool"] if pioneer else ["Hand.L","Fingers.L","Fore.L"])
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
    role,style = UNITS[key]
    view = axes(CAMERAS[role])
    board = blank(H,W)
    board[447:448,20:-20,:3]=RULE
    subtitle = CIVS[style]+{CART:"   ·   贸易马车的牛车造型",PIONEER:"",
                            MEDIC:"   ·   医护掌旗手　／　三列共用机位、比例与地线"}[role]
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
        if role==PIONEER:
            views.append(("背架 · 待机",parts,idle,paints["蓝方"],axes((-.68,1.32,.41))))
        # Preserve the approved two-column Khanate cart card; its human scale
        # reference is the real villager on the corresponding civ sheet.
        reference = None if key==CALIBRATION_CART else asset(REFERENCE[role],style)
        if reference:
            folder,ref_meta,ref_glb,_,ref_parts = studio.ship_meshes(reference,MODELS,scratch)
            ref_pose = LandVat(folder,ref_meta,ref_glb).pose("idle",0)
            ref_label = "尺度参照" if role==CART else "步兵参照"
            views.append((ref_label+" · "+NAMES[reference],ref_parts,ref_pose,studio.seat_palettes(ref_parts)["蓝方"],view))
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
            if role==MEDIC or role==CART and reference:
                ground_y = round(264+frame[0][1]*frame[1]*studio.UNIT)
                board[ground_y:ground_y+1,x+9:x+width-17,:3] = RULE
        for j,(clip,label) in enumerate(CLIPS.items()):
            x,y = 19+(j%3)*438,773+(j//3)*229
            board[y:y+1,x:x+421,:3]=RULE
            labels.extend([(18,x+4,y+26,INK,f"{label}   {clip}"),(15,x+4,y+51,SUB,NOTES[role][j])])
            peak = vat.clips[clip]["frameCount"]-1 if role==MEDIC and clip=="death" else vat.peak(clip)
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
        focus(role,vat,parts,paints["蓝方"],scratch,board,labels)
    labels.append((14,23,1256,SUB,"帧号从各 VAT 动作起点计。每组共用一个固定机位与取景。"))
    studio.write_board(board,labels,out/image_name(key))
    print(f"Reviewed {key}: {len(faces)} tris, {int(colored.sum())} red/blue pixels",flush=True)
    return geometry


def camera_setup(geometry):
    views = [axes((.85,-1.45,.57)),axes((1,0,.01))]
    limits = {}
    for key,triangles in geometry.items():
        limits[key] = []
        for view in views:
            screen_y = triangles @ np.asarray(view[1])
            limits[key].append((float(screen_y.min()),float(screen_y.max())))
    # This unchanged ox cart set both extrema in the first review. Keep its
    # camera calibration even when rendering just one civ or revising a unit.
    low = min(lo for lo,_ in limits[CALIBRATION_CART])
    high = max(hi for _,hi in limits[CALIBRATION_CART])
    shared = 23.6/(high-low)
    return views,limits,low,shared


def native_view(triangles,view,extent,low,shared,fitted):
    lo,hi = extent
    gain = 23.6/(hi-lo) if fitted else shared
    floor = (lo if fitted else low)-.2/gain
    return mask(triangles,view,gain,floor),gain,floor


def check_medics(styles):
    keys = [asset(MEDIC,style) for style in styles]
    geometry = {key:idle_geometry(key,MODELS) for key in (CALIBRATION_CART,*keys)}
    views,limits,low,shared = camera_setup(geometry)
    for key in keys:
        parts = flag_geometry(key,MODELS)
        for fitted in (False,True):
            bitmap,gain,floor = native_view(geometry[key],views[0],limits[key][0],low,shared,fitted)
            check_flag(parts,geometry[key],views[0],gain,floor,bitmap,"fit-24" if fitted else "common",key)


def sheets(geometry,out,styles):
    for ids in ([CALIBRATION_CART],*(SHEET_UNITS[s] for s in styles)):
        for key in ids:
            if key not in geometry:
                geometry[key] = idle_geometry(key,MODELS)
    views,limits,low,shared = camera_setup(geometry)
    for style in styles:
        ids = SHEET_UNITS[style]
        board = blank(180+158*len(ids),1344)
        flag_checks = []
        labels = [(32,21,48,INK,f"{CIVS[style]}   陆上单位轮廓"),
                  (16,22,81,SUB,f"待机 VAT 首帧　·　前两列共同比例 {shared:.2f} 像素/格　·　后两列按身形投影定高 24 像素，保留原宽高比。")]
        for col,name in enumerate(("共同比例 · 斜视","共同比例 · 侧视","定高 24 px · 斜视","定高 24 px · 侧视")):
            labels.append((18,234+col*273,130,INK,name))
        for row,key in enumerate(ids):
            y=146+row*158
            board[y:y+1,20:-20,:3] = RULE
            labels.extend([(20,22,y+46,INK,NAMES[key]),(14,23,y+74,SUB,"本批单位" if key in UNITS else "现役对照"),
                           (14,23,y+101,SUB,f"待机高 {np.ptp(geometry[key][:,:,2]):.2f} 格")])
            flag_parts = flag_geometry(key,MODELS) if key==asset(MEDIC,style) else None
            for col in range(4):
                idx = col%2
                bitmap,gain,floor = native_view(geometry[key],views[idx],limits[key][idx],low,shared,col>=2)
                if flag_parts is not None and idx==0:
                    measured = check_flag(flag_parts,geometry[key],views[idx],gain,floor,bitmap,
                                          "common" if col<2 else "fit-24",key)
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


def website(out,workspace):
    entries,links = [],[]
    for style in STYLES:
        rows = [(key,NAMES[key],image_name(key)) for key,(_,civ) in UNITS.items() if civ==style]
        rows.append((style+"-24","24 px 轮廓对照",f"task264-land-{style.replace('_','-')}-24px.png"))
        cards,buttons = [],[]
        for ident,name,file in rows:
            path=out/file
            if path.exists():
                url=escape(os.path.relpath(path,workspace).replace(os.sep,"/"))
                cards.append(f'<section id="{ident}"><h3>{name}</h3><a href="{url}"><img src="{url}" alt="{CIVS[style]} · {name}"></a></section>')
                buttons.append(f'<a href="#{ident}">{name}</a>')
        if cards:
            links.append(f'<p><strong>{CIVS[style]}</strong>　'+"　".join(buttons)+'</p>')
            entries.append(f"<article><h2>{CIVS[style]}</h2>"+"".join(cards)+"</article>")
    title = "陆上单位审片"
    intro = "单卡列出红蓝待机、六个动作与专项近景；两国轮廓均直接投影待机 VAT 首帧。"
    html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TASK-264 {title}</title>""" + """<style>*{box-sizing:border-box}body{margin:32px auto;max-width:1350px;padding:0 16px;
color:#1f2f2f;background:#f6f3ea;font:16px/1.6 "Microsoft YaHei",sans-serif}h1{font-size:clamp(28px,4vw,42px);margin:0}
h2{font-size:30px;margin:32px 0 8px}h3{font-size:23px;margin:0 0 12px}p{color:#4b5853}nav a{color:#365955}img{width:100%;height:auto;display:block}
section{border-top:1px solid #adb5a8;padding-top:16px;margin:20px 0 36px}</style>"""
    html += f"<h1>{title}</h1><p>{intro}点击图片可打开原图。</p><nav>"+"".join(links)+"</nav>"
    (workspace/"index.html").write_text(html+"".join(entries)+"</html>",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only",nargs="+",choices=list(UNITS),default=list(UNITS))
    parser.add_argument("--styles",nargs="+",choices=STYLES,default=STYLES)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--no-sheets",action="store_true")
    mode.add_argument("--sheets-only",action="store_true",help="Update the two silhouettes from published idle VAT without re-rendering cards.")
    mode.add_argument("--check-flags-only",action="store_true",help="Measure only the selected civs' medical standards; write no images.")
    parser.add_argument("--output",type=Path,default=HERE/"previews")
    parser.add_argument("--workspace",type=Path,default=HERE.parents[3]/"tmp/task-264/land/review")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if args.check_flags_only:
        check_medics(args.styles)
        return
    out,workspace=args.output.resolve(),args.workspace.resolve()
    out.mkdir(parents=True,exist_ok=True)
    workspace.mkdir(parents=True,exist_ok=True)
    geometry={} if args.sheets_only else {key:card(key,out,workspace) for key in args.only}
    if not args.no_sheets:
        sheets(geometry,out,args.styles)
    website(out,workspace)


if __name__=="__main__":
    main()
