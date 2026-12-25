"""A walkable-looking verge, inside the old closed lot. No gameplay changes."""
import numpy as np
from aegis_keel_dyes import INDEX
from boroughs.guild_shelter import shade, triangulate


def paving(size):
    """One shared cell of worn setts, gritty soil and grass in the joints."""
    from boroughs.surfaces import channels, sample, hash2, noise, sat
    j,i = np.mgrid[:size,:size]
    x,z = (i+.5)/size-.5,(j+.5)/size-.5
    grit = hash2(i,j)
    drift = noise(x*12,z*13)
    soil = noise(x*38,z*35)+.31*grit
    row = z*13.+.21*drift+.069*soil
    run = x*9.+.46*np.floor(row)+.31*hash2(np.floor(row),7)+.15*drift+.043*soil
    stone = hash2(np.floor(row),np.floor(run))
    gap = sat(1.58-9.9*np.minimum(abs((row+.5)%1.-.5),abs((run+.5)%1.-.5)))
    verge = np.maximum(abs(x),abs(z))
    earth = sat((verge-.326)*8.8+1.12*drift+.41*soil)
    moss = sat((noise(29*x,28*z)+.64*drift+.42*gap+.48*earth-.51)*3.)
    dye,detail,orm = sample('terrain_dirt_road',size)
    rock = [148.,134.,111.]*(1.+.27*stone-.28*gap)[...,None]
    road = rock + ([139.,110.,79.]-rock)*earth[...,None]
    colour = road*(1.+.17*soil+.12*drift)[...,None]+.51*dye
    colour += moss[...,None]*[-42.,-12.,-40.]
    height = (.29*stone-.59*gap)*(1.-earth)+.22*soil+.15*moss
    dv,du = np.gradient(height)
    slopes = .58*detail-.85*np.dstack((du,dv))
    ao = 248.-.31*(255.-orm[:,:,0])-28.*gap*(1.-earth)
    return channels(colour, slopes, ao, 209.+22.*earth+17.*soil, 0.)


def bank(plan, seed):
    """Cut the slab back from its exact extrema, then slope down to grade."""
    rng = np.random.default_rng(seed)
    centre = .5*(plan.min(0)+plan.max(0))
    apron, lip = [], []
    for a,b in zip(np.roll(plan,1,axis=0),plan):
        spans = int(np.ceil(np.linalg.norm(b-a)/.21))
        for j in range(spans):
            point = a+(b-a)*j/spans
            radial = point-centre
            radial /= np.linalg.norm(radial)
            # Retain an extremum on each long side, soften the four corners.
            cut = 0. if j==spans//2 else rng.uniform(.008,.073)
            if not j and len(plan)==4:
                cut += .071
            outer = point-radial*cut
            apron.append(outer)
            lip.append(outer-radial*rng.uniform(.071,.148))
    return np.array(apron),np.array(lip)


def footprints(v, faces, height):
    """Follow actual post and masonry edges through the level of the paving."""
    points = []
    cut = height+.013
    p = v[:,:3]
    # Ignore pennants and leaf cards.
    for face in faces:
        if v[face[0],14] or abs(v[face[0],4])>.33:
            continue
        corners = p[list(face)]
        if corners[:,1].min()>cut or corners[:,1].max()<cut:
            continue
        a = np.roll(corners,1,axis=0)
        hit = (corners[:,1]>cut) != (a[:,1]>cut)
        b = corners[hit]
        a = a[hit]
        edge = (a+(b-a)*((cut-a[:,1])/(b[:,1]-a[:,1]))[:,None])[:,[0,2]]
        if len(edge)==2:
            # Bias to the visible side of the joint, outside the stone.
            start,end = edge+.012*v[face[0],[3,5]]
            steps = int(np.ceil(np.linalg.norm(start-end)/.155))
            points.extend(np.linspace(start,end,steps+1))
    return np.asarray(points).reshape(-1,2)


def skirt(plan, low, top, seed, contacts):
    edge,rim = bank(plan,seed)
    n = len(edge)
    width = np.ptp(plan,axis=0)
    centre = (plan.min(0)+plan.max(0))*.5
    # Keep extra samples near the actual wall line. The hidden centre does
    # not need the paving density that the shopfront and its posts do.
    x0,z0 = rim.T
    x1,z1 = np.roll(rim,1,axis=0).T
    def inside(q):
        crossing = (z0>q[1]) != (z1>q[1])
        dx = np.divide((q[1]-z0)*(x1-x0),z1-z0,out=np.zeros(n),where=crossing)
        return np.count_nonzero(crossing & (x0+dx>q[0]))%2

    interior = []
    for x in np.arange(.16-width[0]/2,width[0]/2,.158):
        for z in np.arange(.16-width[1]/2,width[1]/2,.158):
            q = centre+[x,z]
            if np.max(abs(q-centre)/width)<.24:
                continue
            if inside(q):
                interior.append(q)
    # Insert joint samples where the coarse yard would miss a narrow post.
    for q in contacts:
        if not inside(q):
            continue
        if np.min(np.linalg.norm(np.vstack((rim,interior))-q,axis=1))>.056:
            interior.append(q)
    uv = np.vstack((rim,interior))
    # The glTF ground plane is X,Z. Triangles facing up wind clockwise.
    faces = triangulate(uv,n)[:,::-1]
    j = np.arange(n)
    last = (j-1)%n
    wall = np.vstack((np.stack((last+n,j+n,j),1),np.stack((last+n,j,last),1)))
    flat = np.vstack((rim,edge,interior))
    faces[faces>=n] += n
    points = np.zeros((len(flat),18))
    points[:,[0,2]] = flat
    points[:,1] = top
    points[n:2*n,1] = low
    points[:,4] = 1.
    outward = edge-rim
    slope = (top-low)*outward/(outward*outward).sum(1,keepdims=True)
    points[n:2*n,[3,5]] = slope
    points[:,3:6] /= np.linalg.norm(points[:,3:6],axis=1,keepdims=True)
    normal = points[:,3:6]
    axis = [1.,0.,0.]-normal*normal[:,0,None]
    points[:,10:13] = axis/np.linalg.norm(axis,axis=1,keepdims=True)
    points[:,13] = -1.
    tile = INDEX['verge']
    origin = np.array([tile%6,tile//6])+.5
    points[:,6:8] = (origin+(flat-centre)*.89/width)/6.
    points[:,8:10] = points[:,6:8]
    colour = np.ones((len(flat),4))
    colour[:,:3] = [.78,.76,.69]
    colour[:n,:3] = [.60,.57,.51]
    colour[n:2*n,:3] = [.31,.32,.27]
    if len(contacts):
        from mathutils.kdtree import KDTree
        tree = KDTree(len(contacts))
        for i,(x,z) in enumerate(contacts):
            tree.insert((x,0.,z),i)
        tree.balance()
        d = np.array([tree.find((x,0.,z))[2] for x,z in flat])
        colour[:,:3] *= 1.-.56*np.exp(-(d[:,None]/.067)**2)
    return points, np.vstack((faces,wall)), colour


def finish(k,v,f,colours):
    labels = np.repeat(k.mats,[len(face) for face in k.faces])
    # A single low extrusion covers the closed lot. Its author profile
    # may be a square or the chamfered plan of the guild halls.
    for i,face in enumerate(k.faces):
        if k.mats[i] not in ('stone','sill') or v[face[0],4]>-.99:
            continue
        a = face[0]
        n = len(face)
        plan = v[a+n:a+2*n][:,[0,2]]
        if np.min(np.ptp(plan,axis=0))<1.86 or v[a+n,1]>.125:
            continue
        contacts = footprints(v,k.faces,v[a+n,1])
        pad,ground,dye = skirt(plan,v[a,1],v[a+n,1],sum(map(ord,k.trade)),contacts)
        keep = (f[:,0]<a) | (f[:,0]>=a+6*n)
        f = np.vstack((f[keep],ground+len(v)))
        v = np.vstack((v,pad))
        labels = np.concatenate((labels,np.repeat('verge',len(pad))))
        colours = np.vstack((colours,dye))
        break
    else:
        raise ValueError('Missing lot profile: '+k.trade)
    (p,n,c,rest),f = shade(k,labels,f,(v[:,:3],v[:,3:6],colours,v[:,6:]))
    return np.column_stack((p,n,rest)),f,c
