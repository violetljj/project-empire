"""Banded Roman brickwork, clay pan-and-cover roofs and timber galleries of the Bosporus."""

from math import ceil, cos, pi, sin, sqrt

from building_craft import Joinery
from common_utils import add_socket
from royal_masonry import clipped, place, spun


PAINT = {
    'lime': ('cdb690', 'stone'), 'cream': ('e7cf9e', 'stone'),
    'footing': ('988777', 'granite'), 'paving': ('c1a37d', 'stone'),
    'brick': ('a95c42', 'masonry'), 'umberbrick': ('96503d', 'masonry'),
    'rosebrick': ('bf7555', 'masonry'), 'mortarbed': ('ab896f', 'plaster'),
    'tilebed': ('964f31', 'shingle'), 'apricot': ('db8755', 'glazed_tile'),
    'clay': ('c26b43', 'glazed_tile'), 'fired': ('a95737', 'glazed_tile'),
    'oakbeam': ('735033', 'wood'), 'joinery': ('987347', 'wood'),
    'inset': ('45362d', 'wood'), 'pewter': ('625d4f', 'cast_iron'),
    'ochre': ('d2aa62', 'cloth'), 'team': ('ffffff', 'team'),
}
BRICK = ('brick', 'rosebrick', 'brick', 'umberbrick', 'brick')
TILES = ('clay', 'apricot', 'clay', 'fired', 'clay', 'apricot', 'clay')


def paving(g, w, d, z, pitch, center_y=0):
    clipped(g, 0, center_y, 0, w, d, z, 'footing', .08)
    nx, ny = round(w/pitch), round(d/pitch)
    for j in range(ny):
        for i in range(nx):
            if i in (0, nx-1) and j in (0, ny-1):
                continue
            x = w*((i+.5)/nx-.5)
            y = center_y+d*((j+.5)/ny-.5)
            hw,hd=(w/nx-.005)/2,(d/ny-.006)/2
            slab=[(x+sx*(hw-k),y+sy*(hd-k),z+h) for k,h in ((0,0),(.006,.006))
                  for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
            faces=[(4,5,6,7)]+[(k,(k+1)%4,(k+1)%4+4,k+4) for k in range(4)]
            g.solid(slab,faces,('paving','lime','paving')[(i*7+j*4)%3])


def course(g, length, z, h, row, pitch):
    count = ceil(length/pitch)
    joints = [-length/2]
    joints += [-length/2+(i+.5*(row%2))*length/count for i in range(count)
               if 0 < i+.5*(row%2) < count]
    joints.append(length/2)
    for i, (a,b) in enumerate(zip(joints, joints[1:])):
        light = row%5 in (0, 1)
        tag = ('lime','cream','lime')[(row+i)%3] if light else BRICK[(row+i*3)%5]
        # A single projecting chamfered face gives each thin plinth its joint.
        xl, xr, bot, top = a+.002, b-.002, z+.001, z+h-.001
        bevel = min(.006, (top-bot)/8)
        depth=.016 if light else .012
        pts=[(px,py,pz) for py,k in ((.001,0),(-depth,bevel)) for px,pz in
             [(xl+k,bot+k),(xr-k,bot+k),(xr-k,top-k),(xl+k,top-k)]]
        faces=[(4,5,6,7)]+[(k,(k+1)%4,(k+1)%4+4,k+4) for k in range(4)]
        g.solid(pts,faces,tag)


def walls(g, x, y, w, d, z, height, pitch, rows):
    g.box(x, y, z, w, d, height, 'mortarbed')
    for dx, dy, length, angle in [(0,-d/2,w,0),(w/2,0,d,pi/2),
                                  (0,d/2,w,pi),(-w/2,0,d,-pi/2)]:
        skin = Joinery()
        for i in range(rows):
            course(skin, length, i*height/rows, height/rows, i, pitch)
        place(g, skin, x+dx, y+dy, z, angle)


def roof_plane(g, x, y, z, dx, dy, run, drop, width, rows, cols):
    """A dark tegula pan under hand-laid tapered, collared convex imbrex caps."""
    def at(t, u, v):
        return (x+dx*t-dy*u, y+dy*t+dx*u, z-drop*t/run+v)

    g.rings([[at(t,u,v) for t,u in [(0,-width/2),(run,-width/2),(run,width/2),(0,width/2)]]
             for v in (-.034, 0)], 'tilebed')
    spacing = width/cols
    radius = spacing*.30
    section = [(cos(pi*i/5), sin(pi*i/5)) for i in range(6)]
    for c in range(cols):
        axis = -width/2+(c+.5)*spacing
        for row in range(rows):
            a, b = run*row/rows, run*(row+1)/rows
            loops = [[at(t,axis+radius*q*cx,.001+radius*q*cz) for cx,cz in section]
                     for t,q in ((a, .83),(b-.012, 1.0),(b, 1.07))]
            skin=[(i,i+1,i+7,i+6) for j in (0,6) for i in range(j,j+5)]
            skin.append(tuple(range(12,18)))
            g.solid([p for loop in loops for p in loop],skin,TILES[(c*13+row*9+c//3)%len(TILES)])
            # Short pan lip reads as a second, low course in the gaps between caps.
            if c != cols-1:
                pts=[at(t,axis+spacing*u,h) for t,h in ((b-.024,.002),(b,.009),(b,.001))
                     for u in (.22,.78)]
                g.solid(pts,[(0,1,3,2),(2,3,5,4)],'clay')
    for u in (-width/2, width/2):
        g.stick(at(0,u,-.021), at(run,u,-.021), .042, 'oakbeam')


def gable(g, x, y, z, w, d, rise, rows, cols):
    g.front([(x-w/2,z-.025),(x+w/2,z-.025),(x,z+rise-.018)], y-d/2+.028, d-.056, 'brick')
    for s in (-1,1):
        tympanum=Joinery()
        # Each course steps in at the rake, following the narrowing brick gable.
        for i,index in enumerate((1,2,3,0,4)):
            step=rise*.163
            width=w*(1-(i+1)*step/rise)-.025
            course(tympanum,width,i*step,step,index,w*.134)
        place(g,tympanum,x,y+s*(d/2-.026),z-.012,0 if s<0 else pi)
    for sign in (-1, 1):
        roof_plane(g, x,y,z+rise, sign,0,w/2,rise,d,rows,cols)
    for i in range(cols):
        a, b = y+d*(i/cols-.5), y+d*((i+1)/cols-.5)
        g.stick((x,a,z+rise+.016),(x,b,z+rise+.016),w*.046,'clay',w*.054,n=10)
    for end in (-1,1):
        for sign in (-1,1):
            yy = y+end*(d/2-.012)
            g.stick((x,yy,z+rise-.046),(x+sign*w/2,yy,z-.046),.044,'cream')


def arch(g, span, jamb, band, depth, door=False, open_arch=False):
    """Build in local X/Z; -Y faces the lane. All voussoirs sit outside the opening."""
    r = span/2
    if not open_arch:
        head = [(r*cos(i*pi/16), jamb+r*sin(i*pi/16)) for i in range(17)]
        g.front([(-r,0),(r,0),*head], -.018,.017,'joinery' if door else 'inset')
        for j in range(1,6):
            px = span*(j/6-.5)
            h = jamb+sqrt(max(0,r*r-px*px))-.005
            g.box(px,-.027,0,.008 if door else .013,.012,h,'oakbeam' if door else 'joinery')
        for j in range(2):
            g.box(0,-.033,(.30+.48*j)*jamb,span*.98,.012,.014,'pewter' if door else 'joinery')
    for s in (-1,1):
        xx=s*(r+band/2)
        n=max(3,round(jamb/(band*1.12)))
        for j in range(n):
            g.box(xx,depth/2-.053,j*jamb/n,band,depth,jamb/n-.002,
                  ('lime','brick','rosebrick','brick')[j%4])
        for level in (0, jamb-band*.26):
            clipped(g,xx,depth/2-.053,level,band*1.24,depth+.020,band*.46,'cream',.009)
    for j in range(13):
        a,b = (j+.025)*pi/13,(j+.975)*pi/13
        key = 'cream' if j%4 in (1,2) or j==6 else 'brick'
        pts=[(radius*cos(t),jamb+radius*sin(t)) for t,radius in
             ((a,r),(a,r+band),(b,r+band),(b,r))]
        g.front(pts, -.053,depth,key)
    if not door and not open_arch:
        clipped(g,0,-.022,-.021,span+2.5*band,.085,.032,'cream',.008)


def window(g,x,y,z,yaw,w,h,door=False):
    bits=Joinery()
    arch(bits,w,h-w/2,w*.18,.044,door)
    place(g,bits,x,y,z,yaw)


def awning(g,x,y,z,span,run,fall,yaw):
    bits=Joinery()
    for i in range(16):
        a,b=span*(i/16-.5),span*((i+1)/16-.5)
        tag='ochre' if i in (1,14) else 'team'
        outer=z-fall
        for j in range(3):
            q,t=j/3,(j+1)/3
            def line(v):
                return z-fall*v-.035*sin(pi*v)
            bits.rings([[(a,-run*q,line(q)+k),(b,-run*q,line(q)+k),
                         (b,-run*t,line(t)+k),(a,-run*t,line(t)+k)] for k in (-.008,0)],tag)
        bits.front([(a,outer),(b,outer),(b,outer-.045),((a+b)/2,outer-.058),(a,outer-.045)],
                   -run,.009,tag)
    for xx in (-span/2,span/2):
        bits.box(xx,-run+.016,.075,.036,.036,z-fall-.075,'oakbeam')
        bits.stick((xx,0,z-.017),(xx,-run,z-fall-.006),.025,'joinery')
    place(g,bits,x,y,0,yaw)


def town(g):
    paving(g,3.93,3.92,.067,.29)
    x,y=-.14,.2
    clipped(g,x,.10,.075,3.09,3.12,.147,'footing',.07)
    walls(g,x,y,2.98,2.72,.218,.88,.30,9)
    walls(g,x,y,1.65,2.71,1.09,.72,.29,8)
    gable(g,x,y,1.82,1.84,2.93,.46,5,22)
    for s in (-1,1):
        roof_plane(g,x+s*.80,y,1.39,s,0,.82,.29,2.87,4,22)
        for j in range(5):
            wy=y+(j-2)*.52
            for dx,z,w,h in ((1.50,.57,.17,.34),(.837,1.43,.14,.30)):
                window(g,x+s*dx,wy,z,s*pi/2,w,h)
        window(g,x+s*1.16,y+1.37,.50,pi,.20,.37)
    for j in (-1,0,1):
        window(g,x+.50*j,-1.178,1.43,0,.18,.32+.06*(1-abs(j)))
        window(g,x+.53*j,-1.181,.229,0,.30,.66,True)
        window(g,x+.45*j,1.57,1.40,pi,.17,.28)
    # A real triple arcade stands clear of the narthex wall.
    front=-1.557
    for j in (-1,0,1):
        part=Joinery()
        arch(part,.414,.51,.084,.18,open_arch=True)
        place(g,part,x+j*.584,front,.238)
    roof_plane(g,x,-1.12,1.29,0,-1,.55,.19,1.95,3,15)
    for j in range(4):
        clipped(g,x,-1.88+j*.09,.071,1.98-j*.045,.22,.041*(j+1),'lime',.023)
    for s in (-1,1):
        xx=x+s*1.19
        g.stick((xx-.195,-1.205,1.061),(xx+.195,-1.205,1.061),.034,'joinery')
        g.front([(xx-.16,1.042),(xx+.16,1.042),(xx+.16,.458),(xx,.418),(xx-.16,.458)],
                -1.223,.014,'team')
        g.box(xx,-1.229,.469,.311,.008,.024,'ochre')
    awning(g,x+1.525,.15,.96,1.35,.46,.20,pi/2)
    # Timber rooftop watch: a deliberately small civic signal tower.
    tx,ty=-1.16,1.10
    walls(g,tx,ty,.52,.52,1.14,.56,.17,5)
    clipped(g,tx,ty,1.69,.59,.60,.063,'cream',.026)
    for i in (-1,1):
        for j in (-1,1):
            g.box(tx+i*.223,ty+j*.223,1.74,.051,.051,.36,'oakbeam')
        for k in range(-2,3):
            for px,py in [(tx+i*.224,ty+k*.069),(tx+k*.069,ty+i*.224)]:
                g.box(px,py,1.746,.017,.017,.126,'joinery')
        g.box(tx,ty+i*.221,1.866,.485,.036,.031,'joinery')
        g.box(tx+i*.221,ty,1.866,.036,.485,.031,'joinery')
    for i in range(4):
        a,b=(1+2*i)*pi/4,(3+2*i)*pi/4
        base_a=(tx+.466*cos(a),ty+.466*sin(a),2.105)
        base_b=(tx+.466*cos(b),ty+.466*sin(b),2.105)
        g.solid([base_a,base_b,(tx,ty,2.37),(tx,ty,2.08)],[(0,1,2),(0,2,3),(1,3,2),(0,3,1)],'clay')
        for j in range(1,8):
            f=j/8
            g.stick((tx,ty,2.37),(base_a[0]*(1-f)+base_b[0]*f,base_a[1]*(1-f)+base_b[1]*f,2.10),
                    .012,'apricot',.032,n=6)
    add_socket('SOCKET_RALLY',(0,-1.85,.13))


def amphora(g,x,y,z,r):
    rings=[(z,r*.34),(z+r*.18,r*.55),(z+r*.85,r),(z+r*1.57,r*.80),
           (z+r*1.80,r*.32),(z+r*2.08,r*.33),(z+r*2.12,r*.43)]
    spun(g,x,y,rings,14,['fired','clay','clay','apricot','clay','apricot'])
    for s in (-1,1):
        a=(x+s*r*.32,y,z+r*1.91)
        b=(x+s*r*.99,y,z+r*1.87)
        c=(x+s*r*.86,y,z+r*1.44)
        g.stick(a,b,r*.18,'apricot',n=6)
        g.stick(b,c,r*.18,'clay',n=6)


def house(g):
    paving(g,1.91,1.90,.038,.155)
    x,y=-.30,.267
    walls(g,x,y,.95,1.11,.05,1.01,.17,12)
    gable(g,x,y,1.065,1.055,1.207,.268,5,18)
    walls(g,.49,.24,.68,1.01,.05,.577,.16,7)
    roof_plane(g,.134,.24,.85,1,0,.766,.223,1.10,5,16)
    walls(g,.56,.56,.108,.117,.713,.268,.062,4)
    g.box(.56,.56,.983,.109,.121,.055,'inset')
    clipped(g,.56,.56,1.033,.164,.173,.031,'fired',.013)
    for z in (.10,.633):
        for px in (-.50,-.13):
            window(g,px,-.301,z,0,.133,.249,door=z<.5 and px<-.3)
        for py in (.0,.54):
            window(g,-.787,py,z,-pi/2,.128,.228)
        window(g,x,.835,z,pi,.145,.253)
    window(g,.842,.31,.19,pi/2,.135,.23)
    window(g,.52,-.277,.055,0,.15,.349,True)
    # Raised outdoor gallery with cross-braced bays and a stair rising along the west wall.
    for xx in (-.703,-.32,.105):
        for yy in (-.514,-.306):
            clipped(g,xx,yy,.047,.067,.065,.057,'lime',.007)
            g.box(xx,yy,.10,.043,.043,.82,'oakbeam')
    for j in range(13):
        g.box(-.72+(j+.5)*.85/13,-.403,.476,.85/13-.003,.25,.047,'joinery')
    for j in range(2):
        a,b=(-.70,-.32,.10)[j:j+2]
        for lo,hi in ((.529,.677),(.677,.529)):
            g.stick((a,-.515,lo),(b,-.515,hi),.025,'joinery')
    g.box(-.30,-.515,.682,.86,.043,.032,'joinery')
    roof_plane(g,-.30,-.27,1.005,0,-1,.301,.107,.94,2,14)
    for i in range(8):
        level=.055+.056*i
        yy=-.825+i*.079
        g.box(-.79,yy,level,.197,.088,.035,'joinery')
    for xx in (-.873,-.707):
        g.stick((xx,-.86,.038),(xx,-.236,.492),.040,'oakbeam')
    g.stick((-.878,-.85,.177),(-.878,-.238,.626),.027,'oakbeam')
    for i in (0,3,7):
        g.box(-.878,-.82+i*.078,.060+.056*i,.024,.024,.133,'joinery')
    awning(g,.527,-.282,.633,.621,.336,.114,0)
    # Enclosed kitchen court, domestic well and a pair of oil jars under the lee.
    for xx in (-.922,.922):
        walls(g,xx,-.54,.05,.746,.046,.183,.16,3)
    for xx,ww in ((-.596,.67),(.62,.625)):
        walls(g,xx,-.903,ww,.061,.045,.183,.165,3)
        clipped(g,xx,-.903,.228,ww+.012,.082,.025,'clay',.009)
    g.box(.024,-.90,.047,.54,.030,.166,'joinery')
    for xx in (-.263,.309):
        clipped(g,xx,-.90,.046,.092,.083,.22,'cream',.008)
    cx,cy=.166,-.631
    for row in range(3):
        for i in range(12):
            a,b=(i+row*.5+.02)*pi/6,(i+row*.5+.98)*pi/6
            hoop=[(cx+r*cos(v),cy+r*sin(v)) for r,v in ((.089,a),(.128,a),(.128,b),(.089,b))]
            g.horizontal(hoop,.049+row*.042,.041,'cream' if (i+row)%4==1 else 'lime')
    for xx in (cx-.115,cx+.115):
        g.box(xx,cy,.163,.021,.022,.127,'oakbeam')
    g.stick((cx-.15,cy,.29),(cx+.141,cy,.29),.026,'oakbeam',n=8)
    for xx,yy,r in ((.735,-.40,.039),(.647,-.403,.032),(.55,-.382,.043)):
        amphora(g,xx,yy,.050,r)
