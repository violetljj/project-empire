"""Register each animal's approved side elevation to its 3-D hide and running limbs."""

from functools import lru_cache
from math import sin
from pathlib import Path

import bpy
import numpy as np

from common_utils import make_pbr_material
from pbr_craft import UV_NAME, painted_material, swatch


# Bind-pose Y, lateral-image X, withers/dorsum pixel, belly/chin pixel.
# End sections stay just within the coat so UV filtering never brings in the
# neutral backdrop. Feet and lion mane have their own local projections.
STUDIES = {
    'wild_boar': [
        (-.704,106,265,285),(-.62,145,228,285),(-.53,183,185,274),(-.46,222,139,271),
        (-.37,263,95,278),(-.29,300,64,276),(-.16,365,43,290),(-.02,439,41,295),
        (.15,553,78,291),(.30,658,88,271),(.40,752,121,250),(.45,801,165,237)],
    'gray_wolf': [
        (-.682,221,115,123),(-.60,243,94,129),(-.529,270,69,133),(-.47,295,52,142),
        (-.405,324,55,166),(-.32,355,71,196),(-.23,388,91,236),(-.135,424,106,249),
        (.02,499,119,245),(.14,564,117,225),(.28,643,109,211),(.38,714,124,228),
        (.434,750,150,217)],
    'brown_bear': [
        (-.705,136,187,204),(-.642,163,161,214),(-.576,194,134,217),(-.51,230,109,225),
        (-.435,267,98,228),(-.344,300,84,241),(-.255,335,62,256),(-.15,385,43,268),
        (-.032,448,42,274),(.083,508,76,281),(.205,584,86,276),(.335,676,85,253),
        (.427,751,113,247),(.475,797,148,235)],
    'desert_lion': [
        (-.648,81,120,136),(-.606,98,107,147),(-.551,120,80,155),(-.496,150,73,160),
        (-.403,191,62,180),(-.307,256,74,224),(-.229,314,90,263),(-.133,365,116,274),
        (-.005,423,125,256),(.12,473,125,235),(.277,548,115,211),(.39,595,130,229),
        (.45,625,164,223)],
}
# Face registration uses the front orthographic view. Each line measures the
# muzzle center, eye separation and facial height of the actual specimen.
FACE = {'wild_boar':(535,721,.306,260,580), 'gray_wolf':(526,555,.427,275,440),
        'brown_bear':(496,649,.424,286,580), 'desert_lion':(422,566,.533,285,467)}
SHEET_DIR = Path(__file__).resolve().parents[1]/'concepts/m18_w2_frontier_wildlife'
WIDTH, HEIGHT = 840, 456


def interpolate(rows, y):
    for a,b in zip(rows,rows[1:]):
        if y<=b[0]:
            t=max(0,min(1,(y-a[0])/(b[0]-a[0])))
            return [l+(r-l)*t for l,r in zip(a[1:],b[1:])]
    return rows[-1][1:]


def map_coat(mesh, kind, body_chart, mane_range, tail_range):
    measured=STUDIES[kind]
    # The left part of the atlas holds the seamless frontal/lateral reprojection.
    # The right part keeps separate directional coordinates for ruff and tail.
    uv={i:(.72*u,v) for i,(u,v) in body_chart.items()}
    def side_lookup(x,y):
        return (.722+.278*x/WIDTH,1-y/HEIGHT)
    if kind=='desert_lion':
        collar=[(-.56,165,56,176),(-.50,179,38,209),(-.44,202,37,248),
                (-.37,227,41,270),(-.30,248,53,284),(-.24,277,65,276),(-.13,312,91,251)]
    else:
        collar=measured
    for idx in range(*mane_range):
        p=mesh.vertices[idx]
        xx,top,btm=interpolate(collar,p.y)
        if kind=='desert_lion':
            h=max(.05,min(.97,(p.z-.285)/.482))
        else:
            h=.97 if kind=='wild_boar' else max(.03,min(.96,(p.z-.22)/.45))
        uv[idx]=side_lookup(xx,btm+(top-btm)*h)
    # In the side view the wolf's brush descends diagonally. Use local lateral
    # thickness along the side of the brush and a continuous root-to-tip coordinate.
    if kind=='gray_wolf':
        lower=min(mesh.vertices[i].y for i in range(*tail_range))
        upper=max(mesh.vertices[i].y for i in range(*tail_range))
        for idx in range(*tail_range):
            p=mesh.vertices[idx]
            t=max(0,min(1,(p.y-lower)/(upper-lower)))
            uv[idx]=side_lookup(760+55*t+6*sin(14*p.z),218+143*t+6*sin(19*p.x))
    mesh.palette['study']=make_pbr_material('Reference coat pigment',(1,1,1,1))
    fur_names={'coat','sun','saddle','mane','mane_gold','mane_dark'}
    for i,face in enumerate(mesh.faces):
        if mesh.face_materials[i] in fur_names and all(v in uv for v in face):
            mesh.face_materials[i]='study'
    return uv


@lru_cache(maxsize=1)
def library_fur():
    return swatch('fur',1024)


def apply_coat(obj, kind, uv_chart, stations):
    size=1024
    source=bpy.data.images.load(str(SHEET_DIR/(kind+'_concept.png')),check_existing=False)
    try:
        source.colorspace_settings.name='Non-Color'
        w,h=source.size
        rgba=np.empty((h,w,4),np.float32)
        source.pixels.foreach_get(rgba.ravel())
        vv,uu=(np.indices((size,size),dtype=np.float32)+.5)/size
        def sample(x,y):
            ix=np.clip(x*w/1672,0,w-1).astype(int)
            iy=np.clip(y*h/941,0,h-1).astype(int)
            return rgba[h-1-iy,ix,:3]
        def ramp(value):
            t=np.clip(value,0,1)
            return t*t*(3-2*t)
        datum=np.asarray(STUDIES[kind])
        pos=datum[0,0]+(datum[-1,0]-datum[0,0])*np.minimum(1,uu/.72)
        sx=np.interp(pos,datum[:,0],datum[:,1])
        sy=np.interp(pos,datum[:,0],datum[:,3])*(1-vv)+np.interp(pos,datum[:,0],datum[:,2])*vv
        side=sample(sx,sy)
        body=np.array(stations)[::-1]
        width,belly,mid,back=[np.interp(pos,body[:,0],body[:,j]) for j in range(1,5)]
        height=2*vv-1
        z=mid+height*np.where(height<0,mid-belly,back-mid)
        cx,cy,base,scale_x,scale_z=FACE[kind]
        # Positive half of the frontal portrait is sampled symmetrically on each cheek.
        fx=cx+scale_x*width*np.sqrt(np.maximum(0,1-height**2))
        fy=cy-scale_z*(z-base)
        frontal=sample(fx,fy)
        face_end={'desert_lion':-.49,'gray_wolf':-.43,'brown_bear':-.46,'wild_boar':-.40}[kind]
        blend=ramp((face_end+.03-pos)/.095)
        ref=side*(1-blend[:,:,None])+frontal*blend[:,:,None]
        side_patch=sample(WIDTH*np.clip((uu-.722)/.278,0,1),HEIGHT*(1-vv))
        ref=np.where((uu>=.722)[:,:,None],side_patch,ref)
    finally:
        bpy.data.images.remove(source)
    albedo,normal,orm=library_fur()
    # The broad pigment comes from our animal study; microrelief, roughness and
    # concavity come from the 1024px photographic fur master. Keep natural fur soft.
    # Lift shadow values gently because the actual mesh also receives scene lighting.
    rgb=np.clip((ref**.90)*(.94+.08*albedo),0,1)
    slopes=(normal*2-1).copy()
    slopes[:,:,:2]*=.34
    slopes/=np.linalg.norm(slopes,axis=2,keepdims=True)
    maps=[]
    for role,pixels in zip(('Pelt','Normal','ORM'),(rgb,slopes*.5+.5,orm)):
        im=bpy.data.images.new(kind+' '+role,size,size,alpha=False,is_data=role!='Pelt')
        im.colorspace_settings.name='sRGB' if role=='Pelt' else 'Non-Color'
        packed=np.ones((size,size,4),np.float32)
        packed[:,:,:3]=pixels
        im.pixels.foreach_set(packed.ravel())
        im.pack()
        maps.append(im)
    geo=obj.data
    # finish_pbr kept the dedicated projection in a separate marked material slot.
    slot=geo.materials.find('Reference coat pigment')
    if slot<0:
        raise ValueError('Lost coat material slot')
    geo.materials[slot]=painted_material(kind+' registered guard hair',maps)
    uv=geo.uv_layers[UV_NAME].data
    for face in geo.polygons:
        if face.material_index==slot:
            face.use_smooth=True
            for loop,idx in zip(face.loop_indices,face.vertices):
                uv[loop].uv=uv_chart[idx]
