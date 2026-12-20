"""Saint's market — refit the chestnut courser, stage GLB/VAT and a pose proof.

Blender 5.3 -b --factory-startup -t 3 --python-exit-code 1 --python
packages/assets-gen/blender/v2/aegis_rider.py [-- --proof]
Use --compare instead to compare already baked r9 and current.
Source is the pinned unconverted pattern. Run aegis_mpfb_body.py first.
"""
import json
from hashlib import sha256
from math import pi, sin, cos, radians
from pathlib import Path
import shutil
import sys

import bpy
import numpy as np
from mathutils import Quaternion

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from aegis_patterns import STAGE as BAKE_ROOT, original
from artisan_people import Glb, retain_streams, bake_vat, ramp, bell
from artisan_rider import Panels, Saddler
from aegis_rider_dye import check_windows, inlay, coords, thread, braid_uv
from artisan_people_tailor import Tailor
from task271_foot_mesh import components
from aegis_rider_fit import MountedFit, cut
from aegis_rider_drape import RiderSource
from functools import partial
from regiment_rig import source_keys, node_matrices, quaternion, xyzw

KEY = "v2_knight_west_europe"
WORK = BAKE_ROOT / "rider"
STAGE = WORK / "current"


def resurfaced(model, fit):
    """Free the triangles under the new cloth and sculpt by garment, not by UV island."""
    part, = model.document["meshes"][0]["primitives"]
    attrs = part["attributes"]
    arrays = {k:model.array(a).copy() for k,a in attrs.items() if k!="COLOR_0"}
    color = model.source_accessors[attrs["COLOR_0"]]
    arrays["COLOR_0"] = np.frombuffer(model.view(color["bufferView"]),np.uint8).reshape(-1,4)
    faces = model.array(part["indices"]).reshape(-1,3)
    check_windows(arrays,faces)
    p = arrays["POSITION"].astype(float)*1000.
    groups = list(components(p,faces))
    if (len(groups),len(groups[10]),len(groups[36]),len(groups[39])) != (64,224,115,236):
        raise ValueError("Expected the issued 5999-face western courser")
    # Free the issued cover, torso, upper sleeves and shoulder shells
    # before cutting replacement garments with the Oak measurements.
    retired = {3,4,5,6,9,10,33,34,36,38,42,43,44,45,46,61,62,63}
    keep = np.concatenate([g for i,g in enumerate(groups) if i not in retired])
    group = np.zeros(len(p),int)
    for i,g in enumerate(groups):
        group[np.unique(faces[g])] = i

    def sculpt(pos):
        x,y,z = pos.T
        side = np.sign(x)
        # Free the stirrups from the sides. Reinforce flat thigh and bend knee
        # into the saddle. Keep strap ends coincident with the stirrup loops.
        boots = np.isin(group, [1,2,12,13,16,17,*range(21,33)])
        out = (1.-ramp(y,486.,589.))*boots
        dx = side * (31.+6.*bell(y,478.,41.)) * out
        dz = out * (11.*bell(y,485.,62.)-11.*bell(y,362.,45.))
        dy = -out * 6.
        # Cinch the wool breeches inside the loose hem.
        thigh = np.isin(group,[1,2])*ramp(y,515.,572.)
        dx -= .055*x*thigh
        dz -= .06*(z+31.)*thigh
        # Refit a padded helm over the sampled Oak skull. Keep the lower
        # cheek opening at the high linen collar, not inside the shoulders.
        helm = np.isin(group,[39,40,41])
        dx += helm*x*((fit.head+20.)/102.-1.+.045*bell(y,927.,24.))
        dz += helm*(z+25.)*.062+helm*6.*ramp(z,5.,33.)*bell(y,944.,26.)
        dy += helm*((fit.jaw+12.)-874.-.12*(y-874.))
        # Boots now lie over the saddle blanket rather than splaying out.
        dx -= side*out*11.
        # Coursers are deep-chested. Emphasise the lower breast, crest and
        # poll, taper the muzzle; keep legs, pasterns and hoof soles intact.
        mount = (group==0) | (group>=52)&(group<=60)
        withers = bell(z,190.,97.)*bell(y,438.,124.)*mount
        dx += x*.093*withers
        dy -= 13.*withers
        dz += 22.*withers
        nose = ramp(z,442.,534.)*(1.-ramp(y,632.,703.))*mount
        dx -= nose*x*.09
        dy -= nose*12.
        crest = bell(z,296.,85.)*ramp(y,641.,753.)*mount
        dy += crest*(21.+3.*np.cos(z*.105))
        dz -= 15.*crest
        return pos + np.stack((dx,dy,dz),axis=1)

    eps = .04
    jac = np.stack([(sculpt(p+e)-sculpt(p-e))/(2*eps) for e in np.eye(3)*eps],axis=2)
    if np.linalg.det(jac).min() < .01:
        raise ValueError("Noninvertible surface")
    n = np.linalg.solve(jac.transpose(0,2,1),arrays["NORMAL"][:,:,None])[:,:,0]
    t = (jac @ arrays["TANGENT"][:,:3,None])[:,:,0]
    arrays["TANGENT"][:,:3] = t/np.linalg.norm(t,axis=1,keepdims=True)
    arrays["NORMAL"][:] = n/np.linalg.norm(n,axis=1,keepdims=True)
    arrays["POSITION"][:] = sculpt(p)/1000.
    for i in np.flatnonzero(group==35):
        x,y,z=p[i]
        arrays["TEXCOORD_0"][i]=thread((x-116.)/108.,(865.-y)/170.,True)
    ids, new = np.unique(faces[keep],return_inverse=True)
    return {k:v[ids] for k,v in arrays.items()}, new.reshape(-1,3), part


def bard(rig,side,panels):
    """A two-leaf saddle cloth. Each leaf has an outside pleat and turned gold hem."""
    # Stations follow the actual croup, then the cutout below the rider and
    # the curve of the shoulder. Negative x is slightly wider on this horse.
    rear = [(-402,514,402,99),(-363,580,351,142),(-316,610,333,157),
            (-279,626,310,154),(-233,620,300,150),(-186,604,293,145),
            (-141,589,307,145),(-98,580,345,145),(-61,582,420,142)]
    fore = [(33,585,423,140),(67,606,366,145),(98,614,315,149),
            (147,638,330,137),(185,666,339,142),(217,674,365,128),(245,665,410,112)]
    for leaf,knots in enumerate((rear,fore)):
        def row(j,paint):
            row = []
            for i,(z,top,hem,width) in enumerate(knots):
                # Two uneven biases from the saddle to the corners. Most
                # of the cloth weight is in the doubled lower facing.
                fold = 8.*sin(2.44*i+.51*j+side*.33)+4.8*cos(1.8*i-.22*j)
                fold -= 3.*sin(1.51*i+.42*side*j)
                hem += 7.*sin(1.73*i+.74*side)+3.*cos(3.6*i)
                r = width + (11. if side<0 else -4.)
                y = (top,top-37.,top*.6+hem*.4,hem+57.,hem+17.,hem)[j]
                x = (.32*r,.785*r,r+fold*.44,r+fold+7.,r+fold+9.,r+fold+11.)[j]
                z += (j/5)**2 * (-13. if not leaf else 14.)
                z += (6.-j)*(.8 if leaf else .3)*fold*.55
                normal = [side,(1.7,.86,.25,.08,.16,-.27)[j],
                          .48*(2.*i/(len(knots)-1)-1.)+.28*sin(1.6*i)]
                bones = {"Withers":1.}
                if not leaf and i<4:
                    w = max(0.,(j-1)*.014*(4-i))
                    bones = {"Withers":1.-w,"Tail":w}
                row.append(rig.add([side*x,y,z],normal,paint,bones))
                if paint=="team":
                    u,v=i/(len(knots)-1),(.0,.18,.51,1.)[j]
                    if leaf:
                        u=.92-.80*u
                    rig.new["TEXCOORD_0"][-1],rig.new["TEXCOORD_1"][-1]=coords(u,v)
                    # Frame follows the unwrapped cloth, not a constant swatch.
                    n=rig.new["NORMAL"][-1]
                    tangent=np.array([0.,0.,1.])-n*n[2]
                    rig.new["TANGENT"][-1]=[*(tangent/np.linalg.norm(tangent)),side]
                elif paint=="charcoal":
                    rig.new["TEXCOORD_0"][-1]=braid_uv(i/(len(knots)-1),(0.,.76,1.)[j-3])
            return row
        panel=[]
        for j,key in enumerate(("team","team","team","charcoal","charcoal")):
            a,b=row(j,key),row(j+1,key)
            rig.join(a,b)
            panel.extend((a,b))
        panels.append(np.array(panel))
    # The issued horse mesh has no polygons behind its saddle. Close the
    # rider cutout with the two panels of dark leather under the stirrup.
    def under(z):
        row=[]
        for y,x in [(308.,114.),(438.,122.),(540.,108.),(606.,46.)]:
            row.append(rig.add([side*x,y,z],[side,max(0.,(y-460.)/110.),0.],"leather",{"Withers":1.}))
        return row
    rig.join(under(-149.),under(120.))
    def saddle(top):
        line=[]
        for z,h in [(-400.,522.),(-354.,588.),(-280.,631.),(-210.,623.),(-121.,594.),
                    (-30.,584.),(75.,601.),(161.,636.),(229.,663.)]:
            x = 0. if top else 76.
            line.append(rig.add([side*x,h-(0. if top else 22.),z],
                                [side*(0. if top else .73),1.,0.],"team",{"Withers":1.}))
        return line
    outer=saddle(False)
    inner=saddle(True)
    for rank,ids in enumerate((inner,outer)):
        for i,idx in enumerate(ids):
            u=i/(len(ids)-1)
            rig.new["TEXCOORD_0"][idx],rig.new["TEXCOORD_1"][idx]=coords(u,.18+.13*rank)
    rig.join(inner,outer)
    # A quilted leather girth covers the through-cut behind the rider's leg.
    def girth(x):
        return [rig.add([side*x,y,z],[side,.03,0.],"charcoal",{"Withers":1.})
                for y,z in ((352.,-66.),(496.,-59.),(548.,-48.),(606.,-47.))]
    lower=girth(139.)
    upper=[rig.add([side*x,y,z],[side,.04,0.],"charcoal",{"Withers":1.})
           for x,y,z in ((138.,347.,-38.),(141.,495.,-34.),(126.,556.,-24.),(108.,605.,-29.))]
    rig.join(lower,upper)
    # Pointed linen crosses sit on the heavy panels, above the moving hem.
    for z,y,k in ((-255,435,1.),(150,463,.61)):
        x = (165. if k==1. else 155.) + (11. if side<0 else -4.)
        bones = {"Withers":1.}
        def stitch(dz,dy,raise_by=0.):
            point=rig.add([side*(x+raise_by),y+k*dy,z+k*dz],[side,.11,.002*dz],"flax",bones)
            rig.new["TEXCOORD_0"][-1]=thread(.5+dz/150.,.5-dy/150.,True)
            return point
        center=stitch(0,0,4.)
        edge=[]
        for quarter in range(4):
            for dx,dy in ((15,15),(28,60),(0,72),(-28,60)):
                for j in range(quarter):
                    dx,dy = -dy,dx
                edge.append(stitch(dx,dy))
        for i,k0 in enumerate(edge):
            k1=edge[(i+1)%len(edge)]
            rig.tri.append((center,k1,k0) if side>0 else (center,k0,k1))


def crest(rig):
    """Weathered crest, hammered crest rib and dark visor binding."""
    head = {"Head":1.}
    def ring(y,key):
        return [rig.add([np.sin(a)*52.,y,-21.+np.cos(a)*65.],
                        [np.sin(a),.15,np.cos(a)],key,head) for a in np.linspace(0,2*pi,11)]
    rig.join(ring(955.,"brass"),ring(962.,"brass"))
    # An arched crest binding rather than a bright feather finial.
    last = None
    for z,y in [(43.,961.),(36.,983.),(8.,1002.),(-29.,1011.),(-68.,1000.),(-86.,967.)]:
        current = [rig.add([a*6.,y,z],[a,1.,.012*(z+23.)],"brass",head) for a in (-1.,1.)]
        if last is not None:
            rig.join(last,current)
        last = current
    # Riveted surround on a less regular conical silhouette.
    rig.join(ring(926.,"charcoal"),ring(946.,"charcoal"))


def build_mesh():
    model = Glb(original(KEY)[0])
    retain_streams(model)
    fit=MountedFit(WORK.parent/"mpfb/bodies.npz")
    arrays,faces,part = resurfaced(model,fit)
    names=[model.document["nodes"][i]["name"] for i in model.document["skins"][0]["joints"]]
    rig = Saddler.__new__(Saddler)
    Tailor.__init__(rig,model,part,arrays,names,WORK)
    panels=[]
    for side in (-1.,1.):
        bard(rig,side,panels)
    mantle=cut(rig,fit)
    crest(rig)
    rig.sew(Panels(part,arrays,faces))
    print("Final budget",part["extras"])
    offset=part["extras"]["empireFrontVertices"]-len(rig.new["POSITION"])
    return model,[part+offset for part in panels],tuple(a+offset for a in mantle)


def breathe(model):
    """Layer weighted secondary motion into existing joint tracks, never onto the planted feet."""
    doc = model.document
    src = Glb(original(KEY)[0])
    nodes = {n["name"]:i for i,n in enumerate(doc["nodes"]) if "name" in n}
    for action in doc["animations"]:
        clip = action["name"]
        if clip not in ("idle","walk","run"):
            continue
        clock = max((s["input"] for s in action["samplers"]),key=lambda i:len(src.array(i)))
        times = src.array(clock).ravel()
        channels = {(c["target"]["node"],c["target"]["path"]):c["sampler"] for c in action["channels"]}
        tracks = {}
        for time in times:
            keys = source_keys(src,clip,float(time))
            worlds,parents = node_matrices(src.document,keys)
            phase = 2.*pi*float(time)/float(times[-1])

            def turn(name,pitch=0.,yaw=0.,tilt=0.):
                i = nodes[name]
                # The dismount recovery ends on the original mounted stance.
                # Preserve the exact first/last idle pose, with a C1 fade on
                # the additive layer only; the base motion plays continuously.
                if clip=="idle":
                    fade = min(1.,min(float(time),float(times[-1]-time))/.37)
                    fade = fade*fade*(3.-2.*fade)
                    if not fade:
                        tracks.setdefault((i,"rotation"),[]).append(keys[i]["rotation"])
                        return
                    pitch,yaw,tilt = pitch*fade,yaw*fade,tilt*fade
                parent = worlds[parents[i]].to_quaternion()
                delta = Quaternion((1,0,0),radians(pitch)) @ Quaternion((0,1,0),radians(yaw)) @ Quaternion((0,0,1),radians(tilt))
                q = parent.inverted() @ delta @ parent @ quaternion(keys[i]["rotation"])
                tracks.setdefault((i,"rotation"),[]).append(xyzw(q.normalized()))

            def lift(name,x,y,z):
                i=nodes[name]
                v = worlds[parents[i]].to_3x3().inverted()
                loc = np.array(keys[i]["translation"])+np.array(v)@np.array([x,y,z])*.001
                tracks.setdefault((i,"translation"),[]).append(loc)
            if clip=="idle":
                # Head drops to look at the cobbles, then one ear turns.
                nod = ((1.-cos(phase-.84))*.5)**4
                look = ((1.-cos(phase+1.3))*.5)**5
                turn("HorseNeck",11.*nod-1.,-5.*look)
                turn("HorseHead",4.*nod-2.*sin(2.*phase),4.*sin(phase+.8),-3.*look)
                turn("Spine",2.3*nod-1.,-3.*look,2.*sin(phase))
                turn("Head",3.*nod,17.*look-5.*sin(phase),-2.*look)
                turn("Chest",-.86*sin(2.*phase-.4),1.2*look)
                turn("Arm.L",3.*nod+.8*sin(2.*phase+.44))
                turn("Fore.L",-.95*sin(phase-.6))
                turn("Tail",0.,3.*sin(phase),9.*sin(2.*phase)*look)
                turn("TailTip",0.,0.,15.*sin(2.*phase-.58)*look)
            else:
                # A rising trot on the walk clip, a quieter forward seat in canter.
                walk = clip=="walk"
                beat = (2. if walk else 1.)*phase
                pulse = sin(beat-.88)
                counter = cos(beat-.88)
                lift("Pelvis",3.*sin(phase),5.+6.*pulse,-4.*counter)
                turn("Pelvis",2.4*counter,1.5*sin(phase),1.1*sin(phase+.2))
                turn("Spine",(5. if walk else 8.)-3.7*pulse,0.,-1.65*sin(phase-.4))
                turn("Head",-(4. if walk else 7.)+1.7*pulse,-2.*sin(phase))
                # Chest lags the lifted pelvis. The bent elbow takes up
                # the vertical jolt instead of rocking the hand in lockstep.
                turn("Chest",-1.7*counter,-1.2*sin(phase-.38),1.1*sin(phase-.86))
                turn("Arm.L",1.8*counter-1.35*pulse)
                turn("Fore.L",2.4*sin(beat-.42))
                turn("HorseNeck",2.7*sin(beat+.42),2.*sin(phase))
                turn("HorseHead",3.4*sin(beat-.52),-1.*sin(phase))
                turn("TailTip",3.*pulse,0.,6.*sin(phase-.8))
        for (joint,kind),values in tracks.items():
            values=np.asarray(values,dtype="<f4")
            if kind=="rotation":
                for i in range(1,len(values)):
                    if np.dot(values[i],values[i-1])<0:
                        values[i]*=-1.
            idx = model.accessor(values,5126,f"VEC{values.shape[1]}")
            del doc["bufferViews"][doc["accessors"][idx]["bufferView"]]["target"]
            action["samplers"][channels[joint,kind]].update(input=clock,output=idx,interpolation="LINEAR")


def review_bundle(root):
    from task264_land_review_vat import LandVat
    import task264_review as studio
    import task269_review_inspect as inspect
    folder,meta,g,_,parts=studio.ship_meshes(KEY,root,WORK)
    cloth=list(inspect.seat_palettes(parts).values())
    # Approximate desktop tint; stock inspection replaces albedo outright,
    # while rim.wesl preserves the incoming woven luminance.
    for paints in cloth:
        for mat in paints.values():
            tree=mat.node_tree
            tint=next(n for n in tree.nodes if n.type=="MIX_RGB" and n.inputs[0].is_linked
                      and n.inputs[0].links[0].from_node.type=="MATH")
            shade=tree.nodes.new("ShaderNodeMapRange")
            shade.inputs[1].default_value=0.
            shade.inputs[2].default_value=.653
            shade.inputs[3].default_value=.68
            shade.inputs[4].default_value=1.32
            tree.links.new(tint.inputs[1].links[0].from_socket,shade.inputs[0])
            dye=tree.nodes.new("ShaderNodeVectorMath")
            dye.operation='SCALE'
            dye.inputs[0].default_value=tint.inputs[2].default_value[:3]
            tree.links.new(shade.outputs[0],dye.inputs["Scale"])
            tree.links.new(dye.outputs[0],tint.inputs[2])
    return LandVat(folder,meta,g),parts,cloth


def compare():
    """Decode both shipped atlases, preserving a common camera per pair."""
    from task264_land_review_vat import render,axes
    import task264_review as studio
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    rows=[review_bundle(path) for path in (WORK/"r9",STAGE)]
    for i,(direction,key,seat) in enumerate([
            ((-1.6,-.75,.6),("idle",0),0),
            ((-1.45,.82,.68),("walk",5),1),
            ((1.65,.99,.87),("idle",38),0)]):
        view=axes(direction)
        poses=[vat.pose(*key) for vat,_,_ in rows]
        frame=studio.measured_frame(poses,view,510,476)
        for r,(_,parts,cloth) in enumerate(rows):
            studio.add_pose(scene,parts,poses[r],cloth[seat],view,frame,(i*528+264,r*492+246),984)
    render(scene,WORK/"comparison.png",1584,984)


def proof():
    from task264_land_review_vat import render,axes
    import task264_review as studio
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    vat,parts,cloth=review_bundle(STAGE)
    for i,direction in enumerate([(-1.6,-.75,.6),(1.5,.75,.85),(-1.5,.7,.46),(1.6,-.75,.6)]):
        view=axes(direction)
        pose=vat.pose(*[("idle",0),("idle",0),("walk",5),("idle",52)][i])
        frame=studio.measured_frame([pose],view,540,500)
        studio.add_pose(scene,parts,pose,cloth[i//2],view,frame,(i%2*560+280,i//2*510+255),1020)
    render(scene,WORK/"proof.png",1120,1020)


def main():
    STAGE.mkdir(parents=True,exist_ok=True)
    dst=STAGE/(KEY+".glb")
    vat=STAGE/"vat"/KEY
    model,panels,mantle=build_mesh()
    breathe(model)
    raw=WORK/"cut.glb"
    model.write(raw)
    inlay(raw,dst,WORK)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _,old=original(KEY)
    durations={a["name"]:a["durationSeconds"] for a in old["clips"]}
    factory=partial(RiderSource,panels=panels,mantle=mantle,durations=durations)
    bake_vat(dst,vat,30,False,source_factory=factory)
    new=json.loads((vat/"vat.json").read_text("utf8"))
    assert new["sourceSha256"]==sha256(dst.read_bytes()).hexdigest()
    assert new["atlas"]["width"]==old["atlas"]["width"] and old["frames"]==new["frames"]
    assert new["atlas"]["height"]<=old["atlas"]["height"]
    assert new["gpuBytesRgba16PlusRg16"]<=old["gpuBytesRgba16PlusRg16"]
    assert [(a["name"],a["frameCount"]) for a in old["clips"]]==[(a["name"],a["frameCount"]) for a in new["clips"]]
    assert new["maxBakedPositionErrorMm"]<.1 and new["maxBakedNormalErrorDegrees"]<.1
    assert all(a["endpointPositionDeltaMm"]<.5 for a in new["clips"] if a["loopByDefault"])
    assert new["transitionSnapFromEndToStart"]["recoil"]["idle"]["maxMm"]<.08
    if "--proof" in sys.argv:
        proof()
    assets=WORK/"assets"
    (assets/"models/v2").mkdir(parents=True,exist_ok=True)
    shutil.copy2(dst,assets/"models/v2"/dst.name)
    shutil.copytree(vat,assets/"vat"/KEY,dirs_exist_ok=True)


if __name__=="__main__":
    if "--compare" in sys.argv:
        compare()
    else:
        main()
