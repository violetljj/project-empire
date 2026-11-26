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


def stone_wall(g):
    # A metrical X span, front towards -Y. The mortar webs reach the adjoining tile.
    clipped(g,0,0,0,1,.65,.052,'mossstone',.019)
    g.box(0,0,.045,.974,.338,.637,'mortar')
    for face in (-1,1):
        courses(g,0,face*.169,.052,1,.628,6,4,0 if face==-1 else pi,4)
        courses(g,face*.487,0,.052,.338,.628,6,2,face*pi/2,8)
    for side in (-1,1):
        x = side*.346
        for sign in (-1,1):
            part = Joinery()
            part.front([(-.065,.035),(.065,.035),(.054,.098),(.035,.460),(-.035,.460),(-.054,.098)],
                       -.019,.078,'mossstone')
            # Pitched face caps the battered buttress against the stepped stringcourse.
            part.rings([[(-w,-depth,h),(w,-depth,h),(w,.082,h),(-w,.082,h)]
                        for w,depth,h in ((.071,.082,.049),(.055,.061,.20),(.039,.010,.43),
                                          (.031,-.022,.488))],'stone')
            place(g,part,x,sign*.204,0,0 if sign==-1 else pi)
    g.box(0,0,.676,1,.408,.055,'creamstone')
    g.box(0,-.150,.730,1,.103,.093,'stone')
    merlons(g,1,-.149,.820,4,.115)
    for x in (-.375,-.125,.125,.375):
        g.stick((x,.164,.438),(x,.286,.660),.061,'oak')
    for i in range(10):
        g.box(-.45+i*.1,.223,.651,.096,.203,.035,'wood' if i%3==1 else 'oak')
    crest_banner(g,0,-.193,.645,.209,.321)
    for x in (-.405,-.302,.266,.392):
        leaf_clumps(g,x,-.24,1.0)


def stone_gate(g):
    r, spring, rise = .262,.365,.232
    # Keep the arch open from front to rear, including above the recessed ironwork.
    clipped(g,0,0,0,1,.71,.043,'mossstone',.024)
    for side in (-1,1):
        x = side*(.50+r)/2
        width = .50-r
        g.box(x-side*.0065,0,.043,width-.013,.43,.647,'mortar')
        courses(g,side*.487,0,.045,.428,.635,6,3,side*pi/2,7)
        for sign,angle in ((-1,0),(1,pi)):
            courses(g,x,sign*.215,.045,width,.635,6,2,angle,3)
        clip_width = width-.004
        clipped(g,x,0,.044,clip_width,.491,.069,'mossstone',.015)
        clipped(g,x,0,spring-.029,clip_width,.477,.047,'creamstone',.012)

    n = 11
    def arc(t,band):
        return (cos(t)*(r+band), spring+sin(t)*(rise+band))

    for i in range(n):
        a, b = i*pi/n, (i+1)*pi/n
        trim = .081+(.023 if i==n//2 else 0)
        g.front([arc(a+.005,0),arc(b-.005,0),arc(b-.005,trim),arc(a+.005,trim)],
                -.255-(.012 if i==n//2 else 0),.51+(.024 if i==n//2 else 0),
                'creamstone' if i%3==2 or i==n//2 else 'ashlar')
        g.front([arc(a,trim-.008),arc(b,trim-.008),
                 (arc(b,trim-.008)[0],.807),(arc(a,trim-.008)[0],.807)],
                -.207,.414,'mortar')
    # A full-width lintel and shallow parapets frame a cobbled upper guard walk.
    g.box(0,0,.740,1,.466,.067,'ashlar')
    clipped(g,0,0,.801,1,.507,.060,'creamstone',.011)
    for side in (-1,1):
        g.box(0,side*.184,.857,.995,.097,.077,'ashlar')
        merlons(g,1,side*.182,.928,5,.107)
    for i in range(10):
        g.box(-.45+i*.1,0,.86,.096,.245,.026,'stone' if i%3 else 'mossstone')
    for side in (-1,1):
        lamp(g,side*.365,-.286,.509)
        shield(g,side*.375,-.255,.127,.116,.139)
    crest_banner(g,0,-.224,.919,.212,.206)

    # Silhouette of the raised iron teeth remains readable against the open passage.
    for i in range(-3,4):
        x = i*.070
        high = spring + rise*(max(0,1-(x/r)**2)**.5)
        tooth = .170+.022*(abs(i)%2)
        g.front([(x-.011,high+.016),(x+.011,high+.016),(x+.011,tooth+.052),
                 (x,tooth),(x-.011,tooth+.052)],-.067,.029,'wrought')
    for z,w in ((.305,.51),(.414,.488),(.493,.400)):
        g.box(0,-.074,z,w,.027,.021,'wrought')
        for i in range(-3,4):
            if abs(i*.070)<w/2-.008:
                g.front([(i*.070,z-.002),(i*.070+.008,z+.009),(i*.070,z+.020),
                         (i*.070-.008,z+.009)],-.090,.006,'iron')
    for i in range(5):
        g.box((i-2)*.105,0,.043,.101,.692,.013,'stone' if i%2 else 'ashlar')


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
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    main(*generator_args())
