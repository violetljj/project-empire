"""Town levy and mounted outrider, sculpted on the western character bind poses."""

import os
import sys
from math import cos, pi, sin, sqrt, tau

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, drape, face, hood, limbs, pigments
from hero_figures_mount import barrel, horse_head, leg
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import animate_unit


def riding_horse(mesh):
    mesh.bone('Withers',(0,0,.474),'Root')
    mesh.bone('HorseHead',(0,-.218,.571),'Withers')
    mesh.bone('Tail',(0,.32,.502),'Withers')
    body = mesh.brush('Withers')
    barrel(body)
    h = mesh.brush('HorseHead')
    horse_head(h)
    # Silver star along the forehead, tapering into a thin interrupted blaze.
    h.solid([(0,-.349,.872),(-.021,-.375,.870),(-.017,-.391,.866),
             (.003,-.430,.834),(.008,-.467,.795),(.013,-.443,.814),
             (.018,-.403,.854),(.025,-.368,.864)],[(0,1,2,6,7),(2,3,5,6),(3,4,5)],'quill')
    t = mesh.brush('Tail')
    t.loft([(0,.547,.230,.008,.010),(-.015,.512,.262,.024,.024),
            (-.019,.474,.322,.041,.037),(-.012,.435,.380,.050,.050),
            (.003,.385,.470,.043,.039),(.005,.344,.529,.030,.030),
            (0,.322,.537,.021,.025)],'mane',8)
    for s in (-1,1):
        for station in ('Front','Hind'):
            leg(mesh,s,station)
        # A short wool pad exposes the flanks and shoulder even under the rider.
        rows = []
        for w,z in ((.027,.661),(.119,.636),(.160,.585),(.179,.500),(.181,.484)):
            rows.append([(s*w,y,z+.019*cos(y*18)+.02*(abs(y)/.13)**2) for y in
                         (-.120,-.08,-.02,.042,.098,.134)])
        outward = [list(reversed(row)) for row in rows] if s>0 else rows
        drape(body,outward[:-1],'madder')
        drape(body,outward[-2:],'ochre')
        girth = [(s*.115,-.077,.640),(s*.166,-.063,.565),(s*.186,-.047,.484),
                 (s*.159,-.023,.398),(s*.103,-.012,.345),(0,-.009,.312)]
        drape(body,[[ (x,y-.012,z) for x,y,z in girth],[(x,y+.012,z) for x,y,z in girth]],'welt')
        # Saddle bows and a pair of spare bedroll ties.
        body.rod((s*.120,-.314,.663),(s*.128,-.22,.704),.005,.0045,'welt',5,OPEN)
        body.rod((s*.128,-.22,.704),(.166,-.105,.811),.0045,.0045,'welt',5,OPEN)
    body.loft([(0,.015,.636,.113,.143),(0,.010,.662,.125,.146),
               (0,-.006,.679,.099,.121)],'hide',10)
    body.rod((-.119,.151,.667),(.119,.151,.667),.039,.040,'wool',9)
    for x in (-.073,.071):
        body.rod((x-.006,.151,.667),(x+.006,.151,.667),.042,.042,'welt',9,OPEN)


def jerkin(b, mounted):
    b.loft([(0,0,.271,.119,.092),(0,0,.294,.123,.095),(0,0,.339,.104,.082),
            (0,0,.382,.111,.084),(0,-.004,.448,.137,.099),(0,.001,.475,.145,.089),
            (0,.002,.499,.105,.070),(0,0,.531,.058,.055)],'hide',10,(False,True))
    b.loft([(0,0,.335,.109,.085),(0,0,.354,.110,.088)],'welt',10,OPEN)
    b.plate([(-.025,-.089,.336),(.012,-.091,.337),(.015,-.091,.355),
             (-.024,-.090,.357)],(0,.007,0),'gilt')
    # The two overlapped leather lapels meet a row of horn toggles.
    for s in (-1,1):
        b.solid([(s*.073,-.056,.511),(s*.105,-.059,.480),(s*.052,-.099,.432),
                 (s*.012,-.106,.446),(s*.025,-.087,.493)],[(0,1,4),(1,2,3,4)],'welt')
    for i in range(3):
        z=.397+i*.022
        b.rod((-.014,-.091-.003*i,z),(.015,-.094-.003*i,z+.003),.004,.005,'ochre',4)
    b.loft([(.103,.012,.278,.026,.022),(.109,.014,.291,.034,.027),
            (.109,.012,.323,.037,.028),(.103,.011,.336,.031,.022)],'welt',6)
    b.jewel((.129,-.009,.320),(.008,.005,.008),'gilt')
    # Five pleats catch light at the edge of the gambeson, below the belt.
    n=10
    skirt=[]
    for z,rx,ry in ((.344,.105,.085),(.315,.117,.091),(.260,.131,.105),(.243,.130,.106)):
        crest=1-(z-.243)/.101
        skirt.append([(rx*(1+crest*.035*cos(4*a))*cos(a),
                       ry*(1+crest*.05*cos(4*a))*sin(a),
                       z+.008*cos(5*a)*crest+(.016 if mounted else 0)) for a in
                      (tau*j/n for j in range(n))])
    b.sections(skirt[:3],'hide',OPEN)
    b.sections(skirt[2:],'welt',OPEN)


def cape(b, mounted):
    rows=[]
    for level,(w,d,z,fold) in enumerate(((.078,.062,.539,.002),(.148,.091,.480,.006),
                              (.157,.118,.429,.011),(.157,.151,.337,.019),(.158,.154,.324,.020))):
        row=[]
        for i in range(13):
            a=-.76+(pi+1.46)*i/12
            scallop=cos(7*a+.16)
            spread=fold*scallop
            fall= max(0,sin(a))*(.104 if mounted else .023)
            hem=(.040*cos(a-.54)+.012*scallop-fall)*(level/4)**1.6
            row.append(((w+spread)*cos(a),.007+(d+spread)*sin(a)+
                        (.064*max(0,sin(a))*(level/4)**2 if mounted else 0),z+hem))
        rows.append(row)
    drape(b,rows[:-1],'team')
    drape(b,rows[-2:],'ochre' if mounted else 'welt')
    # A chest clasp and short cord join the parted mantle without covering the jerkin.
    braid(b,[(-.100,-.068,.488),(-.057,-.099,.472),(.011,-.105,.477),(.082,-.077,.494)],.006,'ochre')
    b.jewel((.082,-.078,.494),(.016,.009,.016),'gilt')


def levy_cap(b):
    # A folded cap with dropped back and two stitched seams, above a square russet beard.
    b.loft([(0,.003,.624,.088,.087),(0,.005,.646,.098,.093),(-.003,.011,.664,.100,.092),
            (-.015,.022,.691,.086,.077),(-.027,.032,.709,.056,.053),
            (-.035,.039,.717,.024,.024)],'madder',10,(False,True))
    b.loft([(0,.002,.627,.096,.093),(0,.006,.644,.101,.096)],'welt',10,OPEN)
    for s in (-1,1):
        braid(b,[(s*.058,-.058,.649),(s*.054,-.044,.672),
                 (s*.030,-.023,.693),(-.032,.026,.717)],.0032,'ochre')
        b.loft([(s*.028,-.061,.511,.018,.018),(s*.040,-.067,.534,.027,.027),
                (s*.064,-.044,.552,.020,.035),(s*.075,-.032,.585,.014,.029),
                (s*.081,-.018,.611,.011,.025)],'beard',5,OPEN)
    b.loft([(0,-.061,.497,.018,.020),(0,-.067,.517,.035,.031),
            (0,-.068,.544,.044,.034),(0,-.080,.553,.036,.020)],'beard',7,(True,False))
    for s in (-1,1):
        b.solid([(s*.003,-.103,.576),(s*.017,-.108,.579),(s*.043,-.097,.568),
                 (s*.050,-.092,.557),(s*.033,-.099,.563),(s*.003,-.105,.568)],
                [(0,1,4,5),(1,2,3,4)],'beard')


def round_shield(b):
    # Each radial contour follows the convex board face; the surface is
    # broken by actual stave joints and a separate rolled iron rim.
    def pt(x,z,depth):
        return (.178+x,-.151+.38*x+depth,.397+z)
    radius=.115
    rings=[[pt(r*cos(a),r*sin(a),y) for a in (j*tau/16 for j in range(16))]
           for r,y in ((radius-.009,-.014),(radius,-.012),(radius,.002),(radius-.007,.006))]
    b.sections(rings[:3],'pewter',OPEN)
    b.sections(rings[-2:],'welt',(False,True))
    # Cut the circular face into vertical staves. The crown projects slightly at each centre.
    inner=.109
    for i in range(6):
        x0=-inner+i*inner/3+.00065
        x1=x0+inner/3-.0013
        xs=[x0,x0*.50+x1*.50,x1]
        rows=[]
        for x in xs:
            z=sqrt(max(0,inner*inner-x*x))
            rows.append([pt(x,z*t,-.026+.011*(x*x+z*z*t*t)/(inner*inner)) for t in (-1,0,1)])
        drape(b,rows,'bark' if i in (0,2,3,5) else 'hide')
    boss=[[pt(r*cos(a),r*sin(a),y) for a in (j*tau/8 for j in range(8))]
          for r,y in ((.043,-.029),(.041,-.035),(.031,-.040),(.025,-.055),(.010,-.062))]
    b.sections(boss,'silver',(False,True))
    for i in range(8):
        a=tau*i/8+pi/8
        b.jewel(pt(.101*cos(a),.101*sin(a),-.018),(.006,.006,.006),'pewter')


def blade(b, mounted):
    # The polished ridge and asymmetric edge read as two distinct planes at HUD scale.
    x,y,z=-.169,-.105,.419
    if mounted:
        x-=.015
    b.rod((x,y+.013,z-.047),(x,y-.013,z+.049),.010,.012,'welt',7)
    b.jewel((x,y+.015,z-.050),(.014,.013,.016),'gilt')
    b.rod((x-.039,y-.019,z+.045),(x+.035,y-.013,z+.052),.006,.006,'gilt',7)
    rings=[]
    for h,lead,bend,w in ((.049,-.015,0,.016),(.074,-.026,.001,.019),
                          (.188,-.077,.007,.018),(.246,-.112,.021,.016),(.299,-.151,.040,.002)):
        curve=bend if mounted else -h*.14
        rings.append([(x+curve-w,y+lead,z+h),(x+curve,y+lead-.004,z+h),
                      (x+curve+w,y+lead,z+h),(x+curve,y+lead+.005,z+h)])
    b.sections(rings,'silver',(False,True))


def horn(b):
    # An ivory horn hangs in a sling on the exposed quarter behind the rider's boot.
    centers=[(.125,.087,.619),(.158,.111,.587),(.179,.148,.578),
             (.188,.184,.593),(.192,.202,.623),(.206,.211,.660)]
    braid(b,[(.109,.086,.668),(.136,.090,.620),(.164,.117,.581),
             (.183,.195,.605),(.122,.136,.658)],.005,'welt')
    rows=[]
    for i,(p,r) in enumerate(zip(map(Vector,centers),(.009,.012,.017,.023,.033,.041))):
        tangent=(Vector(centers[min(i+1,5)])-Vector(centers[max(i-1,0)])).normalized()
        side=tangent.cross(Vector((1,0,0))).normalized()
        across=side.cross(tangent)
        rows.append([p+r*(side*cos(a)+across*sin(a)) for a in (tau*j/8 for j in range(8))])
    b.sections(rows,'quill',(True,False))
    rim=rows[-1]
    center=Vector(centers[-1])
    b.sections([rim,[center+.79*(p-center) for p in rim]],'gilt',OPEN)
    b.sections([[center+.79*(p-center) for p in rim],
                [center+.38*(p-center)-Vector((.005,.003,.017)) for p in rim]],'welt',(False,True))


def seat_legs(mesh,height):
    # The same boots as the infantry fold around the pad; knees come forward,
    # while the heel returns beneath the pelvis.
    def seated(v,side):
        x,y,z=v
        u=max(0.,min(1.,(z-height)/.30))
        knee=1-abs(2*u-1)
        return Vector((x+side*(.038+.079*(1-min(1.,max(0.,(u-.50)*2)))),
                       y+.018-.095*knee,z+.016*knee))
    for s,suffix in ((-1,'R'),(1,'L')):
        for joint in ('Thigh.'+suffix,'Shin.'+suffix):
            for index in mesh.groups[joint]:
                mesh.vertices[index]=seated(mesh.vertices[index],s)
            p,parent=mesh.bones[joint]
            mesh.bones[joint]=(seated(p,s),'Withers' if joint.startswith('Thigh.') else parent)


def build(kind):
    reset_scene()
    mesh=UnitMesh(kind)
    pigments(mesh)
    mounted=kind=='scout_cavalry'
    mesh.bone('Root',(0,0,0))
    height=.393 if mounted else 0
    if mounted:
        mesh.palette['chestnut']=make_pbr_material('MAT_DAPPLE_GREY',(.237,.237,.213,1))
        riding_horse(mesh)
    mesh.bone('Chest',(0,0,height+.295),'Withers' if mounted else 'Root')
    mesh.bone('Head',(0,0,height+.530),'Chest')
    b=mesh.brush('Chest',height)
    jerkin(b,mounted)
    cape(b,mounted)
    h=mesh.brush('Head',height)
    face(h,False)
    if mounted:
        hood(h)
        horn(mesh.brush('Withers'))
    else:
        levy_cap(h)
    for index in mesh.groups['Head']:
        v=mesh.vertices[index]
        y,z=v.y,v.z-height-.535
        v.y=.990*y+.139*z-.017
        v.z=height+.544-.139*y+.990*z
    limbs(mesh,'militia',height)
    if mounted:
        seat_legs(mesh,height)
    else:
        round_shield(mesh.brush('Fore.L'))
    blade(mesh.brush('Fore.R',height),mounted)
    rig=mesh.assemble()
    model=next(child for child in rig.children if child.type=='MESH')
    profiles=BASE_PROFILE | {tag: fields[1] for tag,fields in COLORS.items()}
    profiles.update(pewter='armour',silver='armour')
    finish_pbr(model,[profiles[tag] for tag in mesh.face_materials])
    animate_unit(rig,kind,mounted)
    return rig


if __name__=='__main__':
    directory,only=generator_args(default_directory='.')
    for name in selected_assets(('militia','scout_cavalry'),only,key=str):
        build(name)
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_tangents=True,export_vertex_color='ACTIVE')
