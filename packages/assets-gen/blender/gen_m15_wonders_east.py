"""Imperial monuments for the four eastern civilizations."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from generator_cli import generator_args, selected_assets
from royal_masonry import clipped, place, spun
from gen_m10_eastern_courts import guardian
from m15_wonder_east_parts import _weave_idle, marble_spouts
from civ6_details import face as oasis_face
from gen_courts import tube as oasis_tube
from gen_m10_domed_courts import arch as oasis_arch, drape as oasis_drape, zellij as oasis_tiles


OASIS_COLORS = {
    'lime': ('f3ddb1', 'marble'), 'tufa': ('d1a571', 'masonry'), 'jasper': ('b87350', 'porphyry'),
    'goldleaf': ('efb951', 'gilt_bronze'), 'tile': ('108c91', 'glazed_tile'), 'lapis': ('224e79', 'glazed_tile'),
    'traves': ('efd195', 'marble'), 'chalkband': ('d7bc93', 'stone'), 'glasshoney': ('383e49', 'obsidian'),
    'door': ('654537', 'wood'), 'pool': ('299ca8', 'obsidian'), 'foam': ('a3e5dd', 'marble'),
    'frond': ('547749', 'leaf'), 'palmshade': ('354e35', 'leaf'), 'bark': ('9c7451', 'bark'),
    'lightglaze': ('51b8a5', 'glazed_tile'), 'nightglaze': ('176878', 'glazed_tile'),
    'basalt': ('867061', 'stone'), 'border': ('b18750', 'marble'),
}


def palace_crescent(g, x, y, z, r):
    # The horns of the open crescent curl up from a heavier gilded belly.
    rows = []
    for i in range(23):
        a = pi/2+.58 + i * (tau-1.16)/22
        cx, cz = x+r*cos(a), z+r*sin(a)
        w = r*(.015+.25*sin(pi*i/22)**.86)
        rows.append([(cx+w*cos(k*tau/8)*cos(a), y+w*.68*sin(k*tau/8),
                      cz+w*cos(k*tau/8)*sin(a)) for k in range(8)])
    g.rings(rows, 'goldleaf')
    star=[(x+r*.36*cos(pi/2+k*pi/5)*(1 if k%2==0 else .43),y,
           z+r*(.81+.36*sin(pi/2+k*pi/5)*(1 if k%2==0 else .43))) for k in range(10)]
    for k in range(10):
        oasis_face(g,[star[k],star[(k+1)%10],(x,y-r*.11,z+r*.81)],'goldleaf',(0,-1,0))
        oasis_face(g,[star[k],star[(k+1)%10],(x,y+r*.11,z+r*.81)],'goldleaf',(0,1,0))


def palace_dome(g, x, y, z, r, h, major):
    # The neck flares out past its drum, then rises into a long concave point.
    profile = [(0,.80),(.045,.89),(.13,.98),(.25,1),(.38,.964),(.50,.891),
               (.62,.771),(.72,.630),(.82,.445),(.90,.245),(.96,.104),(1,.025)]
    ribs = 24 if major else 12
    steps = ribs*6
    loops = []
    colors = ['tile']
    for j,(height,radius) in enumerate(profile):
        ring = []
        for k in range(steps):
            a = k*tau/steps
            rr = r*radius*(1-.048*(1+cos(ribs*a))/2)
            ring.append((x+rr*cos(a), y+rr*sin(a), z+h*height))
            if j: colors.append('tile' if (k//6)%3 else 'lightglaze')
        loops.append(ring)
    g.rings(loops, colors+['goldleaf'])
    if major:
        # Inlaid bands track the curved glaze. Every lozenge stays on its own gore.
        for i in range(ribs):
            a = (i+.5)*tau/ribs
            for level in (1,3,5,7,9):
                marks=[]
                for offset,j in ((0,level-1),(.082,level),(0,level+1),(-.082,level)):
                    h0,r0=profile[j]; u=a+offset
                    rr=r*r0*(1-.048*(1+cos(ribs*u))/2)+.009
                    marks.append((x+rr*cos(u),y+rr*sin(u),z+h*h0))
                oasis_face(g,marks,'lapis' if (i+level)%3 else 'goldleaf',(cos(a),sin(a),.3))
    for i in range(ribs):
        a = tau*i/ribs
        curve = [(x+r*radius*.953*cos(a), y+r*radius*.953*sin(a), z+h*height)
                 for height,radius in profile]
        oasis_tube(g,curve,.014*r,'goldleaf',6)
    spun(g,x,y,[(z+h-.015,.057*r),(z+h+.06*r,.052*r),(z+h+.095*r,.074*r),
                (z+h+.146*r,.019*r)],12,['goldleaf']*3)
    palace_crescent(g,x,y,z+h+.22*r,.071*r)


def minaret(g,x,y):
    silhouette=[(.17,.36),(.33,.36),(.38,.31),(.65,.29),(.73,.25),(1.89,.209),
                (2.02,.29),(2.11,.316),(2.18,.318),(2.19,.179),(3.22,.152),
                (3.30,.23),(3.37,.25),(3.43,.246),(3.44,.122),(3.86,.112),
                (3.89,.15),(3.99,.155),(4.14,.09),(4.31,.018)]
    tints=['basalt','lime','tufa','lime','tufa','goldleaf','lime','goldleaf','lime','tile',
           'goldleaf','lime','goldleaf','lime','tufa','goldleaf','tile','tile','goldleaf']
    spun(g,x,y,silhouette,24,tints)
    for z,r in [(2.17,.284),(3.425,.221)]:
        for j in range(16):
            a=tau*j/16
            g.pillar(x+r*cos(a),y+r*sin(a),z,.017,.014,.114,'traves',6)
        oasis_tube(g,[(x+r*cos(j*tau/32),y+r*sin(j*tau/32),z+.115) for j in range(33)],.018,'goldleaf',6)
    for z,r in ((.66,.288),(1.84,.219),(3.14,.165)):
        spun(g,x,y,[(z,r),(z+.024,r+.011),(z+.13,r+.005),(z+.145,r)],24,
             ['goldleaf','lapis','goldleaf'])
        for i in range(15):
            a=tau*i/15
            knot=[(x+(r+.013)*cos(a+t),y+(r+.013)*sin(a+t),z+h)
                  for t,h in ((-.076,.078),(0,.115),(.076,.078),(0,.04))]
            oasis_face(g,knot,'goldleaf',(cos(a),sin(a),0))
    for j in range(8):
        a=j*tau/8
        for level,r in [(.94,.238),(2.49,.175),(3.53,.121)]:
            panel=Joinery()
            oasis_arch(panel,0,-.006,0,r*.32,r*1.29,r*.45,.014,.018,True,True)
            place(g,panel,x+r*cos(a),y+r*sin(a),level,a+pi/2)
    palace_crescent(g,x,y,4.396,.084)


def palace_palm(g,x,y,h,turn):
    g.pillar(x,y,.17,.27,.233,.15,'basalt',12)
    spun(g,x,y,[(.31,.115),(.53,.098),(.31+h*.66,.071),(.31+h,.092)],10,['bark']*3)
    for j in range(13):
        a=turn+j*2.4
        length=h*(.54+.09*(j%3))
        def leaf(t,side):
            w=.012+.052*sin(pi*t)
            return (x+length*t*cos(a)-side*w*sin(a),y+length*t*sin(a)+side*w*cos(a),
                    .31+h+.34*h*sin(pi*t)-(.05+.10*(j%3))*h*t)
        for k in range(7):
            t,u=k/7,(k+1)/7
            for s in (-1,1):
                blade=[leaf(t,0),leaf(u,0),leaf(u,s),leaf(t,s)]
                blade[3]=(blade[3][0],blade[3][1],blade[3][2]-.024)
                oasis_face(g,blade,'frond' if j%3 else 'palmshade',(0,0,1))


def palace_gallery(g,n,pitch):
    """Open colonnade, carved upper-storey oriels and perforated roof parapet."""
    width=n*pitch
    clipped(g,0,.31,1.091,width,.75,.13,'lime')
    clipped(g,0,.32,1.202,width,.73,.72,'tufa')
    clipped(g,0,.30,1.921,width+.04,.82,.102,'lime')
    oasis_tiles(g,0,-.119,1.94,width,.072,n*5)
    for i in range(n):
        x=(i-(n-1)/2)*pitch
        oasis_arch(g,x,0,.175,.285,.61,.34,.071,.28,True)
        oasis_arch(g,x,-.071,1.266,.138,.338,.16,.045,.04,True,True)
        for t in (-1,0,1):
            g.stick((x+t*.069-.036,-.069,1.34),(x+t*.069+.036,-.069,1.53),.017,'goldleaf',n=4)
        if i%3==1:
            clipped(g,x,-.10,1.24,.37,.18,.07,'door')
            for s in (-1,1): g.box(x+s*.17,-.155,1.29,.027,.071,.51,'door')
            g.box(x,-.14,1.77,.43,.21,.065,'door')
            for k in range(8):
                xx=x+(k-3.5)*.041
                for z in (1.36,1.48,1.60):
                    g.stick((xx-.025,-.154,z),(xx+.025,-.154,z+.071),.011,'door',n=4)
                    g.stick((xx+.025,-.154,z),(xx-.025,-.154,z+.071),.011,'door',n=4)
        for edge in (-1,1):
            for k in range(4):
                a=k*pi/8; b=(k+1)*pi/8
                x1,x2=.347*cos(a),.347*cos(b)
                z1,z2=.785+.40*sin(a),.785+.40*sin(b)
                oasis_face(g,[(x+edge*u,-.004,z) for u,z in
                           ((x1,z1),(x2,z2),(x2,1.177),(x1,1.177))],'lapis',(0,-1,0))
        for k in (-1,0,1): clipped(g,x+k*pitch/3,-.026,2.012,.087,.14,.09,'lime',.019)


def oasis(g):
    for z,w,d,h,tag in [(0,6.94,6.94,.104,'basalt'),(.101,6.84,6.84,.074,'traves')]:
        clipped(g,0,0,z,w,d,h,tag,.21)
    cy=.32
    clipped(g,0,cy,.172,4.77,2.98,1.21,'tufa',.12)
    clipped(g,0,cy,1.37,4.86,3.03,.13,'lime',.10)
    clipped(g,0,cy,1.493,4.75,2.96,.091,'tile',.09)
    for j in range(4):
        lateral=j%2
        wall=Joinery()
        for k in range(5 if lateral else 7):
            xx=(k-(2 if lateral else 3))*(.55 if lateral else .64)
            oasis_arch(wall,xx,-.037,.33,.19,.53,.31,.040,.050,True,True)
            for i in range(-2,3):
                w=.025
                wall.stick((xx+i*.055-.046,-.043,.55),(xx+i*.055+.046,-.043,.69),w,'goldleaf',n=4)
                wall.stick((xx+i*.055+.046,-.043,.55),(xx+i*.055-.046,-.043,.69),w,'goldleaf',n=4)
        a=j*pi/2
        off=2.383 if lateral else 1.491
        place(g,wall,off*sin(a),cy-off*cos(a),0,a)
    for s in (-1,1):
        arcade=Joinery(); palace_gallery(arcade,7,.706)
        place(g,arcade,s*2.87,.34,0,s*pi/2)
        wing=Joinery(); palace_gallery(wing,2,.76)
        place(g,wing,s*1.98,-2.13,0)
        for dy in (-2.11,2.80): minaret(g,s*2.87,dy)
        palace_palm(g,s*1.44,-2.83,1.03,s*.62)
        clipped(g,s*1.44,-2.83,.178,.80,.64,.11,'lime',.08)
        clipped(g,s*1.44,-2.83,.284,.70,.54,.025,'palmshade',.06)
        for py in (-1.19,1.77):
            clipped(g,s*1.81,py,1.566,.93,.82,.55,'lime')
            clipped(g,s*1.81,py,2.114,1.02,.90,.09,'traves')
            for i in (-1,0,1):
                oasis_arch(g,s*1.81+i*.255,py-.423,1.68,.082,.25,.089,.019,.025,True,True)
            spun(g,s*1.81,py,[(2.196,.40),(2.23,.425),(2.34,.31),(2.43,.13),(2.48,.035)],
                 12,['goldleaf','tile','lightglaze','goldleaf'])
        for py in (-.72,0,.72):
            for xx in (2.34,2.69):
                g.pillar(s*xx,py,2.012,.047,.035,.345,'door',8)
            g.box(s*2.52,py,2.35,.45,.074,.065,'door')
        for xx in (2.32,2.53,2.72): g.box(s*xx,0,2.414,.047,1.55,.044,'door')
    rear=Joinery(); palace_gallery(rear,8,.717)
    place(g,rear,0,2.80,0,pi)
    # A vaulted recess over the axial doorway; the tall glazed spandrels follow its intrados.
    gy=-2.18
    for s in (-1,1):
        clipped(g,s*1.077,gy+.40,.176,.502,.88,2.33,'tufa')
        oasis_tiles(g,s*1.11,gy-.066,.30,.36,2.10,2)
        for j in range(12):
            a=j*pi/24; b=(j+1)*pi/24
            x1,x2=.90*cos(a),.90*cos(b); z1,z2=1.42+.87*sin(a),1.42+.87*sin(b)
            oasis_face(g,[(s*x1,gy,z1),(s*x2,gy,z2),(s*x2,gy,2.49),(s*x1,gy,2.49)],'lapis',(0,-1,0))
        oasis_drape(g,s*1.11,gy-.105,2.23,.287,.96)
        for i in range(3):
            for j in range(4):
                x,z=s*(.49+.114*i),2.23+.064*j
                r=.042
                oasis_face(g,[(x+r*cos(k*pi/4)*(1 if k%2==0 else .44),gy-.007,
                               z+r*sin(k*pi/4)*(1 if k%2==0 else .44)) for k in range(8)],
                           'goldleaf',(0,-1,0))
    for j in range(4):
        clipped(g,0,gy-.24+j*.09,.174,1.71-j*.035,.12,.034*(j+1),'traves')
    g.wind_regions=[(s*1.11,gy-.105,.20,1.26,2.24) for s in (-1,1)]
    for j in (-1,0,1):
        oasis_arch(g,j*.48,gy+.29,.265,.17,.63,.27,.046,.19,True)
        oasis_arch(g,j*.48,gy+.49,1.23,.17,.48,.26,.046,.18,True,True)
    clipped(g,0,gy+.53,1.125,1.65,.54,.113,'lime')
    oasis_arch(g,0,gy-.055,.176,.80,1.256,.77,.111,.48,True)
    clipped(g,0,gy+.364,2.487,2.76,.98,.13,'lime')
    oasis_tiles(g,0,gy-.126,2.51,2.61,.086,17)
    spun(g,0,cy,[(1.56,1.30),(1.67,1.44),(1.76,1.38),(2.35,1.38),(2.46,1.45),
                (2.68,1.44),(2.735,1.47)],48,['traves','goldleaf','tufa','goldleaf','team','goldleaf'])
    for i in range(24):
        a=(i+.5)*tau/24
        w=Joinery(); oasis_arch(w,0,0,0,.117,.292,.15,.028,.04,True,True)
        place(g,w,1.379*cos(a),cy+1.379*sin(a),1.85,a+pi/2)
    palace_dome(g,0,cy,2.729,1.66,1.55,True)
    fy=-2.95
    clipped(g,0,fy,.176,1.78,.91,.077,'lime',.10)
    clipped(g,0,fy,.25,1.63,.77,.018,'pool',.08)
    for j in range(8):
        a=tau*j/8
        oasis_tube(g,[(r*cos(a),fy+r*.75*sin(a),z) for r,z in ((.10,.62),(.17,.73),(.25,.71),(.34,.58),(.42,.274))],.014,'foam',7)
    spun(g,0,fy,[(.26,.22),(.33,.18),(.48,.074),(.54,.16),(.59,.235),(.63,.242),
                     (.645,.202)],24,['traves','goldleaf','lime','goldleaf','traves','pool'])


HEAVEN_COLORS = {
    'snow': ('f1ebd7','marble'), 'shadowstone': ('b5ad9f','marble'), 'lotus': ('d7cbb7','marble'),
    'redlac': ('b53722','wood'), 'dragonred': ('7b2b20','wood'), 'doorblack': ('432c22','wood'),
    'azure': ('1c4577','glazed_tile'), 'indigo': ('193853','glazed_tile'), 'cobalt': ('365c8a','glazed_tile'),
    'jade': ('257a70','glazed_tile'), 'gilt': ('eabe63','gilt_bronze'), 'oldgold': ('a3763e','bronze'),
}


def marble_terrace(g, z, r, h, count):
    spun(g,0,0,[(z,r-.086),(z+.034,r),(z+.074,r),(z+.089,r-.046),
                (z+h-.060,r-.048),(z+h-.044,r+.007),(z+h-.014,r+.016),(z+h,r)],
         96,['shadowstone','lotus','snow','lotus','shadowstone','snow','snow'])
    top=z+h
    marble_spouts(g,top,r)
    for i in range(count):
        a=(i+.5)*tau/count
        span=2*(r-.058)*sin(pi/count)
        if min(abs(sin(a)),abs(cos(a)))*r < .52: continue
        part=Joinery()
        part.box(0,0,0,span+.006,.055,.077,'lotus')
        part.box(0,0,.155,span+.014,.069,.035,'snow')
        # Open balustrade carved as adjoined almond-shaped lotus petals.
        for k in (-1,0,1):
            x=k*span*.27
            part.front([(x-.060,.069),(x-.068,.102),(x,.158),(x+.068,.102),(x+.060,.069),
                        (x,.123)],-.018,.038,'snow')
        x=-span/2
        spun(part,x,0,[(0,.047),(.035,.053),(.05,.034),(.17,.032),(.189,.052),(.204,.043),
                       (.216,.026),(.244,.041),(.27,.025),(.288,.009)],8,
             ['snow','lotus','snow','snow','lotus','snow','lotus','snow','snow'])
        place(g,part,(r-.065)*sin(a),-(r-.065)*cos(a),top,a)
    for i in range(4):
        part=Joinery()
        for j in range(6):
            depth=(6-j)*.073
            part.box(0,-r-depth/2+.055,z+j*h/6,.95,depth+.026,h/6,'snow')
        for s in (-1,1):
            part.stick((s*.483,-r-.37,z+.043),(s*.483,-r+.044,top+.037),.096,'lotus')
            part.stick((s*.483,-r-.37,z+.071),(s*.483,-r+.044,top+.065),.054,'snow')
        place(g,part,0,0,0,i*pi/2)


def tiled_canopy(g,z,r,h,neck,flutes):
    rings=[]; shades=['oldgold']; count=flutes*4
    for row in range(15):
        u=max(0,row-1)/13
        radius=r+(neck-r)*u
        band=[]
        for k in range(count):
            a=k*tau/count
            roll=(1+cos(k*pi/2))/2
            height=z+h*(.16*u+.84*u**1.85)
            height+=.024*roll*(1-.6*u) + (.004 if row%2 else 0)
            band.append((radius*sin(a),-radius*cos(a), height-(.068 if row==0 else 0)))
            if row:
                shades.append('oldgold' if row==1 else ('cobalt' if k%4==0 else
                              ('indigo' if k%4==2 or (k//4)%9==3 else 'azure')))
        rings.append(band)
    g.rings(rings,shades+['azure'])
    spun(g,0,0,[(z-.103,r-.14),(z-.093,r-.019),(z-.069,r+.006),(z-.054,r-.004)],count//2,
         ['redlac','jade','gilt'])
    for i in range(8):
        a=i*tau/8+pi/8
        part=Joinery(); guardian(part,0,0,0,1)
        for v in part.verts: v*=.47
        place(g,part,(r-.11)*cos(a),(r-.11)*sin(a),z+.026,a)


def painted_drum(g,z,r,h,count,doors):
    spun(g,0,0,[(z,r-.05),(z+.05,r),(z+h-.18,r),(z+h-.15,r+.047),(z+h-.09,r+.042),
                (z+h-.07,r+.09),(z+h,r+.10)],count,
         ['oldgold','redlac' if doors else 'azure','oldgold','jade','gilt','indigo'],pi/count)
    for i in range(count):
        a=i*tau/count
        span=2*r*sin(pi/count)
        face=Joinery(); dh=h-.20
        face.box(0,.010,.062,span*.69,.047,dh-.058,'dragonred' if doors else 'indigo')
        face.box(0,-.017,dh*.54,span*.58,.020,dh*.36,'doorblack')
        for k in range(-2,3):
            face.box(span*k*.098,-.031,dh*.54,.012,.015,dh*.36,'oldgold')
        for k in (0,1,2):
            face.box(0,-.034,dh*(.55+.14*k),span*.59,.016,.012,'oldgold')
        face.box(0,-.020,dh*.22,span*.50,.018,dh*.18,'redlac' if doors else 'jade')
        x=span*.5
        spun(face,x,-.017,[(0,.068),(.070,.075),(.092,.056),(dh-.03,.047),(dh,.062)],10,
             ['lotus','gilt','redlac','gilt'])
        # Interlocking dougong arms project beyond the colonnade in three steps.
        for k in range(3):
            face.box(x,-.025-k*.037,dh+k*.043,.089+k*.060,.10+k*.047,.046,
                     ('jade','redlac','jade')[k])
        for s in (-1,1):
            face.stick((x,-.07,dh+.012),(x+s*.134,-.11,dh+.122),.038,'oldgold')
        place(g,face,r*cos(pi/count)*sin(a),-r*cos(pi/count)*cos(a),z,a)


def heaven(g):
    for j,(r,h,n) in enumerate([(3.15,.26,60),(2.74,.26,52),(2.32,.26,44)]):
        marble_terrace(g,j*.26,r,h,n)
    painted_drum(g,.78,1.51,1.02,24,True)
    for z,r,h,neck,n in [(1.88,1.89,.53,1.19,104),(2.63,1.58,.54,.99,92),(3.40,1.27,.77,.10,84)]:
        tiled_canopy(g,z,r,h,neck,n)
    painted_drum(g,2.18,1.21,.39,24,False)
    painted_drum(g,2.98,1.00,.36,20,False)
    g.bevel_box(0,-1.02,2.98,.27,.051,.33,'gilt',.017)
    g.box(0,-1.05,3.00,.208,.016,.284,'indigo')
    spun(g,0,0,[(4.14,.118),(4.21,.151),(4.25,.106),(4.31,.093),(4.37,.148),(4.44,.151),
                (4.51,.094),(4.54,.050),(4.60,.078),(4.65,.046),(4.71,.007)],32,['gilt']*10)
    g.wind_regions=[]
    for i in range(4):
        a=(i+.5)*pi/2
        x,y=2.18*cos(a),2.18*sin(a)
        g.pillar(x,y,.78,.085,.053,.12,'lotus')
        g.pillar(x,y,.89,.029,.019,1.03,'oldgold',12)
        g.pillar(x,y,1.92,.042,.002,.084,'gilt')
        g.box(x,y,1.83,.29,.034,.031,'gilt')
        banner=[]
        for row in range(6):
            z=1.837-row*.074
            banner.append([(x+sx*(.112-row*.003),y+dy+.018*sin(row*.67+sx),z+(.027*abs(sx) if row==5 else 0))
                           for sx,dy in ((-1,-.012),(1,-.012),(1,.012),(-1,.012))])
        g.rings(banner,'team'); g.wind_regions.append((x,y,.17,1.467,1.837))
        x,y=1.97*cos(a+.34),1.97*sin(a+.34)
        spun(g,x,y,[(.78,.107),(.825,.119),(.856,.072),(.922,.052),(.95,.102),(.997,.129),
                    (1.06,.106),(1.07,.093),(1.084,.052)],16,['oldgold','gilt','oldgold','oldgold','gilt','oldgold','gilt','amber'])


def _fabric_weights(obj, g, center):
    """Mark loose textiles while source-face indices still correspond to the UV bake."""
    regions = g.wind_regions
    names = [f'Woven hem {i+1}' for i in range(len(regions))]
    anchor = obj.vertex_groups.new(name='Warp anchors')
    hems = [obj.vertex_groups.new(name=name) for name in names]
    cloth = [set() for _ in regions]
    for face, tag in zip(g.faces, g.materials):
        if tag != 'team':
            continue
        p = sum((g.verts[i] for i in face), center*0) / len(face) + center
        for n, (x, y, r, lo, hi) in enumerate(regions):
            if (p.x-x)**2 + (p.y-y)**2 <= r*r and lo-.008 <= p.z <= hi+.008:
                cloth[n].update(face)
                break
    for idx, (_, _, _, lo, hi) in enumerate(regions):
        if not cloth[idx]:
            raise ValueError(f'{obj.name}: empty cloth region {idx+1}')
        for i in cloth[idx]:
            t = max(0, min(1, (hi-g.verts[i].z-center.z) / (hi-lo)))
            weight = .94*t*t*(3-2*t)
            anchor.add([i], 1-weight, 'REPLACE')
            hems[idx].add([i], weight, 'REPLACE')
    return names


def export_wonder(directory, name, draw, paints):
    import bpy
    from mathutils import Vector
    from common_utils import export_glb, make_pbr_material, make_team_color_material, reset_scene
    from pbr_craft import bake_pigment, finish_pbr
    reset_scene()
    g = Joinery()
    draw(g)
    lo = [min(p[k] for p in g.verts) for k in range(3)]
    hi = [max(p[k] for p in g.verts) for k in range(3)]
    center = Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]))
    if max(hi[k]-lo[k] for k in (0,1)) > 7.35:
        raise ValueError(f'{name} extends beyond the 7x7 foundation')
    g.verts = [Vector(p)-center for p in g.verts]
    paints = {**paints, 'team': ('ffffff','team'), 'amber': ('ffd488','amber')}
    colors = palette({k: color for k,(color,_) in paints.items()})
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(g.verts, [], g.faces)
    tags = dict.fromkeys(g.materials)
    for idx, tag in enumerate(tags):
        tags[tag] = idx
        mesh.materials.append(make_pbr_material('Ground '+tag, colors[tag][1]))
    mesh.polygons.foreach_set('material_index', [tags[k] for k in g.materials])
    mesh.update()
    model = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(model)
    bones = _fabric_weights(model, g, center)
    # Bake neutral cloth with all neighboring geometry present, before enabling player tint.
    bake_pigment(mesh)
    mesh.materials[tags['team']] = make_team_color_material()
    finish_pbr(model, [paints[k][1] for k in g.materials], texture_size=2048)
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    if count > 130000:
        raise ValueError(f'{name}: {count:,} triangles exceed the monument ceiling')
    _weave_idle(model, bones)
    print(f'{name}: {count:,} triangles', flush=True)
    export_glb(str(directory / (name+'.glb')), export_yup=True, export_tangents=True,
               export_vertex_color='ACTIVE', export_animation_mode='ACTIONS')


if __name__=='__main__':
    from m15_wonder_east_parts import steppe, meso, STEPPE_COLORS, MESO_COLORS
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    recipes=[('wonder_east_asia_imperial',heaven,HEAVEN_COLORS),('wonder_steppe_nomad_imperial',steppe,STEPPE_COLORS),
             ('wonder_desert_oasis_imperial',oasis,OASIS_COLORS),('wonder_meso_sun_imperial',meso,MESO_COLORS)]
    for recipe in selected_assets(recipes,only):
        export_wonder(directory,*recipe)
