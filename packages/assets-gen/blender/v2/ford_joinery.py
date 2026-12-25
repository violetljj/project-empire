"""Physical contacts and board-space grain on the shared ward pages."""
import numpy as np
from aegis_keel_dyes import INDEX

WOOD = {'oak', 'cut', 'tar', 'oxblood'}


def plinth(k, center, size, material):
    """Dress the exposed arris, not the whole vertical edge like a game token."""
    x, y, z = center
    w, d, h = size
    cut = min(.028, min(w, d)*.108, h*.21)

    def rim(level, inset):
        return [(x+i*(w*.5-inset), y+j*(d*.5-inset), z+level)
                for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))]

    base = rim(-h*.5, 0.)
    shoulder = rim(h*.5-cut, 0.)
    top = rim(h*.5, cut)
    # The uncut core ends at the shoulder. Preserve its occlusion volume
    # for the final buried-triangle pass without culling the bevel.
    start = len(k.verts)
    k.solids.append([start+i for i in (3, 2, 0, 10)])
    k.panel(base[::-1], material)
    k.panel(top, material)
    for low, high in ((base, shoulder), (shoulder, top)):
        for i in range(4):
            k.panel([low[i-1], low[i], high[i], high[i-1]], material)


def grain(k, v, rgb):
    """Keep a single fibre axis on both faces of a bent, tapered or fitted board.

    Work after lot fitting. Boxes are extruded vertically even when laid flat,
    so the two caps of an extrusion aren't necessarily the sawn ends.
    """
    for first, count in k.boards:
        base, cap = k.faces[first:first+2]
        points = v[list(base)[::-1], :3]
        span = v[cap[0], :3]-points[0]
        axes = [points[1]-points[0], points[-1]-points[0], span]
        lengths = np.linalg.norm(axes, axis=1)
        axis = int(np.argmax(lengths)) if count == 6 else 2
        length = lengths[axis]
        if length < .145:
            continue
        fibre = axes[axis]/length
        pivot = points.mean(0)+span*.5
        # Pick one slice of the plank for the entire beam, not one per face.
        shift = .51+.27*np.sin(3.6*pivot[0]+6.17*pivot[2]+11.*pivot[1])
        seed = .12*np.sin(first*.314)
        key = k.mats[first]
        for face in k.faces[first:first+count]:
            ix = list(face)
            n = v[ix[0], 3:6]
            xyz = v[ix, :3]-pivot
            end = abs(n @ fibre) > .88
            if end:
                # Place the centre of growth slightly outside the cut on
                # thinner boards, not a bullseye in every exposed tenon.
                u = v[ix[0], 10:13]
                index = INDEX['heartwood']
                rgb[ix] *= {'oak':(.79,.72,.66), 'tar':(.35,.31,.29),
                            'cut':(1.,.95,.89), 'oxblood':(.69,.33,.28)}[key]
            else:
                u = fibre-n*(n @ fibre)
                u /= np.linalg.norm(u)
                index = INDEX[key]
            local = np.column_stack((xyz @ u, xyz @ np.cross(u, n)))
            extent = np.max(abs(local), axis=0)
            scale = np.minimum((1.56 if end else [.77, 1.19]), .435/np.maximum(.001, extent))
            uv = local*scale
            room = .45-np.max(abs(uv), axis=0)
            uv += np.clip([seed, shift-.5], -room, room)
            v[ix, 6:8] = (uv + [index%6+.5, index//6+.5])/6.
            v[ix, 10:13] = u
            # End grain absorbs more finish; undercuts stay warm in shadow.
            run = np.abs(xyz @ fibre)/length
            rgb[ix] *= 1.-np.clip((run-.22)*.39, 0., .14)[:,None]*[.78, .95, 1.]


def courses(k, v, ids):
    """Set upright stone panels from the same bed height at every return."""
    for face in k.faces:
        i = face[0]
        if ids[i] != INDEX['stone'] or abs(v[i, 4]) > .32 or v[i, 14]:
            continue
        ix = list(face)
        y = v[ix, 1]
        # One gauge for a whole storey. Keep the band inside the UV gutter.
        scale = min(.477, .79/max(.001, np.ptp(y)))
        step = 11.9/144.
        origin = round((.50+scale*(y.min()+y.max())*.5)/step)*step
        v[ix, 7] = (INDEX['stone']//6 + origin-y*scale)/6.
