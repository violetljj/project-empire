"""M15 painted and articulated siege miniatures, facing Blender -Y."""

from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

import m9b_siege_helpers as old
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_siege_art import beam, thread
from gen_wave5_carriages import pigment
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh


# Kiln-dark iron, bright chasing and oak have visibly different responses to the same light.
PAINT = old.PAINT | {
    'iron': ('67707b', 'cast_iron'), 'blackiron': ('484954', 'cast_iron'),
    'steel': ('a2a7b1', 'steel'), 'pewter': ('bab1a2', 'steel'),
    'turned': ('bc924f', 'gilt_bronze'), 'cast_edge': ('e2b96f', 'gilt_bronze'),
    'gilt': ('e0b664', 'gold'), 'bronze': ('b68953', 'gilt_bronze'),
    'silk_gold': ('e4c385', 'silk'), 'velvet': ('323138', 'leather'),
}


def wheel_furniture(mesh):
    """Concentric iron tire, wheelwright's nailheads and a repoussé rosette on each hub."""
    for joint, (center, _) in mesh.bones.items():
        if not joint.startswith('Wheel'):
            continue
        r = center.z
        side = 1 if center.x > 0 else -1
        b = mesh.brush(joint)
        skin = max(side*(mesh.vertices[i].x-center.x) for i in mesh.groups[joint]
                   if abs(mesh.vertices[i].z-center.z) > .50*r)

        def polar(t, rad, dx):
            return (center.x+side*(skin+dx*r), center.y+rad*r*cos(t), center.z+rad*r*sin(t))

        # Rolled lips and the dark iron field between them share chamfered edge loops.
        for inner, outer, tag in ((.915,.985,'blackiron'),(.901,.921,'cast_edge')):
            rings = [[polar(tau*j/36, radius, depth) for j in range(36)] for radius, depth in
                     ((inner,-.04),(inner,.004),(inner+.004,.014),(outer-.003,.014),(outer,.004))]
            b.sections(rings, tag, (False,False))
        for j in range(12):
            t = tau*j/12
            b.rod(polar(t,.950,.013), polar(t,.950,.032), .023*r, .016*r, 'steel', 7)
        for j in range(8):
            t = tau*j/8
            rings = [[polar(t + width*sin(a), dist + width*.27*cos(a), dx)
                      for a in (0,pi/2,pi,3*pi/2)]
                     for dist,width,dx in ((.14,.045,.06),(.25,.13,.105),(.36,.025,.013))]
            b.sections(rings,'gilt')


def enamel_shield(b, center, horizontal, width, height):
    """Domed enamel escutcheon with an inset field, gilt piping and a raised lily."""
    p, u, up = Vector(center), Vector(horizontal), Vector((0,0,1))
    normal = u.cross(up).normalized()
    outline = [(-.52,.50),(-.30,.44),(0,.50),(.30,.44),(.52,.50),(.47,-.09),
               (.32,-.35),(0,-.56),(-.32,-.35),(-.47,-.09)]
    def ring(scale, lift):
        return [p + x*width*scale*u + z*height*scale*up + lift*normal for x,z in outline]
    b.sections([ring(1,0),ring(1,.005),ring(.90,.009)],'gilt')
    b.sections([ring(.90,.009),ring(.84,.012),ring(.27,.017)],'team')
    old.lily(b,p+normal*.019,u,up,width*.64,height*.67)
    for x,z in (outline[0],outline[4],outline[7]):
        old.boss(b,p+u*x*width*.93+up*z*height*.93+normal*.007,.0045,'gilt',normal)


def build_ram(mesh):
    old.ram(mesh)
    roof, head = mesh.brush('Gallery'), mesh.brush('RamBeam')
    for index in mesh.groups['RamBeam']:
        v = mesh.vertices[index]
        t = min(1,max(0,(-v.y-.49)/.06))
        v.x *= 1+.33*t
        v.z += (.037+(v.z-.35)*.3)*t
    for sign in (-1,1):
        for row in range(3):
            for col in range(8):
                y = -.497+col*.13
                x = .259-row*.084
                def tin(u,v):
                    return (sign*u,v,.812-.91*u+.005*row)
                roof.plate([tin(x,y),tin(x,y+.127),tin(max(0,x-.088),y+.127),
                            tin(max(0,x-.088),y)],(0,0,.010),'blackiron' if (col+row)%4 else 'iron')
                for dy in (.012,.114):
                    old.boss(roof,tin(x-.010,y+dy),.006,'pewter',(sign*.69,0,.76))
        for y in (-.519,.548):
            beam(roof,(0,y,.829),(sign*.265,y,.574),.030,.023,'bronze')
        for y in (-.322,.016,.355):
            enamel_shield(roof,(sign*.220,y,.427),(0,sign,0),.166,.208)
        for j in range(12):
            y=-.498+j*.087
            path=[(sign*.249,y+i*.087/12,.560-.032*sin(pi*i/12)) for i in range(13)]
            roof.plate([(sign*.249,y,.572),(sign*.249,y+.087,.572),*reversed(path)],
                       (sign*.003,0,0),'team')
            old.thread(roof,path,[.004]*len(path),'gilt',7)
        # Turned horn ridges and brow sit on the moving mask, including its outer spiral.
        pts=[]; radii=[]
        for i in range(48):
            t=i/47; a=-.15+1.78*pi*t; r=.083*(1-.70*t)
            pts.append((sign*(.080+.103*sin(pi*t*.55)), -.604+r*sin(a),.422+r*cos(a)))
            radii.append(.033*(1-.91*t)*(1+.07*cos(t*14*tau)))
        old.thread(head,pts,radii,'gilt',18)
        for i in range(2,43,3):
            old.thread(head,pts[i:i+2],[radii[i]*1.035,radii[i+1]*1.035],'bronze',16)
        old.ball(head,(sign*.072,-.645,.411),(.016,.012,.011),'pewter',12)
    for i in range(8):
        y=-.502+i*.131
        beam(roof,(0,y,.835),(0,y+.129,.835),.045,.025,'iron')
    for y in (-.519,.548):
        roof.plate([(-.228,y,.590),(.228,y,.590),(0,y,.804)],(0,.011,0),'honey')
        old.lily(roof,(0,y+(.008 if y>0 else -.008),.651),(1,0,0),(0,0,1),.187,.124)


def build_springald(mesh):
    old.springald(mesh)
    mesh.brush('Bolt').solid([(0,-.572,.352),(-.045,-.473,.352),(0,-.435,.352),
                              (.045,-.473,.352),(0,-.483,.368),(0,-.483,.345)],
                             [(i,(i+1)%4,p) for i in range(4) for p in (4,5)],'gilt')
    ch, stock = mesh.brush('Chassis'), mesh.brush('Stock')
    for sign in (-1,1):
        side = mesh.brush('Limb'+('L' if sign<0 else 'R'))
        enamel_shield(ch,(sign*.191,.013,.220),(0,sign,0),.238,.147)
        enamel_shield(stock,(sign*.118,-.127,.281),(1,0,0),.121,.130)
        # Raised corded surfaces and stitched bronze capstones catch light at game zoom.
        for j in range(6):
            pts=[]
            for i in range(62):
                t=i/61; a=t*tau*2.1+j*tau/6
                pts.append((sign*.109+.042*cos(a),-.058+.042*sin(a),.255+.192*t))
            old.thread(stock,pts,[.0053]*len(pts),'flax',7)
        for z in (.248,.449):
            stock.rod((sign*.109,-.058,z),(sign*.109,-.058,z+.014),.049,.048,'gilt',20)
        # A cast acanthus curl on the outside of each cheek replaces the flat field silhouette.
        pts=[(sign*(.155+.084*t),-.047+.29*t,.367+.165*t+.033*sin(t*tau))
             for t in [i/30 for i in range(31)]]
        old.thread(side,pts,[.032*(1-i/39) for i in range(31)],'bronze',16)
        old.thread(side,[(x+sign*.020,y,z+.009) for x,y,z in pts],
                   [.0038]*len(pts),'gilt',6)
        for j in range(7):
            x,y,z=pts[3+j*3]
            side.plate([(x+sign*.026,y-.014,z),(x+sign*.029,y+.005,z+.019),
                        (x+sign*.025,y+.024,z+.021),(x+sign*.026,y+.006,z+.004)],(.002,0,0),'gilt')
        for i in range(9):
            a=tau*i/9; x=sign*.211
            pos=(x,-.04+.047*cos(a),.354+.047*sin(a))
            old.ball(side,pos,(.008,.012,.012),'gilt',10)
        old.boss(side,(sign*.212,-.04,.354),.026,'bronze',(sign,0,0))

def rose_pin(b, x, y, z, sign, r):
    """A bronze flower on the outward face of a timber or chest."""
    for i in range(8):
        a = tau*i/8
        b.jewel((x,y+r*.58*cos(a),z+r*.58*sin(a)), (r*.43,r*.36,r*.36),'gilt')
    old.ball(b,(x+sign*r*.18,y,z),(r*.44,r*.48,r*.48),'bronze',12)


def thrower_deck(mesh, tall):
    b = mesh.brush('Chassis')
    fore,aft,level = (-.46,.50,.163) if tall else (-.43,.42,.187)
    for i in range(7):
        x = (i-3)*.050
        beam(b,(x,fore,level),(x,aft,level),.048,.021,('quarter','oak','honey')[i%3])
    for sign in (-1,1):
        x = sign*(.259 if tall else .246)
        for y in (fore,0,aft):
            rose_pin(b,x,y,level+.033,sign,.026)


def build_mangonel(mesh):
    old.thrower(mesh,False)
    # Recut the original boarded wheels as open spoke wheels; reuse the same animated axles.
    wheels = {name: mesh.bones[name][0] for name in mesh.groups if name.startswith('Wheel')}
    discard = {i for name in wheels for i in mesh.groups.pop(name)}
    remap = {i:j for j,i in enumerate(i for i in range(len(mesh.vertices)) if i not in discard)}
    panels = [(tuple(remap[i] for i in face),tag) for face,tag in zip(mesh.faces,mesh.face_materials)
              if face[0] not in discard]
    mesh.faces, mesh.face_materials = map(list,zip(*panels))
    mesh.vertices = [mesh.vertices[i] for i in remap]
    mesh.groups = {name:[remap[i] for i in group] for name,group in mesh.groups.items()}
    for name,(x,y,r) in wheels.items():
        old.wheel(mesh,name,x,y,r,r*.16,True)
    thrower_deck(mesh,False)
    crown,arm,cup = (mesh.brush(part) for part in ('Crown','Arm','Sling'))
    for sign in (-1,1):
        # Three interleaved strands give the ceremonial rope roundel its twisted nap.
        for strand in range(3):
            path = []
            for j in range(96):
                t=j/95; a=t*tau*3.35; twist=a*7.0+strand*tau/3
                r=.009+.110*t+.0041*cos(twist)
                path.append((sign*(.202+.0041*sin(twist)), -.083+r*cos(a),.396+r*sin(a)))
            old.thread(crown,path,[.0044]*len(path),'flax' if strand!=1 else 'lightwood',6)
    for j in range(7):
        t=j/7
        y=-.075+t*.54; z=.538+t*.143
        beam(arm,(0,y,z+.041*(1-t)),(0,y+.067,z+.056*(1-t)+.006),.115-.062*t,.017,'bronze')
        for s in (-1,1):
            old.ball(arm,(s*(.045-.025*t),y+.012,z+.050*(1-t)+.006),(.006,)*3,'gilt',8)
    p=mesh.bones['Sling'][0]
    cup.loft([(0,p.y,p.z-.031,.042,.047),(0,p.y,p.z+.004,.093,.116),
              (0,p.y,p.z+.058,.101,.125),(0,p.y,p.z+.064,.099,.124),
              (0,p.y,p.z+.061,.092,.115)],'bronze',40)
    old.ball(cup,(0,p.y,p.z+.056),(.081,.099,.084),'stone',30)
    for i in range(24):
        a=i*tau/24
        old.ball(cup,(.098*cos(a),p.y+.121*sin(a),p.z+.052),(.0045,)*3,'gilt',8)
    basket=mesh.brush('Chassis')
    for row in range(6):
        path=[(.124*cos(a),.275+.106*sin(a),.214+row*.012+.003*cos(15*a))
              for a in [tau*j/60 for j in range(61)]]
        old.thread(basket,path,[.008]*len(path),('flax','honey')[row%2],6)
    for x,y,z in ((-.049,.250,.267),(.045,.245,.267),(0,.315,.276),(-.005,.266,.318)):
        old.ball(basket,(x,y,z),(.055,.052,.053),'stone',19)


def build_trebuchet(mesh):
    old.thrower(mesh,True)
    thrower_deck(mesh,True)
    wheel=mesh.brush('Drum'); y,z=.125,.425
    offset=Vector((0,y,z))-mesh.bones['Drum'][0]
    for vi in mesh.groups['Drum']:
        mesh.vertices[vi]+=offset
    for sign in (-1,1):
        x=sign*.145
        for dx in (-.039,.039):
            rim=[(x+dx+w,y+r,z) for w,r in
                 ((-.009,.202),(-.012,.217),(-.009,.242),(.008,.242),(.012,.221),(.009,.202))]
            # Sweep each short section separately so both the inner and outer normals face out.
            for j in range(48):
                rings=[[(u,y+(v-y)*cos(t)-(h-z)*sin(t),z+(v-y)*sin(t)+(h-z)*cos(t))
                        for u,v,h in rim] for t in (tau*j/48,tau*(j+1)/48)]
                wheel.sections(rings,'bronze' if j%6==0 else 'honey',(False,False))
        for j in range(26):
            a=tau*j/26
            start=(x-.040,y+.206*cos(a),z+.206*sin(a)); end=(x+.040,start[1],start[2])
            wheel.rod(start,end,.012,.012,'quarter',8)
            if j%2==0:
                wheel.rod((x,y,z),(x,y+.210*cos(a),z+.210*sin(a)),.012,.017,'oak',8)
                rose_pin(wheel,x+sign*.050,y+.222*cos(a),z+.222*sin(a),sign,.013)
        wheel.rod((x-.055,y,z),(x+.055,y,z),.046,.046,'iron',22)
        rose_pin(wheel,x+sign*.060,y,z,sign,.032)
    # Put the decorative wheel axle at its own animation pivot.
    mesh.bones['Drum']=(Vector((0,y,z)),mesh.bones['Drum'][1])
    chest=mesh.brush('Counterweight'); p=mesh.bones['Counterweight'][0]
    for s in (-1,1):
        for j in range(6):
            yy=p.y-.082+(j+.5)*.027
            beam(chest,(s*.125,yy,p.z-.324),(s*.125,yy,p.z-.138),.025,.007,'saddle')
        rose_pin(chest,s*.139,p.y,p.z-.226,s,.063)
    crown=mesh.brush('Crown')
    for s in (-1,1):
        for foot_y in (-.431,.482):
            foot=Vector((s*.203,foot_y,.193)); apex=Vector((s*.105,-.145,1.05))
            for fillet in (-1,1):
                path=[]
                for j in range(54):
                    t=.08+.82*j/53; p=foot.lerp(apex,t)
                    path.append((p.x+s*.034,p.y+fillet*.014*cos(10*pi*t),p.z))
                old.thread(crown,path,[.0035]*len(path),'gilt',6)
        for z,w in ((1.04,.039),(1.076,.026),(1.115,.011)):
            crown.loft([(s*.115,-.145,z,w,w),(s*.115,-.145,z+.035,w*.52,w*.52)],'gilt',16)

def bell_shell(b, heel, face, radius, sides):
    """Turned display casting with a solid, shaded end and stepped decorative collars."""
    heel, face = Vector(heel), Vector(face)
    axis = (face-heel).normalized()
    u = Vector((1,0,0))
    u = (u-axis*u.dot(axis)).normalized()
    v = axis.cross(u)
    def point(t, r, angle):
        return heel.lerp(face,t) + radius*r*(u*cos(angle)+v*sin(angle))
    rows = [(0,.59,'bronze'),(.035,.73,'gilt'),(.065,.78,'cast_edge'),(.095,.72,'bronze'),
            (.23,.79,'bronze'),(.28,.81,'iron'),(.285,.85,'gilt'),(.32,.86,'gilt'),
            (.328,.80,'bronze'),(.51,.79,'bronze'),(.53,.82,'cast_edge'),(.55,.82,'gilt'),
            (.565,.80,'bronze'),(.73,.84,'bronze'),(.76,.90,'gilt'),(.79,.88,'cast_edge'),
            (.82,.89,'bronze'),(.91,.96,'bronze'),(.94,1,'gilt'),(.987,1,'cast_edge'),
            (1,.96,'gilt'),(1,.81,'bronze'),(.961,.77,'blackiron')]
    loops = [[point(t,r,tau*j/sides) for j in range(sides)] for t,r,_ in rows]
    for i,(_,_,tag) in enumerate(rows[1:]):
        b.sections(loops[i:i+2],tag,(i==0,False))
    b.solid(loops[-1],[tuple(range(sides))],'velvet')
    return point


def parade_pennant(mesh, at, size):
    x,y,z = at
    mast = mesh.brush('Chassis')
    mast.rod((x,y,z),(x,y,z+size),.010,.006,'darkwood',12)
    old.ball(mast,(x,y,z+size),(.016,.016,.022),'gilt',12)
    p = old.joint(mesh,'FlagParade',(x,y,z+size-.02),'Chassis')
    rows = []
    for i in range(17):
        t = i/16
        h = size*(.26-.07*t)
        top = z+size-.024-.014*sin(pi*t)
        rows.append([(x+.022*sin(t*6),y+.53*size*t,top-h*j/4+
                      (.052*t**4 if j==2 else 0)) for j in range(5)])
    for j in range(4):
        pts=[v for row in rows for v in row[j:j+2]]
        p.solid(pts,[(2*i,2*i+2,2*i+3,2*i+1) for i in range(16)],'silk_gold' if j==0 else 'team')


def build_bombard(mesh):
    ch, deck = old.cart(mesh,.244,(-.085,),(.194,),(-.226,.39))
    for sign in (-1,1):
        x = sign*.156
        outline=[(x,-.24,.17),(x,-.24,.266),(x,-.12,.31),(x,.07,.29),(x,.43,.105),(x,.43,.04),(x,.33,.045)]
        ch.plate(outline,(.043,0,0),'oak')
        for i in range(9):
            y=-.215+.075*i
            old.boss(ch,(x+.023*sign,y,min(.25,.071+(.43-y)*.43)),.012,'iron')
    for j in range(5):
        x=(j-2)*.059
        beam(ch,(x,.08,.18),(x,.414,.075),.056,.039,'honey' if j%2 else 'quarter')
    tube=old.joint(mesh,'Tube',(0,0,.339),'Chassis')
    point=bell_shell(tube,(0,.219,.34),(0,-.36,.469),.174,72)
    for sign in (-1,1):
        x=sign*.158
        ch.plate([(x,-.12,.26),(x,-.085,.401),(x,.02,.394),(x,.065,.261)],(.038,0,0),'oak')
        tube.rod((sign*.105,-.045,.376),(sign*.185,-.045,.376),.038,.036,'bronze',32)
        old.boss(tube,(sign*.187,-.045,.376),.026,'cast_edge',(sign,0,0))
    ch.plate([(-.055,.07,.252),(-.055,.163,.268),(-.055,.070,.314)],(.110,0,0),'honey')
    from gen_siege_art import thread
    for t,r in ((.10,.741),(.49,.795),(.69,.848),(.961,1.004)):
        for sign in (-1,1):
            path=[point(t+sign*.009*sin(j*tau/8),r,tau*j/112) for j in range(113)]
            thread(tube,path,[.0024]*len(path),'gilt',5)
    for side in (0,pi):
        # A raised, serpentine dragon in overlapping chased scales on either cheek.
        for j in range(24):
            t=.105+.53*j/23
            a=side+.55*sin(1.65*tau*j/23)
            for row in (-1,0,1):
                p=point(t,.83,a+row*.063)
                old.ball(tube,p,(.009,.013,.009),'gilt' if row==0 else 'cast_edge',8)
        for j in range(16):
            a=side-.78+j*.095
            for t,r in ((.67,.852),(.885,.953)):
                tube.jewel(point(t,r,a),(.003,.010,.006),'gilt')
    ch.loft([(.075,.276,z,r,r) for z,r in ((.11,.045),(.12,.056),(.175,.065),(.233,.056),(.24,.046))],'honey',26)
    for z,r in ((.13,.061),(.216,.061)): ch.loft([(.075,.276,z,r,r),(.075,.276,z+.013,r,r)],'iron',28)
    for i in range(4): old.ball(ch,(-.088+.032*(i%2),.29+.043*(i//2),.15+.017*(i==3)),(.029,)*3,'blackiron',14)
    parade_pennant(mesh,(-.145,.225,.15),.32)


def build_organ(mesh):
    ch,deck=old.cart(mesh,.282,(-.222,.244),(.135,.135),(-.3,.34))
    for j in range(9):
        x=(j-4)*.059
        beam(ch,(x,-.315,deck+.02),(x,.34,deck+.02),.058,.057,'honey' if j%2 else 'oak')
    tube=old.joint(mesh,'Tube',(0,0,.30),'Chassis')
    origin=Vector((0,.076,deck+.045))
    def fan(r,a,y):
        return origin+Vector((r*sin(a),y,r*cos(a)))
    # Stepped plinth and fluted bronze shell beneath the nine bell mouths.
    for z,w,d,tag in ((deck+.056,.42,.26,'darkwood'),(deck+.092,.38,.21,'bronze')):
        beam(ch,(-w/2,-.003,z),(w/2,-.003,z),d,.078,tag)
    for j in range(9):
        a=(j-4)*.189
        heel=fan(.23,a,-.099)
        face=fan(.46,a,-.250)
        petal=[fan(r,a+angle,depth) for r,angle,depth in
               ((.045,-.092,-.06),(.23,-.092,-.082),(.277,0,-.09),
                (.23,.092,-.082),(.045,.092,-.06))]
        tube.plate(petal,(0,.085,0),'bronze' if j%2 else 'cast_edge')
        beam(tube,fan(.055,a,-.10),fan(.237,a,-.132),.013,.016,'gilt')
        bell_shell(tube,heel,face,.040,27)
        left,right=a-.096,a+.096
        silhouette=[fan(r,t,y) for r,t,y in ((.12,left,.04),(.565,left,.17),(.568,a,.175),(.565,right,.17),(.12,right,.04))]
        ch.plate(silhouette,(0,.021,0),'team')
        beam(ch,fan(.13,left,.023),fan(.563,left,.158),.014,.019,'bronze')
        beam(ch,fan(.563,left,.158),fan(.567,right,.158),.018,.019,'gilt')
        old.ball(ch,fan(.558,a,.149),(.015,.009,.015),'gilt',10)
        for s in (-1,1):
            for i in range(4):
                old.ball(tube,heel.lerp(face,.20+.105*i)+Vector((s*.018,-.020,.004)),(.005,.006,.010),'gilt',8)
    for sign in (-1,1):
        x=sign*.256
        ch.plate([(x,-.018,.238),(x,.220,.54),(x,.33,.25)],(.018,0,0),'team')
        beam(ch,(x,-.018,.238),(x,.220,.54),.020,.022,'iron')
        beam(ch,(x,.220,.54),(x,.33,.25),.020,.022,'bronze')
    parade_pennant(mesh,(0,.244,.53),.30)

CONTRACT = {
    'battering_ram': ((1.4,1.4),18000,26000), 'mangonel': ((1.4,1.4),18000,26000),
    'trebuchet': ((1.5,1.5),24000,34500), 'springald': ((.84,.84),16000,25000),
    'bombard_cannon': ((.96,.96),22000,33000), 'organ_gun': ((1.38,1.62),18000,26000),
}


def fit_to_tiles(model, rig, footprint):
    """Keep all motion in the same units as the dressed carriage and its joints."""
    size = model.dimensions
    factor = .985*min(footprint[0]/size.x, footprint[1]/size.y)
    scale = Matrix.Scale(factor, 4)
    model.data.transform(scale)
    rig.data.transform(scale)
    for action in bpy.data.actions:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.data_path.endswith('.location'):
                            for point in curve.keyframe_points:
                                point.co[1] *= factor
                                point.handle_left[1] *= factor
                                point.handle_right[1] *= factor
                            curve.update()
    bpy.context.view_layer.update()


def build(directory, name, design):
    reset_scene()
    mesh = UnitMesh(name)
    for tag,(hexcode,_) in PAINT.items():
        mesh.palette[tag] = make_pbr_material('Siege '+tag,pigment(hexcode))
    design(mesh)
    wheel_furniture(mesh)
    rig = mesh.assemble()
    model = rig.children[0]
    profiles = [PAINT[tag][1] if tag != 'team' else 'team' for tag in mesh.face_materials]
    finish_pbr(model, profiles, texture_size=1024)
    model.data.calc_loop_triangles()
    triangles = len(model.data.loop_triangles)
    footprint, low, high = CONTRACT[name]
    if not low <= triangles <= high:
        raise ValueError(f'{name} has {triangles} triangles; art target is {low}–{high}')
    old.animate(rig, name)
    fit_to_tiles(model, rig, footprint)
    export_glb(str(directory / (name + '.glb')), rigid_parts=True, export_animation_mode='ACTIONS',
               export_skins=True, export_force_sampling=True, export_vertex_color='ACTIVE',
               export_tangents=True)


if __name__ == '__main__':
    designs = [('battering_ram',build_ram), ('mangonel',build_mangonel), ('trebuchet',build_trebuchet),
               ('springald',build_springald), ('bombard_cannon',build_bombard), ('organ_gun',build_organ)]
    folder, only = generator_args()
    for name, design in selected_assets(designs, only):
        build(folder, name, design)
