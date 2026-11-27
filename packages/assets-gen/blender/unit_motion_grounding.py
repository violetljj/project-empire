"""Place the finished glTF boots/hooves on the floor between Blender's baked poses."""
import numpy as np


def accessor(asset, index):
    entry = asset.doc['accessors'][index]
    view = asset.doc['bufferViews'][entry['bufferView']]
    dtype = np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[entry['componentType']])
    size = {'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[entry['type']]
    values = np.ndarray((entry['count'],size),dtype,buffer=asset.view_bytes(entry['bufferView']),
                        offset=entry.get('byteOffset',0),strides=(view.get('byteStride',size*dtype.itemsize),dtype.itemsize))
    return values.astype(float)/np.iinfo(dtype).max if entry.get('normalized') else values


def evaluate(asset, sampler, t, is_rotation=False):
    keys = accessor(asset,sampler['input'])[:,0]
    values = accessor(asset,sampler['output']).astype(float)
    a = np.clip(np.searchsorted(keys,t,'right')-1,0,len(keys)-1)
    b = np.minimum(a+1,len(keys)-1)
    width = (keys[b]-keys[a])[:,None]
    u = np.clip((t-keys[a])[:,None]/np.maximum(width,1.e-12),0,1)
    mode = sampler.get('interpolation','LINEAR')
    if mode=='STEP':
        return values[a]
    if mode=='CUBICSPLINE':
        h = u*u*(3-2*u)
        result = ((1-h)*values[3*a+1]+h*values[3*b+1]+
                  width*u*(1-u)*((1-u)*values[3*a+2]-u*values[3*b]))
    elif not is_rotation:
        return (1-u)*values[a]+u*values[b]
    else:
        q,r = values[a],values[b]
        dot = np.sum(q*r,axis=1,keepdims=True)
        r = np.where(dot<0,-r,r)
        angle = np.arccos(np.clip(np.abs(dot),0,1))
        denom = np.maximum(np.sin(angle),1.e-12)
        result = np.where(angle<1.e-4,(1-u)*q+u*r,
                          (np.sin((1-u)*angle)*q+np.sin(u*angle)*r)/denom)
    return result/np.linalg.norm(result,axis=1,keepdims=True) if is_rotation else result


def transforms(node, curves, times, asset):
    if 'matrix' in node:
        return np.broadcast_to(np.array(node['matrix']).reshape(4,4).T,(len(times),4,4))
    def component(path, default):
        if path in curves:
            return evaluate(asset,curves[path],times,path=='rotation')
        return np.broadcast_to(node.get(path,default),(len(times),len(default)))
    x,y,z,w = component('rotation',(0,0,0,1)).T
    result = np.empty((len(times),4,4))
    result[:,0,0],result[:,0,1],result[:,0,2] = 1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)
    result[:,1,0],result[:,1,1],result[:,1,2] = 2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)
    result[:,2,0],result[:,2,1],result[:,2,2] = 2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)
    result[:,:3,:3] *= component('scale',(1,1,1))[:,None,:]
    result[:,:3,3] = component('translation',(0,0,0))
    result[:,3] = (0,0,0,1)
    return result


class Soles:
    def __init__(self, asset):
        self.asset = asset
        doc = asset.doc
        nodes = doc['nodes']
        self.root = next(i for i,n in enumerate(nodes) if n['name']=='Root')
        self.parents = {c:i for i,n in enumerate(nodes) for c in n.get('children',())}
        self.mounted = any(n['name']=='Withers' for n in nodes)
        feet = {leg+'.'+side+'.lower' for leg in ('Front','Hind') for side in ('L','R')} if self.mounted else {'Shin.L','Shin.R'}
        supports = {i for i,n in enumerate(nodes) if n['name'] in feet}
        self.parts = []
        for i,node in enumerate(nodes):
            if 'mesh' not in node:
                continue
            skin = doc['skins'][node['skin']] if 'skin' in node else None
            if not skin and self.parents.get(i) not in supports:
                continue
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                a = primitive['attributes']
                pos = accessor(asset,a['POSITION'])
                points = np.column_stack((pos,np.ones(len(pos))))
                if not skin:
                    self.parts.append((len(pos),[(i,slice(None),points)]))
                    continue
                joints = np.array(skin['joints'])[accessor(asset,a['JOINTS_0'])]
                weights = accessor(asset,a['WEIGHTS_0']).astype(float)
                selected = np.any(np.isin(joints,list(supports)) & (weights>.5),axis=1)
                if not selected.any():
                    continue
                joints,weights,points = joints[selected],weights[selected],points[selected]
                weights /= np.sum(weights,axis=1,keepdims=True)
                inverses = accessor(asset,skin['inverseBindMatrices']).reshape(-1,4,4)
                terms = []
                for index,joint in enumerate(skin['joints']):
                    rows,slots = np.nonzero((joints==joint)&(weights>0))
                    if rows.size:
                        # glTF stores matrices column-major; row vectors multiply their transpose.
                        terms.append((joint,rows,(points[rows] @ inverses[index])*weights[rows,slots,None]))
                self.parts.append((len(points),terms))
        if not self.parts:
            raise ValueError('No weighted boot or hoof vertices for grounding')

    def correction(self, curves, times, keep_flight):
        matrices = {}
        def world(i):
            if i not in matrices:
                local = transforms(self.asset.doc['nodes'][i],curves.get(i,{}),times,self.asset)
                matrices[i] = world(self.parents[i]) @ local if i in self.parents else local
            return matrices[i]
        floor = np.full(len(times),np.inf)
        for size,terms in self.parts:
            y = np.zeros((len(times),size))
            for joint,rows,local in terms:
                y[:,rows] += np.einsum('fi,vi->fv',world(joint)[:,1,:],local)
            np.minimum(floor,np.min(y,axis=1),out=floor)
        root_pose = curves[self.root]['translation']
        translation = evaluate(self.asset,root_pose,times)
        offset = np.zeros_like(translation)
        offset[:,1] = np.maximum(0.,-floor) if keep_flight else -floor
        if self.root in self.parents:
            offset = np.linalg.solve(world(self.parents[self.root])[:,:3,:3],offset[:,:,None])[:,:,0]
        return translation+offset


def plant_root_tracks(asset, kind, pool):
    soles = Soles(asset)
    actions = []
    for clip in asset.doc['animations']:
        name = clip['name']
        plant = kind!='trade_cart' and name in ('idle','attack','walk','gather','build') and not clip.get('extras',{}).get('m145Grounded')
        root_sampler = None
        if plant:
            curves = {}
            for channel in clip['channels']:
                node,path = channel['target']['node'],channel['target']['path']
                curves.setdefault(node,{})[path] = clip['samplers'][channel['sampler']]
            grids = [accessor(asset,s['input'])[:,0] for s in clip['samplers']]
            first,last = min(float(t[0]) for t in grids),max(float(t[-1]) for t in grids)
            # Keep all authored contact/hold knots, including times between 24 Hz frames.
            grid = np.linspace(first,last,round((last-first)*192)+1,dtype=np.float32)
            times = np.unique(np.concatenate((grid,*grids)))
            values = soles.correction(curves,times.astype(float),keep_flight=soles.mounted and name=='walk')
            root_sampler = {'input':pool.values(times[:,None].tolist(),'SCALAR'),
                            'output':pool.values(values.tolist(),'VEC3'),'interpolation':'LINEAR'}
        samplers,channels,transferred = [],[],{}
        for ch in clip['channels']:
            node,path = ch['target']['node'],ch['target']['path']
            old = ch['sampler']
            amended = root_sampler is not None and node==soles.root and path=='translation'
            key = old,amended
            if key not in transferred:
                transferred[key] = len(samplers)
                s = clip['samplers'][old]
                samplers.append(root_sampler if amended else dict(s,input=pool.copy(asset,s['input']),output=pool.copy(asset,s['output'])))
            channels.append(dict(ch,sampler=transferred[key]))
        output = dict(clip,samplers=samplers,channels=channels)
        if plant:
            output['extras'] = dict(clip.get('extras',{}),m145Grounded=1)
        actions.append(output)
    return pool.finish(asset,actions)
