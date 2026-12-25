"""Short-range sky visibility on the fitted Hearthford meshes, in glTF space.

Extra samples follow the shadow, not the tessellation of the timber kit. Nothing
is projected onto the terrain at runtime. No separate mesh, UV set or pass.
"""
import numpy as np

WALL = ('lime', 'plaster', 'honey', 'stone', 'sill', 'quarry', 'fossil', 'chalk')
WOOD = ('oak', 'cut', 'tar', 'oxblood')


def sky(tree, p, n):
    """Grazing rays reveal rebates. Steeper ones measure shelter under the eaves."""
    origin = p + n*.004
    blocked = np.zeros(len(p))
    total = np.zeros(len(p))
    for j in range(48):
        y = (j+.5)/24.-1.
        r = np.sqrt(1.-y*y)
        ray = np.array([r*np.cos(j*2.39996), y, r*np.sin(j*2.39996)])
        weight = np.clip((n @ ray-.025)*3.8, 0., 1.)*(1.+1.35*max(0., y))
        total += weight
        radius = .215+.226*max(0., y)
        for i in np.flatnonzero(weight):
            depth = tree.ray_cast(origin[i], ray, radius)[-1]
            if depth is not None:
                blocked[i] += weight[i]*(1.-depth/radius)**1.42
    return blocked / total


def triangulate(xy, outline):
    """Keep a concave boundary and all supplied points, with the original winding."""
    from mathutils import Vector, geometry
    boundary = list(range(outline))
    coords, _, faces, source, _, _ = geometry.delaunay_2d_cdt(
        list(map(Vector, xy)), [], [boundary], 2, 1e-6)
    if len(coords) != len(xy) or any(len(i) != 1 for i in source):
        raise ValueError('Overlapping points in contact patch')
    return np.asarray(source, dtype=int).ravel()[np.asarray(faces)]


def receivers(k, p, normals, tri, labels):
    # Both exporters store separate loops per face. Only re-tessellate intact
    # planar rectangles; never round over a quoin or span a culled triangle.
    sizes = np.array([len(face) for face in k.faces])
    first = sizes.cumsum()-sizes
    faces = np.repeat(np.arange(len(first)), sizes)
    # The new bank follows the authored loops and is triangulated separately.
    starts = tri[:,0]
    count = np.bincount(faces[starts[starts<len(faces)]], minlength=len(first))
    upright = (abs(normals[first,1])<.02) & np.isin(labels[first],WALL)
    deck = (normals[first,1]>.99) & np.isin(labels[first],WALL+WOOD)
    select = (count==2) & (sizes==4) & (upright | deck)
    for face in np.flatnonzero(select):
        i = first[face]
        a,b,c,d = p[i:i+4]
        u,v = b-a,d-a
        w,h = np.linalg.norm(u),np.linalg.norm(v)
        if min(w,h)<.155 or w*h<.095 or abs(u@v)>1e-6 or np.linalg.norm(c-b-v)>1e-6:
            continue
        if np.ptp(normals[i:i+4],axis=0).max()>1.e-6 or np.cross(u,v) @ normals[i] < .99*w*h:
            continue
        if deck[face] and (w*h<.21 or p[i,1]<.11):
            continue
        yield i, w, h


def exposed(tree, samples):
    # A panel buried behind a chimney or inside a closed shell needs no
    # extra vertices. Keep the old face, including every hidden corner.
    n = samples[0,3:6]
    up = np.array([0.,1.,0.])
    across = np.cross(n,up)
    if n[1]>.99:
        rays = [n+[s,0.,t] for s,t in [(1,0),(-1,0),(0,1),(0,-1)]]
    else:
        rays = [n+.54*up, n+1.1*up, .57*n+.65*up+across, .57*n+.65*up-across]
    return np.array([any(tree.ray_cast(q,d,.87)[0] is None for d in rays)
                     for q in samples[:,:3]+.004*n])


def refine(panels, data, tris, tree):
    """Only retain interior probes where interpolation misses a distinct shadow."""
    extra, indices = [], []
    start = len(data)
    replaced = []
    for i,w,h in panels:
        corners = data[i:i+4]
        # Do not split the outside edge: adjacent loops must still meet exactly.
        nu,nv = np.ceil(np.array([w,h])/.105).astype(int)
        u,v = np.meshgrid(np.linspace(.042/w,1.-.042/w,nu),
                          np.linspace(.042/h,1.-.042/h,nv))
        u,v = u.ravel(),v.ravel()
        weights = np.stack([(1-u)*(1-v),u*(1-v),u*v,(1-u)*v],axis=1)
        samples = weights @ corners
        take = exposed(tree, samples)
        if not take.any():
            continue
        # Keep the first hidden row beside an exposed one. At the edge of
        # a shutter the point in the rebate supplies the dark end of the
        # gradient, even where the frame covers the point itself.
        visible = take.reshape(nv,nu)
        border = visible.copy()
        border[1:] |= visible[:-1]
        border[:-1] |= visible[1:]
        border[:,1:] |= visible[:,:-1]
        border[:,:-1] |= visible[:,1:]
        take = border.ravel()
        samples = samples[take]
        # These are flat loops. Preserve exact normals and mask
        # bytes (255 * sum(weights) can round down when cast to uint8).
        samples[:,3:6] = corners[0,3:6]
        u,v = u[take],v[take]
        samples[:,-1] = sky(tree, samples[:,:3], samples[:,3:6])
        pts = np.vstack((corners,samples))
        xy = np.vstack(([[0,0],[w,0],[w,h],[0,h]],np.column_stack((u*w,v*h))))
        chosen = [0,1,2,3]
        # Fit the visibility field by adding the largest residual in each
        # triangle, then re-triangulating. A clear wall needs no new geometry.
        while True:
            mesh = triangulate(xy[chosen],4)
            add = []
            for a,b,c in np.array(chosen)[mesh]:
                local = (xy-xy[a]) @ np.linalg.inv(xy[[b,c]]-xy[a])
                inside = (local.min(1)>=-1.e-7) & (local.sum(1)<=1.0000001)
                estimate = pts[a,-1] + local @ (pts[[b,c],-1]-pts[a,-1])
                error = abs(estimate-pts[:,-1])*inside
                j = np.argmax(error)
                if error[j] > .117:
                    add.append(int(j))
            if not add:
                break
            chosen.extend(sorted(set(add)))
        if len(chosen)>4:
            extra.append(pts[chosen[4:]])
            replaced.append(i)
            remap = np.r_[i:i+4,start:start+len(chosen)-4]
            indices.append(remap[mesh])
            start += len(chosen)-4
    if not extra:
        return data, tris
    keep = np.ones(len(data), dtype=bool)
    keep[np.array(replaced)[:,None]+np.arange(4)] = False
    return np.vstack([data,*extra]), np.vstack([tris[keep[tris[:,0]]],*indices])


def shade(k, labels, tri, buffers):
    """The first three buffers are position, normal and albedo, all per loop."""
    from mathutils.bvhtree import BVHTree
    p,n = buffers[:2]
    visible = np.isin(labels, WALL+WOOD+('apron','verge'))
    opaque = ~np.isin(labels, ('team','leaf','sage','blossom','herb','turf'))
    tree = BVHTree.FromPolygons(p.tolist(),tri[opaque[tri[:,0]]].tolist(),all_triangles=True)
    use = np.flatnonzero(visible & (n[:,1]>-.97))
    field = np.zeros(len(p))
    field[use] = sky(tree, p[use], n[use])
    ground = np.isin(labels, ('apron','verge'))
    wall = np.isin(labels,WALL)
    # Copy the flat-frame and UV attributes exactly, including the colour mask.
    data = np.column_stack((*buffers,visible,ground,wall,field))
    data, tri = refine(receivers(k,p,n,tri,labels), data, tri, tree)
    use = data[:,-4]>.5
    at = data[use]
    xyz = at[:,:3]
    x,h,z = xyz.T
    flat = at[:,-3]>.5
    masonry = at[:,-2]>.5
    # Ease the old broad corner darkening out of the open areas. Occlusion
    # now fades locally instead of stretching across the entire facade.
    occlusion = np.clip((at[:,-1]-.014)*1.82,0.,.93)
    amount = np.where(flat,.78,np.where(masonry,.85,.61))
    contact = (occlusion*amount)[:,None]
    tone = 1. + np.where(flat,.02,np.where(masonry,.085,.052))[:,None]
    tint = tone*(1.-contact*[.97,1.,.94])
    # Splash follows ground height, not the lower margin of every upper window.
    ripple = .5+.26*np.sin(9.1*x+12.8*z)+.24*np.cos(17.7*x-7.1*z)
    damp = np.exp(-np.maximum(0.,h-.032-.052*ripple)*9.1)*(.43+.57*ripple)
    tint *= 1.-(damp*~flat)[:,None]*[.39,.27,.46]
    data[use,6:9] = np.clip(at[:,6:9]*tint,.047,1.)
    cuts = np.cumsum([b.shape[1] for b in buffers])
    if buffers[-1].dtype.kind == 'u':
        data[:,cuts[-2]:cuts[-1]] = np.rint(data[:,cuts[-2]:cuts[-1]])
    return tuple(chunk.astype(b.dtype, copy=False) for chunk,b in
                 zip(np.split(data,cuts,axis=1),buffers)), tri
