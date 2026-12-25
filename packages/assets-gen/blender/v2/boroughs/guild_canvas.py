"""St. Erle's two market halls and the chapter: shared physical cloth and roof scale."""
import numpy as np


def canvas(k, x, w, back, front, top, low, stripes):
    """Run paired canvas panels over a taut front spar. +Z is up."""
    def point(i,t):
        u=i/stripes-.5
        return (x+w*u,back+(front-back)*t,
                top+(low-top)*t-.23*t*(1-t)-.044*t*(1-4*u*u))
    for i in range(stripes):
        dye='madder' if i%2==0 else 'linen'
        for a,b in ((0.,.53),(.53,1.)):
            k.sheet([point(i,a),point(i,b),point(i+1,b),point(i+1,a)],dye)
        a,b=point(i,1.),point(i+1,1.)
        hem=[(u,v-.014,h-.064) for u,v,h in (a,b)]
        mid=(point(i+.5,1.)[0],front-.015,(a[2]+b[2])*.5-.117)
        k.sheet([a,hem[0],mid,hem[1],b],dye)


def solid_cores(k):
    """Record only closed, axis-aligned boxes before stone edge dressing."""
    from surfaces import MASONRY, FIELDSTONE
    cores=[]
    for i in k.stones:
        if k.mats[i]=='team':
            continue
        p=np.asarray([k.verts[j] for f in k.faces[i:i+2] for j in f])
        low,high=p.min(0),p.max(0)
        if not np.all((p==low)|(p==high)):
            continue
        # The deepest chamfer stops at 1.65 * .030, including the cap.
        trim = .051 if k.mats[i] in MASONRY|FIELDSTONE else .00001
        if np.all(high-low>2*trim):
            cores.append((low+trim,high-trim))
    return cores


def finish(k, centres, dims, buffers, blocks):
    """Project one field across each pitch, including the market's curved rafters."""
    from guild_glaze import register
    pos,norm,tangent,uv,colour,_,_=buffers
    labels=np.repeat(k.mats,[len(f) for f in k.faces])
    x,h,z=pos.T
    # Deep russet cloth, not full-strength heraldic red. Preserve the
    # independent team mask, stone quoins and the ringing brass.
    for material,dye in [('madder',(.79,.92,.95)),('linen',(1.,.96,.91)),
                         ('oak',(.86,.74,.73)),('cut',(.98,.91,.84)),
                         ('plaster',(1.,.96,.88))]:
        colour[labels==material,:3]*=dye
    # Ease the cut ends of structural timbers into the AO of the socket.
    join=np.isin(labels,['oak','cut','quarry','sill','stone','plaster'])
    dark=np.clip((.83-colour[join,0])*1.65,0,1)
    colour[join,:3]*=1.-dark[:,None]*[.24,.22,.17]
    for key,shade in [('umber_tile',(.98,.96,.91)),('slate',(.83,.94,1.01)),
                      ('moss_tile',(.80,.92,.95))]:
        if key not in centres:
            continue
        for axis in (0,2):
            for sign in (-1,1):
                pitch=((labels==key)&(norm[:,1]>.15)&
                       (norm[:,axis]*sign>np.abs(norm[:,2-axis])))
                if not pitch.any():
                    continue
                along=-z if axis==0 else x
                run=x if axis==0 else z
                sheet=np.column_stack((along*sign,(run*sign-h)*.7071))[pitch]
                extent=np.ptp(sheet,axis=0)
                scale=np.minimum(.89/np.maximum(.001,extent),[.43,.38])
                offset=(sheet-sheet.min(0)-.5*extent)*scale
                uv[pitch]=(centres[key]+offset)/dims
                # The U axis is the intersection of the current slope
                # with a line of constant projected V, even on a bent roof.
                down=np.array([sign,-1,0] if axis==0 else [0,-1,sign])
                axis_u=np.cross(norm[pitch],down)
                tangent[pitch,:3]=axis_u/np.linalg.norm(axis_u,axis=1,keepdims=True)
                tangent[pitch,3]=-1
                colour[pitch,:3]*=shade*(1.-offset[:,1,None]*[.51,.42,.34])
    register(labels,uv,centres,dims,blocks)
    np.clip(colour,0.,1.,out=colour)
    # Strip only triangles with all three corners strictly inside one
    # opaque core. Keep both sides of cloth, ground and every team mask.
    xyz=np.asarray(k.verts)
    tri=buffers[-1]
    buried=np.zeros(len(tri),dtype=bool)
    for low,high in k.guild_cores:
        inside=np.all((xyz>low)&(xyz<high),axis=1)
        buried |= inside[tri].all(1)
    keep=~buried | (buffers[5][tri[:,0],0]!=0) | (pos[tri,1].min(1)<.0001)
    from guild_shelter import shade
    (pos,norm,colour,tangent,uv,mask),tri = shade(
        k,labels,tri[keep],(pos,norm,colour,tangent,uv,buffers[5]))
    used,indices=np.unique(tri.ravel(),return_inverse=True)
    return (pos[used],norm[used],tangent[used],uv[used],colour[used],
            mask[used],indices.reshape(-1,3))
