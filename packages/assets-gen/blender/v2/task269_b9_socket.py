"""Seat the Eastern household standard in the actual rear leather of the short saddle."""
from math import cos, sin, tau

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from glb_source import blender_to_gltf, gltf_to_blender
from regiment_flags import bind_point, joint_names, parts


def saddle_site(target):
    part=next(p for p in parts(target) if target.document["materials"][p["material"]]["name"]
              .startswith("Worked leather saddle and bridle"))
    attrs=part["attributes"]
    points=gltf_to_blender(target.array(attrs["POSITION"]))
    influences=target.array(attrs["WEIGHTS_0"])
    dominant=target.array(attrs["JOINTS_0"])[np.arange(len(points)),influences.argmax(1)]
    faces=target.array(part["indices"]).reshape(-1,3)
    faces=faces[(dominant[faces]==joint_names(target).index("Withers")).all(1)]
    tree=BVHTree.FromPolygons(points.tolist(),faces.tolist(),all_triangles=True)
    seat=bind_point(target,"Pelvis").translation
    # Both roots are sampled on the pommel/cantle leather, not the rug that
    # changes length and does not carry the standard.
    root,_,face,_=tree.find_nearest(seat+Vector((-.100,.111,-.058)))
    tab,_,_,_=tree.find_nearest(root+Vector((.032,.002,.013)))
    uv=target.array(attrs["TEXCOORD_0"])[faces[face]]
    return root,tab,part["material"],uv


def add_holder(glb,site,flag_axis,holder):
    root,tab,material,patch=site
    axis=Vector(flag_axis).normalized()
    across=axis.cross(Vector((0,1,0))).normalized()
    around=axis.cross(across).normalized()
    points=[];triangles=[]
    for along,radius in ((.001,.0105),(.007,.012),(.038,.010),(.042,.011)):
        for i in range(8):
            angle=tau*i/8
            points.append(root+axis*along+radius*(cos(angle)*across+sin(angle)*around))
    for j in range(3):
        for i in range(8):
            a=j*8+i;b=j*8+(i+1)%8
            triangles.extend(((a,b,b+8),(a,b+8,a+8)))
    # Fasten the open holder to the inside half of the cantle with a leather tab.
    tip=root+axis*.034
    inner=(tab-tip).normalized()
    width=inner.cross(axis).normalized()*.007
    tip+=inner*.008
    mid=tip.lerp(tab,.56)+axis*.004
    rings=[]
    for p in (tip,mid,tab):
        rings.append(len(points))
        points.extend((p+width,p-width,p-width-axis*.003,p+width-axis*.003))
    for start in rings[:2]:
        for i in range(4):
            a=start+i;b=start+(i+1)%4
            triangles.extend(((a,b,b+4),(a,b+4,a+4)))

    coords=blender_to_gltf(np.array(points))
    xyz=coords[np.asarray(triangles)]
    normals=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    tangents=xyz[:,1]-xyz[:,0]
    tangents/=np.linalg.norm(tangents,axis=1)[:,None]
    n=len(triangles)*3
    weights=np.zeros((n,4),dtype="<f4");weights[:,0]=1
    joints=np.zeros((n,4),dtype="<u2");joints[:,0]=holder
    def acc(values,dim):
        return glb.accessor(values.astype("<f4"),5126,dim)
    tangent=np.column_stack((tangents,np.ones(len(tangents))))
    attrs={"POSITION":glb.accessor(xyz.reshape(-1,3).astype("<f4"),5126,"VEC3",bounds=True),
           "NORMAL":acc(np.repeat(normals,3,axis=0),"VEC3"),
           "TANGENT":acc(np.repeat(tangent,3,axis=0),"VEC4"),
           "TEXCOORD_0":acc(np.tile(patch,(len(triangles),1)),"VEC2"),
           "JOINTS_0":glb.accessor(joints,5123,"VEC4"),"WEIGHTS_0":acc(weights,"VEC4")}
    return {"material":material,"extras":{"empireRegion":"SaddleStandardSocket"},"attributes":attrs,
            "indices":glb.accessor(np.arange(n,dtype="<u2").reshape(-1,1),5123,"SCALAR",bounds=True,index=True)}
