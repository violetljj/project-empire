"""Archer livery: the original coat's fitted panels and a dyed cloth quiver lid."""
from math import cos, sin
from mathutils import Vector

from mesh import UV_SURFACE
from villagers.body import shell


def wool_swatch(model):
    slot=next(i for i,m in enumerate(model.data.materials) if m.name=="MAT_TEAM_COLOR")
    uvs=model.data.uv_layers[UV_SURFACE].data
    f=next(f for f in model.data.polygons if f.material_index==slot)
    center=sum((uvs[i].uv.copy() for i in f.loop_indices),Vector((0,0)))/f.loop_total
    return slot,center


def panel_face(model,face,slot,swatch):
    face.material_index=slot
    uv=model.data.uv_layers[UV_SURFACE].data
    for i in face.loop_indices:
        p=model.data.vertices[model.data.loops[i].vertex_index].co
        uv[i].uv=swatch+Vector((.053*p.x+.024*p.y,.039*(p.z-1.26)))


def steppe_facing(model):
    cloth=next(i for i,m in enumerate(model.data.materials) if m.name.startswith("Steppe fitted cloth"))
    team,wool=wool_swatch(model)
    for f in model.data.polygons:
        if f.material_index!=cloth:
            continue
        x,y,z=f.center
        # Broad sleeveless bodice over the tapered old travelling skirt; retain
        # a brown armhole, a low pointed front and the old diagonal closure.
        hem=.945+.105*min(1,abs(x)/.23)
        neck=1.52+.040*min(1,abs(x)/.14)
        armhole=1.545-.15*min(1,max(0,(abs(x)-.133)/.092))
        bodice=abs(x)<.251 and hem<z<min(neck,armhole)
        # Short matching cuffs do not cover the original olive upper sleeves.
        cuff=abs(x)>.273 and .94<z<1.085
        if bodice or cuff:
            panel_face(model,f,team,wool)


def quiver_flap(model,rig,bottom,mouth,radius):
    team,wool=wool_swatch(model)
    bottom,mouth=Vector(bottom),Vector(mouth)
    axis=(mouth-bottom).normalized()
    flank=Vector((-.83,.56,0))
    flank=(flank-axis*flank.dot(axis)).normalized()
    along=axis.cross(flank).normalized()
    corners=[]
    segments=8
    for row in range(3):
        for i in range(segments+1):
            t=(i/segments*2-1)*1.79
            normal=cos(t)*flank+sin(t)*along
            if row==0:
                # A cloth hinge crosses only the outside arc; the arrow mouths stay free.
                pt=mouth+.48*radius*normal+.010*axis
            elif row==1:
                pt=mouth+1.10*radius*normal+.005*axis
            else:
                pt=mouth+1.075*radius*normal-(.078+.085*(1-abs(i/segments*2-1)))*axis
            corners.append(pt)
    row=segments+1
    faces=[(r*row+i,r*row+i+1,(r+1)*row+i+1,(r+1)*row+i)
           for r in range(2) for i in range(segments)]
    # Rows run from the top toward the pointed bottom: reverse the winding
    # so the top faces the sky and the skirt faces the outside of the case.
    obj=shell("Archer · dyed hinged quiver flap",corners,[tuple(reversed(f)) for f in faces],bone="Chest")
    obj.data.materials.append(model.data.materials[team])
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for loop in obj.data.loops:
        r,i=divmod(loop.vertex_index,row)
        uv.data[loop.index].uv=wool+Vector((.038*(i/segments-.5),.029*(.5-r/2)))
    obj.parent=rig
    return obj
