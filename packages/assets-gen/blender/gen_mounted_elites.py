"""Five distinct painted horse-and-rider miniatures for the Castle Age pack."""
import argparse
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_utils import export_glb, reset_scene
from mounted_paint import PIGMENTS, apply_paint
from unit_mesh import Brush, UnitMesh
from unit_motion import animate_unit

KINDS=("cavalry_archer","templar_paladin","steppe_mangudai","imperial_camel","cataphract")
BOWS={"cavalry_archer","steppe_mangudai"}
LANCES={"templar_paladin","cataphract"}
OPEN=(False,False)

class PaintedBrush(Brush):
    def solid(self,vertices,faces,material):
        cloud=np.asarray(vertices)+np.asarray(self.offset)
        self.mesh.bounds.extend([(cloud.min(axis=0),cloud.max(axis=0))]*len(faces))
        super().solid(vertices,faces,material)

    def fabric(self, rows, pigment, flip=False):
        """Open patterned skin. Sew the same horizontal embroidery through every fold."""
        nr,nc=len(rows),len(rows[0])
        base=len(self.mesh.vertices)
        pts=[point for row in rows for point in row]
        faces=[]
        for r in range(nr-1):
            for c in range(nc-1):
                i=r*nc+c
                face=(i,i+1,i+nc+1,i+nc)
                faces.append(face[::-1] if flip else face)
        self.solid(pts,faces,pigment)
        # Unlike a convex solid, a folded sheet must consistently use its sewn front.
        for j,face in enumerate(faces):
            self.mesh.faces[len(self.mesh.faces)-len(faces)+j]=tuple(base+i for i in face)
        for r in range(nr):
            for c in range(nc):
                self.mesh.fabric_uv[base+r*nc+c]=(c/(nc-1),1-r/(nr-1))

class PaintedMount(UnitMesh):
    def __init__(self,kind):
        super().__init__(kind)
        dummy=self.palette["linen"]
        self.palette.update({k:dummy for k in PIGMENTS if k!="team"})
        self.fabric_uv={}
        self.bounds=[]

    def brush(self,bone,height=0):
        return PaintedBrush(self,bone,Vector((0,0,height)))


def barrel(brush,sections,pigment,n=8):
    start=len(brush.mesh.vertices)
    rings=[]
    for y,z,rx,rz in sections:
        rings.append([(rx*sin(2*pi*i/n),y,z+rz*cos(2*pi*i/n)) for i in range(n)])
    brush.sections(rings,pigment)
    if pigment=="horseface":
        for j,ring in enumerate(rings):
            y,z,rx,rz=sections[j]
            u=(y-sections[0][0])/(sections[-1][0]-sections[0][0])
            for i,point in enumerate(ring):
                brush.mesh.fabric_uv[start+j*n+i]=(u,(point[2]-z+rz)/(2*rz))


def mane_lock(brush, a, b, width, depth, pigment):
    x,y,z=a; dx,dy,dz=b
    brush.solid([(x-width,y,z),(x+width,y,z),(x,y-depth,z+.012),(x,y+depth,z),(dx,dy,dz)],
                [(0,2,1,3),(0,2,4),(2,1,4),(1,3,4),(3,0,4)],pigment)


def saddlecloth(body, kind, z, width):
    lengths={"cavalry_archer":(-.125,.215,.17),"templar_paladin":(-.255,.302,.29),
             "cataphract":(-.265,.303,.30),"steppe_mangudai":(-.146,.215,.18),
             "imperial_camel":(-.226,.27,.31)}
    front,rear,depth=lengths[kind]
    for side in (-1,1):
        # Six gores spread from the curved spine across the flank. The hem
        # scallops do not follow the rigid front/rear legs as they trot.
        rows=[[],[],[],[]]
        for i in range(7):
            t=i/6; y=front+(rear-front)*t
            taper=1-.29*abs(2*t-1)**2
            top=z+.185-.045*(2*t-1)**2
            hem=z+.033-depth+.018*cos(i*pi)+.039*(2*t-1)**2
            wind=.013*cos(i*1.52)
            rows[0].append((side*.020,y,top))
            rows[1].append((side*(width*.79*taper+.013),y,top-.026))
            rows[2].append((side*((width+.022)*(1+wind)*(.99-.08*abs(2*t-1))),y,top-.104))
            rows[3].append((side*((width+.032+wind)*(.99-.09*abs(2*t-1))),y+.008,hem))
        reverse=side>0
        if kind=="cataphract":
            armor=rows[:3]+[[(x,y,zz+.043) for x,y,zz in rows[3]]]
            body.fabric(armor,"scale",reverse)
            edge=[[(x+side*.0015,y,zz+.049) for x,y,zz in rows[3]],rows[3]]
            body.fabric(edge,"wine",reverse)
            # Purple embroidered trapper falls over the top half of each golden flank.
            short=[]
            for mix in (0,.58,1):
                short.append([tuple(Vector(a).lerp(Vector(b),mix)) for a,b in zip(rows[0],rows[2])])
            short=[[(x+side*.003,y,zz+.003) for x,y,zz in row] for row in short]
            body.fabric(short,"cloth",reverse)
        else:
            body.fabric(rows,"cloth",reverse)
        if kind=="imperial_camel":
            for i in (0,2,4,6):
                x,y,zz=rows[-1][i]
                body.jewel((x,y,zz-.023),(.015,.014,.033),"gold")
                body.loft([(x,y,zz-.092,.021,.020),(x,y,zz-.047,.011,.011)],"blue",4,OPEN)
        # The unmistakable bulk of the team dye stays constant at game distance.
        stripe=[[(x+side*.004,y,zz+.003) for x,y,zz in row] for row in rows[1:3]]
        for c in range(7):
            a,b=Vector(stripe[0][c]),Vector(stripe[1][c])
            stripe[0][c]=tuple(a.lerp(b,.18))
            stripe[1][c]=tuple(a.lerp(b,.61))
        body.fabric(stripe,"team",reverse)

def mount(mesh,kind):
    camel=kind=="imperial_camel"; pony=kind=="steppe_mangudai"
    coat={"imperial_camel":"camel","steppe_mangudai":"dun","templar_paladin":"chestnut",
          "cavalry_archer":"chestnut","cataphract":"creamhorse"}[kind]
    z=.58 if camel else .465 if pony else .505
    width=.15 if pony else .157 if kind=="cavalry_archer" else .177
    mesh.bone("Withers",(0,-.012,z),"Root")
    mesh.bone("HorseHead",(0,-.21,z+.067),"Withers")
    mesh.bone("Tail",(0,.30,z+.04),"Withers")
    body,head,tail=[mesh.brush(b) for b in ("Withers","HorseHead","Tail")]
    barrel(body,[(-.306,z+.006,.086,.095),(-.231,z+.014,width*.95,.172),
                 (-.092,z+.011,width,.161),(.064,z-.006,width*.97,.151),
                 (.202,z+.007,width,.145),(.294,z+.023,width*.79,.122),(.348,z+.018,.061,.064)],coat,10)
    if camel:
        # A real asymmetric hump sits above the saddle behind the rider.
        body.loft([(0,.118,z+.077,.146,.182),(0,.154,z+.185,.135,.138),
                   (0,.173,z+.297,.074,.082),(0,.19,z+.309,.032,.044)],"camel",9)
        head.loft([(0,-.186,z+.008,.115,.121),(0,-.278,z+.106,.088,.10),
                   (0,-.332,z+.233,.065,.072),(0,-.346,z+.373,.053,.060),
                   (0,-.390,z+.489,.056,.066)],coat,8,OPEN)
        ny=-.396; hz=z+.471
        barrel(head,[(-.558,hz-.034,.035,.036),(-.539,hz-.018,.064,.052),
                     (-.485,hz-.009,.067,.050),(ny-.032,hz+.014,.074,.073),
                     (ny+.015,hz+.014,.066,.064),(ny+.045,hz+.012,.042,.039)],"horseface")
        head.plate([(-.039,-.560,hz-.033),(0,-.569,hz-.042),(.039,-.560,hz-.033),
                    (.032,-.546,hz-.047),(-.032,-.546,hz-.047)],(0,.003,0),"beard")
        # The throat carries overlapping gold lamellae, leaving the distinctive
        # concave neck visible from either side.
        for i in (0,2,4):
            f=i/5; zz=z+.17+f*.25; yy=-.306-f*.060
            head.loft([(0,yy,zz,.074-f*.016,.073-f*.018),
                       (0,yy-.005,zz+.067,.069-f*.015,.067-f*.016)],"scale",7,OPEN)
        for side in (-1,1):
            x=side*.058
            head.jewel((x,-.425,hz+.027),(.013,.015,.012),"black")
            head.jewel((x+side*.011,-.432,hz+.032),(.005,.005,.004),"ivory")
            head.jewel((side*.048,-.539,hz-.004),(.010,.021,.009),"black")
            head.loft([(x,ny+.010,hz+.035,.029,.025),(x+side*.017,ny+.010,hz+.095,.024,.028),
                       (x+side*.014,ny+.016,hz+.111,.010,.012)],coat,5)
            head.rod((x,-.423,hz+.04),(x,-.526,hz-.031),.009,.008,"gold",4)
        # Extend the long upper neck before binding; the concave throat and elevated
        # blunt muzzle are visible even with the high orthographic game camera.
        high=hz-.025
        for vi in mesh.groups["HorseHead"]:
            v=mesh.vertices[vi]
            t=max(0,min(1,(v.z-z-.09)/.31))
            v.y-=.103*t
            v.z+=.079*t
        bit=(-.626,high+.079)
    else:
        head.loft([(0,-.189,z+.012,.125,.120),(0,-.223,z+.137,.116,.117),
                   (0,-.269,z+.240,.090,.10),(0,-.304,z+.31,.073,.078)],coat,8,OPEN)
        hz=z+(.300 if pony else .323)
        barrel(head,[(-.516,hz-.145,.046,.040),(-.504,hz-.134,.068,.051),
                     (-.458,hz-.10,.068,.054),(-.413,hz-.044,.077,.074),
                     (-.362,hz+.005,.083,.084),(-.320,hz+.012,.068,.070),
                     (-.294,hz+.010,.046,.046)],"horseface",8)
        for side in (-1,1):
            x=side*.054
            head.loft([(x,-.315,hz+.050,.028,.032),(x+side*.010,-.309,hz+.110,.024,.028),
                       (x+side*.019,-.300,hz+.148,.006,.010)],coat,5,OPEN)
            head.jewel((side*.073,-.399,hz+.004),(.010,.014,.009),"black")
            head.jewel((side*.084,-.406,hz+.009),(.004,.005,.004),"ivory")
            head.jewel((side*.053,-.506,hz-.115),(.012,.017,.011),"black")
            head.rod((side*.073,-.367,hz+.041),(side*.064,-.490,hz-.118),.011,.008,"leather",4,OPEN)
            head.jewel((side*.066,-.483,hz-.110),(.014,.018,.018),"gold")
        head.loft([(0,-.486,hz-.134,.071,.061),(0,-.477,hz-.112,.073,.066)],"leather",7,OPEN)
        for i in range(6):
            f=i/6
            y=-.299+.195*f
            zz=hz+.06-.236*f
            mane_lock(head,(0,y,zz),(.051,y+.071,zz-.074),.047,.031,"mane")
        if kind=="cataphract":
            head.plate([(-.067,-.392,hz+.033),(0,-.426,hz+.047),(.067,-.392,hz+.033),
                        (.049,-.477,hz-.061),(0,-.502,hz-.081),(-.049,-.477,hz-.061)],
                       (0,-.007,.006),"scale")
        elif kind in ("templar_paladin","cavalry_archer"):
            head.plate([(-.032,-.401,hz+.023),(0,-.420,hz+.038),(.033,-.401,hz+.023),
                        (.017,-.455,hz-.038),(0,-.475,hz-.068),(-.009,-.455,hz-.04)],(0,.007,0),"white")
        bit=(-.484,hz-.12)
    if camel:
        tail.rod((0,.315,z+.034),(0,.375,z-.193),.022,.012,coat,5)
        mane_lock(tail,(0,.375,z-.190),(.03,.355,z-.30),.03,.028,"beard")
    else:
        tail.loft([(.024,.405,z-.27,.026,.033),(.016,.414,z-.210,.047,.05),
                   (.007,.399,z-.10,.062,.055),(0,.364,z+.011,.057,.058),
                   (0,.299,z+.06,.043,.047)],"mane",7)
        for i in range(3):
            mane_lock(tail,((i-1)*.027,.416,z-.17),((i-1)*.037+.018,.405,z-.293+.018*i),.019,.023,"mane")
    for side,suffix in [(-1,"R"),(1,"L")]:
        for fore,station in [(True,"Front"),(False,"Hind")]:
            x=side*(.103 if pony else .115)
            y=(-.201 if fore else .202) + (0 if side<0 else .018)
            knee=y+(.014 if fore else .102)
            ankle=y+(.026 if fore else .025)
            k=z*.53
            bone=station+"."+suffix
            mesh.bone(bone,(x,y,z-.014),"Withers")
            mesh.bone(bone+".lower",(x,knee,k),bone)
            upper,lower=mesh.brush(bone),mesh.brush(bone+".lower")
            upper.loft([(x,knee,k-.016,.040,.045),
                        (x,y+.008,z-.09,.053,.076),(x,y,z+.026,.061,.09)],coat,5,(False,False))
            lower.loft([(x,ankle-.009,.047,.028,.033),(x,ankle+.019,.092,.035,.042),
                        (x,knee,k+.015,.038,.042)],
                       "ivory" if kind in LANCES and fore else coat,5,OPEN)
            lower.loft([(x,ankle-.024,.0,.049,.064),(x,ankle-.029,.026,.047,.061),
                        (x,ankle-.002,.055,.033,.036)],"hoof",5,(True,False))
            if camel:
                lower.jewel((x,ankle-.072,.025),(.007,.017,.023),"beard")
        # Curved leather reins from the moving bit to the saddle pommel in rest pose.
        yy,zz=bit
        head.rod((side*.071,yy,zz),(side*.135,-.277,z+.190),.007,.007,"leather",3,OPEN)
        end=(side*.029,-.050,z+.176) if kind in BOWS else (.171,-.127,z+.324)
        body.rod((side*.135,-.277,z+.190),end,.007,.006,"leather",4,OPEN)
        # Neck-to-saddle breast harness, bordered by brass bridle bosses.
        strap=[(side*.051,-.300,z+.067),(side*(width*.90),-.229,z+.039),
               (side*(width+.009),-.113,z+.118)]
        body.fabric([[(x,y,zz+.016) for x,y,zz in strap],[(x,y,zz-.008) for x,y,zz in strap]],
                    "leather",side>0)
        body.jewel(strap[1],(.014,.017,.020),"gold")
    saddlecloth(body,kind,z,width)
    body.loft([(0,-.006,z+.108,.142,.154),(0,-.015,z+.152,.127,.126),
               (0,-.014,z+.167,.104,.091)],"leather",7,(False,True))
    return z+.138

def rider_head(mesh,kind,seat):
    b=mesh.brush("Head",seat)
    helm=kind in LANCES
    if helm:
        pigment="steel" if kind=="templar_paladin" else "gold"
        b.loft([(0,-.020,.315,.058,.058),(0,-.024,.365,.089,.080),
                (0,-.009,.428,.093,.083),(0,.000,.480,.078,.068),
                (0,.009,.500,.043,.041)],pigment,9)
        for s in (-1,1):
            b.plate([(s*.008,-.105,.406),(s*.074,-.071,.412),
                     (s*.074,-.069,.428),(s*.008,-.105,.427)],(0,.003,0),"black")
        b.plate([(-.008,-.088,.336),(.008,-.088,.336),(.014,-.106,.429),
                 (0,-.100,.467),(-.015,-.106,.429)],(0,.004,0),"gold")
        if kind=="templar_paladin":
            # Sculpt swept, scalloped wings instead of mounting two plain blades.
            for s in (-1,1):
                wing=[(s*.066,0,.430),(s*.128,0,.474),(s*.177,.017,.562),(s*.194,.027,.620),
                      (s*.157,.020,.603),(s*.117,.001,.541),(s*.083,-.009,.491)]
                b.plate(wing,(0,.023,0),"ivory")
                for j in range(3):
                    x=s*(.091+j*.018); z=.474+j*.030
                    b.plate([(x,-.016,z),(x+s*.052,-.005,z+.064),
                             (x+s*.046,-.003,z+.022),(x+s*.012,-.013,z+.006)],(0,.006,0),"gold")
        else:
            b.loft([(0,.003,.486,.064,.048),(0,.011,.517,.055,.079),
                    (0,.039,.565,.038,.106),(0,.082,.555,.025,.085),
                    (0,.147,.506,.012,.029)],"wine",8)
            for y in (0,.03,.07,.108):
                b.rod((0,y,.505),(0,y+.020,.550-.17*y),.005,.003,"gold",4,OPEN)
        return
    skull_start=len(mesh.faces)
    skull_vertex=len(mesh.vertices)
    b.loft([(0,-.024,.320,.047,.048),(0,-.033,.350,.071,.065),(0,-.011,.411,.086,.074),
            (0,-.005,.454,.080,.066),(0,.002,.466,.057,.047)],"skin",8)
    for face_index in range(skull_start,len(mesh.faces)):
        ids=mesh.faces[face_index]
        coords=np.asarray([mesh.vertices[i] for i in ids])
        if coords[:,1].mean()<-.047:
            mesh.face_materials[face_index]="visage"
    for vi in range(skull_vertex,len(mesh.vertices)):
        x,y,z=mesh.vertices[vi]
        mesh.fabric_uv[vi]=(max(0,min(1,.5+x/.14)),max(0,min(1,(z-seat-.336)/.105)))
    b.jewel((0,-.090,.388),(.024,.031,.026),"skin")
    for s in (-1,1):
        b.plate([(s*.016,-.086,.407),(s*.059,-.071,.410),
                 (s*.057,-.071,.419),(s*.017,-.087,.419)],(0,.002,0),"black")
        b.plate([(s*.006,-.096,.370),(s*.046,-.087,.364),
                 (s*.053,-.081,.351),(s*.014,-.095,.360)],(0,.004,0),"beard")
    b.loft([(0,-.016,.305,.031,.038),(0,-.030,.341,.065,.059),
            (0,-.024,.355,.061,.058)],"beard",7)
    if kind=="imperial_camel":
        b.loft([(0,.000,.417,.094,.079),(0,.000,.437,.108,.092),
                (-.012,.004,.465,.109,.093),(-.018,.009,.490,.086,.073),
                (-.016,.013,.504,.064,.050)],"ivory",9)
        b.plate([(-.087,-.053,.428),(-.018,-.091,.451),(.076,-.064,.478),(.085,-.042,.466),
                 (-.017,-.091,.433),(-.088,-.050,.416)],(0,.005,0),"white")
        b.jewel((0,-.088,.449),(.024,.016,.027),"gold")
    elif kind=="steppe_mangudai":
        b.loft([(0,.002,.428,.099,.083),(0,.005,.454,.115,.099),
                (0,.010,.473,.107,.090)],"fur",10)
        b.loft([(0,.006,.451,.103,.089),(0,.004,.485,.079,.066),
                (.001,.011,.531,.042,.039),(.012,.030,.566,.012,.012)],"red",8)
        b.jewel((.012,.025,.558),(.018,.016,.017),"gold")
        mane_lock(b,(.013,.036,.557),(.026,.138,.504),.02,.019,"wine")
    else:
        b.loft([(0,.002,.426,.090,.079),(0,.009,.457,.091,.087),
                (0,.015,.481,.068,.068),(0,.018,.487,.039,.043)],"beard",8)
        b.loft([(0,-.002,.427,.096,.086),(0,.002,.445,.097,.087)],"red",9,OPEN)
        b.plate([(.078,.006,.439),(.127,.085,.456),(.190,.117,.431),
                 (.137,.101,.439),(.144,.127,.411),(.081,.033,.424)],(0,.009,.003),"red")


def mantle(mesh,kind,seat):
    b=mesh.brush("Chest",seat)
    h=.291
    # A curved triangular mantle across the upper back, opening around the arms.
    rows=[[],[],[],[]]
    for c in range(9):
        a=-1.55+c*.3875
        sx=sin(a); cy=cos(a); wave=cos(c*2.1)
        rows[0].append((.062*sx,.019+.052*cy,h+.059))
        rows[1].append((.148*sx,.023+.084*cy,h+.022))
        rows[2].append((.142*sx,.051+.088*cy,h-.070+.035*abs(sx)))
        rows[3].append(((.155+.010*wave)*sx,.062+(.109+.012*wave)*cy,
                        h-.23+.127*abs(sx)+.014*wave))
    b.fabric(rows,"cloth",True)
    # Double-sided lining is handled by the PBR material, no coincident shell.
    b.fabric([[(x*1.016,y+.002,z+.003) for x,y,z in row] for row in rows[:2]],"team",True)

def rider(mesh,kind,seat):
    armored=kind in LANCES
    mesh.bone("Chest",(0,0,seat+.027),"Withers")
    mesh.bone("Head",(0,-.014,seat+.321),"Chest")
    body=mesh.brush("Chest",seat)
    coat="scale" if kind=="cataphract" else "surcoat"
    body.loft([(0,.003,.002,.134,.099),(0,.003,.075,.120,.099),
               (0,0,.141,.095,.082),(0,-.003,.24,.133,.091),
               (0,-.003,.293,.142,.084),(0,-.007,.329,.069,.058)],coat,9)
    body.loft([(0,0,.124,.109,.091),(0,-.002,.148,.107,.089)],"leather",9,OPEN)
    body.jewel((0,-.093,.139),(.024,.009,.016),"gold")
    if kind=="templar_paladin":
        for xx,zz,ww,hh in [(0,.233,.021,.070),(0,.247,.056,.015)]:
            body.plate([(xx-ww,-.101,zz-hh),(xx+ww,-.101,zz-hh),(xx+ww,-.101,zz+hh),
                        (xx-ww,-.101,zz+hh)],(0,.004,0),"red")
    elif kind=="steppe_mangudai":
        body.plate([(-.104,-.073,.277),(-.078,-.083,.294),(.075,-.079,.161),
                    (.056,-.077,.151)],(0,.005,0),"fur")
    else:
        body.jewel((0,-.086,.276),(.034,.012,.035),"gold")
    mantle(mesh,kind,seat)
    for side,suffix in [(-1,"R"),(1,"L")]:
        hip=(side*.093,.005,.044)
        knee=(side*.172,-.075,-.074)
        ankle=(side*.182,-.019,-.208)
        mesh.bone("Thigh."+suffix,(hip[0],hip[1],seat+hip[2]),"Withers")
        mesh.bone("Shin."+suffix,(knee[0],knee[1],seat+knee[2]),"Thigh."+suffix)
        leg=mesh.brush("Thigh."+suffix,seat)
        boot=mesh.brush("Shin."+suffix,seat)
        leg.rod(hip,knee,.060,.046,"steel" if armored else "leather",5,OPEN)
        boot.loft([(ankle[0],ankle[1]-.026,-.222,.042,.074),(ankle[0],ankle[1]-.022,-.194,.049,.077),
                   (ankle[0],ankle[1],-.164,.039,.045),(knee[0],knee[1],-.074,.047,.048)],
                  "darkmetal" if armored else "leather",5,(True,False))
        boot.rod((ankle[0]-.041,ankle[1]-.028,-.218),(ankle[0]+.041,ankle[1]-.028,-.218),.009,.010,"gold",4)
        shoulder=(side*.120,-.001,.271)
        arch=kind in BOWS
        if arch:
            if side>0:
                elbow=(.170,-.083,.240); hand=(.197,-.204,.253)
            else:
                elbow=(-.182,.033,.223); hand=(.060,-.125,.262)
        else:
            elbow=(side*.163,-.005,.193)
            hand=(side*.173,-.129,.221 if side<0 else .188)
        mesh.bone("Arm."+suffix,(shoulder[0],shoulder[1],seat+shoulder[2]),"Chest")
        mesh.bone("Fore."+suffix,(elbow[0],elbow[1],seat+elbow[2]),"Arm."+suffix)
        arm=mesh.brush("Arm."+suffix,seat); fore=mesh.brush("Fore."+suffix,seat)
        arm.rod(shoulder,elbow,.060,.042,coat,5,OPEN)
        arm.loft([(shoulder[0],0,.247,.064,.067),(shoulder[0],0,.273,.071,.069),
                  (shoulder[0]*.95,.004,.305,.043,.047)],"gold" if kind=="cataphract" else "steel" if armored else coat,7)
        fore.rod(elbow,hand,.040,.027,"steel" if armored else "skin",5,OPEN)
        mid=tuple(Vector(elbow).lerp(Vector(hand),.45))
        fore.rod(mid,hand,.040,.032,"gold" if armored else "leather",5,OPEN)
        fore.jewel(hand,(.034,.037,.034),"darkmetal" if armored else "skin")
    rider_head(mesh,kind,seat)

def weapons(mesh,kind,seat):
    if kind in BOWS:
        b=mesh.brush("Fore.L",seat)
        # The bent limb tips turn back outwards; short contrasting horn tips
        # make the recurve silhouette legible over a chestnut or dun mount.
        grip=Vector((.197,-.204,.253))
        def offset(x,y,z):
            return tuple(grip+Vector((x,y,z)))
        for sign in (-1,1):
            points=[offset(0,0,0),offset(.010,.003,sign*.074),offset(.031,.017,sign*.145),
                    offset(.019,.112,sign*.213),offset(-.009,.08,sign*.249)]
            radii=(.015,.016,.012,.008,.006)
            for i,(a,c) in enumerate(zip(points,points[1:])):
                b.rod(a,c,radii[i],radii[i+1],"gold" if i in (1,3) or kind=="steppe_mangudai" else "leather",5,OPEN)
            joint="UpperString" if sign==1 else "LowerString"
            tip=points[-1]
            mesh.bone(joint,(tip[0],tip[1],tip[2]+seat),"Fore.L")
            mesh.brush(joint,seat).rod(tip,offset(-.009,.080,0),.003,.003,"white",4,OPEN)
        quiver=mesh.brush("Chest",seat)
        quiver.rod((-.058,.089,.053),(-.127,.113,.281),.039,.049,"leather",7)
        quiver.rod((-.121,.110,.261),(-.128,.114,.281),.050,.052,"gold",7,OPEN)
        for i in range(3):
            xx=-.153+i*.025; top=.377+.016*(i%2)
            quiver.rod((xx+.027,.108,.257),(xx,.119,top),.005,.004,"leather",4,OPEN)
            quiver.plate([(xx,.117,top-.037),(xx-.014,.117,top-.013),(xx-.015,.117,top+.006),
                          (xx,.117,top-.007)],(0,.005,0),"ivory")
        return
    w=mesh.brush("Fore.R",seat)
    if kind=="imperial_camel":
        x=-.175
        w.rod((x,-.106,.179),(x,-.160,.303),.013,.014,"leather",6)
        w.rod((x-.044,-.164,.297),(x+.043,-.158,.307),.012,.010,"gold",5)
        outline=[(x,-.151,.30),(x,-.178,.303),(x,-.207,.408),(x,-.257,.488),
                 (x,-.328,.548),(x,-.387,.569),(x,-.346,.526),(x,-.298,.476),(x,-.246,.373)]
        w.plate(outline,(.021,0,.002),"steel")
        w.jewel((x,-.101,.169),(.020,.019,.024),"gold")
    else:
        # Lances rest obliquely upright, then lower and lunge in the attack clip.
        base=Vector((-.160,-.006,-.04))
        tip=Vector((-.233,-.372,.712 if kind=="templar_paladin" else .670))
        w.rod(base,tip,.016,.009,"leather",7)
        normal=(tip-base).normalized()
        w.rod(tip-normal*.040,tip+normal*.067,.022,.001,"steel",6)
        w.rod(tip-normal*.060,tip-normal*.038,.015,.016,"gold",6)
        a=tip-normal*.07
        flag=[tuple(a),tuple(a+Vector((-.043,.111,.002))),tuple(a+Vector((-.071,.179,.019))),
              tuple(a+Vector((-.056,.145,-.036))),tuple(a+Vector((-.096,.197,-.056))),
              tuple(a+Vector((-.041,.086,-.060))),tuple(a+Vector((.003,.020,-.068)))]
        w.plate(flag,(.004,.001,0),"team")

def mounted_attack(rig,kind):
    """A readable draw-release, couched-lance charge, or sweeping scimitar cut."""
    old=bpy.data.actions.get("attack")
    if old is not None:
        bpy.data.actions.remove(old)
    action=bpy.data.actions.new("attack")
    action.use_fake_user=True
    rig.animation_data.action=action
    for joint in rig.pose.bones:
        joint.matrix_basis=Matrix.Identity(4)
        joint.rotation_mode="XYZ"

    def turn(name, frame, pitch=0, roll=0, yaw=0):
        bone=rig.pose.bones[name]
        bone.rotation_euler=tuple(radians(x) for x in (pitch,roll,yaw))
        bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=name)

    if kind in BOWS:
        # Copper-tipped limbs aim across the left shoulder; the two string
        # halves stretch to the same nocking point, then snap back together.
        for frame,aim,draw in [(1,0,0),(7,.73,.19),(15,1,1),(18,1,1),(20,1,-.09),(25,.82,0),(33,0,0)]:
            turn("Chest",frame,-5*aim,0,-14*aim)
            turn("Head",frame,4*aim,0,13*aim)
            turn("Arm.L",frame,-23*aim,-5*aim,8*aim)
            turn("Fore.L",frame,15*aim,2*aim,4*aim)
            turn("Arm.R",frame,-26*aim,-4*aim,9*draw)
            turn("Fore.R",frame,-12*aim,0,22*draw)
            turn("HorseHead",frame,-2.5*aim,0,-3*draw)
            for name,sign in (("UpperString",1),("LowerString",-1)):
                joint=rig.pose.bones[name]
                rest=Vector((0,0,-sign*.249))
                pulled=rest+Vector((-.096*draw,.103*draw,0))
                joint.rotation_mode="QUATERNION"
                joint.rotation_quaternion=rest.rotation_difference(pulled)
                joint.scale=(1,1,pulled.length/rest.length)
                joint.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=name)
                joint.keyframe_insert(data_path="scale",frame=frame,group=name)
    elif kind in LANCES:
        # The spear starts upright, rolls into the couch, then continues
        # forward through the thrust. Feet stay planted during the wind-up.
        for frame,level,lunge in [(1,0,0),(7,.42,-.25),(14,1,-.29),(18,1,1),(21,.96,.83),(31,0,0)]:
            turn("Chest",frame,2*level+13*lunge,0,6*level)
            turn("Head",frame,-7*lunge,0,-6*level)
            turn("Arm.R",frame,-16*level-26*lunge,4*level)
            turn("Fore.R",frame,66*level+20*lunge,0,-5*level)
            turn("Arm.L",frame,-8*level-7*lunge)
            turn("HorseHead",frame,3*level-6*lunge)
    else:
        for frame,wind,hit in [(1,0,0),(9,1,0),(13,.95,0),(19,.06,1),(22,0,.83),(33,0,0)]:
            turn("Chest",frame,-6*wind+10*hit,2*wind,-24*wind+22*hit)
            turn("Head",frame,4*wind-4*hit,0,12*wind-9*hit)
            turn("Arm.R",frame,-74*wind+7*hit,8*wind,6*wind-24*hit)
            turn("Fore.R",frame,-21*wind+52*hit,0,16*wind+23*hit)
            turn("Arm.L",frame,-8*wind-14*hit)
            turn("HorseHead",frame,-5*wind+3*hit,0,-4*hit)
    rig.animation_data.action=None
    for joint in rig.pose.bones:
        joint.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)

def build(kind,destination):
    reset_scene()
    mesh=PaintedMount(kind)
    mesh.bone("Root",(0,0,0))
    seat=mount(mesh,kind)
    rider(mesh,kind,seat)
    weapons(mesh,kind,seat)
    arm=mesh.assemble()
    model=next(child for child in arm.children if child.type=="MESH")
    apply_paint(model,mesh,kind)
    model.data.calc_loop_triangles()
    count=len(model.data.loop_triangles)
    if count>2000:
        raise ValueError(f"{kind}: {count} triangles exceed the 2000-triangle cavalry budget")
    print(f"[mounted] {kind}: {count} triangles",flush=True)
    mode="archer" if kind in BOWS else "scout_cavalry" if kind in LANCES else "knight"
    animate_unit(arm,mode,True)
    mounted_attack(arm,kind)
    export_glb(str(destination/(kind+".glb")),export_animation_mode="ACTIONS",
               export_skins=True,export_force_sampling=False,export_vertex_color="ACTIVE")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--outdir",required=True,type=Path)
    parser.add_argument("--only",choices=KINDS)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for kind in ([args.only] if args.only else KINDS):
        build(kind,args.outdir.resolve())
