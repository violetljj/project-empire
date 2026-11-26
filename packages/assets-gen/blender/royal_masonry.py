"""Carved stonework, timber and slate details for the five western royal landmarks."""

import math
from collections import Counter, defaultdict
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import make_pbr_material

TAU = 2 * math.pi


def remove_buried_faces(g):
    """Cull only polygons strictly inside other closed convex masonry/timber solids.

    Overlapping plinths, voussoirs and buttresses are useful when carving the model.
    Their concealed geometry does not need to reach the GPU. Keep all coplanar faces,
    open shells and exposed bevels. Convex half-space containment covers the whole
    polygon, independently of the camera heading.
    """
    components=[]
    # Each closed primitive has exclusive contiguous vertex IDs. Its first face
    # need not include every vertex: extend the interval across all incident faces.
    links=list(range(len(g.verts)))
    def root(i):
        while links[i]!=i:
            links[i]=links[links[i]]
            i=links[i]
        return i
    for face in g.faces:
        head=root(face[0])
        for i in face[1:]:
            links[root(i)]=head
    islands=defaultdict(list)
    for i,face in enumerate(g.faces):
        islands[root(face[0])].append(i)
    for key, face_ids in islands.items():
        vertices={v for i in face_ids for v in g.faces[i]}
        points=[Vector(g.verts[i]) for i in vertices]
        low=[min(p[a] for p in points) for a in range(3)]
        high=[max(p[a] for p in points) for a in range(3)]
        if math.prod(b-a for a,b in zip(low,high)) < .001:
            continue
        edges=Counter(tuple(sorted((a,b))) for i in face_ids for a,b in
                      zip(g.faces[i],g.faces[i][1:]+g.faces[i][:1]))
        if any(n!=2 for n in edges.values()):
            continue
        center=sum(points,Vector())/len(points)
        planes=[]
        for i in face_ids:
            face=g.faces[i]
            p,a,b=(Vector(g.verts[k]) for k in face[:3])
            normal=(a-p).cross(b-p)
            if normal.length < 1e-8:
                break
            normal.normalize()
            if normal.dot(center-p)>0:
                normal.negate()
            # Moving the plane outward on a concave solid could invent an occluder.
            dist=normal.dot(p)
            if any(normal.dot(q)-dist > 1e-6 for q in points):
                break
            planes.append((normal,dist))
        else:
            components.append((key,low,high,planes))
    kept=[]; colors=[]
    for face,color in zip(g.faces,g.materials):
        points=[Vector(g.verts[i]) for i in face]
        center=sum(points,Vector())/len(points)
        owner=root(face[0])
        hidden=False
        for key,low,high,planes in components:
            if key==owner or any(center[a]<=low[a] or center[a]>=high[a] for a in range(3)):
                continue
            if all(normal.dot(center) < d-1e-6 and
                   all(normal.dot(p) <= d+1e-7 for p in points) for normal,d in planes):
                hidden=True
                break
        if not hidden:
            kept.append(face);colors.append(color)
    g.faces,g.materials=kept,colors


def royal_palette():
    paints = palette()
    for name, hexcode in {
        "ashlar": "b5a894", "creamstone": "dfcdae", "mortar": "8c8579",
        "mossstone": "9e9d85", "dusk": "443f40", "slateblue": "465966",
        "lead": "586f7a", "shale": "68828b", "bronze": "a16c3c",
        "lichen": "809366", "leaf": "657947", "strawshade": "a97a3b",
    }.items():
        rgb = [int(hexcode[i:i+2], 16) / 255 for i in (0, 2, 4)]
        linear = [c / 12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        paints[name] = (paints["stone"][0], (*linear, 1.))
    glow = make_pbr_material("MAT_ROYAL_AMBER_GLASS", (.65,.36,.12,1), roughness=.42,
                             emission_color=(.98,.44,.105,1), emission_strength=.32)
    paints["glass"] = (glow, (1,1,1,1))
    return paints


def place(g, part, x, y, z=0, yaw=0):
    """Place a complete local facade, preserving batching and outward winding."""
    offset = len(g.verts)
    sine, cosine = math.sin(yaw), math.cos(yaw)
    g.verts.extend([Vector((x+a*cosine-b*sine, y+a*sine+b*cosine, z+c)) for a,b,c in part.verts])
    g.faces.extend([tuple(offset+i for i in face) for face in part.faces])
    g.materials.extend(part.materials)


def clipped(g, x, y, z, w, d, h, color, cut=.055):
    # The sloping bevel catches skylight on copings and upper plinths.
    cut = min(cut, w*.15, d*.15)
    lip = min(h*.18, cut*.46, .027)
    def loop(width, depth, level):
        a,b=width/2,depth/2
        return [(x+i,y+j,level) for i,j in [(-a+cut,-b),(a-cut,-b),(a,-b+cut),
                (a,b-cut),(a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)]]
    g.rings([loop(w,d,z),loop(w,d,z+h-lip),loop(w-2*lip,d-2*lip,z+h)],color)


def spun(g, x, y, rings, sides, colors, phase=0):
    """A continuous turned profile, with closed caps and material by band."""
    loops=[[(x+r*math.cos(phase+TAU*i/sides),y+r*math.sin(phase+TAU*i/sides),z)
            for i in range(sides)] for z,r in rings]
    materials=[colors[0]]+[m for m in colors for _ in range(sides)]+[colors[-1]]
    g.rings(loops,materials)


def opening(g, x, y, z, radius, jamb, rise, band, depth, gothic=False):
    """Freestanding arch with a real clear span, wedge-shaped voussoirs and jambs."""
    tip=z+jamb
    def point(i, outer):
        a=i*math.pi/8
        u=math.cos(a)
        h=math.sin(a)
        if gothic:
            # Intersection of two circular arcs, each centred on the opposite half.
            h=math.sqrt(max(0,1.5**2-(abs(u)+.5)**2))/math.sqrt(2)
        return x+(radius+outer)*u, tip+(rise+outer)*h
    for sign in (-1,1):
        xx=x+sign*(radius+band*.5)
        g.box(xx,y+depth/2,z,band,depth,jamb,"ashlar")
        g.box(xx,y+depth/2,z,band+.08,depth+.07,.083,"mortar")
        g.box(xx,y+depth/2,tip-.082,band+.07,depth+.06,.084,"creamstone")
    for i in range(8):
        poly=[point(i,0),point(i+1,0),point(i+1,band),point(i,band)]
        wedge=[(a,b,c) for b in (y,y+depth) for a,c in poly]
        # Adjacent voussoirs touch at their radial cuts. Only the front, back,
        # intrados and extrados are exposed around the real arched opening.
        g.solid(wedge,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(2,6,7,3)],
                "creamstone" if i%3 else "ashlar")
    return tip+rise+band


def lancet(g,x,y,z,w,h,frame="creamstone",glow=True):
    """Deep pointed reveal with a double lancet, centre mullion and stone sill."""
    shoulder=z+.58*h
    shape=[(x-w/2,z),(x+w/2,z),(x+w/2,shoulder),(x+w*.31,z+h*.83),
           (x,z+h),(x-w*.31,z+h*.83),(x-w/2,shoulder)]
    g.front(shape,y,.041,frame)
    def inset(fx,fz,clr,yy):
        g.front([(x+(a-x)*fx,z+h*.46+(c-z-h*.46)*fz) for a,c in shape],
                yy,.016,clr)
    inset(.79,.85,"dusk",y-.006)
    inset(.62,.73,"glass" if glow else "slateblue",y-.011)
    g.box(x,y-.017,z+h*.12,.024,.014,h*.66,frame)
    g.box(x,y-.012,z-.026,w+.067,.084,.054,frame)


def battlement(g, x,y,z,w,d,count,axis="x"):
    for i in range(count):
        along=((i+.5)/count-.5)*w
        a,b=(x+along,y) if axis=="x" else (x,y+along)
        width=w/count*.54
        mx,my=(width,d) if axis=="x" else (d,width)
        merlon(g,[(a+dx*mx,b+dy*my) for dx,dy in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]],z)


def merlon(g, corners, z):
    # Weather the upper surface with a visible inward slope. The base sits in the coping.
    x=sum(v[0] for v in corners)/4; y=sum(v[1] for v in corners)/4
    bottom=[(a,b,z) for a,b in corners]
    top=[(x+(a-x)*.95,y+(b-y)*.92,z+.20+.018*(i//2)) for i,(a,b) in enumerate(corners)]
    g.solid(bottom+top,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],
            ["ashlar","stone","ashlar","stone","creamstone"])


def crest_banner(g, x, y, top, w, height):
    """Heavy heraldic cloth falls in broad sculpted folds with a woven gold chevron."""
    g.stick((x-w*.60,y,top+.025),(x+w*.60,y,top+.025),.043,"brass",n=6)
    columns=[(-.5,0,.82),(-.28,-.047,.88),(0,.009,1),(.26,-.044,.90),(.5,0,.83)]
    def point(col,t):
        u,dy,length=columns[col]
        return x+w*u, y+dy-.026*t, top-t*height*length
    for i in range(4):
        pts=[point(i,0),point(i+1,0),point(i+1,1),point(i,1)]
        # The client replaces the team material; retain facing triangles for both sides.
        g.rings([pts,[(a,b+.006,c) for a,b,c in pts]],"team")
        stripe=[point(i,.78),point(i+1,.78),point(i+1,.825),point(i,.825)]
        stripe=[(a,b-.004,c) for a,b,c in stripe]
        g.solid(stripe,[(0,3,2,1)],"brass")
    def thread(u,t):
        i=next(i for i in range(4) if columns[i][0]<=u<=columns[i+1][0])
        a,b=point(i,t),point(i+1,t)
        mix=(u-columns[i][0])/(columns[i+1][0]-columns[i][0])
        return tuple((1-mix)*a[k]+mix*b[k]-(.009 if k==1 else 0) for k in range(3))
    # The sheaf device is embroidered into the wool and follows its folds.
    for outline in [[(0,.18),(.08,.31),(0,.58),(-.08,.31)],
                    [(-.18,.27),(-.07,.33),(0,.51),(-.15,.43)],
                    [(.18,.27),(.07,.33),(0,.51),(.15,.43)],
                    [(-.11,.46),(.11,.46),(.08,.52),(-.08,.52)]]:
        points=[thread(u,t) for u,t in outline]
        g.solid(points,[(0,1,2,3)],"brass")


def roof_panels(g,x,y,z,w,d,rise,scheme):
    """Hipped roof with fish-tail courses, rolled hip flashing and a capped ridge."""
    colors={"thatch":("straw","rush","wheat"),"tile":("tile","red","ember"),
            "slate":("slateblue","lead","shale")}[scheme]
    # Ridge runs along X. The hipped end planes almost halve its length.
    endcut=min(w*.26, d*.39)
    hw,hd=w/2,d/2
    hip=[(x-hw,y-hd,z),(x+hw,y-hd,z),(x+hw,y+hd,z),(x-hw,y+hd,z)]
    ends=[(x-hw+endcut,y,z+rise),(x+hw-endcut,y,z+rise)]
    g.solid(hip+ends,[(0,3,2,1),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],colors[0])
    for sign in (-1,1):
        def point(f,u,offset):
            # f goes from ridge to eave, u goes from left to right.
            return (x+(u-.5)*(w-2*endcut*(1-f)),y+sign*(hd*f+.003),z+rise*(1-f)+offset)
        for row in range(4):
            top,bottom=row/4,(row+1)/4
            segments=8
            cuts=[0]+[(j+(.45 if row%2 else 0))/segments for j in range(segments+1)
                       if 0<(j+(.45 if row%2 else 0))/segments<1]+[1]
            for col,(u,v) in enumerate(zip(cuts,cuts[1:])):
                no=(row*13+col*19+(1 if sign>0 else 0))%11
                pigment=colors[0 if no<6 else 1 if no<10 else 2]
                # One shingle face + lower lip; its upper edge is tucked under the previous course.
                edge=.013+(no%3)*.002
                aa=point(top,u+.0008,.011); bb=point(top,v-.0008,.011)
                cc=point(bottom,v-.001,edge+.012); ee=point(bottom,u+.001,edge+.012)
                dd=point(bottom+.009,(u+v)/2,edge+.012)
                q=[aa,bb,cc,dd,ee]
                q += [(a,b,c-.016) for a,b,c in (cc,dd,ee)]
                g.solid(q,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],pigment)
    for sign in (-1,1):
        def hip_point(f,u,offset):
            return (x+sign*(hw-endcut+endcut*f+.002), y+hd*f*(2*u-1), z+rise*(1-f)+offset)
        for row in range(4):
            top,bottom=row/4,(row+1)/4
            count=row+1
            for j in range(count):
                a,b=j/count,(j+1)/count
                cc,dd=hip_point(bottom,b,.028),hip_point(bottom,a,.028)
                q=[hip_point(top,a,.012),hip_point(top,b,.012),cc,dd,
                   (cc[0],cc[1],cc[2]-.017),(dd[0],dd[1],dd[2]-.017)]
                faces=[(0,2,3),(2,4,5,3)] if row==0 else [(0,1,2,3),(2,4,5,3)]
                g.solid(q,faces,colors[(row+j*3)%7//3])
    for j,k in ((0,0),(1,1),(2,1),(3,0)):
        g.stick(hip[j],ends[k],.074,colors[1],n=5)
    g.stick(ends[0],ends[1],.093,"brass" if scheme=="slate" else colors[1],n=6)


def masonry_face(g, width, height, rows):
    """Face against local Y=0; exposed alternating courses bond around dressed quoins."""
    for row in range(rows):
        z=row*height/rows
        slots=round(width/.34)
        edges=[0]+[(i+(.49 if row%2 else 0))/slots for i in range(slots+1)
                   if 0<(i+(.49 if row%2 else 0))/slots<1]+[1]
        for col,(a,b) in enumerate(zip(edges,edges[1:])):
            k=(row*11+col*13)%17
            tint="ashlar" if k<9 else "stone" if k<14 else "creamstone" if k==14 else "mossstone"
            # Four front corners and one bevelled face catch both high and raking sunlight.
            left,right=(a-.5)*width+.009,(b-.5)*width-.009
            low,high=z+.007,z+height/rows-.007
            # Embedded relief: its back and base are already sealed by the structural wall.
            face=[(left,-.019,low),(right,-.019,low),(right,-.019,high-.012),
                  (right-.012,-.007,high),(left+.012,-.007,high),(left,-.019,high-.012)]
            offset=len(g.verts)
            g.verts.extend(Vector(p) for p in face)
            for polygon in ((0,1,2,5),(5,2,3,4)):
                g.faces.append(tuple(offset+j for j in polygon));g.materials.append(tint)


def turret(g,x,y,z,r,h,finish="crenel"):
    """Battered round tower. Painted stone courses have a staggered cylindrical bond."""
    n=10
    phase=math.pi/n
    spun(g,x,y,[(z,r*1.12),(z+h*.12,r*1.08),(z+h*.26,r),(z+h*.85,r*.94),
                (z+h*.88,r),(z+h*.94,r*1.09),(z+h,r*1.09)],n,
         ["mortar","ashlar","stone","creamstone","ashlar","creamstone"],phase)
    # Salt-and-pepper ashlar flecks on the shaft and carved redoubt above each arrow slit.
    for row in range(3):
        ratio=.27+row*.17
        for i in range(n):
            if (i+row)%3: continue
            a=phase+TAU*(i+.5)/n
            b=TAU*.32/n
            rr=r*(1.008-(ratio-.26)*.102)
            pts=[(x+rr*math.cos(t),y+rr*math.sin(t),z+h*v)
                 for t,v in ((a-b,ratio),(a+b,ratio),(a+b,ratio+.07),(a-b,ratio+.07))]
            start=len(g.verts);g.verts.extend(Vector(p) for p in pts)
            g.faces.append(tuple(start+k for k in range(4)));g.materials.append("ashlar")
    for angle in (0,math.pi/2,math.pi,math.pi*1.5):
        face=Joinery()
        face.front([(-r*.067,0),(r*.067,0),(r*.067,h*.16),(0,h*.19),(-r*.067,h*.16)],
                   -.012,.015,"dusk")
        place(g,face,x+math.sin(angle)*r*.94,y-math.cos(angle)*r*.94,z+h*.55,angle)
    if finish=="drum":
        spun(g,x,y,[(z+h,r),(z+h+.12,r*.94),(z+h+.18,r*1.03)],n,["ashlar","creamstone"],phase)
    elif finish=="crenel":
        for i in range(8):
            a=TAU*i/8
            span=TAU*.25/8
            corners=[(x+rad*math.cos(t),y+rad*math.sin(t)) for rad,t in
                     ((r*1.085,a-span),(r*1.085,a+span),(r*.76,a+span),(r*.76,a-span))]
            merlon(g,corners,z+h)
    else:
        colors=("slateblue","lead","shale") if finish=="spire" else ("tile","red","ember")
        spun(g,x,y,[(z+h-.015,r*1.21),(z+h+.045,r*1.24),(z+h+.26,r*.78),
                    (z+h+.28,r*.84),(z+h+.54,r*.42),(z+h+.55,r*.48),
                    (z+h+.88,r*.045)],n,[colors[0],colors[1],colors[0],colors[1],colors[0],colors[1]],phase)
        spun(g,x,y,[(z+h+.85,.027),(z+h+.90,.056),(z+h+.95,.029),(z+h+1.07,.006)],
             7,["brass"]*3)
