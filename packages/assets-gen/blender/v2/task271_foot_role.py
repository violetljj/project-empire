"""Role details that must travel on the animated issued tool, not the wearer's chest."""
from mathutils import Vector
import bpy
from task269_b5_kit import STOCK,FORWARD,UP,SIDE
from villagers.body import select


def repeater_case(kit,rig):
    # The visible lacquered box, brass corners and carrying loop distinguish this
    # game prop from the conventional arbalest, without changing its source handholds.
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    stock=rig.data.edit_bones.new("DisplayStock")
    stock.head=STOCK
    stock.tail=STOCK+.10*FORWARD
    stock.parent=rig.data.edit_bones["Hand.L"]
    bpy.ops.object.mode_set(mode="OBJECT")
    b=kit.brush("DisplayStock")
    def oblong(lo,hi,width,h0,h1,tag):
        b.sections([[STOCK+t*FORWARD+w*SIDE+h*UP for w,h in
                    ((-width,h0),(width,h0),(width,h1),(-width,h1))]
                    for t in (lo,hi)],tag)
    oblong(-.03,.29,.057,.046,.140,"madder")
    oblong(-.041,.302,.064,.13,.150,"inkcloth")
    for t in (-.004,.239):
        oblong(t,t+.018,.059,.049,.144,"brass")
    for sx in (-1,1):
        b.rod(STOCK+.039*FORWARD+.045*sx*SIDE+.150*UP,STOCK+.08*FORWARD+.048*sx*SIDE+.216*UP,
              .009,.009,"ash",6)
    b.rod(STOCK+.080*FORWARD-.048*SIDE+.216*UP,STOCK+.080*FORWARD+.048*SIDE+.216*UP,.011,.011,"ash",6)

def proxy_joint(rig,name):
    if name in rig.data.bones:return
    select(rig);bpy.ops.object.mode_set(mode="EDIT")
    bone=rig.data.edit_bones.new(name)
    bone.head=(0,0,1.1);bone.tail=(0,0,1.2)
    bone.parent=rig.data.edit_bones["Spine"]
    bpy.ops.object.mode_set(mode="OBJECT")


def role_layers(kit,rig,role,east):
    from math import sin,cos,tau
    if role not in {"king","monk","villager","field_pioneer","petard","hospitaller_standard"}:return
    upper=kit.brush("Chest")
    if role=="king":
        for side,sign in (("L",1),("R",-1)):
            joint="RoyalMantle."+side
            proxy_joint(rig,joint)
            brush=kit.brush(joint)
            # Each stole hangs on the sovereign's existing mantle action, away
            # from the striding knees. Broad shoulder and gold selvage read at distance.
            centers=[(.13,.103,1.458,.088),(.144,.165,1.34,.097),(.133,.195,1.17,.115),
                     (.116,.208,.99,.112),(.113,.224,.91,.098)]
            for lo,hi,tag in ((-1,-.84,"brass"),(-.84,.82,"madder" if east else "lapis"),(.82,1,"brass")):
                for row in range(len(centers)-1):
                    a,b=centers[row:row+2]
                    brush.plate([(sign*(a[0]+lo*a[3]),a[1],a[2]),(sign*(a[0]+hi*a[3]),a[1],a[2]),
                                 (sign*(b[0]+hi*b[3]),b[1],b[2]),(sign*(b[0]+lo*b[3]),b[1],b[2])],(0,.009,0),tag)
    elif role=="monk":
        b=kit.brush("Spine")
        for j in range(11):
            t=j/10; p=Vector((-.085+.17*t,-.143-.034*sin(tau*t/2),1.09-.086*sin(tau*t/2)))
            b.jewel(p,(.011,.009,.012),"ash" if east else "brass")
        # Long, paired stole ends follow the thighs individually during the jog.
        for side,sgn in (("L",1),("R",-1)):
            brush=kit.brush("Thigh."+side)
            brush.plate([(sgn*.051,-.102,.875),(sgn*.175,-.078,.872),(sgn*.175,-.084,.627),
                         (sgn*.088,-.110,.611)],(0,.010,0),"ochre" if east else "lapis")
    elif role in {"field_pioneer","villager","petard"}:
        for side,sgn in (("L",1),("R",-1)):
            b=kit.brush("Thigh."+side)
            b.plate([(sgn*.058,-.122,.890),(sgn*.178,-.088,.882),(sgn*.184,-.083,.753),
                     (sgn*.083,-.123,.751)],(0,.009,0),"hide" if role!="villager" else "cream")
    else:
        for j in range(2):
            upper.rod((-.139+.044*j,-.094,1.27),(-.146+.044*j,-.099,1.20),.015,.014,"cream",8)


def national_badge(kit,rig,ref,fitting,role,east,*,replace_shield=False,badge=None,shield_extent=None):
    """Lay the new charge directly on both physical faces of the issued shield or banner."""
    import numpy as np
    from math import sin,cos,pi,tau
    from mathutils.bvhtree import BVHTree
    from task271_foot_mesh import joint_names,components
    from task271_official_gear import fabric_face
    shield=role in {"militia","pavise_warden","shield_swordsman","skirmisher"}
    if not shield and (replace_shield or role!="hospitaller_standard"):return
    bone="Fore.L" if shield else "WorkTool"
    proxy_joint(rig,bone)
    part=ref.document["meshes"][0]["primitives"][0];attr=part["attributes"]
    points=ref.array(attr["POSITION"]);tris=ref.array(part["indices"]).reshape(-1,3)
    w=ref.array(attr["WEIGHTS_0"]);joints=ref.array(attr["JOINTS_0"])
    names=np.array(joint_names(ref.document))[joints[np.arange(len(points)),w.argmax(1)]]
    groups=[g for g in components(points,tris) if np.all(names[tris[g]]==bone)]
    group=max(groups,key=len)
    vertices,faces=np.unique(tris[group],return_inverse=True)
    pts=np.array([list(fitting.inverted()@Vector((x,-z,y))) for x,y,z in points[vertices]])
    center=pts.mean(0);_,_,axes=np.linalg.svd(pts-center,full_matrices=False)
    normal=Vector(axes[-1]);up=Vector((0,0,1))
    up=(up-normal*normal.dot(up)).normalized();right=up.cross(normal).normalized()
    tree=BVHTree.FromPolygons([Vector(p) for p in pts],faces.reshape(-1,3).tolist(),all_triangles=True)
    radius=min(np.ptp(pts@np.array(right)),np.ptp(pts@np.array(up)))*.228
    brush=kit.brush(bone)
    if replace_shield:
        from task274_foot_livery import round_shield
        breadth={"militia":.241,"skirmisher":.245,"shield_swordsman":.244}[role] if not badge else .266
        round_shield(brush,Vector(center),normal,right,up,shield_extent or breadth)
        if badge:
            badge(brush,Vector(center),normal,right,up)
        return
    for sign in (-1,1):
        def point(x,z):
            origin=Vector(center)+right*float(x)+up*float(z)+normal*sign
            p,_,_,_=tree.ray_cast(origin,-normal*sign,2.0)
            return None if p is None else p+sign*.004*normal
        if east:
            coords=[(0,0)]+[(r*sin(pi*i/8),r*cos(pi*i/8)) for i in range(16) for r in [radius*(1 if i%2==0 else .36)]]
            faces=[(0,1+(i+1)%16,1+i) for i in range(16)]
        else:
            coords=[]
            for i in range(13):
                t=i/12;a=pi*(.28+1.46*t)
                for r in (radius,radius*(1-.39*sin(pi*t))):coords.append((r*cos(a),r*sin(a)))
            faces=[(i,i+1,i+3,i+2) for i in range(0,24,2)]
        p=[point(x,z) for x,z in coords]
        if any(v is None for v in p):continue
        face=faces[0]
        if (p[face[1]]-p[face[0]]).cross(p[face[-1]]-p[face[0]]).dot(sign*normal)<0:
            faces=[f[::-1] for f in faces]
        fabric_face(brush,p,faces,"brass")
