"""Artist-authored surface shells. Coordinates are in the human donor's rest space."""
from math import cos, pi, sin

import bmesh
import bpy
from mathutils import Vector

from unit_mesh import UnitMesh
from villagers.body import select, shell
from villagers.textiles import assign_atlas, make_atlas


STOCK = Vector((-.04,-.19,1.16))
FORWARD = Vector((0,-1,0))
UP = Vector((0,0,1))
SIDE = Vector((1,0,0))


def kit_object(kit,rig):
    obj = shell(kit.name,kit.vertices,kit.faces)
    for name,ids in kit.groups.items():
        obj.vertex_groups.new(name=name).add(ids,1.,"REPLACE")
    mat,cells = make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(mat)
    assign_atlas(obj,kit.face_materials,None,"gear",cells,[v.co for v in obj.data.vertices])
    obj.data.set_sharp_from_angle(angle=.97)
    obj.parent = rig
    return obj


def royal_badge(rig):
    kit = UnitMesh("Royal bow company · gilt feather pin")
    head = kit.brush("Head")
    # A white cockade and its gilt clasp separate the company from the plain hooded archer.
    a = Vector((-.102,.012,1.686))
    head.plate([a,a+Vector((-.030,-.030,.086)),a+Vector((-.053,.040,.169)),
                a+Vector((-.024,.050,.070))],(.008,0,0),"linen_edge")
    head.rod(a,a+Vector((-.052,.037,.157)),.005,.001,"fitting",4)
    return kit_object(kit,rig)


def prune_weapon(model,steppe):
    """Strip the inherited source bow and its weighted strings, retaining the Eastern field case."""
    remove = {i for i,m in enumerate(model.data.materials) if m.name.startswith("Steppe composite bow")
              or (not steppe and "field quiver and linen string" in m.name)}
    strings = {model.vertex_groups[k].index for k in ("UpperString","LowerString")}
    points = {v.index for v in model.data.vertices if any(g.group in strings for g in v.groups)}
    delete = {p.index for p in model.data.polygons if p.material_index in remove or p.vertices[0] in points}
    edit = bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.delete(edit,geom=[f for f in edit.faces if f.index in delete],context="FACES")
    edit.to_mesh(model.data)
    edit.free()
    model.data.update()


def stroke(brush,stations,material):
    """Faceted oval sections perpendicular to the painted stock or tube."""
    rings = []
    for t,z,w,h in stations:
        center = STOCK+t*FORWARD+z*UP
        rings.append([center+w*cos(2*pi*i/8+pi/8)*SIDE+h*sin(2*pi*i/8+pi/8)*UP for i in range(8)])
    brush.sections(rings,material)


def hip_case(kit,gun):
    bag = kit.brush("Pelvis")
    x = -.22
    levels = ((x,.025,.725,.070,.048),(x,.025,.747,.079,.057),
              (x,.023,.893,.072,.052),(x,.020,.926,.067,.048))
    bag.loft(levels,"hide",8)
    bag.loft(((x,.023,.872,.077,.055),(x,.020,.911,.074,.054)),"belt",8,(False,False))
    if gun:
        bag.jewel((x-.072,.019,.886),(.010,.017,.019),"fitting")
    else:
        for i in (-1,0,1):
            foot=Vector((x+i*.029,.024,.923))
            bag.rod(foot,foot+Vector((i*.007,.006,.067-.008*abs(i))),.009,.006,"linen_edge",4)


def gun_shell(kit):
    carrier = kit.brush("DisplayStock")
    stroke(carrier,[(-.33,-.047,.049,.045),(-.25,-.040,.044,.037),(.14,-.017,.039,.043),
                    (.29,-.011,.045,.037)],"ash")
    stroke(carrier,[(.077,.018,.044,.042),(.13,.027,.058,.059),(.21,.030,.056,.055),
                    (.50,.032,.047,.049),(.59,.032,.058,.061)],"steel")
    for t,w in ((.15,.061),(.42,.053),(.571,.060)):
        stroke(carrier,[(t,.030,w,w),(t+.020,.030,w+.001,w+.001)],"fitting")
    # Flat dark pigment on a solid terminal face; this is an exterior game prop only.
    a = STOCK+.598*FORWARD+.032*UP
    carrier.rod(a,a+.003*FORWARD,.038,.038,"belt",8)
    for t in (-.182,-.153,-.124):
        stroke(carrier,[(t,-.027,.045,.042),(t+.014,-.026,.045,.042)],"hide")


def bow_shell(kit,steppe):
    carrier=kit.brush("DisplayStock")
    stroke(carrier,[(-.30,-.028,.040,.048),(-.23,-.028,.047,.052),(-.10,-.016,.032,.036),
                    (.17,.001,.042,.044),(.351,.0,.049,.039),(.396,.002,.035,.027)],"ash")
    for t in (-.19,.255,.326):
        w=.050 if t>0 else .045
        stroke(carrier,[(t,-.004 if t>0 else -.024,w,.044),(t+.023,-.004 if t>0 else -.024,w,.044)],"fitting")
    hub = STOCK+.347*FORWARD+.034*UP
    center = STOCK+.214*FORWARD+.055*UP
    bones = []
    for side,sgn in (("L",1),("R",-1)):
        beam=kit.brush("Prod."+side)
        root=hub+sgn*.025*SIDE
        points=[]
        outline=((.0,.0,.029),(.115,.008,.032),(.238,-.005,.024),(.343,-.049,.017),(.407,-.112,.009))
        if steppe:
            outline=((.0,.0,.030),(.105,-.015,.036),(.235,-.052,.024),(.326,-.110,.015),(.405,-.087,.009))
        for x,t,width in outline:
            p=root+x*sgn*SIDE+t*FORWARD
            points.append([p+.62*width*UP+width*FORWARD,p-.62*width*UP+width*FORWARD,
                           p-.62*width*UP-width*FORWARD,p+.62*width*UP-width*FORWARD])
        beam.sections(points,"hide" if steppe else "steel")
        tip=sum(points[-1],Vector())/4
        beam.jewel(root.lerp(tip,.76),(.025,.024,.015),"fitting")
        kit.brush("Cord."+side).rod(tip,center,.0064,.0056,"linen_edge",5)
        bones.extend([("Prod."+side,root,tip),("Cord."+side,tip,center)])
    bolt=kit.brush("DisplayBolt")
    bolt.rod(center,center+.42*FORWARD,.008,.007,"ash",5)
    bolt.rod(center+.399*FORWARD,center+.447*FORWARD,.015,.001,"steel",4)
    for orient in (UP,SIDE):
        bolt.plate([center+.014*FORWARD,center+.023*FORWARD+.019*orient,center+.105*FORWARD+.010*orient,
                    center+.111*FORWARD],.005*orient.cross(FORWARD),"linen_edge")
    bones.append(("DisplayBolt",center,center+.42*FORWARD))
    return bones


def field_kit(rig,steppe,gun):
    kit = UnitMesh("Blackened handgonne · iron and walnut" if gun else
                   ("Khanate lamellar crossbow · horn and sinew" if steppe else "Aegis arbalest · steel and oak"))
    if not steppe:
        hip_case(kit,gun)
    if gun:
        gun_shell(kit)
        extras=[]
    else:
        extras=bow_shell(kit,steppe)
    select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones=rig.data.edit_bones
    for name in ("UpperString","LowerString"):
        bones.remove(bones[name])
    main=bones.new("DisplayStock")
    main.head,main.tail,main.parent=STOCK,STOCK+.25*FORWARD,bones["Chest"]
    for name,head,tail in extras:
        bone=bones.new(name)
        bone.head,bone.tail,bone.parent=head,tail,main
    bpy.ops.object.mode_set(mode="OBJECT")
    return kit_object(kit,rig)
