"""Sewn caps, layered armor and hand-bound equipment for the Steppe regiment."""

from math import cos, pi, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

from heraldry import make_decal
from mesh import UV_SURFACE
from unit_mesh import UnitMesh
from units_surface import atlas_surface, colored_texels
from villagers.body import shell
from villagers.workwear_parts import surface_tree


OPEN = (False, False)
FITTED_SABRE = Path(__file__).resolve().parents[1] / "authoring/sources/steppe-sabre/fitted.glb"
SABRE_GRIP_AXIS = Vector((-.445,-.21,.87)).normalized()
SWATCH = {
    "felt": ("quilt", "8a7553"), "linen": ("cloth", "aaa285"),
    "fur": ("fur", "6c5340"), "hide": ("leather", "65513e"),
    "wood": ("wood", "a27c53"), "bronze": ("bronze", "a68860"),
    "iron": ("armour", "9ea29a"), "edge": ("armour", "d6dbcd"),
    "wrap": ("cloth", "bcb192"), "wicker": ("wood", "b69d74"),
    "plate": ("armour", "827265"), "handle": ("leather", "716252"),
}


def hat(kit, role):
    head = kit.brush("Head")
    steel = role == "shield_swordsman"
    archer = role == "archer"
    base = 1.686 if archer else 1.680
    top = 1.818 if archer else 1.843 if steel else 1.830
    tail = .072 if archer else .044 if steel else .058
    sides = 16 if steel else 20
    profile = [(0,.032,base,.096,.109), (0,.031,base+.024,.095,.110),
               (0,.039,1.747,.084,.096), (-.004,tail-.006,top-.026,.058,.067),
               (-.012,tail,top-.006,.027,.034), (-.013,tail+.002,top,.011,.015)]
    if steel:
        del profile[4]
    crown = [[(x+w*cos(a), y+d*sin(a), z + .034*max(0,-sin(a))*(1-row/(len(profile)-1))**2)
              for a in (tau*i/sides for i in range(sides))]
             for row,(x,y,z,w,d) in enumerate(profile)]
    head.sections(crown,"iron" if steel else "linen" if archer else "felt",(False,True))
    rim = []
    for width, depth, z_bias in ((.095,.111,.020),(.108,.125,.004),(.095,.114,-.013)):
        rim.append([(width * cos(a), .031 + depth * sin(a),
                     base+z_bias + .043*max(0,-sin(a)) + .004*cos(5*a+.4))
                    for a in (tau*i/sides for i in range(sides))])
    head.sections(rim, "fur" if not steel else "hide", OPEN)
    head.sections((rim[-1],rim[0]),"hide",OPEN)
    if steel:
        count = 14
        curtain = []
        for row, (z,w,d) in enumerate(((1.687,.098,.112),(1.639,.093,.106),
                                       (1.588,.091,.105),(1.564,.090,.093))):
            ring = []
            for i in range(count):
                a = -.48+(pi+.96)*i/(count-1)
                ripple = .0038*sin(12*a+.28*row)
                ring.append(((w+ripple)*cos(a), .028+(d+ripple)*sin(a),
                             z+.021*(abs(cos(a))**3)*(row/3)))
            curtain.append(ring)
        # Sew the back and side flaps as one curved sheet under the leather rim.
        head.solid([point for row in curtain for point in row],
                   [(r*count+i,r*count+i+1,(r+1)*count+i+1,(r+1)*count+i)
                    for r in range(3) for i in range(count-1)], "hide")
        for a in (-.55,-1.05,-1.64,-2.22,-2.68):
            z=base+.005+.043*max(0,-sin(a))
            head.jewel((.104*cos(a),.031+.122*sin(a),z),(.008,.007,.007),"bronze")
    else:
        # A short folded ear flap follows the sides and leaves the whole face open.
        for sign in (-1,1):
            head.plate([(sign*.104,.024,base+.005),(sign*.103,.085,base+.006),
                        (sign*.085,.078,base-.056),(sign*.089,.029,base-.061)],
                       (sign*.007,.002,0),"fur")


def lamellar(kit, coat):
    tree = surface_tree(coat)
    chest = kit.brush("Chest")
    shafts = {}
    columns = 18
    for row,z in enumerate((1.393,1.330,1.268,1.206,1.148)):
        bands = []
        for down, rise in ((0,.017),(.049,.026),(.067,.013)):
            ring = []
            for i in range(columns):
                a = tau*i/columns
                direction = Vector((sin(a),-cos(a),0))
                # The breast dips at the wrap collar. Side and back cover remain continuous.
                neckline = .030*max(0,cos(a+.29))**4 if row==0 else 0
                origin = Vector((0,.028,z-down-neckline + .004*cos(2*a)))
                p,_,_,_ = tree.ray_cast(origin + direction*.48,-direction,.48)
                ring.append(p+direction*(rise + .002*cos(5*a)))
            bands.append(ring)
        start = len(kit.faces)
        chest.sections(bands,"plate",OPEN)
        shafts.update(radial_uv(kit,start,columns,len(bands)))
    # Two over-shoulder leather carriers stitch the body arrays to the top band.
    for sign in (-1,1):
        x=sign*.128
        strap = [(x,-.131,1.364),(x,-.100,1.432),(x,-.046,1.493),
                 (x,.048,1.499),(x,.104,1.465),(x,.155,1.369)]
        width = .023
        points=[(px+dx,y,z) for px,y,z in strap for dx in (-width,width)]
        chest.solid(points,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(strap)-1)],"hide")
        chest.jewel((x,-.140,1.375),(.012,.008,.013),"bronze")
    return shafts


def hand_palm(body, side, advance=0):
    bones = body.parent.data.bones
    wrist = bones[f"Hand.{side}"].head_local
    fingers = bones[f"Fingers.{side}"].head_local
    thumb = bones[f"Thumb.{side}"].head_local
    center = wrist.lerp(fingers,.50).lerp(thumb,.39)
    return center + (fingers-wrist).normalized()*advance + Vector((0,-.008,0))


def grip_centers(body, role):
    left = hand_palm(body,"L",.028 if role=="archer" else 0)
    right = hand_palm(body,"R",{"spearman":.017,"shield_swordsman":.034,"archer":0}[role])
    return left,right


def spear(kit, palm):
    grip = kit.brush("Hand.R")
    axis = Vector((.10,-.23,.98)).normalized()
    base = palm-axis*.709
    socket = palm+axis*1.088
    grip.rod(base,socket,.019,.015,"wood",9)
    grip.rod(base,base+axis*.084,.022,.016,"iron",8)
    grip.rod(palm-axis*.072,palm+axis*.084,.026,.021,"hide",10)
    grip.rod(socket-axis*.084,socket+axis*.083,.026,.019,"iron",8)
    right=Vector((1,0,0))
    face=axis.cross(right)
    start=len(kit.faces)
    rows=[]
    for z,width,depth in ((.018,.017,.009),(.092,.034,.014),(.169,.022,.009),(.264,.002,.002)):
        tip = socket+axis*z
        rows.append([tip-right*width,tip+face*depth,tip+right*width,tip-face*depth])
    grip.sections(rows,"iron",(False,True))
    for row in range(3):
        kit.face_materials[start+4*row+1] = "edge"


def fitted_sabre(palm):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(FITTED_SABRE))
    blade = next(obj for obj in bpy.context.scene.objects if obj not in before and obj.type == "MESH")
    # This authored prop's local origin is the center of its round grip.
    blade.data.transform(Matrix.Translation(palm) @ blade.matrix_world)
    blade.matrix_world = Matrix.Identity(4)
    blade.data.uv_layers[0].name = UV_SURFACE
    blade.vertex_groups.new(name="Hand.R").add(list(range(len(blade.data.vertices))),1,"REPLACE")
    return blade


def shield(kit, body, palm):
    grip = kit.brush("Hand.L")
    normal=Vector((.22,-.975,.016)).normalized()
    right=Vector((.975,.22,0)).normalized()
    upright=right.cross(normal)*-1
    center=palm + normal*.069 + right*.018 + upright*.044
    radius=.281
    count=24
    curves=[]
    for spread,depth in ((.07,.034),(.65,.022),(.941,.009),(1,0),(.982,-.024)):
        curves.append([center+spread*radius*(cos(a)*right+sin(a)*upright)+depth*normal
                       for a in (tau*i/count for i in range(count))])
    start=len(kit.faces)
    grip.sections(curves,"wicker",(True,True))
    for i in range(start+1+2*count,start+1+4*count):
        kit.face_materials[i]="hide"
    charts = {}
    for i in range(start,len(kit.faces)):
        values = [(kit.vertices[j]-center) / (2*radius) for j in kit.faces[i]]
        charts[i]=[(.5+v.dot(right),.5+v.dot(upright)) for v in values]
    grip.rod(center+normal*.021,center+normal*.068,.060,.036,"iron",14)
    grip.rod(palm-right*.061,palm+right*.080,.019,.020,"handle",8)
    for direction in (-1,1):
        endpoint=palm+right*.063*direction
        grip.rod(endpoint,endpoint+normal*.049,.017,.018,"hide",6,OPEN)
    shield_forearm_loop(grip, body, center, normal)
    for i in range(8):
        a=tau*i/8
        peg=center + .247*(cos(a)*right+sin(a)*upright) + normal*.016
        grip.jewel(peg,(.009,.006,.009),"bronze")
    return charts, (center, right, upright, normal)


def shield_forearm_loop(grip, body, center, normal):
    arm=body.parent.data.bones
    fore, wrist = (arm[f"{name}.L"].head_local for name in ("Fore","Hand"))
    across=(wrist-fore).normalized()
    top=normal.cross(across).normalized()
    seat=wrist.lerp(fore,.28)
    center_depth=(center-seat).dot(normal) - .023
    ends = [seat+normal*center_depth + top*.073*direction for direction in (-1,1)]
    path = [ends[0],seat-top*.077,seat-top*.058-normal*.048,
            seat-normal*.067,seat+top*.058-normal*.048,seat+top*.077,ends[1]]
    rows=[]
    for point in path:
        rows.append([point+u*across+v*normal for u,v in ((-.024,-.004),(.024,-.004),(.024,.004),(-.024,.004))])
    grip.sections(rows,"hide")


def shield_mark(center,right,upright,normal,scratch):
    space=.071
    middle = center + .135*upright + .040*normal
    points=[middle+space*(a*right+b*upright) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    obj=shell("Steppe · woven shield tamga",points,[(0,1,2,3)],bone="Hand.L")
    obj.data.materials.append(make_decal("steppe_nomad",scratch/"shield-tamga.png"))
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for i,p in enumerate(((0,0),(1,0),(1,1),(0,1))):
        uv.data[i].uv=p
    return obj


def archery_kit(kit, palm):
    direction = Vector((.78,.63,.055)).normalized()
    upper = palm + .111*direction + Vector((0,0,.537))
    lower = palm + .120*direction + Vector((0,0,-.503))
    # Two straight halves stay connected at the shared midpoint as the existing shot draws.
    center = (upper+lower)*.5
    for name, tip in (("UpperString",upper), ("LowerString",lower)):
        kit.brush(name).rod(tip,center,.0045,.0043,"wrap",5)

    chest=kit.brush("Chest")
    lower=Vector((-.158,.153,1.031))
    mouth=Vector((-.239,.199,1.582))
    axis=(mouth-lower).normalized()
    chest.rod(lower,mouth,.056,.076,"hide",12,(True,False))
    chest.rod(mouth-axis*.057,mouth,.078,.081,"bronze",12,OPEN)
    chest.rod(mouth-axis*.006,mouth-axis*.025,.080,.067,"hide",12,(False,True))
    chest.rod(lower,lower+axis*.064,.059,.059,"bronze",10,OPEN)
    for i,(x,y,z) in enumerate(((-.042,-.02,.17),(.007,.028,.227),(.031,-.028,.141),(-.008,-.049,.197))):
        tip=mouth+Vector((x,y,z))
        arrow=(tip-lower).normalized()
        chest.rod(tip-arrow*.32,tip,.0075,.006,"wood",5)
        chest.plate([tip-arrow*.107,tip-Vector((.023,0,.042)),tip+Vector((-.022,.002,-.013)),tip-arrow*.012],
                    (0,.005,0),"wrap" if i%2==0 else "felt")
    chest.rod((-.192,.170,1.328),(-.139,.057,1.433),.018,.022,"hide",6,OPEN)
    return upper,lower,center


def radial_uv(kit, start, columns, rows):
    first=min(kit.faces[start])
    result={}
    for i in range(start,len(kit.faces)):
        region=[divmod(j-first,columns) for j in kit.faces[i]]
        seam=max(col for _,col in region)-min(col for _,col in region)>1
        result[i]=[(1 if seam and col==0 else col/columns, 1-row/(rows-1)) for row,col in region]
    return result


def stitched_surface(kind, size):
    pixels=[np.ones((size,size,4),np.float32) for _ in range(3)]
    for dst,src in zip(pixels,colored_texels(*SWATCH[kind],size),strict=True):
        dst[...,:3]=src
    t=(np.arange(size)+.5)/size
    u,v=np.meshgrid(t,t)
    if kind=="wicker":
        radius=np.hypot(2*u-1,2*v-1)
        arc=np.arctan2(2*u-1,2*v-1)
        turns=(21*radius+.072*np.sin(12*arc))
        spokes=.5+.5*np.cos(31*arc+pi*np.floor(turns))
        rib=np.sin(tau*turns)
        relief=.97+.18*rib-.19*(.52+.48*rib)*spokes
        pixels[0][...,:3]*=relief[...,None]
        pixels[2][...,0]=np.clip(.80+.17*relief,0,1)
        normal_from_relief(pixels[1],relief,2.2)
    if kind == "edge":
        pixels[2][...,1] = np.maximum(pixels[2][...,1], .56)
        pixels[2][...,2] *= .71
    if kind == "handle":
        seam = np.exp(-(((v*20.2 + .26*u)%1-.14)/.13)**2)
        pixels[0][...,:3] *= (.83 + .31*seam)[...,None]
        pixels[2][...,1] -= .17*seam
        normal_from_relief(pixels[1], seam, 1.12)
    if kind=="plate":
        column=(u*24+.08*np.sin(tau*v))%1
        groove=np.exp(-((column-.015)/.054)**2)+np.exp(-((column-.98)/.053)**2)
        bottom=np.exp(-((v-.209)/.099)**2)
        cast=.72+.18*(.5+.5*np.sin(pi*column))+.15*bottom-.33*groove
        laces=sum(np.exp(-((column-x)/.12)**4)*np.exp(-((v-.68+.10*(column-x))/.053)**4)
                  for x in (.29,.66))
        pixels[0][...,:3]=np.clip(pixels[0][...,:3]*cast[...,None] + .13*laces[...,None]*(1,.79,.53),0,1)
        pixels[2][...,0]=np.clip(.93-.15*groove-.13*(1-v)**4,0,1)
        pixels[2][...,1]=np.clip(.58-.29*bottom+.14*laces,.32,.83)
        normal_from_relief(pixels[1],cast+.17*laces,2.0)
    return pixels


def normal_from_relief(pixels,height,strength):
    dy,dx=np.gradient(height)
    vector=np.stack((-dx*strength,-dy*strength,np.ones_like(dx)),axis=-1)
    vector /= np.linalg.norm(vector,axis=-1,keepdims=True)
    pixels[...,:3]=.50*pixels[...,:3]+.50*(.5+.5*vector)


def paint(kit, obj, charts):
    labels=tuple(sorted(set(kit.face_materials)))
    across=4
    cell=160
    steps=4
    size=across*cell
    pixels=[np.ones((size,size,4),np.float32) for _ in range(3)]
    tiles={}
    for i,tag in enumerate(labels):
        x,y=(i%across)*cell,(i//across)*cell
        for atlas,swatch in zip(pixels,stitched_surface(tag,cell-steps*2),strict=True):
            atlas[y:y+cell,x:x+cell]=np.pad(swatch,((steps,steps),(steps,steps),(0,0)),mode="edge")
        tiles[tag]=(x,y)
    obj.data.materials.append(atlas_surface("Steppe field kit_equipment",pixels,metal=True))
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for face,tag in zip(obj.data.polygons,kit.face_materials,strict=True):
        left,bottom=tiles[tag]
        coords=charts.get(face.index)
        if coords is None:
            points=[obj.data.vertices[i].co for i in face.vertices]
            coords=[(.05+.89*(((p.x+.52)*.51+(p.y+.28)*.14)%1),.04+.91*((p.z*.39)%1)) for p in points]
        for loop,(u,v) in zip(face.loop_indices,coords,strict=True):
            uv.data[loop].uv=((left+steps+.5+(cell-steps*2-1)*u)/size,
                             (bottom+steps+.5+(cell-steps*2-1)*v)/size)
        face.use_smooth=tag not in ("plate","edge")


def field_kit(body, coat, role, palms):
    kit=UnitMesh("Steppe headgear and field fittings")
    hat(kit,role)
    charts={}
    mark=None
    string=None
    left,right = palms
    if role=="spearman":
        spear(kit,right)
    elif role=="archer":
        string=archery_kit(kit,left)
    else:
        charts.update(lamellar(kit,coat))
        shield_charts,mark=shield(kit,body,left)
        charts.update(shield_charts)
    result=shell(kit.name,kit.vertices,kit.faces)
    for bone,indices in kit.groups.items():
        result.vertex_groups.new(name=bone).add(indices,1,"REPLACE")
    paint(kit,result,charts)
    return result,mark,string
