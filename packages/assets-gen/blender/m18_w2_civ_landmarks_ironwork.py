"""Cut shingles, raised masonry faces and turned hardware shared by the three workshops."""
from math import cos, pi, sin, tau
from mathutils import Vector

PAINT = {
    'hall_pine': ('b28143', 'shingle'), 'hall_honey': ('cb9c52', 'shingle'),
    'hall_sap': ('a9763f', 'wood'), 'hall_weather': ('988052', 'shingle'),
    'hall_carve': ('914e32', 'wood'), 'hall_ribbon': ('cf9154', 'wood'),
    'hall_tar': ('4e3830', 'wood'), 'hall_boss': ('a98048', 'gilt_bronze'),
    'hall_hide': ('825337', 'leather'), 'hall_brass': ('dbab59', 'gilt_bronze'),
    'iron_brick': ('a65b40', 'masonry'), 'iron_firebrick': ('bd7650', 'masonry'),
    'iron_clinker': ('864d3a', 'masonry'), 'iron_cast': ('454c50', 'cast_iron'),
    'iron_band': ('5f686c', 'cast_iron'), 'iron_copper': ('b67550', 'gilt_bronze'),
    'iron_lip': ('d29666', 'gilt_bronze'), 'iron_bolt': ('a9a095', 'steel'),
    'iron_ember': ('ff8d36', 'amber'), 'iron_coal': ('393638', 'obsidian'),
    'iron_ash': ('908773', 'granite'), 'iron_cloth': ('b7a177', 'cloth'),
    'yard_slate': ('667685', 'shingle'), 'yard_blue': ('7c8a94', 'shingle'),
    'yard_grey': ('899194', 'shingle'), 'yard_dark': ('586874', 'shingle'),
    'yard_mail': ('848884', 'mail'), 'yard_plate': ('aab1ae', 'lamellar'),
    'yard_oak': ('a68459', 'wood'), 'yard_frame': ('74583c', 'wood'),
    'yard_plaster': ('dfcfac', 'plaster'), 'yard_glass': ('59696a', 'glazed_tile'),
    'yard_strap': ('64615b', 'cast_iron'), 'yard_skin': ('875137', 'leather'),
}


def add(g, points, faces, mat):
    start = len(g.verts)
    g.verts.extend(Vector(p) for p in points)
    for face in faces:
        g.faces.append(tuple(start + i for i in face))
        g.materials.append(mat)


def dressed(g, points, normal, height, pigment, chamfer=.08):
    """The outer face, exposed return and chipped bevel of a tile or an ashlar."""
    p = [Vector(v) for v in points]
    n = Vector(normal).normalized()
    if (p[1]-p[0]).cross(p[2]-p[0]).dot(n) < 0:
        p.reverse()
    center = sum(p, Vector()) / len(p)
    count = len(p)
    loops = [p, [v+n*height*.55 for v in p],
             [v.lerp(center,chamfer)+n*height for v in p]]
    faces = [(layer*count+i,layer*count+(i+1)%count,(layer+1)*count+(i+1)%count,(layer+1)*count+i)
             for layer in range(2) for i in range(count)]
    faces.append(tuple(i+count*2 for i in range(count)))
    add(g, [v for row in loops for v in row], faces, pigment)


def tube(g, points, radius, tag, sides=10, radii=None):
    """Transport the section between bends, keeping a clean elbow with no elbow balls."""
    p = [Vector(v) for v in points]
    tangent = (p[1]-p[0]).normalized()
    u = tangent.orthogonal().normalized()
    loops = []
    for i, center in enumerate(p):
        forward = (p[min(i+1,len(p)-1)] - p[max(0,i-1)]).normalized()
        u = (forward.cross(u).cross(forward)).normalized()
        v = forward.cross(u)
        r = radii[i] if radii else radius
        loops.append([center+r*(u*cos(j*tau/sides)+v*sin(j*tau/sides)) for j in range(sides)])
    faces = [(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
             for i in range(len(p)-1) for j in range(sides)]
    add(g,[v for loop in loops for v in loop],faces,tag)


def turn(g, origin, axis, profile, count, tag, phase=0):
    """Profile pairs are axial distance and radius. A return lip models open mouths."""
    w = Vector(axis).normalized()
    u = (Vector((1,0,0)) if abs(w.x)<.9 else Vector((0,1,0)))
    u = (u-u.dot(w)*w).normalized()
    v = w.cross(u)
    circle = [u*cos(phase+j*tau/count)+v*sin(phase+j*tau/count) for j in range(count)]
    center = Vector(origin)
    for row, ((h,r),(hh,rr)) in enumerate(zip(profile,profile[1:])):
        pts = [center+w*z+c*rad for z,rad in ((h,r),(hh,rr)) for c in circle]
        faces = [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
        add(g,pts,faces,tag[row] if isinstance(tag,list) else tag)


def shingle_field(g, point, normal, rows, cols, colors, depth):
    """Staggered slate or split cedar; the clipped toe belongs to the individual shake."""
    for row in range(rows):
        # Clip half slates at bargeboards instead of protruding over the gable.
        offset = .46*(row%2)
        cuts = [0]+[(j+offset)/cols for j in range(cols) if 0<j+offset<cols]+[1]
        for j,(l,r) in enumerate(zip(cuts,cuts[1:])):
            noise = sin(31*row+17*j)
            a,b = l+.00045,r-.00045
            margin=(b-a)*.09
            top = row/rows
            toe = (row+1)/rows
            p=[point(a,top),point(b,top),point(b,toe-.0032),point(b-margin,toe),
               point(a+margin*1.4,toe+.0015*noise),point(a,toe-.003)]
            dressed(g,p,normal((l+r)/2,(top+toe)/2),depth*(1+.12*noise),
                    colors[(row*7+j*3+(j//4))%len(colors)],.048)


def paving(g,cx,cy,w,d,nx,ny,z=0):
    for i in range(ny):
        for j in range(nx):
            x=cx+w*((j+.5)/nx-.5)
            y=cy+d*((i+.5)/ny-.5)
            height=.054+.008*sin(21*i+9*j)
            g.bevel_box(x,y,z,w/nx-.006,d/ny-.006,height,
                        ('mossstone','ashlar','stone','iron_ash')[(j+3*i)%4],.013)


def banner(g,x,y,z,w,h):
    """Draped swallowtail, rolled over a bronze rail; coloured on both faces."""
    g.stick((x-w*.64,y,z+.01),(x+w*.64,y,z+.01),.036,'hall_boss',n=10)
    for j in range(10):
        def p(i,v):
            f=i/10
            return (x+w*(f-.5), y-.018-.025*sin(2.5*tau*f+.7*v)*(.15+.85*v),
                    z-v*h*(1-.24*(1-abs(2*f-1))))
        for i in range(3):
            lo, hi = i/3, (i+1)/3
            q=[p(j,lo),p(j+1,lo),p(j+1,hi),p(j,hi)]
            back=[(px,py+.003,pz) for px,py,pz in q]
            faces=[(3,2,1,0),(4,5,6,7)]
            if j==0: faces.append((0,4,7,3))
            if j==9: faces.append((1,2,6,5))
            if i==2: faces.append((2,3,7,6))
            add(g,q+back,faces,'team')
        a,b=p(j,1),p(j+1,1)
        g.stick(a,b,.009,'hall_brass',n=4)
