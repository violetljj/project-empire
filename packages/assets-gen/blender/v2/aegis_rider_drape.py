"""Time-addressable cloth transport in the mounted VAT baker, in glTF metres."""
import numpy as np
from glb_source import BlenderSource
from artisan_people import ramp


class RiderSource(BlenderSource):
    def __init__(self,*args,panels,mantle,durations):
        super().__init__(*args)
        self.panels=panels
        self.mantle,self.lining,self.motif,self.pinned=mantle
        self.durations=durations

    def select_clip(self,name):
        super().select_clip(name)
        self.clip=name

    def sample(self,seconds):
        p,n=super().sample(seconds)
        self.drape(p,n,seconds)
        front=self.mantle[[0,*range(1,len(self.mantle),2)],::3]
        p[self.lining]=p[front]-.002*n[front]
        n[self.lining]=-n[front]
        p[self.motif]=p[self.pinned]+.0018*n[self.pinned]
        n[self.motif]=n[self.pinned]
        return p,n

    def drape(self,p,n,seconds):
        period=self.durations[self.clip]
        t=seconds%period
        moving=self.clip in ("idle","walk","run")
        old=super().sample((t-.065)%period)[0] if moving else p
        # Seam to the unmodified recovery pose and keep idle pinned at rest.
        ease=ramp(min(t,period-t),0.,.21) if self.clip=="idle" else float(moving)
        stride=0. if self.clip=="idle" else (1. if self.clip=="walk" else 1.35)
        for part in (*self.panels,self.mantle):
            sheet=p[part]
            before=old[part]
            back=part is self.mantle
            rows=len(part)//2
            along=((np.arange(2*rows)+1)//2)[:,None,None]/rows
            tip=(along**1.75 if back else ramp(along,.54,1.)**1.6)
            # Sample a previous pin and lag in local tangent space. Gravity
            # relaxes the tilted lower edge while leaving the yoke in place.
            drift=before-sheet
            root=drift[0].mean(0)
            lag=np.clip(.32*drift-.16*root,-.013,.013)
            fall=(sheet[0]-sheet)
            fall[:,:,1]=0.
            if back:
                lag+=.055*fall
                lag[:,:,2]-=.009*stride
                lag[:,:,1]+=.004*stride-.005
                lag[:,:,0]*=1.25
            else:
                # Prevent the transverse tug from burying cloth in the flanks.
                lag[:,:,0]=np.clip(lag[:,:,0],-.004,.004)
                lag[:,:,2]-=.008*stride
                lag[:,:,1]+=.003*stride-.004
            sheet+=lag*tip*ease
            p[part]=sheet
            # UV edges are duplicated. A shared finite difference across
            # those rows prevents a bright normal seam from opening.
            surface=sheet[[0,*range(1,rows*2,2)]]
            across=np.gradient(surface,axis=1)
            down=np.gradient(surface,axis=0)
            new=np.cross(across,down)
            new/=np.maximum(np.linalg.norm(new,axis=-1,keepdims=True),1.e-9)
            old_n=n[part]
            fresh=new[(np.arange(2*rows)+1)//2]
            flip=np.sum(fresh*old_n,axis=-1,keepdims=True)<0.
            weight=.71 if back else .53
            merged=old_n*(1.-weight)+weight*np.where(flip,-fresh,fresh)
            n[part]=merged/np.linalg.norm(merged,axis=-1,keepdims=True)
