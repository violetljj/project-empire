"""Three deliberately different Xuanyao mounted silhouettes."""
from math import cos, sin

import numpy as np
from mathutils import Vector

from mesh import mesh, plain
from units_surface import atlas_texture
from villagers.body import transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.workwear_parts import surface_tree


def dark_horse(horse):
    mat=horse.data.materials[0]
    tree=mat.node_tree
    base=tree.nodes.get("Principled BSDF").inputs["Base Color"]
    tex=base.links[0].from_node
    image=tex.image
    w,h=image.size
    rgba=np.empty(w*h*4,np.float32)
    image.pixels.foreach_get(rgba)
    rgba=rgba.reshape(h,w,4)
    value=rgba[:,:,:3]@np.asarray((.2126,.7152,.0722),dtype=np.float32)
    # Preserve face markings and grain, but collapse the dun midtone into a
    # dark seal-bay coat rather than blanket-tinting the saddle, tack or metal.
    rgba[:,:,:3]=(.025+.32*value[:,:,None])*np.array((1.15,.83,.67))
    tex.image=atlas_texture("Seal bay on the supplied horse hide",rgba,color=True)


def barding(horse,seat,dye,*,gilt=False):
    surface=surface_tree(horse)
    lacquer=plain("Blacked laced horse lamellae",(.039,.032,.023),.49,.32)
    binding=plain("Aged bronze tie holes and selvedge",(.34,.23,.083),.51,.34)
    dark_edge=plain("Polished raised edges on lacquered plates",(.098,.084,.064),.46,.37)
    if gilt:
        lacquer=plain("Worn tinned scales, rubbed pewter",(.39,.37,.31),.49,.53)
        binding=plain("Saffron lining beneath the scales",(.46,.237,.064),.63,.18)
        dark_edge=plain("Beaten gilt lips of the scales",(.53,.33,.119),.46,.40)
    parts=[]
    for sign in (-1,1):
        rows=[]
        for index in range(12):
            t=index/11
            y=seat.y-.355+.75*t
            row=[]
            crown=.046*sin(t*3.14159)
            for depth,angle in enumerate((.59,.85,1.08,1.36,1.70,2.00,2.27)):
                axis=Vector((sin(angle)*sign,0,cos(angle)))
                centre=Vector((0,y,seat.z-.19))
                hit,_,_,_=surface.ray_cast(centre+.47*axis,-axis,.54)
                if hit is None:
                    hit=centre+.18*axis
                if depth>=4:
                    target=seat.z-.30-.072*(depth-4)+crown
                    hit=Vector((sign*(.235+.014*(depth-4)+.012*cos(4*t)),y,target))
                row.append(hit+axis*(.024+.006*((depth+index)%2)))
            rows.append(row)
        skirt=panel_mesh("Suspended horse lamellar skirt",rows)
        for mat in (lacquer,binding,dye):
            skirt.data.materials.append(mat)
        for f in skirt.data.polygons:
            row,col=divmod(f.index,6)
            if f.normal.x*sign<0:
                f.flip()
            f.material_index=2 if col==5 else int(col>=(2 if gilt else 3) and (2*row+col)%(4 if gilt else 6)==0)
        skirt.data.update()
        transfer_weights(horse,skirt)
        parts.append(skirt)
        seams,faces=[],[]
        for col in (1,2,3,4,5):
            for station in range(len(rows)-1):
                a,b=rows[station][col].copy(),rows[station+1][col].copy()
                stand=Vector((.012*sign,0,.008))
                n=len(seams)
                seams.extend((a+stand,b+stand,b+stand+Vector((0,0,-.012)),
                              a+stand+Vector((0,0,-.012))))
                quad=(n,n+1,n+2,n+3)
                faces.append(quad[::-1] if sign>0 else quad)
        lips=mesh("Raised lipping between five horse armour courses",seams,faces,dark_edge,auto_uv=False)
        from mesh import UV_SURFACE
        uv=lips.data.uv_layers.new(name=UV_SURFACE)
        for face in lips.data.polygons:
            for loop,point in zip(face.loop_indices,((.05,.05),(.95,.05),(.95,.95),(.05,.95)),strict=True):
                uv.data[loop].uv=point
        transfer_weights(horse,lips)
        parts.append(lips)
    return parts


def scout_flag(kit,bind):
    brush=kit.brush("Chest")
    foot=bind["Chest"][0]+Vector((-.038,.096,-.04))
    tip=foot+Vector((-.017,.056,.269))
    brush.rod(foot,tip+Vector((0,0,.015)),.006,.004,"ash",6)
    brush.plate([tip,tip+Vector((.079,.190,-.071)),tip+Vector((0,0,-.149))],
                (0,.004,0),"ManePennant")

def dragoon_guidon(kit,bind):
    # A low inverted fly on the off-side of the saddle, kept clear of the
    # raised gunstock and without a banner mast over the felt cap.
    brush=kit.brush("Chest")
    mount=bind["Chest"][0]+Vector((.158,.171,-.168))
    top=mount+Vector((.071,.094,.206))
    brush.rod(mount,top,.006,.004,"ash",6)
    fly=Vector((.122,.279,-.046))
    down=Vector((0,0,-.191))
    brush.plate([top,top+fly,top+.77*fly+.65*down,
                 top+fly+.96*down,top+down],(0,.006,0),"ManePennant")
