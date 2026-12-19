"""Personal kit identifies a levy rather than a trade caravan.

A low rack, a few upright shafts and one broad shield read as a single mark
from above. The drum and the field desk can be inspected from the open flap.
"""
from math import cos, sin, tau

from bastion_standards import badge
from camp_standards import spans
from siege_fittings import turn


def shield(k,style,x,y,z,r,yaw,dye='team'):
    start=len(k.verts)
    if style=='west_europe':
        shape=[(0.,1.05),(-.96,.84),(-.826,-.242),(0.,-1.24),(.826,-.242),(.96,.84)]
    elif style in ('east_asia','ironforge_guild'):
        shape=[(-.41,1.19),(-.836,.881),(-.823,-.864),(-.551,-1.14),
               (.551,-1.14),(.823,-.864),(.836,.881),(.41,1.19)]
    else:
        vertical=1.216 if style=='byzantine_med' else 1.
        shape=[(cos(i*tau/14),vertical*sin(i*tau/14)) for i in range(14)]
    rim='iron' if style in ('ironforge_guild','nordic_viking') else 'gold'

    def contour(d,t):
        return [(a*r*d,-t,z+b*r*d) for a,b in shape]
    low=contour(.981,-.024)
    k.panel(low[::-1],'oak')
    for d,t,mat in [(1.,.012,'tar'),(.88,.019,rim),(.72,.031,dye)]:
        high=contour(d,t)
        k.join(low,high,mat)
        low=high
    k.panel(low,dye)
    if style=='nordic_viking':
        for j in (1,3,5,8,10,12):
            u,v=shape[j]
            k.box((u*r*.776,-.031,z+v*r*.776),(.021,.013,.021),'gold')
        for radius,depth,m in [(.323,.03,'iron'),(.178,.037,'gold')]:
            k.extrude(contour(radius,depth), (0.,-.026,0.),m)
    else:
        def crest(pts):
            k.panel([(a*r*.542,-.037,z+b*r*.542) for a,b in pts],'linen')
        badge(style,crest)
    turn(k,start,x,y,yaw)


def lance(k,a,b,mat='cut',tip='iron',blade=.181,tie='madder'):
    """Broad ridge down the centre of the blade. The point follows the shaft."""
    x,y,z=b
    dx,dy=(x-a[0])/(z-a[2]),(y-a[1])/(z-a[2])
    def at(u,v,h):
        return (x+u+dx*h,y+v+dy*h,z+h)
    k.beam(a,b,.028,.027,mat)
    for t,w,m in [(-.105,.037,tie),(-.048,.043,'gold')]:
        k.beam(at(0.,0.,t),at(0.,0.,t+.049),w,w,m)
    shoulder=[at(.245*blade*cos(i*tau/4),.119*blade*sin(i*tau/4),blade*.263)
              for i in range(4)]
    p,q=at(0.,0.,-.018),at(0.,0.,blade)
    for j,a in enumerate(shoulder):
        k.panel([a,shoulder[j-1],p],tip)
        k.panel([shoulder[j-1],a,q],tip if j!=3 else 'quarry')


def arms(k,style,x,y,yaw=-.16,*,height=.894,count=3,r=.166):
    start=len(k.verts)
    for s in (-1,1):
        for t in (-1,1):
            k.beam((s*.164,t*.108,.014),(s*.161,t*-.022,.486),.043,.046,'tar')
    k.box((0.,.041,.088),(.411,.166,.093),'oak')
    k.box((0.,-.044,.456),(.445,.068,.061),'cut')
    stone=style=='meso_sun'
    for i in range(count):
        f=i-(count-1.)*.5
        head=(f*.119,.038,height+.054*sin(2.3*i))
        lance(k,(f*.069,.048,.099),head,'reed' if stone else 'cut',
              'shade' if stone else 'iron',.152+.014*(i%2),
              'turquoise' if stone else 'madder')
    k.box((0.,-.069,.338),(.061,.138,.273),'oak')
    shield(k,style,-.016,-.142,.302,r,.012)
    turn(k,start,x,y,yaw)


def rug(k,x,y,w,d,mat='wine',edge='honey',z=.049):
    for a,b in spans((-.5,-.427,.427,.5)):
        for c,e in spans((-.5,-.438,.438,.5)):
            k.sheet([(x+w*u,y+d*v,z+.004*sin(u*5.3+v*13.)) for u,v in
                     [(a,c),(b,c),(b,e),(a,e)]],mat if a==-.427 and c==-.438 else edge)


def roll(k,x,y,z,w,r,fabric='linen',yaw=0.):
    """Bound blanket or bandage bolts. One exposed spiral face at each end."""
    start=len(k.verts)
    def rim(u,t):
        return [(w*u,r*t*cos(i*tau/10),r*t*sin(i*tau/10)) for i in range(10)]
    k.extrude(rim(-.50,1), (w,0.,0.),fabric)
    for s in (-1,1):
        k.panel(rim(s*.506,.636)[::s],'cut')
        k.panel(rim(s*.519,.389)[::s],fabric)
        k.join(rim(s*.286-.049,1.032),rim(s*.286+.049,1.032),'tar')
    turn(k,start,x,y,yaw)
    for i in range(start,len(k.verts)):
        u,v,h=k.verts[i]
        k.verts[i]=u,v,z+r+h


def chest(k,x,y,z=.045,*,medical=False,yaw=.109):
    """Sewn rest kit and two glazed jars, or a sealed ration chest."""
    start=len(k.verts)
    k.box((0.,0.,z+.121),(.392,.243,.243),'oak')
    for s in (-1,1):
        k.box((s*.158,0.,z+.127),(.049,.253,.254),'cut')
        k.box((0.,-.124,z+.127+s*.096),(.366,.021,.033),'cut')
    k.box((0.,0.,z+.259),(.401,.258,.038),'tar')
    for s in (-1,1):
        k.box((s*.127,-.006,z+.275),(.037,.269,.034),'iron')
    k.box((0.,-.141,z+.204),(.063,.037,.084),'gold')
    if medical:
        roll(k,-.076,-.018,z+.279,.19,.082)
        k.pot(.104,-.038,z+.276,.058,.121,'porcelain')
        k.pot(.096,.065,z+.278,.043,.151,'turquoise')
    else:
        roll(k,0.,-.024,z+.283,.393,.108,'felt')
    turn(k,start,x,y,yaw)


def desk(k,x,y,yaw=.08):
    """A folding trestle. Weighted scroll, ink and a few troop counters."""
    start=len(k.verts)
    for s in (-1,1):
        for t in (-1,1):
            k.beam((s*.252+t*.019,t*.163,.018),(s*.252+t*.019,-t*.104,.354),.037,.037,'cut')
        k.box((s*.256,0.,.365),(.046,.324,.049),'tar')
    k.box((0.,0.,.399),(.734,.389,.049),'oak')
    k.box((-.031,-.021,.432),(.463,.269,.018),'linen')
    for s in (-1,1):
        k.beam((-.031+s*.221,-.183,.45),(-.031+s*.221,.136,.45),.043,.04,'felt',True)
        for j in range(3):
            k.drum((-.087+.074*j,.038*s+.017*j,.439),.025,.018,.031,5,'madder' if s<0 else 'bluecloth')
    k.pot(.279,.019,.423,.046,.069,'iron')
    turn(k,start,x,y,yaw)


def drum(k,x,y,yaw=-.26):
    """A rope-tensioned war drum held between forked trestles."""
    start=len(k.verts)
    for s in (-1,1):
        for t in (-1,1):
            k.beam((s*.188,t*.111,.024),(-s*.083,t*.091,.309),.046,.046,'tar')
        k.box((s*.112,0.,.236),(.085,.313,.082),'cut')
    def face(a,r,h):
        return (.191*r*cos(a),h,.42+.191*r*sin(a))
    def rim(r,h):
        return [face(i*tau/14,r,h) for i in range(14)]
    prev=rim(.883,.167)
    k.panel(prev[::-1],'linen')
    for r,h,tone in [(.946,.149,'gold'),(.946,.121,'oxblood'),(1.03,0.,'madder'),
                     (.946,-.121,'madder'),(.966,-.144,'oxblood'),
                     (.953,-.163,'gold'),(.846,-.17,'honey')]:
        layer=rim(r,h)
        k.join(prev,layer,tone)
        prev=layer
    k.panel(prev,'linen')
    for j in range(10):
        a=tau*j/10
        u=face(a,.924,-.164)
        k.box(u,(.023,.026,.022),'iron')
        for s in (-1,1):
            k.beam(face(a,1.01,-.128),face(a+s*.302,1.014,.128),.013+.001*s,.013,'reed')
    for j in (-1,1):
        p=(.112*j,-.099,.645)
        k.beam((.084*j,.226,.541),p,.023,.024,'oak')
        k.box(p,(.046,.046,.043),'honey')
    turn(k,start,x,y,yaw)


def kettle(k,x,y):
    """A dark field cauldron under three lashed poles."""
    tip=(x,y,.593)
    for j in range(3):
        a=tau*j/3+.63
        k.beam((x+.223*cos(a),y+.222*sin(a),.026),tip,.033,.034,'tar')
    k.drum((x,y,.128),.082,.131,.079,10,'iron')
    k.drum((x,y,.206),.131,.113,.091,10,'iron')
    k.drum((x,y,.295),.128,.126,.025,10,'tar')
    k.drum((x,y,.319),.102,.106,.009,10,'shade')
    for s in (-1,1):
        k.beam((x+s*.118,y,.287),(x,y,.448),.016+.001*s,.016,'iron')
    k.beam((x,y,.441),tip,.014,.015,'iron')
    for j in range(9):
        a=tau*j/9
        k.drum((x+.139*cos(a),y+.14*sin(a),.027),.051,.04,.053+.017*sin(j*2.2),6,'sill')
