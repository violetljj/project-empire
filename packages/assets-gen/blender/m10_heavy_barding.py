"""Fitted horse armour for the Task 085 manuscript turnarounds."""
from math import cos, pi, sin, tau

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from gen_m9_civ_heroes import heraldic_cross
from m9_cavalry_helpers import BREEDS, NECK_LINE, cervical_point, face_point
from hero_figures import OPEN, braid


def fitted_cover(mesh, back, templar):
    """Cut the skirt on transverse rays through the animated M9 destrier in bind pose."""
    ids = set().union(*(mesh.groups[n] for n in ('Withers','Front.L','Front.R','Hind.L','Hind.R')))
    tree = BVHTree.FromPolygons(mesh.vertices,[f for f,t in zip(mesh.faces,mesh.face_materials)
                                                if t=='seal_coat' and f[0] in ids])
    body = mesh.brush('Withers')

    def surface(a, v, lift=0):
        d = Vector((.187*sin(a),-.377*cos(a),0)).normalized()
        origin = Vector((.033*sin(a),.030-.281*cos(a),1.2))
        upper = tree.ray_cast(origin,(0,0,-1))[0].z + .009
        hem = back-(.363 if templar else .307)+.032*cos(a)**2
        if templar:
            hem += .011*cos(9*a) + .032*max(0,cos(2*(a-.08)))**8
        z = upper+(hem-upper)*v
        def skin(h):
            mid = Vector((0,.030,h))
            hit = tree.ray_cast(mid+d*.85,-d)[0]
            return (hit-mid).dot(d) if hit is not None else 0
        wave = (.011*cos(12*a)+.006*cos(18*a+.6)) if templar else .003*cos(12*a)
        r = max(skin(z),skin(max(z,back-.105)),skin(max(z,back-.16)))+.010+v*(.027+wave)+lift
        mix = min(1,max(0,v/.25))
        return Vector((origin.x*(1-mix)+d.x*r*mix,
                       origin.y*(1-mix)+(.03+d.y*r)*mix,z))

    steps = 36
    angles = [tau*j/steps for j in range(steps+1)]
    bands = [(0,.20,'team'),(.20,.52,'team'),(.52,.85,'team'),(.85,.940,'team'),
             (.940,.960,'ivory'),(.960,.986,'gilt'),(.986,1,'ochre')] if templar else [
                 (0,.25,'indigo'),(.25,.55,'darkmetal'),(.55,.86,'darkmetal'),
                 (.86,.944,'team'),(.944,.966,'gilt'),(.966,1,'wine')]
    for lo,hi,dye in bands:
        body.fabric([[surface(a,v) for a in angles] for v in (lo,hi)],dye,True)
    if templar:
        # Quarter the cloth so the stirrup cannot hide both crosses in side view.
        for a in (-2.30,-.89,.89,2.30):
            heraldic_cross(body,lambda x,y: surface(a+x,.65-y,.009),.25,.215)
    else:
        # Stagger domed, scallop-ended scales; individually fit their wings and central ridge.
        for row in range(5):
            dye=('bronze','darkmetal','scale','steelblue','bronze')[row]
            count=22
            for j in range(count):
                a=tau*(j+.5*(row%2))/count
                v=.18+.138*row
                points=[surface(a+x,v+y,.011) for x,y in
                        ((-.150,0),(.150,0),(.145,.100),(.074,.157),(0,.177),(-.078,.158),(-.148,.103))]
                points.append(surface(a,v+.080,.018))
                body.solid(points,[(n,(n+1)%7,7) for n in range(7)],dye if j%5 else
                           ('gilt' if row%2==0 else 'pewter'))
    drops=16 if templar else 18
    for j in range(drops):
        a=tau*j/drops
        p=surface(a,.989,.003)
        tassel(body,p,.030 if templar else .045, 'gilt' if templar or j%2==0 else 'wine')
    for side in (-1,1):
        # Solid stirrup, soft bridle and hanging textile strip.
        x=side*.205
        p=Vector((x,-.031,back-.201))
        loop=[(-.004,0,.053),(-.028,0,.015),(-.032,0,-.009),(.032,0,-.009),
              (.027,0,.020),(-.004,0,.053)]
        braid(body,[p+Vector(q) for q in loop],.004,'gilt')
        braid(body,[(side*.089,.002,back+.019),(side*.154,-.065,back-.029),p+Vector((0,0,.050))],
              .004,'leather')
        tassel(body,p+Vector((side*.013,.014,.038)),.050,'gilt' if templar else 'wine')
    body.loft([(0,.022,back+.003,.108,.150),(0,.024,back+.021,.104,.134),
               (0,.037,back+.035,.092,.119)],'hide',12)
    return surface


def tassel(b,p,length,dye):
    x,y,z=p
    b.loft([(x,y,z-length,.008,.009),(x,y,z-length*.78,.010,.011),
            (x,y,z-.003,.003,.004)],dye,5,(True,False))


def scaled(p):
    _,x,y,z=BREEDS['knight']
    return Vector((p[0]*x,p[1]*y,p[2]*z))


def crinet(mesh, templar):
    head = mesh.brush('HorseHead')
    # Plate lames follow the arched crest; the central bright rib reads at RTS scale.
    for j in range(2,8):
        def crest(t,a,offset):
            sec=[v*(1-t)+w*t for v,w in zip(NECK_LINE[j],NECK_LINE[j+1])]
            return scaled(cervical_point(sec,pi/2+a,offset))
        low=-1.42 if templar else -2.22
        angles=[low+(-2*low)*i/9 for i in range(10)]
        tag='pewter' if templar else ('bronze' if j%2==0 else 'darkmetal')
        for lo,hi,raise0,raise1,dye in ((0,.09,.017,.019,'gilt'),(.09,.83,.019,.008,tag),
                                         (.83,1,.008,.015,'silver' if templar else 'scale')):
            head.fabric([[crest(t,a,ofs) for a in angles] for t,ofs in ((lo,raise0),(hi,raise1))],dye,True)
        if templar:
            for sign in (-1,1):
                braid(head,[crest(.23,sign*.19,.020),crest(.49,sign*.46,.021),
                            crest(.76,sign*.78,.015)],.0023,'gilt')


def chamfron(mesh,templar):
    head=mesh.brush('HorseHead')
    def bridge(i,u,extra):
        return scaled(face_point(i,pi/2+u,extra))
    course=[(1,.60),(2,1.05),(3,.93),(4,.69),(5,.62),(6,.81),(7,.56),(8,.23)]
    for (i,w),(j,v) in zip(course,course[1:]):
        if not templar and j not in (2,3,7,8): continue
        angles=[-1,-.80,-.35,-.09,0,.09,.35,.80,1]
        for a,b in zip(angles,angles[1:]):
            def at(n,k,u):
                return bridge(n,k*u,.009+.005*(1-abs(u)))
            dye='gilt' if abs((a+b)/2)>.88 or abs((a+b)/2)<.09 else ('silver' if templar else 'bronze')
            head.fabric([[at(n,k,u) for u in (a,b)] for n,k in ((i,w),(j,v))],dye)
    centre=bridge(3,0,.021)
    head.rod(centre,centre+Vector((0,-.011,.014)),.023,.016,'gilt',12)
    head.jewel(centre+Vector((0,-.013,.017)),(.010,.009,.011),'ivory' if templar else 'wine')


def peytral(mesh,shape):
    # Engraved V-shaped breastplate separate from the navy cloth beneath.
    chest=mesh.brush('Withers')
    def breast(a,v,offset=0):
        rel=abs(a)/1.55
        t=.28+.12*rel+v*(.33-.17*rel)*(.78+.22*cos(2*a))
        return shape(a,t,.021+offset)
    angles=[-1.55+3.1*j/18 for j in range(19)]
    for lo,hi,tag in ((0,.07,'gilt'),(.07,.33,'pewter'),(.33,.39,'silver'),(.39,.92,'pewter'),(.92,1,'gilt')):
        chest.fabric([[breast(a,x) for a in angles] for x in (lo,hi)],tag,True)
    for mirror in (-1,1):
        for j in range(3):
            a=.27+j*.41
            points=[breast(mirror*(a+dx),y,.006) for dx,y in
                    ((-.16,.66),(-.07,.49),(.03,.34),(.13,.31),(.17,.39),(.13,.49),(.06,.44))]
            braid(chest,points,.0029,'gilt')
    p=breast(0,.59,.012)
    chest.jewel(p,(.022,.014,.030),'gilt')

