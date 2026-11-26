"""Western guild dioramas. The local short axis of a facade points toward Blender -Y."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, palette, pennant, plot, roof, shield, timber_hall
from architectural_paint import apply_architectural_paint
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets


class GuildGeometry(Joinery):
    """Remove fully buried panels where beams, carved stones and tile courses overlap."""

    def __init__(self):
        super().__init__()
        self.blocks = []

    def solid(self, points, faces, mat):
        start = len(self.faces)
        super().solid(points,faces,mat)
        loops = self.faces[start:]
        edges = {}
        for face in loops:
            for a,b in zip(face,(*face[1:],face[0])):
                key = (min(a,b), max(a,b))
                edges[key] = edges.get(key,0) + 1
        if not edges or any(n != 2 for n in edges.values()):
            return
        normals, offsets = [], []
        for face in loops:
            a,b,c = (self.verts[i] for i in face[:3])
            normal = (b-a).cross(c-a)
            if normal.length_squared < 1e-14:
                return
            normal.normalize()
            normals.append(tuple(normal))
            offsets.append(normal.dot(a))
        coords = np.asarray(points)
        normals, offsets = np.array(normals), np.array(offsets)
        if np.max(coords @ normals.T - offsets) < 1e-5:  # Convex occluders only.
            self.blocks.append((start,len(self.faces),coords.min(axis=0),coords.max(axis=0),normals,offsets))

    def cull_interior(self):
        pts = np.asarray(self.verts)
        polygon_pts = [pts[list(face)] for face in self.faces]
        lo = np.array([p.min(axis=0) for p in polygon_pts])
        hi = np.array([p.max(axis=0) for p in polygon_pts])
        remove = np.zeros(len(self.faces),dtype=bool)
        for start,end,lower,upper,normals,offsets in self.blocks:
            candidates = (~remove) & np.all(lo>=lower-1e-7,axis=1) & np.all(hi<=upper+1e-7,axis=1)
            candidates[start:end] = False
            for index in np.flatnonzero(candidates):
                distances = polygon_pts[index] @ normals.T - offsets
                # Strict interior at the centroid leaves co-planar shared boundaries intact.
                if distances.max() < 1e-7 and distances.mean(axis=0).max() < -1e-6:
                    remove[index] = True
        self.faces = [f for i,f in enumerate(self.faces) if not remove[i]]
        self.materials = [m for i,m in enumerate(self.materials) if not remove[i]]


def guild_palette():
    pigments = palette()
    matte = pigments["plaster"][0]
    for name, color in {
        "ashlar": (0.59, 0.52, 0.39), "limestone": (.79, .73, .56),
        "smoke": (.19, .17, .15), "roof_blue": (.08, .16, .19),
        "blue_lip": (.145, .26, .28), "copper": (.41, .21, .077),
        "apple": (.64, .086, .039), "pear": (.35, .42, .085),
        "madder": (.49, .105, .074), "rope": (.52, .34, .17),
        "glass_blue": (.045, .32, .52), "glass_red": (.64, .049, .032),
        "glass_amber": (.98, .51, .045), "grass_dark": (.12, .18, .075),
    }.items():
        pigments[name] = (matte, (*color, 1))
    for name, rgb, strength in [
        ("charcoal_glow", (.96,.13,.012), .42),
        ("flame_gold", (1,.50,.045), .75),
    ]:
        mat = make_pbr_material("MAT_" + name.upper(), (*rgb, 1), .85,
                                emission_color=(*rgb, 1), emission_strength=strength)
        pigments[name] = (mat, (1, 1, 1, 1))
    return pigments


def cut_rect(x, y, width, depth, cut, z):
    a, b = width / 2, depth / 2
    return [(x+u, y+v, z) for u,v in [
        (-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
        (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)]]


def panel(g, points, normal, pigment):
    """Single painted face for double-sided canvas and glass against a solid wall."""
    vertices = [Vector(p) for p in points]
    face = tuple(range(len(g.verts),len(g.verts)+len(vertices)))
    if (vertices[1]-vertices[0]).cross(vertices[2]-vertices[0]).dot(Vector(normal)) < 0:
        face=face[::-1]
    g.verts.extend(vertices)
    g.faces.append(face)
    g.materials.append(pigment)


def plinth(g, x,y,z,w,d,h, mat, bevel=.024):
    """Clipped upright corners and an inclined top arris catch the key light."""
    bevel = min(bevel, w/8, d/8, h/3)
    if min(w,d)<.24 or h<.13:
        # Thin copings and narrow columns need only a four-sided chamfer at their crowns.
        def rim(ww,dd,zz):
            return [(x+u*ww/2,y+v*dd/2,zz) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        g.rings([rim(w,d,z),rim(w,d,z+h-bevel),rim(w-2*bevel,d-2*bevel,z+h)],mat)
        return
    g.rings([cut_rect(x,y,w,d,bevel*1.5,z),
             cut_rect(x,y,w,d,bevel*1.5,z+h-bevel),
             cut_rect(x,y,w-bevel*2,d-bevel*2,bevel,z+h)],mat)


def circular_section(g, point, outer, inner, depth, n, mat, axis="front"):
    """Faceted open hoop with a bevel on the outer rim, oriented as a wheel or oculus."""
    x,y,z = point
    def at(radius, along, angle):
        u, v = radius*cos(angle), radius*sin(angle)
        return (x+along,y+u,z+v) if axis=="side" else (x+u,y+along,z+v)
    profile = [(inner,-depth/2), (outer*.965,-depth/2), (outer,-depth*.22),
               (outer,depth/2), (inner,depth/2)]
    pts = [at(radius,offset,tau*i/n) for radius,offset in profile for i in range(n)]
    faces = []
    for level in range(len(profile)):
        k = (level+1)%len(profile)
        for i in range(n):
            j=(i+1)%n
            # Rings are non-convex globally. Wind around local section; front plane is -Y.
            loop=(level*n+i,level*n+j,k*n+j,k*n+i)
            faces.append(tuple(reversed(loop)) if axis=="side" else loop)
    # For closed annular strips determine normals with respect to the tube, not the central hole.
    ring_start = len(g.verts)
    g.verts.extend(Vector(p) for p in pts)
    for i, face in enumerate(faces):
        angle=tau*(i%n+.5)/n
        inside=Vector(at((outer+inner)*.5,0,angle))
        verts=[g.verts[ring_start+j] for j in face]
        if (verts[1]-verts[0]).cross(verts[2]-verts[0]).dot(sum(verts,Vector())/4-inside)<0:
            face=face[::-1]
        g.faces.append(tuple(ring_start+j for j in face))
        g.materials.append(mat)


def wheel(g,x,y,z,r,axis="side",n=12):
    def point(u,v,w):
        return (x+w,y+u,z+v) if axis=="side" else (x+u,y+w,z+v)
    circular_section(g,(x,y,z),r,.79*r,.19*r,n,"wood",axis)
    spokes=3 if r<.3 else 4
    for i in range(spokes):
        a=i*pi/spokes+.13
        u,v=.82*r*cos(a),.82*r*sin(a)
        g.stick(point(-u,-v,0),point(u,v,0),.09*r,"oak")
    g.stick(point(0,0,-.19*r),point(0,0,.19*r),.33*r,"iron",n=8)
    g.stick(point(0,0,-.20*r),point(0,0,.22*r),.17*r,"sap",n=6)


def voussoirs(g,x,y,spring,r,width,depth,n=9):
    for i in range(n):
        start=pi*i/n+.012
        end=pi*(i+1)/n-.012
        outer=r+width*(1.2 if i==n//2 else 1)
        coords=[(x+rr*cos(a),spring+rr*sin(a)) for rr,a in
                [(r,start),(outer,start),(outer,end),(r,end)]]
        g.front(coords,y,depth,"limestone" if i%3 else "ashlar")


def gable(g,x,y,eave,width,depth,rise,pigment):
    front=y-depth/2
    g.front([(x-width/2,eave-.10),(x+width/2,eave-.10),(x,eave+rise)],front,depth,pigment)


def paving(g,x,y,rows,spacing=.17):
    """Low, flush-set irregular pavers around the busiest part of a guild's yard."""
    for row in range(rows):
        for col in range(3):
            xx=x+spacing*(col-1)+.035*(row%2)
            yy=y+spacing*.74*row
            offset=((row*3+col*7)%5)*.003
            outline=[(xx-.074,yy-.047),(xx+.047,yy-.052),(xx+.073,yy-.018),
                     (xx+.064,yy+.042-offset),(xx-.061,yy+.045),(xx-.086,yy+.018)]
            panel(g,[(a,b,.086+offset*.18) for a,b in outline],(0,0,1),
                  "ashlar" if (row+col)%3 else "stone")


def swept_metal(g,x,y,z,scale=1):
    """Anvil silhouette with a drawn horn, waist and double-footed base."""
    for width,depth,height,offset in [(.31,.18,.047,0),(.22,.146,.043,.045)]:
        plinth(g,x,y,z+offset*scale,width*scale,depth*scale,height*scale,"iron",.009*scale)
    profile=[(-.135,.083),(-.085,.134),(-.12,.168),(-.267,.222),(-.32,.250),
             (-.15,.251),(-.115,.267),(.235,.267),(.235,.202),(.126,.184),
             (.072,.131),(.124,.080)]
    g.front([(x+a*scale,z+b*scale) for a,b in profile],y-.073*scale,.146*scale,"metal")


def blacksmith(g):
    timber_hall(g,-.61,.51,.98,1.26,1.00,.46,True)
    doorway(g,-.61,-.12,.122,.31,.62)
    # The chimney is a hood suspended over a hollow masonry firebox.
    x,y=.48,-.12
    plinth(g,x,y,.08,1.12,.95,.24,"slate",.045)
    g.box(x,y+.31,.31,1.01,.20,.90,"smoke")
    for side in (-1,1):
        g.box(x+side*.38,y,.31,.245,.79,.61,"stone")
        for row in range(3):
            for j in range(2):
                xx=x+side*.38+(j-.5)*.12
                g.box(xx,y-.395-row%2*.01,.34+row*.175,.114,.067,.163,
                      "ashlar" if (j+row)%3 else "slate")
    voussoirs(g,x,y-.42,.73,.28,.147,.57,9)
    g.rings([cut_rect(x,y,.99,.86,.13,1.00),cut_rect(x+.02,y+.03,.87,.78,.08,1.18),
             cut_rect(x+.14,y+.14,.40,.39,.04,1.51)],"stone")
    plinth(g,x+.14,y+.14,1.43,.42,.42,.86,"slate")
    for row in range(5):
        for dx in (-.091,.091):
            g.box(x+.14+dx+(-1)**row*.01,y-.065,1.50+.144*row,.16,.037,.106,
                  "stone" if (row+int(dx>0))%3 else "ashlar")
        g.box(x+.348,y+.14+(-1)**row*.048,1.51+.144*row,.026,.216,.103,"stone")
    plinth(g,x+.14,y+.14,2.24,.50,.48,.12,"ashlar")
    g.box(x+.14,y+.14,2.358,.31,.29,.006,"smoke")
    for rr in (-1,1):
        g.box(x+rr*.148,y-.20,.32,.056,.44,.052,"iron")
    # Fire fills the depth of the throat. Each flame tongue has a kinked tip.
    g.rings([cut_rect(x,y-.21,.51,.34,.05,.32),cut_rect(x,y-.21,.48,.30,.05,.37)],"charcoal_glow")
    for i,(dx,dy,h) in enumerate([(-.16,-.20,.31),(.07,-.15,.44),(.15,-.25,.27),(-.045,-.31,.28)]):
        g.pillar(x+dx,y+dy,.35,.088,.071,h*.36,"charcoal_glow",5,angle=i)
        pts=[(x+dx+.071*cos(i+tau*k/5),y+dy+.071*sin(i+tau*k/5),.35+h*.36) for k in range(5)]
        g.solid(pts+[(x+dx-.044,y+dy+.018,.35+h)],[(j,(j+1)%5,5) for j in range(5)],
                "flame_gold" if i%2 else "charcoal_glow")
    # Hand bellows: alternating leather pleats between two carved oak faces.
    bx,by=1.025,.49
    outline=[(-.12,-.23),(.13,-.23),(.20,-.06),(.13,.13),(.038,.27),(-.034,.27),(-.15,.11),(-.18,-.04)]
    for i,(z,s,mat) in enumerate([(.20,1,"wood"),(.24,.94,"oxblood"),(.275,.82,"wood"),
                                   (.31,.96,"oxblood"),(.35,.85,"wood"),(.385,1.02,"oak")]):
        g.horizontal([(bx+u*s,by+v*s) for u,v in outline],z,.035,mat)
    g.stick((bx-.1,by+.065,.40),(x+.30,y+.32,.53),.07,"metal",.045,n=6)
    # A broad forged anvil in the yard remains visible from above the open forge.
    g.pillar(-.08,-.91,.085,.205,.175,.32,"wood",8)
    g.pillar(-.08,-.91,.17,.205,.201,.038,"iron",8)
    swept_metal(g,-.08,-.91,.399,1.18)
    shield(g,-.62,-.165,.972,.39,.40)
    # The forge guild hangs its embroidered badge on the outer furnace pier.
    r=x+.507
    field=[(y-.21,.90),(y+.14,.90),(y+.14,.65),(y-.036,.52),(y-.21,.65)]
    g.rings([[(xx,b,c) for b,c in field] for xx in (r,r+.018)],"team")
    for sign in (-1,1):
        g.stick((r+.036,y-.035-sign*.085,.65),(r+.036,y-.035+sign*.062,.813),.020,"brass")
        g.stick((r+.037,y-.035+sign*.032,.835),(r+.037,y-.035+sign*.099,.792),.038,"brass")
    pennant(g,-.98,.40,1.04,.60,.34)
    barrel(g,-1.04,-.65,.083,.145,.33)
    for i in range(3):
        g.stick((.91+i*.09,-.81,.09),(.99+i*.09,-.71,.68+i%2*.12),.027,"wood",n=5)
        g.stick((.99+i*.09,-.71,.64+i%2*.12),(1+i*.09,-.69,.79+i%2*.12),.08,"metal",.02,n=4)
    g.box(1,-.73,.41,.46,.068,.068,"oak")
    paving(g,-.57,-1.14,4)
    add_socket("SOCKET_FIRE_01",(x,y-.22,.53))


def sack(g,x,y,z,r,h,mat):
    rings=[]
    for dz,size,shift in [(0,.77,0),(.51,1.06,.010),(.87,.32,.022),(1,.49,.022)]:
        rings.append([(x+shift+r*size*cos(tau*i/6),y+.88*r*size*sin(tau*i/6),z+h*dz) for i in range(6)])
    g.rings(rings,[mat]+[mat]*12+["rush"]*6+[mat])


def awning(g,x,y,w,d,eave,rise,cols,pigments, attached=False):
    """Pitched cloth pulled by ridge and eave cords; hems hang in scalloped tabs."""
    for j in range(cols):
        left=x-w/2+w*j/cols
        right=x-w/2+w*(j+1)/cols
        front=y-d/2
        mat=pigments[j%len(pigments)]
        for sign in ((-1,) if attached else (-1,1)):
            edge=y+sign*d/2
            mid=y+sign*d*.28
            a=[(left,y,eave+rise),(right,y,eave+rise),(right,mid,eave+rise*.31),(left,mid,eave+rise*.31)]
            b=[(left,mid,eave+rise*.31),(right,mid,eave+rise*.31),(right,edge,eave),(left,edge,eave)]
            for quad in (a,b):
                panel(g,quad,(0,0,1),mat)
        span=right-left
        hem=[(left,eave),(right,eave),(right,eave-.073),
             (right-.20*span,eave-.132),(left+.26*span,eave-.132),(left,eave-.082)]
        panel(g,[(xx,front-.012,zz) for xx,zz in hem],(0,-1,0),mat)
    for sign in (-1,1):
        xx=x+sign*(w/2-.06)
        for yy in ((y-d/2+.05,) if attached else (y-d/2+.05,y+d/2-.05)):
            g.stick((xx,yy,.083),(xx,yy,eave),.078,"wood",.060)
            g.stick((xx-sign*.18,yy,eave-.065),(xx,yy,eave-.29),.054,"oak")
        g.stick((xx,y,eave-.11),(xx,y,eave+rise+.10),.054,"oak",.042,n=5)
    g.stick((x-w/2-.023,y,eave+rise+.02),(x+w/2+.023,y,eave+rise+.02),.048,"sap",n=6)


def grocer_table(g,x,y,w,d):
    for dx in (-.40,.40):
        for dy in (-.34,.34):
            g.box(x+w*dx,y+d*dy,.083,.062,.066,.30,"wood")
    g.box(x,y,.37,w,d,.073,"oak")
    for j,(produce,depth) in enumerate([("apple",.063),("pear",.065),("wheat",.056)]):
        px=x+(j-1)*w*.30
        bw=w*.275
        for side in (-1,1):
            g.box(px+bw*.50*side,y,.44,.035,d*.92,.094,"sap")
        g.box(px,y-d*.45,.44,bw,.036,.063,"oak")
        for n in range(6):
            xp=px+(n%3-1)*bw*.24
            yp=y+(n//3-.5)*d*.31
            ring=[(xp+depth*cos(n+t*tau/6),yp+depth*sin(n+t*tau/6),.487) for t in range(6)]
            g.solid(ring+[(xp,yp,.447),(xp+.01,yp,.548+(j==2)*.016)],
                    [(t,(t+1)%6,k) for t in range(6) for k in (6,7)],produce)


def long_roof(g,x,y,z,w,d,rise):
    """Rust-red stave tiles run down the short pitch of the trading hall and woodshop."""
    for side in (-1,1):
        def p(u,t,lift=0):
            return (x+w*(u-.5),y+side*d*t*.5,z+(1-t)*rise+lift)
        quad=[p(0,0),p(1,0),p(1,1),p(0,1)]
        g.rings([quad,[(a,b,c-.045) for a,b,c in quad]],"tile")
        for row in range(3):
            cuts=sorted({0,1,*[(j+(row%2)*.5)/8 for j in range(9) if 0<(j+(row%2)*.5)/8<1]})
            for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
                t0,t1=row/3,(row+1)/3
                verts=[p(a+.001,t0,.009),p(b-.001,t0,.009),p(b-.001,t1,.027),
                       p(a+.001,t1,.027),p(a+.001,t1,.008),p(b-.001,t1,.008)]
                g.solid(verts,[(0,1,2,3),(3,2,5,4)],("tile","red","ember")[(col*7+row*5)%11//5])
    g.stick((x-w*.5-.014,y,z+rise+.025),(x+w*.5+.014,y,z+rise+.025),.076,"red",n=6)


def market(g):
    # Main linen marquee, a smaller wine-red booth and a two-wheeled merchant's cart.
    # The merchant's counting room rises above its stalls, unlike the open timber workshops.
    g.box(-.15,.81,.083,1.74,.68,1.65,"plaster")
    for xx in (-1.0,-.55,.13,.70):
        g.box(xx,.465,.086,.068,.081,1.68,"wood")
    for z in (.61,1.69):
        g.box(-.15,.81,z,1.79,.74,.062,"wood")
    for xx in (-.78,-.20,.42):
        g.box(xx,.457,1.29,.256,.069,.34,"wood")
        g.box(xx,.416,1.33,.171,.024,.248,"window")
        g.box(xx,.397,1.33,.020,.019,.24,"oak")
    for xx in (-1.02,.72):
        g.rings([[(xx+off,.44,1.70),(xx+off,1.18,1.70),(xx+off,.81,2.13)] for off in (0,.040)],"plaster")
    g.stick((.766,.53,1.02),(.766,1.09,1.66),.058,"wood")
    g.stick((.766,.88,1.79),(.766,.81,2.10),.044,"oak")
    long_roof(g,-.15,.81,1.71,2.11,.96,.52)
    awning(g,-.13,.42,2.28,1.19,.86,.38,9,("team","linen","linen"),attached=True)
    grocer_table(g,-.13,.08,1.84,.41)
    awning(g,-.81,-.73,.85,.69,.69,.26,4,("madder","linen"))
    for i in range(3):
        sack(g,-1.08+i*.24,-.74,.085,.118,.32+(.044 if i==1 else 0),"wheat")
    sack(g,-.38,-.32,.083,.135,.29,"linen")
    # Tapered plank box, spoked wheels, shafts and bagged textiles.
    x,y=.78,-.68
    wheel(g,x-.282,y,.30,.215,n=9)
    wheel(g,x+.282,y,.30,.215,n=9)
    g.box(x,y,.28,.53,.59,.064,"wood")
    for dx in (-.242,.242):
        for k in range(3):
            g.box(x+dx*(1+k*.055),y,.348+k*.066,.044,.61,.063,"oak" if k%2 else "sap")
        g.stick((x+dx*.68,y-.24,.29),(x+dx*.8,y-.63,.17),.058,"wood")
    for sign in (-1,1):
        g.box(x,y+sign*.28,.344,.48,.041,.154,"oak")
    sack(g,x-.05,y+.05,.34,.135,.34,"linen")
    sack(g,x+.096,y-.075,.34,.098,.23,"madder")
    barrel(g,1.1,.83,.083,.15,.34)
    # Hanging bronze weighing pans silhouette against the linen.
    g.stick((.08,-.25,.084),(.08,-.25,.90),.047,"wood",n=5)
    g.stick((-.18,-.25,.84),(.32,-.25,.87),.025,"brass",n=5)
    for px,z in ((-.16,.84),(.29,.87)):
        for side in (-1,1):
            g.stick((px,-.25,z),(px+side*.075,-.25,z-.14),.013,"rope")
        g.pillar(px,-.25,z-.174,.026,.085,.042,"brass",8)
    paving(g,-.10,-1.23,5)


def side_window(g,x,y,z,w,h):
    """A splayed lancet of golden glass in the nave's sunlit aisle."""
    def face(profile, xx, depth, pigment):
        g.rings([[(side,y+u,z+v) for u,v in profile] for side in (xx,xx+depth)],pigment)
    outline=[(-w/2,0),(w/2,0),(w/2,h*.62),(w*.31,h*.85),(0,h),(-w*.31,h*.85),(-w/2,h*.62)]
    face(outline,x,.053,"ashlar")
    for size,depth,mat in ((.83,.058,"smoke"),(.62,.064,"glass_amber")):
        panel(g,[(x+depth+.009,y+u*size,z+.025+v*.93) for u,v in outline],(1,0,0),mat)
    g.box(x+.076,y,z+.026,.014,.022,h*.75,"lightstone")
    g.box(x+.04,y,z-.018,.13,w+.068,.042,"lightstone")


def rose_window(g,x,y,z,r):
    """Eight colored petals, a bevelled oculus and stone tracery laid over recessed glazing."""
    g.stick((x,y+.025,z),(x,y+.082,z),r*2.10,"smoke",n=16)
    circular_section(g,(x,y,z),r*1.12,r*.91,.09,14,"limestone")
    for i in range(8):
        theta=tau*i/8+pi/8
        def polar(radius, angle):
            return (x+r*radius*cos(theta+angle),z+r*radius*sin(theta+angle))
        petal=[polar(.15,0),polar(.46,-.35),polar(.78,-.31),polar(.89,0),
               polar(.78,.31),polar(.46,.35)]
        # The glass sits against the recessed opaque bed. Only its front catches light.
        panel(g,[(u,y+.006,v) for u,v in petal],(0,-1,0),
              ("glass_amber","glass_red","glass_blue","glass_red")[i%4])
        bar=[polar(.18,pi/8-.060),polar(.91,pi/8-.036),polar(.91,pi/8+.036),polar(.18,pi/8+.060)]
        panel(g,[(u,y-.023,v) for u,v in bar],(0,-1,0),"ashlar")
    g.stick((x,y-.050,z),(x,y+.02,z),r*.37,"brass",n=8)
    g.stick((x,y-.059,z),(x,y-.050,z),r*.24,"glass_red",n=8)


def slate_nave_roof(g,x,y,eave,w,d,rise):
    """Steep slate in lapped scallop courses, with tile lips oriented down-slope."""
    for sign in (-1,1):
        g.front([(x,eave+rise),(x+sign*w/2,eave),(x+sign*w/2,eave-.047),(x,eave+rise-.047)],
                y-d/2,d,"roof_blue")
        for row in range(4):
            cols=6
            cuts=sorted({0,1,*[(i+(row%2)*.5)/cols for i in range(7) if 0<(i+(row%2)*.5)/cols<1]})
            for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
                u0,u1=row/4,(row+1)/4
                def top(u,t,offset):
                    return (x+sign*w*.5*u,y+d*(t-.5),eave+(1-u)*rise+offset)
                pts=[top(u0,a+.002,.02),top(u0,b-.002,.02),top(u1,b-.002,.038),
                     top(u1+.018,(a+b)/2,.038),top(u1,a+.002,.038),
                     top(u1,b-.002,.009),top(u1+.018,(a+b)/2,.009),top(u1,a+.002,.009)]
                g.solid(pts,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],
                        "blue_lip" if (row*13+col*7)%9<3 else "roof_blue")
    g.stick((x,y-d/2-.02,eave+rise+.028),(x,y+d/2+.02,eave+rise+.028),.083,"brass",n=6)


def monastery(g):
    x,y=-.27,-.04
    front=-.91
    # A cut-stone chancel terminating in a five-sided apse.
    apse=[(-.85,.66),(.31,.66),(.31,.94),(.10,1.17),(-.27,1.26),(-.64,1.17),(-.85,.94)]
    g.horizontal(apse,.083,1.12,"ashlar")
    g.rings([[(a,b,1.20) for a,b in apse],[(x+(a-x)*.42,.83+(b-.83)*.4,1.60) for a,b in apse]],"blue_lip")
    plinth(g,x,y,.082,1.35,1.76,.19,"ashlar")
    g.box(x,y,.20,1.22,1.72,1.05,"limestone")
    gable(g,x,y,1.24,1.22,1.73,.61,"limestone")
    slate_nave_roof(g,x,y,1.25,1.46,1.92,.76)
    for side in (-1,1):
        xx=x+side*.634
        for yy in (-.68,-.07,.54):
            # Stepped flying buttresses, stepped coping and finely divided lancets.
            courses=[(xx+side*.07,.25,.153,.083),(xx+side*.05,.205,.142,.69),(xx,.122,.134,1.08)]
            g.rings([[(px+a*width/2,yy+b*depth/2,level) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
                     for px,width,depth,level in courses],"ashlar")
            plinth(g,xx+side*.05,yy,.68,.228,.155,.056,"lightstone")
        if side>0:
            for yy in (-.37,.25):
                side_window(g,xx-.023,yy,.42,.29,.61)
    # Raised entrance with alternating stone courses around the oak portal.
    for i in range(3):
        plinth(g,x,front-.20+i*.055,.083+i*.044,.72-i*.075,.304-i*.040,.048,"stone")
    doorway(g,x,front,.213,.41,.56)
    voussoirs(g,x,front-.105,.565,.211,.084,.11)
    for dx in (-.26,.26):
        for i in range(3):
            g.box(x+dx,front-.057,.21+i*.123,.083,.11,.113,"ashlar")
    rose_window(g,x,front-.11,1.25,.34)
    for xx in (x-.54,x+.54):
        g.box(xx,front-.015,.30,.120,.15,1.09,"ashlar")
        g.pillar(xx,front,1.38,.112,.024,.27,"ashlar",4,pi/4)
    # The lantern is genuinely open. A cast bell hangs between the four piers.
    tx,ty=.78,.53
    plinth(g,tx,ty,.082,.77,.80,.22,"ashlar")
    plinth(g,tx,ty,.29,.64,.66,1.10,"limestone",.042)
    for i in range(4):
        g.box(tx-.252,ty-.332,.39+i*.23,.13,.053,.116,"ashlar")
        g.box(tx+.28,ty-.33,.46+i*.23,.095,.052,.108,"stone")
    plinth(g,tx,ty,1.35,.77,.79,.10,"ashlar")
    for sx in (-1,1):
        for sy in (-1,1):
            plinth(g,tx+.26*sx,ty+.27*sy,1.42,.124,.13,.63,"limestone",.023)
    g.stick((tx-.26,ty,1.94),(tx+.26,ty,1.94),.084,"wood")
    rings=[]
    for h,r in [(1.52,.184),(1.56,.184),(1.65,.121),(1.80,.092),(1.844,.06)]:
        rings.append([(tx+r*cos(i*tau/10),ty+r*sin(i*tau/10),h) for i in range(10)])
    g.rings(rings,"brass")
    g.stick((tx,ty,1.81),(tx,ty,1.96),.037,"iron",n=5)
    g.pillar(tx,ty,1.465,.049,.050,.065,"brass",6)
    plinth(g,tx,ty,1.99,.78,.79,.105,"ashlar")
    # Pointed open tracery around the bell. Beams meet at a peak instead of filling the opening.
    for sx in (-1,1):
        g.stick((tx+sx*.23,ty-.29,1.76),(tx+sx*.135,ty-.29,1.93),.065,"ashlar")
        g.stick((tx+sx*.135,ty-.29,1.93),(tx,ty-.29,2.02),.062,"limestone")
        g.stick((tx+.28,ty+sx*.24,1.76),(tx+.28,ty+sx*.13,1.93),.065,"ashlar")
        g.stick((tx+.28,ty+sx*.13,1.93),(tx+.28,ty,2.02),.062,"limestone")
        for sy in (-1,1):
            g.pillar(tx+sx*.302,ty+sy*.302,2.036,.066,.008,.27,"limestone",4,pi/4)
    g.pillar(tx,ty,2.088,.54,.33,.14,"roof_blue",4,pi/4)
    g.pillar(tx,ty,2.205,.34,.21,.28,"blue_lip",8,pi/8)
    g.pillar(tx,ty,2.48,.213,.028,.61,"roof_blue",8,pi/8)
    g.pillar(tx,ty,3.079,.052,.032,.09,"brass",6)
    g.stick((tx,ty,3.15),(tx,ty,3.30),.029,"brass")
    g.stick((tx-.069,ty,3.235),(tx+.069,ty,3.235),.027,"brass")
    # Long sanctuary hangings and a gold cross are readable between the buttresses.
    for dx in (-.466,.466):
        xx=x+dx
        outline=[(xx-.071,.997),(xx+.071,.997),(xx+.071,.615),(xx,.53),(xx-.071,.615)]
        g.front(outline,front-.121,.021,"team")
        g.box(xx,front-.137,.730,.022,.017,.143,"brass")
        g.box(xx,front-.137,.807,.077,.017,.022,"brass")
    shield(g,tx,ty-.37,.66,.28,.34)
    # Three slim cypresses with a continuous crown. Their rising tips soften the masonry.
    for i,(xx,yy,h) in enumerate(((.73,-.43,.43),(.98,-.57,.64),(1.15,-.22,.53))):
        points=[]
        for z,r in ((.083,.065),(.083+h*.28,.107),(.083+h*.61,.075)):
            points.extend((xx+r*cos(i+j*tau/5),yy+r*.87*sin(i+j*tau/5),z) for j in range(5))
        points.append((xx+.023,yy-.01,.083+h))
        faces=[(k+j,k+(j+1)%5,k+5+(j+1)%5,k+5+j) for k in (0,5) for j in range(5)]
        faces.extend((10+j,10+(j+1)%5,15) for j in range(5))
        g.solid(points,faces,["grass_dark"]*8+["grass"]*7)


def workshop(g):
    # Main cross frame and open yard. The treadmill and hanging load are distinct in silhouette.
    for y in (-.28,.63):
        for x in (-.96,.75):
            foot=x+(-.13 if x<0 else .13)
            g.rings([cut_rect(foot,y,.26,.25,.04,.083),cut_rect(foot,y,.205,.206,.032,.27)],"slate")
            g.stick((foot,y,.24),(x,y,1.69),.136,"wood",.114)
            g.stick((foot+.11*(1 if x<0 else -1),y,.33),(x+.34*(1 if x<0 else -1),y,1.64),.063,"oak")
            g.stick((x,y,1.24),(x+(.34 if x<0 else -.34),y,1.62),.085,"oak")
            g.box(x,y,1.45,.151,.15,.069,"iron")
        g.stick((-1.12,y,1.66),(.96,y,1.66),.160,"wood")
        g.stick((-1.07,y,1.75),(.91,y,1.75),.045,"sap")
    for x in (-.96,.75):
        g.stick((x,-.38,1.65),(x,.74,1.65),.14,"oak")
        g.stick((x,-.25,.57),(x,.61,1.50),.083,"oak")
    # Treadwheel with graspable rungs between two rings and strongly separated spokes.
    wx,wy,wz=.52,-.54,.84
    wheel(g,wx,wy,wz,.605,axis="front",n=16)
    circular_section(g,(wx,wy+.29,wz),.605,.50,.071,16,"oak")
    for i in range(14):
        a=i*tau/14
        xx,zz=wx+.52*cos(a),wz+.52*sin(a)
        g.stick((xx,wy,zz),(xx,wy+.30,zz),.043,"sap")
    g.stick((wx,wy-.11,wz),(wx,.48,wz),.117,"iron",n=8)
    for xx in (wx-.24,wx+.24):
        g.stick((xx,wy+.38,.09),(wx,wy+.38,.85),.083,"wood")
    # Worn hauling loop and a small gang of oak timbers above low chocks.
    for xx in (-.77,-.37):
        g.stick((xx,0,1.66),(xx,-.08,.57),.026,"rope",n=5)
        g.stick((xx,-.08,.57),(xx,-.38,.485),.027,"rope",n=5)
        g.stick((xx,-.08,.57),(xx,.05,.40),.027,"rope",n=5)
    for i,(yy,zz) in enumerate(((-.27,.42),(-.095,.41),(-.188,.54))):
        a=(-1.11,yy,zz); b=(-.09,yy+.038,zz+.038)
        g.stick(a,b,.176,"wood" if i==1 else "oak",n=8)
        g.stick((b[0]-.005,b[1],b[2]),(b[0]+.010,b[1],b[2]),.145,"sap",n=8)
    for x in (-.91,-.25):
        g.box(x,-.16,.084,.12,.54,.14,"wood")
    # Tucked board shed with shingled lean-to and a stack of sawn planks.
    for xx in (-1.15,.40):
        g.box(xx,1.11,.082,.085,.11,1.12,"oak")
    for i in range(10):
        x=-1.15+.172*i
        g.box(x,1.13,.084,.162,.064,1.05+(i%3)*.020,"wood" if i%3 else "oak")
    long_roof(g,-.28,.75,.96,1.95,1.02,.425)
    for xx in (-1.15,.56):
        g.rings([[(xx+h,.275,.95),(xx+h,1.22,.95),(xx+h,.75,1.34)] for h in (0,.05)],"sap")
    # A short side jib suspends a pale cut-stone counterweight at the open corner.
    g.stick((.74,-.28,1.63),(1.21,-.23,1.65),.106,"wood")
    g.stick((.78,-.27,1.37),(1.08,-.245,1.62),.062,"oak")
    g.stick((1.16,-.24,1.64),(1.16,-.24,1.21),.022,"rope",n=5)
    for dx in (-.13,.13):
        g.stick((1.16,-.24,1.21),(1.16+dx,-.26,1.035),.025,"rope",n=5)
    plinth(g,1.16,-.26,.82,.31,.28,.24,"ashlar",.034)
    for j in range(3):
        g.box(-.24,.88,.085+j*.078,1.38-j*.096,.23,.067,"oak" if j%2 else "sap")
    for i in range(3):
        a=(-1.06,-.99+i*.123,.15)
        b=(.10-i*.07,-.96+i*.129,.15+i*.008)
        g.stick(a,b,.134,"wood" if i%2 else "oak",n=7)
        g.stick(b,(b[0]+.012,b[1],b[2]),.111,"sap",n=7)
    # An embroidered cloth hanging off the roof rail breaks up the ochre machinery.
    cloth=[(-.91,1.72),(-.42,1.72),(-.43,1.32),(-.66,1.19),(-.90,1.31)]
    g.front(cloth,-.377,.023,"team")
    g.front([(-.82,1.52),(-.66,1.59),(-.50,1.51),(-.66,1.39)],-.394,.013,"brass")
    pennant(g,-.96,.61,1.74,.55,.43)
    paving(g,.76,-1.10,2)
    add_socket("SOCKET_RALLY",(-.55,-1.16,.083))


RECIPES = {
    "blacksmith_west_europe_feudal": blacksmith,
    "market_west_europe_feudal": market,
    "monastery_west_europe_castle": monastery,
    "siege_workshop_west_europe_castle": workshop,
}


def build(output, only=None):
    output.mkdir(parents=True,exist_ok=True)
    for name, recipe in selected_assets(RECIPES.items(), only):
        reset_scene()
        pigments = guild_palette()
        geometry = GuildGeometry()
        plot(geometry,3)
        recipe(geometry)
        geometry.cull_interior()
        obj=geometry.object(name,pigments,ao=True)
        apply_architectural_paint(obj,geometry.materials)
        export_glb(str(output/(name+".glb")), export_vertex_color="ACTIVE")


if __name__ == "__main__":
    build(*generator_args())
