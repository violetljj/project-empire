"""M10 resource outcrops, capturable waystation and static rooftop miniatures."""
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_wave6_royal_ages import COLORS as STONE_COLORS, SURFACE
from pbr_craft import finish_pbr

MINE_PAINT = {
    'basalt_split': ('40454a','granite'), 'graphite': ('51545a','granite'),
    'schist': ('656560','granite'), 'smoky_quartz': ('999080','stone'),
    'alabaster': ('dfd1b6','marble'), 'pale_face': ('efddbc','granite'),
    'oatstone': ('c7b99e','granite'), 'dove': ('abaeab','granite'),
    'serpentine': ('919d84','marble'), 'calcite': ('ecd9b0','marble'),
    'sun_metal': ('ffdb7e','native_gold'), 'deep_metal': ('e0aa46','native_gold'),
    'loam': ('8b795c','earth'), 'scree': ('aa9272','earth'),
    'sage': ('78815a','leaf'), 'dry_grass': ('b5a770','leaf')
}


def fieldstone(g, p, rx, ry, rz, rng, inks, sides=5):
    """Worn talus and native metal have broad knuckles, each cut to a different silhouette."""
    phase = rng.uniform(-pi,pi)
    outline = [(cos(phase+j*tau/sides)*rng.uniform(.83,1.12),
                sin(phase+j*tau/sides)*rng.uniform(.83,1.12)) for j in range(sides)]
    rings = [[(p.x+rx*s*x, p.y+ry*s*y, p.z+rz*(z+.15*x-.06*y))
              for x,y in outline] for s,z in ((.72,0),(1,.38),(.61,.88))]
    g.rings(rings,[inks[0]]+[rng.choice(inks) for _ in range(2*sides)]+[inks[-1]])


def bedding(g, x, y, width, depth, h, yaw, rng, auriferous, host_only):
    from civ6_details import face
    inks = (('basalt_split','graphite','schist') if auriferous
            else ('oatstone','alabaster','pale_face'))
    # A fractured plate has a long face and a shorter return. Fold one mineral seam through
    # both faces and over the top so the exposed vein follows the inclination of the bed.
    corners = [(-.48,-.32),(-.30,-.49),(.34,-.47),(.50,-.24),
               (.45,.32),(.26,.50),(-.32,.45),(-.49,.23)]
    loops = [[] for _ in range(5)]
    for i,(u,v) in enumerate(corners):
        u += rng.uniform(-.045,.045)
        v += rng.uniform(-.045,.045)
        summit = h*(.88+.29*v-.24*u+rng.uniform(-.055,.055))
        seam = .42+.32*u-.35*v+rng.uniform(-.085,.085)
        for row,(scale,t) in enumerate(((1,0),(.97,seam),(.96,seam+rng.uniform(.045,.14)),
                                        (.94,.91),(.84,1))):
            xx = u*width*scale+.14*h*t
            yy = v*depth*scale+.15*h*t
            loops[row].append(Vector((x+xx*cos(yaw)-yy*sin(yaw), y+xx*sin(yaw)+yy*cos(yaw),.023+t*summit)))
    n = len(corners)
    crown = sum(loops[-1],Vector())/n + Vector((-.038*width,.054*depth,.025*h))
    points = [p for ring in loops for p in ring]+[crown]
    faces, shades = [tuple(reversed(range(n)))], [inks[0]]
    veins = (('deep_metal','sun_metal') if auriferous else ('serpentine','calcite'))
    if host_only:
        veins = inks[:2]
    skip = rng.randrange(n)
    for row in range(4):
        for i in range(n):
            j=(i+1)%n
            faces.append((row*n+i,row*n+j,(row+1)*n+j,(row+1)*n+i))
            seam_cut = row==1 and (i-skip)%n in ((0,1,4) if auriferous else (0,1,4,5))
            shades.append(rng.choice(veins if seam_cut else inks))
    cap = rng.choice(inks[1:])
    for i in range(n):
        faces.append((4*n+i,4*n+(i+1)%n,5*n))
        shades.append(cap)
    g.solid(points,faces,shades)
    # Intrusions cut obliquely across the bedding, fatten into pockets, then taper.
    # Follow the existing fractured flank exactly, giving the deposit a raised keel.
    for i in (() if host_only else (1,3,5,7)):
        if i==7 and h<.4: continue
        j=(i+1)%n
        across=loops[0][j]-loops[0][i]
        normal=Vector((across.y,-across.x,0)).normalized()
        start = rng.uniform(.13,.42)
        prev = None
        for k,ring in enumerate(loops):
            t=start+(k/4)*.48+.055*sin(k*2.37+i)
            lip=(rng.uniform(.16,.29) if auriferous else rng.uniform(.035,.087))
            pair=[ring[i].lerp(ring[j],t+u*lip)+normal*off
                  for u,off in ((-1,.0015),(0,.008 if auriferous else .003),(1,.0015))]
            if prev:
                for q in (0,1):
                    face(g,[prev[q],prev[q+1],pair[q+1],pair[q]],veins[(k+q)%2],normal)
            prev=pair
        # Continue on this same inclined top facet; avoid floating over a fracture
        # when the next bed's strike changes. Frayed vein ends split into two lobes.
        if auriferous:
            left,right = prev[0],prev[2]
            # Broken alluvial pockets meander over the struck face, then pinch out.
            # Each point lies on the same slab facet, just above its mineral skin.
            phase = rng.uniform(0,tau)
            length = rng.uniform(.34,.83)
            for k in range(1,4):
                s = length*k/3
                u = max(.06,min(.94,t+.22*sin(phase+k*1.82)))
                w = (.19,.13,.035)[k-1]*(1+.27*cos(phase))
                a,b = [loops[-1][i].lerp(loops[-1][j],max(0,min(1,u+swing*w))).lerp(crown,s)
                       + Vector((0,0,.004)) for swing in (-1,1)]
                face(g,[left,right,b,a],veins[(i+k)%2],(0,0,1))
                left,right = a,b
        else:
            tip = prev[1].lerp(crown,.90 if i%4==1 else .57)+Vector((0,0,.004))
            end = prev[2].lerp(crown,.73 if i%4==1 else .40)+Vector((0,0,.004))
            face(g,[prev[0],prev[1],prev[2],end,tip],veins[1],(0,0,1))
    if auriferous and not host_only:
        for i in ((0,1,3) if h>.44 else (1,3)):
            t=rng.uniform(.20,.75)
            edge=loops[1][i].lerp(loops[1][i+1],t)
            edge.z += .015*h
            r = rng.uniform(.054,.092)
            fieldstone(g,edge,r,r*.83,r*.77,rng,veins)


def mineral_ridge(auriferous):
    from civ6_details import face
    rng = Random(7701 if auriferous else 7702)
    ground, low, flank, apex = (Joinery() for _ in range(4))
    n=19
    edge=[(cos(a)*rng.uniform(.54,.68),sin(a)*rng.uniform(.48,.63))
          for a in (j*tau/n for j in range(n))]
    ground.rings([[(x*s,y*s,z) for x,y in edge] for s,z in ((1,0),(.93,.033),(.70,.063))],
                 ['loam']+['loam']*n+['scree']*(n+1))
    host = ('graphite','schist','smoky_quartz') if auriferous else ('oatstone','dove','alabaster')
    if auriferous:
        plates=[(ground,-.095,.10,1.04,.77,.20,-.32),(low,.31,-.24,.42,.41,.31,-.49),
                (low,-.27,-.30,.45,.42,.30,-.46),(flank,.30,.24,.44,.57,.47,-.38),
                (flank,-.105,-.15,.47,.57,.51,-.42),(apex,-.33,.23,.47,.54,.83,-.48),
                (apex,.04,.20,.41,.58,.63,-.34)]
    else:
        plates=[(ground,-.03,.01,1.12,.86,.20,.18),(low,-.24,-.29,.70,.37,.28,.21),
                (low,.29,-.25,.48,.38,.37,.16),(flank,.26,.09,.68,.42,.55,.21),
                (flank,-.32,.00,.56,.48,.51,.13),(apex,-.21,.31,.72,.36,.87,.18),
                (apex,.17,.27,.59,.35,.70,.20)]
    for batch,x,y,w,d,h,a in plates:
        # Run the seam diagonally across the map camera rather than up the view axis.
        angle=.58
        bedding(batch,x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),
                w,d,h,a+angle,rng,auriferous,batch is ground)
    for i in range(22 if auriferous else 34):
        a=i*2.399+rng.uniform(-.12,.12)
        p=Vector((cos(a)*rng.uniform(.44,.66),sin(a)*rng.uniform(.40,.61),.016))
        r=rng.uniform(.029,.077)
        is_placer=auriferous and i%3==0
        if is_placer:
            p.z = .055
        ink=('deep_metal','sun_metal') if is_placer else host
        fieldstone(low if is_placer else ground,p,r,r*.80,r*.72,rng,ink)
    for i in range(9):
        a=i*2.39
        x,y=.59*cos(a),.51*sin(a)
        for j in range(6):
            b=j*2.4
            dx,dy=.018*cos(b),.018*sin(b)
            p=Vector((x+dx,y+dy,.026))
            face(ground,[p+Vector((-.006,.002,0)),p+Vector((.007,-.002,0)),
                         p+Vector((dx*1.7,dy*1.7,rng.uniform(.025,.06)))],
                 'sage' if j%4 else 'dry_grass',(dx,dy,.2))
    prefix='Ore' if auriferous else 'Rock'
    return [('Weathered_Bedrock',ground)]+[(f'{prefix}_Tier_{i}',g) for i,g in enumerate((low,flank,apex),1)]


def rich_gold_mine():
    return mineral_ridge(True)


def rich_stone_mine():
    return mineral_ridge(False)


ROAD_PAINT = {
    'road_loam': ('967952', 'earth'), 'road_verge': ('999458', 'earth'),
    'travertine': ('c6b18c', 'stone'), 'butterstone': ('dfcfad', 'stone'),
    'way_grit': ('ae9878', 'granite'), 'way_chalk': ('edddbc', 'marble'),
    'way_shadow': ('655847', 'stone'), 'way_shake': ('a1794e', 'shingle'),
    'sun_shake': ('c29561', 'shingle'), 'brown_shake': ('8b6748', 'shingle'),
    'tent_hemp': ('bb9870', 'cloth'), 'tent_cream': ('eee0c0', 'cloth'),
    'sacking': ('ba9e74', 'cloth'), 'way_umber': ('80583c', 'wood'),
    'way_azure': ('3c6674', 'plaster'), 'terracotta': ('bd744c', 'plaster'),
    'wicker_tie': ('aa885f', 'rope'), 'coffee': ('523e31', 'earth'),
    'way_olive': ('758052', 'leaf'), 'way_sage': ('adb074', 'leaf'),
}


def trade_waystation():
    from math import cos, pi, sin
    from building_craft import Joinery, barrel, roof
    from civ6_details import face
    from gen_courts import tube, vase
    from gen_guilds import sack
    from royal_masonry import clipped, place, spun

    g = Joinery()
    verge = [(-.94,-.55),(-.82,-.86),(-.37,-.93),(.04,-.90),(.44,-.94),(.79,-.78),
             (.94,-.43),(.88,.10),(.92,.59),(.66,.88),(.24,.92),(-.17,.89),(-.55,.94),
             (-.82,.75),(-.92,.48),(-.88,.02)]
    g.rings([[(s*x,s*y,z) for x,y in verge] for s,z in ((.99,0),(1,.020),(.97,.049))],
            ['road_loam']+['road_loam']*len(verge)+['road_verge']*len(verge)+['road_loam'])
    # The paired setts swing from the trough apron through the actual opening.
    for j in range(12):
        y=-.83+j*.147
        cx=.42-.35*max(0,-y)**2+.053*sin(4*y)
        for i in (-1,0,1):
            h=(j*5+i*7)%3
            clipped(g,cx+i*.135,y+.013*i,.045,.130,.138,.024,
                    ('way_grit','travertine','butterstone')[h],.013)

    cx, cy, spring = .45,.19,.61
    for sign in (-1,1):
        x=cx+sign*.335
        clipped(g,x,cy,.047,.232,.277,.104,'travertine',.019)
        for j in range(4):
            clipped(g,x,cy,.148+j*.111,.184,.230,.109,
                    ('butterstone','travertine','butterstone','way_grit')[j],.008)
        clipped(g,x,cy,.578,.225,.27,.053,'way_chalk',.014)
    for i in range(11):
        a,b=pi*(i+.017)/11,pi*(i+1-.017)/11
        inner=.246
        outer=.423
        def arc(t,r):
            return (cx+r*cos(t),spring+r*sin(t))
        g.front([arc(a,inner),arc(b,inner),arc(b,outer),arc(a,outer)],
                cy-.132-.012*(i==5),.257+.024*(i==5),('butterstone','travertine','way_chalk')[i%3])
        xa,za=arc(a,outer); xb,zb=arc(b,outer)
        g.front([(xa,za),(xb,zb),(xb,1.059),(xa,1.059)],cy-.094,.186,'travertine')
    clipped(g,cx,cy,1.047,.905,.262,.058,'way_chalk',.014)
    clipped(g,cx,cy,1.098,.723,.210,.160,'travertine',.014)
    g.box(cx,cy-.106,1.114,.641,.019,.118,'way_chalk')
    # Distance inscription VIA XII and a laurel carved into the pediment.
    glyphs=[[(0,1),(.5,0),(1,1)],[(.5,0),(.5,1)],[(0,0),(.5,1),(1,0)],[],
            [(0,0),(1,1)],[(.5,0),(.5,1)],[(.5,0),(.5,1)]]
    for j,chain in enumerate(glyphs):
        def letter(p):
            return (cx+(j-3)*.063+(p[0]-.5)*.042,cy-.122,1.145+.057*p[1])
        for a,b in zip(chain,chain[1:]): g.stick(letter(a),letter(b),.008,'way_shadow')
        if j==2: g.stick(letter((.26,.45)),letter((.74,.45)),.006,'way_shadow')
        if j==4: g.stick(letter((0,1)),letter((1,0)),.008,'way_shadow')
    g.front([(cx-.33,1.254),(cx+.33,1.254),(cx,1.435)],cy-.098,.196,'butterstone')
    for sign in (-1,1):
        g.stick((cx+sign*.357,cy-.105,1.263),(cx,cy-.105,1.451),.039,'way_chalk')
        for j in range(4):
            angle=.3+j*.36
            x=cx+sign*.085*sin(angle); z=1.282+.088*(1-cos(angle))
            g.front([(x-sign*.010,z),(x+sign*.021,z+.037),(x+sign*.018,z+.011)],cy-.109,.008,'way_shadow')

    sx,sy=-.44,.25
    lid=Joinery()
    roof(lid,sx,sy,.82,.91,.97,.311,'tile')
    lid.materials=[{'tile':'way_shake','red':'brown_shake','ember':'sun_shake'}.get(k,k) for k in lid.materials]
    place(g,lid,0,0)
    for y in (-.18,.65):
        g.stick((sx-.39,y,.799),(sx+.39,y,.799),.065,'wood')
        for side in (-1,1):
            x=sx+side*.36
            clipped(g,x,y,.050,.123,.128,.087,'way_grit',.014)
            g.stick((x,y,.11),(x,y,.81),.072,'oak')
            g.stick((x,y,.621),(x-side*.15,y,.795),.049,'sap')
            g.stick((x,y,.810),(sx,y,1.085),.059,'oak')
    for col in range(7):
        t=col/6
        g.box(sx-.37+.114*col,.660,.107,.109,.037,.50+.054*sin(pi*t),'way_umber')
    for sign in (-1,1):
        g.stick((sx,.695,.18),(sx+sign*.346,.695,.61),.040,'oak')
    g.stick((sx-.373,.694,.17),(sx+.373,.694,.17),.041,'sap')
    for j in range(7):
        def cloth(i,t):
            f=i/7
            return (sx-.43+.86*f,-.208-.373*t,.85-.14*t-.048*sin(pi*t)-.025*sin(pi*f))
        for l,h in ((0,.5),(.5,1)):
            q=[cloth(j,l),cloth(j+1,l),cloth(j+1,h),cloth(j,h)]
            g.rings([q,[(x,y,z-.011) for x,y,z in q]],'tent_cream' if j%3 else 'linen')
        a,b=cloth(j,1),cloth(j+1,1)
        g.front([(a[0],a[2]),(b[0],b[2]),(b[0]-.004,b[2]-.037),((a[0]+b[0])/2,a[2]-.079),(a[0],a[2]-.040)],
                a[1],.014,'tent_cream')
    for x in (sx-.39,sx+.39):
        g.stick((x,-.55,.05),(x,-.55,.70),.039,'oak',n=6)
    for j,x in enumerate((-.72,-.52,-.27)):
        sack(g,x,-.126,.395-.045*(j%2),.069+.009*j,.181+.016*j,'sacking')
        g.stick((x+.021,-.126,.571),(x+.04,-.157,.813),.012,'wicker_tie',n=5)
    for x,y,r,h in ((-.71,.27,.115,.31),(-.46,.38,.13,.34)): barrel(g,x,y,.05,r,h)
    for x,y,r,h,clay in ((-.13,-.37,.102,.26,'butterstone'),(-.325,-.34,.096,.238,'terracotta')):
        vase(g,x,y,.052,r,h,clay)
        g.pillar(x,y,.052+h*.63,r*.939,r*.904,h*.049,'way_azure',8)
    tx,ty=-.46,-.72
    clipped(g,tx,ty,.048,.72,.272,.064,'travertine',.019)
    for d in (-1,1):
        clipped(g,tx,ty+d*.11,.109,.678,.045,.139,'butterstone',.009)
        clipped(g,tx+d*.316,ty,.110,.047,.200,.139,'butterstone',.009)
    clipped(g,tx,ty,.172,.612,.177,.010,'water',.009)
    for j in range(3):
        x=tx+(j-1)*.18
        g.front([(x-.069,.180),(x,.224),(x+.069,.180),(x,.136)],ty-.137,.008,'travertine')
        g.front([(x-.048,.180),(x,.208),(x+.048,.180),(x,.152)],ty-.141,.006,'way_chalk')
    clipped(g,tx-.26,ty+.107,.233,.17,.096,.117,'travertine',.014)
    tube(g,[(tx-.26,ty+.057,.29),(tx-.26,ty-.004,.28),(tx-.26,ty-.012,.189)],.012,'water',5)
    fx,fy=-.80,.11
    g.stick((fx,fy,.05),(fx,fy,1.89),.043,'oak',.026,n=8)
    spun(g,fx,fy,[(1.876,.024),(1.90,.043),(1.968,.003)],8,['brass','brass'])
    for z in (1.518,1.826): g.pillar(fx,fy,z,.027,.027,.028,'brass',8)
    def silk(t,v,yoff=0):
        tx=t-.32*max(0,2*t-1)*(1-2*abs(v-.5))
        return (fx+.016+.92*tx,fy+.051*sin(7*tx)+yoff,1.848+.041*sin(5*tx)-.059*tx-v*(.335-.074*tx))
    for i in range(7):
        for lo,hi in ((0,.5),(.5,1)):
            q=[silk(i/7,lo),silk((i+1)/7,lo),silk((i+1)/7,hi),silk(i/7,hi)]
            g.rings([q,[(x,y+.005,z) for x,y,z in q]],'team')
    for offset in (-.009,.014):
        rim=[silk(.21+.068*cos(i*pi/6),.50+.190*sin(i*pi/6),offset) for i in range(13)]
        tube(g,rim,.005,'brass',4)
        for i in range(0,12,2): g.stick(silk(.21,.5,offset),rim[i],.008,'brass')
    # Roadside grasses colonize the edges of the stonework and the shaded trough.
    for k,(x,y) in enumerate(((-.79,-.73),(-.64,-.87),(-.91,.42),(-.09,.65),
                              (.83,.30),(.82,.48),(.66,-.52),(.25,.70),(.07,-.72))):
        for i in range(9):
            a=i*2.40+.57*k; dx,dy=cos(a),sin(a); h=.055+.018*((i+k)%4)
            p=(x+.035*dx,y+.035*dy,.049)
            blade=[p,(p[0]+.017*dx-.011*dy,p[1]+.017*dy+.011*dx,.077),
                   (p[0]+.043*dx,p[1]+.043*dy,.049+h),
                   (p[0]+.017*dx+.011*dy,p[1]+.017*dy-.011*dx,.077)]
            face(g,blade,'way_sage' if i%4==0 else 'way_olive',(dx,dy,.5))
    return [('trade_waystation',g)]


TURRET_PAINT = {
    'cast_bronze': ('c59758','bronze'), 'scroll_gold': ('f5cb7c','bronze'),
    'latten': ('c5a96f','armour'), 'blackened': ('45413a','armour'),
    'old_oak': ('895e40','wood'), 'honey_oak': ('b8824f','wood'),
    'stone_drum': ('ac9e81','stone'), 'stone_lip': ('d4c5a8','marble'),
    'dark_joint': ('6e6759','stone'), 'patina': ('706d54','bronze'),
    'stone_orb': ('979486','granite'), 'boss_shadow': ('503729','wood'),
}


def turret_base(g, wood):
    from royal_masonry import spun
    n, r = (14,.304) if wood else (12,.345)
    z_top = .195 if wood else .152
    skin = 'old_oak' if wood else 'stone_drum'
    spun(g,0,0,[(0,r),(.033,r),(.043,r-.008),(z_top-.025,r-.029),
                (z_top-.019,r-.016),(z_top,r-.016)],n,
         ['dark_joint','stone_lip',skin,'latten','cast_bronze'],pi/n)
    g.materials[-1] = 'honey_oak' if wood else 'stone_lip'
    for i in range(n):
        a = tau*(i+1)/n
        for row in range(1 if wood else 2):
            lo,hi=(.025,z_top-.026) if wood else (.023+row*.054,.073+row*.054)
            mid=a+(.045 if row else 0)
            pts=[]
            for h,rad in ((lo,r-.004-row*.009),(hi-.007,r-.008-(.015 if wood else row*.009)),
                          (hi,r-.013-(.015 if wood else row*.009))):
                for b in (mid-pi/n+.012,mid+pi/n-.012):
                    pts.append((rad*cos(b),rad*sin(b),h))
            g.solid(pts,[(0,1,3,2),(2,3,5,4)],'honey_oak' if wood and i%4==1
                    else 'stone_lip' if not wood and (i+row)%4==2 else skin)
    # An enameled escutcheon remains legible on a crowded battlement.
    x, y = .03, -r+.002
    for scale,depth,ink in ((1,y,'scroll_gold'),(.86,y-.006,'team')):
        outline=[(x+scale*dx,.085+scale*dz) for dx,dz in
                 ((-.084,.083),(.083,.083),(.079,.012),(.052,-.030),(0,-.069),(-.054,-.032),(-.079,.006))]
        g.front(outline,depth,.012,ink)
    g.front([(x,.132),(x+.013,.109),(x+.008,.096),(x+.026,.104),(x+.022,.088),
             (x+.006,.083),(x,.057),(x-.006,.083),(x-.022,.088),(x-.026,.104),
             (x-.008,.096),(x-.013,.109)],y-.010,.006,'scroll_gold')
    return z_top


def turret_springald():
    from gen_courts import tube
    from royal_masonry import spun
    g=Joinery()
    z=turret_base(g,True)
    spun(g,0,.023,[(z,.145),(.218,.156),(.230,.111),(.294,.081),(.312,.113)],10,
         ['blackened','scroll_gold','old_oak','latten'])
    # One continuous gilded fascia curves upwards into opposing volutes.
    for side in (-1,1):
        knots=[(.03,-.092,.315,.069),(.14,-.064,.302,.061),(.25,-.020,.321,.055),
               (.349,.038,.361,.045),(.412,.091,.409,.036),(.449,.13,.471,.031)]
        loops=[]
        for x,y,h,w in knots:
            loops.append([(side*x,y+dy,h+dz) for dy,dz in
                          ((-.035,-w*.65),(-.033,w*.62),(-.019,w),(.030,w*.74),
                           (.034,-w*.58),(.017,-w*.93))])
        g.rings(loops,['cast_bronze']+['old_oak','scroll_gold','honey_oak','old_oak','cast_bronze','latten']*5+['latten'])
        # Raised acanthus lines sweep across the face, separate from its bright border.
        pts=[(side*x,y-.036,h+d) for (x,y,h,w),d in zip(knots,(0,.016,-.010,.005,-.003,.009))]
        tube(g,pts,.005,'scroll_gold',4)
        for x,y,h in ((.17,-.061,.31),(.29,-.006,.33)):
            g.front([(side*(x-.028),h-.010),(side*x,h+.018),(side*(x+.018),h+.019),
                     (side*(x+.006),h+.003)],y-.027,.008,'scroll_gold')
        curl=[(.422,.433),(.455,.455),(.479,.476),(.481,.502),(.466,.519),
              (.442,.518),(.428,.503),(.431,.485),(.448,.480),(.454,.491)]
        g.front([(side*x,h) for x,h in curl],.104,.041,'cast_bronze')
        tube(g,[(side*x,.100,h+.003) for x,h in curl[1:-1]],.005,'scroll_gold',4)
        tube(g,[(side*.444,.126,.485),(side*.26,.15,.476),(side*.063,.16,.466)],
             .008,'patina',5)
    g.stick((-.065,.16,.466),(.065,.16,.466),.013,'patina',n=5)
    for i in range(10):
        a=tau*i/10
        g.pillar(.262*cos(a),.262*sin(a),z-.001,.013,.007,.011,'scroll_gold',5)
    for offset in (-.145,-.070,.070,.145):
        span=(.260**2-offset**2)**.5
        g.stick((offset,-span,z),(offset,span,z),.0035,'boss_shadow',n=4)
    g.rings([[(sx*w,y,z+dz) for sx,dz in ((-1,-h),(1,-h),(1,h),(-1,h))]
             for y,z,w,h in ((-.187,.324,.048,.048),(-.13,.335,.068,.060),
                             (.145,.392,.051,.042),(.186,.409,.037,.037))],'honey_oak')
    for y,z,w in ((-.175,.326,.11),(-.11,.343,.144),(.131,.391,.111)):
        g.bevel_box(0,y,z-.045,w,.018,.089,'cast_bronze',.006)
    return [('turret_springald',g)]


def turret_cannon():
    from gen_courts import tube
    g=Joinery()
    z=turret_base(g,False)
    # A closed bronze casting with a dark enamel face and a chased annular border.
    casting=[(.317,.038),(.315,.069),(.292,.090),(.264,.084),(.248,.118),(.230,.125),
             (.210,.119),(.184,.115),(.152,.127),(.126,.128),(.115,.115),(-.047,.106),
             (-.072,.119),(-.099,.118),(-.113,.103),(-.302,.096),(-.329,.106),
             (-.349,.122),(-.378,.127),(-.383,.116),(-.383,.091),(-.381,.077)]
    def point(y,r,a):
        return (r*cos(a),y,.325-.226*y+r*sin(a))
    n=12
    tones=['boss_shadow','patina','cast_bronze','scroll_gold','cast_bronze','latten',
           'cast_bronze','cast_bronze','scroll_gold','latten','cast_bronze','scroll_gold',
           'cast_bronze','latten','cast_bronze','patina','scroll_gold','cast_bronze',
           'scroll_gold','latten','boss_shadow']
    g.rings([[point(y,r,tau*i/n) for i in range(n)] for y,r in casting],
            ['cast_bronze']+[k for k in tones for _ in range(n)]+['boss_shadow'])
    for side in (-1,1):
        # Broad baroque scroll feet and shallow cast decoration on the visible cheeks.
        silhouette=[(-.187,z),(-.192,z+.021),(-.159,z+.037),(-.132,z+.093),(-.115,z+.121),
                    (-.073,z+.144),(-.044,z+.133),(-.025,z+.109),(.035,z+.072),
                    (.108,z+.052),(.161,z+.026),(.166,z),(.110,z),(.067,z+.020),(-.105,z)]
        g.rings([[(side*x,y,h) for y,h in silhouette] for x in (.082,.115)],'cast_bronze')
        tube(g,[(side*.117,y,h) for y,h in silhouette[1:8]],.006,'scroll_gold',4)
        face_angle=0 if side==1 else pi
        for y,rad in ((.025,.111),(-.218,.102)):
            ys=(.052,.023,-.002,-.024,-.050,-.049,-.026)
            angles=(.34,.57,.68,.65,.42,.19,.29)
            tube(g,[point(y+t,rad,face_angle+side*a) for t,a in zip(ys,angles)],.004,'scroll_gold',4)
    for u,v,h,r in ((.235,.195,.064,.063),(.305,.120,.052,.051),(.316,.219,.052,.052),(.282,.177,.132,.049)):
        g.rings([[(u+r*w*cos(i*tau/7+.17),v+r*w*sin(i*tau/7+.17),h+r*k) for i in range(7)]
                 for w,k in ((.46,-.87),(.93,-.36),(.91,.38),(.39,.89))],'stone_orb')
    return [('turret_cannon',g)]


FIELD_PAINT = {
    'weathered': ('836445','bark'), 'heartwood': ('d6aa73','wood'),
    'ironwork': ('646568','armour'), 'umber': ('493c36','wood'),
    'coir': ('ca9a59','rope'), 'fieldrock': ('9f947e','granite'),
    'weeds': ('88955a','leaf'), 'coal': ('443734','granite'),
    'copperlip': ('c28b58','bronze'), 'pitch': ('ffffff','pitch'),
    'glowing': ('ffd598','ember_glow'), 'glowing_red': ('df7350','ember_glow'),
}


def folded_pennon(g, x, y, h, w, drop, horizontal=False):
    """Double-sided folded team textile, with a forked hem."""
    if horizontal:
        shape = [(0,0),(.33,-.025),(.69,-.07),(1,-.05),(.72,-.42),(1,-.78),
                 (.61,-.70),(.28,-.94),(0,-1)]
    else:
        shape = [(0,0),(.5,-.03),(1,0),(.98,-1),(.5,-.68),(.03,-.95)]
    pleat = [(x+w*u, y+.018*sin(2*pi*u+.45*v), h+v*drop) for u,v in shape]
    g.rings([pleat, [(a,b+.005,c) for a,b,c in pleat]], 'team')


def field_stakes():
    from landmark6_carving import hoop
    g=Joinery()
    # Each worn patch silhouettes the feet without giving a field prop a square plinth.
    for i in range(3):
        x=-.305+i*.305
        rim=[(x+(.185+.016*sin(3*j+i))*cos(j*tau/11),
              (.191+.033*cos(2*j+i))*sin(j*tau/11)) for j in range(11)]
        g.rings([[(a,b,0) for a,b in rim],[(x+.90*(a-x),.89*b,.016+.004*sin(k+i))
                 for k,(a,b) in enumerate(rim)]],'soil' if i%2 else 'grass')
    for i in range(5):
        x=-.37+.176*i
        lean=Vector((.015*sin(i),.33+.018*cos(i),.39+.025*sin(2*i)))
        foot=Vector((x,-.19+.012*sin(i),.014))
        u=Vector((1,0,0)); v=lean.cross(u).normalized()
        outline=[u*cos(tau*j/7)+v*sin(tau*j/7) for j in range(7)]
        rings=[[foot+t*lean+(.041 if t<.6 else .038)*n for n in outline] for t in (0,.61,.78)]
        rings.append([foot+lean+.013*u+.004*n for n in outline])
        g.rings(rings,['weathered']+['weathered']*14+['heartwood' if j%3 else 'oak' for j in range(7)]+['heartwood'])
        g.stick((x+.042,.154,.009),(x-.013,-.136,.273),.063,'weathered',.051,n=6)
        center=foot+.49*lean
        if i%2==0:
            for k in range(2):
                hoop(g,center+(k-.5)*.016*lean.normalized(),u,v,.049,.008,'coir',8)
    g.stick((-.453,-.022,.183),(.448,-.014,.202),.084,'oak',n=7)
    for x in (-.24,.021,.238):
        g.stick((x-.020,-.018,.19),(x+.020,-.018,.19),.096,'ironwork',n=7)
    g.stick((-.41,-.06,.016),(-.397,-.055,.526),.027,'oak',n=6)
    g.pillar(-.397,-.055,.526,.021,.002,.042,'brass',6)
    folded_pennon(g,-.395,-.054,.507,.222,.106,True)
    rng=Random(10077)
    for i in range(17):
        x,y=rng.uniform(-.415,.42),rng.uniform(-.172,.153)
        for j in range(3):
            a=2.4*j+x*11
            g.solid([(x-.008*sin(a),y+.008*cos(a),.005),
                     (x+.008*sin(a),y-.008*cos(a),.005),
                     (x+.023*cos(a),y+.023*sin(a),rng.uniform(.029,.069))],[(0,1,2)],'weeds')
    return [('field_stakes',g)]


def turret_boiling_oil():
    from landmark6_carving import hoop
    from royal_masonry import spun
    g=Joinery()
    cx,cy=-.023,.038
    for s in (-1,1):
        for t in (-1,1):
            foot=(cx+s*.255,cy+t*.199,.009)
            g.stick(foot,(cx+s*.229,cy+t*.17,.262),.062,'oak',.057)
            g.stick((foot[0],foot[1],.027),(cx+s*.115,cy+t*.168,.195),.043,'weathered')
        g.stick((cx-.274,cy+s*.17,.181),(cx+.27,cy+s*.17,.181),.067,'heartwood')
        g.stick((cx+s*.219,cy-.19,.203),(cx+s*.219,cy+.208,.203),.064,'oak')
    # Continuous turned silhouette with a rolled lip, inner wall and oil meniscus.
    spun(g,cx,cy,[(.176,.080),(.181,.117),(.210,.157),(.257,.180),(.325,.184),
                   (.365,.170),(.387,.153),(.396,.169),(.408,.169),(.414,.158),
                   (.402,.147),(.378,.144)],14,
         ['ironwork','ironwork','ironwork','ironwork','ironwork','ironwork',
          'copperlip','copperlip','copperlip','ironwork','ironwork'])
    g.pillar(cx,cy,.378,.144,.144,.002,'pitch',16)
    for x in (-.084,.084):
        g.stick((cx+x,cy-.183,.177),(cx+x,cy+.183,.177),.035,'ironwork')
    for s in (-1,1):
        p=Vector((cx+s*.168,cy-.035,.345))
        g.stick(p,p+Vector((s*.038,0,0)),.034,'copperlip',n=6)
        hoop(g,p+Vector((s*.039,0,-.029)),(0,1,0),(0,0,1),.037,.008,'ironwork',10)
    for j in range(12):
        a=tau*j/12
        base=Vector((cx+.17*cos(a),cy+.17*sin(a),.36))
        g.stick(base,base+Vector((.009*cos(a),.009*sin(a),.002)),.014,'copperlip',n=4)
    # Low basket in the foreground: dark charcoal over a softly lit ember bed.
    x,y=-.193,-.192
    g.pillar(x,y,.009,.074,.087,.027,'ironwork',10)
    g.pillar(x,y,.036,.074,.086,.052,'glowing_red',11)
    for j in range(8):
        a=tau*j/8
        g.stick((x+.073*cos(a),y+.073*sin(a),.029),
                (x+.099*cos(a),y+.099*sin(a),.158),.011,'ironwork',n=4)
    for z,r in ((.072,.086),(.143,.099)):
        hoop(g,(x,y,z),(1,0,0),(0,1,0),r,.009,'ironwork',10)
    for j in range(10):
        a=2.4*j; r=.023*(j%4)
        g.pillar(x+r*cos(a),y+r*sin(a),.078+.008*(j%3),.033,.022,.039,
                 ('coal','glowing','coal','glowing_red')[j%4],5,a)
    g.stick((.267,.093,.033),(.267,.093,.437),.024,'oak',n=6)
    g.stick((.236,.093,.431),(.39,.093,.431),.019,'copperlip',n=6)
    folded_pennon(g,.265,.091,.424,.12,.186)
    return [('turret_boiling_oil',g)]


RECIPES = [
    ('rich_gold_mine', 'nature', rich_gold_mine, MINE_PAINT, 1.4, .88, 2200),
    ('rich_stone_mine', 'nature', rich_stone_mine, MINE_PAINT, 1.4, .90, 2200),
    ('trade_waystation', 'buildings', trade_waystation, ROAD_PAINT, 1.84, None, 6500),
    ('field_stakes', 'buildings', field_stakes, FIELD_PAINT, .84, None, 1200),
    ('turret_boiling_oil', 'props', turret_boiling_oil, FIELD_PAINT, .9, None, 1400),
    ('turret_springald', 'props', turret_springald, TURRET_PAINT, .9, None, 1500),
    ('turret_cannon', 'props', turret_cannon, TURRET_PAINT, .9, None, 1500),
]


def harvest_nodes(obj, labels):
    """Split the painted outcrop at tier boundaries while retaining one shared atlas."""
    source = obj.data
    for i, label in enumerate(labels):
        mesh = source.copy()
        mesh.name = f'Mineral surface {i}'
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            layer = bm.verts.layers.int['harvest_part']
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v[layer] != i], context='VERTS')
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.attributes.remove(mesh.attributes['harvest_part'])
        mesh.update()
        node = bpy.data.objects.new(label, mesh)
        bpy.context.collection.objects.link(node)
    bpy.data.objects.remove(obj, do_unlink=True)


def build_model(name, batches, paint, span, height, budget):
    art = Joinery()
    part_ids = []
    for i, (_, part) in enumerate(batches):
        offset = len(art.verts)
        art.verts.extend(part.verts)
        art.faces.extend(tuple(offset+j for j in face) for face in part.faces)
        art.materials.extend(part.materials)
        part_ids.extend([i]*len(part.verts))
    lo, hi = [Vector([op(v[j] for v in art.verts) for j in range(3)]) for op in (min, max)]
    center = Vector(((hi.x+lo.x)/2, (hi.y+lo.y)/2, lo.z))
    d = hi-lo
    # The outcrops occupy a full geology tile; architectural props keep their proportions.
    scale = (Vector((span/d.x, span/d.y, height/d.z)) if height is not None
             else Vector((1,1,1))*(span/max(d.x,d.y)))
    art.verts = [(v-center)*scale for v in art.verts]

    colors = STONE_COLORS | {'water':'e0f2f0'} | {key:rgb for key,(rgb,_) in paint.items()}
    profiles = SURFACE | {'water':'water'} | {key:kind for key,(_,kind) in paint.items()}
    obj = art.object('Mineral brushwork' if len(batches)>1 else name,palette(colors),ao=True)
    mesh = obj.data
    kinds = [profiles[k] for k in art.materials]
    if len(batches)>1:
        mesh.attributes.new('harvest_part','INT','POINT').data.foreach_set('value',part_ids)
    if 'native_gold' in kinds:
        mesh.attributes.new('metal_face','INT','FACE').data.foreach_set(
            'value',[int(k=='native_gold') for k in kinds])
    coatings = {}
    if 'water' in kinds:
        coatings['water'] = make_pbr_material('MAT_TROUGH_WATER',(.17,.49,.51,1),.21,.07)
    if 'pitch' in kinds:
        coatings['pitch'] = make_pbr_material('MAT_DARK_OIL',(.037,.025,.014,1),.22,.12)
    if 'ember_glow' in kinds:
        coatings['ember_glow'] = make_pbr_material('MAT_EMBERS',(.83,.17,.029,1),.79,
            emission_color=(1,.215,.026,1), emission_strength=.90)
    finish_pbr(obj, ['gold' if k=='native_gold' else k for k in kinds], emissive_materials=coatings)
    if 'native_gold' in kinds:
        # Both materials use the same packed texture/UVs. Only the lode draw calls sparkle.
        metal = mesh.materials[0].copy()
        metal.name = 'Native gold ore'
        # Weathered native metal retains a honey-colored diffuse response in skylight.
        swatches = sorted({'gold' if k=='native_gold' else k for k in kinds})
        slot = swatches.index('gold')
        cols = int(np.ceil(np.sqrt(len(swatches))))
        orm = next(n.image for n in metal.node_tree.nodes if n.type=='TEX_IMAGE' and n.image.name.endswith(' ORM'))
        size = orm.size[0]
        cell = size//cols
        pixels = np.empty((size,size,4),dtype=np.float32)
        orm.pixels.foreach_get(pixels.ravel())
        x,y = slot%cols*cell, slot//cols*cell
        pixels[y:y+cell,x:x+cell,1:3] = (.34,.57)
        orm.pixels.foreach_set(pixels.ravel())
        orm.update()
        orm.pack()
        mesh.materials.append(metal)
        marker = mesh.attributes['metal_face']
        for p in mesh.polygons:
            if marker.data[p.index].value:
                p.material_index = len(mesh.materials)-1
        mesh.attributes.remove(marker)
    mesh.calc_loop_triangles()
    triangles = len(mesh.loop_triangles)
    if not 0 < triangles <= budget:
        raise ValueError(f'{name}: {triangles} triangles, limit {budget}')
    if len(batches)>1:
        harvest_nodes(obj,[label for label,_ in batches])
    return triangles


def main():
    root, only = generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models')
    for name, folder, make, paint, span, height, budget in selected_assets(RECIPES,only):
        reset_scene()
        count = build_model(name,make(),paint,span,height,budget)
        export_glb(str(root/folder/(name+'.glb')),export_yup=True,
                   export_vertex_color='ACTIVE',export_tangents=True)
        print(f'[M10] {name}: {count}/{budget} triangles',flush=True)


if __name__ == '__main__':
    main()

