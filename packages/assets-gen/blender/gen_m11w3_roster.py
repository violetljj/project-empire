"""M11 Wave 3 roster generation, including the four original flagships."""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from common_utils import export_glb
from generator_cli import generator_args
from m11_shipyard import beam as spar, box as timber, mast, rope, sheet
from m11w3_civ_buildings import build_roster
from m11w3_civ_units import stroke


def artillery_wheel(mesh,side):
    from gen_siege_art import beam
    x=side*.488
    center=Vector((x,-.10,.34))
    name='Wheel_'+('left' if side<0 else 'right')
    mesh.bone(name,center,'Carriage')
    wheel=mesh.brush(name)
    def point(t,r,depth):
        return center+Vector((side*depth,r*cos(t),r*sin(t)))
    for k in range(16):
        a,b=tau*k/16,tau*(k+1)/16
        for inner,outer,w,tag in ((.264,.329,.049,'honey' if k%3 else 'teak'),(.328,.34,.056,'slate')):
            wheel.sections([[point(t,r,d) for r,d in ((inner,-w),(outer,-w),(outer,w),(inner,w))]
                            for t in (a,b)],tag)
        pin=point((a+b)/2,.310,.051)
        wheel.jewel(pin,(.013,.016,.016),'gilt')
        if k%2==0: beam(wheel,point(a,.055,0),point(a,.268,0),.046,.038,'strake')
    wheel.rod(point(0,0,-.079),point(0,0,.10),.08,.075,'iron',12)
    wheel.rod(point(0,0,.10),point(0,0,.133),.072,.042,'gilt',12)


def artillery_pose(rig):
    bones=rig.pose.bones
    rig.animation_data_create()
    for clip in ('idle','walk','attack','death'):
        rig.animation_data.action=None
        for bone in bones:
            bone.rotation_mode='XYZ'
            bone.matrix_basis=Matrix.Identity(4)
        action=bpy.data.actions.new(clip)
        action.use_fake_user=True
        rig.animation_data.action=action
        def turn(bone,frame,angles):
            bones[bone].rotation_euler=tuple(radians(a) for a in angles)
            bones[bone].keyframe_insert(data_path='rotation_euler',frame=frame,group=bone)
        if clip in ('idle','walk'):
            for n in range(9):
                frame=1+n*(5 if clip=='idle' else 3)
                wave=sin(n*pi/4)
                turn('Standard',frame,(4*wave,0,8*wave))
                if clip=='walk':
                    for w in ('Wheel_left','Wheel_right'): turn(w,frame,(n*45,0,0))
                    turn('Carriage',frame,(1.2*sin(n*pi/2),1.1*wave,0))
        elif clip=='attack':
            for f,k in ((1,0),(8,-.15),(12,1),(16,-.31),(23,.14),(32,0)):
                turn('Fan',f,(8*k,0,0))
                turn('Carriage',f,(2.7*k,0,0))
                turn('Standard',f,(-16*k,0,-10*k))
        else:
            for f,k in ((1,0),(10,.11),(19,.61),(30,1),(40,.95)):
                turn('Carriage',f,(-12*k,53*k,5*k))
                turn('Fan',f,(-18*k,4*k,0))
                turn('Standard',f,(14*k,0,-38*k))
                bones['Carriage'].location=(0,0,-.18*k)
                bones['Carriage'].keyframe_insert(data_path='location',frame=f,group='Carriage')
    rig.animation_data.action=None
    for bone in bones: bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def organ_gun(outdir):
    from gen_siege_art import beam, lily
    from m11_shipyard import box, finish, paint
    from m11_ships import fit_footprint
    from unit_mesh import UnitMesh
    mesh=UnitMesh('organ_gun')
    paint(mesh)
    mesh.bone('Carriage',(0,-.10,.34))
    mesh.bone('Fan',(0,-.04,.53),'Carriage')
    mesh.bone('Standard',(0,-.45,.45),'Carriage')
    bed,fan,flag=(mesh.brush(x) for x in ('Carriage','Fan','Standard'))
    for side in (-1,1):
        artillery_wheel(mesh,side)
        beam(bed,(side*.326,-.48,.405),(side*.084,.71,.15),.097,.11,'strake')
        beam(bed,(side*.323,-.43,.466),(side*.28,.30,.48),.106,.099,'honey')
        for j in range(3):
            y=-.34+j*.195
            box(bed,side*.33,y,.46,.089,.041,.148,'iron')
        for j in range(7):
            y=-.34+j*.071
            bed.jewel((side*.387,y,.48),(.010,.014,.014),'gilt')
    beam(bed,(-.55,-.1,.34),(.55,-.1,.34),.079,.083,'iron')
    for j in range(7): box(bed,0,-.357+j*.095,.465,.622,.089,.041,'teak' if j%2 else 'honey')
    beam(bed,(-.10,.704,.15),(.10,.704,.15),.093,.085,'slate')
    for k in range(-2,3):
        root=Vector((.093*k,.22,.505))
        axis=Vector((.12*k,-1,.45-.018*abs(k))).normalized()
        levels=[(-.06,.065),(.01,.083),(.115,.083),(.128,.072),(.29,.067),
                (.31,.081),(.342,.081),(.356,.069),(.65,.085),(.705,.104),(.745,.103)]
        for j,((a,r),(b,s)) in enumerate(zip(levels,levels[1:])):
            fan.rod(root+a*axis,root+b*axis,r,s,'bronze' if j in (3,7) else 'gilt',14,(j==0,False))
        # Dark recessed face behind the rolled bell rim of each decorative barrel.
        fan.rod(root+.745*axis,root+.700*axis,.080,.068,'slate',14,(False,True))
        across=axis.cross(Vector((0,0,1))).normalized()
        up=across.cross(axis).normalized()
        for j in range(14):
            a,b=tau*j/14,tau*(j+1)/14
            ring=[root+.745*axis + r*(across*cos(t)+up*sin(t)) for r,t in
                  ((.080,a),(.104,a),(.104,b),(.080,b))]
            fan.solid(ring,[(0,1,2,3),(3,2,1,0)],'gilt')
    # Blue presentation shield, cut in a pointed silhouette, and an embroidered drop at its foot.
    def badge(brush,y,z,w,h):
        edges=[(-.50,1),(.50,1),(.46,.43),(.32,.25),(0,0),(-.32,.25),(-.46,.43)]
        for scale,depth,tag in ((1,0,'gilt'),(.89,-.014,'team')):
            brush.plate([(x*w*scale,y+depth,z+h*(.51+(v-.51)*scale)) for x,v in edges],(0,.016,0),tag)
        lily(brush,(0,y-.03,z+h*.52),(1,0,0),(0,0,1),w*.48,h*.48)
    badge(flag,-.520,.129,.485,.476)
    for side in (-1,1):
        # A folded blazon over the side rail shows the team colour astern as well.
        points=[(-.20,.703),(.19,.686),(.17,.471),(.012,.411),(-.175,.482)]
        for scale,outset,tag in ((1,0,'gilt'),(.86,.009,'team')):
            panel=[(side*(.404+outset),.04+y*scale,.56+(z-.56)*scale) for y,z in points]
            bed.plate(panel,(side*.007,0,0),tag)
        lily(bed,(side*.425,.044,.568),(0,1,0),(0,0,1),.13,.16)
    fit_footprint(mesh,1.38,1.62)
    rig=mesh.assemble()
    finish(mesh,rig)
    artillery_pose(rig)
    export_glb(str(outdir/'organ_gun.glb'),rigid_parts=True,export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,
               export_tangents=True,export_vertex_color='ACTIVE')


def rail_at(b, hull, stations, lift, depth, tag):
    """Tapered caprails follow the sheer rather than a straight bounding box."""
    for side in (-1, 1):
        stroke(b, [(side*(hull.width(y)+.005), y, hull.sheer(y)+lift) for y in stations], depth, tag, sides=7)


def guild_star(b, x, y, z, r, side):
    outline = [(x, y+r*(1 if i%2 == 0 else .61)*cos(i*pi/8),
                   z+r*(1 if i%2 == 0 else .61)*sin(i*pi/8)) for i in range(16)]
    b.plate(outline, (side*.004, 0, 0), 'gilt')
    inner = [(x+side*.004, y+(yy-y)*.70, z+(zz-z)*.70) for _,yy,zz in outline]
    b.plate(inner, (side*.003, 0, 0), 'lacquer')
    b.jewel((x+side*.012,y,z),(.015,r*.22,r*.22),'gilt')


def ensign(b, y, z, length, width):
    def p(u,v):
        return Vector((.025*sin(tau*u), y+length*u,
                       z+.018*sin(tau*u+.3)-width*v*(1-.86*u)-.025*u))
    sheet(b,[[p(k/12,v) for k in range(13)] for v in (0,.5,1)],'team')
    stroke(b,[p(k/10,.03) for k in range(11)],.0025,'gilt',sides=4)


def woven_lateen(mesh, hull, joint, y, foot, height, span, color, ornate=False):
    from gen_m11_naval import standing_rigging
    deck=hull.floor(y)
    b=mast(mesh,joint,y,deck,height,hull.width(y)*.9,.019)
    low=Vector((-.094,y-span*.52,foot+.095))
    peak=Vector((.067,y+span*.34,height+.095))
    clew=Vector((.123,y+span*.40,foot+.075))
    def surface(u,v):
        base=low.lerp(clew,u).lerp(peak,v)
        base.x+=(1-v)*sin(pi*u)*(.085*sin(pi*(v+.19))+.013*sin(tau*(3*u+.6*v)))
        base.z+=.043*sin(pi*u)*(1-v)
        return base
    for j in range(16):
        for k in range(12):
            tag='team' if k==0 or j==0 else color
            sheet(b,[[surface(u/12,v/16) for u in (k,k+1)] for v in (j,j+1)],tag)
    for k in range(1,8):
        stroke(b,[surface(k/8,j/8)+Vector((.0015,0,0)) for j in range(8)],.0017,'rope',sides=4)
    spar(b,low.lerp(peak,-.04),low.lerp(peak,1.055),.014,'honey',.008,9)
    for k in range(9):
        t=(k+.5)/9
        pt=low.lerp(peak,t)
        b.rod(pt-Vector((.001,.003,.003)),pt+Vector((.001,.003,.003)),.018-.006*t,.018-.006*t,'rope',8)
    for edge in ([surface(i/12,1/16) for i in range(13)], [surface(1/12,j/16) for j in range(16)]):
        stroke(b,edge,.0027,'gilt',sides=4)
    if ornate:
        for k in range(3,11):
            a=(k-.42)/12; c=(k+.42)/12; centre=(a+c)/2
            path=[surface(a,.034),surface(centre,.060),surface(c,.034),surface(centre,.009),surface(a,.034)]
            stroke(b,[q+Vector((.002,0,0)) for q in path],.003,'gilt',sides=4)
    ensign(b,y,height+.035,.30,.071)
    rope(mesh.brush('Hull'),clew,(.18,y+.24,foot-.007),.005,sag=.020)
    standing_rigging(mesh,y,height,hull.width(y)*.91,deck,.13)


def dragon_post(b):
    # Twin engraved serpents grow up the oak stem and separate into the jaw and brow.
    neck=[(-.91,.16,.048,.081),(-.998,.29,.050,.084),(-1.061,.43,.048,.076),
          (-1.088,.54,.043,.063),(-1.082,.63,.044,.057),(-1.04,.704,.049,.058),
          (-1.045,.758,.058,.068)]
    b.loft([(0,y,z,rx,ry) for y,z,rx,ry in neck],'gilt',16)
    for s in (-1,1):
        for phase in (0,pi):
            points=[]
            for j in range(31):
                t=j/30*(len(neck)-1); i=min(len(neck)-2,int(t))
                y,z,rx,ry=[a+(c-a)*(t-i) for a,c in zip(neck[i],neck[i+1])]
                points.append((s*rx,y+.48*ry*sin(j*.50+phase),z))
            stroke(b,points,.0052,'wale',sides=5)
    b.loft([(0,-1.055,.711,.033,.051),(0,-1.10,.744,.059,.104),
            (0,-1.10,.779,.063,.109),(0,-1.07,.810,.069,.070),
            (0,-1.05,.825,.050,.047)],'gilt',18)
    for s in (-1,1):
        stroke(b,[(s*.034,-1.06,.815),(s*.054,-.993,.853),(s*.074,-.969,.889)],.014,'bone',end=.002)
        stroke(b,[(s*.041,-1.132,.788),(s*.062,-1.112,.801),(s*.059,-1.077,.806)],.008,'bronze')
        b.jewel((s*.058,-1.113,.785),(.011,.016,.009),'tar')
        spar(b,(s*.036,-1.166,.752),(s*.035,-1.174,.721),.009,'bone',.001,7)
    b.plate([(0,-1.043,.723),(0,-1.110,.689),(0,-1.192,.706),
             (0,-1.201,.726),(0,-1.13,.712),(0,-1.066,.74)],(.056,0,0),'gilt')
    spiral=[(0,.923,.19),(0,1.008,.311),(0,1.072,.45),(0,1.083,.554),
            (0,1.043,.615),(0,.989,.610),(0,.969,.565),(0,.987,.539),(0,1.014,.546)]
    for j,(a,c) in enumerate(zip(spiral,spiral[1:])):
        spar(b,a,c,.051-.0049*j,'gilt',.046-.0049*j,12)


def north_sea_ship(mesh,h):
    from gen_m11_naval import standing_rigging
    from m11_ships import shields
    from m11w3_civ_units import square_cloth, sweep_oars
    b=mesh.brush('Hull')
    dragon_post(b)
    for j in range(11):
        y=-.78+j*.156; r=h.width(y)
        timber(b,0,y,h.sheer(y)-.047,1.78*r,.042,.025,'honey')
    shields(b,h,[-.725+j*.161 for j in range(10)],.075)
    for side in (-1,1):
        for j in range(10):
            y=-.725+j*.161; x=side*(h.width(y)+.041); z=h.sheer(y)+.010
            for a in range(8):
                angle=tau*a/8
                b.jewel((x,y+.061*cos(angle),z+.061*sin(angle)),(.003,.0038,.0038),'gilt')
    sweep_oars(mesh,h,10,.34)
    deck=h.floor(-.04,True)
    sail=square_cloth(mesh,'Striped wool',-.04,deck,1.30,.99,.75,True)
    ensign(sail,-.04,1.38,.36,.075)
    standing_rigging(mesh,-.04,1.30,.19,deck,.21)
    for y in (-.95,.94): rope(b,(0,-.04,1.302),(0,y,h.sheer(y)+.033),.006,sag=.016)


def junk_rig(mesh, hull, joint, y, foot, height, span):
    from gen_m11_naval import standing_rigging
    deck=hull.floor(y)
    b=mast(mesh,joint,y,deck,height,hull.width(y)*.9,.021)
    def surface(u,v):
        w=span*(.93+.07*sin(pi*v)-.35*v*v)
        d=w*(u-.23)
        return Vector((.54*d+.035*sin(pi*u)*sin(tau*3.5*v)**2, y+.84*d-.071*v,
                       foot+.085+(height-foot-.15)*v+.125*u*v-.033*sin(pi*u)))
    for j in range(7):
        for lo,hi in ((0,.62),(.62,1)):
            color='team' if j==0 and lo==0 else 'terracotta' if j%3 else 'cinnabar'
            sheet(b,[[surface(i/14,(j+t)/7) for i in range(15)] for t in (lo,hi)],color)
        stroke(b,[surface(k/9,j/7) for k in range(10)],.008,'honey',sides=6)
    stroke(b,[surface(k/8,1) for k in range(9)],.010,'honey',sides=7)
    for j in range(1,7):
        stroke(b,[surface(j/7,k/14)+Vector((.002,-.001,0)) for k in range(15)],.002,'seam',sides=4)
    ensign(b,y,height+.11,.27,.084)
    standing_rigging(mesh,y,height,hull.width(y)*.91,deck,.11)


def lattice_pavilion(b,y,z,w,d,height):
    from m11w3_civ_units import palace_roof
    timber(b,0,y,z,w,d,.025,'honey')
    timber(b,0,y,z+.028,w*.74,d*.72,height*.65,'keel')
    for side in (-1,1):
        x=side*w*.425
        for i in range(6):
            yy=y+(-.40+i*.16)*d
            spar(b,(x,yy,z+.023),(x,yy,z+height),.009,'lacquer',sides=6)
        for i in range(7):
            xx=(-.42+i*.14)*w
            spar(b,(xx,y+side*d*.41,z+.026),(xx,y+side*d*.41,z+height),.006,'honey',sides=6)
        timber(b,0,y+side*d*.41,z+height*.57,.85*w,.012,.009,'gilt')
        timber(b,x,y,z+height*.60,.011,.84*d,.008,'gilt')
    timber(b,0,y,z+height,w*.94,d*.92,.016,'lacquer')
    palace_roof(b,y,z+height+.023,w*1.19,d*1.18,height*.70)


def eastern_treasure_ship(mesh,h):
    from m11_ships import stern_lamp
    b=mesh.brush('Hull')
    for side in (-1,1):
        stations=[-.95+j*1.9/26 for j in range(27)]
        sheet(b,[[(side*(h.width(y)+.005),y,h.sheer(y)+lift) for y in stations]
                 for lift in (-.069,.026)],'lacquer')
        for j in range(24):
            y=-.90+1.8*j/23; x=side*h.width(y)*.965; z=h.sheer(y)
            spar(b,(x,y,z),(x,y,z+.084),.008,'lacquer',sides=7)
        for j in range(8):
            y=-.62+.171*j; x=side*(h.width(y)+.010); z=h.sheer(y)-.027
            timber(b,x,y,z,.014,.085,.056,'gilt')
            timber(b,x+side*.009,y,z,.009,.074,.043,'tar')
        for j in range(6):
            y=-.92+j*.027; x=side*(h.width(y)+.013); z=h.sheer(y)-.008
            b.jewel((x,y,z+.017*sin(j*1.09)),(.007,.025,.013),'gilt')
        stern_lamp(b,side*.23,.86,.69,.48)
    for lift,diam,tag in ((.090,.009,'gilt'),(.034,.008,'lacquer'),(-.070,.008,'gilt')):
        rail_at(b,h,stations,lift,diam,tag)
    for y,z,w,d,height in ((.23,.445,.56,.40,.129),(.72,.49,.53,.46,.173),(.74,.756,.41,.32,.132)):
        lattice_pavilion(b,y,z,w,d,height)
        for side in (-1,1):
            for i in range(11):
                yy=y+(-.42+.084*i)*d
                spar(b,(side*w*.472,yy,z+.008),(side*w*.472,yy,z+.068),.0045,'lacquer',sides=5)
            spar(b,(side*w*.472,y-d*.44,z+.070),(side*w*.472,y+d*.44,z+.070),.008,'gilt',sides=6)
    junk_rig(mesh,h,'Fore fan',-.69,.48,1.24,.48)
    junk_rig(mesh,h,'Middle fan',-.20,.51,1.73,.73)
    junk_rig(mesh,h,'After fan',.48,.83,1.40,.46)


def mashrabiya(b,y,z,width,depth,height):
    """A real open stern gallery with turned posts, gold latticework and a carved transom."""
    for level,w,d,tag in ((0,1,1,'teak'),(height,1.1,1.03,'honey')):
        timber(b,0,y,z+level,width*w,depth*d,.026,tag)
    for side in (-1,1):
        for end in (-1,1):
            x=side*width*.44; yy=y+end*.46*depth
            spar(b,(x,yy,z),(x,yy,z+height),.013,'gilt',sides=9)
        for j in range(9):
            yy=y-depth*.45+depth*.1*j; x=side*width*.46
            spar(b,(x,yy,z+.018),(x,yy+depth*.1,z+.078),.0038,'gilt',sides=5)
            spar(b,(x,yy,z+.078),(x,yy+depth*.1,z+.018),.0038,'honey',sides=5)
        for lift in (.017,.081,height+.027):
            spar(b,(side*width*.46,y-depth*.46,z+lift),(side*width*.46,y+depth*.46,z+lift),.008,'gilt')


def southern_dhow(mesh,h):
    b=mesh.brush('Hull')
    spar(b,(0,-.86,.27),(0,-1.24,.55),.041,'honey',.009,11)
    rail_at(b,h,[-.98+i*1.96/24 for i in range(25)],.015,.011,'gilt')
    for side in (-1,1):
        for j in range(5):
            y=-.72+.35*j
            guild_star(b,side*(h.width(y)+.012),y,h.sheer(y)-.077,.043 if j in (0,4) else .034,side)
    mashrabiya(b,.785,.452,.39,.33,.19)
    mashrabiya(b,.793,.665,.39,.31,.095)
    for side in (-1,1):
        for yy in (.245,.566):
            spar(b,(side*.176,yy,.297),(side*.176,yy,.536),.009,'honey',sides=7)
        rows=[[(side*.205*u,yy,.54+.055*(1-u)**2) for u in (0,.28,.58,.82,1)] for yy in (.21,.39,.60)]
        sheet(b,rows,'turquoise')
        for j in range(13):
            y=.21+j*.0298; z=.539
            b.plate([(side*.204,y,z),(side*.204,y+.030,z),(side*.204,y+.015,z-.032)],(.003,0,0),'gilt')
    woven_lateen(mesh,h,'Lateen silk',-.35,.315,1.51,1.29,'cream')
    woven_lateen(mesh,h,'Mizzen',.39,.374,1.12,.78,'cream')


def imperial_dromon(mesh,h):
    from m11w3_civ_units import lion_mask, sweep_oars
    b=mesh.brush('Hull')
    lion_mask(b)
    stations=[-.91+1.82*j/24 for j in range(25)]
    for side in (-1,1):
        sheet(b,[[(side*(h.width(y)+.007),y,h.sheer(y)+z) for y in stations] for z in (-.056,.038)],'bone')
        for j in range(13):
            y=-.845+j*.14; x=side*(h.width(y)+.016); z=h.sheer(y)-.009
            spar(b,(x,y,z),(x+side*.006,y,z),.021,'gilt',.016,12)
    for lift in (-.061,.042): rail_at(b,h,stations,lift,.009,'lacquer')
    sweep_oars(mesh,h,14,.32,2,'lacquer')
    # Four piers and gold arches support a hollow lookout above the gilded lion.
    for z in (.473,.710): timber(b,0,-.83,z,.266,.29,.042,'lacquer')
    for side in (-1,1):
        for y in (-.94,-.835,-.73):
            spar(b,(side*.111,y,.483),(side*.111,y,.695),.018,'gilt',sides=9)
        for k in range(2):
            y0=-.939+k*.104
            stroke(b,[(side*.115,y0+.052*(1-cos(j*pi/8)),.620+.061*sin(j*pi/8))
                       for j in range(9)],.011,'gilt',sides=6)
        for j in range(4): timber(b,side*.129,-.948+j*.078,.766,.028,.047,.072,'lacquer')
        for j in range(2): timber(b,side*.045,-.958+j*.255,.764,.048,.030,.071,'gilt')
    cy=.765
    b.loft([(0,cy,.42,.238,.236),(0,cy,.457,.257,.248)],'gilt',16)
    for j in range(16):
        a=tau*j/16; x=.214*cos(a); y=cy+.22*sin(a)
        spar(b,(x,y,.444),(x,y,.743),.010,'gilt',sides=7)
        if j%4 in (0,1):
            c=a+tau/16
            b.plate([(x,y,.718),(.214*cos(c),cy+.22*sin(c),.718),
                     (.205*cos(c),cy+.21*sin(c),.491),(x*.958,cy+(y-cy)*.958,.466)],(0,.003,0),'crimson')
    b.loft([(0,cy,.726,.246,.254),(0,cy,.76,.251,.257),(0,cy,.79,.193,.199),
            (0,cy,.87,.049,.050),(0,cy,.907,.012,.013)],'wine',24)
    for j in range(16):
        a=tau*j/16
        stroke(b,[(r*cos(a),cy+r*sin(a),z) for r,z in ((.253,.748),(.197,.790),(.053,.872),(.013,.907))],
               .0038,'gilt',sides=5)
    woven_lateen(mesh,h,'Fore labarum',-.30,.36,1.41,.92,'ochre',True)
    woven_lateen(mesh,h,'Aft labarum',.29,.37,1.10,.68,'cream',True)


def build_flagship(name,folder):
    from common_utils import make_pbr_material
    from gen_m11_naval import carvel_hull
    from m11_ships import sail_motion
    from m11_shipyard import PAINT as base, paint
    from m11w3_civ_units import PIGMENTS, SIZE
    from m15_humanoid_craft import team_surface
    from pbr_craft import finish_pbr
    from unit_mesh import UnitMesh
    mesh=UnitMesh(name)
    mesh.bone('Hull',(0,0,.11))
    paint(mesh)
    pigments=PIGMENTS | {'terracotta':('a64f32','cloth'),'cinnabar':('bb6440','cloth'),
                         'seam':('9b6546','cloth'),'turquoise':('367a78','silk'),'ochre':('d8a54d','silk'),
                         'crimson':('802e43','silk'),'jade':('406b5b','glazed_tile'),'jadeglaze':('689179','glazed_tile')}
    for tag,(rgb,_) in pigments.items():
        levels=[int(rgb[i:i+2],16)/255 for i in (0,2,4)]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in levels]
        mesh.palette[tag]=make_pbr_material('SHIP_'+tag,(*linear,1))
    sculpt,width,depth,stern={
        'viking_longboat':(north_sea_ship,.243,.225,.042),
        'treasure_junk':(eastern_treasure_ship,.376,.382,.80),
        'mamluk_dhow':(southern_dhow,.258,.291,.44),
        'dromon_fire_ship':(imperial_dromon,.266,.322,.40),
    }[name]
    h=carvel_hull(mesh,width,depth,stern=stern,open_boat=name=='viking_longboat',dark=name!='mamluk_dhow')
    sculpt(mesh,h)
    axes=zip(*mesh.vertices)
    factors=Vector([size/(max(coords)-min(coords)) for size,coords in zip(SIZE[name],axes)])
    mesh.vertices[:]=[v*factors for v in mesh.vertices]
    mesh.bones={joint:(origin*factors,parent) for joint,(origin,parent) in mesh.bones.items()}
    rig=mesh.assemble()
    obj=next(child for child in rig.children if child.type=='MESH')
    inks=base|pigments
    profiles=['team' if tag=='team' else inks[tag][1] for tag in mesh.face_materials]
    finish_pbr(obj,profiles,texture_size=1024)
    team_surface(obj,profiles)
    sail_motion(rig,'cannon_galleon' if name=='treasure_junk' else name,factors.z)
    export_glb(str(folder/(name+'.glb')),export_skins=True,export_animation_mode='ACTIONS',
               export_force_sampling=True,export_tangents=True,export_vertex_color='ACTIVE')


def build(root, ids):
    build_roster(root, ids, build_flagship, organ_gun)


if __name__=='__main__':
    build(*generator_args())
