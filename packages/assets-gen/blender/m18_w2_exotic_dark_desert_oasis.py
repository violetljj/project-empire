"""Oasis adobe courtyards, palm-log windcatcher and the family's rooftop sleeping terrace."""
from math import ceil, cos, pi, sin, tau
from mathutils import Vector

from building_craft import Joinery
from common_utils import add_socket
from royal_masonry import place, spun


PAINT = {
    'mud': ('af8051', 'plaster'), 'brick': ('c09562', 'plaster'),
    'clay': ('b78a5c', 'plaster'), 'honey': ('c79d6c', 'plaster'),
    'base': ('a76244', 'stone'), 'cap': ('e0bb87', 'stone'),
    'ochre': ('c08b5c', 'stone'), 'terrace': ('ccaa80', 'earth'),
    'lime': ('ecdbba', 'plaster'), 'palm': ('88613e', 'bark'),
    'log': ('b58a53', 'wood'), 'pith': ('ddbd86', 'endgrain'),
    'door': ('674831', 'wood'), 'shade': ('3f3128', 'wood'),
    'rope': ('cda363', 'rope'), 'reed': ('dbb87e', 'thatch'),
    'jar': ('ac6042', 'plaster'), 'juglip': ('ce8456', 'plaster'),
    'iron': ('514c42', 'cast_iron'), 'ivory': ('f0d9a5', 'cloth'),
    'rug': ('974f3f', 'cloth'), 'team': ('ffffff', 'team'),
}


def walls(g, x, y, z, w, d, h, block, faces=(0, 1, 2, 3), base=True):
    """Hand-laid staggered rounded bricks. Only the projecting soles and arrises are meshed."""
    g.bevel_box(x, y, z, w, d, h, 'mud', .024)
    for side in faces:
        span = (w, d)[side % 2]
        face = Joinery()
        rows = max(2, round(h / (block * .52)))
        step = h / rows
        cols = max(2, round(span / (block * 1.13)))
        for row in range(rows):
            stagger = .48 if row % 2 else 0
            for col in range(cols + (row % 2)):
                a = max(0, (col-stagger)/cols)*span-span/2
                b = min(1, (col+1-stagger)/cols)*span-span/2
                jitter = (row*7 + col*3 + side) % 11
                bottom, top = row*step+.002, (row+1)*step-.002
                mat = 'base' if base and row < max(1, rows//6) else ('brick','clay','honey','brick')[jitter%4]
                depth = .009 + jitter*.0008
                cut = min((b-a)*.08, step*.12)
                front = [(a+cut,bottom), (b-cut,bottom), (b,bottom+cut),
                         (b,top-cut), (b-cut,top), (a+cut,top),
                         (a,top-cut), (a,bottom+cut)]
                midx, midz = (a+b)/2, (bottom+top)/2
                # Inset the front face slightly. Chamfers expose the mortar without wide grooves.
                verts = [(p,0,q) for p,q in front] + [
                    (midx+(p-midx)*.965, -depth, midz+(q-midz)*.91) for p,q in front]
                polys = [tuple(range(8,16))]
                polys += [(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]
                face.solid(verts, polys, mat)
        px, py = [(x,y-d/2),(x+w/2,y),(x,y+d/2),(x-w/2,y)][side]
        place(g, face, px, py, z, side*pi/2)


def roof_edge(g,x,y,z,w,d,course,stepped=False,stair_landing=False):
    """Continuous raised parapet capped with individual light-catching copings."""
    band = 'lime' if stepped else 'base'
    g.bevel_box(x,y,z-.075,w+.032,d+.032,.061,band,.009)
    g.bevel_box(x,y,z-.015,w+.022,d+.022,.038,'terrace',.010)
    for side in range(4):
        span = (w,d)[side%2]
        count = max(2,round(span/course))
        f = Joinery()
        for j in range(count):
            xx = span*((j+.5)/count-.5)
            if stair_landing and side==1 and j>=count-2:
                continue
            f.bevel_box(xx,0,0,span/count-.004,.083,.085,'cap',.011)
            if stepped and j%2==0:
                f.bevel_box(xx,0,.069,span/count*.63,.079,.069,'brick',.012)
            if j%2==0:
                f.stick((xx,-.004,-.080),(xx,-.063,-.079),.060,'palm',n=9)
                f.stick((xx,-.063,-.079),(xx,-.065,-.079),.045,'pith',n=9)
        px,py = [(x,y-d/2),(x+w/2,y),(x,y+d/2),(x-w/2,y)][side]
        place(g,f,px,py,z+.018,side*pi/2)


def screen(g,x,y,z,w,h,screen_side=0):
    """Split palm fronds tied in the frame around a deeply shaded opening."""
    f=Joinery()
    f.box(0,-.022,0,w,.036,h,'shade')
    for i in range(ceil(w/.029)):
        xx = w*((i+.5)/ceil(w/.029)-.5)
        f.stick((xx,-.051,.012),(xx+.003*sin(i),-.051,h-.010),.012,'reed',n=6)
    for zz in (.15,.52,.845):
        f.box(0,-.051,h*zz,w,.017,.015,'log')
    for s in (-1,1):
        f.box(s*w/2,-.028,-.008,.026,.075,h+.016,'door')
    f.bevel_box(0,-.027,h,w+.061,.091,.044,'log',.009)
    f.bevel_box(0,-.024,-.032,w+.044,.084,.035,'cap',.009)
    place(g,f,x,y,z,screen_side*pi/2)


def arched_door(g,x,y,z,w,h):
    r=w/2
    spring = z+h-r
    outline = [(x-r,z),(x+r,z)] + [(x+r*cos(i*pi/12),spring+r*sin(i*pi/12)) for i in range(13)]
    g.front(outline,y-.043,.037,'shade')
    for i in range(8):
        xx=x+((i+.5)/8-.5)*w
        top=spring+max(0,(r-.008)**2-(xx-x)**2)**.5-.009
        g.bevel_box(xx,y-.049,z+.008,w/8-.006,.022,top-z-.008,'door',.003)
    for zz in (.23,.70):
        g.box(x,y-.068,z+h*zz,w,.012,.024,'iron')
    for s in (-1,1):
        for i in range(4):
            g.bevel_box(x+s*(r+.019),y-.033,z+(spring-z)*i/4,.046,.077,(spring-z)/4-.004,'cap',.007)
    arc(g,x,y-.077,spring,r,.047,.097)
    g.pillar(x+w*.25,y-.078,z+h*.46,.016,.015,.025,'iron',n=9)


def arc(g,x,y,z,r,t,depth):
    for j in range(11):
        a=pi*(j+.012)/11
        b=pi*(j+.988)/11
        outer=r+t*(1.12 if j==5 else 1)
        outline=[(x+rad*cos(k),z+rad*sin(k)) for rad,k in ((r,a),(outer,a),(outer,b),(r,b))]
        g.front(outline,y,depth,'cap' if j%4 else 'honey')


def porch(g,x,y,z,w,d,drop,large=False):
    """A taut but sagging woven canopy with separately picked ivory warp bands and tied poles."""
    back,front = y+d/2,y-d/2
    for s in (-1,1):
        px=x+s*w/2
        g.stick((px,front,.075),(px,front,z-drop+.042),.060 if large else .043,'palm',n=11)
        g.stick((px,front-.048,z-drop),(px,back+.035,z),.050,'log',n=9)
        if large:
            g.stick((px,back,.096),(px,back,z+.035),.063,'palm',n=10)
        for i in range(3):
            g.pillar(px,front,z-drop-.062+i*.014,.038,.038,.011,'rope',n=11)
    g.stick((x-w/2-.063,front,z-drop),(x+w/2+.063,front,z-drop),.055,'log',n=10)
    cols,rows=(25,12) if large else (18,10)
    def canopy(i,j):
        u,v=i/cols,j/rows
        return (x+(u-.5)*w,back-v*d,
                z-drop*v-.077*sin(v*pi)-.023*sin(u*pi)+.011*cos(6*pi*u)*sin(v*pi))
    start=len(g.verts)
    for dz in (0,-.006):
        for j in range(rows+1):
            for i in range(cols+1):
                px,py,pz=canopy(i,j)
                g.verts.append(Vector((px,py,pz+dz)))
    lower=(cols+1)*(rows+1)
    for i in range(cols):
        stripe=i in (1,3,cols-4,cols-2) if large else (i//2)%3==1
        tag='ivory' if stripe else 'team'
        for j in range(rows):
            a=start+j*(cols+1)+i
            b,e=a+1,a+cols+1
            c=e+1
            top=(a,e,c,b)
            g.faces.extend((top,tuple(v+lower for v in reversed(top))))
            g.materials.extend((tag,tag))
            for close,p,q in ((i==0,a,e),(i==cols-1,c,b),(j==0,b,a),(j==rows-1,e,c)):
                if close:
                    g.faces.append((q,p,p+lower,q+lower))
                    g.materials.append(tag)
        a,b=canopy(i,rows),canopy(i+1,rows)
        g.front([(a[0],a[2]),(b[0],b[2]),(b[0]-.002,b[2]-.034),(a[0]+.002,a[2]-.030)],
                front-.004,.010,tag)


def vessel(g,x,y,z,r,h,basket=False):
    profile=[(0,.52),(.07,.66),(.18,.85),(.52,1),(.72,.93),(.84,.63),(.94,.55),
             (.97,.64),(1,.62),(1,.49),(.88,.45)]
    if basket:
        profile=[(0,.56),(.05,.64),(.23,.85),(.51,1),(.79,.99),(.94,.91),
                 (.99,.96),(1,.88),(.98,.82),(.68,.79)]
    colors = ['reed' if basket else 'jar']*(len(profile)-1)
    colors[-3:] = ['rope','reed','shade'] if basket else ['juglip','juglip','shade']
    spun(g,x,y,[(z+h*p,r*q) for p,q in profile],18,colors)
    if basket:
        for row in range(1,9):
            t=row/10
            rad=r*(.65+.36*sin(t*pi*.77))
            spun(g,x,y,[(z+h*t-.005,rad),(z+h*t,rad+.006),(z+h*t+.005,rad)],18,['rope','reed'])
        for j in range(12):
            a=tau*j/12
            knots=[(x+r*rad*cos(a),y+r*rad*sin(a),z+h*t) for t,rad in ((.07,.65),(.44,.99),(.77,.99),(.95,.92))]
            for p,q in zip(knots,knots[1:]):
                g.stick(p,q,.008,'rope',n=5)


def reed_shade(g,x,y,z,w,d):
    """Roll of lashed palm canes, with knots over the several transverse rails."""
    count=ceil(w/.034)
    for j in range(count):
        px=x+w*((j+.5)/count-.5)
        dip=.004*sin(j*11)
        g.stick((px,y-d/2-.015,z+dip),(px,y+d/2+.015,z+.036+dip),w/count*.94,
                'reed' if j%4 else 'log',n=7)
    for v in (-.43,-.12,.14,.43):
        py=y+d*v
        g.stick((x-w/2-.035,py,z+.004+(.5+v)*.036),(x+w/2+.035,py,z+.006+(.5+v)*.036),
                .029,'rope',n=8)


def well(g,x,y,z):
    for row in range(2):
        for i in range(14):
            t=tau*(i+.5*row)/14
            angles=(t+.008,t+tau/14-.008)
            points=[(x+r*cos(a),y+r*sin(a)) for r,a in ((.23,angles[0]),(.304,angles[0]),
                                                         (.304,angles[1]),(.23,angles[1]))]
            g.horizontal(points,z+row*.102,.100,'cap' if row else 'ochre')
    g.pillar(x,y,z+.022,.23,.23,.01,'shade',n=24)
    for side in (-1,1):
        g.stick((x+side*.242,y,z),(x+side*.242,y,z+.515),.060,'palm',n=8)
    g.stick((x-.30,y,z+.46),(x+.32,y,z+.46),.068,'log',n=10)
    for i in range(10):
        xx=x+(i-5)*.012
        g.stick((xx,y,z+.46),(xx+.008,y,z+.46),.084,'rope',n=10)
    g.stick((x,y-.035,z+.46),(x,y-.035,z+.12),.013,'rope',n=6)


def tower(g):
    x,y=-1.16,.99
    for level,(w,d,z,h) in enumerate(((1.15,1.07,.095,.69),(1.09,1.02,.782,.68),
                                      (1.01,.94,1.461,.64),(.92,.86,2.097,.45))):
        walls(g,x,y,z,w,d,h,.235,base=level==0)
    g.bevel_box(x,y,1.677,1.061,.99,.073,'base',.013)
    for i in range(4):
        for s in (-1,1):
            g.bevel_box(x+(i-1.5)*.255,y+s*.366,2.537,.101,.138,.385,'brick',.013)
            if i in (1,2):
                g.bevel_box(x+s*.398,y+(i-1.5)*.260,2.537,.105,.111,.385,'honey',.014)
    g.bevel_box(x,y,2.901,.953,.94,.064,'log',.015)
    reed_shade(g,x,y,2.960,.99,1.0)


def arcade(g):
    fy=-1.04
    w,d=1.965,1.36
    x,y=.737,fy+d/2
    walls(g,x+w/2-.065,y,.09,.13,d,.882,.20,(0,1,2))
    walls(g,x,fy+d-.075,.09,w,.15,.882,.20,(0,2))
    for j in range(4):
        px=x+(j-1.5)*.61
        for k in range(4):
            g.bevel_box(px,fy,.09+k*.119,.148,.194,.118,'honey' if k else 'base',.010)
        g.bevel_box(px,fy,.550,.179,.214,.051,'cap',.009)
        g.box(px,fy+.027,.599,.136,.127,.391,'clay')
    for j in range(3):
        xx=x+(j-1)*.61
        spring=.603
        r=.238
        for k in range(10):
            a,b=pi*k/10,pi*(k+1)/10
            p,q=(xx+r*cos(a),spring+r*sin(a)),(xx+r*cos(b),spring+r*sin(b))
            g.front([p,q,(q[0],.99),(p[0],.99)],fy-.034,.127,'clay')
        arc(g,xx,fy-.12,spring,r,.060,.184)
        g.box(xx,fy+d*.60,.285,.435,.159,.048,'log')
        for s in (-1,1):
            g.box(xx+s*.154,fy+d*.60,.09,.043,.12,.20,'door')
    g.box(x,y,.962,w,d,.103,'terrace')
    roof_edge(g,x,y,1.045,w,d,.208)


def town(g):
    g.bevel_box(0,0,0,3.84,3.84,.102,'terrace',.060)
    walls(g,.456,.945,.098,2.438,1.54,1.382,.238)
    roof_edge(g,.456,.945,1.465,2.438,1.54,.247)
    for x in (-.37,.57,1.18):
        screen(g,x,.175,.805,.303,.373)
    arched_door(g,-.42,.174,.104,.48,.702)
    for y in (.51,1.35):
        screen(g,1.673,y,.74,.285,.38,1)
    tower(g)
    arcade(g)
    porch(g,-.958,-.487,1.033,1.32,1.24,.17,True)
    well(g,-1.08,-1.41,.101)
    for x in (-1.30,1.02):
        w=1.06 if x<0 else 1.62
        walls(g,x,-1.825,.10,w,.123,.224,.25)
        g.bevel_box(x,-1.825,.307,w+.033,.153,.047,'cap',.012)
    for s in (-1,1):
        walls(g,s*1.834,-.082,.10,.12,3.55,.211,.24,(1,3))
        g.bevel_box(s*1.834,-.082,.309,.153,3.55,.045,'cap',.011)
    for x,y,r,h,b in [(-1.51,-.33,.110,.293,False),(-.41,-.79,.105,.20,True),
                          (1.14,-.77,.146,.25,True),(.44,-.83,.089,.24,False),(-1.49,.16,.13,.33,False)]:
        vessel(g,x,y,.102,r,h,b)
    add_socket('SOCKET_RALLY',(-.2,-1.66,.13))
    add_socket('SOCKET_FIRE_01',(-.34,.38,1.84))


def house(g):
    g.bevel_box(0,0,0,1.90,1.90,.070,'terrace',.043)
    x,y=-.131,.154
    w,d=1.41,1.421
    fy=y-d/2
    walls(g,x,y,.068,w,d,.719,.172)
    roof_edge(g,x,y,.776,w,d,.167,True,stair_landing=True)
    arched_door(g,.350,fy,.068,.237,.49)
    screen(g,-.415,fy,.254,.435,.253)
    screen(g,x-w/2,.39,.244,.325,.282,3)
    walls(g,-.416,.498,.797,.782,.635,.519,.145)
    roof_edge(g,-.416,.498,1.304,.782,.635,.154,True)
    screen(g,-.423,.180,.918,.235,.265)
    screen(g,-.023,.497,.929,.225,.241,1)
    # Sleeping mat, rolled bolster and a privacy screen under the upper cane pergola.
    g.bevel_box(.262,.109,.799,.275,.342,.029,'ivory',.012)
    for i in range(9):
        g.box(.262,-.044+i*.037,.828,.268,.009,.004,'rug' if i%2 else 'reed')
    g.stick((.141,.223,.85),(.384,.223,.85),.061,'rug',n=12,squash=.83)
    for xx in (.084,.515):
        g.stick((xx,.283,.795),(xx,.283,1.191),.040,'palm',n=8)
    reed_shade(g,.279,.539,1.182,.53,.545)
    for i in range(16):
        yy=.329+i*.031
        g.stick((.528,yy,.814),(.529,yy,1.178),.019,'reed',n=6)
    for zz in (.85,1.07):
        g.stick((.533,.312,zz),(.533,.831,zz),.024,'log',n=8)
    porch(g,-.404,-.720,.671,.755,.35,.135)
    for j in range(12):
        y2=-.745+j*.124
        height=(j+1)*.0605
        g.bevel_box(.722,y2,.068,.265,.132,height,'cap',.010)
    # Outer sloping cheek with a stepped top and individual round weathered nosings.
    flank=Joinery()
    flank.front([(-.817,0),(.755,0),(.755,.836),(.655,.82),(-.817,.102)],-.031,.062,'brick')
    place(g,flank,.874,0,.068,pi/2)
    for xx,yy,zz,r,h,b in ((.437,-.759,.067,.07,.173,False),(.564,-.702,.067,.082,.238,False),
                             (-.712,-.762,.067,.081,.129,True),(.142,.579,.799,.082,.156,True),
                             (.404,.725,.799,.077,.169,False)):
        vessel(g,xx,yy,zz,r,h,b)
