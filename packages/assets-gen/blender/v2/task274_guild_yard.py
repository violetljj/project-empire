"""Render the guild's assembled workshop and wooden guideway."""
import bpy
import numpy as np
from mathutils import Matrix, Vector

import task271_review_studio as art
from task271_review_data import digest
from task271_review_streets import surface, textured


def guild_yard(records,root,out,scratch):
    from task274_batch_review import candidates, source_shape
    scene=bpy.data.scenes.new("Working guild: ore arrives on timber")
    points=[]
    entries=[]
    for rec,offset in zip(records,[(1.70,.05,0),(0,0,0),(0,.18,.177),(1.13,-1.28,0)],strict=True):
        path=candidates(rec,root)
        shape,_=source_shape(path,scratch)
        placements=[Vector(offset)]
        if rec["role"]=="timber_rail_depot":
            placements += [Vector((0,step,0)) for step in (1,2)]
        for loc in placements:
            art.attach(scene,shape,"blue",Matrix.Translation(loc))
            points.append(shape.points+np.asarray(loc))
        entries.append(dict(id=rec["id"],source=digest(path),x=offset[0],y=offset[1],z=offset[2]))
    soil=textured("Workshop ground and ironstone",(.19,.17,.139),(.51,.443,.352),4.2)
    surface(scene,[(-1.4,-1.9),(2.9,-1.9),(2.9,3.1),(-1.4,3.1)],-.025,soil,"Continuous ore haulage yard")
    # The track crosses the outer ramp from the compacted road. The wagon
    # tyres touch the running surface, and the leading horse is on the ramp.
    from mesh import mesh
    cut=[(-.26,-1.35,-.025),(.26,-1.35,-.025),(.26,-.85,.177),(-.26,-.85,.177),
         (-.26,-.85,-.025),(.26,-.85,-.025),(.26,.25,.177),(-.26,.25,.177),
         (-.26,.25,-.025),(.26,.25,-.025)]
    ramp=mesh("Cut-earth approach packed between the guide rails",cut,
         [(0,1,2,3),(3,2,6,7),(0,3,7,8,4),(1,5,9,6,2),(8,7,6,9)],soil)
    bpy.context.collection.objects.unlink(ramp)
    scene.collection.objects.link(ramp)
    variants=[("street-1.png",art.GAME_DIRECTION,"赤铁 · 矿车、炉坊与护卫"),
              ("street-2.png",(1.35,-1.69,.54),"木轨 · 木轮贴合轨面，轴后不见锅炉")]
    views=[]
    for name,direction,title in variants:
        focus=points if name=="street-1.png" else [points[i] for i in (1,2,3,4)]
        frame=art.view_frame(focus,direction,1000,610,.83)
        art.shoot(scene,out/name,frame,1000,610,direction)
        views.append(dict(image=name,sha256=digest(out/name),title=title,entries=entries))
    bpy.data.scenes.remove(scene)
    return views
