"""Clothes of the two established sovereigns; their existing rigs and actions are untouched."""
from math import cos, pi, sin, tau

import bmesh
import numpy as np
from mathutils import Vector
from units_surface import atlas_surface
from villagers.body import shell, transfer_weights
from villagers.textiles import assign_atlas, make_atlas, maps
from villagers.workwear_parts import surface_tree
from task271_official_gear import fabric_face
from unit_mesh import UnitMesh


def fur_swatches(east):
    # Each hair tuft changes pigment and normal together. The ermine tails form
    # sparse natural clusters rather than painting a checker pattern on the king.
    size=256
    base,norm,orm=maps("hood_lining" if east else "hood",size)
    y,x=np.mgrid[:size,:size]/size
    fiber=.5+.5*np.sin(tau*(153*x+2.1*np.sin(tau*(5*y+x))+.38*np.cos(7*tau*y)))
    flow=.5+.5*np.sin(tau*(16*x+2.4*y+.8*np.sin(4*tau*y)))
    if east:
        base[:,:,:3]*=(.48+.49*fiber+.19*flow)[...,None]*np.array([.94,.81,.72])
    else:
        base[:,:,:3]=np.minimum(1.,base[:,:,:3]*(1.22+.16*fiber+.08*flow)[...,None])
        for a,b in ((.10,.39),(.31,.71),(.53,.35),(.76,.67),(.91,.28)):
            mark=(np.abs(x-a-.014*(y-b))/.012+np.abs(y-b)/.093)<1
            base[mark,:3]*=.18
    norm[:,:,0]+= .024*(fiber-.5)
    orm[:,:,1]=.91
    return atlas_surface("Dark sable headband" if east else "Ivory winter ermine",[base,norm,orm],metal=False)


def cap(kit, east):
    head=kit.brush("Head")
    if east:
        # Four sewn gores converge on the finial. The thick turned fur is a
        # low soft silhouette, quite unlike the other ruler's pierced gold arches.
        levels=((1.700,.117,.132),(1.737,.135,.148),(1.767,.128,.141),
                (1.792,.114,.120),(1.838,.072,.085),(1.878,.020,.025))
        for j,(a,b) in enumerate(zip(levels,levels[1:])):
            rings=[[(rx*cos(i*tau/18),.037+ry*sin(i*tau/18),z+.012*sin(i*tau/18)*(j<2))
                    for i in range(18)] for z,rx,ry in (a,b)]
            head.sections(rings,"fur" if j<2 else "lining",(False,j==len(levels)-2))
        head.jewel((0,.037,1.890),(.025,.025,.032),"fitting")
        for a in (0,pi/2,pi,3*pi/2):
            head.rod((.109*cos(a),.037+.119*sin(a),1.798),
                     (.018*cos(a),.037+.027*sin(a),1.875),.006,.004,"fitting",5,(False,False))
    else:
        # Retain the original base circlet. Four arched gold straps physically
        # meet over the red velvet cap underneath the orb and cross pattée.
        head.loft(((0,.021,1.754,.111,.116),(0,.025,1.800,.107,.112),
                   (0,.027,1.841,.071,.076),(0,.029,1.866,.020,.022)),"tunic",12,(False,True))
        for bearing in (0,pi/2,pi,3*pi/2):
            side=Vector((-sin(bearing),cos(bearing),0))
            rows=[]
            for i in range(6):
                a=pi*i/10
                p=Vector((.116*cos(a)*cos(bearing),.022+.122*cos(a)*sin(bearing),1.775+.106*sin(a)))
                radial=Vector((cos(bearing)*cos(a),sin(bearing)*cos(a),sin(a)))
                rows.append([p+side*x+radial*z for x,z in ((-.009,-.002),(.009,-.002),(.009,.005),(-.009,.005))])
            head.sections(rows,"fitting",(False,False))
        head.jewel((0,.024,1.887),(.021,.021,.020),"fitting")
        cross=[(-.010,0),(.010,0),(.008,.020),(.027,.017),(.027,.033),(.008,.030),
               (.012,.053),(-.012,.053),(-.008,.030),(-.027,.033),(-.027,.017),(-.008,.020)]
        head.plate([(x,.024,1.900+z) for x,z in cross],(0,.012,0),"fitting")


def cape_border(garment,rig,fur):
    rows=[[garment.data.vertices[r*19+i].co.copy() for i in range(19)] for r in (0,1,2,5,6)]
    cords=[]
    # Two sewn bands: an ermine shoulder capelet and a smaller lower facing.
    for a,b,w in ((rows[1],rows[2],.91),(rows[4],rows[3],.26)):
        start=len(cords)
        for k in (0,.50,1.):
            for p,q in zip(a,b):
                loc=p.lerp(q,w*k)
                n=Vector((loc.x,loc.y-.06,.13 if start==0 else 0)).normalized()
                cords.append(loc+n*(.012+.005*sin(pi*k)))
    faces=[]; uvs=[]
    for piece in range(2):
        off=piece*57
        for row in range(2):
            for j in range(18):
                q=off+row*19+j
                face=(q,q+1,q+20,q+19)
                p0,p1,p2=(cords[x] for x in face[:3])
                if (p1-p0).cross(p2-p0).dot(Vector((p0.x,p0.y-.06,.08)))<0:
                    face=face[::-1]
                faces.append(face)
                uvs.append([(((idx-off)%19)/18,((idx-off)//19)/2) for idx in face])
    obj=shell("Royal ermine · tailored collar and lower facing",cords,faces)
    obj.data.materials.append(fur)
    assign_atlas(obj,["trim"]*len(faces),uvs,None,{"trim":(0,0,1)})
    transfer_weights(garment,obj)
    obj.parent=rig
    return obj


def court_details(kit, coat, mantle, embroidery, east):
    if not east:
        return
    # Sweep the front two mantle gores back to open the right side of the deel.
    # The embroidery receives the identical garment warp, retaining seam alignment.
    for obj in (mantle,embroidery):
        for v in obj.data.vertices:
            x,y,z=v.co
            hem=max(0.,min(1.,(1.35-z)/.70))
            front=max(0.,min(1.,(.12-y)/.25))
            v.co.z += hem*(.19*front+.045*(1+sin(8*x)))
            v.co.y += .041*front*hem
        obj.data.update()
    tree=surface_tree(coat); brush=kit.brush("Chest")
    pts=[]
    for i in range(9):
        t=i/8
        x=-.082+.245*t; z=1.465-.345*t
        for edge in (-1,1):
            xx,zz=x+edge*.015,z+edge*.009
            p=tree.ray_cast(Vector((xx,-.55,zz)),Vector((0,1,0)),1.)[0]
            pts.append(Vector((xx,p.y-.014,zz)))
    fabric_face(brush,pts,[(j,j+2,j+3,j+1) for j in range(0,16,2)],"ochre_silk")
    for t in (.34,.68,.93):
        x=-.082+.245*t;z=1.465-.345*t
        point=tree.ray_cast(Vector((x,-.55,z)),Vector((0,1,0)),1.)[0]
        brush.rod((x-.018,point.y-.020,z),(x+.031,point.y-.018,z+.005),.005,.005,"fitting",6)


def dress(rig, coat, mantle, embroidery, old_kit, east):
    """Cut only costume after the settled garments/boots reached their previous LOD."""
    from task269_b4 import finish_kit
    from villagers.textiles import SWATCH
    from unittest.mock import patch
    if east:
        edit=bmesh.new();edit.from_mesh(old_kit.data)
        crown=[f for f in edit.faces if min(v.co.z for v in f.verts)>1.730]
        bmesh.ops.delete(edit,geom=crown,context="FACES")
        edit.to_mesh(old_kit.data);edit.free()
    kit=UnitMesh("National royal regalia")
    cap(kit,east)
    court_details(kit,coat,mantle,embroidery,east)
    with patch.dict(SWATCH,{"fur":("655242","wool"),"ochre_silk":("ccaa70","edge")}):
        gear=finish_kit(kit,rig)
    fur=fur_swatches(east)
    if east:
        i=len(gear.data.materials);gear.data.materials.append(fur)
        for face,tag in zip(gear.data.polygons,kit.face_materials,strict=True):
            if tag=="fur":
                face.material_index=i
        return [gear]
    return [gear,cape_border(mantle,rig,fur)]
