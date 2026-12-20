"""The great wheelwrights of Hearthford. Street at -Y, Z up, three tiles.

The open side of the yard is a lifting machine: a geared windlass, two
trestles and a counterweighted jib, with a baulk already in its sling.
"""
from math import cos, sin, tau

from ford_spur_wood import banner


def wheel(k, center, radius, phase, geared=False):
    """Front-facing iron-shod cartwheels; the ratchet faces the east lane."""
    x,y,z = center
    n = 24 if geared else 16
    def p(i, r, reach):
        a = phase + i*tau/n
        u,v = r*radius*cos(a), r*radius*sin(a)
        return (x+reach,y+u,z+v) if geared else (x+u,y-reach,z+v)

    d = .077 if geared else .054
    bore = .709 if geared else .818
    for i in range(n):
        for a,b,u,v,mat in [
                (bore,1.,-d,-d,'oak'), (1.,1.,-d,d,'tar' if geared else 'shade'),
                (1.,.923,d,d,'slate'), (.923,bore,d,d,'oak' if i%3 else 'cut'),
                (bore,bore,d,-d,'cut')]:
            k.panel([p(i,a,u),p(i+1,a,u),p(i+1,b,v),p(i,b,v)],mat)
        if i%2:
            continue
        if geared:
            # Square pawl seats taper at their tips. They are short teeth,
            # not the paddles of the river mill.
            tooth = [p(i+t,r,-.064) for t,r in
                     [(-.56,.972),(-.36,1.156),(.36,1.156),(.56,.972)]]
            k.extrude(tooth,(.128,0,0),'cut')
        if not geared or not i%4:
            w = .101 if geared else .057
            k.beam(p(i,.112,0.),p(i,bore+.045,0.),w,w,'cut')
            if geared:
                k.beam(p(i,.768,d-.01),p(i,.768,d+.023),.038,.038,'gold')
    for r,a,b,mat in [(.227,-d-.039,d+.025,'tar'),(.192,d+.022,d+.068,'cut'),
                      (.111,d+.064,d+.086,'gold' if geared else 'shade')]:
        k.extrude([p(i*n/8,r,a) for i in range(8)],
                  (b-a,0,0) if geared else (0,a-b,0),mat)


def spindle(k, y, z, profile, sides=10):
    """Lathe in the direction of the windlass axle, from left to right."""
    def ring(x,r):
        return [(x,y+r*cos(i*tau/sides),z+r*sin(i*tau/sides)) for i in range(sides)]
    first,r,_ = profile[0]
    prev = ring(first,r)
    k.panel(prev[::-1],'tar')
    for x,r,key in profile[1:]:
        curr = ring(x,r)
        for i in range(sides):
            k.panel([prev[i-1],prev[i],curr[i],curr[i-1]],key)
        prev = curr
    k.panel(prev,'gold')


def windlass(k):
    for x in (.057,1.026):
        k.box((x,.371,.175),(.247,1.959,.209),'quarry')
        k.box((x,.371,.302),(.182,1.931,.117),'tar')
        k.box((x,.356,.681),(.167,.192,.783),'oak')
        k.box((x,.356,.982),(.207,.338,.235),'tar')
        for y in (-.441,1.183):
            a,b = (x,y,.311),(x,.355,2.475)
            k.beam(a,b,.159,.179,'oak',True)
            # Shrunk hoops on the feet of the two A-frames.
            for t in (.075,.876):
                def along(u):
                    return tuple(m+u*(n-m) for m,n in zip(a,b))
                k.beam(along(t),along(t+.031),.181,.205,'shade')
            k.beam((x,y,.435),(x,.361,.993),.066,.071,'cut')
        k.box((x,.355,1.031),(.183,1.381,.133),'cut')
        k.box((x,.355,1.781),(.179,.761,.122),'oak')
    for y in (-.426,1.174):
        k.box((.54,y,.361),(1.281,.113,.133),'oak')
    k.box((.54,.886,1.058),(1.208,.123,.127),'tar')
    for x in (.057,1.026):
        k.beam((x,.895,1.08),(1.083-x,.608,1.793),.079,.086,'cut')

    spindle(k,.356,.985,[(-.114,.112,None),(.256,.112,'oak'),(.256,.276,'cut'),
                         (.321,.276,'tar'),(.321,.203,'oak'),(.758,.203,'reed'),
                         (.758,.276,'cut'),(.824,.276,'tar'),(.824,.112,'oak'),
                         (1.277,.112,'oak')],12)
    for i in range(6):
        x = .344+i*.074
        spindle(k,.356,.985,[(x,.201,None),(x+.019,.219,'reed'),
                             (x+.056,.219,'reed'),(x+.067,.201,'cut')],8)
    wheel(k,(1.236,.356,.985),.563,.117,True)
    k.beam((1.169,.176,1.776),(1.273,.32,1.577),.097,.089,'shade')


def jib(k):
    # The forks straddle the crown sheave. The line from the drum and the
    # vertical fall are on opposite tangents; keep the slot between them open.
    for x in (.373,.707):
        def point(y):
            return x,y,2.445+(.355-y)*.529
        k.beam(point(1.259),point(-1.193),.141,.194,'cut',True)
        for y in (1.152,.279,-.738,-.991):
            k.beam(point(y),point(y-.071),.158,.219,'tar')
        # The kingpost and tension stays read against the sky even when
        # the two main beams line up in the isometric view.
        crown = (x,.347,3.041)
        k.beam(point(.347),crown,.108,.113,'oak')
        for y in (-.967,1.106):
            k.beam(crown,point(y),.042,.044,'tar')
        k.box(crown,(.138,.141,.068),'gold')
        k.box((x,1.111,1.881),(.073,.075,.487),'shade')
        k.box((x,1.111,1.631),(.093,.441,.398),'tar')
    k.box((.54,.348,2.986),(.452,.137,.104),'oak')
    for y,z in [(.356,2.447),(-1.089,3.206)]:
        width = .711 if y>0 else .348
        spindle(k,y,z,[(.54-width,.093,None),(.54+width,.093,'tar')],8)
    spindle(k,-1.089,3.206,[(.447,.139,None),(.487,.139,'oak'),(.487,.106,'cut'),
                            (.593,.106,'reed'),(.593,.139,'cut'),(.633,.139,'oak')])
    k.box((.54,1.109,1.651),(.643,.369,.317),'stone')
    k.box((.54,1.106,1.806),(.659,.383,.068),'quarry')
    k.box((.54,1.308,1.644),(.237,.043,.299),'team')
    k.box((.54,1.333,1.667),(.109,.026,.097),'gold')
    k.beam((.54,.167,.873),(.54,-.984,3.252),.034,.034,'reed')
    k.beam((.54,-1.195,3.209),(.54,-1.195,2.033),.034,.034,'reed')
    spindle(k,-1.195,2.047,[(.481,.091,None),(.599,.091,'tar')],8)
    # Worn straps on a slightly unbalanced load, with light end grain.
    k.beam((-.137,-1.194,1.288),(1.211,-1.194,1.211),.201,.218,'oak',True)
    for s in (-1,1):
        x = .54+s*.429
        z = 1.249-s*.024
        k.box((x,-1.194,z),(.055,.223,.244),'tar')
        for dy in (-.096,.096):
            k.beam((.54,-1.195,2.042),(x,-1.194+dy,z+.106),.029,.029,'reed')
        k.box((.54+s*.674,-1.194,1.249-s*.039),(.021,.186,.203),'cut')


def joinery(k):
    # Two open bays under one long swept roof. The upper slope is short,
    # leaving daylight between the shop and the silhouette of the crane.
    def roof(u,v):
        x = -.594+(.837 if v<0 else .363)*v
        z = 1.976-abs(v)*(1.21-.21*abs(v))*(.648 if v<0 else .326)
        return x,.363+1.052*u,z+.079*u*u
    for i in range(4):
        a,b = i*.5-1.,i*.5-.5
        for s in (-1,1):
            rows = 4 if s<0 else 2
            for j in range(rows):
                u,v = j*s/rows,(j+1)*s/rows
                pts = [roof(a,u),roof(b,u),roof(b,v),roof(a,v)]
                k.panel(pts[::-s],'slate')
                k.panel([(x,y,z-.062) for x,y,z in pts[::s]],'tar')
                if j:
                    k.beam(pts[0],pts[1],.031,.033,'slate')
            k.beam(roof(a,s),roof(b,s),.083,.107,'cut')
        k.beam(roof(a,0),roof(b,0),.103,.089,'clay')
    for u in (-1,1):
        for s in (-1,1):
            for v in (0.,.5):
                k.beam(roof(u,v*s),roof(u,(v+.5)*s),.089,.111,'oak')
        k.beam(roof(u,0),(-.594,.363+1.052*u,1.347),.083,.086,'tar')
    for x,z in [(-1.298,1.342),(-.369,1.663)]:
        k.box((x,.349,z-.094),(.139,2.114,.158),'tar')
        for y in (-.566,.362,1.278):
            k.box((x,y,z*.5),(.122,.124,z-.088),'oak')
            k.box((x,y,.201),(.201,.206,.252),'quarry')
            k.box((x,y,.327),(.219,.218,.057),'fossil')
            k.beam((x,y,z-.468),(x,y+(.321 if y<1. else -.321),z-.089),.076,.079,'cut')
    for y in (-.594,.36,1.288):
        k.box((-.835,y,1.288),(1.07,.132,.131),'oak')
        k.beam((-1.29,y,1.242),(-.594,y,1.843),.072,.079,'cut')
        k.beam((-.594,y,1.843),(-.361,y,1.552),.077,.08,'oak')
        k.box((-.594,y,1.561),(.079,.087,.593),'oak')
    for side in (-1,1):
        k.beam((-1.306,.355,.641),(-1.306,.356+side*.739,1.243),.083,.079,'cut')
        k.box((-.838,.358+side*.91,.635),(.174,.134,.941),'oak')
    k.box((-.599,-.725,1.774),(.095,.14,.092),'tar')
    banner(k,-.638,-.742,1.779,.373,.654)


def stock(k):
    # A through-rack of rough spars, with both crooked ends visible from
    # outside and an unboarded gap between shelves to see the rear lane.
    for j in range(2):
        h = .182+j*.527
        for y in (-.529,1.27):
            k.box((-.831,y,h),(.987,.123,.123),'tar')
        for i in range(5-j):
            x = -.831+(i-2+j*.5)*.173
            a = -.67+.041*cos(9*i+j)
            b = 1.377+.051*sin(4*i+j)
            k.beam((x,a,h+.133),(x,b,h+.133),.157,.147,'oak' if i%2 else 'cut')
        for i in range(3-j):
            k.box((-.921+i*.166,.36,h+.276),(.159,1.941+.063*i,.135),'cut' if i%2 else 'oak')
    for x,y,r,phase in [(-.944,-.906,.481,.16),(-.403,-1.223,.509,.432)]:
        wheel(k,(x,y,.078+r),r,phase)
        for s in (-1,1):
            k.box((x+.218*s,y,.12),(.099,.204,.091),'tar')
    for y in (-1.249,-.827):
        k.box((.667,y,.124),(1.047,.136,.087),'oak')
    for i in range(3):
        k.box((.724+.034*i,-1.269+.198*i,.252),(1.241-.08*i,.181,.174),
              'cut' if i==1 else 'oak')
    for x in (.28,1.024):
        k.box((x,-1.069,.256),(.045,.604,.188),'tar')


def build(k):
    plan = [(-1.478,-1.113),(-1.16,-1.478),(1.204,-1.478),(1.478,-1.169),
            (1.478,1.253),(1.205,1.478),(-1.267,1.478),(-1.478,1.149)]
    k.extrude([(x,y,0.) for x,y in plan],(0,0,.079),'sill')
    joinery(k)
    stock(k)
    windlass(k)
    jib(k)
