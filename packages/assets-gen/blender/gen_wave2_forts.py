"""Single-tile Shield Kingdom curtain, gatehouse and slate-roofed watchtower."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, shield
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_royal import square_flag
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, lancet, place, remove_buried_faces, royal_palette, spun


def cut_stone(g, left, right, low, high, depth, stone, nick):
    """Eight chiselled corners; the shaded returns disappear into the mortar backing."""
    bevel = min(.009, (right-left)*.12, (high-low)*.12)
    if right-left < .155:
        # The small tower voussoirs need a lit brow and two reveal edges. Give
        # their lower joint to the recessed structural mortar behind the relief.
        front = [(left,-depth,low),(right,-depth,low),(right,-depth,high-bevel),
                 (right-bevel,-depth*.6,high),(left+nick,-depth*.6,high),
                 (left,-depth,high-nick)]
        back = [(left,.005,low),(right,.005,low),(right,.005,high),(left,.005,high)]
        g.solid(front+back,[(0,1,2,5),(5,2,3,4),(0,5,9,6),(1,7,8,2),
                            (4,3,8,9),(3,2,8),(4,9,5)],stone)
        return
    corners = [(left+bevel,low),(right-nick,low),(right,low+nick),
               (right,high-bevel),(right-bevel,high),(left+nick,high),
               (left,high-nick),(left,low+bevel)]
    cx, cz = (left+right)/2, (low+high)/2
    outline = [(x, .005, z) for x,z in corners]
    face = [(cx+(x-cx)*.97, -depth, cz+(z-cz)*.92) for x,z in corners]
    # This is a relief bonded to a solid core. Omit the buried rear cap.
    g.solid(outline+face, [(8,9,10,11,12,13,14,15)]+
            [(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)],stone)


def courses(g, x, y, z, width, height, rows, across, angle=0, seed=0):
    patch = Joinery()
    for j in range(rows):
        edges = [0] + [(i + (.49 if j%2 else 0) + .067*sin(i*3.3+j*4.1+seed))/across
                       for i in range(0 if j%2 else 1,across)] + [1]
        for i,(a,b) in enumerate(zip(edges,edges[1:])):
            pattern = (i*13 + j*7 + seed) % 19
            color = ('mossstone' if j==0 and pattern%3 else
                     'stone' if pattern<6 else 'creamstone' if pattern==11 else 'ashlar')
            cut_stone(patch,(a-.5)*width+.002,(b-.5)*width-.002,
                      j*height/rows+.002,(j+1)*height/rows-.002,
                      .008+.005*(pattern%4)/3,color,.008+.005*(pattern%3))
    place(g,patch,x,y,z,angle)


def merlons(g, width, y, z, count, depth):
    pitch = width/count
    for i in range(count):
        x = (i+.5)*pitch-width/2
        w = min(.15,pitch*.66)
        points = [(x-w/2-.009,z),(x+w/2+.009,z),(x+w/2,z+.042),
                  (x+w/2,z+.131),(x+w/2-.014,z+.146),
                  (x-w/2+.014,z+.146),(x-w/2,z+.131),(x-w/2,z+.042)]
        g.front(points,y-depth/2,depth,'ashlar')
        clipped(g,x,y,z+.137,w+.012,depth+.012,.028,'creamstone',.010)


def leaf_clumps(g, x, y, scale):
    # Tussocks colonize the damp stone joint. Individual bent blades avoid a flat moss decal.
    for i in range(8):
        a = i*2.40
        xx, yy = x+scale*.031*cos(a)*i/9, y+scale*.023*sin(a)*i/9
        span = (.013+.006*(i%3))*scale
        tip = (xx+span*1.4*cos(a),yy+span*1.4*sin(a),.033+scale*(.034+.007*(i%4)))
        leaf = [(xx-span*.42*sin(a),yy+span*.42*cos(a),.028),
                (xx+span*.42*sin(a),yy-span*.42*cos(a),.028),
                (xx+span*.64*cos(a),yy+span*.64*sin(a),tip[2]*.83),tip]
        g.solid(leaf,[(0,1,2),(0,2,3),(1,3,2)],'lichen' if i%3 else 'leaf')


def bond(left, right, row, count, seed):
    """A staggered bond with full-height joints only where modules meet."""
    cuts = [left]
    for i in range(0 if row % 2 else 1, count):
        u = (i + .5 * (row % 2) + .09 * sin(2.3*i + 1.7*row + seed)) / count
        cuts.append(left + u * (right-left))
    cuts.append(right)
    return zip(cuts, cuts[1:])


def ashlar_body(g, x, width, depth, lantern_niche=False):
    # The mortar spine closes the end face; dressed stones turn the corners.
    inset = .054 if lantern_niche else 0
    g.box(x, inset/2, .057, width-.020, depth-.016-inset, .605, 'mortar')
    for face in (-1, 1):
        if face < 0 and lantern_niche:
            # Recess the lantern between the quoins: even its hood stays inside the pier.
            front = -depth/2+.013
            courses(g,x,front+inset,.06,width,.60,7,2,seed=4)
            for z,h,rows in ((.06,.28,3),(.582,.078,1)):
                g.box(x,front+inset/2,z,width-.004,inset,h,'mortar')
                courses(g,x,front,z,width,h,rows,2,seed=4)
            for sign in (-1,1):
                xx=x+sign*(width/2-.026)
                g.box(xx,front+inset/2,.34,.050,inset,.242,'mortar')
                courses(g,xx,front,.34,.052,.242,3,1,seed=2)
            continue
        courses(g, x, face*(depth/2-.013), .06, width, .60, 7,
                max(2, round(width*6)), 0 if face < 0 else pi, 5+face)
    for side in (-1, 1):
        end = Joinery()
        courses(end, 0, 0, .06, depth-.022, .60, 7, 4, seed=7)
        # End faces are the mating planes, so cut the relief flush at the joint.
        for v in end.verts:
            v.y = max(0, v.y+.008)
        place(g, end, x+side*width/2, 0, yaw=side*pi/2)
    # A narrow external plinth batters back to the coursed masonry above it.
    plinth_depth = .88 if width == 1 else depth
    g.rings([[(x+sx*width/2, sy*d/2, z) for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for d,z in ((plinth_depth,0),(plinth_depth,.02),(depth,.06))], 'mossstone')


def walk(g, x, width, tower=False, reversible=False):
    # The continuous flush mortar slab is exactly level with the flags at their joints.
    # Split the top surface into sandstone flags and thin mortar strips at the same height.
    left, right = x-width/2, x+width/2
    g.box(x, 0, .653, width, .76, .024, 'ashlar')
    def top(a,b,c,d,ink):
        g.solid([(a,c,.68),(b,c,.68),(b,d,.68),(a,d,.68)], [(0,1,2,3)], ink)
    # A two-centimetre drip flashing at the front parapet leaves precisely .52 clear.
    g.bevel_box(x,-.27 if reversible else -.25,.676,width,.020,.014,'mossstone',.002)
    edge, rows = (-.26 if reversible else -.24), 3
    for row in range(rows):
        lo, hi = edge + row*.52/rows, edge + (row+1)*.52/rows
        top(left, right, lo, lo+.0016, 'mortar')
        for col,(a,b) in enumerate(bond(left,right,row,max(1,round(width*5)),3)):
            top(a,a+.0018,lo+.0016,hi,'mortar')
            top(a+.0018,b,lo+.0016,hi,('stone','ashlar','creamstone','ashlar','stone')[(col+row*3)%5])
    for outer in (True, False):
        y, depth = (-.325,.13) if outer else (.33,.10)
        if reversible:
            y, depth = (-.32 if outer else .32), .12
        if tower:
            y, depth = (-.345,.17) if outer else (.355,.15)
        high = .95 if tower else (.80 if outer else .77)
        # Recess the joint backing on every exposed face; a flush cap would
        # intersect the coping's top plane and self-occlude in the sunlight.
        bed = .77 if reversible else high
        g.box(x, y, .676, width-.004, depth-.012, bed-.686, 'mortar')
        for col,(a,b) in enumerate(bond(left,right,0,max(1,round(width*5)),2)):
            top_z = bed if reversible and (a == left or b == right) else high
            g.bevel_box((a+b)/2, y, .68, b-a-.001, depth, top_z-.68,
                        ('stone','ashlar','stone','ashlar')[col%4],.004)
        if not outer and not tower:
            continue
        blocks = 2 if tower else max(2,round(width*3))
        pitch = width/blocks
        for i in range(blocks):
            cx = left+(i+.5)*pitch
            cap = 1.08 if tower else .95
            w = pitch * (.70 if tower else .61)
            spring = bed if reversible else high
            g.bevel_box(cx,y,spring-.003,w,depth-.006,cap-spring-.019,'stone',.005)
            g.bevel_box(cx,y,cap-.023,w+.004,depth,.023,'ashlar',.004)


def standard(g,x,y,top,width,height):
    """Swallowtail wool on a capped bronze rod, with a small gilt sheaf."""
    g.stick((x-width*.59,y,top),(x+width*.59,y,top),.012,'brass',n=8)
    columns=((-0.5,.0,1.),(-.3,-.008,.92),(0,-.003,.70),(.26,-.011,.88),(.5,0,1.))
    def mark(i,t):
        u,fold,tail=columns[i]
        return (x+u*width,y+fold-.005*t,top-.005-t*tail*height)
    for i in range(4):
        quad=[mark(i,0),mark(i+1,0),mark(i+1,1),mark(i,1)]
        g.rings([quad,[(a,b+.002,c) for a,b,c in quad]],'team')
        stripe=[mark(i,.925),mark(i+1,.925),mark(i+1,.948),mark(i,.948)]
        g.solid([(a,b-.001,c) for a,b,c in stripe],[(0,3,2,1)],'brass')
    if width >= .12:
        # Embroidery follows the central folds without becoming a raised shield.
        for offset in (-.10,0,.10):
            xx=x+offset*width
            zz=top-(.31+abs(offset)*.32)*height
            r=width*.047
            g.front([(xx,zz+r*2),(xx+r,zz),(x,zz-r*2),(xx-r,zz)],y-.014,.002,'brass')


def stone_wall(g):
    ashlar_body(g,0,1,.76)
    walk(g,0,1,reversible=True)
    standard(g,0,-.392,.778,.16,.22)


# Each tuple is a set of open faces, counted counterclockwise from Blender -Y
# (glTF south, east, north, west). All node transforms are the tile origin.
JOINT_PORTS = {
    'joint_corner_L': (0,1), 'joint_t': (0,1,3),
    'joint_cross': (0,1,2,3), 'joint_end': (0,),
}


def joint_outline(radius, ports):
    outline = []
    for side in range(4):
        points = [(-radius,-radius)]
        if side in ports:
            points += [(-radius,-.5),(radius,-.5)]
        for u,v in points:
            outline.append(((u,v),(-v,u),(-u,-v),(v,-u))[side])
    return outline


def court_paving(g, ports):
    """Mitred fan courses turn into straight flagstone thresholds at each mouth."""
    g.box(0,0,.671,.098,.098,.009,'ashlar')
    for side in range(4):
        panel = Joinery()
        for row,(near,far,count) in enumerate(((.05,.15,2),(.15,.26,3))):
            for j in range(count):
                u = -1+2*j/count+.004
                v = -1+2*(j+1)/count-.004
                # Planar flags keep the horse walk at one level; thin grooves show the mortar bed.
                panel.solid([(u*near,-near,.68),(u*far,-far+.001,.68),
                             (v*far,-far+.001,.68),(v*near,-near,.68)],
                            [(0,1,2,3)],('stone','ashlar','creamstone','ashlar')[(side+j+row)%4])
        if side in ports:
            for row in range(2):
                for j,(a,b) in enumerate(bond(-.26,.26,row,3,side)):
                    y0 = -.26-row*.12
                    panel.solid([(a,y0-.001,.68),(a,y0-.12,.68),(b-.002,y0-.12,.68),(b-.002,y0-.001,.68)],
                                [(0,1,2,3)],'ashlar' if (row+j)%3 else 'stone')
        place(g,panel,0,0,yaw=side*pi/2)


def joint_stones(ports):
    g = Joinery()
    g.rings([[(x,y,z) for x,y in joint_outline(r,ports)] for r,z in
             ((.44,0),(.44,.023),(.38,.06))], 'mossstone')
    g.rings([[(x,y,z) for x,y in joint_outline(.378,ports)] for z in (.059,.678)], 'mortar')
    court_paving(g,ports)
    for side in range(4):
        f = Joinery()
        if side in ports:
            # Two short returns lead to symmetric low receiver stones at +/-0.50.
            # Both straight-wall headings meet this exact same cut.
            for s in (-1,1):
                courses(f,s*.369,-.44,.06,.119,.607,7,1,s*pi/2,side+4)
                f.bevel_box(s*.32,-.439,.678,.12,.122,.092,'ashlar',.003)
        else:
            courses(f,0,-.369,.06,.74,.608,7,4,seed=3+side)
            f.box(0,-.32,.677,.65,.115,.114,'mortar')
            for j in range(3):
                x = (j-1)*.158
                f.bevel_box(x,-.32,.679,.156,.12,.12,'ashlar' if j%2 else 'stone',.005)
            f.bevel_box(0,-.32,.796,.139,.118,.129,'stone',.006)
            clipped(f,0,-.32,.923,.147,.122,.027,'ashlar',.007)
        place(g,f,0,0,yaw=side*pi/2)
    for sx in (-1,1):
        for sy in (-1,1):
            # Alternating headers and stretchers bond the corner faces through the core.
            for row in range(7):
                w,d = (.142,.111) if row%2 else (.111,.142)
                g.bevel_box(sx*(.385-w/2),sy*(.385-d/2),.060+row*.088,w,d,.086,
                            ('mossstone','ashlar','stone','ashlar')[min(row,3)],.007)
            if (1 if sx>0 else 3) not in ports and (2 if sy>0 else 0) not in ports:
                for k,(offset,w,h) in enumerate(((.362,.165,.21),(.355,.149,.15),(.346,.126,.085))):
                    z = (.032,.242,.392)[k]
                    clipped(g,sx*offset,sy*offset,z,w,w,h,'mossstone' if k==0 else 'stone',.027)
            g.bevel_box(sx*.32,sy*.32,.676,.12,.12,.122,'ashlar',.005)
            g.bevel_box(sx*.32,sy*.32,.796,.12,.12,.131,'stone',.008)
            clipped(g,sx*.32,sy*.32,.924,.124,.124,.026,'creamstone',.008)
    # A flush metal dog ties two corner capstones; the atlas shares the wall's bronze swatch.
    clipped(g,.32,.32,.949,.040,.012,.001,'brass',.002)
    return g


def fort_materials():
    paints = royal_palette()
    paints['mortar'] = (paints['mortar'][0], (.142,.132,.118,1))
    return paints


def dressed_mesh(name, geometry, palette):
    obj = geometry.object(name,palette,ao=True)
    finish_pbr(obj,[PROFILE[key] for key in geometry.materials],texture_size=1024)
    return obj


def build_joints(outdir):
    reset_scene()
    palette = fort_materials()
    shared = None
    for name,ports in JOINT_PORTS.items():
        obj = dressed_mesh(name,joint_stones(ports),palette)
        # Bake ambient occlusion separately so other variants cannot shadow this
        # junction. Each uses the same profiles and atlas coordinates as the curtain.
        if shared is None:
            shared = obj.data.materials[0]
        else:
            obj.data.materials[0] = shared
    export_glb(str(Path(outdir)/'stone_wall_joints.glb'),export_vertex_color='ACTIVE',
               export_tangents=True,export_draco_mesh_compression_enable=False)


def stone_gate():
    span = Joinery()
    # Each voussoir extends through the opening. The joint backing above its
    # extrados leaves a real passage even after the grille lifts.
    spring,rise,radius = .314,.250,.216
    def arc(t,outer):
        return ((radius+outer*.044)*cos(t),spring+(rise+outer*.063)*sin(t))
    for side in (-1,1):
        span.box(side*.238,0,0,.044,.748,spring,'mortar')
        for i in range(4):
            span.bevel_box(side*.238,0,i*spring/4,.044,.76,spring/4-.001,'stone',.003)
    stones=13
    for i in range(stones):
        a,b=i*pi/stones,(i+1)*pi/stones
        span.front([arc(a,0),arc(b,0),arc(b,1),arc(a,1)],-.37,.74,'mortar')
        wedge=[arc(a+.004,0),arc(b-.004,0),arc(b-.004,1),arc(a+.004,1)]
        stone=('ashlar','stone','ashlar','creamstone','ashlar')[i%5]
        if i==stones//2:
            wedge[2]=(wedge[2][0],wedge[2][1]+.008)
            wedge[3]=(wedge[3][0],wedge[3][1]+.008)
        # The raised ring on both portals catches a narrow band of light.
        for y in (-.381,.367):
            span.front(wedge,y,.014,stone)
        lx,lz=arc(a,1)
        rx,rz=arc(b,1)
        span.front([(lx,lz),(rx,rz),(rx,.657),(lx,.657)],-.369,.738,'ashlar')
    walk(span,0,.52)
    for side in (-1,1):
        standard(span,side*.188,-.392,.765,.065,.139)

    parts=[]
    for name,side in (('gate_pier_left',-1),('gate_pier_right',1)):
        g=Joinery()
        x=side*.38
        ashlar_body(g,x,.24,.86,lantern_niche=True)
        walk(g,x,.24,True)
        # Smaller lantern than the watchtower's: preserve the single-cell envelope.
        light=Joinery()
        lamp(light,0,0,0)
        for vertex in light.verts:
            vertex *= .51
        place(g,light,x,-.395,.47)
        parts.append((name,g,(x,0,0)))

    grid=Joinery()
    for i in range(-3,4):
        x=i*.060
        h=spring+rise*(1-(x/radius)**2)**.5+.002
        grid.front([(x-.0075,h),(x+.0075,h),(x+.0075,.055),(x,.012),(x-.0075,.055)],
                   -.129,.018,'wrought')
    for i in range(4):
        z=.105+i*.105
        w=.419 if z<spring else 2*radius*(1-((z-spring)/rise)**2)**.5
        grid.box(0,-.131,z,w,.014,.014,'wrought')
        for j in range(-3,4):
            x=j*.060
            if abs(x)<w/2-.003:
                grid.front([(x,z+.003),(x+.004,z+.007),(x,z+.011),(x-.004,z+.007)],-.140,.004,'iron')
    parts.append(('portcullis',grid,(0,-.12,0)))
    return span,parts


def build_segment(asset_id, outdir):
    # Import after this module is initialized; shared fort painting itself imports cut_stone.
    from m9c_fort_helpers import paint
    reset_scene()
    if asset_id == 'stone_wall':
        g=Joinery()
        stone_wall(g)
        dressed_mesh(asset_id,g,fort_materials())
    elif asset_id == 'stone_gate':
        span,parts=stone_gate()
        paint('gate_arch_span',span,parts)
    else:
        raise ValueError('Unsupported fortification segment: '+asset_id)
    export_glb(str(Path(outdir)/(asset_id+'.glb')),export_yup=True,
               export_vertex_color='ACTIVE',export_tangents=True)
    if asset_id == 'stone_wall':
        build_joints(outdir)


def roof_shell(g, base):
    """Eight faces of swept slate; each course has its own projecting fish-scale toes."""
    heights = (0,.082,.192,.330,.486,.626)
    radii = (.475,.397,.310,.211,.109,.025)
    for k in range(8):
        a = -pi/2+pi/8+k*tau/8
        b = a+tau/8
        for j in range(5):
            n = (5,4,4,3,2)[j]
            r0,r1 = radii[j],radii[j+1]
            def point(u,r,h):
                return (r*(cos(a)*(1-u)+cos(b)*u),r*(sin(a)*(1-u)+sin(b)*u),base+h)
            for i in range(n):
                l,h = i/n,(i+1)/n
                low, high = heights[j],heights[j+1]
                toe = [point(l,r0,low),point((l+h)/2,r0+.004,low-.012),point(h,r0,low)]
                top = [point(h,r1-.005,high),point(l,r1-.005,high)]
                under = [(x,y,z-.020) for x,y,z in toe]
                tint=('slateblue','shale','slateblue','lead')[(i+3*j+2*k)%4]
                g.solid(toe+top+under,[(0,1,3,4),(1,2,3),(0,5,6,1),(1,6,7,2)],
                        [tint,tint,'lead','lead'])
        # A folded lead hip has two exposed planes; its underside rests on slate.
        ridge=[]
        for r,h in zip(radii,heights):
            for lateral,lift in ((-.008,.002),(0,.014),(.008,.002)):
                ridge.append((r*cos(a)-lateral*sin(a),r*sin(a)+lateral*cos(a),base+h+lift))
        g.solid(ridge,[(j*3+i,j*3+i+1,j*3+i+4,j*3+i+3)
                       for j in range(5) for i in range(2)],'lead')


def watch_tower(g):
    clipped(g,0,0,0,.82,.82,.044,'mossstone',.12)
    phase = pi/8
    spun(g,0,0,[(.037,.419),(.088,.420),(.248,.348),(.278,.339),
                (1.18,.297),(1.26,.32),(1.34,.354)],8,
         ['mossstone','ashlar','creamstone','mortar','ashlar','creamstone'],phase)
    # The joints continue across the octagonal corners in alternating half bonds.
    for k in range(8):
        angle=k*pi/4
        for j in range(7):
            z=.283+j*.126
            r=(.338-.042*(z-.278)/.902)*cos(phase)
            courses(g,sin(angle)*r,-cos(angle)*r,z,
                    2*r*.4142,.120,1,2+(j%2),angle,j+2*k)
        r=.326
        post=Joinery()
        post.stick((0,-.012,1.075),(0,-.109,1.337),.067,'oak',.084)
        post.stick((0,.035,1.202),(0,-.105,1.328),.053,'wood')
        place(g,post,sin(angle)*r,-cos(angle)*r,0,angle)
    # Narrow windows are surrounded by a cut surround and recessed amber glass.
    for k in (0,2,4,6):
        face=Joinery()
        lancet(face,0,-.010,0,.112,.257)
        a=k*pi/4
        place(g,face,.308*sin(a),-.308*cos(a),.755 if k%4 else .807,a)
    crest_banner(g,0,-.321,.699,.151,.317)
    spun(g,0,0,[(1.301,.375),(1.326,.404),(1.359,.431),(1.393,.431)],
         8,['wood','oak','dark'],phase)
    for k in range(8):
        a=phase+k*tau/8
        b=a+tau/8
        at=lambda t,r,z:(r*((1-t)*cos(a)+t*cos(b)),r*((1-t)*sin(a)+t*sin(b)),z)
        g.stick(at(0,.384,1.383),at(0,.384,1.738),.043,'wood')
        g.stick(at(0,.397,1.507),at(1,.397,1.507),.039,'sap')
        g.stick(at(0,.396,1.728),at(1,.396,1.728),.043,'oak')
        for i in range(4):
            l,h = i/4+.005,(i+1)/4-.005
            plank=[at(l,.400,1.373),at(h,.400,1.373),at(h,.400,1.483),at(l,.400,1.483)]
            g.rings([plank,[at(l,.381,1.373),at(h,.381,1.373),
                            at(h,.381,1.483),at(l,.381,1.483)]], 'wood' if (i+k)%4 else 'oak')
        for u in (0,1):
            g.stick(at(u,.38,1.593),at(.23 if u==0 else .77,.38,1.728),.031,'oak')
    roof_shell(g,1.749)
    square_flag(g,0,0,2.332,.219,.255)
    lamp(g,-.224,-.279,1.221)
    add_socket('SOCKET_MUZZLE',(0,-.347,1.606))


RECIPES = [('stone_wall',stone_wall),('stone_gate',stone_gate),('watch_tower_feudal',watch_tower)]


def build_mesh(name, recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    remove_buried_faces(g)
    paints=royal_palette()
    paints['wrought']=(paints['iron'][0],(.032,.039,.041,1))
    profiles=PROFILE | {'wrought':'armour'}
    obj=g.object(name,paints,ao=True)
    finish_pbr(obj,[profiles[key] for key in g.materials])
    return obj


def main(directory, only=None):
    for name, recipe in selected_assets(RECIPES,only):
        if name in ('stone_wall','stone_gate'):
            build_segment(name,directory)
            continue
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    main(*generator_args())
