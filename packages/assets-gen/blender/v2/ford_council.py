"""Bell, charter, oath, crown. The playable four-tile council house.

The stair and weigh doors are on the closed plot, never on the public road.
All six variants use the houses' atlas and the same ground and flue centres.
"""
from math import sin
from random import Random

from aegis_dyers_craft import arc_door, window
from ford_homes_parts import chimney, jetty
from ford_river_kit import awning
from ford_spur_wood import roof, bow
from ford_livery import banner, bell, shield_rim
from ford_botany import card

NAMES = ('hamlet', 'league', 'elm', 'spur', 'elm-royal', 'spur-royal')
HEARTH = (2.846, 3.206, 3.856, 4.041)


def court(k):
    # Eight splayed corners and one swept threshold. Keep the ground level
    # dark under the public porch; only the exposed approach is chalked.
    plan = [(-1.98,-1.32),(-1.407,-1.98),(1.36,-1.98),(1.98,-1.55),
            (1.98,1.653),(1.572,1.98),(-1.556,1.98),(-1.98,1.683)]
    k.extrude([(x,y,0.) for x,y in plan],(0,0,.069),'sill')
    for i in range(7):
        x=(i-3)*.396
        k.box((x,-1.619,.071),(.391,.665+.034*sin(i*9.),.026),
              'quarry' if i%3 else 'fossil')


def nave(k, age, military):
    """The hall grows a west gable behind the original timber bell."""
    z = (.324,.436,1.353,1.353)[age]
    eave = (1.49,1.834,2.643,2.81)[age]
    h = (2.381,2.708,3.556,3.772)[age]
    widths = (2.913,3.228,3.419,3.419)
    width = widths[age]
    dye = 'moss_tile' if not age else 'umber_tile' if age==1 else 'slate'
    jetty(k,0,.885,1.451,width,z,eave,h,'lime' if age<2 else 'plaster',dye,
          turn=True,wing=.183,bow=.167,frame='oxblood' if military else 'oak')
    # Roof truss bays are offset from the solid corner posts. Both faces
    # are occupied so the hall can be approached from any shore.
    for back,y in ((False,.149),(True,1.619)):
        for j in range(4):
            x=(j-1.5)*width*.24
            if not back and j==1:
                arc_door(k,x,y,z+.046,.461,.979)
                continue
            window(k,x,y,eave-.561,.388,.637,'back' if back else False)
            if j!=1:
                k.beam((x-.263,y,z+.11),(x-.243,y,eave-.061),.067,.109,'oak')
    for s in (-1,1):
        x = s*(width*.5+.018)
        window(k,x,.866,eave-.577,.551,.644,True if s==1 else 'left',True)
        window(k,x,.875,eave+.241,.239,.341,True if s==1 else 'left')
        if not age and s == -1:
            from ford_almonry import lights
            lights(k, x, .866, eave-.577)
    # The flue is deliberately off the centreline, clear of every ridge.
    chimney(k,-1.178,1.236,HEARTH[age],.261,False)
    clerestory(k,age,h,military)


def clerestory(k, age, h, military):
    """A raised timber light along the ridge, seated astride both slopes.

    Keep the chimney on the low side of the west end. The monitor gets
    taller, a second bay and then a full lantern at the royal court.
    """
    if not age:
        return
    x = (.48 if age==1 else .234)
    half = (.632,.847,1.012)[age-1]
    edge = h + (.205,.281,.376)[age-1]
    key = 'oxblood' if military else 'oak'
    # The old roof passes through the open box below the two sills.
    k.box((x,.885,(h+edge)*.5-.072),(half*2,.337,edge-h+.144),'shade')
    for s in (-1,1):
        y=.885+.176*s
        k.box((x,y,h-.089),(2*half+.066,.069,.133),'tar')
        k.box((x,y,h-.019),(2*half+.093,.095,.044),'cut')
        n=2+age
        for j in range(n+1):
            u=x-half+2*half*j/n
            k.box((u,y,(edge+h)*.5),(.056,.067,edge-h+.045),key)
            if j<n:
                k.beam((u+.041,y,h+.011),(u+2*half/n-.04,y,edge-.023),.035,.042,'cut')
        k.box((x,y,edge-.012),(2*half+.074,.086,.053),key)
        a=x+s*(half+.011)
        k.panel([(a,.697,edge-.018),(a,1.073,edge-.018),
                 (a,.885,edge+.182)][::s],'lime')
        k.box((a,.885,(edge+h)*.5),(.057,.047,edge-h+.238),key)
    def ridge(u,v):
        return (x+u*(half+.11),.885+v*.286,edge+.186-.202*abs(v)+.057*u*u)
    roof(k,ridge,[-1.,0.,1.],[-1.,0.,1.],.048,
         material='slate' if age==1 or military else 'moss_tile')
    if age==3:
        for s in (-1,1):
            a,b,c=ridge(.884*s,0.)
            k.box((a,b,c+.068),(.076,.076,.187),'tar')
            k.box((a,b,c+.17),(.103,.103,.055),'gold')


def seal(k,x,y,z,r,small,military):
    """Carved shields on a deep gable beam: grain, spur or the white elm."""
    # Local X/Z is the outside of the bell loft, looking in from the stair.
    def face(path,depth,key):
        k.panel([(x+r*a,y-depth,z+r*b) for a,b in path],key)
    base='oxblood' if military or small else 'indigo'
    shield_rim(k,x,y,z,r,base)
    if military:
        face([(-.56,.38),(-.30,-.32),(0,-.664),(.30,-.32),(.56,.38),(0,.578)],.12,'fossil')
        face([(-.29,.276),(0,-.413),(.29,.276),(0,.392)],.13,'oxblood')
    else:
        face([(-.065,-.689),(.065,-.689),(.065,.293),(-.065,.293)],.12,'gold')
        dye='straw' if small else 'fossil'
        face([(-.192,.348),(0,.105),(.192,.348),(0,.709)],.13,dye)
        for s in (-1,1):
            for j in range(2):
                f=-.479+.378*j
                face([(s*a,f+b) for a,b in
                      [(0,0),(.339,.034),(.568,.368),(.242,.297)]][::s],.13,dye)


def stair(k, x, end, level, steps, width):
    for i in range(steps):
        y=-1.802+(i+.5)*(1.802+end)/steps
        h=.073+(level-.073)*(i+1)/steps
        d=(1.802+end)/steps
        k.box((x,y,h*.5),(width,d+.007,h),'quarry' if i%3 else 'sill')
        k.box((x,y-d*.436,h-.011),(width+.021,.05,.035),'fossil')
    for s in (-1,1):
        a=x+s*width*.494
        k.beam((a,-1.761,.174),(a,end,level+.074),.083,.129,'sill')
        if steps<5:
            continue
        for y,h in ((-1.754,.457),(end,level+.347)):
            k.box((a,y,h*.5),(.123,.142,h),'quarry')
            k.box((a,y,h),(.161,.184,.063),'fossil')
        k.beam((a,-1.754,.427),(a,end,level+.367),.068,.064,'cut')


def lantern(k,x,y,z,w,royal,military,small=False):
    from ford_courses import shoe
    # Tapered, open four-post frame. A bell shows the public purpose of
    # this site long before the last storey is built.
    half=w*.5
    crown = z + (1.35 if small else 1.635 if royal else 1.409)
    for s in (-1,1):
        u=x+s*half*.81
        for t in (-1,1):
            v=y+t*half*.746
            key='oxblood' if military else 'oak'
            k.beam((u,v,z-.034),(u-s*.036,v-t*.036,crown),.124,.133,key)
            k.box((u,v,z+.134),(.19,.202,.279),'quarry')
            k.box((u,v,z+.269),(.206,.217,.063),'fossil')
            # Offset with the rake of the post rather than the square plinth.
            shoe(k,u-s*.009,v-t*.009,z+.300,.138,.146,.053,.073,'tar')
            k.box((u-s*.01,v-t*.01,z+.381),(.154,.164,.034),'cut')
            k.box((u,v,crown-.259),(.161,.156,.082),'gold')
            k.beam((u,v,crown-.596),(x+s*.115,v,crown-.055),.094,.101,'cut')
            k.beam((u,v,crown-.456),(u,y+t*.087,crown-.062),.073,.079,'cut')
        k.box((u,y,crown-.025),(.153,w*.963,.135),'tar')
        k.box((x,y+s*half*.744,crown),(w+.145,.171,.154),key)
    k.box((x,y,crown-.064),(w,.171,.169),'cut')
    bell(k,x,y,crown-(1.057 if not small else .848),1.216 if not small else .947)
    if small:
        # Lead the pull out over the lip, then down beside the post.
        lever=(x+.451,y-.221,crown-.119)
        grip=(x+.449,y-.249,z+.486)
        k.beam((x+.17,y,crown-.068),lever,.044,.049,'oak')
        k.beam(lever,grip,.016,.016,'reed')
        k.beam(grip,(x+.449,y-.249,z+.399),.037,.037,'cut')
    # The pinched hip and swept verge echo the prow and transverse ribs
    # of the barges below. The crown's tips are bright, never a gold roof.
    height=.806 if small else 1.143 if royal else .995
    def point(u,v):
        r=abs(v)
        length=(.23+.77*min(1.,r*1.75)) if not military else 1.
        return (x+v*(half+.153),y+u*(half+.134)*length,
                crown+.033+height*(1.-1.58*r+.58*r*r)+.17*u*u)
    paint='slate' if military or small else 'moss_tile'
    roof(k,point,[-1.,-.51,0.,.51,1.],[-1.,-.681,-.411,0.,.411,.681,1.],
         .077,trim='gold' if not small else 'cut',material=paint)
    for s in (-1,1):
        for t in (-1,1):
            a,b,c=point(s,0.),point(s,t*.411),point(s,t)
            low=(x,c[1],c[2]-.027)
            k.panel([a,b,c,low][::s*t],'moss_tile' if not military else 'plaster')
            k.beam(a,b,.077,.069,'cut')
            k.beam(b,c,.077,.069,'cut')
            k.beam(b,low,.05,.063,'oak')
        u,v,h=point(s,0.)
        k.beam((u,v,h-.075),(u,v+s*.069,h+.247),.049,.063,'gold')
        k.beam((u-.192,v,h-.084),(u+.192,v,h-.084),.058,.046,'gold')
    # A scarfed apron bridges the gap between the projecting roof and
    # the beam. Its knees rise from the posts, not from the hanging cloth.
    reach=half+.134
    for side in (-1,1):
        face=y+side*reach
        k.box((x,face,crown+.131),(w+.306,.091,.149),'tar')
        k.box((x,face+side*.034,crown+.174),(w+.351,.061,.054),'cut')
        for sign in (-1,1):
            u=x+sign*half*.81
            k.beam((u,y+side*half*.746,crown-.284),
                   (u,face,crown+.11),.099,.113,key)
            k.box((u,face,crown+.094),(.164,.155,.125),'oak')
            k.box((u,face+side*.079,crown+.099),(.083,.039,.072),'gold')
    bow(k,(x-half*.79,y-half*.746,crown-.416),
        (x+half*.79,y-half*.746,crown-.416),.356,.087,.116,trim='cut',steps=6)
    fy=y-reach
    radius=.248 if small else .339 if royal else .301
    k.beam((x,fy,crown+.119),point(-1.,0.),.101,.1,key)
    # Hip roofs recede toward the apex; a timber knee props the seal.
    if not military:
        k.beam((x,fy,crown+.11),(x,fy,crown+.53),.126,.109,key)
        k.beam((x,fy,crown+.485),(x,y,crown+.135),.086,.085,'oak')
    seal(k,x,fy-.042,crown+.307,radius,small,military)


def tally(k,x,y,z):
    """The public weigh-house: a pair of gilt pans above the grain sacks."""
    def plate(w,h,c,d):
        return [(x + a, y - d, z + b) for a,b in [
            (-w,-h+c), (-w+c,-h), (w-c,-h), (w,-h+c),
            (w,h-c), (w-c,h), (-w+c,h), (-w,h-c)]]
    k.extrude(plate(.367,.126,.039,-.042),(0.,-.084,0.),'oak')
    k.panel(plate(.344,.109,.031,.044),'gold')
    k.panel(plate(.326,.093,.03,.047),'tar')

    def inlay(points, d=.052):
        k.panel([(x+a,y-d,z+b) for a,b in points], 'gold')

    inlay([(-.053,-.074),(.053,-.074),(.012,-.027),(0.,.087),(-.012,-.027)])
    inlay([(-.193,.033),(0.,.051),(.193,.033),(.193,.053),(0.,.077),(-.193,.053)],.055)
    for hand in (-1,1):
        u=hand*.187
        for s in (-1,1):
            a=u+s*.067
            inlay([(a-.007,-.034),(a+.007,-.034),(u+.008,.046),(u-.008,.046)])
        inlay([(u-.082,-.021),(u-.045,-.064),(u,-.076),
               (u+.045,-.064),(u+.082,-.021)],.055)


def window_box(k, age):
    """A low herb bed and loose lavender spikes, not a squared-off hedge."""
    k.box((1.183,-1.411,.144),(1.083,.178,.165),'sill')
    k.box((1.183,-1.396,.25),(1.073,.193,.083),'oak')
    k.box((1.183,-1.396,.289),(1.044,.153,.021),'tar')
    rng=Random(613)
    # Low herbs trail over the front plank; the mint grows in clumps
    # behind them. Leave breaks between the higher flowers.
    for i in range(9):
        t=i/8
        x=.704+t*.953
        card(k,(x,-1.488,.168+rng.uniform(-.029,.052)),rng.uniform(.16,.24),
             rng.uniform(.19,.276),rng.uniform(-.51,.4),4,rng.uniform(-.074,.054),.86)
        if not age and i not in (2,6):
            card(k,(x,-1.361,.277),.259,rng.uniform(.159,.253),
                 rng.uniform(-1.21,1.15),7,rng.uniform(-.094,.085),.88)
    for x,h,lean,species in [(.796,.235,-.082,6),(.963,.179,.041,5),
                              (1.273,.284,.067,6),(1.448,.213,-.028,6),
                              (1.555,.161,.073,5)]:
        card(k,(x,-1.431,.268),.208,h,rng.uniform(-.695,.843),species,lean,.937)


def early(k, age):
    cx=-.553
    base=.248+age*.178
    footing=.324 if not age else base
    k.box((0,.844,footing*.5),(3.279,1.573,footing),'quarry')
    k.box((cx,-.613,base*.5),(1.887,1.493,base),'sill')
    k.box((cx,-.624,base-.037),(1.944,1.528,.088),'fossil')
    stair(k,cx,-1.346,base,2+age,.973)
    z=base+age*.655
    if age:
        for s in (-1,1):
            for t in (-1,1):
                x,y=cx+s*.662,-.696+t*.481
                k.box((x,y,base+.307),(.167,.159,.721),'oak')
                k.beam((x,y,base+.129),(x-s*.373,y,z-.048),.066,.08,'cut')
            k.box((cx,-.69+s*.482,z-.051),(1.786,.199,.139),'tar')
        k.box((cx,-.689,z-.011),(1.765,1.354,.083),'cut')
    lantern(k,cx,-.692,z,1.528,False,False,True)
    for s in (-1,1):
        banner(k,cx+s*.621,-1.382,z+1.335,.243,.636 if not age else .934)
    # The barley measure and tally board become a public weighing shed.
    if age:
        awning(k,1.163,-.718,.069,1.311,1.248,'madder')
        k.box((1.168,-1.071,.45),(1.13,.494,.078),'cut')
        for x in (.752,1.564):
            k.box((x,-1.069,.242),(.15,.406,.407),'oak')
        for i in range(5):
            k.box((.79+i*.155,-1.108,.572),(.137,.28,.176),'reed' if i%2 else 'linen')
        banner(k,.757,-1.383,1.172,.261,.354)
    else:
        from ford_almonry import drain, weighing
        drain(k)
        weighing(k)
        k.box((1.38,-.062,.393),(.094,.093,.69),'oak')
        tally(k,1.38,-.084,.765)
    window_box(k,age)


def build(k, name):
    age = 0 if name=='hamlet' else 1 if name=='league' else 2+int('royal' in name)
    military=name.startswith('spur')
    court(k)
    nave(k,age,military)
    if age<2:
        early(k,age)
    else:
        from ford_oath import raised
        raised(k,age==3,military)
