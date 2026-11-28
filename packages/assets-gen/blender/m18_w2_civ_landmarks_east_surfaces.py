"""Open sculpted surfaces shared by the academy, pyramid and steppe shrine."""
from math import cos, pi, sin, tau
from mathutils import Vector


def skin(g, rows, mat, outward):
    """Loft a visible skin without a hidden duplicated back, retaining its winding."""
    start = len(g.verts)
    width = len(rows[0])
    g.verts.extend(Vector(p) for row in rows for p in row)
    normal = Vector(outward)
    for j in range(len(rows) - 1):
        for i in range(width - 1):
            a = start + j * width + i
            corners = (a, a+1, a+width+1, a+width)
            p,q,r = (g.verts[k] for k in corners[:3])
            if (q-p).cross(r-p).dot(normal) < 0:
                corners = corners[::-1]
            g.faces.append(corners)
            g.materials.append(mat)


def cord(g, path, radius, mat, sides=7):
    """A continuous tube whose rings follow the tangent of each bend."""
    path = [Vector(p) for p in path]
    loops = []
    for i, p in enumerate(path):
        t = (path[min(i+1,len(path)-1)] - path[max(0,i-1)]).normalized()
        h = Vector((0,0,1)) if abs(t.z)<.92 else Vector((1,0,0))
        u = t.cross(h).normalized()
        if i and u.dot(previous)<0:
            u.negate()
        v = t.cross(u)
        previous = u
        loops.append([p + radius*(u*cos(j*tau/sides)+v*sin(j*tau/sides)) for j in range(sides)])
    n = len(loops[0]); offset = len(g.verts)
    g.verts.extend(p for ring in loops for p in ring)
    for j in range(len(loops)-1):
        for i in range(n):
            a=offset+j*n+i; b=offset+j*n+(i+1)%n
            g.faces.append((a,b,b+n,a+n)); g.materials.append(mat)
    g.faces.extend([tuple(offset+i for i in reversed(range(n))),
                    tuple(offset+(len(loops)-1)*n+i for i in range(n))])
    g.materials.extend([mat,mat])


def oval(g, center, radii, mat, n=12, m=8, tilt=0):
    x,y,z = center; rx,ry,rz = radii
    rings = []
    for k in range(1,m):
        lat = -pi/2 + pi*k/m
        points=[]
        for j in range(n):
            a=tau*j/n
            dx,dy=rx*cos(lat)*cos(a), ry*cos(lat)*sin(a)
            points.append((x+dx*cos(tilt)-dy*sin(tilt),y+dx*sin(tilt)+dy*cos(tilt),z+rz*sin(lat)))
        rings.append(points)
    g.rings(rings,mat)


def streamer(g,a,b,depth,mat,phase=0):
    """Taut top edge and a freely curling, cut linen hem."""
    a,b=Vector(a),Vector(b)
    side=(b-a).cross(Vector((0,0,1))).normalized()
    rows=[]
    for v in (0,.24,.62,1.):
        row=[]
        for j in range(6):
            u=j/5
            p=a.lerp(b,u)+side*depth*v*(.21*sin(5*u+phase)+.25*v)
            p.z-=depth*v*(.85+.16*cos(4*u+phase)-.19*abs(2*u-1))
            row.append(tuple(p))
        rows.append(row)
    skin(g,rows,mat,side)
    # The hanging textile is visible from either side; give it a physical hem.
    reverse=[[tuple(Vector(p)-side*.002) for p in row] for row in rows]
    skin(g,reverse,mat,-side)
    cord(g,rows[-1],depth*.016,mat,4)
