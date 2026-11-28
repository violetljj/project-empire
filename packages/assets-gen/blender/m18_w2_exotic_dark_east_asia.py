"""A rammed-earth village hall and a woodcutter's cottage with hand-laid pan tiles."""

from math import ceil, cos, pi, sin, tau

from mathutils import Vector
from common_utils import add_socket
from gen_courts import terrace, tube


PAINT = {
    'ash': ('666761', 'shingle'), 'ash_lit': ('76766d', 'shingle'),
    'ash_dark': ('555754', 'shingle'), 'clayridge': ('b86849', 'masonry'),
    'earthwall': ('d6a66e', 'plaster'), 'rammed': ('bd8a5e', 'earth'),
    'cobble': ('aca497', 'stone'), 'cobble_lit': ('c6b9a1', 'stone'),
    'slab': ('c4b69a', 'masonry'), 'joint': ('7d776a', 'stone'),
    'chestnut': ('78543b', 'wood'), 'heartwood': ('58402f', 'wood'),
    'weathered': ('976f4d', 'wood'), 'cut': ('bf9567', 'wood'),
    'depth': ('3f342a', 'wood'), 'jar': ('9b6344', 'masonry'),
    'millet': ('c5a160', 'thatch'), 'cord': ('b69564', 'rope'),
    'team': ('ffffff', 'team'),
}


def patch(g, rings, mat, normal, caps=False):
    """Mesh an open row of profiles; orient by its centre facet, including eave end."""
    base, width = len(g.verts), len(rings[0])
    for row in rings:
        g.verts.extend(Vector(p) for p in row)
    a, b = rings[:2]
    flip = ((Vector(a[width//2])-Vector(a[width//2-1])).cross(
            Vector(b[width//2])-Vector(a[width//2]))).dot(Vector(normal)) < 0
    for r in range(len(rings)-1):
        for j in range(width-1):
            p = base+r*width+j
            f = (p, p+1, p+width+1, p+width)
            g.faces.append(f[::-1] if flip else f)
            g.materials.append(mat[r] if isinstance(mat, list) else mat)
    if caps:
        f = tuple(base+j for j in range(width))
        g.faces.append(f if flip else f[::-1])
        g.materials.append(mat[0] if isinstance(mat, list) else mat)


def roof(g, cx, cy, z, width, depth, rise, half_ridge, across, courses, angles, hip):
    """Barrel caps step over overlapping pan courses. Hip tiles cut into a red hip roll."""
    wx, wy = width/2, depth/2
    sweep = rise*.185 if hip else rise*.045
    radius = width/across*.315
    accents = ('ash', 'ash', 'ash_lit', 'ash', 'ash_dark', 'ash_lit', 'ash')

    def height(x, y, t):
        flare = (abs(x)/wx)**4 * (abs(y)/wy)**4 if hip else 0
        return z+rise*(.66*t+.34*t*t)+sweep*flare

    for end in ([False, True] if hip else [False]):
        span = wy if end else wx
        n = round(across*wy/wx) if end else across
        for side in (-1, 1):
            def point(u, t):
                x, y = ((side*(wx+(half_ridge-wx)*t), u) if end else
                        (u, side*wy*(1-t)))
                return cx+x, cy+y, height(x,y,t)

            def bound(t):
                return wy*(1-t) if end else wx+(half_ridge-wx)*t

            rings = []
            for j in range(9):
                t = j/8
                rings.append([point(bound(t)*i/5, t) for i in range(-5,6)])
            if end:
                # A single ridge-end vertex closes the triangular hip.
                tip = rings.pop()[0]
                edge = rings[-1]
                for a, b in zip(edge, edge[1:]):
                    verts = [Vector(p) for p in (a,b,tip)]
                    i = len(g.verts)
                    g.verts.extend(verts)
                    forward = (verts[1]-verts[0]).cross(verts[2]-verts[0]).z > 0
                    g.faces.append((i,i+1,i+2) if forward else (i,i+2,i+1))
                    g.materials.append('ash')
            patch(g,rings,'ash',(0,0,1))
            eave = [point(span*i/12,0) for i in range(-12,13)]
            tube(g,[(x,y,h-radius*.65) for x,y,h in eave],radius*1.09,'heartwood',6)
            for i in range(n):
                u = span*(2*(i+.5)/n-1)
                run = (1-abs(u)/wy if end else
                       min(1,(wx-abs(u))/(wx-half_ridge)) if hip else 1)
                steps = max(1,ceil(courses*run))
                rings, mats = [], []
                for j in range(steps):
                    start, stop = j/courses, min((j+1)/courses,run)
                    tag = accents[(i*11+j*13+(i*j)%9)%len(accents)]
                    for t, factor in ((start,1.12),(start+(stop-start)*.15,1.04)):
                        row = []
                        for k in range(angles+1):
                            a = pi*k/angles
                            p = point(u+cos(a)*radius*factor,t)
                            row.append((p[0],p[1],p[2]+sin(a)*radius*factor+.002))
                        rings.append(row)
                        mats.append(tag)
                row = []
                for k in range(angles+1):
                    a = pi*k/angles
                    p=point(u+cos(a)*radius,run)
                    row.append((p[0],p[1],p[2]+sin(a)*radius+.002))
                rings.append(row)
                patch(g,rings,mats,(0,0,1),True)
                p = point(u,0)
                a = (p[0],p[1],p[2]-.022)
                b = (a[0]+(.055*side if end else 0),a[1]+(0 if end else .055*side),a[2])
                g.stick(a,b,radius*1.42,'weathered',n=8)
    ridge = 'clayridge' if hip else 'ash_lit'
    rad = radius*(1.63 if hip else 1.38)
    for i in range(across//2):
        x0 = cx-half_ridge+2*half_ridge*i/(across//2)
        x1 = x0+2*half_ridge/(across//2)
        g.stick((x0,cy,z+rise+.018),(x1,cy,z+rise+.018),rad*2.15,ridge,rad*1.8,n=10)
    for s in (-1,1):
        x = cx+s*half_ridge
        tube(g,[(x-s*.04,cy,z+rise+.018),(x+s*.025,cy,z+rise+.03),
                (x+s*.04,cy,z+rise+(.084 if hip else .045))],rad*.94,ridge,8)
        if hip:
            for side in (-1,1):
                pts=[]
                for k in range(13):
                    t=k/12
                    xx, yy = s*(wx+(half_ridge-wx)*t), side*wy*(1-t)
                    pts.append((cx+xx,cy+yy,height(xx,yy,t)+rad*.6))
                for p,q in zip(pts,pts[1:]):
                    g.stick(p,q,rad*2,ridge,rad*1.73,n=10)
                xx,yy,hh=pts[0]
                tube(g,[(xx-s*.032,yy-side*.032,hh),(xx,yy,hh+.006),
                        (xx+s*.035,yy+side*.029,hh+.042),
                        (xx+s*.046,yy+side*.039,hh+.095)],rad*.83,ridge,8)


def blocks(g,x,y,z,width,depth,h,n,ny):
    terrace(g,x,y,z,width-.02,depth-.02,h,'joint')
    for side in (-1,1):
        for axis,span,count in ((0,width,n),(1,depth,ny)):
            for i in range(count):
                pos = (i+.5)/count*span-span/2
                offset = side*(depth/2-.035 if axis==0 else width/2-.035)
                w,d = (span/count-.007,.086) if axis==0 else (.086,span/count-.007)
                mat = 'cobble_lit' if (i*7+side)%5<2 else 'cobble'
                g.bevel_box(x+(pos if axis==0 else offset),y+(offset if axis==0 else pos),
                            z,w,d,h,mat,h*.20)


def cloth(g,x,y,top,w,h,split):
    """Dyed noren leaves hang from loops with a weighted, folded bottom hem."""
    g.stick((x-w*.56,y,top+.016),(x+w*.56,y,top+.016),w*.038,'weathered',n=9)
    gap = w*.012
    for k in range(split):
        left=x-w/2+k*w/split+gap/2
        rows=[]
        for j in range(7):
            t=j/6
            row=[]
            for m in range(9):
                u=m/8
                xx=left+(w/split-gap)*u
                bend=sin((u*1.32+k*.7)*tau)*w*.024*(.55+.45*t)
                row.append((xx+w*.014*t*sin(k*2.3),y+bend-h*.115*t,
                            top-h*t+h*.018*t*sin(k+u*3.5)))
            rows.append(row)
        patch(g,rows,'team',(0,-1,0))
        # Narrow tabs hang below the lower edge of the civic banners.
        if split>=4 and k%2==0:
            xx=left+w/split*.5
            g.box(xx,y-h*.112,top-h*1.09,w/split*.53,.011,h*.13,'team')


def jar(g,x,y,z,r,h):
    profile=[(0,.53),(.08,.68),(.32,.95),(.57,1),(.74,.84),(.84,.60),(.93,.54),
             (.95,.66),(1,.67),(1,.50),(.93,.47)]
    g.rings([[(x+r*s*cos(tau*i/16),y+r*s*sin(tau*i/16),z+h*t)
             for i in range(16)] for t,s in profile],'jar')
    g.pillar(x,y,z+h*.924,r*.47,r*.47,.001,'depth',16)


def logpile(g,x,y,z,r):
    for j in range(3):
        for i in range(4-j):
            cx=x+(i+(j/2)-1.5)*r*1.86
            cz=z+r+j*r*1.56
            front=y-r*2.5+r*.24*sin(i*7+j)
            g.stick((cx,front,cz),(cx,y+r*2.8,cz),2*r,'heartwood',n=10)
            g.stick((cx,front-.002,cz),(cx,front-.004,cz),1.7*r,'cut',n=10)


def post(g,x,y,z,h,w):
    g.bevel_box(x,y,z,w*1.45,w*1.45,w*.70,'cobble_lit',w*.13)
    g.pillar(x,y,z+w*.64,w*.51,w*.46,h-w*.64,'chestnut',12)


def lattice(g,x,y,z,w,h):
    g.box(x,y,z,w,.034,h,'depth')
    for side in (-1,1):
        g.box(x+side*w*.49,y-.024,z,w*.075,.032,h,'chestnut')
    for j in (0,.26,.78,1):
        g.box(x,y-.031,z+h*j,w,.034,w*.055,'weathered')
    for j in range(7):
        g.box(x+w*(j-3)/8,y-.025,z,w*.027,.03,h,'weathered')


def town(g):
    blocks(g,0,.11,0,3.62,3.14,.136,21,17)
    terrace(g,0,.11,.13,3.61,3.13,.19,'rammed')
    for z in (.181,.237,.292):
        terrace(g,0,.11,z,3.614,3.135,.012,'rammed')
    blocks(g,0,.11,.315,3.66,3.17,.083,22,18)
    terrace(g,0,.11,.392,3.61,3.12,.016,'slab')
    # Exposed court paving runs in staggered bonds and continues around the hall.
    for row in range(12):
        y=-1.285+row*.245
        for i in range(12):
            left=max(-1.735,-1.735+(i-(row%2)*.5)*.315)
            right=min(1.735,-1.735+(i+1-(row%2)*.5)*.315)
            if right-left>.06 and (y<-.46 or y>1.22 or abs((left+right)/2)>1.48):
                surface='slab' if (i+row*3)%7 else 'cobble_lit'
                g.box((left+right)/2,y,.407,right-left-.012,.234,.007,surface)
    for j in range(5):
        d=.47-j*.086
        g.bevel_box(0,-1.465-d/2,0,1.05,d,.08*(j+1),'slab',.015)
        for s in (-1,1):
            g.bevel_box(s*.56,-1.465-d+.045,.075*j,.088,.099,.104,'cobble',.012)
    # Screen the open centre bay with a shadowed threshold, bench, and rear lattice.
    for s in (-1,1):
        g.box(s*.972,.37,.405,.854,1.57,.91,'earthwall')
    g.box(0,1.098,.405,2.76,.14,.91,'earthwall')
    for x in (-1.39,-.53,.53,1.39):
        for y in (-.55,1.20):
            post(g,x,y,.404,.91,.14)
            for j in range(2):
                size=.18+j*.11
                g.bevel_box(x,y,1.253+j*.073,size,.16,.070,'weathered',.018)
                g.bevel_box(x,y,1.285+j*.073,.156,size+.025,.065,'chestnut',.018)
    for y in (-.55,1.2):
        g.box(0,y,1.402,3.24,.14,.083,'heartwood')
    g.box(0,1.2,.464,2.80,.11,.073,'chestnut')
    for s in (-1,1):
        g.box(s*1.39,.32,1.393,.14,2.11,.092,'chestnut')
        for yy in (.021,.71):
            g.box(s*1.398,yy,.41,.071,.064,.91,'chestnut')
        for z in (.47,1.20):
            g.box(s*1.39,.33,z,.11,1.72,.068,'chestnut')
            g.box(s*.955,-.445,z,.855,.13,.068,'chestnut')
        cloth(g,s*.976,-.636,1.245,.61,.52,6)
        # A back-facing standard makes rear views readable as well.
        g.box(s*.96,1.191,.66,.46,.025,.45,'team')
    for yy in (.02,.56):
        for xx in (-.24,.24):
            g.box(xx,yy,.405,.045,.045,.13,'heartwood')
        g.box(0,yy,.53,.57,.13,.04,'weathered')
    lattice(g,0,1.015,.5,.74,.64)
    ry, rz = .32,1.475
    roof(g,0,ry,rz,3.56,2.47,.69,.95,45,7,6,True)
    for side in (-1,1):
        for j in range(7):
            yy=-1.37+j*.48
            post(g,side*1.73,yy,.41,.24,.067)
        for z in (.486,.582):
            g.box(side*1.73,.065,z,.042,2.94,.032,'weathered')
            for yy in (-1.37,1.51):
                g.box(side*1.24,yy,z,.96,.042,.032,'weathered')
        for xx in (.74,1.25):
            for yy in (-1.37,1.51):
                post(g,side*xx,yy,.406,.237,.067)
    jar(g,1.27,-.90,.41,.125,.25)
    jar(g,1.022,-.94,.41,.09,.19)
    logpile(g,-1.18,-.92,.41,.071)
    add_socket('SOCKET_RALLY',(0,-1.83,.10))
    add_socket('SOCKET_FIRE_01',(0,ry,rz+.55))


def house(g):
    blocks(g,.16,.19,0,1.44,1.02,.129,12,8)
    g.box(.16,.19,.127,1.39,.97,.72,'earthwall')
    for s in (-1,1):
        for z in (.155,.328,.795):
            g.box(.16,.19+s*.499,z,1.42,.048,.042,'chestnut')
            g.box(.16+s*.703,.19,z,.052,1,.042,'chestnut')
        for x in (-.53,-.22,.25,.85):
            post(g,x,.19+s*.506,.007,.883,.067)
        post(g,.16+s*.707,.19,.005,.87,.065)
        # The open timber triangles of the gables are visible from the sides.
        xx=.16+s*.702
        g.rings([[(xx-s*d, yy, zz) for yy,zz in ((-.315,.832),(.695,.832),(.19,1.14))]
                 for d in (.025,.051)],'depth')
        for j in range(-5,6):
            yy=.19+j*.07
            high=.299*(1-abs(j)/6)
            g.box(xx,yy,.838,.036,.018,high+.016,'weathered')
        for j in (1,2):
            g.box(xx,.19,.829+j*.085,.033,.756-j*.190,.017,'weathered')
        for q in (-1,1):
            g.stick((xx,.19+q*.53,.828),(xx,.19,1.15),.056,'chestnut')
    for j in range(14):
        g.box(-.526+j*.104,-.47,.112,.10,.33,.038,'weathered')
    g.box(-.204,-.341,.15,.36,.035,.61,'depth')
    cloth(g,-.21,-.395,.775,.39,.469,2)
    lattice(g,.407,-.328,.41,.242,.294)
    roof(g,.16,.19,.866,1.53,1.2,.388,.765,31,10,6,False)
    for j in range(3):
        g.box(-.20,-.74+.057*j,.006,.36,.067,.045*(j+1),'weathered')
    # Left-front lean-to shares the wall plate and shelters a real stack of logs.
    for x in (-.91,-.495):
        post(g,x,-.645,.003,.579,.065)
        g.stick((x,-.66,.562),(x,.16,.763),.064,'chestnut')
    x0,x1=-.955,-.46
    patch(g,[[(x,-.707,.574) for x in (x0,x1)],
             [(x,.182,.806) for x in (x0,x1)]],'heartwood',(0,0,1))
    for i in range(13):
        xx=x0+(x1-x0)*(i+.5)/13
        g.stick((xx,-.707,.566),(xx,.182,.798),.046,'ash_dark',n=8)
        for j in range(7):
            p=-.707+.889*j/7
            h=.59+.232*j/7
            g.stick((xx,p,h),(xx,p+.128,h+.034),.030,'ash_lit' if (j+i)%5==1 else 'ash',
                    .024,n=8)
    logpile(g,-.735,-.485,.075,.049)
    for x in (-.910,-.565):
        g.box(x,-.485,.04,.044,.32,.044,'weathered')
    jar(g,.173,-.514,.15,.074,.161)
    jar(g,.324,-.492,.15,.071,.183)
    for xx in (.454,.812):
        for d in (-1,1):
            g.stick((xx,-.52+d*.052,.145),(xx,-.52,.452),.023,'weathered')
    g.stick((.412,-.52,.435),(.853,-.52,.435),.027,'cut',n=8)
    for j in range(6):
        x=.493+j*.048
        for i in (-1,0,1):
            g.stick((x+i*.021,-.52,.30+.012*cos(j*3)),
                    (x,-.52,.43),.014,'millet',.005,n=6)
        g.box(x,-.522,.387,.026,.023,.009,'cord')
