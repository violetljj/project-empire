"""The military workshop: an open fitting bay under the armourer's loft.

A tall front arch, low side arcade with breastplates and an unfinished
carriage leave the central approach legible. A shop, not another furnace.
"""
from math import cos, pi, sin

from fortress_relief import standard
from furnace_yards_arms import carriage, fittings
from furnace_yards_iron import course, jambs
from ironforge_guild_works import hood


AXIS = -.236


def _bay(k):
    x = AXIS
    # Rear wall and returns. Light comes through the sides of the arch.
    course(k,x,.682,.028,1.287,.299,.24,'stone',.033)
    # The rear hatch is open above a planked half door, under a common lintel.
    k.beam((x-.41,.69,.99),(x+.41,.69,.99),.228,.167,'tar')
    for i in range(7):
        u = x+.067*(i-3)
        k.beam((u,.617,.239),(u,.617,.642+.011*sin(i*5)),.065,.046,'oak')
        if i%2:
            k.beam((u,.615,.652),(u,.615,.931),.026,.026,'iron')
    k.beam((x-.25,.633,.632),(x+.25,.633,.632),.103,.048,'cut')
    for s in (-1,1):
        k.box((x+.41*s,.683,.659),(.367,.194,.864),'brick')
        k.beam((x+.235*s,.677,.24),(x+.235*s,.677,.973),.058,.222,'oak')
        k.beam((x+.228*s,.673,.377),(x+.081*s,.673,.378),.035,.039,'iron')
        u = x+.504*s
        course(k,u,.135,.032,.248,1.11,.18,'sill',.02)
        k.box((u,.136,.617),(.187,1.008,.869),'brick')
        for y in (-.353,.102,.583):
            course(k,u,y,.029,.294,.25,.226,'stone',.019)
            k.beam((u,y,.198),(u,y,1.218),.226,.152,'oak',True)
            k.beam((u+.091*s,y,.263),(u+.113*s,y+.198,.93),.044,.048,'cut')
        for i in range(3):
            course(k,u,-.387,.175+.155*i,.231,.238,.159,
                   'stone' if i==1 else 'quarry',.009,.03)
        course(k,u,-.383,.625,.264,.264,.096,'chalk',.006,.031)
        k.beam((u,-.521,1.101),(u,.862,1.101),.129,.131,'tar',True)
        k.beam((u,-.356,.799),(u,-.569,1.122),.071,.079,'cut')
        k.beam((u,.632,.781),(u,.878,1.117),.069,.079,'oak')
        k.beam((u,.787,.268),(x+.258*s,.796,.972),.077,.079,'oak')
    for y in (-.449,.796):
        k.beam((x-.622,y,1.049),(x+.622,y,1.049),.123,.115,'tar',True)
    for i in range(5):
        y = -.34+.26*i
        k.beam((x-.504,y,1.122),(x+.504,y,1.122),.089,.083,'oak')
    # No painted black door: the arch returns into the shadowed aisle.
    n = 13
    pts = [(x+.376*cos(i*pi/n),.64+.306*sin(i*pi/n)) for i in range(n+1)]
    for i in range(n):
        a,h = pts[i]
        b,t = pts[i+1]
        k.panel([(b,-.409,t),(a,-.409,h),(a,-.409,1.056),(b,-.409,1.056)],'brick')
        k.panel([(a,-.412,h),(b,-.412,t),(b,-.21,t),(a,-.21,h)],'sill')
        k.panel([(a,-.21,h),(b,-.21,t),(b,-.21,1.054),(a,-.21,1.054)],'stone')
    jambs(k,x,-.303,.64,.376,.306,.091,.182,n)
    for i in range(4):
        course(k,x,-.795+.262*i,.029,.704,.246,.03,'stone' if i%2 else 'sill',.005)
    # A flared hood at the street end of the loft.
    k.box((x,.134,1.185),(1.14,1.309,.106),'oak')
    for i in range(7):
        u = x+.174*(i-3)
        k.beam((u,-.594,1.168),(u,-.381,1.168),.071,.101,'cut',True)


def _gable(k):
    x = AXIS
    hood(k,x,.157,1.227,1.354,1.493,.879,cross=True,tile='terra',
         lean=.021,face='plaster',patched=True)
    # A recessed fanlight in the overhanging, clipped front gable.
    k.beam((x-.602,-.59,1.217),(x+.602,-.59,1.217),.08,.089,'tar',True)
    for side in (-1,1):
        u = x+.459*side
        k.beam((u,-.589,1.217),(x-.026,-.465,2.071),.047,.051,'tar')
        k.beam((x+.288*side,-.602,1.252),(x+.279*side,-.58,1.51),.046,.048,'oak')
    k.beam((x-.014,-.577,1.47),(x-.028,-.47,2.059),.073,.071,'oak')
    # Splayed, leaded light. Flat panels stay inside the wooden reveal.
    n = 9
    def glass(u,t,y):
        return x+.192*u,y,1.281+t*(.157+.183*max(0.,1-u*u)**.5)
    for j in range(n):
        a = -1+2*j/n
        b = -1+2*(j+1)/n
        k.panel([glass(a,0,-.616),glass(b,0,-.616),glass(b,1,-.616),glass(a,1,-.616)],
                'mist' if j%3 else 'smoke')
        k.panel([glass(a,1,-.619),glass(b,1,-.619),glass(b,1,-.509),glass(a,1,-.509)],'tar')
        k.beam(glass(a,1,-.633),glass(b,1,-.633),.039,.046,'oak')
        if not j%2:
            k.beam(glass(a,0,-.626),glass(a,1,-.626),.023,.024,'iron')
    for u in (-1,1):
        k.panel([glass(u,0,-.617),glass(u,0,-.534),glass(u,1,-.534),glass(u,1,-.617)][::u],'oak')
        k.beam(glass(u,0,-.631),glass(u,1,-.631),.041,.053,'oak')
    k.beam((x-.242,-.629,1.255),(x+.242,-.629,1.255),.108,.053,'cut')
    k.beam((x-.202,-.642,1.439),(x+.202,-.642,1.439),.028,.021,'iron')
    # The gabled window on the other pitch lights the upper work room.
    k.box((.075,.399,1.495),(.469,.447,.436),'plaster')
    for y in (.182,.612):
        k.beam((.309,y,1.297),(.309,y,1.718),.05,.062,'oak')
    for i in range(5):
        y = .243+.078*i
        k.box((.312,y,1.55),(.032,.072,.225),'smoke' if i%2 else 'mist')
        k.beam((.338,y-.039,1.416),(.338,y-.039,1.717),.023,.029,'iron')
    for z in (1.407,1.68):
        k.beam((.334,.148,z),(.334,.663,z),.071,.06,'oak')
    hood(k,.12,.391,1.725,.623,.655,.266,tile='coal',lean=.006,face='oak')


def _arcade(k):
    for y in (-.163,.736):
        course(k,.816,y,.032,.19,.191,.163,'stone',.018)
        k.beam((.816,y,.147),(.816,y,.994),.083,.079,'oak',True)
        k.beam((.816,y,.708),(.538,y,1.063),.056,.063,'cut')
    # A lapped slate canopy curls out over the line of plate armour.
    def row(a,t,d):
        return .281+.577*t,.337+a*(.523+.043*t),1.25-.439*t+.199*t*t+.018*a*a+d
    for j in range(4):
        s,t = j*.25,(j+1)*.25
        for i in range(4):
            a,b = -.5*i+1.,-.5*i+.5
            k.sheet([row(b,s,0),row(b,t,.016),row(a,t,.016),row(a,s,0)],'slate')
            k.panel([row(b,t,0),row(a,t,0),row(a,t,.016),row(b,t,.016)],'iron')
        for a in (-1.,1.):
            k.beam(row(a,s,-.029),row(a,t,-.029),.054,.057,'oak')
    for a in (-1.,-.5,0.,.5):
        k.beam(row(a,1.,-.064),row(a+.5,1.,-.064),.055,.076,'tar')
    k.beam((.816,-.213,.95),(.816,.838,.95),.078,.077,'oak')
    for a in (-.89,.73):
        for t in (0.,.5):
            k.beam(row(a,t,-.061),row(a,t+.5,-.061),.053,.068,'oak')


def armory(k):
    _bay(k)
    _gable(k)
    _arcade(k)
    carriage(k)
    fittings(k)
    k.beam((-.779,-.462,1.117),(-.741,-.674,1.126),.059,.061,'tar')
    standard(k,'ironforge_guild',(-.696,-.653,1.135),.384,.588)
