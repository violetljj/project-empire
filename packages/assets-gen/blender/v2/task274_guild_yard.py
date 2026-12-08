"""Render the guild's assembled workshop and wooden guideway."""
from math import cos, sin, tau

import bpy
import numpy as np
from mathutils import Matrix, Vector

import task271_review_studio as art
from task271_review_data import digest
from task271_review_streets import surface, textured


def approach(scene):
    from mesh import material, mesh

    # The ramp ends flush against the built towpath; it never passes under
    # the horse or through the track to disguise a gap in the station model.
    earth = material("terrain_dirt_road")
    gravel = material("terrain_gravel")
    bed = ((-1.57,-.022,.33),(-1.47,-.013,.35),(-1.27,.032,.32),
           (-1.06,.081,.30),(-.83,.139,.258),(-.63,.174,.222),(-.50,.178,.196))
    points = []
    for i,(y,z,half) in enumerate(bed):
        dx = .023*sin(i*.87) if i<len(bed)-1 else 0.
        # Crown stays flat under a hoof; two beveled shoulders grade into dirt.
        for x, drop in ((-1.,1.),(-.91,.41),(-.76,.08),(-.67,0),(.67,0),(.76,.08),(.91,.41),(1.,1.)):
            points.append((dx+half*x,y,z-(z+.026)*drop))
    faces=[(i*8+j,i*8+j+1,(i+1)*8+j+1,(i+1)*8+j) for i in range(len(bed)-1) for j in range(7)]
    road=mesh("Gravel-faced approach to the timber guideway",points,faces,earth,bevel=.007)
    road.data.materials.append(gravel)
    for p in road.data.polygons:
        p.material_index = int(abs(p.center.x) > .18)
    def place(obj):
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        scene.collection.objects.link(obj)
    place(road)
    # Broken stones and wheel-worn earth give the outer banks a contact shadow
    # and preserve a softer edge than a cut, white slab at the street camera.
    for i in range(15):
        interval=i%5
        y,z,half=bed[interval+1]
        side=(-1,1)[i%2]
        x=side*half*(.89+.13*cos(i*4.42))
        r=.025+.011*(1+sin(i*3.1))
        height=z-(z+.026)*.7
        pts=[(x+r*cos(j*tau/5),y+.72*r*sin(j*tau/5),height-.012) for j in range(5)]
        pts.append((x+.16*r,y+.12*r,height+.47*r))
        obj=mesh("Gravel key on the embankment",pts,[(j,(j+1)%5,5) for j in range(5)],gravel)
        place(obj)
    return np.asarray(points)


def guild_yard(records,root,out,scratch):
    from task274_batch_review import candidates, source_shape
    scene=bpy.data.scenes.new("Working guild: ore arrives on timber")
    points=[]
    entries=[]
    for rec,offset in zip(records,[(1.70,.05,0),(0,0,0),(0,.34,.178),(1.13,-1.28,0)],strict=True):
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
    slope=approach(scene)
    points.append(slope)
    variants=[("street-1.png",art.GAME_DIRECTION,"赤铁 · 矿车、炉坊与护卫"),
              ("street-2.png",(1.35,-1.69,.54),"木轨 · 木轮贴合轨面，轴后不见锅炉")]
    views=[]
    for name,direction,title in variants:
        focus=points if name=="street-1.png" else [points[i] for i in (1,2,3,4)]+[slope]
        frame=art.view_frame(focus,direction,1000,610,.83)
        art.shoot(scene,out/name,frame,1000,610,direction)
        views.append(dict(image=name,sha256=digest(out/name),title=title,entries=entries))
    bpy.data.scenes.remove(scene)
    return views
