"""M15 western settlement and fortification modules, in logical tiles."""
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))


from building_craft import COLORS as BASE_COLORS, Joinery, barrel, doorway, palette, pennant, shield
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from gen_buildings import weapon_rack
from gen_caravanserai import lantern
from gen_m9d_civ_towns import west_dormer
from gen_wave2_timber import breeze
from gen_wave3_houses import casement, jetty, log_stack, timber_panel
from gen_wave3_yards import straw_roundel
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import ridge_roof
from m9c_fort_helpers import (COLORS as FORT_COLORS, PROFILES, escutcheon, oak_portal, paint, relief,
                              shingle_roof)
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, lancet, opening, place, spun

HOUSE_PAINT = {'hearth':('b46e49','shingle'), 'roseclay':('c48154','shingle'),
               'kiln':('965745','shingle'), 'bluegrey':('505d71','shingle'),
               'slateface':('647184','shingle'), 'graphite':('485565','shingle'),
               'amber':('f7bc75','amber')}

def house_roof(g,x,y,z,w,d,rise,castle,rows,cols,shed=False):
    """Drawn courses of cambered tiles, broken bond, clipped toes and rolled ridge caps."""
    roof=Joinery()
    tones=('bluegrey','slateface','bluegrey','graphite') if castle else ('hearth','roseclay','hearth','kiln')
    for sign in ((1,) if shed else (-1,1)):
        def point(t,u,h):
            return (sign*t*w/2,u*d,z+rise*(1-t)+h)
        roof.front([(0,z+rise),(sign*w/2,z),(sign*w/2,z-.04),(0,z+rise-.035)],-d/2,d,'dark')
        for row in range(rows):
            marks=[-.5]+[(i+.5*(row%2))/cols-.5 for i in range(cols) if i+.5*(row%2)>0]+[.5]
            for j,(a,b) in enumerate(zip(marks,marks[1:])):
                lo,hi=row/rows,(row+1)/rows
                a,b=a+.0006,b-.0006
                top=[point(lo,a,.005),point(lo,b,.005),point(hi-.005,b,.014),
                     point(hi+.002,(b+a)*.5,.018),point(hi-.003,a,.014)]
                pts=top+[(px,py,pz-.012) for px,py,pz in top]
                roof.solid(pts,[(0,1,2,3,4),(0,5,6,1),(1,6,7,2),(2,7,8,3),(3,8,9,4),(4,9,5,0)],
                           tones[(row*17+j*11+j//5)%4])
        for u in (-.5,.5):
            roof.stick(point(0,u,.012),point(1,u,.011),.038,'wood',n=5)
    if not shed:
        for j in range(cols//2):
            a=d*(j/(cols//2)-.5)
            roof.stick((0,a,z+rise+.023),(0,a+d/(cols//2),z+rise+.023),.069,tones[j%4],n=10)
    place(g,roof,x,y,0,pi/2 if castle else 0)

def house(g,castle):
    cx,w,d=(0,1.57,1.24) if castle else (-.19,1.13,1.43)
    sill=.91 if castle else .27
    eave,rise=(1.57,.98) if castle else (1.00,.83)
    clipped(g,0,0,0,1.86,1.86,.068,'mossstone',.07)
    depth=d-.20 if castle else d
    cy=(d-depth)*.5
    g.box(cx,cy,.068,w,depth,sill-.068,'mortar')
    for i in range(4):
        a=i*pi/2
        span,reach=(w,depth) if i%2==0 else (depth,w)
        relief(g,cx+sin(a)*reach/2,cy-cos(a)*reach/2,.069,span,sill-.070,7 if castle else 3,10,a,31+i)
    if castle: jetty(g,cx,0,sill,w+.055,d+.055)
    for i in range(4):
        a=i*pi/2
        span,reach=(w,d) if i%2==0 else (d,w)
        f=Joinery()
        timber_panel(f,span,eave-sill)
        if i or castle:
            for u in ((-.34,.34) if castle and i%2==0 else (0,)):
                casement(f,u,-.049,.12,.285,.31,not castle)
        place(g,f,cx+sin(a)*reach/2,-cos(a)*reach/2,sill,a)
    fy=-d/2
    for s in (-1,1):
        panel=Joinery()
        span=d if castle else w
        panel.front([(-span/2,0),(span/2,0),(0,rise)],0,.045,'plaster')
        for direction in (-1,1):
            panel.stick((direction*span/2,-.024,0),(0,-.024,rise),.054,'wood')
            panel.stick((0,-.030,.041),(direction*span*.29,-.030,rise*.41),.062,'oak')
        panel.box(0,-.021,0,.052,.069,rise,'wood')
        place(g,panel,cx+s*w/2 if castle else cx,0 if castle else s*d/2,eave,s*pi/2 if castle else (0 if s<0 else pi))
    house_roof(g,cx,0,eave,(d if castle else w)+.18,(w if castle else d)+.16,rise,castle,18,29)
    if castle:
        for x in (-.39,.39):
            opening(g,x,fy-.055,.069,.30,.45,.30,.065,.19,True)
            west_dormer(g,x,-.57,1.76,.285,.23,.22,'slate')
        doorway(g,.39,fy+.168,.085,.39,.59)
        casement(g,-.39,fy+.153,.21,.37,.39)
        g.stick((.73,fy,.94),(.73,fy-.19,.99),.027,'iron',n=6)
        lantern(g,.73,fy-.19,1.00,.062)
        crest_banner(g,.65,fy-.09,1.49,.18,.51)
    else:
        entry=Joinery()
        doorway(entry,0,0,.076,.34,.635)
        for v in entry.verts:
            v.y *= .60
        place(g,entry,cx-.27,fy-.044)
        casement(g,cx+.25,fy-.052,.46,.28,.34,True)
        crest_banner(g,cx+.25,fy-.092,.425,.30,.15)
        for y in (-.57,.06):
            g.stick((.801,y,.07),(.801,y,.595),.060,'oak')
            log_stack(g,.585,y+.13)
        house_roof(g,.34,-.15,.625,.99,1.10,.235,False,5,12,True)
    x,y=cx+(.56 if castle else .29),.31
    bottom,top=(1.73,2.67) if castle else (1.20,1.90)
    clipped(g,x,y,bottom,.253,.269,top-bottom,'mortar',.014)
    for i in range(4):
        a=i*pi/2
        relief(g,x+.137*sin(a),y-.137*cos(a),bottom,.254,top-bottom,8,3,a,7+i,True)
    clipped(g,x,y,top,.31,.32,.043,'creamstone',.015)
    g.box(x,y,top+.042,.17,.17,.004,'dusk')


YARD_PAINT = {'drillsoil': ('bcaa89','earth'), 'roof_blue': ('52637a','shingle'),
              'cord': ('bba07e','rope'), 'straw': ('c5a168','thatch')}

def yard_ashlar(g,x,y,z,w,d,h,rows):
    g.box(x,y,z,w,d,h,'mortar')
    for i in range(4):
        angle=i*pi/2
        span,r=(d,w/2) if i%2 else (w,d/2)
        relief(g,x+r*sin(angle),y-r*cos(angle),z,span,h,rows,max(1,round(span/.125)),angle,seed=i+rows)

def parade_wall(g,length,castle):
    h=.45 if castle else .195
    yard_ashlar(g,0,0,.055,length,.105,h,4 if castle else 2)
    clipped(g,0,0,h+.055,length+.006,.12,.03,'shell',.007)
    count=max(1,round(length/(.205 if castle else .51)))
    for k in range(count):
        x=length*((k+.5)/count-.5)
        if castle:
            clipped(g,x,0,h+.085,.113,.112,.10,'ashlar',.014)
        else:
            clipped(g,x,0,.24,.095,.137,.16,'ashlar',.014)
            clipped(g,x,0,.395,.115,.155,.031,'shell',.012)
    if not castle:
        for z in (.274,.345):
            g.box(0,0,z,length,.055,.044,'oak')

def ward_tower(g,x,y,w,h):
    yard_ashlar(g,x,y,.055,w,w,h,round(h/.117))
    for i in range(4):
        a=i*pi/2
        f=Joinery()
        for j in range(3):
            xx=(j-1)*w*.32
            f.front([(xx-.033,h-.092),(xx+.033,h-.092),(xx+.047,h+.039),(xx-.047,h+.039)],-.038,.047,'shell')
            clipped(f,xx,0,h+.132,w*.21,.085,.128,'ashlar',.008)
        for z in ([.27,.68,1.12] if h>1 else [.28]):
            f.box(0,-.016,z,.019,.012,.113,'dusk')
        place(g,f,x+w*.50*sin(a),y-w*.50*cos(a),0,a)
    clipped(g,x,y,h+.047,w+.12,w+.12,.087,'shell',.024)
    for j in range(4):
        g.box(x,y+(j-1.5)*w*.215,h+.133,w*.82,w*.209,.009,'stone')

def barracks(g,castle):
    clipped(g,0,0,0,2.86,2.86,.06,'drillsoil',.085)
    x,y,w,d,eave=(-.16,.79,1.82,.79,1.04) if castle else (0,.78,2.49,.99,.92)
    yard_ashlar(g,x,y+d*.31,.059,w,d*.38,eave-.059,8)
    for sign in (-1,1):
        yard_ashlar(g,x+sign*(w*.5-.055),y,.06,.11,d,eave-.06,8)
        beam=Joinery()
        beam.front([(-d*.50,eave),(d*.50,eave),(0,eave+.52)],-.01,.062,'oak')
        for j in range(-3,4):
            xx=j*d/9
            beam.box(xx,-.019,eave,.019,.019,.52*(1-abs(xx)*2/d),'wood')
        place(g,beam,x+sign*w*.50,y,0,sign*pi/2)
    front=y-d*.5
    for j in range(5):
        xx=x+(j-2)*w*.229
        clipped(g,xx,front,.06,.112,.117,.09,'ashlar',.015)
        g.box(xx,front,.145,.067,.069,eave-.145,'oak')
        for s in (-1,1):
            g.stick((xx,front,eave-.24),(xx+s*.18,front,eave-.043),.048,'wood')
    g.box(x,front,eave-.066,w,.092,.079,'oak')
    house_roof(g,x,y,eave,d+.16,w+.14,.55,True,11 if castle else 14,24 if castle else 32)
    for s in (-1,1):
        g.pillar(x+s*w*.50,y,eave+.57,.034,.008,.089,'wrought',6)
        wall=Joinery()
        parade_wall(wall,2.66 if castle else 1.80,castle)
        place(g,wall,s*1.32,0 if castle else -.41,0,pi/2)
        wing=Joinery()
        parade_wall(wing,.99,castle)
        place(g,wing,s*.83,-1.32)
        barrel(g,s*.96,front+.10,.06,.082,.18)
    if castle:
        for xx,yy,size,h in [(-1.13,-1.13,.39,.64),(1.13,-1.13,.39,.64),
                              (-1.13,1.13,.39,.74),(1.09,1.07,.49,1.74)]:
            ward_tower(g,xx,yy,size,h)
        opening(g,0,-1.389,.061,.27,.31,.22,.081,.179)
        for j in range(-4,5):
            xx=.058*j
            g.box(xx,-1.31,.065,.015,.031,.304+.22*sqrt(1-(xx/.27)**2),'wrought')
        for z in (.19,.32,.42): g.box(0,-1.30,z,.515,.024,.018,'wrought')
        for xx in (-.70,.70): crest_banner(g,xx,-1.375,.52,.22,.37)
        for xx in (-.72,-.16,.40):
            f=Joinery()
            f.front([(-.105,1.20),(.105,1.20),(.105,1.38),(0,1.50),(-.105,1.38)],0,.24,'ashlar')
            lancet(f,0,-.012,1.235,.11,.154,glow=False)
            ridge_roof(f,0,.105,1.38,.251,.30,.134,'slate')
            place(g,f,xx,y-.30)
        for xx in (-.44,0,.44):
            g.stick((xx,-.38,.06),(xx,-.38,.46),.048,'oak',n=7)
            g.stick((xx-.12,-.38,.33),(xx+.12,-.38,.33),.045,'wood',n=6)
            spun(g,xx,-.38,[(.39,.054),(.46,.063),(.496,.044)],8,['straw','straw'])
        pennant(g,1.05,1.06,1.88,.33,.28)
    else:
        for j in range(8):
            g.box((j-3.5)*.078,-1.32,.061,.075,.041,.25,'oak' if j%3 else 'wood')
        for s in (-1,1):
            g.stick((0,-1.35,.07),(s*.294,-1.35,.292),.034,'wood')
            for z in (.104,.26): g.box(s*.22,-1.354,z,.145,.018,.023,'wrought')
        pennant(g,.21,-1.32,.065,.94,.36)
        straw_roundel(g,.92,-.40,.64,-.30)
    rack=Joinery()
    weapon_rack(rack,0,0)
    for xx in (-.15,.15): shield(rack,xx,-.153,.13,.239,.282)
    place(g,rack,-.96,-.32,0,pi/2)


def curtain(g, x, width):
    """A shared cross-section for wall runs and the short returns of the gatehouse."""
    for za, zb, da, db, tint in ((0,.025,1,1,'mossstone'),(.025,.054,.53,.51,'mossstone'),
            (.054,.20,.51,.37,'ashlar'),(.20,.55,.37,.37,'mortar'),
            (.55,.61,.37,.44,'ashlar'),(.61,.638,.44,.44,'shell')):
        g.rings([[(x+u*width/2,v*d/2,z) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
                 for d,z in ((da,za),(db,zb))],tint)
    for side in (-1,1):
        g.box(x,side*.195,.638,width,.05,.055,'ashlar')
        # A half-merlon at the end becomes a full merlon against its neighbour.
        for j in range(-2,3):
            lo=max(x-width/2,j*.25-.065); hi=min(x+width/2,j*.25+.065)
            if hi>lo:
                g.box((hi+lo)/2,side*.19,.69,hi-lo,.059,.092,'ashlar')
                g.box((hi+lo)/2,side*.19,.782,hi-lo,.068,.020,'shell')


def slit(g,x,y,z,yaw,scale=1):
    f=Joinery()
    f.box(0,-.005,0,.029,.015,.103,'dusk')
    for side in (-1,1):
        f.front([(side*.015,0),(side*.035,-.014),(side*.035,.120),(side*.015,.104)],
                -.007,.016,'ashlar')
    f.front([(-.034,-.013),(.034,-.013),(.015,.009),(-.015,.009)],-.013,.025,'shell')
    for p in f.verts:
        p *= scale
    place(g,f,x,y,z,yaw)


def paving(g, x, y, width, depth, rows, cols, z):
    for row in range(rows):
        edges=[0]+[(i+.5*(row%2))/cols for i in range(cols+1) if 0<i+.5*(row%2)<cols]+[1]
        for i,(l,r) in enumerate(zip(edges,edges[1:])):
            g.bevel_box(x+((l+r)/2-.5)*width,y+((row+.5)/rows-.5)*depth,z,
                        (r-l)*width-.002,depth/rows-.002,.018,
                        ('ashlar','stone','shell','ashlar','mossstone')[(row*7+i*3)%5],.003)


def wall(g):
    curtain(g,0,1.)
    for side in (-1,1):
        face=Joinery()
        relief(face,0,-.185,.202,.997,.35,5,10,seed=3)
        for j in range(3):
            d=.255-(j+.5)*.07/3
            relief(face,0,-d,.055+j*.048,.997,.048,1,8,seed=j,bonded=True)
        for j in range(-3,4):
            clipped(face,j*.14,-.202,.509,.050,.064,.072,'ashlar',.006)
        # Open stone drain between the corbels, with brows and carved animal ears.
        face.box(0,-.232,.505,.076,.119,.038,'mossstone')
        for s in (-1,1):
            face.stick((s*.031,-.19,.555),(s*.031,-.302,.541),.036,'shell',.029,6)
            face.stick((s*.039,-.23,.551),(s*.048,-.236,.587),.022,'ashlar',.009,5)
        slit(face,-.225,-.201,.298,0)
        if side<0:
            escutcheon(face,.28,-.204,.40,.113,.149)
        place(g,face,0,0,yaw=0 if side<0 else pi)
        paving(g,0,side*.36,.996,.248,2,12,.025)
    paving(g,0,0,.998,.318,3,13,.638)


def gate(g):
    parts=[]
    g.box(0,0,0,.824,.996,.011,'mossstone')
    paving(g,0,0,.82,.992,11,8,.011)
    for side in (-1,1):
        curtain(g,side*.456,.088)
        x=side*.333
        clipped(g,x,0,.013,.251,.60,.108,'mossstone',.023)
        clipped(g,x,0,.12,.229,.552,.848,'mortar',.017)
        clipped(g,x,0,.955,.254,.58,.054,'shell',.019)
        for i in range(4):
            yaw=i*pi/2
            r=.115 if i%2 else .276
            wide=.518 if i%2 else .203
            relief(g,x+r*sin(yaw),-r*cos(yaw),.122,wide,.828,11,6 if i%2 else 3,yaw,seed=i)
            for z in (.26,.77):
                slit(g,x+(r+.014)*sin(yaw),-(r+.014)*cos(yaw),z,yaw,.75)
            for j in range(4 if i%2 else 2):
                u=(j+.5)/(4 if i%2 else 2)-.5
                clipped(g,x+.97*wide*u*cos(yaw)+r*sin(yaw),.97*wide*u*sin(yaw)-r*cos(yaw),
                        1.008,.047,.049,.070,'ashlar',.005)
        for sy in (-1,1):
            f=Joinery()
            crest_banner(f,0,0,.725,.13,.29)
            place(g,f,x,sy*.302,0,0 if sy<0 else pi)
        leaf=Joinery()
        for j in range(7):
            leaf.box(side*.201,.004+j*.030,.026,.020,.029,.368+.022*cos(j*.5),'wood')
        for z in (.13,.31):
            leaf.box(side*.188,.094,z,.014,.209,.020,'wrought')
        parts.append(('gate_leaf_left' if side<0 else 'gate_leaf_right',leaf,(side*.201,0,0)))
    # Extruded arch spandrels support the bridge without filling its passage.
    for j in range(20):
        a,b=j*pi/20,(j+1)*pi/20
        l,r=(.224*cos(a),.397+.203*sin(a)),(.224*cos(b),.397+.203*sin(b))
        g.front([l,r,(r[0],.731),(l[0],.731)],-.189,.378,'ashlar')
    for sy in (-1,1):
        f=Joinery()
        for j in range(3):
            opening(f,0,.014*j,.024,.205+.018*(2-j),.374,.188+.015*(2-j),.020,.026)
        place(g,f,0,sy*.228,0,0 if sy<0 else pi)
        for i in range(-3,4):
            g.stick((i*.069,sy*.150,.745),(i*.069,sy*.204,.895),.030,'oak')
    g.box(0,0,.716,.49,.415,.045,'shell')
    shingle_roof(g,.884,.514,.455,.126)
    bars=Joinery()
    for j in range(-4,5):
        x=j*.043
        top=.406+.193*sqrt(1-(x/.211)**2)
        bars.front([(x-.007,top),(x+.007,top),(x+.007,.078),(x,.047),(x-.007,.078)],-.054,.015,'wrought')
    for z in (.121,.204,.287,.370,.453,.524):
        span=.199 if z<.40 else .198*sqrt(1-((z-.397)/.205)**2)
        bars.box(0,-.055,z,2*span,.018,.012,'wrought')
        for j in range(-4,5):
            if abs(j*.043)<span:
                bars.stick((j*.043,-.068,z+.006),(j*.043,-.059,z+.006),.012,'brass',n=7)
    return parts+[('portcullis',bars,(0,0,0))]


def tower(g):
    tiers=[(0,.31,.482,.382),(.31,.75,.382,.333),(.75,1.13,.333,.295),(1.13,1.48,.295,.271)]
    for k,(lo,hi,r,t) in enumerate(tiers):
        g.rings([[(s*v,u*v,z) for s,u in ((-1,-1),(1,-1),(1,1),(-1,1))]
                 for v,z in ((r,lo),(t,hi))],'mortar')
        for i in range(4):
            yaw=i*pi/2
            skin=Joinery()
            relief(skin,0,0,0,2*r-.005,hi-lo,4,8 if k<2 else 6,seed=i+3*k)
            for p in skin.verts:
                radius=r+(t-r)*p.z/(hi-lo)
                p.x*=radius/r
                p.y-=radius
            place(g,skin,0,0,lo,yaw)
            if k and (i or k>1):
                slit(g,(t+.021)*sin(yaw),-(t+.021)*cos(yaw),lo+.115,yaw)
        clipped(g,0,0,hi-.015,t*2+.031,t*2+.031,.033,'shell',.011)
        # Long and short corner stones alternate with the bed joints on all four faces.
        for row in range(4):
            level=lo+(row+.5)*(hi-lo)/4
            radius=r+(t-r)*(row+.5)/4
            w,d=(.117,.074) if row%2 else (.074,.117)
            for sx in (-1,1):
                for sy in (-1,1):
                    g.bevel_box(sx*(radius-w/2+.009),sy*(radius-d/2+.009),level-(hi-lo)/8+.003,
                                w,d,(hi-lo)/4-.005,'shell' if (row+k)%4==0 else 'ashlar',.010)
    portal=Joinery()
    oak_portal(portal,0,.021,.172,.286)
    for s in (-1,1):
        portal.box(s*.096,.005,.019,.020,.018,.204,'shell')
    for i in range(9):
        a,b=(i+.025)*pi/9,(i+.975)*pi/9
        portal.front([(r*cos(t),.221+r*sin(t)) for r,t in
                      ((.086,a),(.086,b),(.108,b),(.108,a))],-.005,.021,'ashlar' if i%2 else 'shell')
    for p in portal.verts:
        p.y-=.493-.10*min(.31,p.z)/.31
    place(g,portal,0,0)
    for i in range(4):
        face=Joinery()
        for j in range(-2,3):
            x=j*.127
            face.stick((x,-.281,1.37),(x,-.365,1.60),.055,'oak',.074)
            clipped(face,x,-.343,1.545,.072,.124,.077,'shell',.012)
            face.stick((x,-.339,1.61),(x,-.339,1.895),.047,'oak')
            face.box(x,-.347,1.615,.119,.039,.096,'wood')
            for offset in (-.030,.030):
                face.bevel_box(x+offset,-.369,1.624,.054,.018,.087,'adze',.006)
                for z in (1.642,1.696):
                    face.stick((x+offset,-.385,z),(x+offset,-.376,z),.013,'wrought',.017,8)
            for side in (-1,1):
                face.stick((x,-.342,1.79),(x+side*.060,-.342,1.876),.023,'adze',.031,5)
        face.box(0,-.347,1.716,.68,.051,.033,'adze')
        face.box(0,-.333,1.88,.71,.077,.058,'oak')
        place(g,face,0,0,yaw=i*pi/2)
    clipped(g,0,0,1.59,.745,.745,.048,'ashlar',.016)
    shingle_roof(g,1.939,.82,.82,.59,hip=True,slate=True)
    breeze(g,0,0,2.56,.35,.092)
    add_socket('SOCKET_MUZZLE',(0,-.343,1.788))


RECIPES = (
    ('house_west_europe_feudal',house,(False,)), ('house_west_europe_castle',house,(True,)),
    ('barracks_west_europe_feudal',barracks,(False,)), ('barracks_west_europe_castle',barracks,(True,)),
    ('stone_wall',wall,()), ('stone_gate',gate,()), ('watch_tower_feudal',tower,()),
)


def build(directory,name,recipe,args):
    reset_scene()
    geometry=Joinery()
    moving=recipe(geometry,*args)
    if recipe is barracks:
        center=(min(p.y for p in geometry.verts)+max(p.y for p in geometry.verts))/2
        for p in geometry.verts:
            p.y-=center
    if moving:
        # One atlas, separate meshes and original hinge/lift pivots for the client gate rig.
        paint(name,geometry,moving)
    else:
        custom=HOUSE_PAINT | YARD_PAINT
        colors=BASE_COLORS | FORT_COLORS | {key:value[0] for key,value in custom.items()}
        profiles=PROFILES | {key:value[1] for key,value in custom.items()}
        obj=geometry.object(name,palette(colors),ao=True)
        if recipe is house:
            make_pbr_material('MAT_AMBER_WINDOW',(.53,.33,.15,1),roughness=.46,
                              emission_color=(1,.53,.21,1),emission_strength=.28)
        finish_pbr(obj,[profiles[key] for key in geometry.materials],texture_size=1024)
    export_glb(str(directory / (name+'.glb')),export_yup=True,export_tangents=True,
               export_vertex_color='ACTIVE')


if __name__=='__main__':
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]
                                  / 'client/public/assets/models/buildings')
    for asset_id,recipe,args in selected_assets(RECIPES,only):
        build(directory,asset_id,recipe,args)
