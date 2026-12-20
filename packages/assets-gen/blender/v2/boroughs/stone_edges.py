"""Hand-dressed edges on large masonry solids; no cost for a field of tiny bricks.

Operate on final Kit coordinates, after any wings have rotated. Do not change
a shared seam, a perforated arch, the clearance of an opening, or the pivot
of a moving submesh. The full, unbroken wall profile remains below the arris.
"""
from math import dist
from book import Kit
from wheel_thrown import choose, turn
from surfaces import FIELDSTONE, MASONRY


def mix(p, q, t):
    return tuple(a+(b-a)*t for a, b in zip(p, q))


def arris(k, bottom, top, mat, bevel, upright):
    # A worn cap rolls back from the full footprint. A tall pier additionally
    # loses its razor-sharp vertical corners to the chisel.
    depth = dist(bottom[0], top[0])
    shoulder = [mix(a, b, 1.-bevel/depth) for a, b in zip(bottom, top)]
    ring = []
    for i, p in enumerate(top):
        left, right = top[i-1], top[(i+1) % 4]
        a = mix(p, left, bevel/dist(left, p))
        b = mix(p, right, bevel/dist(right, p))
        ring.append(tuple(u+v-w for u, v, w in zip(a, b, p)))

    def chamfer(face, n):
        if not upright:
            return face
        return [mix(p, face[j % 4], n*bevel/dist(p, face[j % 4]))
                for i, p in enumerate(face) for j in (i-1, i+1)]

    foot = chamfer(bottom, 1.65)
    wall = chamfer(shoulder, 1.65)
    cap = chamfer(ring, .85)
    k.panel(foot[::-1], mat)
    k.join(foot, wall, mat)
    k.join(wall, cap, mat)
    k.panel(cap, mat)


def weather_edges(kit, allowance):
    """Promote broad coping, lintel and pier edges in descending visual priority."""
    if allowance < 8:
        return kit
    pottery, allowance = choose(kit, allowance)
    scores = []
    for i in kit.stones:
        mat = kit.mats[i]
        if mat not in MASONRY | FIELDSTONE:
            continue
        low = [kit.verts[n] for n in reversed(kit.faces[i])]
        high = [kit.verts[n] for n in kit.faces[i+1]]
        x, y, z = dist(low[0], low[1]), dist(low[0], low[3]), dist(low[0], high[0])
        # Skip skewed solids, inverted components and structures below grade.
        if min(x, y) < .108 or z < .075 or max(x, y, z) < .31 or min(p[2] for p in high) < .13:
            continue
        if any(abs(b[2]-a[2]-z) > 1.e-6 or abs(b[2]-high[0][2]) > 1.e-6 for a, b in zip(low, high)):
            continue
        if abs(dist(low[0], low[2])**2-x*x-y*y) > 1.e-6:
            continue
        radius = min(.030, min(x, y)*.115, z*.163)
        upright = z > .18 and z > .43*min(x, y)
        # Favour long projected top edges; reserve deep chamfers for pillars.
        score = radius*(x+y+min(z, .45)*.75)
        scores.append((score, i, low, high, mat, radius, upright))
    selected = {}
    for _, i, *details in sorted(scores, reverse=True):
        cost = 32 if details[-1] else 8
        if allowance >= cost:
            selected[i] = details
            allowance -= cost
    if not selected and not pottery:
        return kit
    out = Kit()
    i = 0
    while i < len(kit.faces):
        if i in pottery:
            i, frame, n, mat = pottery[i]
            turn(out, frame, n, mat)
        elif i in selected:
            arris(out, *selected[i])
            i += 6
        else:
            out.panel([kit.verts[n] for n in kit.faces[i]], kit.mats[i])
            i += 1
    return out
