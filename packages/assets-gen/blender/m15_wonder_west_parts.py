"""Imperial Sophia and the guild orrery: geometry in final tile units."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from mathutils import Vector
from royal_masonry import clipped, crest_banner as stone_crest, place, spun


COLORS = {
    'bMortar': ('a98472', 'masonry'), 'bBrick': ('b4664f', 'masonry'),
    'bClay': ('c17f62', 'stone'), 'bMilk': ('ebd7b3', 'marble'),
    'bMarble': ('fff0c9', 'marble'), 'bWine': ('96556d', 'porphyry'),
    'bPlum': ('633f59', 'porphyry'), 'bTile': ('795977', 'glazed_tile'),
    'bDusky': ('554965', 'glazed_tile'), 'bLeaf': ('e4af5d', 'gilt_bronze'),
    'bHoney': ('edc474', 'glazed_tile'), 'bLight': ('ffdf95', 'glazed_tile'),
    'bShadow': ('554452', 'stone'), 'bDoor': ('794d36', 'wood'),
    'bPave': ('bb9c81', 'stone'), 'bInk': ('534857', 'stone'),
    'bAzure': ('364f81', 'glazed_tile'),
    'fBasalt': ('514b4b', 'granite'), 'fBrick': ('985638', 'masonry'),
    'fSand': ('ba8359', 'stone'), 'fIron': ('566471', 'cast_iron'),
    'fEdge': ('929a99', 'cast_iron'), 'fRivet': ('b6a381', 'gilt_bronze'),
    'fBrass': ('f1c16d', 'gilt_bronze'), 'fCopper': ('ce8956', 'bronze'),
    'fJade': ('577774', 'glazed_tile'), 'fOcean': ('435d62', 'glazed_tile'),
    'fLapis': ('324e63', 'glazed_tile'), 'fDial': ('ece1b9', 'marble'),
    'fBlack': ('343a40', 'stone'), 'brass': ('edd083', 'gilt_bronze'),
}


def crest_banner(g, *args):
    """Keep warps and gold embroidery together when the exporter skins the brocade."""
    start = len(g.materials)
    stone_crest(g, *args)
    start = g.materials.index('team', start)
    for i in range(start, len(g.materials)):
        g.materials[i] = 'silk:' + g.materials[i]


def strip(g, loops, color):
    """Join open surface rows without generating hidden inner walls."""
    n = len(loops[0])
    start = len(g.verts)
    g.verts.extend(Vector(v) for row in loops for v in row)
    for j in range(len(loops)-1):
        for i in range(n-1):
            a = start+j*n+i
            g.faces.append((a, a+1, a+n+1, a+n))
            g.materials.append(color)

def arc(g, x, y, z, rx, rz, band, depth, colors, steps, a0=0, span=pi):
    """Mortared arch or dial rim, anchored in the XZ facade plane."""
    for i in range(steps):
        a, b = a0+span*i/steps, a0+span*(i+1)/steps
        profile = [(x+(rx+w)*cos(t), z+(rz+w)*sin(t))
                   for t,w in ((a,0),(b,0),(b,band),(a,band))]
        g.front(profile, y, depth, colors[i % len(colors)])

def arched_panel(g, x, y, z, w, h, color, trim, light):
    r = w/2
    spring = z+h-r
    shell = [(x-r,z),(x+r,z)] + [(x+r*cos(i*pi/10),spring+r*sin(i*pi/10)) for i in range(11)]
    g.front(shell,y,.03,color)
    arc(g,x,y-.025,spring,r,r,w*.092,.060,trim,9)
    for side in (-1,1):
        g.box(x+side*r,y-.002,z,w*.093,.054,h-r,trim[0])
    if light:
        g.box(x,y-.032,z,w*.058,.026,h,trim[0])
        g.box(x,y-.030,spring-.018,w,.023,.035,trim[0])

def terrace(g, flags, plinth, cap):
    clipped(g,0,0,0,6.96,6.96,.12,plinth,.34)
    clipped(g,0,0,.12,6.84,6.84,.07,cap,.32)
    # Broad paving slabs, with dark mortar visible as narrow staggered joints.
    for row in range(13):
        for col in range(13):
            x,y=(col-6)*.506,(row-6)*.506
            if abs(x)<2.30 and abs(y)<2.02: continue
            g.box(x,y,.19,.50,.50,.016,flags[(col+row*2)%len(flags)])

def canopy(g,x,y,z,rx,ry,h,colors,rib,n,rows=9,start=0,span=tau):
    # Each gore is gently fluted under its raised meridian seam.
    for i in range(n):
        a=start+span*i/n
        def point(u,v,lift=0):
            b=a+span*u/n
            t=(pi*.493)*v
            f=1+.021*sin(pi*u)
            return (x+(rx+lift)*cos(t)*cos(b)*f, y+(ry+lift)*cos(t)*sin(b)*f,
                    z+(h+lift)*sin(t)+lift*.30)
        strip(g,[[point(u/3,j/rows) for u in range(4)] for j in range(rows+1)],
              colors[i % len(colors)])
        strip(g,[[point(u,j/rows,rx*.010 if u==0 else .003) for u in (-.075,0,.075)]
                 for j in range(rows+1)],rib)
        if colors[0]=='bHoney':
            for j in range(1,rows):
                strip(g,[[point(u/4,j/rows+v,.006) for u in range(5)] for v in (-.006,.006)],rib)
    g.pillar(x,y,z+h-.007,min(rx,ry)*.037,.012,.045,rib,12)

def byz_drum(g,x,y,base,r,h,n,panes):
    spun(g,x,y,[(base,r*.98),(base+.05,r*1.035),(base+h-.085,r*.99),
                (base+h-.035,r*1.055),(base+h,r*1.06)],n,
         ['bMarble','bMortar','bMilk','bLeaf'],pi/n)
    w=2*r*sin(pi/n)*.56
    for i in range(n):
        angle=tau*i/n
        window=Joinery()
        if i%2==0:
            window.bevel_box(0,0,h-.065,w*.60,.068,.068,'bLight',.009)
        if panes:
            arched_panel(window,0,0,.025,w,h*.80,'amber',['bMilk','bMarble'],True)
            for side in (-1,1):
                tip=(side*w*.40,-.036,h*.43)
                for level in (.13,.72):
                    window.stick((0,-.036,h*level),tip,.016,'bLeaf',n=5)
        else:
            window.box(0,0,.024,w*.68,.043,h*.67,'bDusky')
        rr=r*cos(pi/n)
        place(g,window,x+rr*sin(angle),y-rr*cos(angle),base,angle)

def eagle(g, x, y, z):
    for s in (-1,1):
        wing=[(.015,.16),(.09,.24),(.37,.42),(.48,.65),(.46,.32),
              (.38,.18),(.47,.24),(.39,.09),(.23,.05),(.30,.045),(.23,-.04),(.055,.055)]
        g.front([(x+s*u,z+v) for u,v in wing],y-.034,.073,'bLeaf')
        neck=[(.01,.12),(.105,.28),(.12,.39),(.24,.37),(.19,.44),
              (.10,.47),(.044,.425),(.056,.31),(-.02,.23)]
        g.front([(x+s*u,z+v) for u,v in neck],y-.049,.090,'bLight')
        for i in range(3):
            g.stick((x+s*(.08+i*.047),y-.046,z+.14),(x+s*(.31+i*.043),y-.046,z+.31+i*.09),
                    .025,'bHoney',.006,5)
    g.front([(x-.052,z+.22),(x+.052,z+.22),(x+.076,z+.09),(x,z-.055),(x-.076,z+.09)],
            y-.077,.092,'bHoney')


def byzantine(g):
    terrace(g,['bPave','bPave','bMilk'],'bInk','bMortar')
    for i in range(4):
        clipped(g,0,.17,.205+i*.075,5.91-i*.18,4.93-i*.16,.078,'bMilk' if i%2 else 'bMortar',.18)
    for j in range(13):
        h=.135
        clipped(g,0,.20,.505+j*h,4.62,4.07,h+.001,'bBrick' if j%3 else 'bMilk',.10)
    clipped(g,0,.20,2.26,4.78,4.23,.15,'bMarble')
    # Four massive arches and their concave transition into the circular drum.
    for i in range(4):
        a=tau*i/4
        screen=Joinery()
        arc(screen,0,-.18,2.17,1.36,.95,.15,.31,['bMilk','bMarble','bMilk','bClay'],19)
        for x in (-1.47,1.47):
            clipped(screen,x,0,1.97,.32,.43,.53,'bMilk')
        for k in range(-3,4):
            top=.88*(max(0,1-(k*.264/1.35)**2)**.5)
            arched_panel(screen,k*.292,-.034,2.38,.19,max(.23,top-.15),'amber',['bWine'],False)
        place(g,screen,1.49*sin(a),.20-1.49*cos(a),0,a)
    n=48
    loops=[]
    for j in range(6):
        t=j/5
        loop=[]
        for i in range(n+1):
            a=tau*i/n
            cosine,sine=cos(a),sin(a)
            square=1.5/max(abs(cosine),abs(sine))
            r=(1-t)*square+t*1.57
            corner=min(abs(sine),abs(cosine))**2*2
            loop.append((r*cosine,.2+r*sine,2.93-.69*corner*(1-t)**2+.35*t))
        loops.append(loop)
    strip(g,loops,'bMilk')
    byz_drum(g,0,.20,3.25,1.63,.55,40,True)
    canopy(g,0,.2,3.80,1.78,1.78,1.20,['bHoney','bHoney','bLight','bHoney'],'bLeaf',40,12)
    spun(g,0,.2,[(4.97,.16),(5.06,.115),(5.12,.085),(5.25,.047)],16,['bLeaf','bLight','bLeaf'])
    eagle(g,0,.20,5.24)
    for side in (-1,1):
        # The half shells grow directly out of the crossing at the ends of the transept.
        x=side*1.67
        byz_drum(g,x,.20,2.13,1.22,.34,24,False)
        canopy(g,x,.20,2.47,1.41,1.30,.84,['bHoney','bLight','bHoney'],'bLeaf',18,8,
               -pi/2 if side>0 else pi/2,pi)
        for back in (-1,1):
            x,y=side*1.91,.20+back*1.44
            byz_drum(g,x,y,1.95,.69,.38,16,True)
            canopy(g,x,y,2.33,.77,.77,.66,['bTile','bDusky','bTile'],'bHoney',16,7)
            spun(g,x,y,[(2.96,.081),(3.02,.065),(3.13,.022)],10,['bLeaf','bHoney'])
    for side in (-1,1):
        sidewall=Joinery()
        for k in range(5):
            arched_panel(sidewall,(k-2)*.69,-.011,.87,.40,.93,'bShadow',['bMilk','bClay'],True)
        place(g,sidewall,side*2.314,.2,0,side*pi/2)
    for back in (-1,1):
        p=Joinery()
        for k in range(6):
            x=(k-2.5)*.73
            spun(p,x,-.53,[(.51,.165),(.57,.172),(.63,.132),(.69,.113),(1.41,.099),
                            (1.47,.130),(1.51,.163),(1.56,.166)],12,
                 ['bMilk','bMarble','bLeaf','bWine','bLeaf','bWine','bMarble'])
            for j in range(12):
                a=j*tau/12
                for tier in range(2):
                    b=a+tier*pi/12
                    loops=[[(x+(r+d*cos(t*tau/6))*cos(b)-w*sin(t*tau/6)*sin(b),
                             -.53+(r+d*cos(t*tau/6))*sin(b)+w*sin(t*tau/6)*cos(b),h+.044*tier)
                            for t in range(6)] for h,r,d,w in ((1.39,.100,.008,.014),(1.44,.138,.014,.029),(1.48,.157,.007,.006))]
                    p.rings(loops,'bMilk' if tier else 'bLight')
        for k in range(5):
            x=(k-2)*.73
            arc(p,x,-.64,1.55,.286,.31,.106,.24,['bMilk','bMarble','bClay','bMarble'],11)
            arched_panel(p,x,-.036,.53,.50,1.12,'bDoor' if k==2 else 'bShadow',['bMilk','bClay'],False)
        clipped(p,0,-.20,1.94,4.24,1.03,.109,'bMarble')
        clipped(p,0,-.21,2.045,4.29,1.08,.070,'bTile')
        if back<0:
            # Polychrome mosaic tympanum below the crossing's glowing drum.
            p.front([(-2.19,2.10),(2.19,2.10),(0,2.96)],-.72,1.03,'bClay')
            p.front([(-2.04,2.135),(2.04,2.135),(0,2.87)],-.73,.033,'bAzure')
            for s in (-1,1):
                p.stick((0,-.75,2.925),(s*2.19,-.75,2.10),.071,'bMarble',n=6)
                p.stick((0,-.766,2.855),(s*1.98,-.766,2.135),.030,'bLeaf',n=5)
            for j in range(-4,5):
                x=j*.34
                h=.32*(1-.19*abs(j))
                z=2.17+h
                for ray in range(8):
                    a=ray*tau/8
                    corners=[(0,.98),(-.19,.45),(0,.21),(.19,.45)]
                    p.front([(x+(dx*cos(a)+dy*sin(a))*h,z+(dy*cos(a)-dx*sin(a))*h)
                             for dx,dy in corners],-.755,.015,'bLight')
        for k in range(-2,3) if back<0 else (-2,2):
            crest_banner(p,k*.73,-.71,1.86,.35 if k else .47,.79 if k else 1.04)
        place(g,p,0,.20+back*2.027,0,0 if back<0 else pi)
        for j in range(5):
            g.box(0,.20+back*(2.69+.088*j),.20,2.28,.19,.305-j*.055,'bMilk')

def gear(g,x,y,z,r,teeth,body,rim,spokes):
    """A pierced, extruded wheel with a genuine toothed outline and spokes."""
    arc(g,x,y,z,r*.74,r*.74,r*.21,.11,[body],teeth,0,tau)
    for j in range(teeth):
        t=j*tau/teeth
        pts=[(x+r*s*cos(t+tau*f/teeth),z+r*s*sin(t+tau*f/teeth))
             for f,s in ((-.40,.937),(-.26,1.047),(.24,1.047),(.40,.937))]
        g.front(pts,y+.012,.087,rim)
        if r>.25 or j%2==0:
            g.stick((x+.86*r*cos(t),y-.020,z+.86*r*sin(t)),(x+.86*r*cos(t),y+.005,z+.86*r*sin(t)),r*.057,'fRivet',n=8)
    for j in range(spokes):
        a=j*tau/spokes
        g.stick((x,y+.055,z),(x+.8*r*cos(a),y+.055,z+.8*r*sin(a)),r*.093,body,n=6)
    g.stick((x,y-.027,z),(x,y+.18,z),r*.26,rim,n=16)

def dial(g,r):
    # Zodiac dial in midnight enamel, an open escapement and a chapter ring.
    g.stick((0,.075,0),(0,.17,0),2.08*r,'fIron',n=48)
    g.stick((0,.015,0),(0,.08,0),1.96*r,'fLapis',n=48)
    arc(g,0,-.011,0,r*.71,r*.71,r*.145,.045,['fLapis'],48,0,tau)
    gear(g,0,-.066,0,r,48,'fBrass','fCopper',8)
    for j in range(24):
        a=tau*j/24
        inner=(.75 if j%2 else .715)*r
        g.stick((inner*cos(a),-.079,inner*sin(a)),(.833*r*cos(a),-.079,.833*r*sin(a)),
                r*(.016 if j%2 else .031),'fDial',n=4)
    # The moon on its offset orbit balances the twelve rays of the central sun.
    arc(g,r*.27,-.132,-r*.18,r*.25,r*.25,r*.015,.025,['fBrass'],28,0,tau)
    g.stick((r*.42,-.157,-r*.37),(r*.42,-.126,-r*.37),r*.19,'fDial',n=18)
    for j in range(12):
        a=tau*j/12
        g.stick((.076*r*cos(a),-.159,.076*r*sin(a)),(.215*r*cos(a),-.159,.215*r*sin(a)),
                .047*r,'fBrass',.006*r,5)
    for u,v,s in [(-.27,.10,.30),(.16,-.13,.24),(.19,.23,.15)]:
        gear(g,u*r,-.105,v*r,s*r,16,'fCopper','fBrass',5)
    for a,l,w in ((1.09,.76,.045),(2.71,.51,.062)):
        g.stick((-.13*r*cos(a),-.18,-.13*r*sin(a)),(l*r*cos(a),-.18,l*r*sin(a)),
                r*w*1.75,'fDial',r*w*.25,5)
    g.stick((0,-.199,0),(0,-.149,0),r*.13,'fBrass',n=14)

def chimney(g,x,y,z):
    section=[(0,.56),(.12,.61),(.29,.60),(.47,.47),(1.45,.40),(1.51,.43),(1.58,.41),
             (2.02,.30),(2.11,.32),(2.19,.29),(3.26,.235),(3.32,.31),(3.43,.31),(3.49,.26)]
    spun(g,x,y,[(z+h,r) for h,r in section],20,
         ['fEdge','fIron','fCopper','fBlack','fRivet','fIron','fIron','fSand','fIron',
          'fIron','fBrass','fIron','fEdge'])
    g.pillar(x,y,z+3.487,.220,.22,.008,'fBlack',20)
    for i in range(12):
        a=tau*i/12
        grille=Joinery()
        grille.box(0,0,.49,.119,.050,.61,'amber')
        place(g,grille,x+.44*sin(a),y-.44*cos(a),z,a)
        g.stick((x+.46*cos(a),y+.46*sin(a),z+.36),(x+.398*cos(a),y+.398*sin(a),z+1.46),
                .064,'fIron',.030,5)


def ironforge(g):
    terrace(g,['fBasalt','fBasalt','fIron'],'fBlack','fSand')
    clipped(g,0,.46,.205,4.91,4.42,.21,'fBasalt',.21)
    clipped(g,0,.46,.415,4.69,4.29,1.49,'fBrick',.19)
    clipped(g,0,.46,1.90,4.83,4.39,.16,'fIron',.18)
    for i in range(4):
        a=i*pi/2
        f=Joinery()
        for j in range(5):
            x=(j-2)*.79
            arched_panel(f,x,-.042,.60,.57,.99,'amber',['fBasalt','fSand'],False)
            for k in range(5):
                f.box(x+(k-2)*.094,-.077,.61,.031,.054,.86-.041*abs(k-2),'fIron')
            f.box(x,-.089,.96,.55,.052,.043,'fEdge')
        for j in range(6):
            x=(j-2.5)*.79
            f.box(x,0,.43,.093,.15,1.49,'fIron')
            for h in (.54,.81,1.36,1.78):
                f.stick((x,-.092,h),(x,-.068,h),.047,'fRivet',n=7)
        d=2.38 if i%2 else 2.15
        place(g,f,d*sin(a),.46-d*cos(a),0,a)
    spun(g,0,.46,[(2.06,2.08),(2.12,2.14),(2.46,2.12),(2.53,2.20)],32,
         ['fCopper','fIron','fBrass'])
    for j in range(32):
        a=j*tau/32
        f=Joinery()
        f.box(0,0,2.15,.282,.055,.238,'fOcean' if j%4 else 'amber')
        f.box(0,-.04,2.25,.285,.030,.021,'fBrass')
        place(g,f,2.125*sin(a),.46-2.125*cos(a),0,a)
    canopy(g,0,.46,2.52,2.26,2.13,1.84,['fJade','fOcean','fJade','fJade'],'fBrass',36,11)
    for j in range(24):
        a=j*tau/24
        def lattice(k,side):
            t=k*pi/19
            return (2.32*cos(a+side*.041)*cos(t),.46+2.19*sin(a+side*.041)*cos(t),2.55+1.90*sin(t))
        for k in range(8):
            for side in (-1,1):
                foot=lattice(k,side)
                g.stick(foot,lattice(k+1,side),.044,'fBrass',n=8)
                g.stick(foot,lattice(k+1,-side),.024,'fCopper',n=7)
        for k in range(5):
            t=(k+.36)*pi/12
            x,y=2.27*cos(a)*cos(t),.46+2.14*sin(a)*cos(t)
            z=2.53+1.85*sin(t)
            g.pillar(x,y,z,.031,.023,.029,'fRivet',7)
    spun(g,0,.46,[(4.29,.39),(4.38,.41),(4.44,.35),(4.65,.31),(4.70,.42),(4.84,.17),
                   (4.98,.038)],16,['fIron','fBrass','fLapis','fEdge','fJade','fBrass'])
    for j in range(12):
        a=j*tau/12
        part=Joinery()
        arched_panel(part,0,0,4.435,.113,.19,'amber',['fIron'],False)
        place(g,part,.335*sin(a),.46-.335*cos(a),0,a)
    for sign in (-1,1):
        y,base=-.87,.225
        x=sign*2.69
        start=len(g.verts)
        chimney(g,x,y,base)
        for p in g.verts[start:]:
            p.z=base+(p.z-base)*1.17
        for k in range(3):
            offset=(k-1)*.13
            points=[(x+offset,y,base+.84),(x+offset,y-.47,base+.84),
                    (x+offset,y-.57,base+.72),(x+offset,y-.57,.49)]
            for u,v in zip(points,points[1:]):
                g.stick(u,v,.102,'fCopper',n=8)
                for t in (.17,.83):
                    p,q=Vector(u).lerp(Vector(v),t),Vector(u).lerp(Vector(v),t+.07)
                    g.stick(p,q,.141,'fRivet',n=12)
            g.stick((x+offset,y-.42,base+.84),(x+offset,y-.46,base+.84),.153,'fBrass',n=10)
    # Tapered, stepped clock tower with iron uprights and wind braces.
    start=len(g.verts)
    cy=-1.79
    for z,w,d,h,mat in [(.205,2.01,1.63,.22,'fBasalt'),(.425,1.83,1.52,1.59,'fBrick'),
                         (2.015,1.99,1.65,.15,'fCopper'),(2.165,1.65,1.39,1.71,'fOcean'),
                         (3.875,1.91,1.62,.14,'fBrass'),(4.015,2.04,1.77,1.60,'fIron'),
                         (5.615,2.15,1.90,.125,'fCopper')]:
        clipped(g,0,cy,z,w,d,h,mat,.083)
    for i in range(4):
        a=i*pi/2
        face=Joinery()
        for s in (-1,1):
            u=s*(.65 if i%2 else .81)
            face.box(u,-.03,2.12,.12,.13,1.79,'fIron')
            face.stick((u,-.045,2.27),(-u,-.045,3.80),.081,'fCopper',n=4)
        place(g,face,(.822 if i%2 else .70)*sin(a),cy-(.822 if i%2 else .70)*cos(a),0,a)
        watch=Joinery()
        dial(watch,.77 if i%2 else .92)
        d=1.112 if i%2 else .968
        place(g,watch,d*sin(a),cy-d*cos(a),4.82,a)
    for side in (-1,1):
        for y in (cy-.79,cy+.79):
            spun(g,side*.91,y,[(3.92,.112),(4.01,.145),(4.10,.123),(5.50,.095),
                                (5.59,.135),(5.67,.122)],10,['fRivet','fEdge','fCopper','fEdge','fBrass'])
        clipped(g,side*1.02,cy-.23,.38,.35,.66,3.56,'fSand')
        crest_banner(g,side*1.02,cy-.65,3.62,.46,1.66)
    for x,h,r in ((-.29,2.47,.41),(.32,2.99,.46),(-.36,3.53,.36)):
        gear(g,x,cy-.78,h,r,24,'fBrass','fCopper',6)
    arched_panel(g,0,cy-.819,.46,.69,1.28,'amber',['fBlack','fSand'],True)
    for k in range(5):
        g.box(0,cy-.88-.128*k,.205,1.25+.07*k,.165,.23-.042*k,'fSand')
    spun(g,0,cy,[(5.735,.82),(5.82,.76),(5.94,.60),(6.06,.44),(6.15,.31),(6.18,.26)],
         8,['fJade','fCopper','fOcean','fJade','fBrass'],pi/8)
    # Open armillary sphere with tilted ecliptic, equatorial ring and polar spindle.
    for inclination,yaw in ((pi/2,0),(pi/2,pi/2),(.39,.45),(.16,0)):
        def point(t):
            x,y,z=.37*cos(t),.37*sin(t)*cos(inclination),.37*sin(t)*sin(inclination)
            return (x*cos(yaw)-y*sin(yaw),cy+x*sin(yaw)+y*cos(yaw),6.49+z)
        for j in range(32):
            g.stick(point(j*tau/32),point((j+1)*tau/32),.031,'fBrass',n=6)
    spun(g,0,cy,[(6.13,.04),(6.44,.035),(6.49,.103),(6.57,.028),(6.96,.009)],10,
         ['fBrass','fCopper','fBrass','fBrass'])
    for p in g.verts[start:]:
        p.x*=1.15
        p.z=.205+(p.z-.205)*.83

def collect_standards(g):
    """A banner and its embroidery have contiguous faces even after facade placement."""
    patches = []
    in_cloth = False
    for i, key in enumerate(g.materials):
        if key.startswith('silk:'):
            if not in_cloth:
                patches.append(set())
            g.materials[i] = key[5:]
            patches[-1].update(g.faces[i])
            in_cloth = True
        else:
            in_cloth = False
    return patches


def wind_bones(model, patches):
    import bpy
    if not patches:
        raise ValueError('A royal standard is required for the wind rig')
    arm = bpy.data.armatures.new('Heraldry')
    rig = bpy.data.objects.new('Standards', arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    weights = []
    for i, patch in enumerate(patches):
        pts = [model.data.vertices[j].co for j in patch]
        x = sum(p.x for p in pts)/len(pts)
        y = sum(p.y for p in pts)/len(pts)
        bottom, top = min(p.z for p in pts), max(p.z for p in pts)
        mid = (bottom+top)*.5
        parent = None
        for suffix, head, tip in [('Staff',top,mid),('Hem',mid,bottom)]:
            bone = arm.edit_bones.new(f'{suffix}.{i:02}')
            bone.head, bone.tail = (x,y,head), (x,y,tip)
            bone.parent = parent
            parent = bone
        weights.append((bottom,top))
    bpy.ops.object.mode_set(mode='OBJECT')
    for i, (patch, (bottom,top)) in enumerate(zip(patches,weights)):
        root = model.vertex_groups.new(name=f'Staff.{i:02}')
        hem = model.vertex_groups.new(name=f'Hem.{i:02}')
        for j in patch:
            u = min(1,max(0,(top-model.data.vertices[j].co.z)/(top-bottom)))
            root.add([j],1-u*u,'REPLACE')
            hem.add([j],u*u,'REPLACE')
    return rig

