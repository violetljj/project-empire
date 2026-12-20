"""Offline secondary motion for the fitted shirt. No per-actor cloth solver."""
import numpy as np
from glb_source import BlenderSource
from artisan_people import ramp, bell
from aegis_folk_cloth import normal


def panels(uv):
    u,v = (uv*[800,1728]).T
    front = np.flatnonzero((u>=172)&(u<=311)&(v>=810)&(v<=948))
    sleeves = np.flatnonzero((u>=18)&(u<=148)&(v>=1271)&(v<=1390))
    strap = np.flatnonzero((u>=597)&(u<=607)&(v>=1464)&(v<=1611))
    # Lacing uses a single swatch within the sleeve tile, not a panel.
    sleeves = sleeves[abs(v[sleeves]-1343)>.5]
    return front.reshape(17,23),sleeves.reshape(2,10,13),strap.reshape(2,12,3)


def harness(body):
    # Twelve stitches over the shoulder and down both sides. Store the
    # triangle and barycentric coordinates, not fixed world-space points.
    col=np.array([-90,-62,-42,-30,-18,-5,8,20,31,41,58,67])
    width=np.array([0,4.5,5,4,4,4,4,4,4,5,6,7])
    edge=np.array([-1,0,1])
    a=col[:,None]+width[:,None]*edge
    j=np.array([3,3.36,4,5,6,7,8,9,10,10.84,11.94,13])[:,None]
    j=j+np.array([-.41,-.33,-.24,-.17,-.18,-.2,-.25,-.3,-.4,-.37,-.25,-.24])[:,None]*edge
    i=np.stack((11+11*a/180,(-11*a/180)%22))
    return locate(body,i,j)


def placket(body):
    # Neck slit, two crossed ties and the under-facing. Walk from the
    # rolled collar down the front in the same order as the cut pieces.
    patches=[]
    for sign in (1,-1):
        for row,angle,w in [(1.4,34,6),(2.2,23,5.5),(3.4,12,4.7),
                            (4.8,7,3),(5.9,4,2.8),(6.86,1,2)]:
            patches.append((row,sign*angle,w,2.1))
        for row in (4.87,5.65):
            patches.extend([(row,sign*7,1.55,4.3),(row+.65,-sign*5,1.55,4.3)])
    for row,width in [(4.06,8),(4.96,7.6),(5.98,5),(6.85,.8)]:
        patches.append((row,0,width,1.4))
    j,a,width,depth=np.array(patches).T[:,:,None]
    i=11+(a+width*[-1,0,1])*11/180
    return locate(body,i,j),depth[:,:,None]+np.array([0,.9,0])[None,:,None]


def locate(body,i,j):
    j=np.broadcast_to(j,i.shape)
    x,y=i.astype(int),j.astype(int)
    dx,dy=i-x,j-y
    ids=np.stack((body[y,x],body[y+1,x],body[y,x+1],body[y+1,x+1]),axis=-1)
    w=np.stack((np.maximum(0,1-dx-dy),np.minimum(1-dx,dy),np.minimum(1-dy,dx),
                np.maximum(0,dx+dy-1)),axis=-1)
    return ids,w[...,None]


def attach(points,normals,stitches,thickness):
    ids,w=stitches
    pos=(points[ids]*w).sum(axis=-2)
    n=normal((normals[ids]*w).sum(axis=-2))
    return pos+n*thickness


def stitch(points,normals,strap,route,neck,scale):
    # Bridge the shoulder crown and the rolled-over fold at the belt;
    # straight chords otherwise disappear into these two convex surfaces.
    loft=np.array([1.5,3,4,2,1,0,0,1,1,3,6,4])[None,:,None,None]
    thick=np.array([3.5,4.35,3.5])[None,None,:,None]+loft
    points[strap]=attach(points,normals,route,scale*thick)
    facing=strap.min()-72
    where,depth=neck
    points[facing:facing+72]=attach(points,normals,where,depth*scale).reshape(-1,3)


class LinenSource(BlenderSource):
    """Evaluate at any time, including the baker's half-frame error checks."""
    def __init__(self,*args,layout,scale,durations):
        super().__init__(*args)
        self.body,self.arms,self.strap=layout
        self.durations=durations
        self.stitches=harness(self.body)
        self.neck=placket(self.body)
        a=np.linspace(-np.pi,np.pi,23)
        self.flank=np.sin(a)
        self.front=np.cos(a)
        self.scale=scale

    def select_clip(self,name):
        super().select_clip(name)
        self.clip=name

    def sample(self,seconds):
        p,n=super().sample(seconds)
        if self.clip in ('walk','run','idle','gather','build'):
            # Fixed time lag, not mutable state: a subframe can be evaluated
            # in any order. Sample across the seam rather than freezing at 0.
            prev,_=super().sample((seconds-.067)%self.durations[self.clip])
            self.move(p,n,prev)
        stitch(p,n,self.strap,self.stitches,self.neck,self.scale*.001)
        strap=p[self.strap]
        across=strap[:,:,2]-strap[:,:,0]
        down=np.gradient(strap.mean(axis=2),axis=1)
        facing=normal(np.cross(down,across))
        facing[1]*=-1
        n[self.strap]=facing[:,:,None,:]
        return p,n

    def move(self,p,n,prev):
        ids=self.body
        shirt=p[ids]
        # Sleeve tension travels towards the armpit on the lifting side.
        cuff=p[self.arms[:,7,:-1]].mean(axis=1)
        sleeve=p[self.arms[:,0,:-1]].mean(axis=1)
        lift=ramp(cuff[:,1]-sleeve[:,1],-.10*self.scale,.08*self.scale)
        side=self.flank
        row=np.arange(17)[:,None]
        pull=(lift[0]*ramp(side,.12,.97)+lift[1]*ramp(-side,.12,.97))
        tension=pull*bell(row,6.4,2.4)
        shirt[:,:,1]+=.015*self.scale*tension
        shirt+=n[ids]*(.004*self.scale*tension*np.sin(2.6*row-3*abs(side)))[:,:,None]
        # The tucked edge stays pinned. The two free tails trail the thigh
        # independently, and hang nearer vertical when the torso bends.
        hem=shirt[13:]
        pin=hem[:1]
        old=prev[ids[13:]]
        tail=np.linspace(0,1,4)[:,None,None]**1.6
        drift=(old-old[:1])-(hem-pin)
        velocity=(old[0]-pin[0]).mean(axis=0)
        lag=np.clip(.43*drift+.16*velocity,-.011,.011)
        fall=(pin-hem).mean(axis=1,keepdims=True)
        fall[:,:,1]=0
        lag+=fall*.24
        # The centre-back seam bears the weight of both tails. It swings
        # less freely than the open sides or the front above the knees.
        lag*=1-.84*ramp(-self.front,.75,.98)[None,:,None]
        hem+=lag*tail
        # Air caught by a moving hem lifts it slightly, while the back
        # panel falls free from the belt.
        hem[:,:,1]+=tail[:,:,0]*(.33*np.linalg.norm(lag,axis=-1)-
                                  .005*self.scale*(1-self.front))
        p[ids]=shirt
        # Recalculate shading across the seam, keeping the edge continuous.
        panel=shirt[:,:-1]
        across=np.roll(panel,-1,axis=1)-np.roll(panel,1,axis=1)
        down=np.gradient(panel,axis=0)
        fresh=normal(np.cross(down,across))
        n[ids[4:,:-1]]=fresh[4:]
        n[ids[4:,-1]]=fresh[4:,0]
