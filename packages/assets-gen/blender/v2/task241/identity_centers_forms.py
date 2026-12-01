"""Construction details shared by the six TASK-241 town centres."""

import math

from building_fittings import foundation
from mesh import UV_SURFACE, beam, box, material, mesh, plain, profile_z


TEMPLATE_SIZE = 4.0
HEIGHT_SAFETY = 4.35


class Workshop:
    """Choose scanned surfaces for the final pass and one neutral clay for massing."""

    def __init__(self, style, tier, review, detailed):
        self.style = style
        self.tier = tier
        self.review = review
        self.detailed = detailed

    def surface(self, scan):
        if self.detailed:
            return material(scan)
        return plain("Unpainted model clay", (.44, .43, .41), .86)

    def tint(self, name, rgb, rough=.82, metallic=0.0):
        return plain(name, rgb, rough, metallic) if self.detailed else self.surface(None)

    def pad(self, name, height, surface):
        return foundation(name, (TEMPLATE_SIZE, TEMPLATE_SIZE), height, surface)

    def strip(self, name, band, x0, x1, y0, y1, z, height):
        """A vertical baked trim lying on a frontage or a perpendicular return."""
        if not self.detailed:
            return
        from mesh import trim_layout
        layout = trim_layout(self.style)[band]
        v0, v1 = layout["uv_v_range_blender_bottom_up"]
        u1 = math.hypot(x1-x0, y1-y0)/layout["repeat_u_tiles"]
        coords = [(x0,y0,z),(x1,y1,z),(x1,y1,z+height),(x0,y0,z+height)]
        face = mesh(name, coords, [(0,1,2,3)], self.surface(self.style), auto_uv=False)
        uv = face.data.uv_layers.new(name=UV_SURFACE)
        for loop, coord in zip(face.data.loops, ((0,v0),(u1,v0),(u1,v1),(0,v1)), strict=True):
            uv.data[loop.index].uv = coord


def blocks(name, center, size, mat, layers, *, bevel=.014):
    """Solid masonry with real offsets between the visible courses."""
    cx, cy, floor = center
    width, depth, height = size
    for layer in range(layers):
        h = height/layers
        reveal = min(.032, h*.18)
        inset = .04*((layer+1) % 2)
        box(name, (cx,cy,floor+layer*h+h/2), (width-inset,depth-inset,h-reveal),
            mat, bevel=bevel)


def staircase(name, x, front, base, width, run, rise, steps, mat):
    for level in range(steps):
        advance = run*(steps-level)/steps
        height = rise*(level+1)/steps
        box(name, (x,front+run-advance/2,base+height/2),
            (width,advance,height), mat, bevel=.010)


def rail_grid(name, center, width, height, surface, bars, *, side=False):
    """Place a timber or wrought-iron window on the specified outer wall."""
    x, y, z = center

    def at(h, v):
        return (x, y+h, z+v) if side else (x+h, y, z+v)

    for a, b in (((-.5,-.5),(-.5,.5)), ((.5,-.5),(.5,.5)),
                 ((-.5,-.5),(.5,-.5)), ((-.5,.5),(.5,.5))):
        beam(name, at(a[0]*width,a[1]*height), at(b[0]*width,b[1]*height), .026,.026,surface,bevel=.004)
    for i in range(1,bars+1):
        xoff = (-.5+i/(bars+1))*width
        beam(name, at(xoff,-height/2), at(xoff,height/2),.018,.018,surface,bevel=.003)
    beam(name,at(-width/2,0),at(width/2,0),.018,.018,surface,bevel=.003)


def rounded_arch(name, center, span, spring, section, depth, surface, *, n=7):
    """Stone voussoirs following a semicircle in the X/Z plane."""
    x, y, low = center
    r = span/2
    for i in range(n):
        a = math.pi*i/n+.008
        b = math.pi*(i+1)/n-.008
        contour = [(x+rad*math.cos(turn),low+spring+rad*math.sin(turn))
                   for rad,turn in ((r,a),(r,b),(r+section,b),(r+section,a))]
        verts = [(vx,vy,vz) for vy in (y-depth/2,y+depth/2) for vx,vz in contour]
        mesh(name, verts, [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
             surface, bevel=.008)
    for offset in (-r-section/2,r+section/2):
        box(name + " jamb",(x+offset,y,low+spring/2),(section,depth,spring),surface,bevel=.012)


def round_lid(name, center, radius, floor, height, surface, *, sides=40, rings=7):
    profile = [(radius,floor)]
    for i in range(1,rings+1):
        angle = (i/rings)*math.pi*.5
        profile.append((max(.009,radius*math.cos(angle)),floor+height*math.sin(angle)))
    return profile_z(name, profile, surface, center=center, sides=sides, cap=True)


def hip_roof(name, center, width, depth, floor, rise, surface, *, flare=.11, ridge=.37):
    """Rectangular hipped roof with genuinely swept lower eaves and a straight ridge."""
    count = 12
    samples = ((-.5,-.5),(-.20,-.5),(.2,-.5),(.5,-.5),(.5,-.15),(.5,.15),
               (.5,.5),(.20,.5),(-.2,.5),(-.5,.5),(-.5,.15),(-.5,-.15))
    shoulder = 1.01-ridge
    rings = [(1.0,1.0,-.07),(1.01,1.01,0),(ridge+shoulder*.81,.77,.18),
             (ridge+shoulder*.57,.57,.43),(ridge+shoulder*.31,.38,.69),(ridge,.019,1.0)]
    vertices = []
    peak = lambda sx,sy: math.pow(abs(sx*sy)*4,4)
    for a,b,z in rings:
        for sx,sy in samples:
            vertices.append((center[0]+sx*width*a,center[1]+sy*depth*b,
                             floor+rise*z+flare*max(0,1-z)**2*peak(sx,sy)))
    faces=[tuple(range(count))[::-1],tuple(range((len(rings)-1)*count,len(rings)*count))]
    for i in range(len(rings)-1):
        for j in range(count):
            k=(j+1)%count
            faces.append((i*count+j,i*count+k,(i+1)*count+k,(i+1)*count+j))
    roof = mesh(name,vertices,faces,surface,smooth=True,auto_uv=False)
    uv = roof.data.uv_layers.new(name=UV_SURFACE)
    for face in roof.data.polygons:
        # Keep tile rows continuous from eave to ridge on each hip face.
        z_axis = float(face.normal.z)
        if face.loop_total != count or abs(z_axis) < .95:
            axis = 0 if abs(face.normal.x) > abs(face.normal.y) else 1
            along = 1-axis
            side = -1 if face.center[axis] < center[axis] else 1
            for index in face.loop_indices:
                p = roof.data.vertices[roof.data.loops[index].vertex_index].co
                uv.data[index].uv = (p[along],side*(p[axis]-center[axis])-.45*(p.z-floor))
        else:
            for index in face.loop_indices:
                p = roof.data.vertices[roof.data.loops[index].vertex_index].co
                uv.data[index].uv = (p.x,p.y)
    return roof


def gable(name, center, width, depth, base, rise, surface, *, upsweep=.0, axis="x"):
    """Closed stave-hall roof, with paired pitched faces and tapered end ridge."""
    x, y = center
    sections = ((-.5,upsweep),(-.36,0),(.08,-.025),(.38,0),(.5,upsweep*.72))
    profile = ((-.5,-.085),(-.5,0),(-.24,.58),(0,1),(.24,.58),(.5,0),(.5,-.085))
    def point(u, v, h):
        return (x+u*width,y+v*depth,base+h) if axis == "x" else (x+v*depth,y+u*width,base+h)
    vertices = [point(u, v, z*rise+(1-abs(v)*2)*lift) for u,lift in sections for v,z in profile]
    n = len(profile)
    faces = [tuple(range(n))[::-1],tuple(range(n*(len(sections)-1),n*len(sections)))]
    for i in range(len(sections)-1):
        for j in range(n):
            k=(j+1)%n
            faces.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    return mesh(name,vertices,faces,surface,bevel=.016)


def flat_astral_panel(name, center, mat, *, span=.33, depth=.08):
    x,y,z=center
    points = [(x+span*.5*math.cos(i*math.tau/12),y,z+span*.5*math.sin(i*math.tau/12))
              for i in range(12)]
    faces = [tuple(range(12))[::-1],tuple(range(12,24))]
    faces.extend((i,(i+1)%12,(i+1)%12+12,i+12) for i in range(12))
    return mesh(name,points+[(x,y+depth,z) for x,y,z in points],faces,mat,bevel=.012)
