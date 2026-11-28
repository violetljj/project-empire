"""A herring shoal and a turning mackerel school; the water surface lives in the client."""
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from pbr_craft import UV_NAME, painted_material


# Side elevations in the original concept sheets (source x, back y, belly y).
# Sample just inside the silhouette, excluding fins and the neutral studio backdrop.
FLANK = {
    'shore_fish': [(85,566,583),(130,544,605),(190,522,627),(320,490,645),
                   (530,473,652),(650,475,650),(760,485,643),(890,498,631),
                   (1000,518,611),(1100,532,592),(1180,540,580),(1220,546,575)],
    'deep_fish': [(105,582,602),(155,555,629),(240,528,654),(400,495,672),
                  (530,484,674),(650,486,667),(760,493,658),(890,509,639),
                  (1000,527,620),(1100,550,603),(1180,565,590),(1220,572,586)],
}

# Centre X/Y, relative depth, heading in degrees, and nose-to-tail length in metres.
SHOAL = ((-.42,.19,.022,17,.311),(-.20,.08,.003,16,.278),(-.03,-.02,.010,5,.303),
         (.19,-.09,-.008,-6,.247),(.43,-.05,.008,-20,.289),(-.19,.32,-.003,20,.263),
         (.08,.15,.019,7,.286),(.38,.19,0,-13,.259))
GYRE = ((-.395,.07,.004,70,.449),(-.18,.365,-.003,19,.397),(.20,.29,.005,-32,.424),
        (.42,.01,.001,-83,.385),(.20,-.315,-.004,-148,.414),(-.16,-.25,.003,160,.368))


def skin_material(name):
    source = Path(__file__).resolve().parents[1]/'concepts'/'m18_fish'/(name+'_concept.png')
    ref = bpy.data.images.load(str(source), check_existing=False)
    w,h = ref.size
    rgba = np.empty((h,w,4),np.float32)
    ref.pixels.foreach_get(rgba.ravel())
    bpy.data.images.remove(ref)
    size = 512
    v,u = (np.indices((size,size))+.5)/size
    # Rectify the painted flank so gill plates, stripes and both eyes follow the sculpt.
    landmarks = np.asarray(FLANK[name])
    t = np.clip((u-.015)/.80,0,1)
    x = landmarks[0,0]+t*(landmarks[-1,0]-landmarks[0,0])
    top,base = [np.interp(x,landmarks[:,0],landmarks[:,col]) for col in (1,2)]
    y = base+(top-base)*np.clip((v-.018)/.964,0,1)
    rgb = rgba[h-1-np.rint(y/1024*h).astype(int),np.rint(x/1536*w).astype(int),:3].copy()
    # Interleaved scallops produce a fine relief under the wet skin. The gill cover is smooth.
    row = v*34
    arc = np.cos(tau*(t*63+.5*(np.floor(row)%2)))
    ridge = np.exp(-((row%1-.50-.21*arc)/.11)**2)*np.clip((t-.15)*12,0,1)
    fin = u>.84
    ribs = .5+.5*np.cos(tau*(v*12+.35*t))
    fin_color = (.12,.20,.22) if name=='shore_fish' else (.080,.105,.125)
    rgb[fin] = ((.68+.42*ribs)[...,None]*np.array(fin_color))[fin]
    height = np.where(fin,.26*ribs,ridge)
    dy,dx = np.gradient(height)
    normal = np.stack((-.16*dx,-.14*dy,np.ones_like(dx)),axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    orm = np.stack((1-.03*height,np.where(fin,.39,.29+.075*(1-ridge)),np.zeros_like(u)),axis=-1)
    images = []
    for label,pixels in [('Albedo',rgb),('Normal',normal*.5+.5),('ORM',orm)]:
        img = bpy.data.images.new(name+' '+label,width=size,height=size,alpha=False,is_data=label!='Albedo')
        buf = np.ones((size,size,4),np.float32)
        buf[:,:,:3] = pixels
        img.pixels.foreach_set(buf.ravel())
        img.pack()
        images.append(img)
    mat = painted_material('Wet scales · '+name,images)
    tree = mat.node_tree
    bsdf = tree.nodes.get('Principled BSDF')
    albedo = next(node for node in tree.nodes if node.type=='TEX_IMAGE' and node.image==images[0])
    tree.links.new(albedo.outputs['Color'],bsdf.inputs['Base Color'])
    bsdf.inputs['Coat Weight'].default_value = .16
    bsdf.inputs['Coat Roughness'].default_value = .22
    return mat


def fish(form, faces, uv, groups, entry, phase, deep):
    x,y,depth,heading,length = entry
    start = len(form)
    sides = 16 if deep else 12
    # Nose, operculum, long flank, narrow caudal peduncle. Dimensions are fractions of length.
    outline = [(0,.002,.003),(.028,.019,.030),(.072,.038,.055),(.135,.053,.074),
               (.211,.064,.086),(.302,.068,.089),(.404,.066,.085),(.507,.057,.073),
               (.61,.044,.055),(.695,.031,.036),(.766,.019,.021),(.825,.010,.011)]
    def vertex(t,b,z,tex):
        form.append((t,b,z))
        uv.append(tex)
        return len(form)-1
    for t,width,height in outline:
        for j in range(sides):
            a = tau*j/sides
            vertex(t,width*cos(a),height*sin(a)+.012*sin(pi*t/.825),
                   (.015+.80*t/.825,.018+.964*(.5+.5*sin(a))))
    faces.append(tuple(reversed(range(start,start+sides))))
    for k in range(len(outline)-1):
        for j in range(sides):
            a,b = start+k*sides+j,start+k*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    last = start+(len(outline)-1)*sides
    faces.append(tuple(range(last,last+sides)))

    def fin(perimeter,thickness,hub=None):
        # Two slightly domed surfaces give a fine, visible edge to each swept fin.
        points = np.asarray(perimeter)
        mid = points.mean(axis=0) if hub is None else np.array(hub)
        rim = [vertex(*p,(.86+.11*i/len(points),.08+.83*i/len(points))) for i,p in enumerate(points)]
        for sign in (1,-1):
            pole = vertex(*(mid+sign*np.array(thickness)),(.92,.50))
            for i,a in enumerate(rim):
                b = rim[(i+1)%len(rim)]
                faces.append((a,b,pole) if sign==1 else (b,a,pole))
    fin([(.790,0,.013),(.873,0,.039),(.997,0,.092),(.947,0,.041),(.891,0,.001),
         (.952,0,-.042),(.992,0,-.083),(.868,0,-.037),(.790,0,-.011)],(0,.005,0),(.856,0,0))
    crest = .118 if deep else .144
    fin([(.340,0,.087),(.422,0,crest-.009),(.475,0,crest),(.454,0,.104),(.495,0,.083)],(0,.004,0))
    fin([(.620,0,-.043),(.685,0,-.063),(.711,0,-.058),(.680,0,-.026)],(0,.003,0))
    for side in (-1,1):
        fin([(.182,side*.053,-.013),(.216,side*.061,.005),(.318,side*.135,-.025),
             (.284,side*.113,-.031),(.204,side*.057,-.030)],(0,0,.003))
        fin([(.475,side*.039,-.051),(.565,side*.066,-.081),(.527,side*.044,-.049)],(0,0,.003))
    groups.append((start,len(form),x,y,depth,heading*pi/180,length,phase))


def pose(form,groups,stroke):
    points = []
    for first,end,x,y,z,yaw,length,phase in groups:
        for t,b,h in form[first:end]:
            # A travelling wave: small shoulder flex, broad alternating tail strokes.
            lateral = b+(.006+.077*t*t)*sin(tau*(.94*t-stroke)+phase)
            along = t-.46
            points.append(Vector((x+length*(along*cos(yaw)-lateral*sin(yaw)),
                                  y+length*(along*sin(yaw)+lateral*cos(yaw)),
                                  z+length*(h+.009*along*sin(phase)))))
    return points


def school(tuna):
    name = 'deep_fish' if tuna else 'shore_fish'
    form,faces,uv,groups = [],[],[],[]
    for i,entry in enumerate(GYRE if tuna else SHOAL):
        fish(form,faces,uv,groups,entry,1.37*i+.2,tuna)
    rest = pose(form,groups,0)
    lo,hi = (Vector([fn(p[j] for p in rest) for j in range(3)]) for fn in (min,max))
    origin = Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([p-origin for p in rest],[],faces)
    mesh.update()
    layer = mesh.uv_layers.new(name=UV_NAME)
    for poly in mesh.polygons:
        poly.use_smooth = True
        for idx in poly.loop_indices:
            layer.data[idx].uv = uv[mesh.loops[idx].vertex_index]
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(skin_material(name))
    # One mesh and one material for the entire shoal. Individual stroke phases are baked into the shapes.
    obj.shape_key_add(name='Basis')
    period = 32 if tuna else 24
    for i in (1,2,3):
        key = obj.shape_key_add(name=f'Swim {i}')
        for v,p in zip(key.data,pose(form,groups,i/4)):
            v.co = p-origin
        for j in range(5):
            key.value = float(j==i)
            key.keyframe_insert(data_path='value',frame=1+j*period//4)
    mesh.shape_keys.animation_data.action.name = 'idle'
    bpy.context.scene.render.fps = 24
    bpy.context.scene.frame_set(1)
    return obj
