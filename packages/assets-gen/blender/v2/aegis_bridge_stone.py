"""Single 1k page of river-worn masonry, hand-laid paving and sill blocks."""
import struct
import zlib
import numpy as np


def png(path,a):
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    step={"Albedo":4,"Normal":8,"ORM":8}[path.stem]
    values=np.clip(np.rint(a/step)*step,0,255).astype('u1')
    # PNG Sub filter; compress little variations in the stone values.
    values[:,1:]=values[:,1:]-values[:,:-1]
    raw=b"".join(b"\1"+row.tobytes() for row in values)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b'IHDR',struct.pack(">IIBBBBB",1024,1024,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))


def beds(rng, x, y, length, depth):
    """Saw lengths vary inside a course. Return signed-local quarry coordinates
    and distances in texels so mortar width does not scale with block size."""
    rows=np.r_[-depth*.65,np.cumsum(rng.uniform(.76,1.27,25)*depth)-depth*.65]
    ends=rng.uniform(-length*.86,-length*.14,(len(rows),1))
    lengths=rng.uniform(.58,1.47,(len(rows),54))*length
    edges=np.hstack((ends,ends+np.cumsum(lengths,axis=1)))
    row=np.searchsorted(rows,y)-1
    col=np.empty_like(row)
    for n in np.unique(row):
        mask=row==n
        col[mask]=np.searchsorted(edges[n],x[mask])-1
    return row,col,x-edges[row,col],edges[row,col+1]-x,y-rows[row],rows[row+1]-y


def bake(folder):
    rng=np.random.default_rng(169)
    rgb=np.zeros((1024,1024,3),np.float32)
    relief=np.zeros((1024,1024),np.float32)
    occlusion=np.zeros_like(relief)
    rough=np.zeros_like(relief)
    def tile(start,end,kind):
        y,x=np.mgrid[0:end-start,0:1024].astype('f')
        def noise(s):
            m=rng.normal(size=(2+int(y.max()/s),2+int(x.max()/s))).astype('f')
            u,i=np.modf(x/s)
            v,j=np.modf(y/s)
            i=i.astype(int)
            j=j.astype(int)
            return ((1.-v)*((1.-u)*m[j,i]+u*m[j,i+1])+v*((1.-u)*m[j+1,i]+u*m[j+1,i+1]))
        def sat(a):
            return np.clip(a,0.,1.)
        grain=noise(1.)
        flake=noise(2.3)+.46*grain
        vein=noise(9.)+.47*noise(4.)+.31*flake
        large=noise(54.)+.54*noise(24.)+.37*vein
        road=kind=="road"
        face=kind=="wall"
        # The course lines wander locally, not just at the silhouette.
        a=x+1.9*noise(42.)+.63*vein+.29*grain
        b=y+1.31*noise(41.)+.49*vein+.26*grain
        if road:
            # Long flags from the quarry's bedding planes. Two rubbed
            # wheel tracks run across the seams, not along the stone edges.
            shoulder=np.abs(y-164.)
            b+=1.8*np.sin(.009*x+.02*y)+.7*np.cos(.048*x)
            track=np.exp(-((shoulder-57.-4.*np.sin(.016*x)+1.3*large)/14.)**2)
            dirt=sat((shoulder-112.)/36.+.33*large)
            moss=sat((shoulder-124.)/23.+.40*large+.13*flake)
            wet=np.zeros_like(x)
            hue=[138.,128.,114.]
            sx,sy=57.,27.
        elif face:
            track=0.
            dirt=sat((y-145.)/71.+.26*large)
            moss=sat((y-84.)/65.+.48*large+.1*flake)
            wet=sat((y-93.+noise(25.)*10.)/19.)
            hue=[144.,134.,121.]
            sx,sy=49.,21.
        else:
            track=0.
            dirt=0.
            moss=0.
            wet=0.
            hue=[145.,135.,119.]
        if road or face:
            row,col,left,right,up,down=beds(rng,a,b,sx,sy)
        else:
            # Each coping face already has geometric edges and its own UV cell.
            row,col=(y//80).astype(int),(x//128).astype(int)
            left,up=x%128,y%80
            right,down=128.-left,80.-up
        var=rng.normal(size=(40,60,4)).astype('f')[row,col]
        dx,dy=np.minimum(left,right),np.minimum(up,down)
        # Keep most edges hard. A fracture takes a bite out of a few corners,
        # not the same inflated radius out of all four.
        chip=sat(1.15*vein+.48*flake+.36*var[:,:,3]-.85)
        dist=np.minimum(np.minimum(dx,dy)-2.2*chip,.74*(dx+dy-1.6-5.3*chip))
        gap=sat((dist-.48-.24*var[:,:,2]+.16*grain)/1.04)
        edge=sat((dist-.34)/1.78)
        # Broken bedding, calcite, pinholes and lichen are anchored to the stone.
        strata=up+left*var[:,:,3]*.11+1.2*vein+1.6*large
        seam=sat(1.2-np.abs(strata-7.-var[:,:,2]*5.))*sat(.66+vein)
        pits=sat(-1.3*flake-.38*vein-1.33)
        moss=sat(moss+(1.-gap)*sat(large-.32)*.78+.29*chip*sat(large))*(1.-track)
        stain=.064*large+.067*vein+.031*grain+.036*flake-.19*pits-.17*chip+.18*seam
        value=1.+stain+.086*var[:,:,0]+.055*track
        color=np.array(hue)*value[:,:,None]+var[:,:,1:2]*[-6.,-1.,7.]
        dust=sat(.33+.22*large+.25*flake+.31*track)
        bed=np.array([75.,68.,56.])+dust[:,:,None]*[43.,38.,34.]
        color=color*gap[:,:,None]+bed*(1.-gap[:,:,None])
        color*=np.asarray(1.-.17*dirt-.30*wet)[...,None]
        color+=np.asarray(moss)[...,None]*[-29.,-10.,-33.]
        if road:
            color+=track[:,:,None]*[6.,4.,1.]
            color*=1.-.27*sat((shoulder-123.)/18.)[:,:,None]
        rgb[start:end]=color
        relief[start:end]=(.63*edge+.19*vein+.08*flake+.07*grain+.10*var[:,:,0]
                           -.33*chip-.19*pits+.11*seam)*(1.-.32*track)
        occlusion[start:end]=194.+45.*edge+8.*large-14.*dirt-17.*pits
        rough[start:end]=237.-33.*wet-15.*track+7.*grain+7.*moss
    tile(0,328,"road")
    tile(328,544,"wall")
    tile(544,1024,"block")
    dy,dx=np.gradient(relief)
    n=np.stack((-dx,dy,np.ones_like(dx)),axis=-1)
    n/=np.linalg.norm(n,axis=-1,keepdims=True)
    png(folder/"Albedo.png",rgb)
    png(folder/"Normal.png",127.5*(1.+n))
    png(folder/"ORM.png",np.stack((occlusion,rough,np.zeros_like(dx)),axis=-1))
