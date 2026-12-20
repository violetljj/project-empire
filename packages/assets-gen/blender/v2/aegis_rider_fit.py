"""Cut a riding surcoat, sleeves and short weather mantle from the Oak measurements."""
from math import pi, sin, cos
import numpy as np
from artisan_people import ramp, bell
from aegis_rider_dye import coords, thread, braid_uv


class MountedFit:
    """In saddle space (milli-tiles): x left, y up, z forward."""
    def __init__(self,path):
        with np.load(path) as data:
            body=data["body"]
            oak=data["oak"]*705./data["oak"][body,1].max()
            ref=data["reference"]*705./data["reference"][body,1].max()
            def joint(k):
                return oak[data["joint-"+k]].mean(axis=0)
            shoulder=joint("l-shoulder")
            hip=joint("pelvis")
            elbow=joint("l-elbow")
            head=joint("head")
            neck=joint("neck")
            # Anchor the waist in the issued saddle. The shoulder seam sits
            # above the joint, with room for the quilted underlayer.
            self.shoulder=608.+(shoulder[1]-hip[1])*1.075
            self.neck=self.shoulder+(neck[1]-shoulder[1])*1.075
            self.jaw=self.neck+(joint("jaw")[1]-neck[1])*1.075
            self.span=shoulder[0]*1.075
            self.upper=np.linalg.norm(shoulder-elbow)
            self.centers=oak[body]
            self.levels=hip[1]+(np.arange(560,910)-608.)/1.075
            arm=(elbow-shoulder)/self.upper
            pos=self.centers-shoulder
            dist=pos@arm
            radius=np.linalg.norm(pos-arm*dist[:,None],axis=1)
            section=(dist>.39*self.upper)&(dist<.62*self.upper)&(radius<38.)
            self.sleeve=float(np.median(radius[section]))+7.
            self.head=1.04*np.ptp(oak[body][abs(oak[body,1]-head[1]-15)<11.,0])
            # Ratios use corresponding mesh indices. No arm or shoulder
            # geometry from the A pose may leak into the waist section.
            self.shape=[]
            for level,limit in [(384,93),(420,82),(450,86),(490,82),(519,82),
                                (540,85),(562,99),(581,87),(602,54)]:
                use=(abs(ref[body,1]-level)<10.)&(abs(ref[body,0])<limit)
                before=np.ptp(ref[body][use],axis=0)[[0,2]]
                after=np.ptp(self.centers[use],axis=0)[[0,2]]
                self.shape.append((608.+(level-hip[1])*1.075,*after*.5))
                print("Oak section",level,"half-width/depth:",(after*.5).round(1),
                      "relative to reference:",(after/before).round(3))
            print("Oak shoulder, neck, jaw, span, sleeve, skull",
                  self.shoulder,self.neck,self.jaw,self.span,self.sleeve,self.head)

    def section(self,y):
        h,w,d=np.transpose(self.shape)
        return np.interp(y,h,w),np.interp(y,h,d)


def unit(n):
    return np.array(n)/np.linalg.norm(n)


def sample(rig,point,normal,key,bones,u,v):
    paint={"links":"steel","facing":"brass","border":"charcoal"}.get(key,key)
    i=rig.add(point,normal,paint,bones)
    if key=="team":
        rig.new["TEXCOORD_0"][i],rig.new["TEXCOORD_1"][i]=coords(u,v)
    elif key=="border":
        rig.new["TEXCOORD_0"][i]=braid_uv(u,v)
    elif key=="links":
        rig.new["TEXCOORD_0"][i]=[(788.+u*56.)/1101.,(866.+v*150.)/2048.]
    elif key in ("facing","flax"):
        rig.new["TEXCOORD_0"][i]=thread(u,v,key=="flax")
    return i


def torso(rig,fit):
    """Single-cut tabard with folded neck and loose side tails over the saddle."""
    # Belt rows are repeated with a different swatch on the tucked edge.
    levels=[857,839,815,789,767,737,715,698,690,671,654,632,609,572,559]
    fabrics=["links","team","team","team","team","team","team","leather",
             "umber","leather","team","team","team","facing"]
    def ring(j,key):
        y=levels[j]
        w,d=fit.section(y)
        w+=np.interp(y,[559,632,667,690,698,715,760,819,857],[93,44,7,10,4,16,17,11,1])
        d+=np.interp(y,[559,632,667,690,698,715,760,819,857],[47,23,7,10,6,13,19,10,1])
        cy=np.interp(y,[559,667,790,857],[-26,-33,-32,-30])
        upper=ramp(y,755.,809.)
        lower=1.-ramp(y,644.,700.)
        weights={"Pelvis":lower,"Spine":1.-upper-lower,"Chest":upper}
        row=[]
        for i,a in enumerate(np.linspace(-pi,pi,15)):
            sx,cz=sin(a),cos(a)
            # A diagonal fold crosses the lower ribs, then dies inside
            # the belt. Vertical flutes fan over the saddle below it.
            tail=1.-ramp(y,565.,662.)
            scoop=tail*(51.*abs(cz)**3+9.*sin(3.*a+.4))
            buckle=bell(y,724.,35.)*sin(.097*(y-690.)+2.3*sx+.5*cz)
            flute=sin(6*a+.037*y)+.57*sin(4*a-.027*y)
            relief=3.7*buckle+5.7*flute*tail+2.*flute*bell(y,783.,34.)
            point=[(w+relief)*sx,y+scoop+3.4*sx+2.2*sin(3.*a),cy+(d+relief)*cz]
            n=[sx, .22*bell(y,739.,53.)+.45*upper,cz]
            row.append(sample(rig,point,n,key,weights,i/14.,j/14.))
        return row
    for j,key in enumerate(fabrics):
        rig.join(ring(j,key),ring(j+1,key))


def sleeve(rig,fit,side):
    label=".L" if side>0 else ".R"
    # A tight under-sleeve over the elbow, with a broader padded upper arm.
    start=np.array([side*fit.span,fit.shoulder,-35.])
    end=np.array([91.,761.,54.]) if side>0 else np.array([-109.,765.,52.])
    axis=unit(end-start)
    left=unit(np.cross(axis,[0.,1.,0.]))
    up=np.cross(left,axis)
    last=None
    for j,(t,r) in enumerate([(.055,1.12),(.4,1.06),(.72,.94),(.91,1.),(1.14,.78)]):
        center=start*(1.-t)+end*t
        row=[]
        for a in np.linspace(0,2*pi,8):
            n=left*cos(a)+up*sin(a)
            xyz=center+n*(fit.sleeve*r+2.1*sin(3*a+.6*j))
            elbow=ramp(t,.69,1.15)*.56
            root=(1.-ramp(t,-.18,.46))*.53
            bones={"Clavicle"+label:root,"Arm"+label:1.-root-elbow,"Fore"+label:elbow}
            row.append(sample(rig,xyz,n,"links",bones,a/(2*pi),j/4.))
        if last is not None:
            rig.join(last,row)
        last=row
    # Overlapping lames slope away from the root. The issued puffed
    # shoulders concealed the neck and made the arms look too short.
    def cap(j,key):
        row=[]
        x,h,rx,rz,rake=[(50,41,20,34,1),(76,38,47,58,9),(83,27,56,62,14),
                        (85,21,56,63,15),(84,14,52,58,17),(88,6,56,58,19),
                        (87,0,55,56,20),(85,-5,45,53,20)][j]
        for i,a in enumerate(np.linspace(-.91,pi+.91,7)):
            s,z=sin(a),cos(a)
            arm=.11+.51*max(0.,s)*(j/7.)
            bones={"Arm"+label:arm,"Clavicle"+label:.84-arm,"Chest":.16}
            point=[side*(x+rx*s),fit.shoulder+h-rake*s,rz*z-18.+(5. if side>0 else 0.)]
            row.append(sample(rig,point,[side*s,(2.,1.5,.7,.42,.7,.5,.15,-.6)[j],z],
                              key,bones,i/6.,j/7.))
        return row
    for j,key in enumerate(("steel","links","facing","charcoal","steel","facing","leather")):
        rig.join(cap(j,key),cap(j+1,key))


def mantle(rig,fit):
    """Weather cape; shallow gathers at a high collar opening into a forked back."""
    def collar(j,key):
        y,rx,rz=[(fit.jaw+19.,39.,41.),(fit.jaw+3.,45.,49.),
                 (fit.neck,53.,56.),(fit.neck-17.,67.,68.)][j]
        bones={"Neck":1.-j*.25,"Chest":j*.25}
        row=[]
        for i,a in enumerate(np.linspace(-pi,pi,11)):
            front=cos(a)
            point=[rx*sin(a),y-(j*7.)*max(0.,front),-26.+rz*front]
            row.append(sample(rig,point,[sin(a),.4,front],key,bones,i/10.,j/3.))
        return row
    for j,key in enumerate(("links","links","facing")):
        rig.join(collar(j,key),collar(j+1,key))

    panels=[]
    def row(j,key):
        line=[]
        # Shoulder cloth is pinned only to the shirt yoke, lower folds
        # hang free of the waist, and trail over the padded cantle.
        width,y,z=[(55.,864.,-76.),(84.,848.,-94.),(114.,820.,-113.),
                   (110.,795.,-125.),(109.,754.,-132.),(104.,706.,-142.),
                   (98.,666.,-156.),(111.,636.,-179.),(117.,609.,-198.)][j]
        for i,t in enumerate(np.linspace(-1.,1.,13)):
            side=t*t
            tt=sin(11.*t+j*.25)+.54*cos(16.*t-j*.47)
            dy=side*(-12. if j<4 else 5.)+.32*j*tt+3.*t
            dz=side*(46. if j<5 else 27.)+(4.+.8*j)*tt
            point=[t*width+1.7*j,y+dy,z+dz]
            n=[t*.45,.17+.81*bell(j,1.,1.6),-1.]
            lower=ramp(j,4,8)*.41
            upper=1.-ramp(j,2,6)
            bones={"Chest":upper,"Spine":1.-upper-lower,"Pelvis":lower}
            line.append(sample(rig,point,n,key,bones,i/12.,j-7. if key=="border" else j/8.))
        return line
    for j,key in enumerate(("facing",)+("team",)*6+("border",)):
        a,b=row(j,key),row(j+1,key)
        rig.join(a,b)
        panels.extend((a,b))
    outer=np.array(panels)
    shell=outer[[0,*range(1,len(outer),2)]]
    # Line the mantle without buying a double-sided draw. Re-use each
    # outside sample on the visible edges, and skip buried interior folds.
    lining=[]
    def duplicate(i,paint,depth,reverse=False):
        normal=rig.new["NORMAL"][i]
        pos=rig.new["POSITION"][i]*1000.+normal*depth
        bones={rig.names[b]:w for b,w in zip(rig.new["JOINTS_0"][i],rig.new["WEIGHTS_0"][i]) if w}
        return sample(rig,pos,-normal if reverse else normal,paint,bones,
                      .5+pos[0]/165.,(835.-pos[1])/211.)
    for band in shell:
        line=[duplicate(i,"charcoal",-2.,True) for i in band[::3]]
        if lining:
            rig.join(lining[-1],line)
        lining.append(line)
    # A narrow ivory cross with a long foot. Every point lies on an
    # actual seam, so the device follows the individual pleats in motion.
    motif=[]
    pinned=[]
    for cols,rows in [([5,6,7],[2,3,4,5,6]),([3,4,5],[3,4]),([7,8,9],[3,4])]:
        last=None
        for r in rows:
            band=shell[r,cols]
            line=[duplicate(i,"flax",1.8) for i in band]
            if last:
                rig.join(last,line)
            last=line
            motif.extend(line)
            pinned.extend(band)
    return outer,np.array(lining),np.array(motif),np.array(pinned)


def cut(rig,fit):
    torso(rig,fit)
    for side in (-1.,1.):
        sleeve(rig,fit,side)
    return mantle(rig,fit)
