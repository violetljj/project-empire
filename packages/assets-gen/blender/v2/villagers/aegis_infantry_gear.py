"""Sculpted headgear and rigid props for the three Aegis infantry roles."""

from math import cos, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector

from unit_mesh import UnitMesh
from villagers.body import shell
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_parts import surface_tree


UP = Vector((0, 0, 1))
FRONT = Vector((0, -1, 0))
LEFT = Vector((1, 0, 0))
SOURCES = Path(__file__).resolve().parents[1]/"authoring"/"sources"


def palm(side):
    """Rest-space grip centers between the thumb saddle and finger roots."""
    return Vector((.445,.011,.892) if side=="L" else (-.444,-.047,.886))


def war_hat(kit):
    head = kit.brush("Head")
    head.loft(((0,.025,1.668,.109,.123),(0,.026,1.708,.106,.121),
               (0,.030,1.756,.090,.104),(0,.035,1.792,.060,.071),
               (0,.039,1.813,.023,.032)),"helmet",20,(False,True))
    brim = []
    for z,width,front,back in ((1.676,.115,.108,.134),(1.663,.151,.146,.156),
                                (1.671,.156,.151,.161),(1.681,.120,.116,.139)):
        brim.append([(width*cos(tau*i/20),.023+(front if i>=10 else back)*sin(tau*i/20),
                      z-.044*sin(tau*i/20)) for i in range(20)])
    head.sections(brim,"steel",(False,False))
    head.sections((brim[-1],brim[0]),"hide",(False,False))
    for x in (-.105,.105):
        head.jewel((x,.006,1.713),(.007,.008,.008),"fitting")


def enclosed_helm(kit):
    head = kit.brush("Head")
    head.loft(((0,.025,1.679,.107,.137),(0,.030,1.718,.112,.126),
               (0,.031,1.764,.097,.102),(0,.035,1.802,.073,.078),
               (0,.037,1.828,.032,.039),(0,.036,1.840,.009,.012)),"helmet",18,(False,True))
    rings = []
    for z,width,front,back,sweep in ((1.553,.094,.096,.088,.008),
                                      (1.577,.105,.119,.103,.025),
                                      (1.624,.108,.159,.106,.014),
                                      (1.656,.105,.127,.105,.005)):
        rows = []
        for i in range(18):
            angle = tau*i/18
            y = sin(angle)
            rows.append((width*cos(angle),.027+(back if y>0 else front)*y,z+sweep*(1+y)))
        rings.append(rows)
    head.sections(rings,"steel",(False,False))
    # A dark backing prevents the aperture reading as a bare hole into the neck.
    head.loft(((0,.026,1.628,.099,.104),(0,.026,1.695,.102,.114)),"belt",14,(False,False))
    for x in (-.103,.103):
        head.jewel((x,.018,1.672),(.009,.011,.011),"fitting")
    for i in range(5):
        x = (i-2)*.024
        y = -.134 + 1.1*x*x
        head.jewel((x,y,1.621),(.0048,.002,.0048),"belt")


def blade_sections(brush, grip, axis, profile):
    side = axis.cross(FRONT).normalized()
    front = side.cross(axis).normalized()
    rows = []
    for length,half_width,ridge in profile:
        center = grip + length*axis
        section = ((-1,0),(-.45,1),(0,.81),(.45,1),(1,0),(0,-1))
        rows.append([center+side*(x*half_width)+front*(y*ridge) for x,y in section])
    start = len(brush.mesh.faces)
    brush.sections(rows,"steel",(False,True))
    count = len(rows[0])
    for row in range(len(rows)-1):
        for facet in (0,3):
            brush.mesh.face_materials[start+row*count+facet] = "edge"


def spear(kit):
    grip = palm("R")
    axis = Vector((-.059,-.087,1)).normalized()
    shaft = kit.brush("Hand.R")
    butt, throat = grip-.801*axis, grip+1.037*axis
    shaft.rod(butt,throat,.0152,.0115,"ash",10)
    shaft.rod(butt,butt+.088*axis,.0169,.0167,"steel",8,(True,False))
    shaft.rod(grip-.059*axis,grip+.062*axis,.0188,.0183,"hide",9,(False,False))
    shaft.rod(throat-.071*axis,throat+.050*axis,.0173,.0156,"steel",9,(False,False))
    blade_sections(shaft,throat,axis,((.041,.015,.011),(.099,.038,.012),
                                     (.157,.029,.008),(.253,.001,.001)))


def shoulder_iron(kit, rig, donor, layers):
    for side in ("L","R"):
        base,elbow = (rig.data.bones[f"{bone}.{side}"].head_local for bone in ("Arm","Fore"))
        axis = (elbow-base).normalized()
        forward = (FRONT-axis*FRONT.dot(axis)).normalized()
        upper = forward.cross(axis).normalized()
        if upper.z<0:
            upper.negate()
        under = surface_tree(next(obj for obj in layers if f"{side} sleeve" in obj.name))
        sleeve = kit.brush(f"Arm.{side}")
        # Stepped lames cover the shoulder crown and leave the lower mail free to flex.
        for along,depth,plate_gap in ((.04,.43,.010),(.35,.34,.014)):
            loops = []
            for factor,edge in ((along,-.003),(along+.082,0),(along+depth-.042,.004),(along+depth,-.002)):
                center = base.lerp(elbow,factor)
                ring = []
                for angle in (-1.43,-1.08,-.66,-.23,.23,.66,1.08,1.43):
                    ray = cos(angle)*upper+sin(angle)*forward
                    inside,_,_,bare = donor.ray_cast(center,ray,.15)
                    intersection,_,_,_ = under.ray_cast(center+.172*ray,-ray,.173)
                    thickness = max((bare+.032) if inside is not None else .091,
                                    (intersection-center).dot(ray) if intersection is not None else 0)
                    ring.append(center+(thickness+plate_gap+edge)*ray)
                loops.append(ring)
            points = [p for row in loops for p in row]
            sleeve.solid(points,[(r*8+i,r*8+i+1,(r+1)*8+i+1,(r+1)*8+i)
                                 for r in range(3) for i in range(7)],"helmet")


def bow_profile():
    grip = palm("L")
    fs = (-1,-.94,-.81,-.64,-.44,-.22,-.071,.071,.23,.44,.64,.82,.95,1)
    points = [grip+Vector((.092*abs(t)**1.6,.213*abs(t)**1.61,.818*t)) for t in fs]
    return grip, fs, points


def bow_binding():
    grip,_,points = bow_profile()
    slack = points[0].lerp(points[-1],.51)
    return {"grip":grip,"UpperString":(points[-1],slack),"LowerString":(points[0],slack),
            "draw_hand":Vector((-.443,-.058,.886))}


def longbow(kit):
    grip,fs,points = bow_profile()
    limb = kit.brush("Hand.L")
    rings = []
    for i,(point,t) in enumerate(zip(points,fs,strict=True)):
        axis = (points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        side = LEFT-axis*LEFT.dot(axis)
        side.normalize()
        front = side.cross(axis)
        width = .023*(1-abs(t)**.80)+.007
        rings.append([point+width*(cos(tau*j/6)*side+.72*sin(tau*j/6)*front) for j in range(6)])
    limb.sections(rings,"ash")
    limb.rod(grip-.061*UP,grip+.059*UP,.030,.029,"hide",8,(False,False))
    for low,high in ((points[0],points[1]),(points[-1],points[-2])):
        axis = (high-low).normalized()
        limb.rod(low,low+.035*axis,.0098,.0125,"belt",6,(True,False))
    binding = bow_binding()
    for name in ("UpperString","LowerString"):
        tip,nock = binding[name]
        kit.brush(name).rod(tip,nock,.0042,.0042,"linen_edge",5,(False,False))


def quiver(kit, coat):
    case = kit.brush("Chest")
    bottom = Vector((-.201,.179,.725))
    mouth = Vector((-.305,.202,1.277))
    axis = (mouth-bottom).normalized()
    side = axis.cross(FRONT).normalized()
    case.rod(bottom,mouth,.047,.064,"hide",9,(True,False))
    case.rod(mouth-.033*axis,mouth+.008*axis,.066,.066,"belt",9,(False,False))
    case.rod(mouth-.056*axis,mouth-.052*axis,.063,.063,"fitting",9,(False,False))
    for i,(offset,height) in enumerate(((-.030,.171),(-.002,.219),(.028,.191))):
        start = bottom+.37*axis+offset*side
        tip = mouth+axis*height+offset*side+Vector((0,.012*(i-1),0))
        case.rod(start,tip,.0045,.004,"ash",4,(False,True))
        low = tip-.075*axis
        case.plate((low,low+.024*side+.016*axis,tip+.016*side,tip), .0038*FRONT,"linen_edge")
    cloth = surface_tree(coat)
    band = []
    for x,z in ((-.163,1.460),(-.140,1.410),(-.096,1.344),(-.046,1.275),
                (.011,1.211),(.070,1.146),(.135,1.073)):
        row = []
        for s in (-.016,.016):
            face,_,_,_ = cloth.ray_cast(Vector((x+s,-.52,z)), -FRONT, .62)
            row.append(Vector((x+s,(face.y if face is not None else -.12)-.011,z)))
        band.extend(row)
    case.solid(band,[(i,i+2,i+3,i+1) for i in range(0,len(band)-2,2)],"belt")
    shoulder = Vector((-.171,.116,1.421))
    case.rod(shoulder,mouth+.034*axis,.013,.019,"hide",6,(False,False))
    case.rod(shoulder,Vector((-.172,-.086,1.445)),.014,.015,"hide",6,(False,False))


def fitted_arms(decal_material):
    parts = []
    for style,names in (
        ("aegis-sword",("Rodin Aegis sword",)),
        ("aegis-shield",("Rodin Aegis shield","Aegis shield · continuous dyed canvas",
                         "Aegis shield armature fittings","Aegis shield cross")),
    ):
        with bpy.data.libraries.load(str(SOURCES/style/"fitted.blend"),link=False) as (_, incoming):
            incoming.objects = list(names)
        for part in incoming.objects:
            bpy.context.scene.collection.objects.link(part)
            if style == "aegis-sword":
                # Seat the fingers lower on the leather sleeve, clear of the guard.
                axis = Vector(part["grip_axis"])
                part["grip_point"] = tuple(Vector(part["grip_point"]) - .022 * axis)
            elif part.name.startswith("Aegis shield cross"):
                part.data.materials[0] = decal_material
        parts.extend(incoming.objects)
    return parts


def dress_gear(role, rig, coat, decal_material, donor, links):
    kit = UnitMesh("Aegis field equipment")
    if role=="spearman":
        war_hat(kit)
        spear(kit)
    elif role=="shield_swordsman":
        enclosed_helm(kit)
        shoulder_iron(kit,rig,donor,links)
    else:
        longbow(kit)
        quiver(kit,coat)

    obj = shell(kit.name,kit.vertices,kit.faces)
    for bone,indices in kit.groups.items():
        obj.vertex_groups.new(name=bone).add(indices,1.0,"REPLACE")
    material,cells = make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(material)
    assign_atlas(obj,kit.face_materials,None,"gear",cells,[vertex.co for vertex in obj.data.vertices])
    obj.data.set_sharp_from_angle(angle=.95)
    return [obj,*fitted_arms(decal_material)] if role=="shield_swordsman" else [obj]
