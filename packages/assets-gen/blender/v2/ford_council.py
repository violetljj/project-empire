"""Bell, charter, oath, crown. The playable four-tile council house.

The stair and weigh doors are on the closed plot, never on the public road.
All six variants use the houses' atlas and the same ground and flue centres.
"""
from math import sin
from random import Random

from aegis_dyers_craft import arc_door, window
from ford_homes_parts import chimney, jetty, pots
from ford_river_kit import awning, cask, sheaf
from ford_spur_wood import banner, bell, roof
from ford_elm_grove import spray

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
    # The flue is deliberately off the centreline, clear of every ridge.
    chimney(k,-1.178,1.236,HEARTH[age],.261,False)
    if age>=2:
        for j in range(2):
            x=-1.111+j*1.923
            for s in (-1,1):
                k.beam((x,.897,h+.033),(x,.897+s*.171,h+.272),.041,.046,'gold')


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
            k.box((u,v,crown-.259),(.161,.156,.082),'gold')
            k.beam((u,v,crown-.596),(x+s*.115,v,crown-.055),.094,.101,'cut')
            k.beam((u,v,crown-.456),(u,y+t*.087,crown-.062),.073,.079,'cut')
        k.box((u,y,crown-.025),(.153,w*.963,.135),'tar')
        k.box((x,y+s*half*.744,crown),(w+.145,.171,.154),key)
    k.box((x,y,crown-.064),(w,.171,.169),'cut')
    bell(k,x,y,crown-(1.057 if not small else .848),1.216 if not small else .947)
    if small:
        k.beam((x+.183,y,crown-.068),(x+.272,y-.234,z+.069),.017,.017,'reed')
    # The pinched hip and swept verge echo the prow and transverse ribs
    # of the barges below. The crown's tips are bright, never a gold roof.
    height=.806 if small else 1.143 if royal else .995
    def point(u,v):
        r=abs(v)
        length=(.23+.77*min(1.,r*1.75)) if not military else 1.
        return (x+v*(half+.153),y+u*(half+.134)*length,
                crown+.033+height*(1.-1.58*r+.58*r*r)+.17*u*u)
    paint='slate' if military or small else 'copper'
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
    # Two sacks and the tally board, then a public weighing shed.
    if age:
        awning(k,1.163,-.718,.069,1.311,1.248,'madder')
        k.box((1.168,-1.071,.45),(1.13,.494,.078),'cut')
        for x in (.752,1.564):
            k.box((x,-1.069,.242),(.15,.406,.407),'oak')
        for i in range(5):
            k.box((.79+i*.155,-1.108,.572),(.137,.28,.176),'reed' if i%2 else 'linen')
        banner(k,.757,-1.383,1.172,.261,.354)
    else:
        cask(k,1.239,-.43,.077,1.099)
        sheaf(k,.874,-.727,.07,1.21)
        sheaf(k,1.212,-.903,.071,1.182,'reed')
        k.box((1.38,-.062,.393),(.094,.093,.69),'oak')
        k.box((1.38,-.084,.765),(.734,.083,.251),'cut')
    k.box((1.183,-1.411,.144),(1.083,.178,.165),'sill')
    pots(k,1.183,-1.43,.252,1.067,6)
    if not age:
        garden=Random(613)
        for i in range(7):
            spray(k,garden,(1.564-i*.147,-1.261,.313),.131,.22,'leaf','turf')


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
