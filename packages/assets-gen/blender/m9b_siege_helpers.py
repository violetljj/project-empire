"""Five articulated RTS miniatures, sculpted from the M9B turnaround paintings."""
from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Matrix, Vector

from common_utils import make_pbr_material
from gen_siege_art import beam, lily, thread
from gen_wave5_carriages import pigment, wheel
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import ground_fall


PAINT = {
    'oak': ('ae7747', 'wood'), 'darkwood': ('725238', 'wood'), 'honey': ('c59256', 'wood'),
    'lightwood': ('d6aa73', 'wood'), 'quarter': ('b78653', 'wood'), 'end': ('a47146', 'endgrain'),
    'iron': ('626060', 'armour'), 'blackiron': ('434446', 'armour'),
    'steel': ('a09b93', 'armour'), 'pewter': ('bbb4a8', 'armour'),
    'bronze': ('ad804c', 'bronze'), 'gilt': ('d8aa60', 'bronze'), 'flax': ('c5a070', 'rope'),
    'turned': ('b2885c', 'armour'), 'cast_edge': ('d3ae78', 'armour'),
    'silk_gold': ('e8ba68', 'cloth'),
    'saddle': ('885337', 'leather'), 'edgehide': ('b58051', 'leather'),
    'velvet': ('362b29', 'leather'), 'stone': ('93816f', 'granite'),
}
OPEN = (False, False)


def joint(mesh, name, origin, parent):
    mesh.bone(name, origin, parent)
    return mesh.brush(name)


def boss(b, center, radius, tag='steel', axis=(1,0,0)):
    p, d = Vector(center), Vector(axis).normalized()
    b.rod(p-d*radius*.22, p+d*radius*.30, radius, radius*.72, tag, 7)


def ball(b, center, radii, tag, n=10):
    x,y,z=center
    w,d,h=radii
    b.loft([(x,y,z+h*t,w*r,d*r) for t,r in ((-.97,.20),(-.65,.78),(0,1),
                                                (.65,.78),(.97,.20))],tag,n)


def banded(b, a, c, w, d, tag='honey', bands=(.12,.84)):
    a,c=Vector(a),Vector(c)
    beam(b,a,c,w,d,tag)
    for t in bands:
        p=a.lerp(c,t)
        axis=(c-a).normalized()*.012
        beam(b,p-axis,p+axis,w+.006,d+.006,'iron')


def cart(mesh, width, stations, radii, reach, spoked=True):
    mesh.bone('Root',(0,0,0))
    ch=joint(mesh,'Chassis',(0,0,radii[0]),'Root')
    fore, aft=reach
    deck=radii[0]+.043
    for s in (-1,1):
        x=s*(width-.056)
        banded(ch,(x,fore,deck),(x,aft,deck),.070,.077,'oak',(.038,.955))
    for k,(y,r) in enumerate(zip(stations,radii)):
        beam(ch,(-width,y,deck),(width,y,deck),.068,.075,'honey')
        ch.rod((-width,y,r),(width,y,r),.023,.023,'blackiron',9)
        for s,side in ((-1,'L'),(1,'R')):
            name='Wheel'+('Front','Rear')[k]+side
            if spoked:
                wheel(mesh,name,s*width,y,r,r*.16,mesh.name!='battering_ram')
            else:
                solid_wheel(mesh,name,s*width,y,r)
    return ch, deck


def solid_wheel(mesh, name, x, y, r):
    b=joint(mesh,name,(x,y,r),'Chassis')
    s=1 if x>0 else -1
    outline=[(-.031,.93),(-.026,1),(.022,1),(.034,.94),(.034,.80),(.030,.76)]
    rings=[[(x+s*u,y+r*radius*cos(tau*i/18),r+r*radius*sin(tau*i/18)) for i in range(18)]
           for u,radius in outline]
    b.sections(rings,'iron')
    # Five broad end-grain staves visible within the tire of the small field wheels.
    for i in range(5):
        y0,y1=(i*.4-1)*.79*r,((i+1)*.4-1)*.79*r
        points=[]
        for a in (0,.5,1):
            t=y0+(y1-y0)*a
            half=max(0,(.81*r)**2-t*t)**.5
            points.append((x+s*.036,y+t,r+half))
        points += [(px,py,2*r-pz) for px,py,pz in reversed(points)]
        b.solid(points,[(0,1,4,5),(1,2,3,4)],('oak','quarter','honey')[i%3])
    b.rod((x+s*.033,y,r),(x+s*.050,y,r),r*.38,r*.32,'blackiron',12)
    b.rod((x+s*.049,y,r),(x+s*.070,y,r),r*.29,r*.20,'bronze',12)
    for i in range(8):
        a=tau*i/8
        boss(b,(x+s*.034,y+r*.89*cos(a),r+r*.89*sin(a)),.008)


def cloth(mesh, name, parent, center, width, height, sideways, scallops=True):
    """A bound double-sided standard with a folded field and embroidered charge."""
    p=Vector(center)
    u=Vector(sideways).normalized()
    normal=u.cross(Vector((0,0,1))).normalized()
    b=joint(mesh,name,p,parent)
    def point(t,h):
        v=(.011*sin(t*pi*3+.45)+.006*cos(t*pi*1.5))*(.3+.7*h)
        bottom=.18*abs(((t*3)%1)*2-1) if scallops else .07*abs(2*t-1)
        return p+u*(width*(t-.5))+normal*v+Vector((0,0,-height*h*(1-bottom)))
    rows=[[point(i/12,h) for i in range(13)] for h in (0,.055,.52,.93,1)]
    verts=[v for row in rows for v in row]
    faces=[(j*13+i,j*13+i+1,(j+1)*13+i+1,(j+1)*13+i) for j in range(4) for i in range(12)]
    start=len(mesh.faces)
    b.solid(verts,faces,'team')
    for j in range(4):
        for i in range(12):
            if j in (0,3) or i in (0,11):
                mesh.face_materials[start+j*12+i]='silk_gold'
    first=len(mesh.faces)
    lily(b,point(.5,.42)+normal*.014,u,(0,0,1),width*.47,height*.49)
    mesh.face_materials[first:]=['silk_gold']*(len(mesh.faces)-first)


def fly(mesh,name,p):
    x,y,z=p
    mast=mesh.brush('Gallery')
    mast.rod((x,y,z),(x,y,z+.157),.009,.006,'oak',7)
    mast.jewel((x,y,z+.163),(.012,.012,.015),'gilt')
    b=joint(mesh,name,(x,y,z+.141),'Gallery')
    outline=[(0,0),(.055,-.005),(.130,-.008),(.191,-.022),(.136,-.034),
             (.166,-.057),(.104,-.049),(.048,-.069),(0,-.062)]
    pts=[(x+.076*t+.009*sin(44*t),y+t,z+.141+h) for t,h in outline]
    b.plate(pts,(.002,0,0),'team')
    lily(b,(x+.013,y+.044,z+.113),(0,1,0),(0,0,1),.037,.039)


def ram_mask(b):
    # One elongated muzzle shell, brow ridge and ears. Horns sweep out, curl
    # underneath the cheek and return to a fine tip on the inside of the spiral.
    rings=[]
    for y,z,w,h in ((-.485,.352,.072,.067),(-.522,.367,.098,.088),(-.565,.370,.105,.094),
                    (-.611,.353,.083,.076),(-.646,.323,.055,.051),(-.683,.302,.040,.035),
                    (-.698,.303,.033,.026)):
        rings.append([(w*cos(a),y,z+h*sin(a)) for a in (tau*i/12 for i in range(12))])
    b.sections(rings,'iron')
    for s in (-1,1):
        spiral=[(s*x,y,z) for x,y,z in ((.060,-.538,.385),(.088,-.531,.430),
                (.129,-.544,.447),(.148,-.579,.440),(.151,-.607,.411),
                (.145,-.613,.377),(.137,-.593,.357),(.126,-.570,.368),(.113,-.570,.384))]
        thread(b,spiral,[.032,.039,.036,.031,.026,.022,.016,.011,.003],'blackiron',9)
        for i in (1,2,3,4):
            a,c=map(Vector,spiral[i:i+2])
            r=(.038,.036,.031,.026)[i-1]
            b.rod(a.lerp(c,.2),a.lerp(c,.30),r*1.035,r*1.035,'bronze',8,OPEN)
        b.plate([(s*.060,-.571,.400),(s*.117,-.507,.417),(s*.117,-.491,.414),
                 (s*.090,-.511,.388)],(0,.003,.004),'iron')
        ball(b,(s*.060,-.624,.362),(.014,.010,.008),'velvet',7)
        thread(b,[(s*.047,-.644,.377),(s*.068,-.613,.389),(s*.081,-.585,.394)],
               [.003,.011,.005],'pewter')
        boss(b,(s*.021,-.695,.305),.009,'blackiron',(s*.4,-.9,0))
    thread(b,[(0,-.554,.459),(0,-.591,.431),(0,-.629,.379),(0,-.672,.332)],
           [.007,.012,.008,.003],'pewter',6)


def chain(b,x,y,top,bottom):
    count=5
    step=(top-bottom)/count
    for i in range(count):
        z=top-step*(i+.5)
        a=.55 if i%2 else -.75
        pts=[]
        for j in range(8):
            q=tau*j/7
            pts.append((x+.014*cos(a)*cos(q),y+.014*sin(a)*cos(q),z+step*.67*sin(q)))
        thread(b,pts,[.0045]*len(pts),'blackiron',3)


def ram(mesh):
    ch,deck=cart(mesh,.235,(-.327,.383),(.126,.126),(-.445,.490))
    b=joint(mesh,'Gallery',(0,0,deck),'Chassis')
    for sign in (-1,1):
        x=.183*sign
        for j,y in enumerate((-.421,-.116,.187,.460)):
            banded(b,(x,y,deck+.015),(x,y,.571),.052,.060,'honey',(.12,.90))
            for d in ((1,) if j==0 else (-1,) if j==3 else (-1,1)):
                beam(b,(x,y,.480),(x,y+d*.083,.556),.037,.040,'quarter')
        beam(b,(x,-.458,.556),(x,.494,.556),.075,.047,'oak')
    for y in (-.427,.464):
        beam(b,(-.204,y,.558),(.204,y,.558),.045,.047,'lightwood')
        for s in (-1,1):
            beam(b,(s*.226,y,.537),(0,y,.700),.044,.048,'oak')
    # Individually offset lapped courses keep the grain and ragged eaves visible.
    for s in (-1,1):
        for row in range(3):
            outer=.241-.076*row
            for col in range(11):
                y0=-.496+col*.095
                y1=y0+.092
                if col==10: y1=.540
                lip=.004*sin(col*2.1+row)
                def tile(x,y,h):
                    return (s*x,y,.714-.63*x+.003*row+h)
                b.plate([tile(outer+lip,y0,0),tile(outer+lip,y1,0),
                         tile(max(0,outer-.094),y1,0),tile(max(0,outer-.094),y0,0)],
                        (0,0,.012),('oak','honey','quarter','lightwood')[(col*7+row*3)%4])
        for y in (-.445,-.153,.146,.463):
            beam(b,(0,y,.732),(s*.246,y,.571),.030,.011,'iron')
            for x in (.050,.197):
                b.jewel((s*x,y,.735-.65*x),(.006,.006,.005),'pewter')
    beam(b,(0,-.513,.729),(0,.548,.729),.033,.027,'honey')
    for n,y in enumerate((-.314,.307)):
        fly(mesh,'Flag'+str(n),(0,y,.737))
    b=joint(mesh,'RamBeam',(0,0,.350),'Chassis')
    b.rod((0,-.538,.35),(0,.464,.35),.084,.078,'oak',14)
    for y in (-.492,-.267,.040,.303,.435):
        b.rod((0,y-.012,.35),(0,y+.012,.35),.087,.087,'iron',14,OPEN)
    ram_mask(b)
    for i,y in enumerate((-.268,.302)):
        hanger=joint(mesh,'Hanger'+str(i),(0,y,.598),'Chassis')
        for s in (-1,1):
            chain(hanger,s*.068,y,.598,.362)


def sling(b,x,y,z,w,d):
    rows=[]
    for k,(t,h) in enumerate(((.14,0),(.65,.19),(.94,.66),(1,1),(.85,.87),(.6,.43),(.10,.27))):
        rows.append([(x+w*t*cos(a),y+d*t*sin(a),z+h*d*.75+.18*d*t*sin(a))
                     for a in (tau*i/12 for i in range(12))])
    start=len(b.mesh.faces)
    b.sections(rows,'saddle',OPEN)
    for i in range(12):
        b.mesh.face_materials[start+24+i]='edgehide'


def drum(mesh,y,z,half,r):
    b=joint(mesh,'Drum',(0,y,z),'Chassis')
    b.rod((-half-.023,y,z),(half+.023,y,z),r*.75,r*.75,'darkwood',14)
    b.rod((-half,y,z),(half,y,z),r,r,'flax',16)
    for i in range(9):
        x=-half+(.5+i)*2*half/9
        b.rod((x-.006,y,z),(x+.006,y,z),r*1.05,r*1.05,'flax',12,OPEN)
    for s in (-1,1):
        b.rod((s*half,y,z),(s*(half+.015),y,z),r*1.16,r*1.16,'iron',14)
        b.rod((s*(half+.015),y,z),(s*(half+.087),y,z),.012,.012,'bronze',7)
        beam(b,(s*(half+.086),y,z),(s*(half+.086),y+.042,z+.045),.014,.016,'iron')
        b.rod((s*(half+.080),y+.042,z+.045),(s*(half+.116),y+.042,z+.045),
              .013,.011,'darkwood',7)


def coffer(b,y,z,w,d,h):
    for j in range(5):
        x=w*((j+.5)/5-.5)
        beam(b,(x,y-d/2,z+h*.5),(x,y+d/2,z+h*.5),w/5-.001,h,
             ('oak','quarter','honey')[j%3])
    for level in (.12,.83):
        for s in (-1,1):
            beam(b,(s*w*.50,y-d*.49,z+h*level),(s*w*.50,y+d*.49,z+h*level),
                 .009,.021,'iron')
            beam(b,(-w*.51,y+s*d*.50,z+h*level),(w*.51,y+s*d*.50,z+h*level),
                 .009,.021,'iron')
    for x in (-w*.34,w*.34):
        for side in (-1,1):
            beam(b,(x,y+side*d*.502,z+.008),(x,y+side*d*.502,z+h),.026,.010,'iron')
            for v in (.17,.84):
                boss(b,(x,y+side*(d*.50+.006),z+h*v),.007,'gilt',(0,side,0))
        beam(b,(x,y-d*.50,z+h),(x,y+d*.50,z+h),.026,.009,'iron')


def thrower(mesh,tall):
    forward,back=(-.465,.517) if tall else (-.435,.415)
    width=.255 if tall else .238
    r=.110 if tall else .132
    chassis,deck=cart(mesh,width,(forward+.058,back-.074),(r,r),(forward-.035,back+.041),tall)
    top=1.05 if tall else .530
    # The high rear legs of the larger machine meet at a narrow, open summit.
    pivot_y=-.145 if tall else -.094
    pivot=(0,pivot_y,top)
    crown=joint(mesh,'Crown',(0,pivot_y,deck+.026),'Chassis')
    for s in (-1,1):
        for y in (forward+.034,back-.035):
            a=Vector((s*(width-.052),y,deck+.040))
            c=Vector((s*(.105 if tall else .139),pivot_y,top))
            banded(crown,a,c,.069 if tall else .089,.072 if tall else .088,'honey',(.048,.940))
            if tall:
                beam(crown,(s*.144,y*.79,deck+.058),a.lerp(c,.60),.035,.036,'quarter')
                beam(crown,(s*.115,pivot_y,top*.54),(s*.196,y,deck+.040),.039,.046,'oak')
        if tall:
            banded(crown,(s*.190,pivot_y,deck+.023),(s*.098,pivot_y,top),.040,.048,'oak',())
        x=s*(.126 if tall else .152)
        crown.rod((x,pivot_y,top),(x+s*.027,pivot_y,top),.056,.046,'iron',14)
        boss(crown,(x+s*.030,pivot_y,top),.034,'gilt')
    crown.rod((-.163,pivot_y,top),(.163,pivot_y,top),.031,.031,'bronze',12)
    for s in (-1,1):
        banded(chassis,(s*(width-.046),forward-.031,deck+.026),
               (s*(width-.046),back+.029,deck+.026),.091,.069,'quarter',(.12,.86))
    beam(chassis,(0,forward,deck),(0,back,deck),.086,.052,'oak')
    for y in (forward+.04,back-.04):
        beam(chassis,(-width+.04,y,deck+.018),(width-.04,y,deck+.018),.056,.050,'honey')
    if tall:
        for s,name in ((-1,'BannerL'),(1,'BannerR')):
            beam(crown,(s*.184,-.071,.834),(s*.253,-.071,.834),.020,.021,'iron')
            crown.rod((s*.251,-.164,.836),(s*.251,.059,.836),.009,.009,'gilt',8)
            cloth(mesh,name,'Crown',(s*.251,-.052,.829),.196,.370,(0,s,0))
    else:
        for s,name in ((-1,'BannerL'),(1,'BannerR')):
            # Both ends carry the same house device in the reference.
            cloth(mesh,name,'Chassis',(0,s*(.450 if s<0 else .431),deck+.055),
                  .304,.149,(-s,0,0))
    drum(mesh,.360 if tall else -.303,deck+.061,.132 if tall else .155,.058)
    arm=joint(mesh,'Arm',pivot,'Crown')
    short=Vector((0,pivot_y-.295 if tall else pivot_y-.124,top-.057 if tall else top-.134))
    tip=Vector((0,.933 if tall else .472,top+.309 if tall else top+.146))
    mid=Vector(pivot)
    # Variable stations give the ash spar a distinct taper even in silhouette.
    stations=[(short,.066,.071),(mid,.057,.064),(mid.lerp(tip,.34),.038,.042),
              (mid.lerp(tip,.74),.023,.025),(tip,.014,.016)]
    arm.sections([[(p.x+x*w,p.y,p.z+v*h) for x,v in ((-.76,-1),(.76,-1),(1,-.61),
                   (1,.64),(.76,1),(-.76,1),(-1,.64),(-1,-.61))] for p,w,h in stations],'honey')
    for t,rr in ((.015,.073),(.72,.037),(.91,.024)):
        p=mid.lerp(tip,t)
        for i in range(3):
            at=p+Vector((0,i*.008,0))
            arm.rod(at,at+Vector((0,.008,.002)),rr,rr,'flax' if t>.03 else 'bronze',9,OPEN)
    if tall:
        c=joint(mesh,'Counterweight',short,'Arm')
        h=.207
        base=short.z-.331
        for s in (-1,1):
            for yy in (-.068,.068):
                beam(c,(s*.098,short.y+yy,base+h),(s*.043,short.y,short.z),.022,.029,'quarter')
        coffer(c,short.y,base,.247,.173,h)
        pouch=joint(mesh,'Sling',tip,'Arm')
        low=tip.z-.668
        for s in (-1,1):
            thread(pouch,[(s*.008,tip.y,tip.z),(s*.018,tip.y+.002,tip.z-.25),
                          (s*.036,tip.y+.012,low+.041)],[.006,.005,.004],'flax',6)
        sling(pouch,0,tip.y+.010,low,.042,.064)
    else:
        cup=joint(mesh,'Sling',tip,'Arm')
        sling(cup,0,tip.y,tip.z-.024,.088,.115)
        # Gilt stitches on the leather scoop follow the rolled lip.
        for j in range(12):
            a=tau*j/12
            cup.jewel((.084*cos(a),tip.y+.108*sin(a),tip.z+.056+.017*sin(a)),
                      (.006,.005,.005),'flax')
        counter=joint(mesh,'Counterweight',short,'Arm')
        coffer(counter,short.y,short.z-.100,.203,.147,.096)


def springald(mesh):
    ch,d=cart(mesh,.193,(-.267,.265),(.121,.121),(-.389,.374))
    launcher=joint(mesh,'Stock',(0,.075,d+.033),'Chassis')
    for s in (-1,1):
        banded(launcher,(s*.068,-.284,d+.069),(s*.068,.316,d+.069),.045,.052,'quarter',(.07,.91))
        beam(ch,(s*.136,-.230,d-.011),(s*.136,-.082,d+.092),.027,.027,'honey')
        beam(ch,(s*.136,.220,d-.011),(s*.136,.030,d+.084),.027,.027,'honey')
        beam(launcher,(s*.106,-.016,d+.060),(s*.106,-.016,d+.301),.067,.071,'darkwood')
        # Diagonal raised strands continue around the entire twin painted skeins.
        x,y=s*.109,-.058
        launcher.rod((x,y,d+.090),(x,y,d+.293),.041,.041,'flax',11)
        for j in range(7):
            pts=[]
            for i in range(8):
                a=tau*j/7+i*.18
                pts.append((x+.040*cos(a),y+.040*sin(a),d+.095+i*.028))
            thread(launcher,pts,[.007]*8,'lightwood',4)
        for z in (d+.083,d+.296):
            launcher.rod((x,y,z-.012),(x,y,z+.015),.049,.049,'bronze',12)
            beam(launcher,(x,-.106,z),(x,.007,z),.104,.029,'iron')
        boss(launcher,(x,y,d+.322),.019,'gilt',(0,0,1))
        stock=joint(mesh,'Limb'+('L' if s<0 else 'R'),(x,y,d+.194),'Stock')
        ends=[(x,y,d+.196),(s*.177,-.048,d+.205),(s*.229,-.022,d+.208),
              (s*.285,.038,d+.203),(s*.313,.063,d+.203)]
        stock.sections([[(p[0],p[1]+w*dy,p[2]+h*dz) for dy,dz in ((-1,-.7),(-.8,-1),
                        (.8,-1),(1,-.7),(1,.7),(.8,1),(-.8,1),(-1,.7))]
                        for p,w,h in zip(ends,(.031,.029,.026,.021,.017),
                                         (.022,.024,.022,.019,.016))],'blackiron')
        banded(stock,ends[-2],ends[-1],.044,.038,'iron',(.19,.74))
        thread(stock,[ends[-1],(s*.158,.119,d+.196),(0,.163,d+.188)],[.004]*3,'flax',5)
        cloth(mesh,'Banner'+('L' if s<0 else 'R'),'Chassis',(s*.177,.020,d+.030),
              .196,.070,(0,s,0),False)
    beam(launcher,(-.171,-.011,d+.298),(.171,-.011,d+.298),.039,.034,'oak')
    beam(launcher,(0,-.419,d+.155),(0,.297,d+.155),.053,.039,'oak')
    b=joint(mesh,'Bolt',(0,.088,d+.188),'Stock')
    b.rod((0,.178,d+.189),(0,-.438,d+.189),.010,.008,'lightwood',8)
    b.rod((0,-.432,d+.189),(0,-.459,d+.189),.014,.014,'iron',7)
    p=(0,-.548,d+.188)
    b.solid([p,(-.025,-.451,d+.190),(0,-.445,d+.205),(.025,-.451,d+.190),
             (0,-.445,d+.171)],[(0,1,2),(0,2,3),(0,3,4),(0,4,1),(1,4,3,2)],'steel')
    for s in (-1,1):
        b.plate([(0,.094,d+.193),(s*.016,.134,d+.213),(s*.019,.178,d+.215),
                 (0,.168,d+.193)],(0,0,.002),'flax')
    cloth(mesh,'FrontCloth','Chassis',(0,-.403,d+.045),.206,.085,(1,0,0),False)
    thread(launcher,[(0,.246,d+.161),(0,.251,d+.205),(0,.281,d+.237),
                      (0,.305,d+.239)],[.012,.011,.009,.007],'gilt',7)


def bombard(mesh):
    chassis,deck=cart(mesh,.202,(-.058,),(.185,),(-.207,.285))
    # A broad wedge-shaped trail touches the ground behind the wheels.
    for s in (-1,1):
        x=s*.106
        outline=[(x,-.218,.264),(x,-.186,.313),(x,.064,.286),(x,.408,.078),
                 (x,.418,.028),(x,.294,.030),(x,-.163,.164)]
        chassis.plate(outline,(.045,0,0),'oak')
        for yy,zz in ((-.156,.243),(.122,.192),(.352,.065)):
            boss(chassis,(x+s*.024,yy,zz),.015)
    for j in range(4):
        x=(j-1.5)*.045
        beam(chassis,(x,.097,.186),(x,.393,.056),.044,.037,'quarter' if j%2 else 'honey')
    for yy,zz in ((-.144,.270),(.060,.252),(.368,.057)):
        beam(chassis,(-.140,yy,zz),(.140,yy,zz),.038,.038,'blackiron')
    tube=joint(mesh,'Tube',(0,.0,.307),'Chassis')
    # Turned display bronze. The muzzle folds back inside to a soot-dark cup.
    def point(t,r,a):
        return (r*cos(a),t+.21*r*sin(a),.347-.21*t+r*sin(a))
    profile=[(.250,.042),(.244,.067),(.222,.075),(.214,.083),(.198,.084),(.192,.073),
             (.167,.083),(.151,.087),(.143,.097),(.125,.097),(.118,.087),(.060,.091),
             (.056,.097),(.042,.099),(.039,.091),(-.064,.099),(-.072,.109),(-.091,.109),
             (-.099,.100),(-.188,.110),(-.192,.121),(-.217,.126),(-.226,.116),(-.295,.126),
             (-.301,.136),(-.336,.143),(-.349,.138),(-.349,.109),(-.337,.101),(-.252,.093),
             (-.232,.076)]
    n=24
    rings=[[point(t,r,tau*i/n) for i in range(n)] for t,r in profile]
    first=len(mesh.faces)
    tube.sections(rings,'turned',(True,True))
    for row in range(len(rings)-1):
        mat='velvet' if row>=28 else 'cast_edge' if row in (2,4,7,9,12,15,17,20,22,24,26,27) else 'turned'
        for i in range(n):
            mesh.face_materials[first+1+row*n+i]=mat
    mesh.face_materials[-1]='velvet'
    # Engraved lozenges along the three collars pick up the warm upper light.
    for y,r,w in ((-.316,.140,.009),(-.204,.124,.008),(.133,.098,.007)):
        for j in range(18):
            a=tau*j/18
            pts=[point(y+dy,r+.001,a+da) for dy,da in ((-w,0),(0,.10),(w,0),(0,-.10))]
            tube.solid(pts+[point(y,r+.003,a)],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'cast_edge')
    for s in (-1,1):
        tube.rod((s*.075,0,.311),(s*.160,0,.311),.033,.033,'bronze',12)
        boss(tube,(s*.157,0,.311),.026,'gilt')
        cloth(mesh,'Banner'+('L' if s<0 else 'R'),'Chassis',(s*.135,.156,.251),
              .125,.142,(0,s,0),False)
    cloth(mesh,'FrontCloth','Chassis',(0,-.199,.270),.165,.129,(1,0,0),False)
    bx,by=.186,.246
    chassis.loft([(bx,by,.041,.058,.058),(bx,by,.054,.063,.063),(bx,by,.100,.068,.068),
                  (bx,by,.162,.061,.061),(bx,by,.174,.056,.056),(bx,by,.173,.047,.047),
                  (bx,by,.121,.043,.043)],'quarter',13)
    for z,r in ((.057,.064),(.150,.064)):
        chassis.loft([(bx,by,z,r,r),(bx,by,z+.014,r+.001,r+.001)],'iron',13,OPEN)
    for i,(dx,dy,z) in enumerate(((-.018,.006,.170),(.019,.015,.172),(.006,-.020,.170),(0,.002,.199))):
        ball(chassis,(bx+dx,by+dy,z),(.025,.025,.025),'steel' if i==3 else 'blackiron',8)


def animate(rig,kind):
    """Each take keys the illustrated parts; the travelling take starts in its packed pose."""
    bpy.context.scene.render.fps=24
    bones=rig.pose.bones
    animation=rig.animation_data_create()
    wheels=[b.name for b in bones if b.name.startswith('Wheel')]
    banners=[b.name for b in bones if b.name.startswith(('Banner','Flag','FrontCloth'))]
    thrower=kind in ('mangonel','trebuchet')
    ram=kind=='battering_ram'
    tall=kind=='trebuchet'
    def clear():
        animation.action=None
        for bone in bones:
            bone.rotation_mode='XYZ'
            bone.matrix_basis=Matrix.Identity(4)
    def action(name):
        clear()
        take=bpy.data.actions.new(name)
        take.use_fake_user=True
        animation.action=take
    def turn(name,f,x=0,y=0,z=0):
        b=bones[name]
        b.rotation_euler=tuple(radians(v) for v in (x,y,z))
        b.keyframe_insert(data_path='rotation_euler',frame=f,group=name)
    def move(name,f,x=0,y=0,z=0):
        b=bones[name]
        b.location=(x,y,z)
        b.keyframe_insert(data_path='location',frame=f,group=name)
    def flutter(f,t):
        for i,name in enumerate(banners):
            turn(name,f,4*t,(-1)**i*7*t,9*t)
    def arm_pose(f,pitch,swing,pouch):
        turn('Arm',f,pitch)
        turn('Counterweight',f,swing-pitch)
        turn('Sling',f,pouch-pitch if tall else .21*pouch)
    def travel(f,v):
        arm_pose(f,(-15 if tall else -12)*v,1.5*v,(-63 if tall else -11)*v)
        turn('Drum',f,-74*v)
        flutter(f,-.8*v)
        # Lower the whole A-frame with the spar; counterweight and sling remain attached.
        if not tall: turn('Crown',f,-20*v)
    def swing_ram(f,angle):
        a=radians(angle)
        for name in ('Hanger0','Hanger1'):
            turn(name,f,angle)
        move('RamBeam',f,y=.248*sin(a),z=.248*(1-cos(a)))
    action('idle')
    for f,t in ((1,0),(12,.8),(25,-.65),(38,.45),(49,0)):
        flutter(f,t)
        if thrower:
            arm_pose(f,0,1.2*t,3.8*t)
        elif ram:
            swing_ram(f,1.5*t)
    if thrower:
        for name in ('pack','unpack'):
            action(name)
            for f,q in ((1,0),(6,.07),(13,.30),(23,.88),(28,1),(30,1)):
                travel(f if name=='pack' else 31-f,q)
    action('walk')
    for i in range(9):
        f,t=1+3*i,tau*i/8
        for w in wheels: turn(w,f,i*45)
        turn('Chassis',f,.7*sin(t*2),.5*sin(t))
        if thrower: travel(f,1)
        else: flutter(f,sin(t))
        if ram: swing_ram(f,4*sin(t))
    for curve in animation.action.layers[0].strips[0].channelbag(animation.action_slot).fcurves:
        for key in curve.keyframe_points: key.interpolation='LINEAR'
    ground_fall(rig,25)
    for name in (('attack','fire') if thrower else ('attack',)):
        action(name)
        poses=((1,0),(8,-.42),(13,-.61),(15,-.61),(20,1),(24,.72),(31,-.12),(37,0))
        for f,q in poses:
            if name=='fire': f=1+round((f-1)*.72)
            flutter(f,q)
            if thrower:
                arm_pose(f,q*(41 if tall else 53),-12*q,-34*q)
                turn('Drum',f,51*q)
            elif ram:
                swing_ram(f,-31*q)
            elif kind=='springald':
                for s,side in ((-1,'L'),(1,'R')): turn('Limb'+side,f,0,0,-11*s*q)
                move('Bolt',f,y=-.085*max(q,0))
                turn('Stock',f,-4*q)
            else:
                move('Tube',f,y=.085*max(q,0),z=-.007*max(q,0))
                turn('Tube',f,4*q)
                turn('Chassis',f,3*q)
    action('death')
    top='Crown' if thrower else 'Gallery' if ram else 'Stock' if kind=='springald' else 'Tube'
    for f,q in ((1,0),(9,.13),(16,.46),(22,1),(27,.88),(36,1)):
        turn(top,f,11*q,(-45 if tall else 23)*q,4*q)
        move(top,f,x=.047*q,z=-.045*q)
        for w in wheels:
            turn(w,f,23*q,(1 if w.endswith('R') else -1)*52*q)
        if thrower: arm_pose(f,-17*q,14*q,35*q)
        if ram: swing_ram(f,19*q)
        flutter(f,2.6*q)
    ground_fall(rig,36)
    clear()
    bpy.context.scene.frame_set(1)


def satin_metal(model, profiles):
    """Keep painted albedo; broaden worn metal highlights on the packed PBR atlas."""
    from math import ceil, sqrt
    import numpy as np
    from pbr_craft import SURFACES
    aliases={'quilt':'fleece','mail':'berry_skin','lamellar':'shingle'}
    kinds=sorted({aliases.get(k,k) for k in profiles}.intersection(SURFACES))
    # (normal slope multiplier, roughness, metallic) for burnished game-scale surfaces.
    finish={'steel':(.19,.47,.65),'bronze':(.20,.47,.63),'armour':(.43,.46,.63),
            'gold':(.32,.36,.72)}
    metals=set(kinds).intersection(finish)
    if not metals: return
    cols=ceil(sqrt(len(kinds)))
    for node in model.data.materials[0].node_tree.nodes:
        if node.type!='TEX_IMAGE': continue
        image=node.image
        role=image.name.rsplit(' ',1)[-1]
        if role not in ('Normal','ORM'): continue
        width,height=image.size
        pixels=np.empty((height,width,4),dtype=np.float32)
        image.pixels.foreach_get(pixels.ravel())
        cell=width//cols
        for kind in metals:
            index=kinds.index(kind)
            x,y=index%cols*cell,index//cols*cell
            patch=pixels[y:y+cell,x:x+cell]
            strength,roughness,metallic=finish[kind]
            if role=='Normal':
                vectors=patch[:,:,:3]*2-1
                vectors[:,:,:2]*=strength
                vectors/=np.maximum(np.linalg.norm(vectors,axis=2,keepdims=True),.00001)
                patch[:,:,:3]=vectors*.5+.5
            else:
                patch[:,:,1]=roughness+(patch[:,:,1]-SURFACES[kind][2])*.49
                patch[:,:,2]=metallic
        image.pixels.foreach_set(pixels.ravel())
        image.pack()


def build_siege(kind):
    mesh=UnitMesh(kind)
    for key,(code,_) in PAINT.items():
        mesh.palette[key]=make_pbr_material('Siege '+key,pigment(code))
    if kind in ('mangonel','trebuchet'):
        thrower(mesh,kind=='trebuchet')
    else:
        {'battering_ram':ram,'springald':springald,'bombard_cannon':bombard}[kind](mesh)
    # Catalogue units are measured in tiles; the ram's long gallery and the
    # trebuchet's long spar are deliberately more prominent than the field pieces.
    scale={'battering_ram':1.10,'mangonel':1.10,'trebuchet':1.14,
           'springald':.99,'bombard_cannon':1.12}[kind]
    for v in (*mesh.vertices,*(p for p,_ in mesh.bones.values())):
        v*=scale
    rig=mesh.assemble()
    obj=next(o for o in rig.children if o.type=='MESH')
    profiles={key:surface for key,(_,surface) in PAINT.items()}|{'team':'team'}
    materials=[profiles[key] for key in mesh.face_materials]
    finish_pbr(obj,materials)
    satin_metal(obj,materials)
    dye=obj.data.materials['MAT_TEAM_COLOR'].node_tree.nodes['Principled BSDF']
    dye.inputs['Base Color'].default_value=(.043,.068,.208,1)
    dye.inputs['Roughness'].default_value=.86
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    if count>5800: raise ValueError(f'{kind} uses {count} triangles; budget is 5800')
    print(f'[m9b] {kind}: {count} triangles')
    animate(rig,kind)
    return rig
