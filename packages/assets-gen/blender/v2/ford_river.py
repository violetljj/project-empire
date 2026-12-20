"""Hearthford's river frontage. Open carpenter frames, not background facades."""
from math import cos, sin, tau

from ford_river_kit import awning, bell, cask, roof, sheaf
from ford_river_dock import wharf
from ford_river_detail import ivy, kiln, mill_finish


WHEEL=(-.66,-1.16,.47)


def wheel(k):
    """Moving part only. Local origin through the spindle, axle parallel to Y."""
    def p(i,r,y):
        a=i*tau/24
        return r*cos(a),y,r*sin(a)
    for i in range(24):
        c=i+.5
        for face in (-1,1):
            y=face*.292
            k.beam(p(i,.861,y),p(i+1,.861,y),.101,.102,'oak' if i%3 else 'cut')
            k.beam(p(i,.801,y),p(i+1,.801,y),.048,.066,'tar')
            if not i%2:
                k.beam(p(c,.041,face*.171),p(c,.857,y),.081,.092,'cut')
                k.beam(p(c,.19,face*.216),p(c,.271,face*.216),.102,.096,'oak')
                k.beam(p(c,.789,y),p(c,.846,y),.131,.12,'tar')
                k.beam(p(c,.815,face*.34),p(c,.815,face*.371),.032,.032,'gold')
        # Wet bucket boards stand proud of the pair of polygonal felloes.
        paddle=[p(c-.13,.792,.28),p(c+.21,.928,.28),p(c+.35,.936,.28),p(c,.793,.28)]
        k.extrude(paddle,(0,-.56,0),'oak' if i%4 else 'cut')
        k.beam(p(c+.28,.934,-.329),p(c+.28,.934,.329),.035,.041,'tar')
    for r,front,back,mat in ((.154,-.26,.26,'oak'),(.175,-.292,-.256,'tar'),
                              (.174,.256,.292,'tar'),(.108,-.44,.448,'cut'),
                              (.122,-.408,-.34,'shade'),(.077,-.453,-.413,'gold')):
        k.extrude([p(2*i,r,back) for i in range(12)],(0,front-back,0),mat)


def fishing(k):
    """The two drying nets still hang on their rough forked willow rack."""
    k.box((.18,.196,.597),(2.31,1.49,1.194),'oak')
    for i in range(17):
        x=-.911+.137*i
        k.box((x,-.562,.629+.013*sin(i)),(.126,.061,1.155),
              ('oak','tar','oak','cut','oak')[i%5])
    for side in (-1,1):
        x=.18+1.161*side
        k.extrude([(x,.196-.747,1.18),(x,.196+.747,1.18),(x,.196,1.839)],(.041,0,0),'oak')
        for j in (-1,1):
            k.beam((x,.196,1.805),(x,.196+j*.874,1.077),.101,.095,'tar')
            k.beam((x,.196+j*.654,.335),(x,.196,1.109),.076,.074,'cut')
        for y in (-.56,.19,.93):
            k.beam((x,y,.003),(x+.025*sin(10*y),y,1.254),.101,.107,'tar')
    k.box((.18,-.606,1.091),(2.659,.11,.12),'tar')
    k.box((.446,-.612,.482),(.499,.042,.946),'shade')
    for i in range(6):
        k.box((.552+i*.036,-.644,.474),(.032,.039,.939),'cut' if i%3 else 'oak')
    for sign in (-1,1):
        x=.451+sign*.369
        k.beam((x,-1.087,0),(x+sign*.032,-1.087,.922),.054,.074,'oak')
        k.beam((x,-.59,1.11),(x,-1.168,.916),.07,.057,'oak')
    for i in range(9):
        x=.12+.084*i
        k.beam((x,-.613,1.133),(x,-1.207,.935+.014*cos(3*i)),.082,.092,'cut' if i%4 else 'oak')
    roof(k,.18,.196,1.968,1.392,.93,.805,'reed')
    k.box((.846,.496,1.893),(.222,.252,.631),'stone')
    k.box((.846,.496,2.178),(.278,.305,.121),'clay')
    kiln(k,True)
    ivy(k,(-.866,-.846,1.313),(-.945,-.672,.344),.303)
    ivy(k,(1.294,-.773,1.195),(1.274,-.713,.296),.239,7,8)
    cask(k,1.275,-.885,.012)
    cask(k,1.592,-.762,.017,.75)
    for x in (-1.874,-1.052,-.245):
        k.beam((x,-1.22,0),(x-.033,-1.167,1.159),.06,.054,'oak')
        k.beam((x,-1.22,.048),(x+.26,-1.23,.006),.061,.071,'tar')
    for x in (-1.889,-1.063):
        def knot(u,t):
            return x+.814*u,-1.192+.132*sin(3.14*t)*sin(3.14*u),1.09-.198*sin(3.14*u)-t*(.55+.201*sin(3.14*u))
        for i in range(9):
            u=i/8
            for t in (0.,.25,.5,.75):
                k.beam(knot(u,t),knot(u,t+.25),.009,.009,'reed')
            if i<8:
                for j in range(7):
                    t=j/6
                    k.beam(knot(u,t),knot(u+.125,t),.01,.01,'linen' if j==0 else 'reed')
            if i%2==1:
                k.box(knot(u,0),(.069,.055,.043),'cut')
                k.box(knot(u,1),(.042,.066,.058),'slate')


def lattice(k,x,y,h):
    k.box((x,y,h),(.393,.065,.471),'tar')
    k.box((x,y-.043,h),(.325,.032,.409),'shade')
    k.box((x,y-.061,h),(.033,.028,.41),'cut')
    k.box((x,y-.066,h+.048),(.328,.026,.029),'cut')
    k.box((x,y-.02,h-.229),(.494,.183,.059),'cut')
    for s in (-1,1):
        k.box((x+s*.18,y-.049,h),(.03,.043,.467),'oak')


def mill(k,stage,with_wheel=True):
    if stage=='I':
        fishing(k)
        return
    old=stage=='II'
    # The mill's stone pier grows into the dressed bank. The stair and door
    # stay landward, leaving the driven face entirely open to the water.
    k.box((.046,.261,.447),(3.063,1.724,.92),'stone')
    for i in range(8):
        k.box((-1.314+.39*i,-.638,.838),(.385,.154,.116),'chalk' if i%3 else 'stone')
    for side in (-1,1):
        x=.046+side*1.513
        for y in (-.56,1.066):
            for j in range(5):
                k.box((x,y,.085+.171*j),(.234 if j%2 else .312,.312 if j%2 else .226,.168),
                      'stone' if j%3 else 'chalk')
    k.box((.046,.26,1.368),(3.052,1.725,.939),'lime' if old else 'honey')
    for h in (.91,1.731):
        k.box((.046,.258,h),(3.26,1.888,.113),'oak')
    for x in (-1.457,-.774,.281,.873,1.57):
        for y in (-.624,1.147):
            k.box((x,y,1.324),(.087,.103,.868),'oak')
    for x in (-1.131,-.295,1.321):
        lattice(k,x,-.634,1.32)
    for a,b in ((-.743,-.532),(.256,.548),(.866,1.077)):
        k.beam((a,-.637,.987),(b,-.637,1.691),.07,.069,'oak')
    for x in (-1.494,1.572):
        k.extrude([(x-.042,-.597,1.751),(x-.042,1.126,1.751),
                   (x-.042,.26,2.633)],(.084,0,0),'chalk')
        for y in (-.61,.26,1.122):
            k.box((x,y,1.345),(.126,.105,.915),'tar')
            k.beam((x,y,1.714),(x,.26,2.603),.092,.101,'oak')
        for side in (-1,1):
            k.beam((x,.26+side*.951,1.658),(x,.26,2.59),.136,.125,'tar')
            k.beam((x,.26+side*.728,.934),(x,.26,1.673),.091,.08,'oak')
    k.box((.834,-.677,.588),(.645,.114,1.137),'shade')
    for i in range(6):
        k.box((.634+.085*i,-.747,.558),(.081,.062,1.092),'oak' if i!=3 else 'cut')
    k.beam((.61,-.787,.205),(1.045,-.787,.94),.059,.051,'tar')
    for i in range(3):
        k.box((.837,-1.153+.154*i,.039*(i+1)),(.797,.166,.078*(i+1)),'chalk')
    # The overshot wheel fills the gap under an offset lip; a narrower
    # lean-to shadows the right-hand door in the mature town.
    roof(k,.046,.255,2.744,1.797,1.102,.964,'reed' if old else 'moss_tile',sections=7,courses=6)
    mill_finish(k,old)
    if not old:
        # The hayloft dormer sits behind the front edge of the roof.
        k.box((.613,-.249,2.168),(.696,.534,.397),'plaster')
        for x in (.277,.949):
            k.box((x,-.529,2.211),(.081,.076,.365),'oak')
        lattice(k,.611,-.534,2.253)
        k.extrude([(.956,-.53,2.361),(.272,-.53,2.361),(.613,-.53,2.643)],(0,.566,0),'oak')
        roof(k,.613,-.296,2.697,.394,.456,.317,'umber_tile',turned=True,sections=2,courses=3)
        for x in (.462,1.488):
            k.beam((x,-.702,1.054),(x,-1.35,1.415),.064,.067,'oak')
        k.beam((.389,-1.345,1.438),(1.623,-1.345,1.438),.084,.067,'tar')
        k.extrude([(.32,-1.442,1.496),(1.682,-1.442,1.496),(1.682,-.633,1.72),
                   (.32,-.633,1.72)][::-1],(0,0,-.074),'slate')
    for i in range(3):
        sheaf(k,1.47+.19*i,-.847-.192*(i%2),.006,.77+.1*i,'linen' if i else 'reed')
    for x in (-.981,-.349):
        k.beam((x,-1.546,-.508),(-.66,-1.546,.466),.088,.081,'tar')
    k.box((-.66,-.704,.412),(.29,.309,.894),'oak')
    if with_wheel:
        off=len(k.verts)
        wheel(k)
        k.verts[off:]=[tuple(a+b for a,b in zip(p,WHEEL)) for p in k.verts[off:]]


def hall(k,stage):
    """An oak bell frame in I; the measuring floor is extended behind it in II."""
    first=stage=='I'
    cx=0 if first else -.89
    front=-.33 if first else -.91
    back=.33 if first else 1.04
    half=.605 if first else .942
    h=1.685 if first else 1.581
    for y in ((front,back) if first else (front,.066,back)):
        for s in (-1,1):
            x=cx+s*half
            k.box((x,y,.072),(.262,.27,.144),'stone')
            k.beam((x,y,.081),(x-s*.089,y,h),.138,.133,'oak',True)
            k.beam((x-s*.02,y,h-.613),(x-s*.576,y,h),.085,.078,'cut')
            k.box((x-s*.073,y,h-.156),(.164,.166,.063),'tar')
            k.box((x-s*.073,y-.094,h-.161),(.058,.043,.044),'gold')
            k.beam((x+s*.112,y,h-.132),(cx,y,h+.483),.093,.12,'tar')
            k.beam((x-s*.176,y,h+.012),(cx,y,h+.401),.071,.068,'oak')
        k.box((cx,y,h),(half*2+.244,.142,.133),'oak')
        k.box((cx,y,h+.231),(.091,.101,.504),'oak')
    for s in (-1,1):
        x=cx+s*(half-.079)
        k.box((x,(front+back)*.5,h+.038),(.12,back-front+.43,.143),'oak')
        for y,sign in ((front,1),(back,-1)):
            k.beam((x,y,h-.563),(x,y+sign*.516,h),.079,.085,'tar')
    roof(k,cx,(front+back)/2,h+.699,(back-front)/2+.301,half+.198,.717,
         'slate' if first else 'reed',turned=True,sections=4 if first else 6)
    bell(k,cx,front,h-.063,1.25 if first else 1.09)
    k.beam((cx+.279,front-.066,h-.093),(cx+.507,front-.127,.472),.018,.021,'reed')
    if first:
        return
    for x,y in ((-1.252,.22),(-.927,.697),(-1.422,-.494),(-1.335,.738)):
        sheaf(k,x,y,.013,1.06,'reed' if y<.3 else 'linen')
    cask(k,-.328,-.102,.004)
    for j,(x,y,paint) in enumerate(((.974,.851,'linen'),(1.81,.024,'madder'),(.982,-.894,'reed'))):
        awning(k,x,y,0,1.166,.777,paint)
        k.box((x,y,.357),(1.012,.521,.073),'cut')
        for s in (-1,1):
            k.box((x+s*.365,y,.167),(.097,.408,.331),'oak')
        for i in range(5):
            k.box((x+(i-2)*.163,y,.446),(.144,.267,.117+.043*cos(i)),'clay' if (i+j)%3 else 'gold')


def skiff(k):
    """Small working punt, facing -Y; pivot at the waterline, not at its keel."""
    from ford_river_dock import barge
    from ford_river_kit import lathe
    start=len(k.verts)
    barge(k,0,0,2.106,-tau/4,cargo=True,underway=True)
    k.verts[start:]=[(x,y,z+.30) for x,y,z in k.verts[start:]]

    # The weight rests on the forward knee. Both fists lie on the same pole.
    def pole(h):
        return .374-.255*h,1.053-1.203*h,h
    k.beam(pole(-.068),pole(.842),.024,.025,'cut')
    k.beam(pole(.807),pole(.838),.032,.032,'tar')
    for side in (-1,1):
        x=.077*side
        y=.468+side*.125
        k.beam((x,y,.028),(x,y-.122,.034),.071,.068,'tar',True)
        knee=(x+.021,y-.058,.159)
        k.beam((x,y-.006,.048),knee,.059,.061,'oxblood')
        k.beam(knee,(x*.76,.467,.307),.081,.08,'tar',True)
    # Shirt, wide belt, falling collar. A slight forward tilt in each ring.
    rows=[(.311,.126,.479),(.397,.091,.473),(.422,.095,.464),(.524,.113,.426),(.559,.065,.402)]
    def seam(row,i):
        h,r,y=row
        a=tau*i/8
        return .029+r*cos(a),y+r*.81*sin(a),h+.011*sin(a)
    for a,b,mat in zip(rows,rows[1:],('bluecloth','oxblood','bluecloth','linen')):
        for i in range(8):
            k.panel([seam(a,i),seam(a,i+1),seam(b,i+1),seam(b,i)],mat)
    for side,grip in ((1,.452),(-1,.64)):
        elbow=(.221,.383,.476) if side>0 else (-.004,.251,.574)
        shoulder=(.031+.098*side,.427,.506)
        k.beam(shoulder,elbow,.076,.071,'linen',True)
        k.beam(elbow,pole(grip),.047,.046,'cut',True)
        k.beam(pole(grip-.017),pole(grip+.018),.057,.054,'sand',True)
    lathe(k,.04,.38,0,[(.042,.535),(.044,.57),(.067,.592),(.072,.66),(.058,.695)],
          ('cut','sand','sand','tar'),8)
    k.beam((.041,.338,.605),(.056,.294,.621),.031,.021,'cut')
    k.box((.041,.432,.628),(.147,.064,.092),'tar')
    lathe(k,.045,.376,0,[(.068,.654),(.137,.646),(.14,.657),(.075,.687),
                       (.071,.703),(.046,.74),(.005,.749)],
          ('oak','reed','straw','oxblood','reed','straw'),10)
