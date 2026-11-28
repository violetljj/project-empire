"""Xuanyao beacon carpentry and southern madrasa tilework, built from their M18 elevations."""

from math import cos, pi, sin, sqrt, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun


PAINT = {
    'lacquer': ('a24634', 'wood'), 'walnut': ('613d30', 'wood'),
    'ocherwood': ('b07945', 'wood'), 'celadon': ('537b73', 'glazed_tile'),
    'nephrite': ('344d4a', 'glazed_tile'), 'ashjade': ('68847c', 'glazed_tile'),
    'lapis': ('235489', 'glazed_tile'), 'cobalt': ('273e68', 'glazed_tile'),
    'turquoise': ('309da4', 'glazed_tile'), 'azure': ('58b3ac', 'glazed_tile'),
    'pearl': ('efd9a8', 'glazed_tile'), 'honeygold': ('edc16b', 'gilt_bronze'),
    'chalkwall': ('dcc2a0', 'plaster'), 'greenstone': ('928d81', 'granite'),
    'paleash': ('c9b79d', 'stone'), 'hewn': ('d9c4a6', 'masonry'),
}


def _point(r, a, z, x=0, y=0):
    return (x + r*cos(a), y + r*sin(a), z)


def _skin(g, points, faces, tag, outward):
    """Exposed surface of an inset or backed relief, with outward winding."""
    start=len(g.verts)
    vertices=[Vector(p) for p in points]
    g.verts.extend(vertices)
    for ids in faces:
        a,b,c=(vertices[i] for i in ids[:3])
        if (b-a).cross(c-a).dot(Vector(outward))<0: ids=ids[::-1]
        g.faces.append(tuple(start+i for i in ids))
        g.materials.append(tag)


def _banner(g, x, z, width, height, depth=0):
    """Faceted silk anchored at the lintel, with a swallow-tail point and gilt edging."""
    cloth = [(x-width/2,z), (x+width/2,z), (x+width*.46,z-height*.79),
             (x,z-height), (x-width*.47,z-height*.79)]
    g.front(cloth, depth-.009, .018, 'honeygold')
    inner = [(x+(a-x)*.89,z-.013+(b-z)*.89) for a,b in cloth]
    g.front(inner,depth-.021,.016,'team')
    g.stick((x-width*.63,depth-.020,z+.008),(x+width*.63,depth-.020,z+.008),
            .027,'honeygold',n=8)


def _oct_roof(g, z, outer, inner, rise, cols):
    """Lapped glazed pan tiles, turned cover tiles, cambered hips and hanging corner bells."""
    def surface(side,t,v,height=0):
        # Straight octagonal edges gain height only near their corners and tip.
        r=inner+(outer-inner)*t
        a=side*tau/8-pi/2
        u=(v*2-1)*sin(pi/8)
        k=cos(pi/8)
        h=z+rise*(1-t)**1.52+.105*(abs(2*v-1)**3)*t**2.6
        return (r*(k*cos(a)-u*sin(a)),r*(k*sin(a)+u*cos(a)),h+height)

    for side in range(8):
        for row in range(4):
            t0,t1=row/4,(row+1)/4
            for col in range(cols):
                v0,v1=col/cols,(col+1)/cols
                verts=[]
                for t,bump in ((t0,.008),(t1,.017)):
                    for f,arc in ((0,.018),(.16,.006),(.50,0),(.84,.006),(1,.018)):
                        verts.append(surface(side,t,v0+(v1-v0)*f,bump+arc))
                verts.extend([surface(side,t1,v,-.004) for v in (v0,(v0+v1)/2,v1)])
                color=('nephrite','celadon','nephrite','ashjade','nephrite')[(row*7+col*3+side)%5]
                _skin(g,verts,[(0,1,6,5),(1,2,7,6),(2,3,8,7),(3,4,9,8),
                               (5,6,7,11,10),(7,8,9,12,11)],color,(0,0,1))
        for k in range(6):
            g.stick(surface(side,k/6,0,.027),surface(side,(k+1)/6,0,.036),
                    .048,'ashjade',.044,n=8)
        for k in range(4):
            g.stick(surface(side,1,k/4,-.017),surface(side,1,(k+1)/4,-.017),.034,'lacquer',n=6)
        x,y,h=surface(side,1,0,.03)
        a=side*tau/8-pi/2-pi/8
        g.stick((x,y,h),(x+.043*cos(a),y+.043*sin(a),h+.046),.044,'ashjade',.021,n=8)
        g.stick((x,y,h-.015),(x,y,h-.09),.009,'honeygold',n=5)
        spun(g,x,y,[(h-.134,.032),(h-.127,.038),(h-.109,.025),(h-.081,.018),(h-.075,.008)],
             8,['honeygold']*4)
        for col in range(cols):
            x,y,h=surface(side,1,(col+.5)/cols)
            g.stick((x,y,h+.014),(x+.014*cos(side*tau/8-pi/2),y+.014*sin(side*tau/8-pi/2),h+.014),
                    .025,'honeygold',n=6)
        for k in range(4):
            for j in range(4):
                p,q=k/4,(k+1)/4
                a,b=j/4,(j+1)/4
                pts=[surface(side,t,v,-.038) for t,v in ((p,a),(p,b),(q,b),(q,a))]
                _skin(g,pts,[(0,1,2,3)],'walnut',(0,0,-1))
    # The attic carries each successive storey; its faces sit behind the visible rafters.
    spun(g,0,0,[(z-.091,outer*.695),(z+.014,outer*.699),(z+rise-.01,inner*.982)],
         8,['lacquer','walnut'],pi/8)


def _beacon_storey(g, base, r, height, top_open=False, balcony=False):
    a0=pi/8
    top=base+height
    half=r*sin(a0)
    face=r*cos(a0)
    if not top_open:
        spun(g,0,0,[(base,r),(top,r)],8,['chalkwall'],a0)
    spun(g,0,0,[(base-.025,r*1.04),(base+.017,r*1.045),(base+.045,r)],
         8,['walnut','lacquer'],a0)
    for i in range(8):
        a=-pi/2+i*pi/4
        x,y,_=_point(r,a-pi/8,base)
        spun(g,x,y,[(base,.047),(base+.036,.049),(base+.059,.037),(top-.058,.034),
                    (top-.033,.053),(top,.059)],12,['paleash','greenstone','lacquer','lacquer','ocherwood'])
        part=Joinery()
        if not top_open:
            h,w=height*.57,half*1.26
            sill=height*.18
            if i==0 and not balcony:
                h,w,sill=height*.83,half*1.52,.009
            part.box(0,0,sill,w+.038,.040,h+.035,'walnut')
            part.box(0,-.024,sill+.014,w,.025,h,'lacquer' if sill<.02 else 'walnut')
            for j in range(1,7):
                u=-w/2+j*w/7
                part.box(u,-.049,sill+h*.21,.009,.012,h*.78,'ocherwood')
            for j in range(5):
                part.box(0,-.054,sill+h*(.21+.17*j),w,.012,.010,'ocherwood')
        if balcony or top_open:
            d=-.070 if balcony else -.014
            w=half*2+(0.043 if balcony else 0)
            part.box(0,d,.022,w,.061,.037,'walnut')
            for k in range(5):
                part.box(w*(k/4-.50),d,.043,.025,.031,.169,'lacquer')
            for h in (.125,.211):
                part.box(0,d,h,w+.010,.036,.027,'lacquer')
            if balcony:
                _banner(part,0,.228,half*.86,.235,d-.027)
        # Short projecting bracket arms are interleaved with longer transverse blocks.
        for k in (-1,0,1):
            u=k*half*.78
            for j in range(3):
                part.box(u,-.014-j*.018,height-.131+j*.035,.059+j*.034,
                         .085+j*.040,.031,('lacquer','lapis','ocherwood')[j])
            part.box(u,-.088,height-.024,.137,.043,.028,'celadon')
        for dz,tag in ((-.027,'lapis'),(.007,'lacquer'),(.035,'honeygold')):
            part.box(0,-.035,height+dz,half*2+.027,.077,.021,tag)
        place(g,part,face*cos(a),face*sin(a),base,a+pi/2)


def pagoda_beacon(g):
    angle=pi/8
    spun(g,0,0,[(0,.838),(.089,.838),(.098,.810),(.160,.810),(.174,.836),(.184,.824)],
         8,['greenstone','paleash','greenstone','paleash','greenstone'],angle)
    # Two dressed courses have independently cut octagonal corner joints.
    for i in range(8):
        a=-pi/2+i*pi/4
        blocks=Joinery()
        for j in range(2):
            for k in range(4):
                blocks.box((k-1.5)*.154,0,.007+j*.078,.152,.035,.073,
                                 'paleash' if (i+k+j)%3==0 else 'greenstone')
        place(g,blocks,.827*cos(angle)*cos(a),.827*cos(angle)*sin(a),0,a+pi/2)
    for i in range(4):
        clipped(g,0,-.886+.051*i,0,.39,.093,.046*(i+1),'paleash',.012)
    _beacon_storey(g,.182,.674,.680)
    _oct_roof(g,.931,.983,.554,.249,8)
    _beacon_storey(g,1.165,.540,.538,balcony=True)
    _oct_roof(g,1.747,.798,.367,.277,7)
    _beacon_storey(g,2.010,.365,.505,top_open=True)
    _oct_roof(g,2.555,.633,.055,.376,6)
    spun(g,0,0,[(2.017,.117),(2.062,.087),(2.122,.084),(2.166,.145),(2.193,.151)],
         24,['honeygold','walnut','honeygold','brass'])
    for i in range(7):
        a=i*tau/7
        x,y,_=_point(.049,a,0)
        g.rings([[_point(r,k*tau/7,z,x+dx,y+dy) for k in range(7)] for r,z,dx,dy in
                 ((.041,2.184,0,0),(.035,2.248,.006,0),(.004,2.318+.039*cos(a),.017,.012))], 'firegold')
    profile=[(2.916,.067),(2.948,.088),(2.972,.072),(2.991,.031)]
    for i in range(3):
        z=2.996+i*.048
        profile.extend([(z,.061-i*.009),(z+.013,.063-i*.009),(z+.024,.023)])
    profile.extend([(3.139,.022),(3.159,.036),(3.181,.033),(3.201,.008)])
    spun(g,0,0,profile,20,['honeygold']*(len(profile)-1))


def _arch(rise, u):
    return rise*sqrt(max(0,1.8**2-(abs(u)+.8)**2))/sqrt(2.6)


def _arched_light(g,x,y,z,w,h,grand=False):
    """Inset pointed door with fired arch tiles, geometric walnut grille and gilt keys."""
    r=w*.5
    spring=h*.56
    rise=h-spring
    def coord(p,band):
        return (x+(r+band)*p,z+spring+_arch(rise+band,p))
    bands=([(.009,'ocherwood'),(.018,'pearl'),(.031,'turquoise'),(.042,'honeygold')] if not grand else
           [(.022,'ocherwood'),(.038,'pearl'),(.065,'turquoise'),(.087,'lapis'),(.103,'honeygold')])
    n=16 if grand else 10
    contour=[coord(-1+2*i/n,0) for i in range(n+1)]
    g.front([(x-r,z),(x+r,z)]+list(reversed(contour)),y,.032,'walnut')
    last=0
    for j,(band,tag) in enumerate(bands):
        front=y-.008-j*.006
        for sign in (-1,1):
            g.box(x+sign*(r+(band+last)/2),front+.012,z,band-last,.026,spring,tag)
        for k in range(n):
            p,q=-1+2*k/n,-1+2*(k+1)/n
            corners=[(u,front,h) for u,h in (coord(p,last),coord(q,last),coord(q,band),coord(p,band))]
            _skin(g,corners,[(0,1,2,3)],'azure' if tag=='turquoise' and k%3==1 else tag,(0,-1,0))
        last=band
    bars=11 if grand else 7
    # Diamond grilles are clipped to the curvature of the pointed reveal.
    for i in range(bars):
        p=-1+(i+.5)*2/bars
        cap=spring+_arch(rise,p)-.012
        for k in range(6):
            high=(k+1)*h/7
            if high>cap: break
            for sign in (-1,1):
                u=x+r*p
                v=u+sign*w/(2*bars)
                width=.005 if grand else .0035
                pts=[(u-width,y-.014,z+high-h/8),(u+width,y-.014,z+high-h/8),
                     (v+width,y-.014,z+high-h/16),(v-width,y-.014,z+high-h/16)]
                _skin(g,pts,[(0,1,2,3)],'ocherwood',(0,-1,0))
    if grand:
        g.box(x,y-.025,z,.028,.032,h*.90,'ocherwood')


def _lozenge(g,x,y,z,w,h,tag):
    _skin(g,[(x-w/2,y,z),(x,y,z-h/2),(x+w/2,y,z),(x,y,z+h/2)],[(0,1,2,3)],tag,(0,-1,0))


def _frieze(g,y,z,span,n,height):
    g.box(0,y,z-height*.56,span,.050,height*1.12,'lapis')
    for sign in (-1,1):
        g.box(0,y-.021,z+sign*height*.48,span,.025,.013,'honeygold')
    for i in range(n):
        x=(i+.5-n*.5)*span/n
        _lozenge(g,x,y-.037,z,span/n*.88,height*.80,'pearl')
        _lozenge(g,x,y-.042,z,span/n*.56,height*.55,'turquoise')
        _lozenge(g,x,y-.050,z,span/n*.19,height*.26,'honeygold')


def _melon_dome(g,x,y,z,r,h,mini=False):
    """Fired turquoise melon ribs carry two continuous bands of cut polychrome mosaic."""
    n,rows=(32,12) if mini else (120,32)
    def turn(u,a,lift=0):
        rr=r*(cos(u*pi/2)**.76)*(1+.081*sin(pi*u))
        rr*=1+.017*cos(a*(8 if mini else 20))*sin(pi*u)**.7
        return _point(rr+lift,a,z+h*u,x,y)
    loops=[[turn(j/rows*.997,i*tau/n) for i in range(n)] for j in range(rows+1)]
    tags=['cobalt']
    for j in range(rows):
        for i in range(n):
            if not mini and (j in range(2,6) or j in range(21,24)):
                k=j-2 if j<6 else j-21
                d=abs((i+.5)%6-3)
                tag='pearl' if abs(d-abs(k-1.4)*1.5)<.85 else 'honeygold' if d<1 else 'lapis'
            else:
                tag=('turquoise','turquoise','azure','turquoise','azure')[(i//4+j//3)%5]
            tags.append(tag)
    g.rings(loops,tags+['honeygold'])
    ribs=8 if mini else 20
    for i in range(ribs):
        a=i*tau/ribs
        for j in range(5 if mini else 14):
            m=5 if mini else 14
            p,q=j/m*.985,(j+1)/m*.985
            pts=[turn(t,a+d,.003) for t,d in ((p,-.013),(p,.013),(q,.013),(q,-.013))]
            _skin(g,pts,[(0,1,2,3)],'cobalt',(cos(a),sin(a),1))
    if not mini:
        for j in (2,6,21,24):
            for i in range(80):
                a,b=i*tau/80,(i+1)*tau/80
                pts=[turn(j/rows+t,k,.006) for t,k in ((-.006,a),(-.006,b),(.006,b),(.006,a))]
                _skin(g,pts,[(0,1,2,3)],'honeygold',(cos(a),sin(a),1))


def madrasa_dome(g):
    clipped(g,0,0,0,2.55,2.39,.123,'paleash')
    clipped(g,0,0,.113,2.48,2.34,1.277,'hewn')
    clipped(g,0,0,1.378,2.52,2.38,.060,'paleash',.025)
    for i in range(4):
        clipped(g,0,-1.363+.077*i,0,1.05,.135,.043*(i+1),'paleash',.016)
    for i in range(4):
        a=i*pi/2
        span,face=(2.442,1.171) if i%2==0 else (2.31,1.241)
        f=Joinery()
        # Alternating smooth-cut limestone blocks frame the glazed reveals.
        for row in range(7):
            count=9+row%2
            for k in range(count):
                width=span/count
                f.box((k+.5)*width-span/2,0,.137+row*.174,width-.005,.020,.170,
                      'paleash' if (row+2*k+i)%7==0 else 'hewn')
        for height in (.175,1.342):
            _frieze(f,-.012,height,span,15,.101)
        for k in ((-.79,.79) if i==0 else (-.68,0,.68)):
            for h in (.277,.808):
                _arched_light(f,k,-.033,h,.218,.409)
        if i==0:
            # The massive rectangular pishtaq projects past a physically recessed iwan.
            for sign in (-1,1):
                f.box(sign*.486,-.068,.151,.112,.166,1.37,'lapis')
                f.box(sign*.513,-.159,.164,.021,.031,1.32,'honeygold')
                for k in range(10):
                    _lozenge(f,sign*.471,-.157,.250+.119*k,.050,.096,'turquoise')
            f.box(0,-.084,1.316,.965,.175,.211,'cobalt')
            _frieze(f,-.187,1.445,1.087,11,.133)
            _arched_light(f,0,-.056,.164,.73,1.090,True)
        else:
            for sign in (-1,1): _banner(f,sign*.345,1.065,.140,.409,-.039)
        place(g,f,face*sin(a),-face*cos(a),0,a)
    # Open roof lanterns on slender shafts surround the central prayer dome.
    for x in (-1.174,1.174):
        for y in (-1.094,1.094):
            spun(g,x,y,[(.117,.103),(1.32,.084),(1.375,.110),(1.418,.101),(1.490,.091)],
                 12,['paleash','lapis','pearl','cobalt'])
            for n in range(8):
                a=n*tau/8
                g.pillar(x+.076*cos(a),y+.076*sin(a),1.488,.016,.014,.129,'paleash',8)
            spun(g,x,y,[(1.610,.099),(1.626,.111),(1.642,.100)],16,['pearl','lapis'])
            _melon_dome(g,x,y,1.638,.102,.125,True)
            g.pillar(x,y,1.757,.020,.003,.053,'honeygold',10)
    drum=.805
    spun(g,0,0,[(1.424,drum),(1.455,drum+.026),(1.485,drum),(1.713,drum),(1.746,drum+.035)],
         12,['lapis','pearl','lapis','honeygold'],pi/12)
    for i in range(12):
        a=i*tau/12
        f=Joinery()
        _arched_light(f,0,-.012,.0,.208,.199)
        place(g,f,drum*cos(pi/12)*sin(a),-drum*cos(pi/12)*cos(a),1.476,a)
    _melon_dome(g,0,0,1.743,.875,.923)
    spun(g,0,0,[(2.650,.047),(2.666,.062),(2.695,.031),(2.748,.016),(2.764,.031),(2.791,.012)],
         16,['honeygold']*5)
    # The crescent is a filled ribbon of tapered gold, not a flat disk.
    for i in range(18):
        a,b=(.09+i/18*.82)*tau,(.09+(i+1)/18*.82)*tau
        def moon(t,k):
            return (.075*cos(t),2.874-.075*sin(t)) if k==0 else (.061*cos(t)+.002,2.889-.064*sin(t))
        g.front([moon(a,0),moon(b,0),moon(b,1),moon(a,1)],-.008,.019,'honeygold')
