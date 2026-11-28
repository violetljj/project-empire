"""Marcher keep. The open wall-walk rests on arched machicolations between four bartizans."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from royal_masonry import clipped, crest_banner, place, spun


PAINT = {
    'honey': ('c6ac85', 'stone'), 'grey': ('aa9b87', 'granite'),
    'worn': ('bfaf95', 'stone'), 'cream': ('dbcaab', 'stone'),
    'lichenstone': ('a8a082', 'masonry'), 'joints': ('84796a', 'masonry'),
    'recess': ('322e29', 'wood'), 'slatecap': ('515965', 'shingle'),
    'raincap': ('656c79', 'shingle'), 'deck': ('a57550', 'wood'),
    'wrought': ('514b41', 'cast_iron'), 'gilt': ('dfb36c', 'gilt_bronze'),
}
ASHLAR = ('worn', 'honey', 'grey', 'worn', 'lichenstone', 'worn', 'grey')
W, D, CY = 1.57, 1.32, .14
COURSE = .089


def face_block(g, left, right, z0, z1, y0, y1, stone, chip):
    """A real chisel bevel and deep side joints. The resting bed is open against the wall."""
    width = right-left
    if width < .012:
        return
    bite = min(chip, width*.13, (z1-z0)*.15)
    def rim(inset, lip):
        l, r = left+inset, right-inset
        b, t = z0+inset, z1-inset
        points = [(l+bite,b), (r,b), (r,t-bite), (r-bite,t), (l,t), (l,b+bite)]
        return [(x, y0+(y1-y0)*(z-z0)/(z1-z0)-lip, z) for x,z in points]
    inner, face = rim(0,-.003), rim(.0035,.008)
    g.solid(inner+face, [(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)]+[tuple(range(6,12))], stone)


def batter(z):
    return max(0, .104*(1-z/.63))


def breaks(z, front, width):
    gaps = []
    if front and .46 < z < 1.29:
        # Narrow the opening above the shoulder of the pointed entrance.
        gaps.append((0, .220 if z < 1.02 else max(.033,.22*(1.29-z)/.27)))
    for off, bottom in ((-.30*width,.72),(.30*width,.72),(0,1.53)):
        if bottom < z < bottom+.24 and (not front or off != 0 or bottom > 1.29):
            gaps.append((off,.027))
    return gaps


def bonded_wall(g, width, front, side):
    for row in range(22):
        z0, z1 = row*COURSE, (row+1)*COURSE
        y0, y1 = -batter(z0), -batter(z1)
        half = width/2 + batter((z0+z1)/2)
        blocks = max(5, round(width/.188))
        joints = [-half] + [-half + (2*half/blocks)*(j+.47*(row%2)) for j in range(blocks+1)
                            if 0 < j+.47*(row%2) < blocks] + [half]
        gaps = breaks((z0+z1)/2, front, width)
        for j,(a,b) in enumerate(zip(joints,joints[1:])):
            spans = [(a,b)]
            for center,rad in gaps:
                spans = [(u,v) for l,r in spans for u,v in
                         ((l,min(r,center-rad)),(max(l,center+rad),r)) if v-u>.009]
            for l,r in spans:
                # Dark continuous bed behind the chipped face, cut back at every embrasure.
                g.solid([(l,y0+.01,z0),(r,y0+.01,z0),(r,y1+.01,z1),(l,y1+.01,z1)],
                        [(0,1,2,3)], 'joints')
                shade = ASHLAR[(17*row+5*j+3*side)%len(ASHLAR)]
                face_block(g,l+.0018,r-.0018,z0+.0018,z1-.0018,y0,y1,shade,
                           .006+.004*(1+sin(2.2*j+.91*row)))
    # Recess the reveals into the wall thickness. Sloped sills catch the light in the slots.
    for off, bottom in ((-.30*width,.72),(.30*width,.72),(0,1.53)):
        g.box(off,.069,bottom-.014,.115,.021,.278,'recess')
        for s in (-1,1):
            g.box(off+s*.035,.029,bottom,.020,.076,.231,'grey')
        g.bevel_box(off,.014,bottom-.008,.085,.106,.021,'cream',.005)


def entrance(g):
    sill=.482
    # A recessed lining and a projecting sill close off the rough opening behind the door.
    g.box(0,.109,.420,.516,.042,.893,'recess')
    g.bevel_box(0,-.012,sill-.054,.515,.219,.054,'cream',.006)
    for j in range(9):
        l=-.2+j*.4/9
        r=l+.4/9-.002
        arch=lambda x: 1.279-.255*(abs(x)/.202)**1.28
        g.front([(l,sill),(r,sill),(r,arch(r)),(l,arch(l))],.068,.025,
                'deck' if j%3 else 'oak')
    for dx in (-.18,.18):
        for z in (.68,.90):
            sign=1 if dx<0 else -1
            g.box(dx+.066*sign,.057,z,.156,.018,.015,'wrought')
            for t in (0,.037,.109):
                px=dx+sign*t
                g.stick((px,.048,z+.008),(px,.039,z+.008),.014,'gilt',n=8)
    for s in (-1,1):
        for j in range(7):
            face_block(g,s*.244-.038,s*.244+.038,sill+j*.078,sill+(j+1)*.078-.002,
                       -.022,-.022,'cream' if j%3 else 'worn',.006)
        for j in range(10):
            # An archivolt of radially cut stones rises in two lancet arcs.
            def point(t, outer):
                return (s*((.208+outer)*(1-t)),1.027+.25*(1-(1-t)**1.28)+outer*(.18+.82*t))
            a,b=(j+.012)/10,(j+.988)/10
            g.front([point(a,0),point(b,0),point(b,.078),point(a,.078)],-.038,.106,
                    'cream' if j%4 else 'honey')
    for s in (-1,1):
        crest_banner(g,s*.469,-.056,1.776,.195,.59)
    # The outer stringer stones run downhill with the pitch of the staircase.
    for j in range(10):
        y=-.637+j*.065
        h=(j+1)*sill/10
        for k in range(3):
            face=.162
            l,r=(k-1.5)*face+.001,(k-.5)*face-.001
            nose=y-.034
            points=[(l,nose,h-.051),(r,nose,h-.051),(r,nose,h-.004),(l,nose,h-.004),
                    (l,nose+.004,h),(r,nose+.004,h),(r,y+.036,h),(l,y+.036,h)]
            g.solid(points,[(0,1,2,3),(3,2,5,4),(4,5,6,7)],('worn','honey','grey')[(j+k)%3])
        for s in (-1,1):
            g.box(s*.264,y,0,.061,.065,h,'worn')
            clipped(g,s*.264,y,h-.040,.066,.071,.089,'cream',.008)


def wall_walk(g, width):
    # The vaulted gaps between corbels are open below, not painted blind arches.
    bays=8
    pitch=width/bays
    for i in range(bays):
        x=(i+.5)*pitch-width/2
        for j in range(7):
            a,b=pi*(j+.010)/7,pi*(j+.990)/7
            def stone(angle, ext):
                return (x+(pitch*.49+ext)*cos(angle),1.940+(.081+ext)*sin(angle))
            g.front([stone(a,0),stone(b,0),stone(b,.029),stone(a,.029)],-.089,.092,
                    'cream' if j==3 else 'worn')
        along=x-pitch/2
        corbel=[(.008,1.82),(-.030,1.82),(-.038,1.856),(-.054,1.864),(-.058,1.905),
                (-.078,1.912),(-.084,1.951),(-.095,1.959),(-.095,2.046),(.008,2.046)]
        g.rings([[(along+offset,y,z) for y,z in corbel] for offset in (-.037,.037)],'cream')
    g.bevel_box(0,-.032,2.034,width+.08,.133,.064,'cream',.012)
    g.box(0,-.027,2.092,width+.05,.105,.104,'joints')
    for j in range(2*bays):
        x=(j+.5)*width/(2*bays)-width/2
        face_block(g,x-.5*width/(2*bays)+.001,x+.5*width/(2*bays)-.001,
                   2.09,2.194,-.081,-.081,ASHLAR[j%7],.006)
    for j in range(4):
        x=(j-1.5)*width/4
        g.bevel_box(x,-.030,2.190,.18,.126,.141,'worn',.010)
        g.bevel_box(x,-.031,2.326,.190,.140,.031,'cream',.012)
        g.stick((x,-.01,2.17),(x+width/8,-.01,2.30),.018,'wood')
    g.box(0,.005,2.280,width,.028,.035,'wood')


def bartizan(g,x,y):
    profile=[(1.742,.026),(1.775,.049),(1.79,.048),(1.819,.078),(1.84,.070),
             (1.874,.101),(1.89,.095),(1.924,.122),(1.955,.118),(1.994,.151),
             (2.020,.139),(2.056,.181),(2.094,.173),(2.122,.192),(2.15,.173)]
    spun(g,x,y,profile,24,['worn' if k%2 else 'cream' for k in range(len(profile)-1)])
    spun(g,x,y,[(2.145,.159),(2.535,.159)],28,['joints'])
    for row in range(6):
        z=2.146+row*.064
        for i in range(12):
            if (i+row%2)%6==1 and row in (2,3): continue
            a,b=tau*(i+.5*(row%2)+.015)/12,tau*(i+.5*(row%2)+.985)/12
            p=lambda t,r,h:(x+r*cos(t),y+r*sin(t),h)
            outer=[p(a,.173,z),p((a+b)/2,.174,z),p(b,.173,z),
                   p(b,.173,z+.060),p((a+b)/2,.174,z+.061),p(a,.173,z+.060)]
            inner=[p(t,.166,z+.064) for t in (b,(a+b)/2,a)]
            g.solid(outer+inner,[(0,1,4,5),(1,2,3,4),(3,6,7,4),(4,7,8,5)],ASHLAR[(2*i+row)%7])
    spun(g,x,y,[(2.526,.174),(2.552,.196),(2.577,.189),(2.82,.025)],24,
         ['cream','wood','slatecap'])
    for j in range(6):
        n=20-j*2
        p=lambda t,h,lip:(x+(.2-.177*h+lip)*cos(t),y+(.2-.177*h+lip)*sin(t),2.555+h*.274)
        for i in range(n):
            a,b=tau*(i+.47*(j%2)+.009)/n,tau*(i+.47*(j%2)+.990)/n
            f=j/6
            top=(j+1)/6
            leaf=[p(a,top,.001),p(b,top,.001),p(b,f,.008),p((a+b)/2,f-.021,.009),p(a,f,.008)]
            foundation=[(u,v,h-.012) for u,v,h in leaf[2:]]
            g.solid(leaf+foundation,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],
                    'raincap' if (i*7+j)%5==0 else 'slatecap')
    spun(g,x,y,[(2.818,.024),(2.839,.026),(2.864,.015),(2.884,.004)],12,['gilt']*3)


def keep_tower(g):
    for side,(x,y,yaw,width) in enumerate(((0,CY-D/2,0,W),(W/2,CY,pi/2,D),
                                           (0,CY+D/2,pi,W),(-W/2,CY,-pi/2,D))):
        wall=Joinery()
        bonded_wall(wall,width,side==0,side)
        wall_walk(wall,width)
        if side==0: entrance(wall)
        place(g,wall,x,y,0,yaw)
    for s in (-1,1):
        for t in (-1,1): bartizan(g,s*W/2,CY+t*D/2)
    g.box(0,CY,2.058,W-.02,D-.02,.033,'dark')
    # Chevron planks follow the two sides of the deck. Only their top and cut edges are visible.
    for s in (-1,1):
        for k in range(20):
            y=-D*.5+k*D/20
            width=W*.5-.025
            def board(u,v):
                return (s*(.004+u*width),CY+y+v+.19*u*sin(pi*(y+v+D/2)/D),2.117)
            top=[board(0,.0015),board(1,.0015),board(1,D/20-.0015),board(0,D/20-.0015)]
            g.solid(top+[(x,y,z-.014) for x,y,z in top],
                    [(0,1,2,3),(0,4,5,1),(2,6,7,3)],'deck' if k%4 else 'oak')
    # The hatch leads to the wall-walk, leaving the timber parapet court open to the sky.
    clipped(g,-.41,CY+.26,2.117,.34,.36,.023,'wood',.012)
    for j in range(5):
        g.box(-.41+(j-2)*.058,CY+.26,2.137,.055,.294,.012,'oak')
    for x in (-.525,-.305): g.box(x,CY+.26,2.145,.018,.288,.010,'wrought')
    g.stick((.02,CY,2.12),(.02,CY,3.206),.030,'wood',.022,n=12)
    spun(g,.02,CY,[(3.188,.014),(3.206,.027),(3.228,.018),(3.252,.004)],12,['gilt']*3)
    for stripe in range(2):
        top=3.177-stripe*.082
        for i in range(12):
            def hem(t,lower):
                tip=(.400 if stripe==lower else .271)
                return (.032+t*tip,CY+.028*sin(2*pi*t),top-.082*lower+.033*t+.014*sin(3*pi*t))
            a,b=i/12,(i+1)/12
            face=[hem(a,0),hem(b,0),hem(b,1),hem(a,1)]
            g.rings([face,[(x,y+.005,z) for x,y,z in face]],'team')
