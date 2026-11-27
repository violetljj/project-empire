"""Build the eight M9 civilization heroes from their approved turnaround sheets."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from math import cos, pi, sin, tau, radians

import bpy
from mathutils import Matrix, Vector

import m9_hero_helpers as costumes
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_elite_infantry import perform
from gen_m9_core_military import finish_military_pbr
from gen_m9_organic_core import BODY_PIGMENTS, limb_rings, portrait
from gen_mounted_elites import mounted_attack
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, pigments
from infantry_costumes import feather
from m9_cavalry_helpers import HORSE_COLORS, warhorse
from unit_mesh import Brush, UnitMesh
from unit_motion import animate_unit, ground_fall

RIDERS = ('templar_paladin', 'steppe_mangudai', 'imperial_camel', 'cataphract')
INFANTRY = ('repeater_crossbowman', 'jaguar_warrior', 'frost_berserker', 'hand_cannoneer_guard')
LANCERS = ('templar_paladin', 'cataphract')
DYES = BODY_PIGMENTS | HORSE_COLORS | {
    'nomad_lamella':('65524d','lamellar'), 'gilded_mail':('bb934f','mail'),
    'earthcloth':('58493a','cloth'), 'lacquer':('b33928','armour'), 'gold':('d0a056','gold'),
    'mask_gold':('cfa95c','armour'),
    'bronze':('a87646','bronze'), 'jade':('387d70','armour'), 'indigo':('293b56','cloth'),
    'plume':('ad4733','cloth'), 'roundel':('997a48','wood'), 'sun':('d09b42','gold'),
    'obsidian':('343749','armour'), 'pitch':('282933','armour'), 'leopard':('c58f4e','fur'),
    'fur':('b6b6b2','fur'), 'smoke':('797b7a','fur'), 'reed':('baa382','rope'),
    'wood':('875737','wood'), 'teal':('288472','cloth'), 'silk':('29498b','cloth'),
    'wine':('642f5c','cloth'), 'surcoat':('86456f','cloth'), 'scale':('be965b','lamellar'),
    'ivory':('ebd7a6','cloth'), 'darkmetal':('4b5056','armour'), 'flax':('c29e77','fur'),
    'black':('252126','leather'), 'white':('e4dbbf','cloth'), 'red':('9a392b','cloth'),
}
PROFILES = BASE_PROFILE | {k:v[1] for k,v in (COLORS | DYES).items()}
PROFILES.update(silver='armour', pewter='armour', steelblue='armour', steel='armour')


class ClothBrush(Brush):
    def fabric(self, rows, pigment, flip=False):
        # Unlike a closed solid, an open, pleated sheet needs a consistent winding.
        cols = len(rows[0])
        start = len(self.mesh.vertices)
        self.mesh.vertices.extend(Vector(p)+self.offset for row in rows for p in row)
        self.mesh.groups.setdefault(self.bone, []).extend(range(start,len(self.mesh.vertices)))
        for j in range(len(rows)-1):
            for i in range(cols-1):
                a = start+j*cols+i
                face = (a,a+1,a+1+cols,a+cols)
                self.mesh.faces.append(face[::-1] if flip else face)
                self.mesh.face_materials.append(pigment)


class HeroMesh(UnitMesh):
    def brush(self, bone, height=0):
        return ClothBrush(self,bone,Vector((0,0,height)))


def hero_mesh(kind):
    mesh = HeroMesh(kind)
    pigments(mesh)
    skin = {'jaguar_warrior':'a8704d', 'steppe_mangudai':'bd845f', 'imperial_camel':'af7858'}
    for name,(code,_) in DYES.items():
        if name == 'complexion':
            code = skin.get(kind,code)
        srgb = [int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear = [v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in srgb]
        mesh.palette[name] = make_pbr_material('M9 '+name,(*linear,1))
    return mesh


def build_camel(mesh):
    """A single-humped dromedary with independent rib, neck and phalange contours."""
    mesh.bone('Withers',(0,-.010,.634),'Root')
    mesh.bone('HorseHead',(0,-.244,.668),'Withers')
    mesh.bone('Tail',(0,.329,.749),'Withers')
    body,head,tail=(mesh.brush(n) for n in ('Withers','HorseHead','Tail'))
    flank=[(-.310,.042,.707,.592,.512),(-.267,.105,.766,.598,.443),
           (-.190,.130,.811,.614,.435),(-.092,.140,.833,.631,.450),(-.019,.153,.840,.644,.472),
           (.052,.154,.892,.654,.497),(.109,.147,.948,.660,.513),(.159,.138,.958,.662,.529),
           (.205,.134,.901,.658,.535),(.249,.144,.827,.645,.530),(.305,.131,.804,.652,.549),
           (.348,.082,.766,.661,.600),(.371,.035,.726,.672,.642)]
    angles=[tau*i/14 for i in range(14)]
    body.sections([[(w*cos(a)*(1-.23*max(0,sin(a))),y,mid+(sin(a)**1.5 if sin(a)>0 else sin(a))*
                     (top-mid if sin(a)>0 else mid-floor)) for a in angles]
                   for y,w,top,mid,floor in flank],'dun_coat')
    # Sections follow the ventral chest, throat and rising pole, curving forward under the jaw.
    neck=[(.525,-.243,.076,.074),(.623,-.274,.111,.103),(.693,-.306,.106,.113),
          (.741,-.349,.091,.102),(.777,-.397,.073,.081),(.816,-.437,.060,.064),
          (.871,-.456,.048,.055),(.938,-.458,.043,.052),(1.007,-.469,.041,.047),
          (1.053,-.493,.047,.047),(1.077,-.509,.039,.039)]
    head.loft([(0,y,z,w,d) for z,y,w,d in neck],'dun_coat',12,OPEN)
    cranium=[(-.467,.025,1.091,1.039),(-.490,.054,1.119,1.019),(-.526,.062,1.132,1.012),
             (-.561,.060,1.125,1.002),(-.595,.048,1.101,1.003),(-.627,.044,1.083,1.011),
             (-.663,.043,1.074,1.014),(-.681,.035,1.061,1.018)]
    head.sections([[(w*cos(a)*(1+.12*sin(a)),y,(hi+lo)/2+(hi-lo)/2*sin(a)) for a in angles]
                   for y,w,hi,lo in cranium],'dun_coat')
    for side in (-1,1):
        s=side
        head.loft([(s*.042,-.474,1.093,.017,.023),(s*.054,-.459,1.120,.020,.023),
                   (s*.061,-.448,1.143,.014,.015),(s*.064,-.444,1.148,.006,.007)],'dun_coat',8)
        head.jewel((s*.063,-.457,1.128),(.006,.008,.012),'bridle_tan')
        head.jewel((s*.059,-.552,1.089),(.007,.014,.008),'horse_lash')
        head.jewel((s*.064,-.554,1.089),(.003,.006,.004),'horse_iris')
        head.jewel((s*.067,-.556,1.092),(.0015,.002,.0015),'ivory')
        braid(head,[(s*.057,-.543,1.098),(s*.063,-.553,1.100),(s*.057,-.567,1.095)],.003,'bridle_tan')
        # Deep, split upper lip and separately rolled nostril remain visible beyond the bit.
        head.loft([(s*.016,-.668,1.026,.019,.024),(s*.019,-.667,1.041,.027,.023),
                   (s*.019,-.664,1.055,.023,.022)],'flax',8)
        head.jewel((s*.037,-.660,1.061),(.006,.012,.005),'muzzle_velvet')
        braid(head,[(s*.029,-.685,1.029),(s*.040,-.661,1.025),(s*.046,-.624,1.024)],.002,'welt')
        braid(head,[(s*.054,-.501,1.102),(s*.063,-.555,1.067),(s*.047,-.635,1.040)],.006,'bridle_tan')
        head.jewel((s*.048,-.635,1.040),(.008,.010,.010),'gilt')
        head.loft([(s*.049,-.629,.992,.009,.009),(s*.049,-.629,.995,.013,.011),
                   (s*.049,-.630,1.023,.004,.004)],'madder',6)
        for fore in (True,False):
            name=('Front' if fore else 'Hind')+('.R' if s<0 else '.L')
            x=s*(.093 if fore else .104)
            y=-.205 if fore else .252
            knee=y-.005 if fore else y+.069
            mesh.bone(name,(x,y,.634),'Withers')
            mesh.bone(name+'.lower',(x,knee,.322),name)
            top,leg=(mesh.brush(n) for n in (name,name+'.lower'))
            ankle=y-.010 if fore else y+.010
            advance=(.029 if fore else -.038)*s
            top.loft([(x,knee,.306,.021,.026),(x,knee,.330,.030,.038),(x,y+.012,.391,.026,.037),
                      (x,y+(.019 if fore else -.032),.466,.039,.053),(x,y,.543,.048,.070),
                      (x-s*.008,y,.625,.056,.082),(x-s*.029,y+.010,.700,.036,.056)],'dun_coat',9,OPEN)
            leg.loft([(x,ankle+advance,.028,.027,.037),(x,ankle+advance+.007,.054,.027,.036),
                      (x,ankle+advance+.020,.092,.020,.024),(x,knee+.007+advance*.4,.207,.018,.022),
                      (x,knee,.291,.020,.024),(x,knee,.323,.028,.036),(x,knee,.339,.022,.028)],
                     'dun_coat',8,OPEN)
            for toe in (-1,1):
                xx=x+toe*.014
                leg.loft([(xx,ankle+advance-.027,0,.017,.043),(xx+toe*.002,ankle+advance-.026,.013,.019,.046),
                          (xx,ankle+advance-.021,.028,.018,.040),(x+toe*.009,ankle+advance,.043,.017,.024)],
                         'hoof_horn',8,(True,False))
    tail.loft([(0,.412,.346,.009,.014),(0,.409,.402,.017,.024),(0,.410,.457,.011,.013)],'mane_root',8)
    tail.loft([(0,.410,.450,.010,.014),(0,.392,.517,.012,.017),(0,.375,.624,.016,.021),
               (0,.337,.746,.028,.026)],'dun_coat',8,OPEN)
    return .846,.154


def eastern_saddle(mesh, camel, back, width):
    b=mesh.brush('Withers')
    for s in (-1,1):
        rows=[[] for _ in range(5)]
        for i in range(9):
            t=i/8
            u=2*t-1
            y=(-.197+.509*t) if camel else (-.116+.347*t)
            z=(.83,.837,.851,.871,.910,.96,.961,.883,.823)[i] if camel else back+.017-.035*u*u
            hem=back-(.271 if camel else .192)+.040*u*u
            flank=width+.015*(1-u*u)
            for row,(x,h) in zip(rows,((.008,z),(.65*width,z-.035 if not camel else back-.013),
                                        (flank,back-.080),(flank+.009,hem+.050),(flank+.011,hem))):
                row.append((s*x,y,h+.005*cos(i*pi)*abs(x)))
        b.fabric(rows[:4],'team',s>0)
        b.fabric(rows[3:],'ochre',s>0)
        # A woven diamond border surrounds the long flanks, clearly below the boot.
        for i in range(8):
            strip=[[Vector(rows[r][c]) for c in (i,i+1)] for r in (3,4)]
            diamonds=[strip[0][0].lerp(strip[1][0],.50),strip[0][0].lerp(strip[0][1],.50),
                      strip[0][1].lerp(strip[1][1],.50),strip[1][1].lerp(strip[1][0],.50)]
            center=sum(diamonds,Vector())/4
            b.solid([center.lerp(v,.77)+Vector((s*.002,0,0)) for v in diamonds],[(0,1,2,3)],'silk')
            if camel and i%2==0:
                x,y,z=rows[4][i]
                b.rod((x,y,z),(x,y,z-.022),.003,.004,'ochre',5,OPEN)
                b.loft([(x,y,z-.060,.012,.013),(x,y,z-.054,.014,.015),(x,y,z-.023,.004,.005)],'madder',7)
    b.loft([(0,-.014,back-.010,.110,.122),(0,-.014,back+.024,.086,.098)],'hide',10)


def eastern_armour(mesh,camel,seat):
    head=mesh.brush('Head',seat)
    b=mesh.brush('Chest',seat)
    armor='gilded_mail' if camel else 'nomad_lamella'
    # The quilted undercoat shows at the elbows and below the front lames.
    sleeved={i for side in ('R','L') for bone in ('Arm.','Fore.','Thigh.') for i in mesh.groups[bone+side]}
    for i,(face,tag) in enumerate(zip(mesh.faces,mesh.face_materials)):
        if face[0] in sleeved and tag in (armor,'hide','earthcloth'):
            mesh.face_materials[i]='quill' if camel else 'silk'
    # Smooth, close-fitting cuirass and separate lamellar bands leave the waist drawn in.
    heights=[(.079,.081,.060),(.110,.083,.065),(.152,.092,.074),(.190,.104,.077),
             (.212,.104,.073),(.229,.073,.057)]
    for j in range(len(heights)-1):
        rings=[(0,-.002,h,w,d) for h,w,d in heights[j:j+2]]
        if j in (1,3):
            b.loft(rings,armor,12,OPEN)
        if not camel and j<4:
            h,w,d=heights[j+1]
            b.loft([(0,-.002,h-.005,w+.001,d+.001),(0,-.002,h,w+.001,d+.001)],'hide',12,OPEN)
    b.loft([(0,-.001,.075,.085,.064),(0,-.001,.090,.084,.064)],'gilt',12,OPEN)
    for s,label in ((-1,'R'),(1,'L')):
        arm=mesh.brush('Arm.'+label,seat)
        for j in range(3 if not camel else 1):
            z=.182+.012*j
            arm.loft([(s*(.113-.004*j),0,z,.045,.048),(s*(.112-.004*j),0,z+.005,.047,.050),
                      (s*.106,0,z+.022,.039,.041)],armor,9,OPEN)
        b.plate([(s*.070,-.038,.084),(s*.084,.071,.077),(s*.113,.095,-.101),
                 (s*.155,-.036,-.135),(s*.133,-.078,-.074)],(.004,0,0),armor)
    if camel:
        cloth=[[] for _ in range(5)]
        for i in range(13):
            u=(i-6)/6
            fold=.007*cos(u*pi*4)
            for row,(w,y,z) in zip(cloth,((.035,.039,.246),(.115,.077,.211),(.125,.116,.152),
                                         (.142,.177,.029),(.147,.204,-.017))):
                row.append((u*w,y-.059*u*u+fold,z+.045*u*u))
        b.fabric(cloth[:-1],'team')
        b.fabric(cloth[-2:],'ochre')
        for i in range(4):
            z=.334+i*.011
            w=.065-i*.0016
            wraps=[]
            for h,r in ((0,w-.001),(.014,w+.002)):
                wraps.append([(r*cos(a),.003+(r-.002)*sin(a),z+h+.008*sin(a+.78*i))
                              for a in (tau*j/12 for j in range(12))])
            head.sections(wraps,'ivory' if i%2 else 'quill',OPEN)
        head.loft([(0,.005,.375,.048,.048),(0,.009,.393,.038,.038),
                   (0,.011,.410,.019,.020),(0,.012,.425,.004,.004)],'steelblue',12)
        head.fabric([[(-.029,.040,.354),(.011,.064,.351),(.041,.048,.355)],
                     [(-.027,.060,.319),(.017,.076,.312),(.045,.056,.317)],
                     [(-.039,.062,.263),(.006,.081,.253),(.033,.075,.263)]],'quill')
        head.jewel((0,-.058,.358),(.009,.004,.012),'gold')
    else:
        head.loft([(0,.003,.337,.067,.064),(0,.004,.344,.068,.065),
                   (0,.005,.356,.063,.060)],'gilt',14,OPEN)
        head.loft([(0,.005,.351,.065,.061),(0,.006,.377,.054,.051),(0,.009,.404,.025,.025),
                   (0,.013,.425,.009,.009)],'steelblue',14)
        for s in (-1,1):
            head.plate([(s*.059,-.025,.345),(s*.063,.051,.346),(s*.065,.057,.283),
                        (s*.060,-.012,.288)],(s*.004,0,0),'nomad_lamella')
        head.loft([(0,.014,.423,.009,.011),(0,.019,.450,.013,.017),(0,.042,.470,.017,.022),
                   (0,.070,.472,.021,.022),(0,.095,.457,.019,.025),(0,.111,.426,.014,.017),
                   (.002,.127,.400,.005,.008)],'team',8)


def east_rider(mesh,kind,back,width,seat,hands):
    camel=kind=='imperial_camel'
    eastern_saddle(mesh,camel,back,width)
    eastern_armour(mesh,camel,seat)
    petral=mesh.brush('HorseHead' if camel else 'Withers')
    mail='gilded_mail' if camel else 'nomad_lamella'
    from mathutils.bvhtree import BVHTree
    chest_skin=set(mesh.groups['Withers']) | set(mesh.groups['HorseHead'])
    skin=BVHTree.FromPolygons(mesh.vertices,[f for f,tag in zip(mesh.faces,mesh.face_materials)
                              if tag=='dun_coat' and f[0] in chest_skin])
    def brisket(u,v):
        a=u*pi/2
        if camel:
            x,y,z=((.059+.088*v)*sin(a),-.435+.189*v-(.069+.041*v)*cos(a),
                   .871-.233*v-.039*cos(a)*v)
        else:
            x,y,z=((.096+.064*v)*sin(a),-.210+.039*v-(.114+.040*v)*cos(a),
                   .658-.154*v-.051*v*cos(a))
        contact=skin.ray_cast((x,-1,z),(0,1,0))[0]
        if contact is not None:
            y=min(y,contact.y-.006)
        return x,y,z
    for j in range(3):
        rows=[[brisket((i-6)/6,t) for i in range(13)] for t in (j/3,(j+.87)/3,(j+1)/3)]
        petral.fabric(rows[:2],mail,True)
        petral.fabric(rows[1:],'gilt',True)
    if camel:
        for i in range(9):
            x,y,z=brisket((i-4)/4.5,1)
            petral.loft([(x,y,z-.036,.002,.002),(x,y,z-.014,.009,.009),(x,y,z,.005,.005)],'gold',5)
        w=mesh.brush('Fore.R',seat)
        hand=hands['R']
        base=hand+Vector((-.006,-.002,.047))
        w.rod(hand-Vector((0,0,.045)),base,.010,.009,'welt',7)
        w.rod(base+Vector((-.034,0,-.004)),base+Vector((.033,0,.004)),.008,.007,'gilt',6)
        edge=[(0,0),(.024,.003),(.026,.103),(.040,.204),(.063,.292),
              (.086,.342),(.062,.318),(.029,.261),(.007,.173),(-.003,.072)]
        w.plate([base+Vector((-.15*y,-x,y)) for x,y in edge],(.009,0,0),'silver')
    else:
        b=mesh.brush('Fore.L',seat)
        hand=hands['L']
        for sign,joint in ((1,'UpperString'),(-1,'LowerString')):
            pts=[hand+Vector((x,y,sign*h)) for x,y,h in
                 ((0,0,0),(.006,-.003,.054),(.013,.014,.125),(.013,.069,.198),(.012,.048,.249))]
            for j,(a,c) in enumerate(zip(pts,pts[1:])):
                b.rod(a,c,.010-.0012*j,.009-.0012*j,'gold' if j in (1,3) else 'ochre',7,OPEN)
            mesh.bone(joint,pts[-1]+Vector((0,0,seat)),'Fore.L')
            mesh.brush(joint,seat).rod(pts[-1],hand+Vector((.012,.048,0)),.002,.002,'quill',4,OPEN)
        q=mesh.brush('Chest',seat)
        lo,hi=Vector((-.042,.063,.049)),Vector((-.146,.097,.262))
        q.rod(lo,hi,.023,.035,'hide',8)
        q.rod(lo.lerp(hi,.87),hi,.036,.036,'gilt',8,OPEN)
        for j in range(5):
            a=hi+Vector(((j-2)*.009,0,-.013))
            tip=a+Vector((-.029,.015,.083+.007*(j%2)))
            q.rod(a,tip,.002,.002,'wood',4,OPEN)
            feather(q,tip-Vector((-.012,.007,.031)),tip,.006,'ivory' if j%2 else 'madder')
        mesh.palette['dun_coat']=mesh.palette['sienna_coat']


def heraldic_cross(brush, surface, w, h):
    """Sew a flared cross in five patches that follow the underlying fabric."""
    for axis in (-1,1):
        for horizontal in (False,True):
            row = []
            for v,r in ((.18,.19),(.60,.26),(1,.37)):
                row.append([surface(axis*v*w,q*r*h) if horizontal
                            else surface(q*r*w,axis*v*h) for q in (-1,0,1)])
            brush.fabric(row,'ivory')
    brush.fabric([[surface(x*w,y*h) for x in (-.19,.19)] for y in (-.19,.19)],'ivory')


def western_barding(mesh, templar, back):
    from mathutils.bvhtree import BVHTree
    from m9_cavalry_helpers import BREEDS, NECK_LINE, cervical_point
    # Cut the cloth against the new horse's actual ribs, shoulder and stifle.
    # A continuous circumference closes the breast and the croup around the tail.
    jacket = {i for name in ('Withers','Front.L','Front.R','Hind.L','Hind.R')
              for i in mesh.groups[name]}
    skin = [f for f,tag in zip(mesh.faces,mesh.face_materials)
            if tag=='seal_coat' and f[0] in jacket]
    tree = BVHTree.FromPolygons(mesh.vertices,skin)
    body = mesh.brush('Withers')
    def cloth(a,v,extra=0):
        s,c = sin(a),cos(a)
        direction = Vector((.195*s,-.375*c,0)).normalized()
        top=Vector((.051*s,.031-.290*c,1.26))
        upper=tree.ray_cast(top,(0,0,-1))[0].z+.010
        lower = back-.295+.049*c*c+.016*cos(12*a) if templar else back-.268+.032*c*c
        z = upper+(lower-upper)*v
        def radius(h):
            origin = Vector((0,.031,h))
            hit = tree.ray_cast(origin+direction*.85,-direction)[0]
            return (hit-origin).dot(direction) if hit is not None else 0.
        # Once clear of the ribcage the woven fabric hangs freely down the haunch.
        outer=max(radius(z),radius(max(z,back-.112)),radius(max(z,back-.171)))
        fall=min(1.,v*3)
        r=outer+.008+.009*fall+.0065*cos(12*a)*fall+extra
        join=min(1.,v/.25)
        return (top.x*(1-join)+direction.x*r*join,
                top.y*(1-join)+(.031+direction.y*r)*join,z)
    stations=36 if templar else 20
    angles=[tau*i/stations for i in range(stations+1)]
    levels=(0,.17,.34,.53,.73,.79,.94,1)
    for j,(lo,hi) in enumerate(zip(levels,levels[1:])):
        tag='team' if templar or j==5 else 'scale'
        if j==6 or (not templar and j==4): tag='gilt'
        body.fabric([[cloth(a,v) for a in angles] for v in (lo,hi)],tag,True)
    if templar:
        for a in (-.89,.89,2.31,-2.31):
            heraldic_cross(body,lambda x,y:cloth(a+x,.62-y,.005),.26,.22)
    else:
        # Embossed teardrop plates run in offset rows around the horse's barrel.
        for row in range(2):
            for j in range(18):
                a=tau*(j+.5*(row%2))/18
                v=.36+row*.17
                hull=[cloth(a+u,v+w,.006) for u,w in
                      ((-.160,0),(.160,0),(.148,.100),(0,.177),(-.148,.100))]
                body.solid(hull+[cloth(a,v+.056,.013)],
                           [(i,(i+1)%5,5) for i in range(5)],'gilt' if (row+j)%6==0 else 'scale')
        for j in range(20):
            a=tau*(j+.5)/20
            body.solid([cloth(a+x,.866+y,.005) for x,y in
                        ((0,-.058),(.063,0),(0,.058),(-.063,0))],[(0,1,2,3)],'gilt')
        head=mesh.brush('HorseHead')
        _,sx,sy,sz=BREEDS['knight']
        for lower,upper in ((2,3),(3,4),(4,5),(5,6),(6,8)):
            rows=[]
            for station,offset in ((lower,.006),(upper,.004)):
                row=[cervical_point(NECK_LINE[station],pi*j/6,offset) for j in range(13)]
                rows.append([(x*sx,y*sy,z*sz) for x,y,z in row])
            head.fabric(rows,'scale' if upper%2 else 'gilt',True)
    # Tapered padded saddle sits clear of the cape and the ribbed skirt.
    body.loft([(0,.033,back+.002,.102,.144),(0,.039,back+.026,.105,.139),
               (0,.043,back+.035,.087,.121)],'leather',10)
    for s in (-1,1):
        braid(body,[(s*.086,-.035,back+.022),(s*.153,-.062,back-.032),
                    (s*.186,-.062,back-.105),(s*.203,-.025,back-.207)],.005,'leather')
    if templar:
        replace={'seal_coat':'blaze_white','mane_root':'ivory','mane_light':'flax'}
    else:
        replace={'silver':'mask_gold'}
    horse_bones={'Withers','HorseHead','Tail','Front.L','Front.R','Hind.L','Hind.R',
                 'Front.L.lower','Front.R.lower','Hind.L.lower','Hind.R.lower'}
    horse_vertices = {i for bone in horse_bones for i in mesh.groups.get(bone,())}
    for j,f in enumerate(mesh.faces):
        if f[0] in horse_vertices:
            mesh.face_materials[j]=replace.get(mesh.face_materials[j],mesh.face_materials[j])


def western_cape(chest,templar):
    from mathutils.bvhtree import BVHTree
    mesh=chest.mesh
    hind=set(mesh.groups['Withers'])|set(mesh.groups['Tail'])
    saddle=BVHTree.FromPolygons(mesh.vertices,[f for f in mesh.faces if f[0] in hind])
    # The mantle falls from the clavicles, clears the lumbar spine, then pools on the croup.
    def point(u,t,rise=0):
        a=(u-.5)*pi*1.14
        fold=.013*sin(8*pi*u+.4)*t
        x=sin(a)*(.084+.158*t+fold)
        y=.001+cos(a)*(.053+.033*t)+(.397-.130*abs(2*u-1))*t**1.58+rise
        z=.245-.355*t-.080*t*abs(2*u-1)**1.7+.012*cos(8*pi*u)*t
        if y>.07:
            hit=saddle.ray_cast((x,y,1.4),(0,0,-1))[0]
            if hit is not None:
                z=max(z,hit.z-chest.offset.z+.011+.005*cos(6*pi*u))
        return (x,y,z+rise*.46)
    levels=(0,.11,.14,.43,.73,.97,1)
    columns=14 if templar else 10
    for i,(lo,hi) in enumerate(zip(levels,levels[1:])):
        tag='gilt' if i in (1,5) else 'team' if templar or i==0 else 'wine'
        chest.fabric([[point(j/columns,v) for j in range(columns+1)] for v in (lo,hi)],tag)
    if templar:
        heraldic_cross(chest,lambda x,y:point(.5+x,.48-y,.007),.14,.21)
    else:
        for j in range(9):
            a=(j+.5)/9
            chest.solid([point(a+x,.06+y,.003) for x,y in
                         ((0,-.038),(.02,0),(0,.039),(-.02,0))],[(0,1,2,3)],'gilt')


def western_helm(mesh,templar,seat):
    b=mesh.brush('Head',seat)
    # A sealed great helm covers the sculpted skull. The bronze Byzantine mask
    # instead takes the new rider's cheekbones, eyes and lips as its actual cast.
    head=set(mesh.groups['Head'])
    if templar:
        keep=[i for i,f in enumerate(mesh.faces) if f[0] not in head]
        mesh.faces=[mesh.faces[i] for i in keep]
        mesh.face_materials=[mesh.face_materials[i] for i in keep]
        b.loft([(0,-.006,.251,.038,.041),(0,-.007,.269,.051,.057),
                (0,-.006,.324,.061,.065),(0,-.001,.372,.058,.060),
                (0,.001,.388,.050,.050),(0,.001,.395,.038,.040)],'silver',14)
        # A recessed eye band and flared crosspiece wrap the planes of the visor.
        for s in (-1,1):
            # Draw the slit on the cylinder; a straight chord disappears into its cheeks.
            rows=[]
            for z in (.322,.337,.342):
                rows.append([(s*.063*sin(a),-.006-.068*cos(a),z+.003*sin(a))
                             for a in (.06,.35,.65,.95,1.21)])
            b.fabric(rows[:2],'horse_lash',s<0)
            b.fabric(rows[1:],'mask_gold',s<0)
            for j in range(5):
                t=j/4
                root=Vector((s*(.046+.021*t),-.006,.327+.018*t))
                tip=Vector((s*(.109+.017*sin(pi*t)),.004+.047*t,.367+.124*t))
                bend=root.lerp(tip,.49)+Vector((s*.024,-.007,0))
                w=.017
                b.solid([root,bend+Vector((s*w,0,-.008)),tip,
                         bend+Vector((-s*w,0,.009)),bend+Vector((0,-.008,0))],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)],'mask_gold' if j%2 else 'gilt')
            b.jewel((s*.055,-.006,.335),(.008,.014,.016),'gilt')
        b.plate([(-.005,-.064,.371),(.005,-.064,.371),(.010,-.074,.328),
                 (.006,-.065,.271),(0,-.064,.262),(-.006,-.065,.271),(-.010,-.074,.328)],
                (0,.004,0),'mask_gold')
        return
    visible=[i for i,f in enumerate(mesh.faces) if f[0] not in head or
             min(mesh.vertices[j].z for j in f)<seat+.333]
    mesh.faces=[mesh.faces[i] for i in visible]
    mesh.face_materials=[mesh.face_materials[i] for i in visible]
    for i,f in enumerate(mesh.faces):
        if f[0] in head:
            pigment=mesh.face_materials[i]
            mesh.face_materials[i]='darkmetal' if pigment in ('eye','iris','ebony') else 'mask_gold'
    b.loft([(0,.002,.331,.056,.060),(0,.003,.339,.062,.065),(0,.004,.357,.060,.064),
            (0,.006,.377,.047,.054),(0,.008,.391,.021,.027)],'gilt',14)
    for s in (-1,1):
        b.plate([(s*.053,-.026,.337),(s*.063,.019,.341),(s*.058,.039,.290),
                 (s*.046,.002,.265)],(s*.002,0,0),'gold')
    b.jewel((0,.011,.392),(.019,.030,.020),'gilt')
    locks=[(.011,.393,.012),(.025,.424,.024),(.052,.441,.031),(.082,.441,.034),
           (.115,.414,.036),(.138,.373,.030),(.158,.333,.024),(.181,.288,.012),(.193,.267,.003)]
    for strand in (-1,1):
        rings=[]
        for j,(y,z,r) in enumerate(locks):
            ny,nz,_=locks[min(j+1,len(locks)-1)]
            py,pz,_=locks[max(0,j-1)]
            normal=Vector((0,-(nz-pz),ny-py)).normalized()
            p=Vector((strand*.35*r,y-.004*strand,z+.004*strand))
            rings.append([p+Vector((r*.73*cos(a),0,0))+normal*r*sin(a)
                          for a in [tau*i/7 for i in range(7)]])
        b.sections(rings,'wine' if strand<0 else 'surcoat')


def west_rider(mesh,kind,back,width,seat,hands):
    templar=kind=='templar_paladin'
    western_barding(mesh,templar,back)
    western_helm(mesh,templar,seat)
    chest=mesh.brush('Chest',seat)
    western_cape(chest,templar)
    if templar:
        torso=set(mesh.groups['Chest'])
        for j,f in enumerate(mesh.faces):
            if f[0] in torso and mesh.face_materials[j]=='steelblue':
                mesh.face_materials[j]='silver'
        heraldic_cross(chest,lambda x,y:(x,-.081+.23*abs(x)+.16*abs(y),.175+y),.028,.035)
        for s,label in ((-1,'R'),(1,'L')):
            arm=mesh.brush('Arm.'+label,seat)
            for t in (0,1):
                x=s*(.116-.009*t)
                h=.175+.021*t
                arm.loft([(x,0,h,.039,.043),(x,0,h+.005,.041,.045),
                          (x-s*.004,0,h+.020,.037,.042)],'silver',8,OPEN)
                arm.loft([(x,0,h,.040,.044),(x,0,h+.005,.042,.046)],'gilt',8,OPEN)
            knee=mesh.bones['Shin.'+label][0]
            mesh.brush('Shin.'+label).jewel((knee.x,knee.y-.023,knee.z),
                                             (.031,.018,.028),'silver')
            chest.jewel((s*.057,-.042,.224),(.010,.008,.010),'mask_gold')
    else:
        rider={i for joint,indices in mesh.groups.items()
               if joint.startswith(('Arm.','Fore.','Shin.','Thigh.')) or joint=='Chest'
               for i in indices}
        for j,f in enumerate(mesh.faces):
            if f[0] in rider and mesh.face_materials[j] in ('steelblue','pewter','silver'):
                mesh.face_materials[j]='scale'
        for row in range(2):
            for i in range(6):
                a=-pi+.21+(pi-.42)*i/5
                p=Vector(((.094+.002*row)*cos(a),(.074+.003*row)*sin(a)-.006,.135+.026*row))
                t=Vector((-sin(a),cos(a),0))*.015
                z=Vector((0,0,.024))
                chest.solid([p-t,p+t,p+t*.8-z*.7,p-z,p-t*.8-z*.7,p+Vector((cos(a),sin(a),0))*.004-z*.3],
                            [(j,(j+1)%5,5) for j in range(5)],'scale' if (row+i)%4 else 'gilt')
    lance=mesh.brush('Fore.R',seat)
    grip=Vector(hands['R'])
    direction=Vector((-.044,-.060,1)).normalized()
    def shaft(t):
        return grip+t*direction
    length=.535 if templar else .61
    lance.rod(shaft(-.36),shaft(length),.010,.006,'bark',8)
    for t in (-.32,.045,length-.032):
        lance.rod(shaft(t),shaft(t+.011),.011,.011,'gilt',7,OPEN)
    lance.rod(shaft(length),shaft(length+.072),.015,.0006,'silver' if templar else 'gold',6)
    if templar:
        def flag(u,v,side=0):
            cut=.050*(1-abs(2*v-1))*u**4
            return shaft(length-.019-.094*v)+Vector((.195*u-.72*cut+.011*sin(tau*u)+side*.002,
                .109*u-.44*cut-side*.003,.012*sin(tau*u)-.018*u+.022*u**3*cos(tau*v)))
        for lo,hi,tag in ((0,.08,'gilt'),(.08,.5,'team'),(.5,.92,'team'),(.92,1,'gilt')):
            lance.fabric([[flag(i/8,v) for i in range(9)] for v in (lo,hi)],tag)
        for side in (-1,1):
            heraldic_cross(lance,lambda x,y:flag(.29+x,.49-y,side),.125,.27)


def foot_sculpt(kind):
    return costumes.dress_person(hero_mesh(kind),kind)


def animate_foot(rig, kind):
    perform(rig, kind)
    if kind == 'frost_berserker':
        rig.animation_data.action = bpy.data.actions['death']
        root = rig.pose.bones['Root']
        for frame, t in ((1,0), (7,.12), (15,.56), (22,1), (28,.96), (34,.97)):
            # Stop short of a half-turn in glTF's Y-up root basis. Cubic quaternion
            # keys then stay in one hemisphere throughout the backward fall.
            root.rotation_euler = tuple(radians(t*v) for v in (-86,4,-8))
            root.keyframe_insert(data_path='rotation_euler', frame=frame, group='Root')
        ground_fall(rig, 34)
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        bpy.context.scene.frame_set(1)


def seated_anatomy(mesh, kind, seat, width):
    """Seat a six-head figure. Local Z=0 is the loaded surface of the saddle."""
    origin = Vector((0,0,seat))
    armored = kind in LANCERS
    archer = kind == 'steppe_mangudai'
    body = 'steelblue' if armored else 'nomad_lamella' if archer else 'gilded_mail'
    mesh.bone('Chest',origin+Vector((0,.005,.025)),'Withers')
    mesh.bone('Head',origin+Vector((0,.002,.249)),'Chest')
    chest = mesh.brush('Chest',seat)
    chest.loft([(0,.008,-.004,.080,.061),(0,.009,.032,.086,.066),
                (0,.006,.084,.068,.052),(0,.001,.124,.074,.054),
                (0,-.003,.177,.093,.071),(0,-.002,.211,.101,.061),
                (0,.002,.237,.064,.046),(0,0,.243,.039,.036)],body,12)
    chest.loft([(0,0,.225,.035,.032),(0,.002,.254,.031,.030),(0,0,.271,.030,.031)],
               'warm_skin',8,OPEN)
    # The same jaw/eyes/nose as the M9 organic figures; fitted about the chin, independently
    # of the mount. A covered crown continues the forehead section inside the headdress.
    first = len(mesh.vertices)
    portrait(mesh,'archer')
    head = mesh.brush('Head')
    head.loft([(0,.004,.954,.070,.067),(0,.004,.979,.060,.055),
               (0,.006,.994,.034,.033),(0,.007,1,.013,.013)],'complexion',9,(False,True))
    for p in mesh.vertices[first:]:
        p[:] = (p.x*.735,p.y*.735,seat+.258+(p.z-.834)*.735)
    hands = {}
    for s,side in ((-1,'R'),(1,'L')):
        hip = Vector((s*.071,.015,.018))
        knee = Vector((s*(width+.013),-.077,-.113))
        ankle = Vector((s*(width+.027),-.019,-.257))
        shoulder, elbow = Vector((s*.100,.002,.214)), Vector((s*.132,.007,.132))
        hand = Vector((s*.150,-.116,.184 if s<0 else .147))
        if archer:
            elbow = Vector((.141,-.067,.189) if s>0 else (-.145,.030,.175))
            hand = Vector((.180,-.177,.217) if s>0 else (.033,-.094,.195))
        for joint,point,parent in [('Thigh',hip,'Withers'),('Shin',knee,'Thigh.'+side),
                                   ('Arm',shoulder,'Chest'),('Fore',elbow,'Arm.'+side)]:
            mesh.bone(joint+'.'+side,origin+point,parent)
        thigh,shin,arm,fore = [mesh.brush(j+'.'+side,seat) for j in ('Thigh','Shin','Arm','Fore')]
        limb_rings(thigh,hip,knee,[(0,.040,.041),(.24,.048,.045),(.60,.040,.038),
                   (.85,.031,.030),(1,.029,.031)],'pewter' if armored else 'earthcloth',8,OPEN)
        limb_rings(shin,knee,ankle,[(0,.031,.033),(.22,.033,.034),(.49,.028,.030),
                   (.80,.019,.023),(1,.018,.021)],'steelblue' if armored else 'boot',8,OPEN)
        x,y,h = ankle
        shin.loft([(x,y-.014,h-.028,.025,.045),(x,y-.019,h-.022,.028,.051),
                   (x,y-.017,h-.012,.027,.049),(x,y-.005,h+.001,.022,.031),
                   (x,y,h+.019,.018,.021)],'pewter' if armored else 'boot',9)
        limb_rings(arm,shoulder,elbow,[(0,.034,.033),(.23,.038,.037),(.56,.030,.029),
                   (1,.023,.023)],body,8,OPEN)
        limb_rings(fore,elbow,hand,[(0,.024,.026),(.28,.027,.029),(.70,.020,.020),
                   (1,.015,.015)],'pewter' if armored else 'hide',7,OPEN)
        x,y,h = hand
        fore.loft([(x,y,h-.018,.013,.012),(x,y-.002,h-.011,.019,.015),
                   (x,y-.003,h+.008,.018,.015),(x,y,h+.018,.012,.013)],
                  'silver' if armored else 'complexion',7)
        fore.rod((x-s*.010,y-.005,h+.010),(x-s*.017,y-.013,h-.003),
                 .007,.005,'steelblue' if armored else 'warm_skin',5)
        hands[side] = hand
    return hands


def reins(mesh, kind, back, seat, hands):
    """Weight the leather ends to the bit and wrist, with the slack following the withers."""
    bow = kind == 'steppe_mangudai'
    bit = (.048,-.635,1.040) if kind=='imperial_camel' else (
        (.053,-.590,.762) if bow else (.061,-.632,.829))
    weights = []
    for s in (-1,1):
        start = Vector((s*bit[0],bit[1],bit[2]))
        end = (Vector((s*.095,-.085,back+.044)) if bow else
               hands['L']+Vector((s*.008,0,seat)))
        slack = start.lerp(end,.47)+Vector((s*.068,0,-.064))
        first = len(mesh.vertices)
        braid(mesh.brush('Withers'),[start,start.lerp(slack,.46),slack,end],.0028,'hide')
        for idx in range(first,len(mesh.vertices)):
            t = min(1,max(0,(mesh.vertices[idx].y-start.y)/(end.y-start.y)))
            weights.append((idx,max(0,1-1.9*t),0 if bow else max(0,1.8*t-.8)))
    return weights


def skin_mount(mesh, model, kind, coat_vertices, bindings):
    """Keep the continuous neckline and the hock overlap closed through the trot."""
    from pbr_craft import bake_pigment

    camel = kind == 'imperial_camel'
    groups = model.vertex_groups
    for idx in coat_vertices:
        point = mesh.vertices[idx]
        owner = groups[model.data.vertices[idx].groups[0].group].name
        if owner in ('Withers','HorseHead'):
            # The neck rises obliquely out of the shoulder. In the camel it curves
            # forwards earlier, while the hump belongs entirely to the barrel.
            axis = point.z-(1.45 if camel else 1.85)*point.y
            bend = (axis-(.93 if camel else 1.01))/(.39 if camel else .49)
            pair = ('Withers','HorseHead')
        elif owner.startswith(('Front.','Hind.')):
            upper = owner.removesuffix('.lower')
            knee = mesh.bones[upper+'.lower'][0].z
            if point.z <= knee+.049:
                pair,bend = (upper+'.lower',upper),(point.z-knee+.044)/.093
            else:
                hip = mesh.bones[upper][0].z
                pair,bend = (upper,'Withers'),(point.z-hip+.046)/.126
        else:
            continue
        t = max(0,min(1,bend))
        t = t*t*(3-2*t)
        groups[pair[0]].add([idx],1-t,'REPLACE')
        groups[pair[1]].add([idx],t,'REPLACE')
    for idx,bit,hand in bindings:
        for name,w in (('HorseHead',bit),('Withers',1-bit-hand),('Fore.L',hand)):
            groups[name].add([idx],w,'REPLACE')
    bake_pigment(model.data)
    tint = model.data.color_attributes['Pigment']
    for loop in model.data.loops:
        if loop.vertex_index in coat_vertices:
            z = mesh.vertices[loop.vertex_index].z
            t = min(1,max(0,(z-.065)/.29))
            deep = (.66 if camel else .53)*(1-t*t*(3-2*t))
            rgba = tint.data[loop.index].color
            rgba[:] = (rgba[0]*(1-deep),rgba[1]*(1-.92*deep),rgba[2]*(1-.78*deep),1)


def build(kind, output):
    reset_scene()
    mounted = kind in RIDERS
    if mounted:
        mesh = hero_mesh(kind)
        mesh.bone('Root', (0,0,0))
        breed = 'knight' if kind in LANCERS else 'cavalry_archer'
        back,width = build_camel(mesh) if kind=='imperial_camel' else warhorse(mesh,breed)
        coat_vertices = {v for f,tag in zip(mesh.faces,mesh.face_materials)
                         if tag in ('seal_coat','dun_coat') for v in f}
        seat = back+.035
        hands = seated_anatomy(mesh,kind,seat,width)
        dress = west_rider if kind in LANCERS else east_rider
        dress(mesh,kind,back,width,seat,hands)
        bindings = reins(mesh,kind,back,seat,hands)
    else:
        mesh = foot_sculpt(kind)
    # Preview pigment uses the royal blue of the sheets; the client replaces this slot per player.
    dye = mesh.palette['team']
    dye.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.032,.095,.31,1)
    rig = mesh.assemble()
    model = next(child for child in rig.children if child.type == 'MESH')
    model.data.calc_loop_triangles()
    triangles = len(model.data.loop_triangles)
    limit = 5800 if mounted else 3000
    if triangles > limit:
        raise ValueError(f'{kind}: {triangles} triangles exceed {limit}')
    if mounted:
        skin_mount(mesh,model,kind,coat_vertices,bindings)
    profiles = [PROFILES[tag] for tag in mesh.face_materials]
    finish_military_pbr(model, profiles)
    if kind == 'jaguar_warrior':
        costumes.paint_jaguar_pelt(model, profiles)
    if mounted:
        animate_unit(rig,'knight',True)
        mounted_attack(rig,kind)
        if kind == 'steppe_mangudai':
            costumes.draw_string(rig,hands,seat)
    else:
        animate_foot(rig, kind)
    costumes.ground_steps(rig,model,mounted,kind)
    export_glb(str(output / (kind+'.glb')), rigid_parts=not mounted, export_animation_mode='ACTIONS',
               export_skins=True, export_force_sampling=True, export_vertex_color='ACTIVE', export_tangents=True)
    print(f'[m9-hero] {kind}: {triangles}/{limit} triangles', flush=True)


if __name__ == '__main__':
    directory, only = generator_args(default_directory=Path(__file__).resolve().parents[2] /
                                    'client/public/assets/models/units')
    for asset in selected_assets((*RIDERS, *INFANTRY), only, key=str):
        build(asset, directory)
