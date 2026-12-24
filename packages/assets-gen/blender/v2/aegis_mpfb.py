"""Transfer the corresponded MPFB surfaces onto the fitted workwear and its VAT rig.

The three non-local villager IDs are only slots in a private casting scene.
No simulation definitions or original civilization files are changed.
"""
from pathlib import Path
import json
import sys
import bpy
import imbuf
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aegis_folk import ID, cut, bake_vat, ROOT
from aegis_folk_cloth import normal
from artisan_people import ramp
from aegis_proportion import Frame
from aegis_drape import LinenSource, panels, harness, placket, stitch
from functools import partial

WORK = ROOT.parent/'mpfb'
CAST = {
    'reed': ('east_asia', 0, -3., 0., -.002),
    'oak': ('steppe_nomad', 9, 1., 5., .002),
    'ash': ('desert_oasis', 24, 13., 0., .008),
}


class Fit:
    def __init__(self, key, meshes):
        self.key = key
        self.hat = {'reed':'bare', 'oak':'wool', 'ash':'straw'}[key]
        slot, self.beard, stoop, width, knee = CAST[key]
        self.id = 'v2_villager_'+slot
        self.posture = dict(stoop=stoop, load_width=width, knee_flex=knee)
        self.posture['carriage'] = {'reed':.86,'oak':-.42,'ash':-1.}[key]
        self.body = meshes['body']
        self.source = meshes['reference']
        self.target = meshes[key]
        h = self.source[self.body,1].max()
        height = self.target[self.body,1].max()
        self.frame = Frame(meshes,key,height)
        self.posture['frame'] = self.frame
        self.scale = height / h
        self.a = self.source[self.body]/h
        self.b = self.target[self.body]/height
        self.eye = meshes['joint-l-eye']
        self.elbow = meshes['joint-l-elbow']
        self.shoulder = meshes['joint-l-shoulder']
        self.measure = dict(height_m=float(height), scale=float(self.scale), slot=self.id)

    def section(self, level, width):
        # Always sample the SAME vertices, not a different set every time the
        # belly grows or the shoulder lifts. Never include a hanging arm.
        mask = (abs(self.a[:,1]-level)<.019)&(abs(self.a[:,0])<width)
        before, after = (np.ptp(p[mask],axis=0)[[0,2]] for p in (self.a,self.b))
        return after/before

    def girth(self):
        # Use the radius perpendicular to the upper arm, not its A-pose span.
        def distances(body):
            s,e = (body[ids].mean(0) for ids in (self.shoulder,self.elbow))
            v = body[self.body]-s
            axis = e-s
            t = (v@axis)/(axis@axis)
            return t,np.linalg.norm(v-t[:,None]*axis,axis=1)/body[self.body,1].max()
        t,r = distances(self.source)
        mask = (t>.31)&(t<.66)&(r<.046)
        return np.median(distances(self.target)[1][mask])/np.median(r[mask])

    def face(self, points):
        # Local Gaussian transfer over matching HM08 surface samples; register
        # at the midpoint between the eyes. Keep the old UVs and blink lines.
        def registered(body):
            eye = body[self.eye].mean(0)
            eye[0] = 0
            return (body[self.body]-eye) / body[self.body,1].max() * 710
        ref, dst = registered(self.source),registered(self.target)
        region = (ref[:,1]>-51)&(ref[:,1]<32)&(ref[:,2]>-45)
        ref, dst = ref[region],dst[region]
        work = points - [-1,647,38]
        delta = np.zeros_like(points)
        for start in range(0,len(points),100):
            xyz = work[start:start+100]
            d2 = np.sum((xyz[:,None]-ref[None])**2,axis=2)
            weights = np.exp(-(d2-d2.min(1)[:,None])/100.)
            delta[start:start+100] = weights@(dst-ref)/weights.sum(1)[:,None]
        fade = ramp(points[:,1],586,609)*(1-ramp(points[:,1],654,687))
        fade *= ramp(points[:,2],-15,12)
        return points + np.clip(delta,-6,6)*fade[:,None]

    def shape(self,p,arm,tool):
        levels = ((250,.43,.16),(335,.54,.125),(406,.61,.115),(449,.66,.115),
                  (502,.738,.113),(534,.785,.125),(566,.84,.14),(597,.88,.055))
        ratios = np.array([self.section(h,w) for _,h,w in levels])
        sleeve = float(self.girth())
        self.measure.update(waist=ratios[2].tolist(),chest=ratios[4].tolist(),arm=sleeve)
        coords = [i for i,_,_ in levels]
        # Smooth the changes at seam lines and make room for the sack and
        # belt. Limit distortion where a fixed wrist or a boot is attached.
        ratios = np.clip(1+(ratios-1)*1.28,.80,1.31)
        def deform(points):
            x,y,z = points.T
            q = points.copy()
            blend = ramp(y,118,243)*(1-ramp(y,565,608))*(~tool)
            mix = ramp(y,383,478)*arm
            for channel,component,origin in [(0,0,0),(2,1,-9)]:
                factor = np.interp(y,coords,ratios[:,component])-1
                # Maintain shoulder continuity while filling out the sleeve.
                change = factor*(points[:,channel]-origin)
                centre = np.sign(x)*np.interp(y,[380,445,537],[164,125,83]) if channel==0 else -13
                sleeve_shape = (np.clip(sleeve,.84,1.26)-1)*(points[:,channel]-centre)
                change = change*(1-mix*.58)+mix*.58*sleeve_shape
                q[:,channel] += change*blend*np.where(arm,ramp(y,373,440),1.)
            # Hat is the same pattern; how it is worn is personal.
            if self.hat=='straw':
                brim = ramp(np.hypot(x+3,z+8),52,94)*ramp(y,616,643)
                q[:,1] += brim*(-.11*x+.06*z)
                q[:,0] += brim*.11*x
                q[:,2] += brim*.11*z
            return q
        q = deform(p)
        head = (p[:,1]>585)&(p[:,1]<688)&(abs(p[:,0])<50)&(~tool)
        q[head] = self.face(q[head])
        return q

    def pigment(self,g,folder):
        # Pigment is UV-local: grizzled hair, tanned skin, handled straw.
        image = next(x for x in g.document['images'] if x['name'].endswith('base'))
        path = folder/'weather.png'
        path.write_bytes(g.view(image['bufferView']))
        buf = imbuf.load(str(path))
        try:
            with buf.with_buffer(write=True) as view:
                rgb = np.asarray(view)[::-1,:,:3]
                # Dye by pattern piece; favour faded highlights on creases.
                dye = {'reed':[1.07,1.065,1.03], 'oak':[.51,.65,.74], 'ash':[.8,.67,.56]}[self.key]
                for area in (np.s_[804:957,166:319,:], np.s_[1263:1416,:153,:]):
                    cloth = rgb[area].astype(float)
                    rgb[area] = np.clip(cloth*dye + np.maximum(cloth-153,0)*.19,0,255)
                if self.hat=='wool':
                    yy,xx = np.mgrid[:270,:213]
                    nap = np.sin(.23*xx+.046*yy)*7+np.cos(.145*xx-.052*yy)*5
                    nap += np.random.default_rng(812).normal(0,6,nap.shape)
                    nap -= 25*np.exp(-((yy-158)/9.)**2)+11*np.exp(-((yy-212)/2.)**2)
                    rgb[1440:1710,352:565] = np.clip(nap[:,:,None]+[109,55,37],0,255)
                else:
                    rgb[1440:1710,352:565] = rgb[1440:1710,352:565]*[.94,.94,.97]
                tan = {'reed':[1.06,1.075,1.07],'oak':[.9,.81,.76],'ash':[.96,.97,.98]}[self.key]
                for area in (np.s_[:800,:,:],np.s_[1520:1536,575:591,:]):
                    rgb[area] = np.clip(rgb[area]*tan,0,255)
                if self.beard or self.hat=='bare':
                    yy,xx = np.mgrid[:146,:160]
                    hair = (np.cos(.7*xx+.06*yy)+np.sin(1.8*xx-.02*yy))*9
                    hair += np.random.default_rng(29).normal(0,6,hair.shape)
                    colour = {'ash':(122,114,100),'oak':(58,35,23),'reed':(104,63,35)}[self.key]
                    hair += (108-yy)*.18
                    rgb[965:1111,:160] = np.clip(hair[:,:,None]+colour,0,255)
            imbuf.write(buf,filepath=str(path))
        finally:
            buf.free()
        offset = g.source_views[image['bufferView']]['byteOffset']
        old = (g.source_views[image['bufferView']]['byteLength']+3)&~3
        data = path.read_bytes()
        g.document['bufferViews'][image['bufferView']]['byteLength'] = len(data)
        data += bytes(-len(data)%4)
        g.binary[offset:offset+old] = data
        for v in g.document['bufferViews']:
            if v.get('byteOffset',0)>offset:
                v['byteOffset'] += len(data)-old

    def apply(self,g,folder):
        doc = g.document
        part = doc['meshes'][0]['primitives'][0]
        a = part['attributes']
        joints = g.array(a['JOINTS_0'])
        weights = g.array(a['WEIGHTS_0'])
        indices = doc['skins'][0]['joints']
        bones = np.array([doc['nodes'][i]['name'] for i in indices])
        dominant = bones[joints[np.arange(len(joints)),weights.argmax(1)]]
        arm = np.array([n.startswith(('Arm.','Fore.','Hand.','Thumb.','Fingers.')) for n in dominant])
        p = g.array(a['POSITION']).astype(float)*1000
        q = self.shape(p,arm,dominant=='WorkTool')
        q = self.frame.fit_panels(p,q,dominant,g.array(a['TEXCOORD_0']))
        tri = g.array(part['indices']).reshape(-1,3)
        # Rotate split vertex normals by the change of the local surface.
        # This preserves the baked shading edges around the eyes and boots.
        def directions(points):
            v0,v1,v2 = points[tri].transpose(1,0,2)
            face = normal(np.cross(v1-v0,v2-v0))
            out = np.zeros_like(points)
            for ids in tri.T:
                np.add.at(out,ids,face)
            return normal(out)
        self.layout=panels(g.array(a['TEXCOORD_0']))
        shirt,_,strap=self.layout
        stitch(q,directions(q),strap,harness(shirt),placket(shirt),1.)
        n0,n1 = directions(p),directions(q)
        cross = np.cross(n0,n1)
        def rotate(v):
            c = np.cross(cross,v)
            return normal(v+c+np.cross(cross,c)/np.maximum(.15,1+(n0*n1).sum(1)[:,None]))
        def write(index,values):
            acc = g.source_accessors[index]
            view = g.source_views[acc['bufferView']]
            assert 'byteStride' not in view and acc['componentType']==5126
            start = view.get('byteOffset',0)+acc.get('byteOffset',0)
            payload = values.astype('<f4')
            g.binary[start:start+payload.nbytes] = payload.tobytes()
            if 'min' in acc:
                acc.update(min=payload.min(0).tolist(),max=payload.max(0).tolist())
        write(a['POSITION'],q*.001*self.scale)
        write(a['NORMAL'],rotate(g.array(a['NORMAL'])))
        tangent = g.array(a['TANGENT']).copy()
        tangent[:,:3] = rotate(tangent[:,:3])
        write(a['TANGENT'],tangent)
        # Scale both coordinate spaces together: inverse binds, rest bones and
        # every keyed translation. No scale transform is left on the GLB root.
        self.frame.retarget(g,write,self.scale)
        for node in doc['nodes']:
            if node.get('name')==ID:
                # A tailored root opts out of the generic fixed-height dye
                # and stance mask, which cuts across the scaled leather belt.
                node['name'] = 'Hearthford_Workshirt_'+self.key
        self.pigment(g,folder)
        self.measure.update(triangles=len(tri),vertices=len(p))
        if len(tri)>6000:
            print(f"[art-review] {len(tri)} triangles vs 6000 reference")
        assert np.isfinite(q).all()


def make(key,meshes):
    fit = Fit(key,meshes)
    folder = WORK/key
    author = folder/'desktop'
    author.mkdir(exist_ok=True,parents=True)
    g = cut(folder,fit)
    path = author/(fit.id+'.glb')
    g.write(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.threads_mode,bpy.context.scene.render.threads = 'FIXED',4
    doc=g.document
    durations={c['name']:max(doc['accessors'][s['input']]['max'][0] for s in c['samplers'])
               for c in doc['animations']}
    sampler=partial(LinenSource,layout=fit.layout,scale=fit.scale,durations=durations)
    bake_vat(path,author/'vat'/fit.id,30,False,source_factory=sampler)
    meta = json.loads((author/'vat'/fit.id/'vat.json').read_text('utf8'))
    assert meta['frames']==318 and meta['gpuBytesRgba16PlusRg16']==31260672
    fit.measure['sha256'] = meta['sourceSha256']
    (folder/'metrics.json').write_text(json.dumps(fit.measure,indent=2))
    print('FIT',key,fit.measure,flush=True)


if __name__=='__main__':
    with np.load(WORK/'bodies.npz') as meshes:
        for key in (sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else CAST):
            make(key,meshes)
