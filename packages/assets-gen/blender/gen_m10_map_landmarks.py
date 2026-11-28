"""Roadside waymark, fluted sanctuary, dipping cliff, hedgerow and packhorse bridge."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from generator_cli import selected_assets
from gen_landscape import chamfer_path, leaf, surface
from pbr_craft import finish_pbr


SWATCHES = {
    'stone': {'ashlar': 'b9aa8a', 'warm': 'c2a887', 'chalk': 'e1d0a7',
              'cap': 'caba99', 'shadow': '75766b', 'cut': '7b674e'},
    'granite': {'granite': '98958b', 'fracture': '726e67', 'wet': '747d73',
                'rust': 'b47448', 'ochre': 'c09856'},
    'earth': {'moss': '798751', 'lichen': '9fa26a'},
    'bark': {'bark': '725945', 'bark_light': '98805f'},
    'endgrain': {'sap': 'cea97e', 'heart': '977354'},
    'leaf': {'leaf_dark': '56744c', 'leaf_mid': '7c9256', 'leaf_tip': 'a4ab67'},
    'berry_skin': {'berry': 'bf5440'},
}
COLORS = {tag: rgb for swatch in SWATCHES.values() for tag, rgb in swatch.items()}
PROFILES = {tag: profile for profile, swatch in SWATCHES.items() for tag in swatch}


def chipped_stone(g, x, y, rx, ry, height, seed, tint):
    rng = Random(seed)
    angle = rng.random() * pi
    corners = [(rx * cos(angle + i*tau/6) * rng.uniform(.78, 1.07),
                ry * sin(angle + i*tau/6) * rng.uniform(.80, 1.06)) for i in range(6)]
    g.rings([[(x+px*scale+.12*rx*t, y+py*scale, height*t*(1+.19*px/rx)) for px,py in corners]
             for t,scale in [(0,.88),(.36,1),(1,.63)]], tint)


def waystone(g):
    # Offset joints in the two foundation courses, lichen collecting on the shoulders.
    for row, (w,d,z,h) in enumerate(((.42,.42,0,.101),(.355,.350,.100,.087))):
        for i in range(2):
            for j in range(2):
                g.bevel_box((i-.5)*w/2, (j-.5)*d/2, z, w/2-.001, d/2-.001, h,
                            ('granite','ashlar','wet','warm')[(i+2*j+row)%4], .008)
    def course(w, d, z, pitch=0, cut=.022):
        return [(x,y,z+pitch*x) for x,y in chamfer_path(0,0,w,d,cut)]
    g.rings([course(.304,.291,.177), course(.32,.303,.21), course(.284,.270,.248)], 'cap')
    lo, hi = course(.284,.270,.242), course(.267,.270,.98,.13, .029)
    # Open the broad front of the shaft and triangulate around the recessed road fork.
    first = len(g.faces)
    g.rings([lo,hi], ['warm']+['ashlar']*8+['cap'])
    del g.faces[first+1], g.materials[first+1]
    front = [lo[0],lo[1],hi[1],hi[0]]
    fork = [(-.016,.443),(.016,.443),(.016,.634),(.083,.732),(.109,.718),
            (.088,.807),(.023,.759),(.052,.758),(0,.674),(-.056,.753),
            (-.028,.754),(-.094,.798),(-.105,.712),(-.081,.730),(-.016,.634)]
    outline = [(p[0],p[2]) for p in front] + fork
    loops = [list(range(4)),list(range(4,len(outline)))]
    edges = [(ring[i-1],j) for ring in loops for i,j in enumerate(ring)]
    verts, _, faces, _, _, owners = delaunay_2d_cdt(
        [Vector(p) for p in outline], edges, loops, 1, 1e-7)
    face_y = lo[0][1]
    for inside, depth, color in ((False,0,'ashlar'), (True,.012,'cut')):
        tris = [face for face, ids in zip(faces,owners) if (1 in ids) == inside]
        surface(g, [(x,face_y+depth,z) for x,z in verts], tris, [color]*len(tris))
    for i, (x,z) in enumerate(fork):
        nx,nz = fork[(i+1)%len(fork)]
        surface(g, [(x,face_y,z),(nx,face_y,nz),(nx,face_y+.012,nz),(x,face_y+.012,z)],
                [(3,2,1,0)], ['fracture' if nx>x else 'warm'])
    g.rings([course(.285,.284,.954,.13), course(.340,.316,.986,.13),
             course(.345,.328,1.066,.26,.031), course(.307,.295,1.088,.26,.028)],
            ['warm']+['shadow']*8+['cap']*8+['chalk']*8+['cap'])
    for j,(x,y,z) in enumerate([(-.065,-.17,.101),(.12,.157,.098),(.09,-.14,.188)]):
        bank = [(x-.054,y),(x-.038,y-.023),(x-.007,y-.014),(x+.024,y-.027),
                (x+.043,y-.011),(x+.031,y+.007),(x-.034,y+.009)]
        g.rings([[(px,py,z-.014) for px,py in bank],
                 [(px,py,z+.006+.003*sin(i*2)) for i,(px,py) in enumerate(bank)]],
                'lichen' if j==2 else 'moss')


def fluted_shaft(g, x, y, radius, levels):
    # Three points per flute form a recessed channel with two distinct lit arrises.
    ring = [(cos(i*tau/30)*r,sin(i*tau/30)*r)
            for i in range(30) for r in [(.86 if i%3==1 else 1)*radius]]
    loops = [[(x+u*scale,y+v*scale,z+slope*u+wobble*sin(7*i*tau/30))
              for i,(u,v) in enumerate(ring)] for z,scale,slope,wobble in levels]
    g.rings(loops, ['warm'] + [c for _ in levels[1:] for c in ('warm','ashlar','cap')*10] + ['chalk'])


def ancient_ruins(g):
    for p,height in [([(-.48,-.20),(-.35,-.29),(-.04,-.19),(.02,-.02),(-.08,.05),(-.43,-.01)],.034),
                     ([(-.12,-.02),(-.055,-.15),(.35,.06),(.39,.23),(.22,.26),(-.045,.11)],.025)]:
        g.horizontal(p,0,height,'granite')
    for x,y,full in [(-.36,-.17,False),(.19,.20,True)]:
        g.bevel_box(x,y,0,.38,.37,.070,'granite',.022)
        g.pillar(x,y,.060,.19,.18,.048,'warm',n=12)
        g.pillar(x,y,.104,.167,.14,.053,'cap',n=12)
        if full:
            fluted_shaft(g,x,y,.132,[(.144,1,0,0),(.47,1.02,0,0),(.84,.92,0,0)])
            g.pillar(x,y,.833,.135,.14,.031,'ochre',n=12)
            g.pillar(x,y,.858,.139,.194,.087,'chalk',n=12)
            g.bevel_box(x,y,.929,.375,.335,.055,'warm',.016)
            # Jagged, cantilevered fragment of architrave and its surviving ochre key frieze.
            g.front([(-.194,1.005),(-.112,.978),(.515,.978),(.476,1.038),
                     (.527,1.076),(.478,1.133),(-.160,1.113),(-.217,1.080)],y-.131,.274,'warm')
            g.front([(-.124,1.098),(.462,1.109),(.496,1.150),(.180,1.149),
                     (.157,1.135),(.130,1.149),(-.096,1.152)],y-.144,.291,'cap')
            for j in range(5):
                a = -.133+.113*j
                path = [(a,1.028),(a,1.082),(a+.079,1.082),(a+.079,1.045),(a+.042,1.045)]
                for p,q in zip(path,path[1:]):
                    g.stick((p[0],y-.132,p[1]),(q[0],y-.132,q[1]),.011,'ochre')
        else:
            fluted_shaft(g,x,y,.139,[(.146,1,0,0),(.524,.96,.34,.015)])
    # Detached drum rests on its reeded side. The front face exposes a mason's dowel socket.
    origin = Vector((.255,-.31,.123))
    axis = Vector((.72,-.55,-.06)).normalized()
    side = axis.cross(Vector((0,0,1))).normalized()
    up = axis.cross(side)
    drum = [side*cos(i*tau/24) + up*sin(i*tau/24) for i in range(24)]
    g.rings([[origin+axis*t+p*rad*(.87 if i%3==1 else 1) for i,p in enumerate(drum)]
             for t,rad in [(-.14,.111),(-.12,.123),(.16,.123),(.174,.116)]],'ashlar')
    g.stick(origin+axis*.172,origin+axis*.175,.047,'cut',n=6)
    vine = [(.175,.076,.969),(.213,.073,.856),(.272,.101,.758),(.295,.121,.673),
            (.314,.180,.589),(.319,.212,.513)]
    for j,(start,end) in enumerate(zip(vine,vine[1:])):
        g.stick(start,end,.014,'moss',.010,5)
        for sign in (-1,1):
            p = Vector(start).lerp(Vector(end),.42 if sign==1 else .84)
            leaf(g,p,p+Vector((sign*.039,-.014,-.045)),.024,('leaf_mid','leaf_tip'))
    for i,(x,y,r) in enumerate([(-.46,.15,.09),(-.20,.27,.105),(-.18,-.32,.073),
                                (-.06,-.13,.067),(.46,.075,.083),(-.48,-.29,.059)]):
        chipped_stone(g,x,y,r,r*.73,r*.78,324+i,('granite','lichen','warm')[i%3])


def cliff_outcrop(g):
    """Stagger the vertical joints across one continuous, iron-bearing bedding plane."""
    rng = Random(9517)

    def ridge(x,y):
        return .595 + .60*x + .09*y

    beds = [(0,.32,-.67,.59,0,[-.28,.12,.42],'granite'),
            (.30,.52,-.69,.62,.05,[-.36,.10],'warm'),
            (.51,.58,-.62,.64,.062,[.08],'rust'),
            (.57,.80,-.63,.67,.085,[-.23,.32],'ashlar'),
            (.78,1.,-.52,.69,.115,[-.04,.43],'warm')]
    for band,(bottom,top,start,end,setback,joints,dye) in enumerate(beds):
        edges = [start,*joints,end]
        for j,(left,right) in enumerate(zip(edges,edges[1:])):
            a = left + (.007 if j else 0)
            b = right - (.007 if j+2<len(edges) else 0)
            center = (a+b)*.5

            def side(x,sign):
                w = .45-.23*abs(x-.06)+.035*sin(7*x+sign)
                return .035+.08*x+(w-setback)*sign+.024*sin(12*x+band)

            af,bf,ar,br = side(a,-1),side(b,-1),side(a,1),side(b,1)
            nick = min(.046,(b-a)*.16)
            outline = [(a+nick,af),(b-nick,bf),(b,bf+.11),(b,br-.10),
                       (b-nick,br),(a+nick,ar),(a,ar-.08),(a,af+.10)]

            def ring(t,inset):
                corners = []
                for i,(x,y) in enumerate(outline):
                    xx = center+(x-center)*(1-inset)+.24*y+.060*t
                    yy = y*(1-inset)+.025*t+.025*sin(i*1.71+j)
                    corners.append((xx,yy,t*ridge(xx,yy)))
                return corners

            shades = [dye]*8 if dye=='rust' else [rng.choice((dye,dye,dye,'granite')) for _ in outline]
            g.rings([ring(bottom,.045),ring(bottom+(top-bottom)*.23,0),ring(top,.052)],
                    ['fracture']+['rust' if dye=='rust' else 'fracture']*8+shades+[dye])
            if band==4 and j!=1:
                x,y = center+.025, -.025 if j==0 else .04
                patch = [(x+u*(b-a),y+v) for u,v in [(-.30,-.022),(-.19,-.065),(.10,-.048),
                         (.29,-.020),(.20,.031),(-.02,.051),(-.24,.034)]]
                g.rings([[(px,py,ridge(px,py)+z) for px,py in patch] for z in (-.006,.006)],
                        'lichen' if j==0 else 'moss')
    for i,(x,y,w,d,h) in enumerate([(-.52,-.35,.17,.115,.16),(.32,-.38,.18,.12,.23),
                                     (.55,.29,.13,.115,.15),(-.38,.30,.11,.12,.12),
                                     (.43,-.30,.155,.092,.30),(-.17,-.43,.09,.07,.10)]):
        chipped_stone(g,x,y,w,d,h,581+i,'granite')


def hedgerow(g):
    rng = Random(957)
    cut = Vector((.515,-.315,.143))
    axis = Vector((.94,-.30,.14)).normalized()
    side = Vector((-axis.y,axis.x,0)).normalized()
    up = axis.cross(side)
    profile = [(side*cos(i*tau/9)+up*sin(i*tau/9))*rng.uniform(.92,1.06) for i in range(9)]

    def rim(center,radius):
        return [center+v*radius for v in profile]

    trunk = [(Vector((-.55,.025,.084)),.079),(Vector((-.30,-.055,.107)),.120),
             (Vector((.08,-.132,.135)),.135),(cut,.119)]
    bands = [('bark','bark_light','bark','moss')[i%4] if i<5 else 'bark' for i in range(9)]
    g.rings([rim(p,r) for p,r in trunk],['bark']+bands*3+['bark'])
    # Successively raised annuli expose the heartwood at the broken end.
    radii = (.105,.080,.072,.048,.040,.020)
    rings = [rim(cut+(side+axis)*(.001+j*.0018),r) for j,r in enumerate(radii)]
    g.rings(rings,['heart']+[tint for tint in ('sap','heart','sap','heart','sap') for _ in profile]+['heart'])
    g.stick((-.01,-.12,.175),(.09,-.22,.34),.070,'bark_light',.034,6)
    g.stick((-.01,-.12,.175),(-.11,-.26,.215),.045,'bark',.018,5)
    g.stick((.09,-.22,.34),(.095,-.223,.344),.033,'sap',.030,6)
    crowns = [(-.38,.13,.26,.20,.38),(-.12,.23,.28,.20,.58),(.17,.25,.23,.19,.43),
              (.34,.075,.22,.18,.34),(-.35,-.12,.22,.18,.30),(-.02,.025,.24,.20,.47)]
    for k,(x,y,w,d,h) in enumerate(crowns):
        base,top = Vector((x+.055,y-.025,.016)),Vector((x-.040,y+.024,h))
        g.stick(base,base.lerp(top,.63),.048,'bark',.016,5)
        angles = [j*tau/7+k*.63+rng.uniform(-.11,.11) for j in range(7)]
        rays = [(cos(a)*w*rng.uniform(.80,1.04),sin(a)*d*rng.uniform(.80,1.04)) for a in angles]
        loops = []
        for t,spread in ((.12,.22),(.36,.87),(.63,.95),(.84,.34)):
            p = base.lerp(top,t)
            loops.append([(p.x+dx*spread,p.y+dy*spread,p.z+(.24*dx-.19*dy)*spread
                           +.022*sin(3*j+k)*spread) for j,(dx,dy) in enumerate(rays)])
        tints = ['leaf_dark']
        for low,high in [('leaf_dark','leaf_mid'),('leaf_mid','leaf_dark'),('leaf_mid','leaf_tip')]:
            tints.extend(high if (i+k)%3==0 else low for i in range(7))
        g.rings(loops,tints+['leaf_mid'])
        # Grow paired leaflets from actual points on the twig to keep clear silhouettes.
        for j in (0,2,5):
            a = angles[j]
            along,across = Vector((cos(a),sin(a),0)),Vector((-sin(a),cos(a),0))
            root = base.lerp(top,.57)
            reach = rng.uniform(.16,.23)
            tip = root+along*reach+Vector((0,0,h*.37))
            g.stick(root,tip,.013,'bark_light',.004,3)
            for t,sign in ((.32,-1),(.52,1),(.72,-1),(.95,1)):
                stem = root.lerp(tip,t)
                end = stem+along*.049+across*(sign*.039)+Vector((0,0,.031 if t>.6 else -.011))
                leaf(g,stem,end,.022,('leaf_mid','leaf_tip'))
        if k in (0,2,4):
            cx,cy,cz = loops[2][4]
            for ox,oy,oz in ((0,0,0),(.030,-.008,-.016),(-.019,.008,.021)):
                px,py,pz = cx+ox,cy+oy,cz+oz
                fruit = [(px+.022*cos(i*tau/5),py+.022*sin(i*tau/5),pz) for i in range(5)]
                fruit += [(px,py,pz-.021),(px,py,pz+.023)]
                g.solid(fruit,[(i,(i+1)%5,p) for p in (5,6) for i in range(5)],'berry')


def pierced_panel(g, x, y, z, width, slope):
    """Carve a quatrefoil aperture clear through a limestone parapet panel."""
    outer=[(1,1),(-1,1),(-1,-1),(1,-1)]
    angles=[pi/4+tau*i/16 for i in range(16)]
    hole=[((.67+.16*cos(4*a))*cos(a),(.67+.16*cos(4*a))*sin(a)) for a in angles]
    ring=outer+hole
    points=[(x+dx*width*.5, y+depth, z+dz*.094+slope*dx*width*.5)
            for depth in (-.032,.032) for dx,dz in ring]
    faces=[]
    # The square frame and its sixteen-sided pierced reveal share the same corner fans.
    for j in range(4):
        a,b=j,(j+1)%4
        h=[4+(4*j+i)%16 for i in range(5)]
        front=[(a,h[1],h[0]),(a,h[2],h[1]),(a,b,h[2]),(b,h[3],h[2]),(b,h[4],h[3])]
        faces.extend(front)
        faces.extend(tuple(idx+20 for idx in tri[::-1]) for tri in front)
        faces.extend((u,v,u+20) for u,v in zip(h,h[1:]))
        faces.extend((v,v+20,u+20) for u,v in zip(h,h[1:]))
    surface(g,points,faces,['chalk']*len(faces))


def stone_bridge(g, eastern=False):
    from royal_masonry import spun
    end, breadth, rail_y = 3.0, .91, .835
    base, rise = (.54,.36) if eastern else (.65,.23)
    road = lambda x: base+rise*(1-(x/end)**2)
    face = 'bluestone' if eastern else 'ashlar'
    tints = ('slate','bluestone','grey') if eastern else ('warm','cap','ashlar')
    trim = 'grey' if eastern else 'chalk'
    def course(x0,x1,y0,depth,bottom,top,tag):
        points=[(x,y,road(x)+h) for y in (y0,y0+depth) for x,h in
                [(x0,bottom),(x1,bottom),(x1,top),(x0,top)]]
        surface(g,points,[(0,1,2,3),(7,6,5,4),(3,2,6,7),(4,5,1,0)],[tag]*4)
    # A full-width barrel vault sits behind the individually faced voussoirs and spandrel courses.
    arches = [(-1.77,.64,.44),(0,.87,.59),(1.77,.64,.44)]
    bands = []
    for cx,radius,crown in arches:
        outer = radius+.10
        bands.append((cx-outer,cx+outer))
        def arc(a, lip):
            return (cx+(radius+lip)*cos(a), .075+(crown+lip)*sin(a))
        for i in range(11):
            a,b = pi*i/11,pi*(i+1)/11
            lo,hi = arc(a,0),arc(b,0)
            pts=[(x,y,z) for y in (-breadth,breadth) for x,z in
                 [lo,hi,(hi[0],road(hi[0])-.028),(lo[0],road(lo[0])-.028)]]
            surface(g,pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4)],[face]*3)
            for side in (-1,1):
                key = i==5 and not eastern
                outerlip = .12 if key else .10
                outline=[arc(a+.012,0),arc(b-.012,0),arc(b-.012,outerlip),arc(a+.012,outerlip)]
                y = side*breadth
                tag='ochre' if key else tints[i%3]
                block=[(x,y+side*d,z) for d in (.032,.001) for x,z in outline]
                quad=[(3,2,1,0),(0,1,5,4),(2,3,7,6)]
                surface(g,block,quad if side<0 else [q[::-1] for q in quad],[tag]*3)
                pts=[arc(b-.012,.101),arc(a+.012,.101)]
                for row in range(2):
                    panel=[]
                    for (x,z),f in [(pts[0],row/2+.02),(pts[1],row/2+.02),
                                    (pts[1],(row+1)/2-.02),(pts[0],(row+1)/2-.02)]:
                        panel.append((x,y+side*.003,z+f*(road(x)-.025-z)))
                    surface(g,panel,[(0,1,2,3) if side<0 else (3,2,1,0)],[tints[(i+row)%3]])
        for side in (-1,1):
            x0,x1 = sorted((cx+side*radius,cx+side*outer))
            g.front([(x0,.07),(x1,.07),(x1,road(x1)-.028),(x0,road(x0)-.028)],-breadth,2*breadth,face)

    for a,b in zip([-end]+[hi for _,hi in bands],[lo for lo,_ in bands]+[end]):
        x=(a+b)/2
        g.front([(a,0),(b,0),(b,road(b)-.027),(a,road(a)-.027)],-breadth,2*breadth,face)
        for row in range(4):
            for j in range(2+(row%2)):
                n=2+row%2
                x0,x1 = a+(b-a)*j/n+.004,a+(b-a)*(j+1)/n-.004
                for sign in (-1,1):
                    coords=[(u,sign*(breadth+.004),v*(road(u)-.03)) for u,v in
                            [(x0,row/4+.01),(x1,row/4+.01),(x1,(row+1)/4-.01),(x0,(row+1)/4-.01)]]
                    surface(g,coords,[(0,1,2,3) if sign<0 else (3,2,1,0)],[tints[(row+j)%3]])
        g.box(x,0,0,b-a+.12,breadth*2+.08,.077,'wet')
        if abs(x)<2:
            for sign in (-1,1):
                loop=[(x-.15,sign*.80),(x+.15,sign*.80),(x+.15,sign*.94),
                      (x,sign*1.12),(x-.15,sign*.94)]
                g.horizontal(loop,0,.23,tints[0])
                g.solid([(px,py,.23) for px,py in loop]+[(x,sign*.89,.44)],
                        [(0,1,2,3,4)]+[(j,(j+1)%5,5) for j in range(5)],trim)

    for i in range(20):
        a=-end+i*.30
        course(a,a+.30,-breadth,2*breadth,-.060,-.008,'shadow')
    for row in range(9):
        cuts=sorted(set([-end,end]+[v for j in range(19) if -end < (v:=-end+j*.36+(row%2)*.18)<end]))
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            yy=-.765+row*.17
            a,b=a+.002,b-.002
            tint = 'slate' if not eastern and row in (1,7) else (('grey','paver','bluestone') if eastern else
                    ('paver','granite','warm'))[(row*7+i*2)%3]
            surface(g,[(a,yy+.002,road(a)),(b,yy+.002,road(b)),(b,yy+.168,road(b)),(a,yy+.168,road(a))],
                    [(0,1,2,3)],[tint])
    stations = [-2.92,-1.97,-.90,0,.90,1.97,2.92] if eastern else [-2.91,-.90,.90,2.91]
    for sign in (-1,1):
        y=rail_y*sign
        for x in stations:
            z=road(x)-.012
            for w,h,offset in [(.195,.047,0),(.145,.193,.047),(.19,.042,.24)]:
                g.box(x,y,z+offset,w,w,h,trim)
            if eastern:
                loops=[[(x+r*cos(i*tau/8),y+r*sin(i*tau/8),z+h+(.033*(i%2) if h==.358 else 0))
                        for i in range(8)] for h,r in [(.282,.040),(.358,.071),(.385,.022)]]
                g.rings(loops,trim)
            else:
                spun(g,x,y,[(z+.282,.042),(z+.301,.035),(z+.335,.065),(z+.370,.052),(z+.396,.014)],8,
                     ['warm','chalk','chalk','cap'])
        for a,b in zip(stations,stations[1:]):
            pieces=2 if eastern else (4 if a<0<b else 3)
            for j in range(pieces):
                x0,x1=a+(b-a)*j/pieces,a+(b-a)*(j+1)/pieces
                course(x0,x1,y-.067,.134,-.022,.035,trim)
                course(x0,x1,y-.044,.088,.205,.245,'lacquer_top' if eastern else trim)
                mid=(x0+x1)/2
                if eastern:
                    course(x0,x1,y-.021,.042,.052,.074,'vermilion')
                    course(x0,x1,y-.016,.032,.123,.141,'vermilion')
                    for x,low,high in [(x0,.068,.210),(mid,.069,.125)]:
                        g.box(x,y,road(x)+low,.038,.042,high-low,'vermilion')
                else:
                    pierced_panel(g,mid,y,(road(x0)+road(x1))/2+.12,x1-x0,(road(x1)-road(x0))/(x1-x0))
    return base,rise


def export_arch_bridge(path,eastern=False):
    g=Joinery()
    base,rise=stone_bridge(g,eastern)
    scale=(2.80 if eastern else 2.60)/6
    g.verts=[v*scale for v in g.verts]
    extra={'bluestone':('818b91','granite'),'grey':('a4aaa9','granite'),'slate':('555d68','granite'),
           'paver':('aba591','stone'),'vermilion':('a4442c','wood'),'lacquer_top':('634535','wood')}
    pigments=palette(COLORS|{k:v[0] for k,v in extra.items()})
    profiles=PROFILES|{k:v[1] for k,v in extra.items()}
    obj=g.object(path.stem,pigments,ao=True)
    finish_pbr(obj,[profiles[k] for k in g.materials],texture_size=1024)
    for key,value in [('bridgeDeckLength',6.),('bridgeDeckWidth',2*.835-.195),
                      ('bridgeDeckBase',base),('bridgeDeckRise',rise)]:
        obj[key]=value*scale
    export_glb(str(path),export_vertex_color='ACTIVE',export_tangents=True,export_extras=True)


# Envelopes here use Blender X/Y/Z, with height last; glTF export maps height to Y.
RECIPES = [
    ('prop_waystone_milestone',waystone,(.42,.42,1.15)),
    ('prop_ancient_ruins',ancient_ruins,(1.35,1.15,1.35)),
    ('prop_cliff_outcrop',cliff_outcrop,(1.45,1.10,1.05)),
    ('prop_hedgerow_bush',hedgerow,(1.25,.95,.65)),
    ('prop_stone_arch_bridge',stone_bridge,(2.60,1.65,.95)),
]


def build_model(path,sculpt,size):
    reset_scene()
    if sculpt is stone_bridge:
        return export_arch_bridge(path)
    g = Joinery()
    sculpt(g)
    # Sink the very lowest bark or broken-stone corners into the local ground plane.
    for v in g.verts:
        v.z = max(0,v.z)
    lo,hi = [Vector([fn(v[i] for v in g.verts) for i in range(3)]) for fn in (min,max)]
    pivot = Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    scale = Vector([extent/(hi[i]-lo[i]) for i,extent in enumerate(size)])
    g.verts = [(v-pivot)*scale for v in g.verts]
    obj = g.object(path.stem,palette(COLORS),ao=True)
    finish_pbr(obj,[PROFILES[tag] for tag in g.materials])
    normal = next(node for node in obj.data.materials[0].node_tree.nodes if node.type=='NORMAL_MAP')
    normal.inputs['Strength'].default_value = .42
    export_glb(str(path),export_vertex_color='ACTIVE',export_tangents=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--only')
    parser.add_argument('--icons-only',type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    recipes = selected_assets(RECIPES,set(args.only.split(',')) if args.only else None)
    if args.icons_only:
        from gen_portraits import photograph, transparent_hud_icon
        args.icons_only.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=args.icons_only) as work:
            for ident,_,_ in recipes:
                pixels,_ = photograph(args.directory/(ident+'.glb'),'props',Path(work)/'exposure.png')
                transparent_hud_icon(pixels,args.icons_only/(ident+'.png'))
    else:
        for ident,sculpt,size in recipes:
            build_model(args.directory/(ident+'.glb'),sculpt,size)


if __name__=='__main__':
    main()
