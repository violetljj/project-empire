"""M15-W2 mounted figures, in the bind pose of their original four-view sheets."""
import sys
from pathlib import Path
from math import cos, exp, pi, sin, sqrt, tau

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_m10_armoured_riders import lance, shield
import gen_m10_mangudai as steppe
from gen_m9_civ_heroes import hero_mesh, seated_anatomy
from gen_m15_highcraft_cavalry import gothic_plate, paint
from hero_figures import OPEN, braid
from m15_cavalry_motion import ground_export
from m15_equine_craft import torso, limb, HeadSculpt, mane_and_tail
from m9_cavalry_helpers import face_point, sculpt_head

HORSES = {
    'cavalry_archer': ('sienna_coat', .97, .99, .96),
    'nomad_horse_archer': ('dun_coat', 1.01, .97, .94),
    'hussar_raider': ('sienna_coat', 1.04, 1.045, 1.08),
}
BUDGET = dict.fromkeys((*HORSES, 'camel_rider'), (20000, 26000))
BUDGET['imperial_camel'] = (26000, 34500)


def saddle_weave(mesh, kind, barrel, sy, sz):
    """Fit each weft to the rib cage, including the cantle and pointed rear corners."""
    textile = mesh.brush('Withers')
    nomad, hussar = kind == 'nomad_horse_archer', kind == 'hussar_raider'
    for side in (-1, 1):
        def at(t, u, lift=0):
            a = (.03 + u * (1.74 + .25*t if hussar else 1.69 + .07*cos(t*tau)))
            y = sy*(-.167 + .440*t + .024*u*(t-.5))
            direction = Vector((side*sin(a), 0, cos(a)))
            start = Vector((0, y, .549*sz)) + direction*.6
            hit, normal, _, _ = barrel.ray_cast(start, -direction, .8)
            outward=normal if normal.dot(direction)>0 else -normal
            return hit + outward*(.010 + lift + .0017*u*sin(t*7*pi))

        steps = [i/18 for i in range(19)]
        field = 'team'
        trim = 'gilt' if hussar else 'madder' if nomad else 'flax'
        for low, high, dye in ((0,.70,field),(.70,.74,trim),(.74,.78,'ivory'),
                              (.78,.93,trim if nomad else field),(.93,.96,'quill'),(.96,1,trim)):
            textile.fabric([[at(t,u) for t in steps] for u in (low,(high+low)/2,high)],dye,side>0)
        for j in range(11):
            t=(j+.5)/11
            for width, height, lift, dye in ((.037,.070,.0015,'gilt' if hussar else 'ivory'),
                                             (.021,.043,.0027,field)):
                textile.solid([at(t+dt,.852+du,lift) for dt,du in
                               ((-width,0),(0,height),(width,0),(0,-height))],[(0,1,2,3)],dye)
            if nomad:
                p=at(t,1)
                textile.rod(p,p+Vector((side*.003,.004,-.021)),.0027,.001,'madder',5)
        for t in (.035,.94):
            textile.fabric([[at(t+d,u,.001) for u in (0,.25,.5,.75,.98)] for d in (0,.013)],trim)
    seat=.730*sz+.034
    textile.loft([(0,-.017,seat-.032,.081,.106),(0,-.017,seat-.020,.115,.131),
                  (0,-.015,seat-.003,.105,.121),(0,-.013,seat+.008,.081,.101)],'hide',22)
    for y, height in ((-.111,.030),(.114,.043)):
        textile.fabric([[(x*.100,y+.023*x*x,seat+v+height*(1-x*x))
                         for x in (-1,-.75,-.5,-.25,0,.25,.5,.75,1)] for v in (-.030,0)],'boot')
    return seat


def light_horse(mesh, kind):
    coat,sx,sy,sz=HORSES[kind]
    nomad, hussar=kind=='nomad_horse_archer',kind=='hussar_raider'
    if not nomad:
        pigment=mesh.palette[coat].node_tree.nodes['Principled BSDF'].inputs['Base Color']
        pigment.default_value=(.095,.032,.018,1) if hussar else (.146,.055,.024,1)
        mesh.palette[coat].diffuse_color=pigment.default_value
    mesh.bone('Withers',(0,0,.56),'Root')
    mesh.bone('HorseHead',(0,-.245,.667),'Withers')
    mesh.bone('Tail',(0,.355,.682),'Withers')
    torso(mesh,coat)
    barrel_faces=list(mesh.faces)
    sculpt_head(HeadSculpt(mesh.brush('HorseHead')),coat,'unarmoured')
    if hussar:
        rows=[]
        for station,span in ((1,.11),(2,.24),(3,.29),(4,.23),(5,.13),(6,.19),(7,.11),(8,.05)):
            rows.append([face_point(station,pi/2+span*j,.002) for j in (-1,0,1)])
        mesh.brush('HorseHead').fabric(rows,'blaze_white')
    mane_and_tail(mesh,'steppe_mangudai' if nomad else kind)
    if nomad:
        for i in mesh.groups['Tail']:
            v=mesh.vertices[i]
            v.z-=.11*max(0,(.68-v.z)/.48)**1.4
    for side in (-1,1):
        for fore in (True,False):
            start=len(mesh.faces)
            limb(mesh,side,fore,coat)
            barrel_faces.extend(f for f,tag in zip(mesh.faces[start:],mesh.face_materials[start:])
                                if tag==coat and any(mesh.vertices[j].z>.47 for j in f))
            if hussar and (not fore or side<0):
                for i in range(start,len(mesh.faces)):
                    f=mesh.faces[i]
                    top=.175 if not fore else .100
                    if mesh.face_materials[i]==coat and sum(mesh.vertices[j].z for j in f)/len(f)<top:
                        mesh.face_materials[i]='blaze_white'
    for p in [*mesh.vertices,*(p for p,_ in mesh.bones.values())]:
        p.x*=sx
        p.y*=sy
        p.z*=sz
    barrel=BVHTree.FromPolygons(mesh.vertices,barrel_faces)
    seat=saddle_weave(mesh,kind,barrel,sy,sz)
    if nomad:
        b=mesh.brush('Withers')
        # A saddle standard with forked horsehair tassels stands clear of the croup.
        b.rod((-.103,.179,.718*sz),(-.109,.239,1.052*sz),.006,.004,'wood',10)
        b.jewel((-.109,.239,1.052*sz),(.010,.010,.013),'gilt')
        for i in range(6):
            a=i*tau/6
            steppe.strand(b,[(x+.006*cos(a),y+.006*sin(a),z*sz,w,w*.7) for x,y,z,w in
                             ((-.109,.239,1.047,.003),(-.110,.256,1.031,.006),
                              (-.113,.277,.992,.007),(-.117,.284,.948,.002))],
                          'indigo' if i%2 else 'team',7)
        for s in (-1,1):
            x,y,z=s*.141,.249,.665*sz
            braid(b,[(x-.010*s,y-.062,z+.04),(x,y,z),(x+s*.012,y+.027,z-.015)],.005,'gilt')
            for i in range(5):
                a=i*tau/5
                start=(x+s*.012+.005*cos(a),y+.027+.005*sin(a),z-.014)
                b.rod(start,(start[0]+.006*cos(a),start[1]+.021,start[2]-.081+.008*sin(a)),
                      .004,.001,'team' if i%2 else 'indigo',6)
    return seat,.157*sx,(.055*sx,-.611*sy,.797*sz),0.


def bridles(mesh,kind,bit,seat,seat_y,hands):
    bow=kind in ('cavalry_archer','nomad_horse_archer')
    weights=[]
    for s in (-1,1):
        start=Vector((s*bit[0],bit[1],bit[2]))
        end=Vector((s*.092,seat_y-.094,seat+.012)) if bow else hands['L']+Vector((s*.008,0,seat))
        midpoint=start.lerp(end,.48)+Vector((s*.061,0,-.062))
        first=len(mesh.vertices)
        braid(mesh.brush('Withers'),[start,start.lerp(midpoint,.5),midpoint,
                                     midpoint.lerp(end,.5)+Vector((0,0,-.008)),end],.003,'hide')
        for idx in range(first,len(mesh.vertices)):
            t=max(0,min(1,(mesh.vertices[idx].y-start.y)/(end.y-start.y)))
            weights.append((idx,max(0,1-1.9*t),0 if bow else max(0,1.8*t-.8)))
    return weights

def camel_limb(mesh, side, front, coat):
    from m15_equine_craft import spline
    x = side*(.098 if front else .105)
    y = -.208 if front else .264
    hock = y + (-.011 if front else .057)
    name = ('Front' if front else 'Hind') + ('.L' if side > 0 else '.R')
    mesh.bone(name,(x,y,.614),'Withers')
    mesh.bone(name+'.lower',(x,hock,.313),name)
    upper, foot = mesh.brush(name), mesh.brush(name+'.lower')
    ankle=y + (.008 if front else .015)
    stifle=y+(.011 if front else -.045)
    upper.loft(spline([(x,hock,.294,.022,.027),(x,hock,.319,.030,.039),
                       (x,y+.009,.387,.022,.034),(x,stifle,.469,.035,.047),
                       (x,stifle,.530,.046,.063),(x-side*.008,y,.622,.059,.078),
                       (x-side*.030,y+.003,.714,.037,.054)],4),coat,16)
    foot.loft(spline([(x,ankle-.008,.025,.029,.039),(x,ankle,.054,.028,.034),
                      (x,ankle+.008,.086,.018,.025),(x,hock+.007,.224,.016,.020),
                      (x,hock,.293,.021,.027),(x,hock,.321,.024,.031)],3),coat,16)
    for t in (-1,1):
        xx=x+t*.016
        foot.loft([(xx+t*.001,ankle-.029,.001,.020,.044),(xx+t*.002,ankle-.033,.011,.020,.047),
                   (xx+t*.001,ankle-.031,.023,.021,.045),(xx,ankle-.021,.034,.020,.038),
                   (x+t*.009,ankle-.003,.043,.014,.023)],coat,16)
        foot.loft([(xx+t*.004,ankle-.065,.003,.014,.014),(xx+t*.004,ankle-.067,.012,.015,.014),
                   (xx+t*.003,ankle-.061,.022,.012,.010),(xx+t*.001,ankle-.055,.024,.008,.006)],'hoof_horn',12)


def camel_weave(body, heavy, side):
    # A single high croup throws the rear altar cloth into two pleated skirts.
    from m15_equine_craft import spline
    s=side
    stations = ([(-.246,.768,.146,.548),(-.163,.814,.157,.528),(-.061,.835,.161,.518),
                 (.027,.900,.165,.516),(.112,.976,.157,.534),(.173,.981,.151,.544),
                 (.243,.909,.155,.531),(.320,.818,.143,.535),(.351,.779,.128,.553)]
                if heavy else [(-.177,.811,.151,.565),(-.104,.819,.157,.559),(-.035,.846,.159,.555),
                               (.037,.908,.155,.556),(.095,.960,.150,.564)])
    def pos(st,t):
        y,crest,w,hem=st
        q=min(1,t/.49)
        return (s*(.004+w*sin(q*pi/2)+.010*t+.003*cos(y*115)*t),y,(crest+.010)*(1-t)+hem*t)
    stations=spline(stations,3)
    for t0,t1,tag in ((0,.43,'wine' if heavy else 'indigo'),(.43,.45,'gold' if heavy else 'madder'),
                      (.45,.85,'team'),(.85,.87,'gilt'),(.87,.976,'wine' if heavy else 'madder'),(.976,1,'gilt')):
        body.fabric([[pos(st,t) for st in stations] for t in (t0,(t0+t1)/2,t1)],tag,s>0)
    for i in range(1,len(stations)-1,2):
        x,y,z=pos(stations[i],.926)
        l=(stations[i+1][0]-stations[i-1][0])*.44
        for k,tag in ((1,'gold'),(.67,'silk' if heavy else 'indigo')):
            body.fabric([[(x+s*.0015/k,y-l*k,z),(x+s*.0015/k,y,z+.015*k)],
                         [(x+s*.0015/k,y,z-.015*k),(x+s*.0015/k,y+l*k,z)]],tag,s>0)
        x,y,z=pos(stations[i],1)
        body.rod((x,y,z),(x,y,z-.016),.002,.003,'gilt',5)
        body.loft([(x,y,z-.046,.009,.009),(x,y,z-.041,.010,.011),(x,y,z-.019,.004,.005)],'gold' if heavy else 'madder',8)
    def needle(u,t):
        j=min(len(stations)-2,int(u*(len(stations)-1)))
        f=u*(len(stations)-1)-j
        st=[a+(b-a)*f for a,b in zip(stations[j],stations[j+1])]
        x,y,z=pos(st,t)
        return (x+s*.004,y,z+.002)
    if heavy:
        # Gold-edged silk lappets trace the fabric on the high single hump.
        for row in range(3):
            for i in range(10):
                u=.037+i*.096+(row%2)*.022
                t=.046+row*.118
                loop=[needle(u+du,t+dt) for du,dt in
                      ((-.034,0),(.034,0),(.039,.050),(.027,.087),(0,.108),(-.027,.087),(-.039,.050))]
                braid(body,loop[1:],.0018,'gilt')
    # A woven team medallion with interlaced gold petals on the rear skirt.
    u=.73 if heavy else .76
    t=.651
    width=.097 if heavy else .110
    height=.135 if heavy else .085
    for k in range(8):
        a=k*pi/4
        dye='indigo' if k%2 else 'silk'
        tri=[needle(u,t),needle(u+width*.74*cos(a),t+height*.74*sin(a)),
             needle(u+width*.74*cos(a+pi/4),t+height*.74*sin(a+pi/4))]
        body.solid(tri,[(0,1,2)],dye)
    for k in range(2 if heavy else 1):
        pts=[]
        for j in range(41):
            a=tau*j/40
            r=(.82+.18*cos(8*a)) if not k else (.46+.20*cos(4*a))
            pts.append(needle(u+width*r*cos(a),t+height*r*sin(a)))
        braid(body,pts,.0019,'gilt')
    body.jewel(needle(u,t),(.006,.009,.013),'gold')


def build_dromedary(mesh,heavy):
    from m15_equine_craft import spline, skin
    from gen_m10_mangudai import strand
    coat='sienna_coat' if heavy else 'dun_coat'
    mesh.bone('Withers',(0,-.018,.632),'Root')
    mesh.bone('HorseHead',(0,-.302,.677),'Withers')
    mesh.bone('Tail',(0,.348,.739),'Withers')
    body,head,tail=(mesh.brush(n) for n in ('Withers','HorseHead','Tail'))
    # Each transverse station records the upper and lower silhouette separately.
    stations=[(.386,.022,.733,.673,.641),(.363,.094,.776,.652,.564),(.308,.134,.811,.633,.509),
              (.248,.141,.862,.647,.507),(.176,.143,.975,.656,.510),(.122,.147,.977,.652,.493),
              (.059,.145,.911,.636,.473),(-.017,.151,.834,.617,.452),(-.105,.150,.811,.608,.427),
              (-.189,.142,.796,.614,.417),(-.245,.122,.769,.604,.433),(-.272,.095,.739,.602,.457)]
    angles=[tau*i/32 for i in range(32)]
    rings=[[(w*cos(a)*(1-.49*max(0,sin(a))**2),y,mid+sin(a)*(high-mid if sin(a)>0 else mid-low))
            for a in angles] for y,w,high,mid,low in spline(stations,3)]
    # The neck sweeps out of the brisket horizontally, ascends, and bends into the poll.
    neck=[(-.305,.619,.093,.125,.13),(-.361,.648,.080,.106,.38),(-.414,.691,.068,.088,.64),
          (-.450,.750,.059,.071,.94),(-.474,.823,.052,.061,1.26),(-.487,.915,.046,.053,1.44),
          (-.492,.994,.042,.047,1.51),(-.507,1.047,.043,.050,1.12),(-.535,1.071,.041,.037,.38)]
    necks=spline(neck,3)
    for y,z,w,h,pitch in necks:
        rings.append([(w*cos(a),y+h*sin(pitch)*sin(a),z+h*cos(pitch)*sin(a)) for a in angles])
    skin(body,rings,coat)
    skull=[(-.461,.023,1.102,1.045),(-.489,.050,1.122,1.021),(-.529,.060,1.137,1.015),
           (-.558,.059,1.125,1.005),(-.594,.045,1.101,1.008),(-.634,.040,1.089,1.011),(-.667,.026,1.075,1.025)]
    skin(head,[[(w*cos(a),y,(hi+lo)/2+(hi-lo)/2*sin(a)) for a in angles[::2]]
               for y,w,hi,lo in spline(skull,4)],coat)
    for s in (-1,1):
        for front in (True,False):
            camel_limb(mesh,s,front,coat)
        head.loft(spline([(s*.041,-.480,1.087,.013,.017),(s*.050,-.466,1.111,.017,.020),
                          (s*.063,-.454,1.133,.013,.017),(s*.069,-.444,1.147,.003,.008)],3),coat,12)
        head.jewel((s*.062,-.460,1.130),(.006,.010,.014),'bridle_tan')
        head.loft([(s*.019,-.660,1.028,.022,.020),(s*.020,-.667,1.040,.024,.024),
                   (s*.019,-.665,1.052,.024,.023),(s*.015,-.655,1.062,.021,.020)],coat,16)
        head.jewel((s*.037,-.660,1.061),(.006,.013,.0046),'muzzle_velvet')
        braid(head,[(s*.034,-.679,1.032),(s*.040,-.661,1.028),(s*.044,-.620,1.027)],.0019,'welt')
        head.jewel((s*.058,-.553,1.089),(.006,.015,.010),'horse_lash')
        head.jewel((s*.063,-.553,1.089),(.003,.007,.005),'horse_iris')
        head.jewel((s*.065,-.558,1.092),(.0015,.002,.0015),'ivory')
        braid(head,[(s*.055,-.535,1.096),(s*.061,-.550,1.101),(s*.058,-.568,1.097)],.003,'bridle_tan')
        braid(head,[(s*.051,-.489,1.104),(s*.061,-.549,1.057),(s*.046,-.627,1.047)],.005,'bridle_tan')
        head.jewel((s*.046,-.627,1.047),(.007,.008,.010),'gilt')
        camel_weave(body,heavy,s)
        if heavy:
            # Pierced cheek guard encircles the eye; the nostril and split lip stay uncovered.
            oval=[(s*(.060+.004*cos(a)),-.553+.046*cos(a),1.090+.029*sin(a)) for a in angles[::2]]
            inner=[(s*.064,-.553+.026*cos(a),1.090+.015*sin(a)) for a in angles[::2]]
            head.fabric([oval+[oval[0]],inner+[inner[0]]],'silk',s<0)
            for edge in (oval,inner): braid(head,edge+[edge[0]],.0028,'gilt')
            head.fabric([[(s*x,y,z) for x,y,z in line] for line in (
                ((.001,-.504,1.127),(.017,-.546,1.135),(.015,-.580,1.116),(.001,-.620,1.090)),
                ((.027,-.498,1.121),(.045,-.545,1.120),(.039,-.581,1.103),(.032,-.616,1.079))
            )],'gilt',s>0)
            braid(head,[(s*.010,-.512,1.130),(s*.029,-.545,1.128),(s*.023,-.576,1.117)],.003,'silk')
            for pt in oval[::2]: head.jewel(pt,(.0028,.0028,.0028),'gold')
            head.loft([(s*.051,-.618,.977,.009,.010),(s*.051,-.618,.982,.013,.013),
                       (s*.047,-.625,1.041,.003,.004)],'wine',10)
        else:
            if s>0: body.rod((-.106,-.008,.870),(.106,-.008,.870),.030,.030,'ivory',16)
            body.rod((s*.078,-.008,.870),(s*.088,-.008,.870),.032,.032,'hide',14)
            body.loft([(s*.148,-.074,.680,.025,.039),(s*.152,-.071,.695,.032,.047),
                       (s*.146,-.069,.740,.030,.044),(s*.145,-.069,.752,.023,.040)],'hide',12)
    if heavy:
        # Mail under the overlapping neck scales remains visible at each joint.
        neck_shell=[[(w*1.03*cos(a),y+1.03*h*sin(p)*sin(a),z+1.03*h*cos(p)*sin(a)) for a in angles[::2]]
                    for y,z,w,h,p in necks[1:-2:2]]
        skin(head,neck_shell,'nomad_lamella',(False,False))
        for i in range(1,len(necks)-2,3):
            y,z,w,h,p=necks[i]
            y2,z2,w2,h2,p2=necks[i+2]
            for j in range(14):
                a=tau*(j+(i%2)*.5)/14
                def shell(k,yy,zz,ww,hh,pp):
                    return ((ww+.006)*cos(k), yy+(hh+.006)*sin(pp)*sin(k), zz+(hh+.006)*cos(pp)*sin(k))
                pts=[shell(a+d,yy,zz,ww,hh,pp) for d,yy,zz,ww,hh,pp in
                     ((-.215,y2,z2,w2,h2,p2),(.215,y2,z2,w2,h2,p2),(.193,y,z,w,h,p),(0,y-.004,z-.007,w,h,p),(-.193,y,z,w,h,p))]
                head.solid(pts,[(0,1,2,3,4)],'nomad_lamella')
                braid(head,pts[2:],.0019,'gilt')
    strand(tail,[(0,.342,.754,.020,.018),(0,.382,.661,.016,.015),(.006,.402,.548,.012,.013),
                 (.012,.416,.443,.009,.012),(.014,.418,.393,.008,.009)],coat,13)
    strand(tail,[(.014,.416,.455,.010,.013),(.016,.424,.410,.019,.022),(.019,.431,.368,.014,.019),
                 (.023,.436,.337,.002,.004)],'mane_root',14)
    body.loft([(0,-.114,.802,.096,.078),(0,-.114,.822,.100,.084),(0,-.114,.834,.096,.080)],'hide',20)
    return .834,.149,(.046,-.627,1.047),-.114

def riding_coat(mesh, kind, seat, width, cloth, edging):
    """Split skirts over the actual thigh envelope; legs retain independent deformation."""
    chest = mesh.brush('Chest', seat)
    for side, sign in (('R', -1), ('L', 1)):
        skirt = mesh.brush('Thigh.' + side, seat)
        def panel(t, v):
            extent = .096 + .024 * v
            return (sign * (.063 + .031 * (1 - t*t) + (width - .036) * v +
                            .007 * cos(3*pi*t) * v), t * extent,
                    .089 - .248*v + .022*t*t*v)
        for lo, hi, dye in ((0, .78, cloth), (.78, .82, edging), (.82, .95, cloth), (.95, 1, edging)):
            skirt.fabric([[panel(i/8, t) for i in range(-8, 9)] for t in (lo,(lo+hi)/2,hi)], dye, sign > 0)
    for z, rad, depth, pigment in ((.071,.084,.069,'hide'),(.078,.085,.070,edging),(.085,.084,.069,'hide')):
        chest.loft([(0,0,z,rad,depth),(0,0,z+.007,rad,depth)], pigment, 24, OPEN)
    chest.jewel((0,-.072,.081),(.016,.005,.011),'gilt')


def rider_hood(mesh, kind, seat):
    h = mesh.brush('Head', seat)
    imperial, desert = kind == 'imperial_camel', kind == 'camel_rider'
    nomad, wing = kind == 'nomad_horse_archer', kind == 'hussar_raider'
    silk = 'indigo' if imperial else 'oat'
    # Lower edge follows temples; the eye slit stays open across the entire brow.
    if imperial or desert:
        for j in range(5):
            rings = []
            for dh, rise in ((0,0),(.004,.003),(.013,0)):
                loop = []
                for i in range(40):
                    a = tau*i/40
                    z = .253+.013*j + dh + .010*sin(a+.28*j) - .012*cos(a)
                    r = .048+.002*j+rise
                    loop.append((r*sin(a),-(r+.012)*cos(a),z))
                rings.append(loop)
            h.sections(rings, silk if j != 1 or desert else 'silk', OPEN)
        for side in (-1,1):
            def lappet(t,u):
                return (side*(.041+.015*t-.027*u+.004*sin(3*pi*u)), .012+.060*t+.054*u+.005*cos(3*pi*u),
                        .331-.141*t-.010*u+.008*sin(pi*u))
            h.fabric([[lappet(t,i/8) for i in range(9)] for t in (0,.22,.48,.73,1)],silk,side<0)
    helmet = 'obsidian' if nomad else 'gold' if imperial else 'pewter' if wing else 'darkmetal'
    if desert:
        helmet='ivory'
    tip = .449 if nomad else .420 if imperial else .396
    h.loft([(0,.002,.336,.056,.057),(0,.005,.351,.058,.060),(0,.006,.367,.052,.055),
            (0,.009,.382,.042,.044),(0,.010,(.382+tip)/2,.024,.026),
            (0,.013,tip,.002,.002)],helmet,32)
    if desert:
        for j in range(3):
            z=.348+.011*j
            r=.060-.006*j
            h.sections([[(r*sin(a),.006-r*cos(a),z+.009*sin(a+.4*j)+d)
                         for a in (i*tau/32 for i in range(32))] for d in (0,.010)],
                       'ivory' if j!=1 else 'oat',OPEN)
    dye = 'flax' if nomad else silk if desert or imperial else 'gilt' if wing else 'steelblue'
    for j in range(3):
        r = .060+.004*sin(pi*(j+.5)/3)
        h.loft([(0,.004,.332+.007*j,r*.94,r),(0,.004,.335+.007*j,r,r+.002),
                (0,.004,.340+.007*j,r*.98,r)],dye,30,OPEN)
    if not desert:
        h.plate([(-.006,-.059,.348),(.006,-.059,.348),(.005,-.068,.308),
                 (0,-.071,.300),(-.005,-.068,.308)],(0,-.003,0),'gilt' if wing or imperial else 'steelblue')
    if wing or kind == 'cavalry_archer':
        for s in (-1,1):
            h.plate([(s*.048,-.025,.344),(s*.055,.028,.339),(s*.050,.033,.289),
                     (s*.040,.002,.267),(s*.040,-.027,.306)],(s*.004,0,0),helmet)
    if imperial:
        for i in range(8):
            a=tau*i/8
            pts=[(.059*sin(a),.005-.060*cos(a),.350),(.049*sin(a),.006-.051*cos(a),.374),
                 (.030*sin(a),.008-.031*cos(a),.394),(.004*sin(a),.012-.004*cos(a),tip)]
            steppe.strand(h,[(*p,.0027,.0025) for p in pts],'gilt',6)
        h.jewel((0,.012,tip+.008),(.009,.009,.018),'gold')


def riding_saber(mesh, seat, hand, imperial):
    blade = mesh.brush('Fore.R', seat)
    def at(y,z):
        return hand+Vector((-.075*z,y,z))
    blade.rod(at(.002,-.042),at(0,.046),.009,.009,'hide',10)
    for i in range(4):
        z = -.033+i*.018
        blade.rod(at(0,z),at(0,z+.004),.010,.010,'gilt',10,OPEN)
    for s in (-1,1):
        steppe.strand(blade,[(*at(s*y,z),r,r) for y,z,r in
                             ((0,.041,.007),(.024,.044,.005),(.040,.037,.003))],'gold',8)
    knots = [(0,.044,.008),(-.007,.091,.013),(-.014,.167,.015),(-.030,.236,.017),
             (-.061,.305,.018),(-.095,.354,.010),(-.130,.394,.0008)]
    for side in (-1,1):
        rows=[]
        for y,z,w in knots:
            p=at(y,z)
            rows.append([p+Vector((0,-w,0)),p+Vector((side*.0045,.22*w,0)),p+Vector((0,w,0))])
        blade.fabric(rows,'silver' if side < 0 else 'pewter',side<0)
    blade.jewel(at(.002,-.044),(.011,.012,.009),'sun' if imperial else 'brass')


def hussar_wings(mesh, seat):
    rack=mesh.brush('Chest',seat)
    for side in (-1,1):
        def batten(t):
            return Vector((side*(.048+.117*t+.016*sin(pi*t)),.051+.113*t+.050*t*t,
                           .086+.455*t))
        steppe.strand(rack,[(*batten(i/18),.009-.004*i/18,.008) for i in range(19)],'wood',10)
        for t in (.03,.25,.47,.69,.91):
            rack.rod(batten(t),batten(t+.025),.011,.011,'gilt',9,OPEN)
        rack.rod((side*.030,.030,.194),batten(.31),.011,.008,'hide',10)
        # Each primary blade carries a raised ivory rachis, warm barbs and a charcoal distal band.
        for j in range(12):
            t=.18+.071*j
            p=batten(t)
            v=Vector((side*(.080+.017*sin(t*pi)),.109+.052*t,.062+.060*t))
            cross=Vector((-.005*side,-.010,.017)).normalized()
            def vane(k, u):
                w=.0205*sin(pi*k)**.64
                return p+v*k+Vector((side*.014*sin(pi*k),0,0))+cross*w*u+Vector((0,.003*(1-abs(u)),0))
            for low,high,tag in ((0,.32,'oat'),(.32,.75,'ivory'),(.75,1,'ebony')):
                rack.fabric([[vane(k,u) for u in (-1,0,1)] for k in
                             (low,(low+high)*.5,high)],tag,side>0)
            rack.rod(p,vane(.84,0),.0028,.0008,'quill',6,OPEN)


def caravan_shield(mesh,seat,hand,imperial):
    if imperial:
        first=len(mesh.face_materials)
        shield(mesh,seat,hand,False)
        for i in range(first,len(mesh.face_materials)):
            mesh.face_materials[i]={'wine':'mask_gold','team':'silk'}.get(mesh.face_materials[i],mesh.face_materials[i])
        return
    b=mesh.brush('Fore.L',seat)
    center=hand+Vector((.025,-.029,0))
    side=Vector((.56,.83,0))
    face=Vector((.83,-.56,.05))
    def pos(a,r,d):
        return center+side*(r*cos(a))+Vector((0,0,r*sin(a)))+face*d
    for r0,r1,d0,d1,tag in ((.001,.088,.031,.019,'hide'),(.088,.099,.019,.014,'welt'),
                               (.099,.098,.014,.004,'bronze'),(.098,.002,.004,0,'roundel')):
        b.sections([[pos(tau*i/36,r,d) for i in range(36)] for r,d in ((r0,d0),(r1,d1))],tag,OPEN)
    for i in range(8):
        b.jewel(pos(tau*i/8,.091,.019),(.003,.003,.003),'brass')
    b.rod(center+face*.030,center+face*.042,.017,.006,'brass',12)


def threaded_lamellae(mesh,seat,imperial):
    b=mesh.brush('Chest',seat)
    for row in range(5):
        z=.091+.025*row
        w=.083+.0046*row
        d=.069+.002*row
        for j in range(18):
            a=tau*(j+.5*(row%2))/18
            def p(angle,dz,offset):
                return Vector(((w+offset)*sin(a+angle),-.003-(d+offset)*cos(a+angle),z+dz))
            outline=[p(-.16,.026,0),p(.16,.026,0),p(.168,.004,.003),
                     p(.070,-.002,.005),p(0,-.005 if imperial else -.002,.006),
                     p(-.125,.0,.004)]
            b.plate(outline,(.0013*sin(a),-.0013*cos(a),0),'mask_gold' if imperial and row%2 else
                    'bronze' if imperial else 'nomad_lamella' if row%2 else 'madder')
            if j%2==row%2:
                for s in (-1,1):
                    b.rod(p(s*.10,.010,.004),p(s*.045,.023,.003),.0016,.0016,'gilt' if imperial else 'ochre',4,OPEN)


def field_harness(mesh,seat,kind):
    chest=mesh.brush('Chest',seat)
    if kind == 'cavalry_archer':
        # Scalloped mail mantle backed by actual wire courses at the collar and hem.
        for row,(z,w,d) in enumerate(((.214,.101,.073),(.223,.089,.065),(.234,.069,.055))):
            for j in range(18):
                a=tau*(j+.5*(row%2))/18
                n=Vector((sin(a),-cos(a),0))
                tangent=Vector((cos(a),sin(a),0))
                center=Vector((w*sin(a),-d*cos(a),z))
                loop=[]
                for i in range(8):
                    t=tau*i/7
                    loop.append(center+tangent*(.007*cos(t))+Vector((0,0,.0047*sin(t)))+n*(.0015*sin(t)))
                steppe.strand(chest,[(*p,.00135,.00135) for p in loop],'pewter',4)
    else:
        for s in (-1,1):
            path=[(s*.078,-.039,.230),(s*.052,-.062,.196),(s*.025,-.073,.162),
                  (s*-.014,-.068,.125),(s*-.047,-.048,.087)]
            steppe.strand(chest,[(*p,.009,.0035) for p in path],'welt',8)
            for p in path[1:4]:
                chest.jewel(p,(.003,.006,.003),'sun')
        for side,s in (('R',-1),('L',1)):
            arm=mesh.brush('Arm.'+side,seat)
            for j in range(3):
                z=.175+.016*j
                arm.loft([(s*(.125-.006*j),0,z,.038,.041),(s*(.125-.006*j),0,z+.004,.041,.044),
                          (s*(.119-.006*j),0,z+.019,.039,.040)],
                         'mask_gold' if kind=='imperial_camel' else 'hide',16,OPEN)
        if kind=='imperial_camel':
            # Riveted central sunburst over the lamellar cuirass.
            def chestpoint(a,r):
                return Vector((r*sin(a),-.084+.11*r, .169+r*cos(a)))
            for i in range(12):
                a=i*tau/12
                chest.plate([chestpoint(a,.015),chestpoint(a-.10,.034),chestpoint(a,.053),
                             chestpoint(a+.10,.034)],(0,-.003,0),'gilt')
            chest.jewel((0,-.084,.169),(.018,.006,.018),'silk')


def nocked_arrow(mesh,hand,seat):
    nock=hand+Vector((.012,.047,0))
    mesh.bone('NockedArrow',nock+Vector((0,0,seat)),'Fore.L')
    b=mesh.brush('NockedArrow',seat)
    tip=nock+Vector((0,-.36,0))
    b.rod(nock,tip,.0028,.0023,'reed',8)
    b.rod(tip,tip+Vector((0,-.026,0)),.0065,.0004,'steelblue',5)
    for j in range(3):
        a=tau*j/3
        fin=Vector((.008*cos(a),0,.008*sin(a)))
        b.plate([nock+Vector((0,-.006,0)),nock+fin+Vector((0,-.016,0)),
                 nock+fin+Vector((0,-.036,0)),nock+Vector((0,-.047,0))],(.0008,0,.0008),'ivory')


def dress_rider(mesh,kind,seat,width):
    archer=kind in ('cavalry_archer','nomad_horse_archer')
    wing=kind=='hussar_raider'
    imperial=kind=='imperial_camel'
    first=len(mesh.face_materials)
    hands=seated_anatomy(mesh,'steppe_mangudai' if archer else 'cataphract' if wing or imperial else kind,seat,width)
    coats={'cavalry_archer':('indigo','steelblue'),'nomad_horse_archer':('madder','ochre'),
           'hussar_raider':('madder','gold'),'camel_rider':('hide','oat'),'imperial_camel':('wine','gold')}
    cloth,edging=coats[kind]
    for i in range(first,len(mesh.face_materials)):
        tag=mesh.face_materials[i]
        if tag in ('nomad_lamella','gilded_mail'):
            mesh.face_materials[i]={'cavalry_archer':'darkmetal','camel_rider':'hide'}.get(kind,tag)
    riding_coat(mesh,kind,seat,width,cloth,edging)
    if wing:
        gothic_plate(mesh,seat)
        hussar_wings(mesh,seat)
    elif kind in ('nomad_horse_archer','imperial_camel'):
        threaded_lamellae(mesh,seat,imperial)
    if kind in ('cavalry_archer','imperial_camel','camel_rider'):
        field_harness(mesh,seat,kind)
    if kind=='camel_rider':
        for side in ('L','R'):
            fore=mesh.brush('Fore.'+side,seat)
            elbow=mesh.bones['Fore.'+side][0]-Vector((0,0,seat))
            direction=(hands[side]-elbow).normalized()
            for j in range(5):
                p=elbow.lerp(hands[side],.40+.09*j)
                radius=.025-.0013*j
                fore.rod(p,p+direction*.007,radius,radius-.0007,'oat' if j%2==0 else 'ochre',12,OPEN)
    rider_hood(mesh,kind,seat)
    hip=mesh.bones['Thigh.L'][0]
    knee=mesh.bones['Shin.L'][0]
    ankle=Vector((width+.027,-.019,seat-.257))
    # Physical crown-to-chin height derived from straightened femur, tibia and boot sole.
    chin=seat+.258
    head_height=(chin-hip.z+(hip-knee).length+(knee-ankle).length+.028)/6
    for index in mesh.groups['Head']:
        p=mesh.vertices[index]
        factor=head_height/(.166*.735)
        p[:]=(p.x*factor,p.y*factor,chin+(p.z-chin)*factor)
    if archer:
        quiver_start=len(mesh.vertices)
        steppe.weapons(mesh,hands,seat)
        if kind=='nomad_horse_archer':
            # The arched hide case rides outboard of the hip. Carry its arrows along
            # with its throat; bend the body inwards towards the tapered toe.
            for index in mesh.groups['Thigh.R']:
                if index>=quiver_start:
                    v=mesh.vertices[index]
                    t=max(0,min(1,(v.z-seat+.139)/.212))
                    v.y+=.065*t*t-.027*sin(pi*t)
                    v.x-=.027*t
        nocked_arrow(mesh,hands['L'],seat)
    else:
        if wing or imperial:
            riding_saber(mesh,seat,hands['R'],imperial)
        else:
            lance(mesh,seat,hands['R'],False)
        if not wing:
            caravan_shield(mesh,seat,hands['L'],imperial)
    return hands

def camel_pace(pose, kind):
    from math import cos, pi, sin, tau
    from unit_mounted_motion import hoof_binds, plant
    from m15_cavalry_motion import smooth
    binds = hoof_binds(pose)
    # Hind pad lands just before the fore pad on the same side. A long loaded
    # stance overlaps the other pair, keeping the dromedary grounded through transfer.
    contacts = (('Hind.R', 0), ('Front.R', .075), ('Hind.L', .5), ('Front.L', .575))
    stance = .58
    for i in range(25):
        t, frame = (i % 24)/24, i+1
        a = tau*t
        pitch, sway = 2.5*cos(2*a-.5), .014*sin(a-.3)
        surge, heave = .009*sin(2*a), -.014-.007*cos(2*a-.4)
        pose.move('Withers', frame, x=sway, y=surge, z=heave)
        pose.turn('Withers', frame, pitch)
        pose.turn('HorseHead', frame, -1.7*pitch, 2.3*sin(a-.62), 2.8*cos(a-.76))
        pose.turn('Tail', frame, -6+3*cos(2*a), 0, 8*sin(a-.8))
        for leg, contact in contacts:
            u = (t-contact) % 1
            s = max(0., (u-stance)/(1-stance))
            reach = u/stance-.5-smooth(s)/stance
            depth = binds[leg][-1]
            lift = depth*.115*sin(pi*s)**1.6
            plant(pose, leg, frame, binds[leg], pitch, surge, heave, .44*depth*reach, lift)
            pose.move(leg, frame, x=-sway)
        settle = .006*(1-cos(2*a-.45))
        pose.move('Chest', frame, x=-.35*sway, z=settle)
        pose.turn('Chest', frame, 3-.85*pitch, -3.8*sin(a-.4), 1.5*cos(a))
        pose.turn('Head', frame, -1+.42*pitch, 2.4*sin(a-.5), -1.1*cos(a))
        for side in ('L','R'):
            pose.move('Thigh.'+side, frame, x=-.35*sway, z=settle)
            pose.turn('Thigh.'+side, frame, -140*settle)
            pose.turn('Shin.'+side, frame, 230*settle)
        pose.turn('Arm.L', frame, -2*cos(2*a-.65))
        pose.turn('Fore.L', frame, 3*cos(2*a-.92))
        pose.turn('Arm.R', frame, 2.1*sin(a-.85), 0, 1.2*cos(a-.6))


def wire_bow(mesh):
    # Both string halves terminate at one deform joint. Independent rotations and
    # scale factors would open a gap between their ends during subframe playback.
    tip, _ = mesh.bones.pop('NockedArrow')
    mesh.bone('BowNock', tip, 'Fore.R')
    mesh.bone('NockedArrow', tip, 'BowNock')
    centre = []
    for name in ('UpperString','LowerString'):
        top, inner = [], []
        for i in mesh.groups[name]:
            (inner if (mesh.vertices[i]-tip).length < .02 else top).append(i)
        mesh.groups[name] = top
        centre.extend(inner)
    mesh.groups['BowNock'] = centre


def animate_nocked_arrow(rig, hands, seat):
    import m15_cavalry_motion as m
    from mathutils import Vector
    bones = rig.pose.bones
    bow, hand = bones['Fore.L'], bones['Fore.R']
    nock, arrow = bones['BowNock'], bones['NockedArrow']
    rest = nock.bone.matrix_local
    middle = rest.translation
    fingers = hand.bone.matrix_local.inverted() @ (bones['Root'].bone.head_local+hands['R']+Vector((0,0,seat)))
    neutral = bow.bone.matrix_local.inverted() @ middle
    forward = Vector((0,-1,0))
    rig.animation_data.action = bpy.data.actions['attack']
    m.bow_ready(rig, fingers, middle)
    for clip, frames in (('idle',(1,)),('walk',(1,)),('attack',range(1,34))):
        rig.animation_data.action = bpy.data.actions[clip]
        for f in frames:
            bpy.context.scene.frame_set(f)
            pull = 1.
            if clip == 'attack' and f > 18:
                pull = -.044 if f == 19 else .015 if f == 20 else m.smooth((f-26)/7)
            target = (bow.matrix @ neutral).lerp(hand.matrix @ fingers, pull)
            bind = hand.matrix @ hand.bone.matrix_local.inverted() @ rest
            nock.location = bind.inverted() @ target
            nock.keyframe_insert(data_path='location', frame=f, group=nock.name)
            launch = clip == 'attack' and 19 <= f <= 25
            if not launch:
                direction = (bind.inverted().to_3x3() @ ((bow.matrix @ (neutral+forward*.047))-target)).normalized()
            arrow.location = direction*.18*(f-18) if launch else Vector()
            arrow.rotation_mode = 'QUATERNION'
            arrow.rotation_quaternion = forward.rotation_difference(direction)
            arrow.scale = (.001 if clip == 'attack' and 22 <= f <= 26 else 1.,)*3
            for channel in ('location','rotation_quaternion','scale'):
                arrow.keyframe_insert(data_path=channel, frame=f, group=arrow.name)


def animate_w2(mesh, rig, model, kind, hands, seat, bindings):
    import m15_cavalry_motion as m
    from mathutils import Matrix
    archer = 'UpperString' in rig.pose.bones
    style = 'steppe_mangudai' if archer else 'knight' if kind == 'camel_rider' else 'scout_cavalry'
    m.bind_skin(mesh, model, bindings)
    bpy.context.scene.render.fps = 24
    rig.animation_data_create()
    pose = m.Pose(rig)
    for clip, last in (('idle',73), ('walk',25), ('attack',33), ('death',36)):
        pose.begin(clip)
        if clip == 'idle':
            m.idle(pose, style, True)
        elif clip == 'walk':
            if kind in ('camel_rider','imperial_camel'):
                camel_pace(pose, kind)
            else:
                m.stride(pose, style)
        elif clip == 'attack':
            m.strike(pose, style)
        else:
            m.collapse(pose)
        m.feather_and_cloth(pose, clip, last)
        pose.ease()
        if clip == 'death':
            m.ground_fall(rig, last)
    pose.clear()
    if archer:
        animate_nocked_arrow(rig,hands,seat)
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def geometry(kind):
    mesh=hero_mesh(kind)
    mesh.palette['lamella']=mesh.palette['scale']
    mesh.palette['blue']=mesh.palette['silk']
    mesh.bone('Root',(0,0,0))
    seat,width,bit,seat_y=(light_horse(mesh,kind) if kind in HORSES
                           else build_dromedary(mesh,kind=='imperial_camel'))
    rider_start=len(mesh.vertices)
    mount_bones=set(mesh.bones)
    hands=dress_rider(mesh,kind,seat,width)
    for v in mesh.vertices[rider_start:]:
        v.y+=seat_y
    for name,(p,_) in mesh.bones.items():
        if name not in mount_bones:
            p.y+=seat_y
    for grip in hands.values():
        grip.y+=seat_y
    bindings=bridles(mesh,kind,bit,seat,seat_y,hands)
    if 'NockedArrow' in mesh.bones:
        wire_bow(mesh)
    return mesh,hands,seat,bindings


def build(kind, directory):
    reset_scene()
    mesh,hands,seat,bindings=geometry(kind)
    tris=sum(len(face)-2 for face in mesh.faces)
    low,high=BUDGET[kind]
    if not low<=tris<=high:
        raise ValueError(f'{kind}: {tris:,} outside {low:,}–{high:,} triangles')
    rig=mesh.assemble()
    model=next(child for child in rig.children if child.type=='MESH')
    animate_w2(mesh,rig,model,kind,hands,seat,bindings)
    paint(mesh,model,kind)
    path=directory/(kind+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,
               export_force_sampling=True,export_vertex_color='ACTIVE',export_tangents=True,export_yup=True)
    ground_export(path,kind)
    print(f'[m15-w2] {kind}: {tris:,} tris, {path.stat().st_size:,} bytes',flush=True)


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/units')
    for kind in selected_assets(tuple(BUDGET),only,key=str):
        build(kind,out)
