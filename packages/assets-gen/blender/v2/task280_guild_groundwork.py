"""Natural site paving and narrow charcoal dressings at the six iron-working shops."""

from math import atan2, ceil, cos, pi, sin
from mathutils import Vector
from mathutils.geometry import convex_hull_2d

from mesh import material, mesh
from task280_iron_materials import guild_surface


INDUSTRIAL={"arsenal","bellows_foundry","blacksmith","guild_armory","siege_workshop","steam_foundry"}
PAVED={"arsenal","castle","guild_hall","guild_armory","harbor_fort","keep_tower","market","monastery",
       "stone_bastion","stone_gate","stone_wall","town_center_castle","treasury_vault","university","wonder"}


def yard_surface(role):
    """The entire registered plot remains natural paving; the slag is separate geometry."""
    return material("stone_ashlar" if role in PAVED else "earth_rammed")


def slice_contact(obj):
    """An actual low horizontal section, not the XY box of an overhanging building.

    The six selected skirts, furnace course and trestle feet are convex solids at
    this level. The low slice clears their bevel and intersects even a sloped post.
    """
    pts=[obj.matrix_world @ v.co for v in obj.data.vertices]
    z=min(p.z for p in pts)+.014
    points=set()
    for edge in obj.data.edges:
        a,b=(pts[i] for i in edge.vertices)
        if (a.z<=z<b.z) or (b.z<=z<a.z):
            p=a.lerp(b,(z-a.z)/(b.z-a.z))
            points.add((round(p.x,6),round(p.y,6)))
    values=[Vector(p) for p in sorted(points)]
    polygon=[values[i] for i in convex_hull_2d(values)]
    # Set the winding explicitly so the outside normal is always on the right.
    signed=sum(p.x*q.y-q.x*p.y for p,q in zip(polygon,polygon[1:]+polygon[:1]))
    return z, polygon if signed>0 else polygon[::-1]


def contacts(role,pieces):
    if role not in INDUSTRIAL:
        return []
    if role=="bellows_foundry":
        flue=(p for p in pieces if p.name.startswith("Battered furnace brickwork"))
        chosen=[min(flue,key=lambda p:min(v.co.z for v in p.data.vertices))]
    else:
        chosen=[p for p in pieces if p.name.startswith("Masonry sill of the framed hall")]
        if role=="siege_workshop":
            chosen += [p for p in pieces if p.name.startswith("Open lifting trestle")]
    if not chosen:
        raise ValueError(f"{role}: no load-bearing contact section for the working apron")
    return [(p,*slice_contact(p)) for p in sorted(chosen,key=lambda item:item.name)]


def coal_apron(name,polygon,floor,seed,surface):
    """Only the jagged strip at a real wall/foot is visible, never an entire dark tile.

    Each top boundary sample is at most .138 tile from a point on the convex
    contact polygon. The interpolated faces stay within that same offset.
    """
    strips=[]
    for i,(p,q) in enumerate(zip(polygon,polygon[1:]+polygon[:1])):
        tangent=(q-p).normalized()
        normal=Vector((tangent.y,-tangent.x))
        previous=p-polygon[i-1]
        a=atan2(-previous.x,previous.y)
        b=atan2(normal.y,normal.x)
        delta=(b-a+pi)%(2*pi)-pi
        for k in range(3):
            turn=a+delta*k/3
            strips.append((p,Vector((cos(turn),sin(turn)))))
        n=max(1,ceil((q-p).length/.084))
        strips.extend((p.lerp(q,k/n),normal) for k in range(n))
    vertices=[]
    count=len(strips)
    for j,(pt,normal) in enumerate(strips):
        wave=.5+.5*sin(seed+pt.x*11.3-pt.y*7.4)
        serration=.5+.5*sin(seed*3.7+j*2.27)
        radius=.040+.063*wave+.035*serration
        at=pt+normal*radius
        # Outer bevel terminates into the paving. A slightly rolled inner lip
        # is visible along the wall, not a decal sitting on the top of a plinth.
        toe=pt+normal*.008
        middle=pt+normal*radius*.73
        vertices.extend(((toe.x,toe.y,floor+.010),
                         (middle.x,middle.y,floor+.009+.005*wave),
                         (at.x,at.y,floor+.002)))
    faces=[]
    for j in range(count):
        n=(j+1)%count
        for k in (0,1):
            indices=(3*j+k,3*n+k,3*n+k+1,3*j+k+1)
            # Rounded outside corners share the same inner wall junction.
            if (Vector(vertices[indices[0]])-Vector(vertices[indices[1]])).length<.00001:
                indices=(indices[0],indices[2],indices[3])
            faces.append(indices)
    mesh(name,vertices,faces,surface)


def dress_ground(role,pieces,work,*,floor=.059):
    contacts_here=contacts(role,pieces)
    if not contacts_here:
        return
    slag=guild_surface("ground",work)
    for index,(obj,_,polygon) in enumerate(contacts_here):
        coal_apron("Localized coal apron at "+obj.name,polygon,floor,1.701+index*2.21,slag)
