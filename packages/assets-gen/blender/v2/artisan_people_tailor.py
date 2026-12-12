"""Bind a sculpted shoulder cape and horse breastcollar into an existing single VAT mesh.

Stitches are actual geometry. Choose colours from the issued surface atlas, keeping
the same material, textures and UV channels; reserve faces on smooth cloth interiors.
"""
import imbuf
import numpy as np

from task269_b9_budget import candidates


def patches(glb, work):
    def load(image):
        path = work/"swatches.png"
        path.write_bytes(glb.view(image["bufferView"]))
        buf=imbuf.load(str(path))
        try:
            with buf.with_buffer() as pixels:
                return np.asarray(pixels)[::-1].copy()
        finally:
            buf.free()
    images={im["name"]:im for im in glb.document["images"]}
    rgb=load(images["VAT atlas base"])
    h,w=rgb.shape[:2]
    # A square of consistent pigment, rather than a single texel lost at the first mip.
    patches=rgb[:h//8*8,:w//8*8,:3].reshape(h//8,8,w//8,8,3).astype(np.float32)
    mean=patches.mean((1,3))
    dev=np.abs(patches-mean[:,None,:,None]).mean((1,3,4))
    choices={}
    for key,goal in dict(team=(155,129,95), brass=(209,151,68), leather=(71,37,19),
                         flax=(234,210,164), umber=(44,25,16), trim=(175,90,37),
                         steel=(106,115,119), charcoal=(44,43,45), pewter=(157,157,148)).items():
        # Prefer earth pigments to a bright, flat region in the unpainted gutter.
        warm=key not in ("steel","charcoal","pewter")
        d=np.linalg.norm(mean-goal,axis=2)+1.35*dev+80*warm*(mean[:,:,0]-mean[:,:,2]<12)
        y,x=np.unravel_index(d.argmin(),d.shape)
        choices[key]=np.array([(x*8+4.)/w,(y*8+4.)/h])
    if "VAT atlas ao" in images:
        ao=load(images["VAT atlas ao"])
        h,w=ao.shape[:2]
        v=ao[:h//8*8,:w//8*8,0].reshape(h//8,8,w//8,8).mean((1,3))
        y,x=np.unravel_index(np.abs(v-233.).argmin(),v.shape)
        choices["ao"]=np.array([(x*8+4.)/w,(y*8+4.)/h])
    return choices


def cloth_reserve(glb,part,names,faces_needed,points_needed):
    tri=glb.array(part["indices"]).reshape(-1,3)
    count=len(glb.array(part["attributes"]["POSITION"]))
    if faces_needed<=0 and points_needed<=0:
        return np.arange(count),np.arange(count),tri
    ranked,(rep,weld,near,tri)=candidates(glb,part,names)
    used=set()
    destinations=np.arange(len(rep))
    removed=0
    for score,a,b in sorted(ranked):
        if a in used or b in used:
            continue
        destinations[a]=b
        used.update((a,b));used.update(near[a]);used.update(near[b])
        faces_needed-=2
        removed+=1
        if faces_needed>0 or (points_needed>removed and removed%8!=0):
            continue
        geo=destinations[weld[tri]]
        keep=(geo[:,0]!=geo[:,1])&(geo[:,0]!=geo[:,2])&(geo[:,1]!=geo[:,2])
        kept,indices=np.unique(tri[keep],return_inverse=True)
        if count-len(kept)>=points_needed:
            source=kept.copy()
            changed=destinations[weld[kept]]!=weld[kept]
            source[changed]=rep[destinations[weld[kept[changed]]]]
            return kept,source,indices.reshape(-1,3)
    raise ValueError("No more flat interior cloth faces within this budget")


class Tailor:
    def __init__(self,glb,part,arrays,names,work):
        self.glb,self.part,self.arrays,self.names=glb,part,arrays,names
        self.swatches=patches(glb,work)
        self.new={key:[] for key in arrays}
        self.tri=[]

    def vertex(self,p,n,key,bones):
        i=len(self.new["POSITION"])
        rgb=self.swatches[key]
        axis=np.eye(3)[np.argmin(np.abs(n))]
        t=np.cross(n,axis)
        self.new["POSITION"].append(p*.001)
        self.new["NORMAL"].append(n)
        self.new["TANGENT"].append([*(t/np.linalg.norm(t)),1.])
        self.new["COLOR_0"].append([255 if key=="team" else 0,255,255,255])
        self.new["TEXCOORD_0"].append(rgb)
        self.new["TEXCOORD_1"].append(self.swatches.get("ao",rgb))
        self.new["JOINTS_0"].append([self.names.index(b) for b in bones]+[0]*(4-len(bones)))
        self.new["WEIGHTS_0"].append(list(bones.values())+[0.]*(4-len(bones)))
        return i

    def pauldron(self,role,style):
        # Separate quilted shoulder pieces, leave the centre of chest and back
        # open for the original embroidery, crest and pack. Keep the plates at
        # the upper arm and let the lower edge swing out with the deltoid.
        rider=role in ("knight","scout_cavalry")
        light=role in ("archer","scout_cavalry")
        tight=rider and style=="steppe_nomad"
        gilt=style in ("desert_oasis","east_asia","byzantine_med","meso_sun")
        height=200. if rider else 0.
        count=6 if style in ("steppe_nomad","ironforge_guild") else 8
        # x offset, transverse and sagittal radii, height and rake
        profile=[(60.,22.,24.,588.,4.),(79.,32.,49.,581.,6.),
                 (88.,48.,63.,556.,10.),(91.,54.,66.,544.,12.),
                 (94.,53.,63.,533.,14.)]
        colours=["leather","team","brass" if gilt else "flax","umber"]
        # The cut follows the silhouette in CIVS: low felt, square lacquer
        # lames, broad fur, feather tips, narrow wrapped linen and dark iron.
        if style=="steppe_nomad":
            profile[2:]=[(94.,51.,60.,553.,8.),(97.,57.,66.,536.,10.),
                         (99.,49.,57.,529.,12.)]
            if tight:
                colours[0]="team"
        elif style=="east_asia":
            profile[1:]=[(82.,35.,53.,578.,4.),(90.,52.,62.,550.,1.),
                         (90.,53.,64.,539.,2.),(93.,44.,58.,533.,1.)]
        elif style=="nordic_viking":
            profile[1:]=[(78.,40.,52.,587.,5.),(89.,55.,64.,565.,12.),
                         (94.,57.,67.,546.,13.),(98.,48.,58.,536.,12.)]
            colours[0]="umber"
        elif style=="meso_sun":
            profile[1]=(80.,40.,51.,590.,2.)
            colours[0]="flax"
        elif style=="desert_oasis":
            profile[2:]=[(86.,47.,61.,547.,8.),(90.,51.,64.,537.,11.),
                         (93.,47.,59.,532.,12.)]
            colours[0]="flax"
        elif style=="ironforge_guild":
            profile[1:]=[(80.,40.,57.,581.,5.),(90.,55.,67.,561.,7.),
                         (92.,59.,70.,551.,9.),(97.,54.,65.,528.,10.)]
            colours=["umber","team","trim","umber"]
        for side in (-1.,1.):
            suffix=".R" if side<0 else ".L"
            def arc(center,rx,rz,h,rake,key):
                row=[]
                for i,a in enumerate(np.linspace(-.69,np.pi+.69,count)):
                    x,z=np.sin(a),np.cos(a)
                    drop=8. if light else 0.
                    dx=center+rx*x-(5. if light else 0.)
                    dz=-13.+rz*z+(12. if rider else 0.)
                    if rider:
                        dz+=7. if side>0 else -18.
                    dy=h+height-rake*x-drop
                    if style=="meso_sun" and h<563.:
                        dy-=14.*(i%2)
                    if style=="east_asia" and h<566.:
                        dy+=8.*max(0.,x)**4
                    p=np.array([side*dx,dy,dz])
                    n=np.array([side*x,.4+max(0,h-545.)*.049,z])
                    w=.18+.48*max(0,x)*np.clip((586.-h)/53.,0.,1.)
                    row.append(self.vertex(p,n/np.linalg.norm(n),key,
                                           {"Clavicle"+suffix:.81-w,"Arm"+suffix:w,"Chest":.19}))
                return row
            last=None
            for a,b,key in zip(profile,profile[1:],colours):
                u=last if last and prev==key else arc(*a,key)
                v=arc(*b,key)
                for i in range(count-1):
                    j=i+1
                    if side<0:
                        j,i=i,j
                    self.tri.extend([(u[i],v[i],u[j]),(u[j],v[i],v[j])])
                prev,last=key,v

    def cape(self,style):
        # Cut in twelve gores. A dipped back and pointed front clear the elbow arc;
        # each outside panel follows its own shoulder, the clasp follows the chest.
        flax="flax" if style in ("west_europe","steppe_nomad","nordic_viking","meso_sun") else "brass"
        count=16
        def ring(rx,rz,h,drop,key):
            vertices=[]
            for i in range(count):
                a=i*2*np.pi/count
                x,z=np.sin(a),np.cos(a)
                flute=(1. if i%2==0 else -1.)
                s=2.*np.sin(3.*a)+3.*np.cos(4.*a)
                v=abs(z)**6
                p=np.array([x*(rx+flute*3.),h-v*drop+flute*2.4+s,
                            z*(rz+flute*3.)-6.])
                n=np.array([x+flute*z*.23,.55 if h<566 else .83,z-flute*x*.23])
                n/=np.linalg.norm(n)
                w=(.17 if h>570 else .55)*abs(x)**2
                shoulder="Clavicle.L" if x>=0 else "Clavicle.R"
                vertices.append(self.vertex(p,n,key,{"Chest":1.-w,shoulder:w}))
            return vertices

        # The roll around the neck, full cloth, woven edging and dark facing
        # run continuously round the back: the most common view in play.
        profile=[(41.,43.,612.,5.),(68.,69.,597.,6.),(113.,87.,579.,36.),
                 (131.,96.,555.,65.),(132.,97.,543.,66.),(116.,84.,533.,67.)]
        labels=["leather","team","team",flax,"umber"]
        prev=last=None
        for a,b,key in zip(profile,profile[1:],labels):
            u=last if key==prev else ring(*a,key)
            v=ring(*b,key)
            prev,last=key,v
            for i in range(count):
                j=(i+1)%count
                self.tri.extend([(u[i],v[i],u[j]),(u[j],v[i],v[j])])

    def breastcollar(self,style):
        # Trace the actual front of the horse, just off the coat. Avoid stretching
        # when the neck turns by using the source contact points' weighted joints.
        pts=self.arrays["POSITION"]*1000.
        j=self.arrays["JOINTS_0"]
        w=self.arrays["WEIGHTS_0"]
        dominant=np.array(self.names)[j[np.arange(len(j)),w.argmax(1)]]
        ids=np.isin(dominant,["Withers","HorseNeck","Front.L","Front.R"])
        tri=self.glb.array(self.part["indices"]).reshape(-1,3)
        shell=pts[tri[ids[tri].all(1)]]
        def cross(x,y):
            p=shell[:,0]
            u=shell[:,1]-p
            v=shell[:,2]-p
            det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
            safe=np.abs(det)>1.e-7
            den=np.where(safe,det,1.)
            tx=x-p[:,0];ty=y-p[:,1]
            a=(tx*v[:,1]-ty*v[:,0])/den
            b=(ty*u[:,0]-tx*u[:,1])/den
            hit=safe&(a>=0)&(b>=0)&(a+b<=1.)
            if not hit.any():
                return None
            return (p[:,2]+a*u[:,2]+b*v[:,2])[hit].max()
        rows=[]
        for x in np.linspace(-90.,90.,7 if style=="steppe_nomad" else 13):
            y=363.+abs(x)*.82
            z=cross(x,y)
            if z is None:
                continue
            rows.append((x,y,z))
        for low,high,key in ((-16.,11.,"leather"),(11.,18.,"brass")):
            prev=None
            for x,y,z in rows:
                edge=[]
                for dy in (low,high):
                    end=cross(x,y+dy)
                    p=np.array([x,y+dy,(z if end is None else end)+6.])
                    n=np.array([x*.008,0.16,1.])
                    edge.append(self.vertex(p,n/np.linalg.norm(n),key,{"Withers":1.}))
                if prev is not None:
                    self.tri.extend([(prev[0],edge[0],prev[1]),(prev[1],edge[0],edge[1])])
                prev=edge

    def sew(self, interior=None):
        glb=self.glb
        # A refit can retire old panels before looking for spare cloth triangles.
        mesh=glb if interior is None else interior
        size=len(self.arrays["POSITION"])
        atlas_count=glb.source_accessors[self.part["attributes"]["POSITION"]]["count"]
        n=len(self.new["POSITION"])
        triangles=len(mesh.array(self.part["indices"]))//3
        kept,source,faces=cloth_reserve(mesh,self.part,self.names,triangles+len(self.tri)-6000,
                                       size+n-4096*((atlas_count+4095)//4096))
        faces=np.concatenate((faces,np.asarray(self.tri)+len(kept)))
        changes={}
        def pack(i,values):
            acc=glb.document["accessors"][i]
            if "min" in acc:
                acc.update(min=values.min(0).tolist(),max=values.max(0).tolist())
            acc["count"]=len(values)
            changes[acc["bufferView"]]=values.tobytes()
        for label,id in self.part["attributes"].items():
            data=self.arrays[label]
            ids=source if label in ("POSITION","JOINTS_0","WEIGHTS_0") else kept
            arr=np.concatenate((data[ids],np.array(self.new[label],dtype=data.dtype)))
            if not np.isfinite(arr).all():
                raise ValueError(f"Nonfinite {label}")
            pack(id,arr)
        pack(self.part["indices"],faces.astype(glb.array(self.part["indices"]).dtype).reshape(-1,1))
        self.part["extras"].update(empireFrontVertices=len(kept)+n,empireFrontTriangles=len(faces))
        glb.binary.clear()
        glb.document["bufferViews"]=[]
        for i,view in enumerate(glb.source_views):
            props={k:v for k,v in view.items() if k not in ("buffer","byteOffset","byteLength")}
            glb.append(changes.get(i,glb.view(i)),**props)
