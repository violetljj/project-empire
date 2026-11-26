"""Heraldic ironclad ram and stone-bearer miniatures on the original animation rigs."""

from math import cos, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from gen_siege_art import beam, lily, make_ram, motion, pennant, pin, thread
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh


# Display sRGB pigments of the painted carvings, wool, timber and enameled iron.
PIGMENTS = {
    'oak': ('aa683c', 'wood'), 'darkwood': ('65422e', 'wood'),
    'honey': ('d69a51', 'wood'), 'wheel': ('af7946', 'wood'),
    'wrought': ('68747a', 'armour'), 'gilt': ('e4b15b', 'bronze'),
    'shingle': ('657985', 'armour'), 'plum': ('475a64', 'armour'),
    'oxhide': ('935735', 'leather'), 'rope': ('cdaa71', 'rope'),
    'ink': ('343939', 'leather'), 'trim': ('9f5c39', 'wood'),
    'ivory': ('f2deac', 'marble'), 'stone': ('98a197', 'granite'),
    'crest': ('24796e', 'cloth'), 'chased': ('c2b9a7', 'armour'),
    'enamel': ('387e76', 'leather'), 'edge': ('aa8857', 'bronze'),
}
OPEN = (False, False)


def wheel_ring(b, center, side, profile, tag, segments=16):
    """Sweep a chamfered annulus. Open sector ends avoid hidden internal triangles."""
    x, y, z = center
    for i in range(segments):
        section = []
        for j in (i, i+1):
            a = tau*j/segments
            section.append([(x+side*u, y+r*cos(a), z+r*sin(a)) for u,r in profile])
        b.sections(section, tag, OPEN)


def wheels(mesh, x, front, back, r, solid_faces):
    for station,y in (('Front',front),('Rear',back)):
        for suffix,s in (('L',-1),('R',1)):
            name = 'Wheel'+station+suffix
            b = mesh.brush(name)
            center = (s*x, y, r)
            if solid_faces:
                # The existing solid wheel now shows its six oak cleats and forged tire.
                face = .043
                tread = r+.009
                wheel_ring(b, center, s, [(-.034,r*.95),(-.025,tread),(.035,tread),(.048,r*.95)],
                           'wrought', 12)
            else:
                mesh.bone(name, center, 'Chassis')
                face = .011
                wheel_ring(b, center, s, [(-.031,r*.75),(-.035,r*.94),(.036,r*.94),(.030,r*.75)],
                           'wheel')
                wheel_ring(b, center, s, [(-.035,r*.92),(-.030,r),(.031,r),(.036,r*.92)],
                           'wrought')
            for i in range(6):
                a = tau*i/6
                spoke = [(s*(x+face), y+(u*cos(a)-v*sin(a))*r, r+(u*sin(a)+v*cos(a))*r)
                         for u,v in ((.16,-.105),(.72,-.087),(.88,-.065),(.88,.065),(.55,.082),(.16,.105))]
                if solid_faces:
                    # The rear and bevels are buried in the solid disc.
                    top = [Vector(p)+Vector((s*.007,0,0)) for p in spoke]
                    b.solid(top+[spoke[1],spoke[0],spoke[4],spoke[5]],
                            [(0,1,2,3,4,5),(0,7,6,1),(4,8,9,5)],'darkwood')
                else:
                    b.plate(spoke, (.016,0,0), 'honey')
                b.jewel((s*(x+(.049 if solid_faces else .037)),y+r*.88*cos(a),r+r*.88*sin(a)),
                        (.007,.009,.009), 'edge')
            if not solid_faces:
                b.rod((s*(x-.046),y,r),(s*(x+.045),y,r),.050,.051,'darkwood',9)
                b.rod((s*(x+.045),y,r),(s*(x+.063),y,r),.043,.035,'gilt',9)


def chain_link(b, x, y, z, across):
    # Modeling the oval opening keeps it readable as jewelry on the front gable.
    for i in range(8):
        ends = []
        for j in (i,i+1):
            a = j*tau/8
            ends.append([(x+across[0]*(.017+dr)*cos(a)-across[1]*dt,
                          y+across[1]*(.017+dr)*cos(a)+across[0]*dt,
                          z+(.029+dr)*sin(a)) for dr,dt in ((-.005,0),(0,.005),(.005,0),(0,-.005))])
        b.sections(ends,'wrought',OPEN)


def ironclad(mesh):
    make_ram(mesh)
    roof = mesh.brush('Canopy')
    wheels(mesh,.277,-.233,.292,.152,True)
    for s in (-1,1):
        # Two open louvres beyond the heraldic field cut daylight into the side profile.
        for lo,hi in ((-.320,-.161),(.253,.400)):
            for z in (.452,.527,.585):
                beam(roof,(s*.243,lo,z),(s*.243,hi,z),.030,.025,'oak')
            beam(roof,(s*.247,hi,.446),(s*.247,hi,.587),.030,.032,'edge')
        for y in (-.238,.119,.357):
            def roof_point(h):
                return (s*h,y,.902-.70*h)
            beam(roof,roof_point(.014),roof_point(.361),.030,.015,'wrought')
            for u in (.075,.222,.334):
                roof.jewel(roof_point(u),(.010,.007,.010),'chased')
        # Three real oval links visible fore of the shield, alternating planes.
        for i in range(3):
            chain_link(roof,.109*s,-.339,.550+i*.040,(.84*s, .54 if i%2 else -.54))
        roof.jewel((s*.110,-.339,.659),(.015,.014,.014),'gilt')
        mask = mesh.brush('Mask')
        # Deep curling bronze horns and projecting nostrils enlarge the mask's expression.
        curl = [(s*x,y,z) for x,y,z in ((.065,-.500,.494),(.108,-.468,.532),
                (.153,-.480,.547),(.176,-.524,.528),(.178,-.556,.491),
                (.161,-.555,.466),(.138,-.531,.467),(.135,-.521,.481))]
        thread(mask,curl,[.020,.026,.031,.030,.024,.017,.011,.003],'gilt',7)
        mask.jewel((s*.050,-.659,.414),(.018,.009,.012),'chased')
    # Raised chevron ornament rather than a tile of painted colour on the front escutcheon.
    lily(roof,(0,-.390,.782),(1,0,0),(0,0,1),.087,.103)


def crest_shield(b, side, x, y, top):
    points = [(x,y+v,top+h) for v,h in
              ((-.083,0),(.083,0),(.090,-.056),(.065,-.141),(0,-.180),(-.070,-.135),(-.090,-.054))]
    b.plate(points,(.022,0,0),'edge')
    inset = [(x+side*.014,y+.88*(p[1]-y),top+(p[2]-top)*.88-.010) for p in points]
    b.plate(inset,(.006,0,0),'team')
    lily(b,(x+side*.020,y,top-.074),(0,1,0),(0,0,1),.105,.107)
    pin(b,x+side*.021,y,top-.077,.014)


def stone_cup(b):
    # Tulip-shaped wooden carving; the mottled stone is part of the fixed sculpture.
    cx,cy,cz = 0,-.488,.903
    def section(z,r,w):
        return [(cx+w*cos(tau*j/12),cy+r*sin(tau*j/12),cz+z-.024*sin(tau*j/12))
                for j in range(12)]
    b.sections([section(-.069,.050,.045),section(-.043,.104,.084),
                section(.008,.136,.107),section(.023,.136,.106),
                section(.011,.117,.090),section(-.032,.064,.061)],'oak')
    b.sections([section(.010,.138,.109),section(.025,.137,.109)],'edge',OPEN)
    for side in (-1,1):
        thread(b,[(side*.028,-.386,.855),(side*.075,-.430,.866),
                  (side*.101,-.485,.900),(side*.089,-.555,.923)],
               [.014,.013,.011,.006],'gilt',5)
    levels = [(-.026,.060),(-.002,.090),(.045,.095),(.080,.073),(.097,.042)]
    rings = []
    for i,(height,r) in enumerate(levels):
        ring = []
        for j in range(9):
            a = tau*(j+.25*(i%2))/9
            v = r*(1+.095*sin(3*a+.82))
            ring.append((.005+v*cos(a),cy-.005+v*sin(a)*.86,cz+height+.008*cos(3*a+i)))
        rings.append(ring)
    b.sections(rings,'stone')


def stone_carriage(mesh):
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chassis',(0,0,.165),'Root')
    base = mesh.brush('Chassis')
    wheels(mesh,.258,-.306,.306,.166,False)
    for side in (-1,1):
        x = side*.179
        beam(base,(x,-.432,.179),(x,.433,.179),.090,.100,'darkwood')
        for y in (-.350,.353):
            beam(base,(x,y-.022,.179),(x,y+.022,.179),.094,.105,'wrought')
    for y in (-.305,.306):
        beam(base,(-.258,y,.167),(.258,y,.167),.075,.064,'darkwood')
    for i in range(5):
        x = (i-2)*.071
        beam(base,(x,-.392,.228),(x,.395,.228),.069,.033,'trim' if i%3==1 else 'oak')

    mesh.bone('Crown',(0,.030,.223),'Chassis')
    crown = mesh.brush('Crown')
    for s in (-1,1):
        x = s*.162
        for y in (-.335,.336):
            foot, shoulder = Vector((x,y,.248)),Vector((x,.030,.736))
            beam(crown,foot,shoulder,.082,.093,'oak')
            for f in (.06,.77):
                beam(crown,foot.lerp(shoulder,f),foot.lerp(shoulder,f+.070),.089,.100,'wrought')
                p = foot.lerp(shoulder,f+.035)
                pin(crown,p.x+s*.048,p.y,p.z,.010,'chased')
        beam(crown,(x,-.340,.281),(x,.347,.281),.062,.076,'trim')
        beam(crown,(x,-.153,.489),(x,.174,.489),.047,.057,'honey')
        crest_shield(crown,s,s*.219,.056,.539)
        crown.rod((s*.166,.032,.739),(s*.210,.032,.739),.060,.057,'wrought',10)
        crown.rod((s*.210,.032,.739),(s*.221,.032,.739),.043,.036,'gilt',10)
        crown.jewel((s*.227,.032,.739),(.009,.020,.020),'enamel')
    # A fat skein of coir on a smooth display drum. The terraced flange catches side light.
    crown.rod((-.146,-.249,.309),(.144,-.249,.309),.068,.068,'rope',12)
    for i in range(8):
        x = -.134+i*.036
        crown.rod((x,-.249,.309),(x+.022,-.249,.309),.073,.073,'rope',10,OPEN)
    for s in (-1,1):
        crown.rod((s*.123,-.249,.309),(s*.145,-.249,.309),.080,.085,'darkwood',10)
    mesh.bone('PaintedArm',(0,.032,.746),'Crown')
    arm = mesh.brush('PaintedArm')
    stations = [(-.500,.866,.067,.043),(-.370,.868,.046,.038),(-.16,.819,.041,.041),
                (.032,.748,.052,.048),(.225,.676,.047,.045),(.362,.627,.035,.036)]
    rings = [[(w*dx,y,z+h*dz) for dx,dz in ((-.76,-1),(.76,-1),(1,-.62),(1,.62),
              (.76,1),(-.76,1),(-1,.62),(-1,-.62))] for y,z,w,h in stations]
    arm.sections(rings,'honey')
    for a,c in ((1,2),(3,4),(4,5)):
        for u in (.18,.33):
            low = [Vector(p).lerp(Vector(q),u) for p,q in zip(rings[a],rings[c])]
            high = [Vector(p).lerp(Vector(q),u+.062) for p,q in zip(rings[a],rings[c])]
            for ring in (low,high):
                z_mid = sum(q.z for q in ring)/len(ring)
                for p in ring:
                    p.x *= 1.10
                    p.z += .004 if p.z>z_mid else -.004
            arm.sections([low,high], 'wrought',OPEN)
    stone_cup(arm)
    mesh.bone('Reliquary',(0,.362,.627),'PaintedArm')
    charm = mesh.brush('Reliquary')
    charm.loft([(0,.364,.439,.054,.053),(0,.364,.465,.083,.077),
                (0,.364,.560,.084,.075),(0,.364,.599,.058,.055),(0,.364,.632,.026,.026)],
               'oxhide',8)
    for z,r in ((.459,.083),(.548,.086)):
        charm.loft([(0,.364,z,r,r*.94),(0,.364,z+.017,r,r*.94)],'gilt',8,OPEN)
    mesh.bone('Tassel',(0,-.469,.863),'PaintedArm')
    tassel = mesh.brush('Tassel')
    for s in (-1,1):
        thread(tassel,[(s*.022,-.462,.865),(s*.047,-.453,.818),
                       (s*.060,-.442,.787)],[.009,.008,.004],'rope')
        tassel.jewel((s*.061,-.442,.779),(.008,.008,.015),'gilt')
    pennant(mesh,'Crown',(.156,.064,.722),'PennantFore')


def build(name):
    reset_scene()
    mesh = UnitMesh(name)
    for tag,(code,_) in PIGMENTS.items():
        c = [int(code[i:i+2],16)/255 for i in (0,2,4)]
        rgb = [v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in c]
        mesh.palette[tag] = make_pbr_material('MAT_COACH_'+tag.upper(),(*rgb,1))
    if name=='battering_ram':
        ironclad(mesh)
    else:
        stone_carriage(mesh)
    rig = mesh.assemble()
    obj = next(child for child in rig.children if child.type=='MESH')
    profiles = {key:v[1] for key,v in PIGMENTS.items()} | {'team':'team'}
    finish_pbr(obj,[profiles[k] for k in mesh.face_materials])
    motion(rig,ram=name=='battering_ram')
    return obj


if __name__ == '__main__':
    directory, only = generator_args()
    for name in selected_assets(('battering_ram','mangonel'),only,key=str):
        obj = build(name)
        obj.data.calc_loop_triangles()
        print(f'[blender-gen] {name}: {len(obj.data.loop_triangles)} triangles')
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_skins=True,
                   export_animation_mode='ACTIONS',export_force_sampling=False,
                   export_tangents=True,export_vertex_color='ACTIVE')
