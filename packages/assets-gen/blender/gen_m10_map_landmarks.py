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


def stone_bridge(g):
    spring, span, breadth = .11,.93,.70
    ashlar = ('ashlar','warm','granite','ashlar','cap','warm','ashlar')

    def deck(x):
        return .752-.231*(x/span)**2

    def arc(t,outer=False,crown=0):
        return ((span if outer else .758)*cos(t),spring+((.503+crown) if outer else .398)*sin(t))

    def slab(x0,x1,y,depth,base,height,tag):
        g.front([(x0,deck(x0)+base),(x1,deck(x1)+base),(x1,deck(x1)+base+height),
                 (x0,deck(x0)+base+height)],y,depth,tag)

    # A stone barrel vault spans the full width. Only the voussoirs stand proud.
    count = 13
    for i in range(count):
        a,b = i*pi/count,(i+1)*pi/count
        p,q = arc(a,True),arc(b,True)
        g.front([arc(a),arc(b),q,p],-breadth,2*breadth,'shadow')
        g.front([q,p,(p[0],deck(p[0])),(q[0],deck(q[0]))],-breadth,2*breadth,'ashlar')
        key = i==count//2
        lo,hi = a+.011,b-.011
        facing = [arc(lo),arc(hi),arc(hi,True,.038 if key else 0),arc(lo,True,.038 if key else 0)]
        lip = .048 if key else .025
        for y in (-breadth-lip,breadth-.009):
            g.front(facing,y,lip+.009,'chalk' if key else ashlar[i%len(ashlar)])
        # The two exposed spandrel courses stop at the outer edge of the vault.
        for row,(lower,upper) in enumerate(((.018,.49),(.525,.985))):
            for side in (-1,1):
                face = []
                for t,f in [(b-.009,lower),(a+.009,lower),(a+.009,upper),(b-.009,upper)]:
                    px,pz = arc(t,True)
                    face.append((px,side*(breadth+.001),pz+f*(deck(px)-pz)))
                winding = (0,1,2,3) if side<0 else (3,2,1,0)
                surface(g,face,[winding],[ashlar[(i+row*3)%len(ashlar)]])

    for end in (-1,1):
        x = .866*end
        g.box(x,0,0,.255,1.49,spring+.025,'wet')
        for bank in (-1,1):
            heel = bank*.666
            footprint = [(x-.115,heel),(x+.115,heel),(x+.08,bank*.778),
                         (x,bank*.825),(x-.08,bank*.778)]
            for z,h,tint in [(0,.114,'wet'),(.114,.146,'granite'),(.260,.042,'moss'),(.302,.060,'cap')]:
                g.horizontal(footprint,z,h,tint)
        for j,top in enumerate((.398,.267,.133)):
            low,high = span+j*(1.30-span)/3,span+(j+1)*(1.30-span)/3
            cx,width,depth = end*(low+high)/2,high-low,1.40+.064*j
            g.box(cx,0,0,width,depth,top-.027,'granite')
            g.box(cx,0,top-.027,width-.003,depth+.008,.027,'cap')

    for lane in range(5):
        y = (lane-2.5)*.247
        joints = [-.90+j*.25+(lane%2)*.117 for j in range(9)]
        cuts = [-span]+[x for x in joints if -span+.05<x<span-.05]+[span]
        for n,(a,b) in enumerate(zip(cuts,cuts[1:])):
            slab(a+.004,b-.004,y+.002,.243,-.006,.030,ashlar[(n*3+lane*2)%len(ashlar)])
    for side in (-1,1):
        cy = side*.678
        for i in range(9):
            a,b = -span+i*2*span/9,-span+(i+1)*2*span/9
            endpost = i in (0,8)
            wall = .161 if endpost else .135
            slab(a+.003,b-.003,cy-.065,.130,-.005,wall,ashlar[(i+2)%len(ashlar)])
            slab(a+.005,b-.005,cy-.084,.168,wall-.006,.049,'chalk' if endpost else 'cap')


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
