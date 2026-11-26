"""Courtyard architecture for the eastern dynasty and oasis cities. Blender front is -Y."""

import math
import sys
from pathlib import Path

import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from architectural_paint import apply_architectural_paint
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets


class CourtMesh(Joinery):
    """Cull the buried ends of columns, brackets, stair treads and masonry courses."""

    def __init__(self):
        super().__init__()
        self.shells = []

    def solid(self, points, faces, mat):
        start, first = len(self.verts), len(self.faces)
        super().solid(points, faces, mat)
        self.shells.append((start,len(self.verts),first,len(self.faces)))

    def remove_buried_faces(self):
        vertices=np.asarray(self.verts)
        centers, normals = [], []
        for face in self.faces:
            points=vertices[list(face)]
            centers.append(points.mean(axis=0))
            n=np.cross(points[1]-points[0],points[2]-points[0])
            normals.append(n/max(np.linalg.norm(n),1e-12))
        normals=np.asarray(normals)
        centers=np.asarray(centers)
        kept=np.ones(len(self.faces),dtype=bool)
        # Only use verified convex, closed polyhedra as occluders. If every
        # vertex of a face lies inside one such shell, every point does too.
        for start,end,first,last in self.shells:
            points=vertices[start:end]
            planes=normals[first:last]
            limits=(planes*centers[first:last]).sum(axis=1)
            if (np.linalg.norm(planes,axis=1)<.99).any() or (points@planes.T>limits+1e-6).any():
                continue
            inside=(centers>=points.min(axis=0)-1e-6)&(centers<=points.max(axis=0)+1e-6)
            candidates=kept & inside.all(axis=1)
            candidates[first:last]=False
            for i in np.flatnonzero(candidates):
                # On a contact plane, discard only the face pointing into the
                # adjoining solid. An exposed coplanar sheet keeps its finish.
                probe=centers[i]+normals[i]*1e-4
                if (planes@probe<limits-1e-7).all():
                    if (vertices[list(self.faces[i])]@planes.T<=limits+1e-6).all():
                        kept[i]=False
        self.faces=[f for f,keep in zip(self.faces,kept) if keep]
        self.materials=[m for m,keep in zip(self.materials,kept) if keep]


def paintbox():
    colors = {
        "lacquer": "a03f32", "cinnabar": "bc5342", "celadon": "527976", "cyan": "67918d",
        "jade": "2b5458", "tile_blue": "475668", "tile_lit": "637388", "tile_edge": "89909b",
        "tile_deep": "394452", "ivory": "e7d8b7", "pinewood": "78513a", "earth": "a17f68",
        "paving": "c3b59d", "basalt": "605f61", "sand": "d1a16e", "sand_light": "eac38b",
        "adobe": "bc895f", "ochre": "aa7148", "terrace": "dfb884", "enamel": "29767c",
        "glaze": "399294", "ocean": "325c69", "cobalt": "294d62", "coffee": "5a3c35",
        "madder": "a64e47", "saffron": "e1aa52", "water": "68adad", "leaf": "677c53",
        "leaf_lit": "8e9857", "blossom": "e7b7a0", "flower": "cc5575",
    }
    return palette(colors)


def tile_base(g, tiles, surface, edge):
    half = tiles*.5-.085
    def ring(r, z):
        cut = .09*tiles/2
        return [(x,y,z) for x,y in [(-r+cut,-r),(r-cut,-r),(r,-r+cut),(r,r-cut),
                                    (r-cut,r),(-r+cut,r),(-r,r-cut),(-r,-r+cut)]]
    g.rings([ring(half-.022,0), ring(half,.033), ring(half,.069), ring(half-.035,.091)],
            [edge] + [edge]*16 + [surface]*9)


def terrace(g, x,y,z,w,d,h,mat,cut=.065):
    """Raised platform with chamfered corners and a sloped cut-stone top edge."""
    def course(inset, level):
        a, b = w/2-inset, d/2-inset
        c = min(cut, a*.5, b*.5)
        return [(x+u,y+v,level) for u,v in [
            (-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]]
    bevel = min(h*.23,.026)
    g.rings([course(0,z),course(0,z+h-bevel),course(bevel,z+h)],mat)


def vase(g,x,y,z,rad,ht,mat):
    profile = [(0,.56),(.12,.80),(.53,1),(.75,.80),(.85,.52),(.94,.48),(1,.64)]
    g.rings([[(x+rad*r*math.cos(i*math.tau/8),y+rad*r*math.sin(i*math.tau/8),z+ht*t)
              for i in range(8)] for t,r in profile], mat)
    g.pillar(x,y,z+ht-.001,rad*.42,rad*.42,.002,"coffee",8)


def grid_face(g, points, indices, mat, outward):
    """A grid of intentionally open material panels with explicit outward winding."""
    offset = len(g.verts)
    verts = [Vector(p) for p in points]
    g.verts.extend(verts)
    for i, face in enumerate(indices):
        a,b,c = [verts[k] for k in face[:3]]
        if (b-a).cross(c-a).dot(outward) < 0:
            face = tuple(reversed(face))
        g.faces.append(tuple(k+offset for k in face))
        g.materials.append(mat[i] if isinstance(mat,list) else mat)


def tube(g, coords, r, mat, sides=5):
    """Sweep a ridge bead through its bends with shared rings and no clipped elbows."""
    line = [Vector(p) for p in coords]
    rings = []
    for i,p in enumerate(line):
        tangent = (line[min(i+1,len(line)-1)]-line[max(i-1,0)]).normalized()
        ref = Vector((0,0,1)) if abs(tangent.z)<.92 else Vector((0,1,0))
        u = tangent.cross(ref).normalized()
        v = tangent.cross(u)
        rings.append([p+r*(u*math.cos(j*math.tau/sides)+v*math.sin(j*math.tau/sides))
                      for j in range(sides)])
    g.rings(rings,mat)


def hip_roof(g,x,y,z,width,depth,rise,bays,detail):
    """Hip-and-gable roof with a concave rafter section and lifted eave corners.

    Past the purlin the short ends turn into a vertical gable. Each baked tile
    rib follows the same roof surface from gutter to ridge, including the hips.
    """
    half_x, half_y = width*.5, depth*.5
    rows = [0,.30,.62,.82,1] if width>1.6 else ([0,.30,.62,1] if detail else [0,.62,1])
    def surface(side, u, t):
        a = half_x*(1-.36*min(t/.62,1))
        b = half_y*(1-t)
        if side in (0,2):
            xx, yy = a*u, b*(-1 if side==0 else 1)
        else:
            xx, yy = a*(1 if side==1 else -1), b*u
        kick = depth*.12*(abs(u)**3.5)*(1-t)**1.8
        # At the short end the tile field narrows below the exposed timber gable.
        return Vector((x+xx,y+yy,z+rise*(.40*t+.60*t*t)+kick))
    for side in range(4):
        long_side = side in (0,2)
        count = bays if long_side else max(3, bays//2)
        hip_rows = [t for t in rows if t<=.62]
        ts = rows if long_side else hip_rows
        outward = Vector([(0,-1,1),(1,0,1),(0,1,1),(-1,0,1)][side])
        us = [2*j/count-1 for j in range(count+1)]
        pts = [surface(side,u,t) for t in ts for u in us]
        faces, shades = [], []
        for row in range(len(ts)-1):
            for col in range(count):
                n = row*(count+1)+col
                faces.append((n,n+1,n+count+2,n+count+1))
                shades.append("tile_lit" if (col*7+row*13+side)%11 in (0,1) else "tile_blue")
        grid_face(g,pts,faces,shades,outward)
        if not long_side:
            a,b = surface(side,-1,.62),surface(side,1,.62)
            peak = surface(side,0,1)
            gable_normal=Vector((1 if side==1 else -1,0,0))
            grid_face(g,[a,b,peak],[(0,1,2)],"lacquer" if width>2 else "ivory",gable_normal)
            for v in (-.5,0,.5) if detail else (0,):
                low = a.lerp(b,(v+1)/2)
                top = low.lerp(peak,1-abs(v))
                g.stick(low,top,.022,"brass" if width>2 else "pinewood")
        for j in range(1,count):
            u = us[j]
            bead = []
            for t in ts:
                p = surface(side,u,t)
                p.z += .007
                bead.append(p)
            # Shallow convex tile ribs; the dark gutter interrupted by tile end caps
            # remains legible when the small geometry becomes subpixel in the HUD.
            if detail:
                # Only the exposed sides of a convex barrel tile need geometry.
                step=Vector((.014,0,0) if long_side else (0,.012,0))
                strip=[q for b in bead for q in (b-step,b+Vector((0,0,.017)),b+step)]
                quads=[(3*i+k,3*i+k+1,3*i+k+4,3*i+k+3)
                       for i in range(len(bead)-1) for k in (0,1)]
                grid_face(g,strip,quads,"tile_lit",outward)
        curve_samples = [-1,-.75,-.5,0,.5,.75,1] if width>1.6 else [-1,-.65,0,.65,1]
        eave = [surface(side,u,0) for u in curve_samples]
        tube(g,eave,.028 if width>2 else .018,"tile_deep",3)
        if width>2:
            # Brass caps terminate each ceramic pan at the gutter.
            dx = Vector((.023,0,0) if long_side else (0,.023,0))
            facing=Vector((outward.x,outward.y,0))
            for u in us:
                e=surface(side,u,0)
                e=e+facing*.019
                grid_face(g,[e-dx,e+Vector((0,0,.018)),e+dx,e+Vector((0,0,-.022))],
                          [(0,1,2,3)],"brass",facing)
        if long_side:
            for sign in (-1,1):
                hip = [surface(side,sign,t) for t in hip_rows]
                tube(g,hip,.035 if width>2 else .019,"tile_edge",3)
                tip = hip[0]
                outside = Vector((sign,-1 if side==0 else 1,0))
                tube(g,[tip,tip+outside*.045+Vector((0,0,.033)),tip+outside*.070+Vector((0,0,.105))],
                     .024 if width>2 else .016,"brass" if width>2 else "tile_lit",3)
    ridge_half = half_x*.64
    tube(g,[(x-ridge_half-.057,y,z+rise+.11),(x-ridge_half,y,z+rise+.035),
            (x-ridge_half*.78,y,z+rise+.02),(x+ridge_half*.78,y,z+rise+.02),
            (x+ridge_half,y,z+rise+.035),(x+ridge_half+.057,y,z+rise+.11)],
         .047 if width>2 else .027,"tile_edge",5)


def bracket(g,x,y,z,scale):
    """Two interlocked cantilever arms, a square bearing block, and an upper sill."""
    for axis in (0,1):
        # Each arm has two stepped shoulders cut around the block below.
        section = [(-.14,.038),(-.09,.038),(-.065,.000),(.065,.000),(.09,.038),
                   (.14,.038),(.14,.082),(-.14,.082)]
        faces = []
        for d in (-.032,.032):
            faces.append([(x+scale*(u if axis==0 else d),y+scale*(d if axis==0 else u),
                           z+scale*(zz+.042*axis)) for u,zz in section])
        g.rings(faces,"cyan" if axis else "celadon")
    g.box(x,y,z+.12*scale,.14*scale,.13*scale,.054*scale,"cinnabar")


def lantern(g,x,y,top,scale=1):
    g.stick((x,y,top),(x,y,top-.10*scale),.014*scale,"brass")
    for t0,t1,r0,r1,mat in [(0,.13,.06,.105,"brass"),(.13,.42,.105,.145,"cinnabar"),
                             (.42,.71,.145,.113,"cinnabar"),(.71,.82,.113,.061,"brass")]:
        g.pillar(x,y,top-.10*scale-t1*.30*scale,r1*scale,r0*scale,
                 (t1-t0)*.30*scale,mat,8)
    g.stick((x,y,top-.33*scale),(x,y,top-.42*scale),.016*scale,"oxblood")


def silk(g,x,y,top,w,h):
    # Silk with a swallow-tail hem, a woven roundel and a brass suspension rail.
    g.front([(x-w/2,top),(x+w/2,top),(x+w/2,top-h),(x,top-h*.83),(x-w/2,top-h)],
            y,.025,"team")
    g.stick((x-w*.61,y,top+.015),(x+w*.61,y,top+.015),.025,"brass")
    r = w*.19
    g.front([(x-r,top-h*.43),(x,top-h*.43+r),(x+r,top-h*.43),(x,top-h*.43-r)],
            y-.009,.011,"brass")
    # Woven side borders and paired curled-leaf devices.
    for s in (-1,1):
        g.box(x+s*w*.435,y-.009,top-h*.88,w*.036,.012,h*.82,"saffron")
        g.front([(x+s*w*.04,top-h*.40),(x+s*w*.23,top-h*.30),
                 (x+s*w*.23,top-h*.35),(x+s*w*.07,top-h*.45)],
                y-.011,.012,"saffron")


def shrub(g,x,y,z,size,flower):
    """Pairs of lance-shaped leaves and loose blossoms on five branching sprays."""
    g.stick((x,y,z),(x+.05*size,y,z+.46*size),.063*size,"pinewood",.030*size,n=4)
    for i in range(5):
        a=math.tau*i/5+.4
        dx,dy=math.cos(a)*size*.22,math.sin(a)*size*.22
        tip=Vector((x+dx,y+dy,z+size*(.43+.12*(i%2))))
        g.stick((x,y,z+.25*size),tip,.030*size,"pinewood",.010*size,n=3)
        for j in range(4):
            b=a+j*1.72
            front=Vector((math.cos(b),math.sin(b),.16 if j%2 else .48))
            across=Vector((-math.sin(b),math.cos(b),0))
            end=tip+front*.18*size
            mid=tip+front*.096*size+Vector((0,0,.025*size))
            grid_face(g,[tip,mid+across*.044*size,end,mid-across*.044*size,
                         mid+Vector((0,0,.032*size))],
                      [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],
                      ["leaf","leaf_lit","leaf_lit","leaf"],Vector((0,0,1)))
            if j%2==0:
                heart=end+Vector((0,0,.009*size))
                pts=[heart]+[heart+Vector((math.cos(k*math.tau/6)*.048,
                        math.sin(k*math.tau/6)*.043,.012 if k%2 else .025))*size for k in range(6)]
                grid_face(g,pts,[(0,k+1,(k+1)%6+1) for k in range(6)],flower,Vector((0,0,1)))


def stone_lamp(g,x,y,z,s):
    for dz,r0,r1,h,mat,n in [(0,.16,.18,.065,"basalt",4),(.065,.10,.065,.13,"stone",6),
        (.19,.10,.14,.045,"stone",4),(.23,.101,.101,.12,"window",4),
        (.35,.19,.06,.11,"tile_blue",4),(.46,.055,.015,.07,"brass",6)]:
        g.pillar(x,y,z+dz*s,r0*s,r1*s,h*s,mat,n,math.pi/4)
    for i in (-1,1):
        for j in (-1,1):
            g.box(x+i*.069*s,y+j*.069*s,z+.22*s,.035*s,.035*s,.14*s,"basalt")


def screen(g,x,y,z,w,h):
    g.box(x,y,z,w,.055,h,"pinewood")
    g.box(x,y-.032,z+.06,w*.82,.022,h*.76,"ivory")
    for off in (-.25,0,.25):
        g.box(x+off*w,y-.05,z+.052,.023,.018,h*.79,"pinewood")
    for off in (.32,.62):
        g.box(x,y-.05,z+off*h,w*.84,.022,.026,"pinewood")


def eastern_palace(g):
    tile_base(g,4,"paving","earth")
    y = .23
    terrace(g,0,y,.085,3.12,2.52,.27,"stone",.17)
    terrace(g,0,y,.355,3.21,2.60,.085,"lightstone")
    for i in range(4):
        g.box(0,-1.26+.106*i,.090,1.32,.73-.212*i,.084*(i+1),"paving")
    for s in (-1,1):
        g.stick((s*.71,-1.63,.14),(s*.71,-.98,.46),.085,"lightstone")
    terrace(g,0,y+.18,.44,2.13,1.45,.78,"lacquer")
    face = y+.18-.725
    for x in (-.72,.72):
        screen(g,x,face-.013,.48,.57,.68)
    g.box(0,face-.02,.48,.53,.04,.72,"coffee")
    g.box(0,face-.05,.52,.44,.025,.64,"lacquer")
    for x in (-.12,.12):
        g.pillar(x,face-.077,.73,.026,.022,.052,"brass",6)
    for x in (-1.30,-.44,.44,1.30):
        for row in (-.92,.92):
            py = y+row
            g.pillar(x,py,.44,.112,.102,.10,"lightstone",6)
            g.pillar(x,py,.53,.073,.064,.70,"cinnabar",8)
            g.pillar(x,py,1.21,.082,.084,.053,"brass",6)
            bracket(g,x,py,1.25,1.26)
    for row in (-.92,.92):
        g.box(0,y+row,1.40,2.90,.14,.10,"lacquer")
    hip_roof(g,0,y,1.50,3.36,2.34,.63,11,True)
    # A second tier sits above the ridge of the lower hip. Its horizontal glazing
    # and flying brackets expose the depth between the two silhouettes.
    terrace(g,0,y,1.90,1.66,.99,.47,"lacquer")
    for s in (-1,1):
        for x in (-.60,0,.60):
            g.box(x,y+s*.50,2.005,.38,.025,.23,"jade")
            g.box(x,y+s*.52,2.04,.31,.018,.14,"ivory")
        for x in (-.78,.78):
            bracket(g,x,y+s*.44,2.24,.84)
    hip_roof(g,0,y,2.40,2.36,1.54,.64,9,True)
    for x in (-.91,.91):
        lantern(g,x,y-1.04,1.43,.84)
    for side in (-1,1):
        stone_lamp(g,side*1.24,-1.40,.093,1.09)
        silk(g,side*.865,-.775,1.385,.54,.72)
        # Balustrade leaves the central stair open and follows the terrace flank.
        for xx in (.75,1.43):
            g.box(side*xx,-.94,.441,.075,.077,.20,"lightstone")
        g.box(side*1.09,-.94,.59,.70,.049,.044,"lightstone")
        for yy in (-.89,.04,.97):
            g.box(side*1.46,yy,.44,.083,.083,.21,"lightstone")
        g.box(side*1.46,.035,.59,.05,1.94,.048,"lightstone")
        for yy in (.12,.60):
            g.box(side*1.075,yy,.61,.025,.31,.43,"pinewood")
            g.box(side*1.091,yy,.65,.015,.25,.32,"ivory")
            g.box(side*1.10,yy,.65,.015,.033,.33,"pinewood")
    # Stone headers and stretchers give the low plinth an actual bond.
    for i in range(11):
        g.box(-1.37+i*.273,-1.032,.124,.249,.026,.124,"paving" if i%3 else "stone")
    for i in range(8):
        g.box(1.566,-.77+i*.28,.122,.025,.264,.131,"paving" if i%3 else "stone")
    add_socket("SOCKET_RALLY",(0,-1.66,.12))
    add_socket("SOCKET_FIRE_01",(0,y,2.42))


def eastern_house(g):
    tile_base(g,2,"paving","earth")
    cx,cy = -.06,.24
    terrace(g,cx,cy,.09,1.44,1.10,.13,"stone")
    terrace(g,cx,cy,.22,1.22,.85,.50,"ivory")
    for x in (-.56,-.22,.22,.47):
        g.box(x,-.193,.22,.052,.072,.51,"pinewood")
    g.box(cx,-.182,.22,.27,.085,.47,"lacquer")
    screen(g,-.445,-.22,.295,.24,.30)
    screen(g,.315,-.22,.295,.24,.30)
    for side in (-1,1):
        for dx in (-.53,.53):
            bracket(g,cx+dx,cy+side*.37,.67,.58)
    hip_roof(g,cx,cy,.80,1.50,1.08,.41,9,True)
    # L-shaped courtyard with a small tiled gate, low wall caps and stepped door.
    for x in (-.79,.79):
        g.box(x,-.28,.09,.073,.95,.23,"ivory")
        g.box(x,-.28,.32,.09,.96,.038,"tile_blue")
    for x,w in ((-.58,.42),(.47,.62)):
        g.box(x,-.76,.09,w,.08,.23,"ivory")
        g.box(x,-.76,.32,w+.035,.10,.038,"tile_blue")
    for x in (-.37,.16):
        g.box(x,-.75,.092,.074,.09,.43,"lacquer")
    g.box(-.105,-.75,.49,.67,.12,.075,"pinewood")
    hip_roof(g,-.105,-.70,.58,.91,.24,.115,5,False)
    lantern(g,.16,-.72,.51,.45)
    silk(g,-.104,-.815,.535,.30,.30)
    for i in range(3):
        g.box(-.11,-.60+.142*i,.092,.33,.093,.021,"lightstone")
    vase(g,.57,-.50,.092,.094,.153,"enamel")
    vase(g,.69,-.44,.092,.056,.097,"adobe")
    shrub(g,.53,-.42,.19,.55,"blossom")

def arcade(g,x,y,z,opening,height,depth,angle=0):
    """Horseshoe voussoirs sweep 224 degrees. The lower reveal narrows at the imposts."""
    r = opening*.5
    ring = .25*r
    center_z = height-r-ring
    a = math.radians(angle)
    def pt(u,v,h):
        return (x+u*math.cos(a)-v*math.sin(a), y+u*math.sin(a)+v*math.cos(a),z+h)
    def brick(outline, front, back, mat):
        g.rings([[pt(u,v,h) for u,h in outline] for v in (front,back)],mat)
    arc = [math.radians(-22+224*i/12) for i in range(13)]
    def point(theta,rad):
        return (rad*math.cos(theta),center_z+rad*math.sin(theta))
    # The central opening is genuinely empty, with an inset second surface
    # deep enough to catch a shadow under the alternating stone voussoirs.
    for i,(v,w) in enumerate(zip(arc,arc[1:])):
        outline = [point(v,r),point(w,r),point(w,r+ring),point(v,r+ring)]
        brick(outline,-depth/2,depth/2,
              "terrace" if i%3 else "adobe")
    base_z = point(arc[0],r)[1]
    for s in (-1,1):
        px = s*r*1.07
        for frac, end, width, mat in [(0,.15,.53,"adobe"),(.15,.85,.39,"sand_light"),
                                      (.85,1,.54,"sand")]:
            rad = r*width/2
            brick([(px-rad,base_z*frac),(px+rad,base_z*frac),
                   (px+rad,base_z*end),(px-rad,base_z*end)],-depth*.53,depth*.53,mat)
    # Spandrel panels transfer the straight roof beam into the arch shoulders.
    for s in (-1,1):
        outer = [point(math.radians(t),r+ring) for t in (0,20,40,60,90)]
        if s < 0:
            outer = [(-u,h) for u,h in outer]
        for p,q in zip(outer,outer[1:]):
            brick([p,q,(q[0],height+.036),(p[0],height+.036)],
                  -depth*.35,depth*.44,"sand")


def bulb(g,x,y,z,radius,height,large=True):
    """Faceted glazed ribs swell beyond the drum and then taper into an ogive."""
    count = 20 if large else 12
    profile = [(0,.80),(.12,.96),(.30,1),(.48,.94),(.65,.80),(.80,.55),(.93,.20),(1,.065)]
    rings = [[(x+radius*rr*math.cos(i*math.tau/count),y+radius*rr*math.sin(i*math.tau/count),
               z+height*t) for i in range(count)] for t,rr in profile]
    shades=["ocean"]
    for j in range(len(rings)-1):
        shades += [("ocean","enamel","enamel","glaze","enamel")[i%5] for i in range(count)]
    shades.append("brass")
    g.rings(rings,shades)
    if large:
        # Laid brass wire follows the polygonal dome itself, including the
        # diamond chain between the meridians. No decal or transparent shell.
        def glaze_point(a,t):
            j=next(i for i in range(len(profile)-1) if t<=profile[i+1][0])
            ta,ra=profile[j]
            tb,rb=profile[j+1]
            r=radius*(ra+(rb-ra)*(t-ta)/(tb-ta))
            step=math.tau/count
            r*=math.cos(step/2)/math.cos(a%step-step/2)
            r+=.005
            return (x+r*math.cos(a),y+r*math.sin(a),z+t*height)
        def gilt_line(stops,angle):
            pts = [glaze_point(a+off,t) for a,t in stops for off in (-.010,.010)]
            faces = [(2*j,2*j+1,2*j+3,2*j+2) for j in range(len(stops)-1)]
            grid_face(g,pts,faces,"brass",Vector((math.cos(angle),math.sin(angle),.65)))
        for i in range(10):
            a=i*math.tau/10
            gilt_line([(a,t) for t,_ in profile],a)
            for t in (.13,.42):
                half=math.pi/10
                gilt_line([(a,t),(a+half*.5,t+.10),(a+half,t+.14)],a+half/2)
                gilt_line([(a+half,t+.14),(a+half*1.5,t+.10),(a+2*half,t)],a+half*1.5)
    for t,rr in [(0,.80),(.11,.955)]:
        g.pillar(x,y,z+t*height,radius*rr+.014,radius*rr+.014,.02,"brass",count,0)
    g.pillar(x,y,z+height,.045 if large else .028,.010,.15 if large else .08,"brass",7)
    # Crescent finial formed from individual curved gold fillets.
    s = .085 if large else .045
    cz = z+height+(.20 if large else .116)
    poly = [(-.26,-.92),(-.74,-.55),(-.92,.07),(-.72,.68),(-.22,1),
            (-.45,.46),(-.35,-.02),(.03,-.38),(.50,-.48),(.98,-.23),(.62,-.83),(.12,-1)]
    g.front([(x+p*s,cz+h*s) for p,h in poly],y-.012,.025,"brass")


def terrace_house(g,x,y,z,w,d,h):
    terrace(g,x,y,z,w,d,h,"sand",.052)
    terrace(g,x,y,z+h-.055,w+.075,d+.075,.075,"sand_light",.044)
    # A walkable roof terrace enclosed by a stepped parapet.
    g.box(x,y,z+h+.019,w-.04,d-.04,.015,"terrace")
    for s in (-1,1):
        g.box(x,y+s*(d/2-.037),z+h+.031,w,.074,.10,"sand")
        g.box(x+s*(w/2-.037),y,z+h+.031,.074,d-.15,.10,"sand")


def awning(g,x,y,z,w,d,drop,colors,*,east_facing=False):
    first_vertex=len(g.verts)
    rows = 6
    for col,mat in enumerate(colors):
        left = x+w*(col/len(colors)-.5)
        right = x+w*((col+1)/len(colors)-.5)
        strip = []
        for i in range(rows):
            t = i/(rows-1)
            sag = .15*d*math.sin(t*math.pi)
            level = z-drop*t-sag
            strip.append([(left,y-t*d,level),(right,y-t*d,level)])
        top = [p for row in strip for p in row]
        faces = [(i*2,i*2+1,i*2+3,i*2+2) for i in range(rows-1)]
        grid_face(g,top,faces,mat,Vector((0,0,1)))
        # The scallop is deep enough to be seen as a woven hem at icon scale.
        g.front([(left,z-drop),(right,z-drop),(right-.02,z-drop-.035),
                 ((right+left)/2,z-drop-.068),(left+.02,z-drop-.035)],y-d,.012,mat)
    for px in (x-w/2,x+w/2):
        g.stick((px,y-d,.095),(px,y-d,z-drop+.027),.047,"pinewood",n=6)
        g.stick((px,y,z-.016),(px,y-d,z-drop-.016),.036,"pinewood",n=5)
    if east_facing:
        # Rotate the fabric, scalloped hem and its supports about the gallery rail.
        for point in g.verts[first_vertex:]:
            u,v=point.x-x,point.y-y
            point.x=x-v
            point.y=y+u


def brazier(g,x,y,z):
    for h,r0,r1,thick,mat in [(0,.105,.070,.06,"adobe"),(.06,.055,.05,.08,"brass"),
                               (.14,.075,.132,.07,"brass"),(.21,.11,.11,.009,"coffee")]:
        g.pillar(x,y,z+h,r0,r1,thick,mat,8)


def oasis_palace(g):
    tile_base(g,4,"terrace","ochre")
    terrace(g,-.14,.12,.091,3.04,2.46,.17,"adobe",.18)
    terrace(g,-.14,.12,.25,3.10,2.51,.095,"sand_light",.13)
    # The drum sits on a seven-sided transition above the central audience chamber.
    cx,cy = -.34,.38
    terrace_house(g,cx,cy,.344,1.60,1.39,1.055)
    g.pillar(cx,cy,1.44,.82,.76,.20,"sand_light",8,math.pi/8)
    g.pillar(cx,cy,1.60,.72,.70,.19,"enamel",16)
    g.pillar(cx,cy,1.73,.75,.75,.065,"sand_light",16)
    bulb(g,cx,cy,1.79,.88,.93)
    # Open galleries turn the corner. Angled sunlight passes through every bay.
    for x in (-1.04,-.26,.52):
        arcade(g,x,-.79,.34,.59,.82,.20)
    for y in (-.40,.39):
        arcade(g,.91,y,.34,.60,.82,.20,90)
    terrace(g,-.26,-.72,1.18,2.51,.53,.105,"sand_light")
    terrace(g,.90,.0,1.18,.52,1.72,.106,"sand_light")
    g.box(-.24,-.71,1.284,2.38,.39,.063,"enamel")
    g.box(.90,.135,1.295,.38,1.30,.063,"enamel")
    # Castellated parapets and a pierced turquoise mosaic course wrap the iwan.
    for i in range(12):
        px=-1.43+i*.210
        g.front([(px-.059,1.289),(px+.059,1.289),(px+.059,1.398),
                 (px,1.453),(px-.059,1.398)],-.968,.084,"sand_light")
        g.front([(px-.045,1.222),(px,1.255),(px+.045,1.222),(px,1.198)],
                -.991,.007,"enamel")
    for i in range(8):
        py=-.63+i*.20
        g.box(1.106,py,1.30,.075,.10,.115,"sand_light")
    silk(g,-.28,-1.025,1.40,.61,.68)
    # Festival silk carried out over the eastern arcade is exposed to the
    # player's isometric view; the fired enamel on the dome keeps its own hue.
    awning(g,1.125,-.04,1.46,1.40,.66,.30,
           ["madder","team","ivory","team","ivory","team","madder"],east_facing=True)
    for i in range(3):
        px=-1.04+i*.78
        g.box(px,cy-.70,.36,.38,.043,.61,"coffee")
        g.box(px,cy-.73,.38,.30,.021,.54,"pinewood")
    # Faceted muqarnas-inspired corbels lift the muezzin balcony above a
    # tapered sandstone shaft. Alternating tile belts keep the minaret readable.
    tx,ty=1.20,1.02
    terrace(g,tx,ty,.091,.75,.74,.30,"adobe")
    g.pillar(tx,ty,.39,.30,.23,1.48,"sand",8)
    for h in (.45,1.05,1.62):
        g.pillar(tx,ty,h,.30-(h-.4)*.045,.30-(h-.4)*.045,.048,
                 "enamel" if h>1 else "sand_light",8)
    g.pillar(tx,ty,1.85,.235,.37,.155,"sand_light",8)
    g.pillar(tx,ty,1.99,.38,.38,.115,"enamel",8)
    for i in range(8):
        a=i*math.tau/8
        g.pillar(tx+math.cos(a)*.276,ty+math.sin(a)*.276,2.09,.038,.033,.31,"sand_light",6)
    g.pillar(tx,ty,2.37,.34,.30,.11,"sand_light",8)
    bulb(g,tx,ty,2.46,.29,.41,False)
    for i in range(8):
        a=(i+.5)*math.tau/8+math.pi/8
        tangent=Vector((-math.sin(a),math.cos(a),0))
        outward=Vector((math.cos(a),math.sin(a),0))
        origin=Vector((tx,ty,1.15))+outward*.247
        pts=[origin+tangent*u+Vector((0,0,h)) for u,h in
             ((-.042,0),(.042,0),(.042,.17),(0,.22),(-.042,.17))]
        grid_face(g,pts,[(0,1,2,3,4)],"ocean",outward)
    for xx,yy in ((-1.54,-1.35),(1.39,-.82)):
        terrace(g,xx,yy,.094,.30,.33,.14,"adobe")
        shrub(g,xx,yy,.235,.51,"flower")
    # Patterned basin and stair approach in the sunken courtyard.
    for i in range(3):
        g.box(-.20,-1.33+.084*i,.09,1.31,.44-i*.15,.066*(i+1),"sand_light")
    fx,fy = .87,-1.43
    g.pillar(fx,fy,.093,.30,.34,.061,"adobe",8)
    g.pillar(fx,fy,.15,.34,.32,.075,"sand_light",8)
    g.pillar(fx,fy,.224,.257,.257,.006,"water",8)
    g.pillar(fx,fy,.228,.075,.041,.087,"sand",8)
    g.pillar(fx,fy,.314,.09,.15,.052,"sand_light",8)
    g.pillar(fx,fy,.365,.12,.12,.009,"water",8)
    for x in (-1.34,-.96):
        brazier(g,x,-1.41,.09)
    add_socket("SOCKET_RALLY",(-.2,-1.66,.13))
    add_socket("SOCKET_FIRE_01",(cx,cy,1.84))


def oasis_house(g):
    tile_base(g,2,"terrace","adobe")
    terrace_house(g,-.22,.31,.091,1.19,.87,.68)
    terrace_house(g,.46,.30,.092,.42,.80,.97)
    # Twin pierced archways front the recessed timber doors.
    for x in (-.49,.01):
        arcade(g,x,-.23,.10,.36,.53,.13)
    terrace(g,-.23,-.224,.65,1.04,.34,.084,"sand_light")
    for x in (-.47,.02):
        g.box(x,-.146,.11,.29,.035,.42,"coffee")
        g.box(x,-.165,.125,.20,.02,.35,"pinewood")
    # Woven lattice on the tall wind-catcher. Side slits read from the iso view.
    for z in (.56,.83):
        g.box(.677,.30,z,.023,.35,.153,"coffee")
        for y in (.18,.26,.34,.42):
            g.box(.695,y,z+.004,.021,.023,.147,"oak")
    for y in (.03,.57):
        g.box(.702,y,1.019,.10,.046,.050,"pinewood")
    awning(g,-.28,-.28,.70,.96,.41,.125,["team","linen","team","linen","team","linen","team"])
    # Jar cluster and exterior stair flight connect the court to the low roof.
    for i in range(6):
        g.box(.725,.57-i*.132,.094,.21,.136,.099*(6-i),"adobe")
        g.box(.728,.57-i*.132,.094+.099*(6-i),.216,.138,.024,"sand_light")
    for x,y,r,h,mat in [(.30,-.60,.108,.216,"enamel"),(.47,-.51,.082,.150,"madder"),
                        (.52,-.67,.061,.122,"adobe")]:
        vase(g,x,y,.092,r,h,mat)
    for i in range(4):
        g.box(-.20+i*.24,-.818,.093,.22,.07,.022,"sand_light")
    # Punched parapets, protruding palm-wood joists and kiln-fired lattice tile
    # turn the home into a small courtyard that can be read from the rear too.
    for i in range(4):
        g.box(-.70+i*.26,-.132,.815,.12,.085,.074,"sand_light")
        g.box(-.68+i*.25,-.17,.756,.060,.131,.055,"pinewood")
    for row in range(3):
        for i in range(3):
            g.box(.692,.10+i*.17,.21+row*.105,.022,.12,.069,
                  "adobe" if (row+i)%3 else "sand_light")
    silk(g,.46,-.127,1.03,.24,.33)
    for cx,w in [(-.60,.45),(.61,.36)]:
        g.bevel_box(cx,-.785,.094,w,.10,.21,"adobe",.018)
        g.box(cx,-.785,.302,w+.024,.123,.032,"sand_light")
    terrace(g,-.68,-.66,.091,.24,.24,.12,"adobe")
    shrub(g,-.68,-.66,.208,.49,"flower")


ASSETS = (
    ("town_center_east_asia_dark",eastern_palace),
    ("house_east_asia_dark",eastern_house),
    ("town_center_desert_oasis_dark",oasis_palace),
    ("house_desert_oasis_dark",oasis_house),
)


def build(directory, only=None):
    directory.mkdir(parents=True,exist_ok=True)
    for name,recipe in selected_assets(ASSETS, only):
        reset_scene()
        geo=CourtMesh()
        recipe(geo)
        geo.remove_buried_faces()
        obj=geo.object(name,paintbox(),ao=True)
        apply_architectural_paint(obj,geo.materials)
        export_glb(str(directory / (name+".glb")),export_vertex_color="ACTIVE")


if __name__ == "__main__":
    build(*generator_args())
