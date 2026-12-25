"""Shared carpentry patterns on the river quarter, Z up, street to -Y."""
from math import pi,sin,cos
from ford_spur_wood import roof
import ford_guild
from ford_botany import card
from aegis_dyers_craft import arc_door, window


def undercroft(k,entry,tone):
    k.box((0,0,.529),(1.729,1.399,.899),tone)
    k.box((0,0,.134),(1.76,1.45,.268),"stone")
    for x in (-.828,.828):
        for y in (-.688,.688):
            k.box((x,y,.57),(.108,.107,.916),"tar")
            k.box((x,y,.247),(.143,.154,.194),"stone")
    k.box((0,0,.986),(1.844,1.519,.104),"oak")
    arc_door(k,entry,-.735,.076,.386,.768)
    for y,w,h in [(-.865,.64,.098),(-1.009,.727,.051)]:
        k.box((entry,y,h*.5),(w,.168,h),"stone")
    window(k,-.873,-.023,.577,.376,.374,"left")
    window(k,-.231,.706,.602,.317,.382,"back")
    for y in (-.389,.27):
        window(k,.871,y,.58,.253,.361,True)


def jetty(k,x,y,w,d,sill,eave,peak,wall,tiles,*,turn=False,frame="oak",wing=.141,bow=.096):
    """A jettied chamber, plaster cut to the actual curved rafter profile."""
    def p(a,b,z):
        return (x+b,y-a,z) if turn else (x+a,y+b,z)
    def box(a,b,z,u,v,h,key):
        k.box(p(a,b,z),(v,u,h) if turn else (u,v,h),key)
    half=w*.5
    end=d*.5
    span=half+wing
    run=end+.116
    def incline(t):
        f=abs(t)
        return peak-(peak-eave+.067)*(1.48*f-.48*f*f)
    def tile(u,v):
        return p(v*span,u*run,incline(v)+bow*abs(u)**2.27*(1.-.46*abs(v)))
    # Solid gable skin runs right into the soffit. No flat triangle can
    # break out through the gently scooped ends of the tiles.
    chain=[p(-half,end,sill),p(half,end,sill)]
    for a in (1.,.67,.35,0.,-.35,-.67,-1.):
        chain.append(p(half*a,end,incline(half*a/span)-.036))
    k.extrude(chain,(-d,0,0) if turn else (0,-d,0),wall)
    for h,dz,key in [(sill,.118,"tar"),(sill+.061,.043,"cut"),(eave-.036,.095,frame)]:
        box(0,0,h,w+.074,d+.077,dz,key)
    for b in (-end,end):
        for s in (-1.,1.):
            box((half-.028)*s,b,(sill+eave)*.5,.081,.07,eave-sill,frame)
        py=b+(.018 if b>0 else -.018)
        k.beam(p(0,py,eave-.021),p(0,py,peak-.046),.069,.055,"tar")
        for s in (-1.,1.):
            k.beam(p(half*s,py,eave-.054),p(0,py,eave+.596*(peak-eave)),.062,.057,frame)
            k.beam(p(.53*half*s,py,eave-.025),p(.53*half*s,py,eave+.317*(peak-eave)),.045,.051,frame)
    for s in (-1.,1.):
        box(half*s,.026,(sill+eave)*.5,.074,.066,eave-sill,frame)
        for b in (-end+.101,end-.111):
            k.beam(p(s*half*.947,b,sill-.012),
                   p(s*half*.947,b*.749,sill-.287),.066,.064,"oak")
    roof(k,tile,[-1.,-.674,-.22,.314,.727,1.],[-1.,-.754,-.375,0.,.375,.754,1.],.074,material=tiles)
    if isinstance(k,ford_guild.House):
        ford_guild.loft(k,tile,run,span,turn,w)
        # The plaster returns under the wall plate. A splayed oak fillet
        # bridges the render and the overhang without stealing window space.
        for s in (-1,1):
            for side in (-1,1):
                k.panel([p(a*s,(end+lip)*side,h) for a,lip,h in [
                    (half-.099,-.004,eave-.136),(half-.066,.029,eave-.083),
                    (half-.066,.029,sill+.061),(half-.099,-.004,sill+.082)]][::s*side],
                    'oak')
            lip=[p(s*a,b,h) for a,b,h in [
                (half-.004,-end,eave-.149),(half-.004,end,eave-.149),
                (half+.033,end,eave-.077),(half+.033,-end,eave-.077)]]
            k.panel(lip[::s],'tar')
    for v in (-1.,1.):
        for u in (-.853,-.277,.318,.836):
            k.beam(p(v*half*.954,u*run,eave-.162),p(v*.99*span,u*run,tile(u,v)[2]-.051),.052,.061,"oak")


def pots(k,x,y,z,width,flower,side=False):
    k.box((x,y,z),(.118,width,.089) if side else (width,.118,.089),"oak")
    for i in range(5):
        t=(i-2)*width*.179
        a,b=(x+.04,y+t) if side else (x+t,y-.055)
        card(k,(a,b,z-.131+.027*sin(i*3.63)),.243,.273,.76 if side else .18,
             flower if i%2 else 4,.022,.87+.099*cos(i))
        if i%2==1:
            card(k,(a+.015,b-.017,z-.025),.22,.267,-.54,flower,.025)


def chimney(k,x,y,mouth,width=.206,terra=True):
    k.box((x,y,mouth-.669),(width,.181,.969),"stone")
    k.box((x,y,mouth-.218),(width+.043,.222,.078),"chalk")
    k.box((x,y,mouth-.157),(width-.036,.149,.073),"tar")
    for i in (-1,1):
        u=x+i*(width*.38)
        k.box((u,y,mouth-.12),(.045,.148,.111),"chalk")
    k.box((x,y,mouth-.055),(width+.062,.23,.073),"oxblood" if terra else "stone")
    k.box((x,y,mouth-.011),(width-.023,.129,.022),"shade")


def sign(k,x,h,key,mark):
    """Hand-hung lozenge or arched stave sign, bright border and guild mark."""
    k.beam((x,-.708,h+.22),(x,-1.148,h+.225),.045,.055,"oak")
    k.beam((x,-.73,h-.086),(x,-1.058,h+.219),.034,.034,"tar")
    for dx in (-.113,.113):
        k.box((x+dx,-1.121,h+.167),(.014,.024,.118),"gold")
    def panel(r,y,mat):
        k.extrude([(x+r*cos(2*pi*i/8+pi/8),y,h+r*sin(2*pi*i/8+pi/8))
                   for i in range(8)],(0,-.026,0),mat)
    panel(.189,-1.091,"gold")
    panel(.161,-1.112,key)
    if mark=="inn":
        curve=[(x+.087*cos(a),-1.157,h+.101*sin(a)) for a in
               [pi*.756+i*pi*1.49/6 for i in range(7)]]
        for a,b in zip(curve,curve[1:]):
            k.beam(a,b,.027,.027,"gold")
    else:
        pts=[(x-.097,-1.152,h),(x,-1.152,h-.053),(x+.097,-1.152,h),(x,-1.152,h+.053)]
        k.extrude(pts,(0,-.018,0),"straw" if mark=="baker" else "linen")


def canopy(k,x,w,y0,y1,z,fall,keys):
    trade=getattr(k,'trade',None)
    if trade=='malt':
        keys=['oxblood','linen','oxblood','linen','oxblood']
    if trade in ('malt','flax','baker'):
        ford_guild.valance(k,x,w,y1,z-fall,keys)
    for j in range(len(keys)):
        a=x+w*(j/len(keys)-.5)
        b=a+w/len(keys)
        def pt(x,t):
            return (x,y0+t*(y1-y0),z-fall*(1.45*t-.45*t*t))
        for u,v in ((0.,.41),(.41,1.)):
            quad=[pt(a,v),pt(b,v),pt(b,u),pt(a,u)]
            k.panel(quad,keys[j])
            k.panel([(i,m,n-.022) for i,m,n in quad[::-1]],"tar")
    k.box((x,y1,z-fall-.029),(w+.017,.042,.056),"oak")
    for s in (-1,1):
        a=x+s*(w*.5-.053)
        k.beam((a,y0,z-fall-.287),(a,y1+.07,z-fall-.039),.053,.059,"oak")
