"""TASK-285 map proof. Blender photographs real authoring GLBs and decoded VAT; Python publishes the plate.

blender -b -P task285_map_review.py
python -B task285_map_review.py --publish
"""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=HERE/"previews"
WORK=ROOT/"tmp/task-285/map/review"
TERRAIN=HERE/"authoring/terrain-props"
MODELS=(
    ("sacred_site","圣地","地面石环与四枚向心指南标围住祭坛。"),
    ("relic","圣物","镂空金工、切面红宝石与铸铜提环的可携式圣物匣。"),
    ("shore_fish","近岸鱼群","八尾细长银鱼疏密相间，分批翻身露背。"),
    ("deep_fish","深水鱼群","六尾蓝背鱼错身转向，背鳍与水纹交替露出水面。"),
    ("desert_lion","沙漠狮","分层鬃毛、尾簇和猫科四足；保留行走、扑击和倒地。"),
    ("layered_cliff_straight_v2","金盆岩壁 · 崩隙","中段坍裂并露出上挑石檐，脚下有落石。"),
    ("layered_cliff_straight_v3","金盆岩壁 · 岩肋","较厚的中部岩肋与倾斜石台，不另接纹理假接缝。"),
)
ANIMALS={"shore_fish","deep_fish","desert_lion"}
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]


def source(key):
    folder=TERRAIN if key.startswith("layered_cliff") else HERE/"authoring/desktop"
    return folder/("v2_"+key+".glb")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def positions_at(atlas,clip,offset,meta):
    import numpy as np
    from codec import frame_from_atlas,decode_positions
    lo=np.asarray(meta["bounds"]["min"])
    span=np.asarray(meta["bounds"]["max"])-lo
    return decode_positions(frame_from_atlas(atlas,clip["firstFrame"]+offset,meta["vertices"]),lo,span)


def baked_shapes(path,folder):
    import bpy
    import numpy as np
    from mathutils import Matrix
    from codec import read_png,frame_from_atlas,decode_normals
    from glb_source import annotate_glb,BlenderSource,gltf_to_blender
    import task271_review_studio as studio
    vat=path.parent/"vat"/path.stem
    meta=json.loads((vat/"vat.json").read_text(encoding="utf8"))
    marked=folder/("bound-"+path.name)
    count,_,_,model_hash=annotate_glb(path,marked)
    if count!=meta["vertices"] or model_hash!=meta["sourceSha256"]:
        raise ValueError("Stale VAT: "+path.name)
    subject=BlenderSource(marked,count,meta["fps"])
    marked.unlink()
    layouts=(meta["atlas"]["vertexLanes"],meta["frames"],meta["atlas"]["width"])
    atlas=read_png(vat/"positions.png").reshape(*layouts,3)
    normals=read_png(vat/"normals.png").reshape(*layouts,2)
    idle=next(c for c in meta["clips"] if c["name"]=="idle")
    rest=positions_at(atlas,idle,0,meta)
    excursions=[np.linalg.norm(positions_at(atlas,idle,i,meta)-rest,axis=1)
                for i in range(idle["frameCount"])]
    peak=int(np.argmax([np.max(d) for d in excursions]))
    variation=float(np.max(excursions))
    if variation<=.001:
        raise ValueError(path.stem+": idle is static")
    poses=[]
    deps=bpy.context.evaluated_depsgraph_get()
    for i in [0,peak,(peak+idle["frameCount"]//3)%idle["frameCount"]]:
        points=gltf_to_blender(positions_at(atlas,idle,i,meta))
        directions=gltf_to_blender(decode_normals(frame_from_atlas(normals,idle["firstFrame"]+i,count)))
        pieces=[]
        for part in subject.parts:
            mesh=bpy.data.meshes.new_from_object(part.object.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
            mesh.vertices.foreach_set("co",np.asarray(points[part.ids],dtype=np.float32).ravel())
            mesh.update()
            mesh.normals_split_custom_set_from_vertices(directions[part.ids])
            pieces.append((mesh,Matrix.Identity(4)))
        poses.append(studio.Shape(pieces,points))
    return poses,dict(clips=[c["name"] for c in meta["clips"]],fps=meta["fps"],
                      idleFrames=idle["frameCount"],idleSeconds=idle["durationSeconds"],
                      idlePeakMm=round(1000*variation,2),idleEndGapMm=round(1000*float(max(excursions[-1])),2),
                      nativeWaterline=.41 if path.stem.endswith("shore_fish") else .71 if path.stem.endswith("deep_fish") else None,
                      idleHeight=[round(float(rest[:,1].min()),4),round(float(rest[:,1].max()),4)])


def shot(shape,seat,path,frame,size):
    import bpy
    import task271_review_studio as studio
    scene=bpy.data.scenes.new(path.stem)
    studio.attach(scene,shape,seat)
    studio.shoot(scene,path,frame,size,size,studio.GAME_DIRECTION)
    bpy.data.scenes.remove(scene)


def cliff_proof():
    import bpy
    import numpy as np
    from mathutils import Matrix
    import task271_review_studio as studio
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.data.scenes.new("Three one-tile units on common seam planes")
    corner_sets={}
    all_points=[]
    for offset,key in enumerate(("layered_cliff_straight_v2","layered_cliff_straight","layered_cliff_straight_v3")):
        shape=studio.static(source(key))
        x=shape.points[:,0]
        left=shape.points[np.isclose(x,-.5,atol=1e-6),1:]
        right=shape.points[np.isclose(x,.5,atol=1e-6),1:]
        as_set=lambda arr:{tuple(row) for row in np.round(arr,5)}
        corner_sets[key]=(as_set(left),as_set(right))
        translation=Matrix.Translation((offset-1,0,0))
        studio.attach(scene,shape,"blue",translation)
        all_points.append(shape.points+np.array([offset-1,0,0]))
    reference=corner_sets["layered_cliff_straight"]
    if not all(pair==reference for pair in corner_sets.values()):
        raise ValueError("One-tile cliff end profiles no longer agree")
    frame=studio.view_frame(all_points,studio.GAME_DIRECTION,660,310,.85)
    studio.shoot(scene,WORK/"cliff-joint.png",frame,660,310)
    return len(reference[0])


def photograph():
    import bpy
    import numpy as np
    import task271_review_studio as studio
    from finish import verify_glb
    WORK.mkdir(parents=True,exist_ok=True)
    rows=[]
    for key,name,note in MODELS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path=source(key)
        folder=WORK/key
        folder.mkdir(exist_ok=True)
        if key in ANIMALS:
            poses,animation=baked_shapes(path,folder)
        else:
            poses,animation=[studio.static(path)],{}
        frame=studio.view_frame([pose.points for pose in poses],studio.GAME_DIRECTION,1,1,.83)
        for seat in ("blue","red"):
            for size in (180,24):
                shot(poses[0],seat,folder/f"{seat}-{size}.png",frame,size)
        if key in ANIMALS:
            for i in (1,2):
                shot(poses[i],"blue",folder/f"idle-{i}.png",frame,180)
        blue=studio.load_image(folder/"blue-180.png").astype(np.int16)
        red=studio.load_image(folder/"red-180.png").astype(np.int16)
        solid=(blue[:,:,3]>=192)&(red[:,:,3]>=192)
        dye=(red[:,:,0]-blue[:,:,0]>=10)&(blue[:,:,2]-red[:,:,2]>=10)&solid
        if not np.any(solid) or np.any(dye):
            raise ValueError(key+": empty or team-dyed neutral asset")
        maximum=3000 if key.startswith("layered_cliff") else 4500
        _,stats=verify_glb(path,maximum)
        rows.append(dict(id=path.stem,key=key,name=name,description=note,sha256=digest(path),
                         triangles=stats["triangles"],budget=maximum,teamPixels=[int(dye.sum()),int(solid.sum())],
                         animation=animation))
        print("PHOTO",key,stats["triangles"],rows[-1]["teamPixels"],flush=True)
    seam=cliff_proof()
    (WORK/"rows.json").write_text(json.dumps(dict(items=rows,profileVerticesPerEnd=seam),
                                            ensure_ascii=False,indent=2),encoding="utf8")


def publish():
    from PIL import Image, ImageDraw
    from task271_review_pages import txt
    data=json.loads((WORK/"rows.json").read_text(encoding="utf8"))
    rows=data["items"]
    paper="#f7f4e9"
    board=Image.new("RGB",(812,82+168*len(rows)),paper)
    draw=ImageDraw.Draw(board)
    for label,x in (("地图实体",17),("蓝方",200),("红方",369),("原生 24 px",535),("24 px × 3",668)):
        txt(draw,x,16,label,19,bold=True)
    html=[]
    def paste(target,path,position,size=None):
        with Image.open(path) as img:
            out=img.convert("RGBA")
            if size:
                out=out.resize(size,Image.Resampling.NEAREST)
            target.paste(out,position,out.getchannel("A"))
    for i,row in enumerate(rows):
        key=row["key"]; folder=WORK/key
        if digest(source(key))!=row["sha256"]:
            raise ValueError("Rephotograph "+key)
        y=59+i*168
        draw.line((15,y,798,y),fill="#d8d3c8")
        txt(draw,17,y+51,row["name"],18,bold=True)
        txt(draw,17,y+83,f'{row["triangles"]:,} 三角',16)
        for j,seat in enumerate(("blue","red")):
            paste(board,folder/f"{seat}-180.png",(171+j*170,y+2),(163,163))
            paste(board,folder/f"{seat}-24.png",(542+j*35,y+63))
        paste(board,folder/"blue-24.png",(673,y+48),(72,72))
        motion=row["animation"]
        details=(f'{motion["fps"]} fps · idle {motion["idleFrames"]} 帧；相对首帧最大位移 '
                 f'{motion["idlePeakMm"]:.2f} mm。动作：{", ".join(motion["clips"])}。') if motion else "静态。"
        html.append(f'<tr><th>{escape(row["name"])}<br><code>{row["id"]}</code></th><td>{row["description"]} {details}</td>'
                    f'<td>{row["triangles"]:,} / {row["budget"]:,}</td><td>{row["teamPixels"][0]} / {row["teamPixels"][1]:,}</td></tr>')
    board.save(OUT/"task285-map-portraits.webp",lossless=True)
    strip=Image.new("RGB",(666,457),paper); d=ImageDraw.Draw(strip)
    for i,key in enumerate(("shore_fish","deep_fish","desert_lion")):
        row=next(r for r in rows if r["key"]==key)
        txt(d,12,62+150*i,row["name"],17,bold=True)
        for j,file in enumerate(("blue-180","idle-1","idle-2")):
            paste(strip,WORK/key/(file+".png"),(129+j*174,150*i),(148,148))
    strip.save(OUT/"task285-map-idle.webp",lossless=True)
    with Image.open(WORK/"cliff-joint.png") as cliff:
        ground=Image.new("RGB",cliff.size,paper); ground.paste(cliff,mask=cliff.getchannel("A"))
        ground.save(OUT/"task285-map-cliffs.webp",lossless=True)
    data["images"]={name:digest(OUT/name) for name in ("task285-map-portraits.webp","task285-map-idle.webp","task285-map-cliffs.webp")}
    (OUT/"task285-map.html").write_text("""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>TASK-285 · 地图实体</title><style>body{font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif;color:#252c27;background:#f7f4e9;margin:2rem auto;max-width:880px;padding:0 1.3rem} img{max-width:100%;height:auto}h1,h2{line-height:1.25}table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #d8d3c8}code{font-size:12px}figure{margin:1rem 0}</style>
<h1>地图实体 · 目标、野生资源与岩壁</h1><p>同一 37° 机位和光照，分别按蓝、红方出图。七件均为中立模型，不虚构阵营色。24 像素列直接按 24 × 24 渲染；最右列仅作最近邻放大。</p>
<figure><img src="task285-map-portraits.webp" alt="七件资产的蓝方、红方、原生 24 像素与最近邻缩图"></figure>
<h2>游戏使用的待机顶点动画</h2><p>以下三帧直接从交付的 VAT 位置和法线图解码：起始帧、位移最大帧和后续相位。两种鱼群均保留原来的独立摆尾次序。</p>
<img src="task285-map-idle.webp" alt="近岸鱼、深水鱼、狮子的三个待机相位">
<h2>一格宽的金盆岩壁</h2><p>左：崩隙；中：原直段；右：岩肋。相邻段只平移一格，没有缩放或遮缝。</p>
<img src="task285-map-cliffs.webp" alt="新旧直段的真实端面拼接"><h2>模型与测量</h2><table><tr><th>实体</th><th>造型与动作</th><th>三角面 / 上限</th><th>阵营色 / 实体像素</th></tr>"""
    +"".join(html)+'</table><script id="signed-data" type="application/json">'+json.dumps(data,ensure_ascii=False,separators=(",",":"))+"</script></html>\n",encoding="utf8")


if __name__=="__main__":
    if "--publish" in sys.argv:
        publish()
    else:
        photograph()
