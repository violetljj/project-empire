"""The imperial treasury: a copper cupola, porphyry portico and paired solar doors."""
from math import cos, pi, sin, sqrt, tau

from building_craft import Joinery
from royal_masonry import clipped, place, spun


PAINT = {
    'joint': ('938470', 'masonry'), 'travertine': ('d9c5a2', 'stone'),
    'honeyash': ('d2b992', 'stone'), 'lightash': ('e4d5b8', 'stone'),
    'vein': ('e8d8bc', 'marble'), 'rose': ('904e46', 'porphyry'),
    'copper': ('b3704d', 'bronze'), 'brightcu': ('ca845c', 'bronze'),
    'agedcu': ('996043', 'bronze'), 'verdigris': ('638679', 'bronze'),
    'deepgreen': ('486960', 'bronze'), 'seam': ('987158', 'bronze'),
    'vaultoak': ('6c4b2f', 'wood'), 'bronzedoor': ('89673d', 'bronze'),
    'blackened': ('423e37', 'cast_iron'), 'bronzelight': ('e1ae56', 'gilt_bronze'),
    'bullion': ('edc171', 'gold'),
}
STONE = ('travertine', 'honeyash', 'travertine', 'lightash', 'travertine')


def ashlar(g, width, y, z0, z1, rows, cols):
    """Laid in broken bond, with a shallow hand-cut arris on each visible block."""
    step = width / cols
    course = (z1 - z0) / rows
    for row in range(rows):
        cuts = [-width / 2]
        cuts += [cuts[0] + step * (i + (0.5 if row % 2 else 1))
                 for i in range(cols) if i + (0.5 if row % 2 else 1) < cols]
        cuts.append(width / 2)
        for col, (a, b) in enumerate(zip(cuts, cuts[1:])):
            bottom = z0 + row*course + .002
            top = bottom + course - .004
            outlines = []
            for inset, depth in ((0, y+.016), (0, y-.017), (.007, y-.024)):
                l, r = a+.002+inset, b-.002-inset
                low, high = bottom+inset, top-inset
                outlines.append([(l,depth,low),(r,depth,low),(r,depth,high),(l,depth,high)])
            g.rings(outlines, STONE[(row*3+col*2) % len(STONE)])


def arch_panel(g, x, y, z, r, jamb, depth, bars=True):
    """Recessed roundhead with cut voussoirs and a scalloped wrought grille."""
    spring = z+jamb
    def pt(t, radius):
        return (x+radius*cos(t), spring+radius*sin(t))
    edge = [(x-r,z),(x+r,z)] + [pt(i*pi/12, r) for i in range(13)]
    g.front(edge, y, depth, 'blackened' if bars else 'vaultoak')
    trim = r*.18
    stones = 7 if r < .07 else 11
    for i in range(stones):
        a, b = pi*i/stones+.009, pi*(i+1)/stones-.009
        g.front([pt(a,r),pt(b,r),pt(b,r+trim),pt(a,r+trim)], y-.021, .034,
                'vein' if i%3 else 'lightash')
    for side in (-1, 1):
        g.box(x+side*(r+trim/2),y-.002,z,trim,.046,jamb,'vein')
        g.bevel_box(x+side*(r+trim/2),y-.005,spring-.021,trim*1.5,.06,.030,'bronzelight',.004)
    if not bars:
        return
    def inlay(x1,z1,x2,z2):
        # A hammered grille on a dark backing only exposes its outward face.
        dx, dz = x2-x1, z2-z1
        k = .0035 / sqrt(dx*dx+dz*dz)
        nx, nz = -dz*k, dx*k
        pts = [(x1+nx,y-.014,z1+nz),(x1-nx,y-.014,z1-nz),
               (x2-nx,y-.014,z2-nz),(x2+nx,y-.014,z2+nz)]
        g.solid(pts,[(0,1,2,3)],'bronzelight')
    for i in range(-2,3):
        dx = i*r/3
        inlay(x+dx,z,x+dx,spring+sqrt(r*r-dx*dx))
    for h in range(3):
        level = z+jamb*(.10+.28*h)
        for i in range(6):
            a=x-r+i*r/3
            inlay(a,level,a+r/6,level+r*.28)
            inlay(a+r/6,level+r*.28,a+r/3,level)


def sun(g,x,y,z,r):
    g.stick((x,y+.006,z),(x,y-.010,z),r*.79,'bullion',n=16)
    for k in range(16):
        a=tau*k/16
        def pt(rad,off=0):
            return (x+rad*cos(a+off), z+rad*sin(a+off))
        g.front([pt(.37*r,-.19),pt(r if k%2==0 else r*.80,.035),
                 pt(.37*r,.19)],y-.006,.012,'bronzelight')


def banner(g,x,y,z,w,h):
    cloth = [(-.5,0),(.5,0),(.49,-1),(0,-.78),(-.49,-1)]
    for s,dy,tag in ((1,0,'bronzelight'),(.91,-.009,'team')):
        g.front([(x+a*w*s,z-.008+b*h*s) for a,b in cloth],y+dy,.014,tag)
    g.stick((x-w*.65,y-.012,z+.012),(x+w*.65,y-.012,z+.012),.023,'bronzelight',n=8)
    sun(g,x,y-.021,z-h*.37,w*.35)


def porch(g):
    for j in range(4):
        g.bevel_box(0,-1.225+.043*j,.048*j,1.12-.035*j,.37,.055,'travertine',.012)
    arch_panel(g,0,-1.172,.19,.304,.52,.08,False)
    for i in range(8):
        x=-.302+(i+.5)*.0755
        h=.52+sqrt(.304**2-x*x)
        g.box(x,-1.183,.19,.073,.024,h-.009,'vaultoak' if i%3 else 'bronzedoor')
    for x in (-.294,0,.294):
        g.box(x,-1.209,.20,.024,.021,.55 if x else .81,'bronzelight')
    for z in (.23,.47,.72):
        g.box(0,-1.212,z,.59,.021,.024,'bronzedoor')
        for i in range(8):
            x=-.26+i*.074
            g.stick((x,-1.229,z+.012),(x,-1.241,z+.012),.014,'bullion',n=8)
    sun(g,0,-1.237,.76,.196)
    for sign in (-1,1):
        for d in (.415,.527):
            x=sign*d
            clipped(g,x,-1.09,.02,.174,.238,.27,'travertine',.014)
            profile=[(.27,.085),(.295,.091),(.320,.066),(.36,.062),(.42,.054),
                     (1.04,.049),(1.065,.062),(1.09,.074),(1.12,.064),(1.15,.09)]
            spun(g,x,-1.12,profile,16,['vein','bullion','bronzelight','rose','rose',
                                        'rose','bullion','bronzelight','bullion'])
        g.bevel_box(sign*.465,-1.105,1.14,.265,.26,.080,'vein',.014)
    for y,tri,tag in ((-1.207,[(-.665,1.24),(.665,1.24),(0,1.49)],'vein'),
                      (-1.221,[(-.52,1.265),(.52,1.265),(0,1.446)],'honeyash')):
        g.front(tri,y,.25,tag)
    for sign in (-1,1):
        eave, ridge = (sign*.68,1.252), (0,1.504)
        g.front([eave,ridge,(0,1.520),(sign*.68,1.270)],-1.233,.268,'verdigris')
        g.stick((0,-1.242,1.513),(sign*.68,-1.242,1.258),.024,'copper')
    for i in (-1,0,1):
        arch_panel(g,i*.097,-1.238,1.26,.034,.069 if i==0 else .04,.02,False)


def hip(g,x,y,z0,width,top,rise,courses):
    """Four patinated standing-seam pitches, mitred at the hips."""
    def p(side,u,v,lift=0):
        radius=(width*(1-v)+top*v)/2
        a=side*pi/2
        return (x+radius*(u*cos(a)+sin(a)), y+radius*(u*sin(a)-cos(a)), z0+v*rise+lift)
    for side in range(4):
        for row in range(courses):
            v0,v1=row/courses,(row+1)/courses
            ns=max(2,round((6 if width>1 else 3)*(1-v0)+2*v0))
            for col in range(ns):
                u0,u1=-1+2*col/ns,-1+2*(col+1)/ns
                points=[p(side,u0,v0),p(side,u1,v0),p(side,u1,v1),p(side,u0,v1)]
                g.solid(points, [(0,1,2,3)], 'verdigris' if (col+row+side)%4 else 'deepgreen')
                g.stick(p(side,u0,v0,.004),p(side,u0,v1,.004),.011,'seam',n=3)
            g.stick(p(side,-1,v0,.005),p(side,1,v0,.005),.015,'seam',n=3)
        g.stick(p(side,-1,0,.008),p(side,-1,1,.008),.021,'copper')
        g.stick(p(side,-1,0),p(side,1,0),.023,'copper')


def tower(g,x,y):
    t=Joinery()
    clipped(t,0,0,.022,.38,.38,1.47,'joint',.022)
    for side in range(4):
        wall=Joinery()
        ashlar(wall,.367,-.188,.09,1.095,7,2)
        arch_panel(wall,0,-.208,1.175,.055,.105,.045)
        place(t,wall,0,0,yaw=side*pi/2)
    for level,w,h in ((.03,.415,.064),(.38,.39,.043),(1.092,.412,.068),(1.453,.42,.063)):
        clipped(t,0,0,level,w,w,h,'vein',.018)
    hip(t,0,0,1.516,.453,.064,.245,4)
    spun(t,0,0,[(1.758,.029),(1.787,.041),(1.807,.021),(1.851,.005)],10,
         ['bronzelight','bullion','bullion'])
    place(g,t,x,y)


def cupola(g):
    phase=pi/8
    spun(g,0,0,[(1.45,.772),(1.48,.794),(1.51,.764),(1.83,.764),(1.87,.808)],8,
         ['vein','copper','travertine','vein'],phase)
    for side in range(8):
        a=side*tau/8
        wall=Joinery()
        arch_panel(wall,0,-.011,1.498,.168,.152,.05)
        for sign in (-1,1):
            wall.bevel_box(sign*.252,-.01,1.49,.074,.075,.341,'vein',.009)
        place(g,wall,.764*cos(pi/8)*sin(a),-.764*cos(pi/8)*cos(a),yaw=a)
    # Eight straight-sided gores, gently bowed from cornice to lantern.
    levels=[(1.859,.808),(1.958,.754),(2.049,.685),(2.14,.593),(2.214,.487),
            (2.264,.369),(2.299,.223)]
    def meridian(k,r,z):
        a=phase+tau*k/8
        return (cos(a)*r,sin(a)*r,z)
    def edge(k,r,z,t):
        p,q=meridian(k,r,z),meridian(k+1,r,z)
        return tuple(a*(1-t)+b*t for a,b in zip(p,q))
    for side in range(8):
        for row,((z,r),(zz,rr)) in enumerate(zip(levels,levels[1:])):
            for col in range(3):
                u,v=col/3,(col+1)/3
                points=[edge(side,r,z,u),edge(side,r,z,v),edge(side,rr,zz,v),edge(side,rr,zz,u)]
                g.solid(points, [(0,1,2,3)],
                        ('copper','brightcu','copper','agedcu')[(side+row*2+col)%4])
                g.stick(points[0],points[3],.019 if col==0 else .009,'seam',n=6)
                g.stick(points[0],points[1],.009,'seam')
            x,y,_=meridian(side,r,z)
            g.pillar(x,y,z+.005,.013,.007,.012,'bullion',8)
    spun(g,0,0,[(2.286,.178),(2.310,.178),(2.329,.15),(2.35,.143)],16,
         ['bullion','bronzelight','bullion'])
    for side in range(8):
        a=side*tau/8
        x,y=.113*cos(a),.113*sin(a)
        spun(g,x,y,[(2.345,.022),(2.365,.024),(2.381,.016),(2.478,.014),(2.493,.024)],10,
             ['bullion','bronzelight','bronzelight','bullion'])
    spun(g,0,0,[(2.489,.153),(2.510,.16),(2.529,.129),(2.596,.080),(2.609,.066)],16,
         ['bronzelight','bullion','bronzelight','bullion'])
    for side in range(8):
        a=side*tau/8
        arc=[(.061,2.614),(.086,2.638),(.100,2.664),(.092,2.682),(.071,2.686),(.053,2.677)]
        for (r,z),(rr,zz) in zip(arc,arc[1:]):
            g.stick((r*cos(a),r*sin(a),z),(rr*cos(a),rr*sin(a),zz),.011,'bullion',n=6)
    spun(g,0,0,[(2.598,.059),(2.62,.066),(2.629,.052),(2.641,.021),(2.684,.012),
                 (2.698,.023),(2.731,.003)],12,['bullion','bronzelight','bullion','bullion','bronzelight','bullion'])


def treasury_vault(g):
    clipped(g,0,0,0,2.20,2.13,.09,'honeyash',.035)
    clipped(g,0,0,.084,2.105,2.045,1.145,'joint',.025)
    for side in range(4):
        a=side*pi/2
        wall=Joinery()
        ashlar(wall,2.04,0,.088,1.215,9,8)
        for z,h in ((.114,.047),(.38,.045),(1.135,.045),(1.215,.062)):
            wall.bevel_box(0,-.002,z,2.13,.090,h,'vein',.008)
        if side:
            for x in (-.41,0,.41):
                arch_panel(wall,x,-.047,.424,.136,.307,.048)
            banner(wall,0,-.084,1.11,.265,.65)
        else:
            for x in (-.93,.93):
                banner(wall,x,-.151,1.12,.295,.72)
        r=1.028 if side%2==0 else 1.059
        place(g,wall,r*sin(a),-r*cos(a),yaw=a)
    hip(g,0,0,1.249,2.19,1.11,.30,3)
    for x in (-.93,.93):
        for y in (-.923,.923):
            tower(g,x,y)
    porch(g)
    cupola(g)
