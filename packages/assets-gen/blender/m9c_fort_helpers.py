"""Western defences. Wall join faces are architectural cross-sections a tile apart."""
from math import cos, pi, sin, sqrt, tau

import bmesh
import bpy
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import add_socket
from gen_royal import square_flag
from gen_wave2_forts import cut_stone
from gen_wave2_timber import PAINT, beacon, breeze, gate_leaf, hewn_log
from hero_royal import PROFILE
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, lancet, opening, place, spun


COLORS = {k: color for k, (color, _) in PAINT.items()} | {
    'ashlar': 'afa99c', 'stone': '9e9b94', 'shell': 'c8c2af', 'creamstone': 'd2c7b2',
    'mortar': '726f68', 'mossstone': '9b9a83', 'dusk': '423f3c', 'glass': 'efa75a',
    'bark': '644c39', 'wood': '896843', 'adze': 'a57d53', 'split': 'b9925f',
    'sap': 'caa478', 'shale': '58697a', 'slateblue': '435467', 'lead': '6e7980',
    'shingle': '83796b', 'shingle_lit': 'a69884', 'shingle_old': '726b63',
    'lichen': '828263', 'gilt': 'd6b16b', 'bronze': '997444', 'wrought': '4c5051',
}
PROFILES = PROFILE | {k: p for k, (_, p) in PAINT.items()} | {
    'shell': 'stone', 'gilt': 'gold', 'wrought': 'armour',
    'shingle': 'wood', 'shingle_lit': 'wood', 'shingle_old': 'wood',
}


def paint(name, frame, movable=()):
    """One shared PBR atlas and AO bake, including across the frame/leaf contact."""
    parts = [(name, 0, len(frame.verts), (0, 0, 0))]
    for part_name, part, pivot in movable:
        first = len(frame.verts)
        place(frame, part, 0, 0)
        parts.append((part_name, first, len(frame.verts), pivot))
    model = frame.object(name, palette(COLORS), ao=True)
    finish_pbr(model, [PROFILES[m] for m in frame.materials])
    if movable:
        # Tessellation of n-gons in finish_pbr adds faces, never vertices.
        assert len(model.data.vertices) == len(frame.verts)
        for part_name, first, end, pivot in reversed(parts):
            mesh = model.data if part_name == name else model.data.copy()
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not first <= v.index < end], context='VERTS')
            offset = Vector(pivot)
            for vertex in bm.verts:
                vertex.co -= offset
            bm.to_mesh(mesh)
            bm.free()
            if part_name != name:
                mesh.name = part_name
                obj = bpy.data.objects.new(part_name, mesh)
                bpy.context.collection.objects.link(obj)
                obj.location = offset


def relief(g, x, y, z, width, height, rows, cols, yaw=0, seed=0, bonded=False):
    """Thin jointed ashlar skins; half-bond courses return to the next facade."""
    f = Joinery()
    tints = ('stone', 'ashlar', 'shell', 'ashlar', 'mossstone', 'ashlar', 'stone')
    for row in range(rows):
        breaks = [0] + [(c + .5*(row % 2) + .065*sin(c*6.8+row*4+seed))/cols
                        for c in range(0 if row % 2 else 1, cols)] + [1]
        for c, (a, b) in enumerate(zip(breaks, breaks[1:])):
            index = row*11+c*17+seed
            left,right=(a-.5)*width+.0015,(b-.5)*width-.0015
            bottom,top=row*height/rows+.002,(row+1)*height/rows-.002
            depth=.007+.002*(index%4)
            tint=tints[index % len(tints)]
            if bonded:
                # Back and lower mortar bed coincide with the shaft. Keep the
                # chipped face and its three sloping, light-catching arrises.
                cut=.011
                front=[(left,-depth,bottom),(right,-depth,bottom),(right,-depth,top-cut),
                       (right-cut,-depth,top),(left,-depth,top)]
                back=[(left-.001,0,bottom),(right+.001,0,bottom),
                      (right+.001,0,top-cut),(right-cut,0,top+.002),(left-.001,0,top+.002)]
                f.solid(front+back,[(0,1,2,3,4),(1,6,7,2),(2,7,8,3),(3,8,9,4),(4,9,5,0)],tint)
            else:
                cut_stone(f,left,right,bottom,top,depth,tint,min(.008,(b-a)*width*.11))
    place(g, f, x, y, z, yaw)


def log_rope(g, points, diameter=.011):
    """Continuous tube around a rail or two stakes, including the visible knot."""
    path = [Vector(p) for p in points]
    loops = []
    for i, p in enumerate(path):
        t = (path[(i+1) % len(path)] - path[i-1]).normalized()
        u = t.cross(Vector((0, 0, 1))).normalized()
        if u.length_squared < .01:
            u = t.orthogonal().normalized()
        v = t.cross(u)
        loops.append([p+diameter*.5*(u*cos(j*tau/5)+v*sin(j*tau/5)) for j in range(5)])
    # Reuse the first ring at the seam. No rope caps inside the binding.
    start = len(g.verts)
    g.verts.extend(v for loop in loops for v in loop)
    for i in range(len(loops)):
        for j in range(5):
            k = (i+1) % len(loops)
            g.faces.append(tuple(start+a*5+b for a,b in ((i,j),(i,(j+1)%5),(k,(j+1)%5),(k,j))))
            g.materials.append('bast')


def escutcheon(g, x, y, z, w, h):
    shape = [(0,-.51),(-.38,-.22),(-.50,.27),(-.43,.46),(0,.50),
             (.43,.46),(.50,.27),(.38,-.22)]
    for inset, depth, mat in ((1,0,'gilt'),(.88,-.009,'team')):
        g.front([(x+u*w*inset,z+v*h*inset) for u,v in shape], y+depth,.014,mat)
    # Silhouette of a gilded fleur-de-lis, legible on the tiny shield face.
    for outline in [[(0,.34),(.09,.15),(.038,-.11),(0,-.19),(-.038,-.11),(-.09,.15)],
                    [(-.32,.10),(-.27,.20),(-.17,.16),(-.03,-.09),(-.13,-.03),(-.23,.06)],
                    [(.32,.10),(.27,.20),(.17,.16),(.03,-.09),(.13,-.03),(.23,.06)],
                    [(-.16,-.10),(.16,-.10),(.14,-.16),(-.14,-.16)],
                    [(0,-.14),(.08,-.26),(0,-.35),(-.08,-.26)]]:
        g.front([(x+u*w,z+v*h) for u,v in outline], y-.017,.004,'gilt')


def shingle_roof(g, z, length, depth, rise, hip=False, slate=False):
    """Staggered hewn shakes on a pitched canopy, or slate courses tapering to a finial."""
    tint = ('slateblue','shale','slateblue','lead') if slate else ('shingle','shingle_old','shingle','shingle_lit')
    eaves=[(-length/2,-depth/2,z),(length/2,-depth/2,z),
           (length/2,depth/2,z),(-length/2,depth/2,z)]
    if hip:
        g.solid(eaves+[(0,0,z+rise)],[(0,3,2,1),(0,1,4),(1,2,4),(2,3,4),(3,0,4)],tint[0])
    else:
        g.solid(eaves+[(-length/2,0,z+rise),(length/2,0,z+rise)],
                [(0,3,2,1),(0,1,5,4),(3,4,5,2),(0,4,3),(1,2,5)],'shingle_old')
    for side in range(4 if hip else 2):
        f = Joinery()
        sign = 1 if hip or side == 0 else -1
        def p(t, u, lift):
            return ((u-.5)*length*(t if hip else 1), sign*depth*.5*t,
                    z+rise*(1-t)+.014*sin(pi*t)+lift)
        strips = 6 if slate else 5
        for row in range(strips):
            top, bottom = row/strips, (row+1)/strips
            count = row+1 if hip else 8
            cuts = [0]+[(i+.5*(row%2))/count for i in range(count+1) if 0<i+.5*(row%2)<count]+[1]
            for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
                raw = (7*row+13*k+side)%11
                toe = bottom+.012*(.5+sin(raw))
                v = [p(top,a,.004),p(top,b,.004),p(toe,b,.015),p(toe+.013,(a+b)/2,.016),p(toe,a,.015)]
                v += [(vx,vy,vz-.015) for vx,vy,vz in v[2:5]]
                top_face=(0,2,3,4) if hip and row==0 else (0,1,2,3,4)
                f.solid(v,[top_face,(2,5,6,3),(3,6,7,4)],tint[raw%4])
        f.stick(p(1,0,-.012),p(1,1,-.012),.038,'lead' if slate else 'wood')
        if hip:
            f.stick(p(0,0,.014),p(1,0,.013),.031,'lead' if slate else 'adze')
        place(g,f,0,0,yaw=side*pi/2 if hip else 0)
    if not hip:
        hewn_log(g,(-length*.5,0,z+rise+.012),(length*.5,0,z+rise+.012),.05,.05,7)


def palisade_joint(g, side):
    """A half stake on each cut plane mates into one whole stake across the tile line."""
    x = .5*side
    loops=[]
    for z, r in ((.018,.063),(.565,.060),(.607,.042),(.682,.002)):
        loops.append([(x-side*r*cos(j*pi/6-pi/2), r*sin(j*pi/6-pi/2),z) for j in range(7)])
    g.rings(loops, ['pale'] + ['wood','adze','bark','adze','wood','bark','bark']
            + ['pale']*7+['split']*7+['pale'])
    for h in (.155,.433):
        g.box(side*.473,.058,h,.054,.033,.043,'adze')
        g.box(side*.473,-.061,h+.010,.054,.020,.020,'bast')
    g.box(side*.470,0,0,.060,.170,.020,'soil')


def palisade_wall():
    g = Joinery()
    g.box(0,0,0,.89,.169,.021,'soil')
    for s in (-1,1):
        palisade_joint(g,s)
    for i in range(1,8):
        x = -.5+i*.125
        y = .004*sin(i*2)
        h = .558+.027*cos(i*3.1)
        hewn_log(g,(x,y,.012),(x,y,h),.132,.123,9)
        phase=tau*.17/9+pi
        loops=[[(x+lean+r*cos(phase+j*tau/9),y+r*sin(phase+j*tau/9),z)
                for j in range(9)] for r,z,lean in ((.061,h-.002,0),(.043,h+.04,.003),(.002,h+.123,.010*sin(i)))]
        g.rings(loops,['pale']+['pale','split','pale','sap','pale','split','sap','adze','pale']*2+['pale'])
    for h in (.155,.433):
        hewn_log(g,(-.451,.060,h+.021),(.451,.060,h+.021),.056,.056,8)
        for dy in (-.060,.060):
            g.stick((-.447,dy,h+.021),(.447,dy,h+.021),.022,'bast',n=7)
        for i in range(-3,4):
            x=i*.125
            for s in (-1,1):
                log_rope(g,[(x+.044*cos(t)+s*.015*sin(t), .073*sin(t),
                             h+.019+s*.032*cos(t)) for t in [j*tau/10 for j in range(10)]])
    escutcheon(g,0,-.089,.37,.240,.271)
    # Sparse butt-stakes shoulder the crossbars without thickening the module ends.
    for x in (-.27,.27):
        hewn_log(g,(x,.144,.012),(x,.067,.385),.044,.033,7)
    # Symmetric tapered earth beneath the rear knee braces centres the footprint.
    clipped(g,0,0,0,.744,.353,.019,'soil',.042)
    paint('palisade_wall',g)


def palisade_gate():
    g = Joinery()
    for s in (-1,1):
        palisade_joint(g,s)
        x=s*.393
        clipped(g,x,0,0,.151,.265,.059,'mossstone',.018)
        hewn_log(g,(x,0,.051),(x,0,.939),.150,.131,10)
        for h in (.115,.65,.862):
            g.pillar(x,0,h,.078,.078,.030,'iron',10)
        for y in (-.102,.102):
            g.stick((x,y,.710),(x-s*.151,y,.881),.042,'wood')
            g.box(x,y,.852,.065,.065,.267,'adze')
            g.stick((x,y,1.017),(x-s*.10,y,1.097),.027,'adze')
    for y in (-.145,.145):
        hewn_log(g,(-.451,y,.810),(.451,y,.810),.073,.073,8)
        g.box(0,y,.878,.845,.04,.106,'adze')
        for i in range(-5,6):
            g.box(i*.071,y+.015,.866,.069,.028,.110+.008*cos(i),'wood' if i%3==0 else 'split')
        g.box(0,y,.961,.87,.058,.030,'wood')
    for i in range(-5,6):
        g.box(i*.074,0,.832,.072,.33,.031,'split' if i%3 else 'adze')
    shingle_roof(g,1.103,.906,.443,.222)
    for sy in (-1,1):
        g.box(0,sy*.238,1.088,.895,.018,.028,'wood')
    for x in (-.40,.40):
        for sy in (-1,1):
            g.stick((x,sy*.204,1.102),(x,0,1.328),.041,'adze')
    crest_banner(g,0,-.171,.982,.177,.252)
    parts=[]
    for s,name in ((-1,'gate_leaf_left'),(1,'gate_leaf_right')):
        part=Joinery()
        gate_leaf(part,s)
        part.stick((s*.044,-.064,.20),(s*.29,-.064,.62),.035,'adze')
        parts.append((name,part,(s*.324,0,0)))
    paint('palisade_gate',g,parts)


def stone_joint(g,s):
    # Identical wall sections on both ends of both stone modules, including mouldings.
    for z,d,h,mat in ((0,.352,.038,'mossstone'),(.038,.329,.069,'ashlar'),
                       (.107,.297,.036,'shell'),(.143,.256,.435,'stone'),
                       (.578,.288,.036,'shell'),(.614,.302,.040,'ashlar')):
        g.box(s*.464,0,z,.072,d,h,mat)
    for j in range(4):
        for sy in (-1,1):
            g.box(s*.464,sy*.13,.15+j*.105,.072,.012,.100,
                  ('ashlar','stone','shell','ashlar')[j])


def stone_wall():
    g=Joinery()
    for s in (-1,1):
        stone_joint(g,s)
    for z,d,h,mat in ((0,.352,.038,'mossstone'),(.038,.329,.069,'ashlar'),
                       (.107,.297,.036,'shell'),(.143,.256,.435,'mortar'),
                       (.578,.288,.036,'shell'),(.614,.302,.040,'ashlar')):
        g.box(0,0,z,.857,d,h,mat)
    for s in (-1,1):
        relief(g,0,s*.128,.143,.855,.435,4,5,0 if s==-1 else pi)
        for x in (-.362,-.119,.119,.362):
            clipped(g,x,s*.137,.528,.053,.055,.057,'ashlar',.006)
    for x in (-.332,0,.332):
        clipped(g,x,0,.651,.204,.241,.168,'mortar',.009)
        for s in (-1,1):
            relief(g,x,s*.119,.653,.201,.16,2,2,0 if s==-1 else pi)
        clipped(g,x,0,.811,.225,.269,.045,'shell',.013)
    for sy in (-1,1):
        g.box(0,sy*.131,.680,.020,.010,.104,'dusk')
    escutcheon(g,0,-.156,.412,.170,.206)
    # Counterpart on the rear pulls the silhouette back to the module's centre.
    for x in (-.22,.22):
        g.stick((x,.135,.219),(x,.148,.397),.046,'mossstone',.037)
    paint('stone_wall',g)


def stone_gate():
    g=Joinery()
    for s in (-1,1):
        stone_joint(g,s)
    clipped(g,0,0,0,.849,.668,.027,'mossstone',.022)
    for i in range(6):
        clipped(g,(i-2.5)*.10,0,.025,.097,.648,.012,'ashlar' if i%3 else 'stone',.006)
    for s in (-1,1):
        x=s*.359
        g.box(x,0,.027,.174,.464,.663,'mortar')
        clipped(g,x,0,.027,.207,.516,.087,'mossstone',.013)
        clipped(g,x,0,.112,.199,.493,.031,'creamstone',.008)
        for sy in (-1,1):
            angle=0 if sy==-1 else pi
            relief(g,x,sy*.232,.143,.168,.544,5,2,angle)
            part=Joinery()
            crest_banner(part,0,0,.716,.098,.251)
            place(g,part,x,sy*.243,0,angle)
            g.box(x+s*.056,sy*.239,.290,.015,.013,.106,'dusk')
        relief(g,s*.446,0,.144,.462,.541,5,3,s*pi/2)
    # Exposed extrados, spring, voussoirs and arch soffit. The tunnel is open.
    r,spring,rise=.273,.390,.243
    def arc(t,band):
        return ((r+band)*cos(t),spring+(rise+band)*sin(t))
    for j in range(13):
        a,b=j*pi/13,(j+1)*pi/13
        band=.069+(.023 if j==6 else 0)
        wedge=[arc(a+.003,0),arc(b-.003,0),arc(b-.003,band),arc(a+.003,band)]
        g.front(wedge,-.252-(.008 if j==6 else 0),.504+(.016 if j==6 else 0),
                'creamstone' if j%4==2 else 'ashlar')
        left,right=arc(a,band-.005),arc(b,band-.005)
        g.front([left,right,(right[0],.755),(left[0],.755)],-.222,.444,'mortar')
    for s in (-1,1):
        g.box(0,s*.217,.735,.860,.050,.063,'shell')
        g.box(0,s*.224,.794,.860,.076,.049,'ashlar')
        for k in range(-4,5):
            clipped(g,k*.084,s*.232,.689,.049,.047,.053,'stone',.008)
    for s in (-1,1):
        g.box(s*.411,0,.735,.061,.412,.105,'ashlar')
    for k in range(-4,5):
        for j in (-1,0,1):
            clipped(g,k*.087,j*.116,.734,.085,.113,.025,'shell' if (k+j)%4==0 else 'ashlar',.006)
    for sx in (-1,1):
        for sy in (-1,1):
            clipped(g,sx*.366,sy*.177,.82,.142,.153,.148,'ashlar',.010)
            clipped(g,sx*.366,sy*.177,.957,.150,.160,.028,'shell',.009)
    for s in (-1,1):
        for x in (-.203,0,.203):
            clipped(g,x,s*.219,.832,.091,.084,.090,'ashlar',.007)
    escutcheon(g,0,-.259,.746,.112,.125)
    # The client lifts the grille alone. These oak leaves stand folded against
    # the rear jambs, keeping the portal usable throughout the 0.43 m lift.
    parts=[]
    for s,name in ((-1,'gate_leaf_left'),(1,'gate_leaf_right')):
        door=Joinery()
        for k in range(5):
            yy=.012+k*.047
            h=.47+.06*cos(k*.4)
            door.box(s*.260,yy,.04,.026,.045,h,'wood' if k%2 else 'adze')
        for z in (.155,.414):
            door.box(s*.241,.107,z,.019,.212,.023,'wrought')
            for yy in (.037,.126,.192):
                door.stick((s*.225,yy,z+.012),(s*.244,yy,z+.012),.014,'gilt',n=6)
        parts.append((name,door,(s*.260,0,0)))
    grille=Joinery()
    for k in range(-3,4):
        x=k*.073
        top=spring+rise*sqrt(1-(x/r)**2)+.028
        grille.front([(x-.011,top),(x+.011,top),(x+.011,.158),(x,.113),(x-.011,.158)],
                     -.075,.025,'wrought')
    for z,hw in ((.193,.260),(.306,.260),(.421,.255),(.531,.195)):
        grille.box(0,-.082,z,2*hw,.019,.019,'iron')
        for k in range(-3,4):
            if abs(k*.073)<hw-.008:
                grille.stick((k*.073,-.097,z+.010),(k*.073,-.084,z+.010),.014,'brass',n=5)
    parts.append(('portcullis',grille,(0,0,0)))
    paint('stone_gate',g,parts)


def outpost():
    g=Joinery()
    for sx in (-1,1):
        for sy in (-1,1):
            xx,yy=sx*.343,sy*.343
            clipped(g,xx,yy,0,.191,.191,.079,'mossstone',.021)
            clipped(g,xx,yy,.078,.170,.170,.068,'shell',.013)
            hewn_log(g,(xx,yy,.139),(sx*.236,sy*.236,1.164),.116,.097,8)
            for z,t in ((.226,.08),(.662,.51),(1.027,.86)):
                g.pillar(xx*(1-.31*t),yy*(1-.31*t),z,.060,.060,.025,'iron',8)
    for side in range(4):
        f=Joinery()
        f.stick((-.315,-.315,.31),(.315,-.315,.31),.067,'wood')
        f.stick((-.305,-.305,.357),(.240,-.245,1.036),.065,'adze')
        f.stick((.305,-.292,.357),(-.240,-.232,1.036),.055,'wood')
        f.box(0,-.289,1.064,.674,.089,.091,'wood')
        for xx in (-.293,.293):
            f.stick((xx*.83,-.242,.922),(xx,-.291,1.085),.056,'adze')
            f.box(xx,-.288,1.141,.057,.062,.527,'wood')
            f.stick((xx,-.288,1.530),(xx*.48,-.288,1.679),.049,'adze')
        f.box(0,-.294,1.403,.625,.043,.036,'split')
        for i in (-2,-1,1,2):
            f.box(i*.109,-.29,1.160,.033,.037,.238,'adze')
        for x in ((-.20,.20) if side==0 else (0,)):
            crest_banner(f,x,-.308,1.387,.148 if side==0 else .39,.159)
        place(g,f,0,0,yaw=side*pi/2)
    for i in range(-4,5):
        g.box(i*.069,0,1.145,.068,.651,.025,'split' if i%4==0 else 'adze')
    for xx in (-.089,.089):
        hewn_log(g,(xx,-.408,.018),(xx,-.303,1.163),.039,.036,6)
    for i in range(11):
        t=(i+.42)/11
        yy=-.408+.105*t
        g.stick((-.095,yy, .018+1.145*t),(.095,yy,.018+1.145*t),.032,'split',n=6)
    for yy in (-.291,.291):
        g.stick((-.346,yy,1.661),(.346,yy,1.661),.057,'wood')
        for sx in (-1,1):
            g.stick((sx*.37,yy,1.648),(0,yy,1.942),.050,'adze')
    roof=Joinery()
    shingle_roof(roof,1.665,.799,.766,.287)
    place(g,roof,0,0,yaw=pi/2)
    light=Joinery()
    beacon(light,0)
    light.verts=[v*.43 for v in light.verts]
    place(g,light,.194,-.170,1.174)
    breeze(g,-.021,0,2.061,.350,.074)
    g.stick((-.021,0,1.915),(-.021,0,2.102),.029,'wood',n=6)
    add_socket('SOCKET_FIRE_01',(.194,-.170,1.303))
    add_socket('SOCKET_MUZZLE',(0,-.29,1.43))
    paint('outpost',g)


def battered(g, z, w0, w1, height, pigment, bevel):
    def ring(w, h):
        r=w/2
        b=bevel
        return [(x,y,h) for x,y in ((-r+b,-r),(r-b,-r),(r,-r+b),(r,r-b),
                                      (r-b,r),(-r+b,r),(-r,r-b),(-r,-r+b))]
    g.rings([ring(w0,z),ring(w1,z+height)],pigment)


def side_face(g, f, side, radius, z=0):
    a=side*pi/2
    place(g,f,radius*sin(a),-radius*cos(a),z,a)


def oak_portal(g,y,z,w,h):
    spring=z+h-w/2
    for i in range(5):
        x=(i-2)*w/5
        a,b=x-w*.094,x+w*.094
        crown=lambda t:spring+sqrt(max(0,(w/2)**2-t*t))
        g.front([(a,z),(b,z),(b,crown(b)),(x,crown(x)),(a,crown(a))],
                y,.038,'wood' if i%3 else 'adze')
    for level in (.25,.62):
        g.box(0,y-.004,z+level*h,.91*w,.017,.024,'wrought')


def watch_tower():
    g=Joinery()
    battered(g,0,.845,.803,.082,'mossstone',.055)
    battered(g,.079,.805,.614,.291,'mortar',.040)
    clipped(g,0,0,.362,.635,.635,.061,'ashlar',.031)
    battered(g,.417,.566,.548,.996,'mortar',.026)
    clipped(g,0,0,1.402,.578,.578,.068,'shell',.022)
    for s in range(4):
        f=Joinery()
        for row in range(3):
            r=.402-(row+.5)*.095/3
            relief(f,0,-r,.093+row*.087,2*r-.060,.085,1,4,seed=row+s,bonded=True)
        for row in range(7):
            r=.284-row*.0015
            relief(f,0,-r,.424+row*.140,2*r-.043,.138,1,4,seed=row+s,bonded=True)
            for sign in (-1,1):
                f.box(sign*(r-.032),-r,.428+row*.140,.085 if row%2==0 else .075,
                      .051,.131,'shell' if row%3 else 'ashlar')
        if s!=0:
            lancet(f,0,-.310,.637,.118,.242)
        lancet(f,0,-.296,1.041,.102,.216)
        if s==0:
            oak_portal(f,-.338,.098,.185,.414)
            opening(f,0,-.371,.103,.095,.239,.165,.037,.045)
            for k in range(3):
                clipped(f,0,-.391+k*.026,.012,.230-.01*k,.067,.027*(k+1),'shell',.008)
        for xx in (-.220,-.088,.088,.220):
            f.front([(xx-.030,1.381),(xx+.030,1.381),(xx+.045,1.454),(xx-.045,1.454)],
                    -.328,.065,'ashlar')
        place(g,f,0,0,yaw=s*pi/2)
    clipped(g,0,0,1.459,.683,.683,.063,'ashlar',.028)
    for s in range(4):
        f=Joinery()
        for x in (-.255,0,.255):
            clipped(f,x,0,1.521,.064,.063,.042,'shell',.004)
            f.stick((x,0,1.558),(x,0,1.764),.051,'ashlar',n=6)
            clipped(f,x,0,1.752,.074,.073,.036,'creamstone',.005)
        for xx in (-.1275,.1275):
            opening(f,xx,-.020,1.754,.096,.030,.121,.027,.045)
        f.box(0,0,1.512,.541,.049,.035,'ashlar')
        for xx in (-.186,-.065,.065,.186):
            f.box(xx,0,1.545,.026,.034,.071,'oak')
        f.box(0,0,1.612,.544,.045,.024,'oak')
        side_face(g,f,s,.265)
    spun(g,0,0,[(1.589,.086),(1.602,.090),(1.631,.071),(1.705,.052),
                 (1.731,.037),(1.747,.022)],12,['gilt','bronze','bronze','brass','bronze'])
    g.box(0,0,1.741,.029,.021,.077,'wrought')
    g.stick((-.26,0,1.817),(.26,0,1.817),.044,'wood')
    clipped(g,0,0,1.916,.738,.738,.048,'wood',.016)
    shingle_roof(g,1.954,.762,.762,.473,hip=True,slate=True)
    breeze(g,0,0,2.503,.297,.061)
    crest_banner(g,0,-.308,1.441,.138,.294)
    add_socket('SOCKET_MUZZLE',(0,-.261,1.693))
    paint('watch_tower_feudal',g)


def keep_tower():
    g=Joinery()
    battered(g,0,1.84,1.82,.068,'mossstone',.070)
    battered(g,.066,1.812,1.598,.295,'mortar',.047)
    battered(g,.355,1.607,1.510,1.025,'mortar',.041)
    for side in range(4):
        a=side*pi/2
        f=Joinery()
        for j in range(7):
            z=.078+j*.181
            r=(.910-(z-.068+.070)*.365) if j<2 else .807-(z-.355+.070)*.048
            relief(f,0,-r,z,2*r-.076,.179,1,6,seed=8*side+j,bonded=True)
            for sx in (-1,1):
                xx=sx*(r-.058)
                f.box(xx,-r,z,.174 if j%2 else .129,.077,.169,'ashlar' if j%3 else 'shell')
        # Continuous blue-glazed band just above the sloping plinth.
        f.front([(-.814,.375),(.814,.375),(.810,.448),(-.810,.448)],-.834,.035,'team')
        if side==0:
            oak_portal(f,-.866,.132,.368,.630)
            opening(f,0,-.893,.125,.194,.351,.276,.046,.074,gothic=True)
            for j in range(3):
                clipped(f,0,-.860+j*.067,.016,.488-.019*j,.126,.038*(j+1),'shell',.016)
        else:
            for x in (-.324,.324):
                lancet(f,x,-.807,.608,.115,.271,glow=False)
        for x in (-.472,0,.472):
            if side!=0 or x==0:
                f.front([(x-.025,.897),(x+.025,.897),(x+.024,1.055),
                         (x,1.099),(x-.024,1.055)],-.785,.017,'dusk')
                f.front([(x-.008,.910),(x+.008,.910),(x+.008,1.040),(x,1.062),(x-.008,1.040)],
                        -.788,.009,'glass')
        if side==0:
            for x in (-.491,.491):
                crest_banner(f,x,-.818,1.324,.218,.578)
        # Teeth of the machicolation table support the projecting wall walk.
        for k in range(-4,5):
            x=k*.157
            f.front([(x-.037,1.264),(x+.037,1.264),(x+.047,1.369),(x-.047,1.369)],
                    -.806,.086,'ashlar')
            f.box(x,-.808,1.343,.094,.076,.052,'shell')
        f.box(0,-.784,1.379,1.599,.108,.097,'ashlar')
        f.box(0,-.795,1.470,1.619,.131,.045,'shell')
        for k in (-2,-1,0,1,2):
            x=k*.234
            clipped(f,x,-.768,1.509,.127,.100,.127,'ashlar',.009)
        place(g,f,0,0,yaw=a)
    clipped(g,0,0,1.365,1.578,1.578,.116,'mortar',.041)
    for i in range(6):
        for j in range(6):
            x,y=(i-2.5)*.231,(j-2.5)*.231
            g.solid([(x+u,y+v,1.489) for u,v in ((-.113,-.110),(.102,-.110),(.114,-.102),
                                                   (.114,.113),(-.113,.113))],[(0,1,2,3,4)],
                    ('stone','ashlar','shell','ashlar')[(i*11+j*13)%4])
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*.690,sy*.690
            for z,w0,w1,h,m in ((1.163,.130,.262,.141,'stone'),(1.301,.249,.320,.103,'shell'),
                                  (1.401,.323,.323,.226,'ashlar'),(1.622,.347,.340,.033,'shell')):
                part=Joinery()
                battered(part,z,w0,w1,h,m,.018)
                place(g,part,x,y)
            for dx in (-1,1):
                for dy in (-1,1):
                    g.box(x+dx*.111,y+dy*.111,1.654,.105,.105,.128,'ashlar')
                    g.box(x+dx*.111,y+dy*.111,1.773,.111,.111,.024,'shell')
            g.box(x,y+sy*.164,1.468,.021,.010,.103,'dusk')
            g.box(x+sx*.164,y,1.468,.010,.021,.103,'dusk')
    # An open paved roof gives the corner towers and central gonfalon clear silhouettes.
    spun(g,0,0,[(1.48,.124),(1.528,.113),(1.549,.071),(1.586,.052)],
         8,['shell','ashlar','gilt'],pi/8)
    square_flag(g,0,0,1.576,.625,.581)
    for k in range(3):
        clipped(g,-.42+k*.080,.478,1.488,.071,.261,.037,'wood',.006)
    add_socket('SOCKET_MUZZLE',(0,-.736,1.617))
    add_socket('SOCKET_RALLY',(0,-.885,.053))
    paint('keep_tower',g)


FORT_RECIPES = {f.__name__: f for f in (
    outpost, palisade_wall, palisade_gate, stone_wall, stone_gate, keep_tower)}
FORT_RECIPES['watch_tower_feudal'] = watch_tower
