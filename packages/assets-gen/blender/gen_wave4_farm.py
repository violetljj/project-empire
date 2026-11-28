"""Ripe bread wheat on ridged loam, with a hand-cut headland and a gleaner's basket."""

from math import ceil, cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_landscape import chamfer_path, ground_loop, surface
from landscape_wheat import paint_headrows
from pbr_craft import GUTTER, UV_NAME, finish_pbr


PAINT = {
    'sod': ('514033','earth'), 'loam': ('634434','earth'), 'crumb': ('846445','earth'),
    'shadow': ('513d30','earth'), 'verge': ('777348','earth'),
    'green': ('8d9148','thatch'), 'leaf': ('a7a04c','thatch'), 'straw': ('cca34e','thatch'),
    'ochre': ('b78937','thatch'), 'rye': ('d3a54a','thatch'), 'honey': ('e3b552','thatch'),
    'sunlit': ('eed289','thatch'), 'silk': ('e9c67a','thatch'), 'rope': ('816042','rope'),
    'peeled': ('b99669','wood'), 'oak': ('806045','bark'), 'cut': ('cbac76','endgrain'),
    'grit': ('998a71','stone'), 'water': ('567a73','stone'), 'team': ('ffffff','team'),
    'willow': ('a47d4f','wood'), 'wicker': ('c9a06a','rope'),
}


def row_x(row,y):
    return -1.139 + row*.319 + .065*sin(2.0*y + row*.44) + .021*y


def loam(g):
    ground_loop(g,[(0,chamfer_path(0,0,2.79,2.79,.15)),
                   (.027,chamfer_path(0,0,2.84,2.84,.14)),
                   (.057,chamfer_path(0,0,2.79,2.79,.16))],
                ['sod']+['sod']*8+['crumb']*8+['loam'])
    # Furrow shoulders catch the light on one face. Their meander continues through the cut rows.
    for row in range(8):
        points, faces, colors = [], [], []
        for j in range(7):
            y=-1.29+j*.4275
            x=row_x(row,y)
            fade=.57 if j in (0,6) else 1
            for off,rise in ((-.151,0),(-.082,.037),(-.013,.059),(.065,.047),(.145,0)):
                points.append((x+off*fade,y,.058+rise*fade*(.89+.11*cos(row*4+j))))
        for j in range(6):
            for k,c in enumerate(('shadow','crumb','loam','loam')):
                a=5*j+k
                faces.append((a,a+1,a+6,a+5))
                colors.append(c)
        surface(g,points,faces,colors)


def breeze(x,y):
    return .5+.5*sin(3.7*y+2.25*x+.46*sin(2.1*x))


def stand_height(x,y):
    return .344+.084*breeze(x,y)+.017*cos(5.3*x-2.2*y)


def lower_foliage(g, row, start):
    # Each ribbon is the shaded volume beneath a line of ears. Its scalloped sides
    # end in overlapping pointed blades, letting daylight through the upper crop.
    pts, faces, tones = [], [], []
    for j in range(11):
        t=j/10
        y=start+(1.255-start)*t
        x=row_x(row,y)
        breadth=(.40 if j in (0,10) else 1)*(.111+.016*sin(8.1*y+row))
        z=stand_height(x,y)-.177
        for dx,level in ((-1,.092),(-.69,z*.86),(-.15,z+.016),(.42,z+.005),(1,.091)):
            pts.append((x+dx*breadth+.035*(level-.09)/.16,y,level))
        if j==10:
            continue
        for k,c in enumerate(('leaf','ochre','rye','straw')):
            a=5*j+k
            faces.append((a,a+1,a+6,a+5))
            tones.append(c)
    surface(g,pts,faces,tones)


def blades(g,root,tip,width):
    root,tip=Vector(root),Vector(tip)
    bend=root.lerp(tip,.58)+Vector((-.011,0,.022))
    along=tip-root
    w=Vector((-along.y,along.x,0)).normalized()*width
    surface(g,[root,bend+w,bend+Vector((.002,0,.007)),bend-w,tip],
            [(0,2,1),(1,2,4),(0,3,2),(2,3,4)],['leaf','straw','green','leaf'])


def ear(g,x,y,h,phase,bold):
    """Bent culm and a pointed head. Folded spikelets step alternately up the rachis."""
    bend=.046+.050*breeze(x,y)
    base=Vector((x,y,.100))
    neck=Vector((x+bend,y+.024,h-.090))
    axis=Vector((.041+.018*sin(phase),.015+.019*cos(phase),.085))
    ortho=Vector((cos(phase),sin(phase),0))
    # Turn each spikelet fan slightly out of the row, visible from both diagonals.
    ridge=Vector((-ortho.y,ortho.x,.11))*.013
    mid=base.lerp(neck,.58)-Vector((.009,0,0))
    off=ortho*.005
    if not bold:
        tip=neck+axis
        grume=neck+axis*.48
        pts=[base-off,base+off,neck,grume-ortho*.020,grume+ridge,
             grume+ortho*.018,tip,tip+axis*.17+ortho*.005]
        surface(g,pts,[(0,1,2),(2,4,3),(2,5,4),(3,4,6),(4,5,6),(4,7,6)],
                ['ochre','honey','rye','silk','honey','silk'])
        return
    surface(g,[base-off,base+off,mid+off*.89,mid-off*.89,neck+off*.62,neck-off*.62],
            [(0,1,2,3),(3,2,4,5)],['ochre','rye'])
    blades(g,mid,neck+ortho*.052-axis*.35,.014)
    levels=3
    centers=[neck+axis*j/levels for j in range(levels+1)]
    for j in range(levels):
        c,d=centers[j:j+2]
        for sign in (-1,1):
            width=.022*(1-.18*j/levels)
            barb=c+axis*.42+sign*ortho*width+Vector((.006,0,0))
            vein=c+(d-c)*.69+sign*ortho*(width*.33)+ridge
            points=[c,vein,barb,d]
            faces=[(0,2,1),(1,2,3)] if sign>0 else [(0,1,2),(1,3,2)]
            surface(g,points,faces,['honey' if sign>0 else 'rye','sunlit'])
    crest=centers[-1]
    for sign in (-1,1):
        start=crest-axis*.15
        tip=crest+axis*.23+ortho*(.016*sign)
        surface(g,[start-ortho*.002,start+ortho*.002,tip],[(0,1,2)],['silk'])


def wheat(g):
    rng=Random(3605)
    for row in range(8):
        start=(-1.225,-1.255,-1.212,-1.240,-1.181,-.767,-.590,-.487)[row]
        lower_foliage(g,row,start)
        count=round((1.24-start)/.144)
        for j in range(count):
            center=start+(j+.52)*(1.24-start)/count
            for side in (-1,1):
                y=center+side*.048+rng.uniform(-.027,.027)
                x=row_x(row,y)+side*rng.uniform(.037,.083)
                ear(g,x,y,stand_height(x,y)+rng.uniform(-.027,.019),rng.uniform(-pi,pi),side>0)
        if row>=5:
            for j in range(5):
                y=-1.20+j*.115
                if y>start-.05:
                    break
                x=row_x(row,y)
                for side in (-1,1):
                    pts=[(x+side*.038-.005,y,.096),(x+side*.038+.005,y,.097),
                         (x+side*.042+.006,y+.010,.132+rng.uniform(0,.026))]
                    surface(g,pts,[(0,1,2)],['ochre'])


def sheaf(g,x,y,size,lean):
    rows=[]
    for level,r in ((0,.137),(.13,.118),(.36,.063),(.42,.061),(.72,.082),(.91,.099),(1,.065)):
        pts=[]
        for k in range(8):
            a=k*tau/8+.1
            pts.append((x+lean*level+r*size*cos(a),y+.78*r*size*sin(a),
                        .062+size*(.324*level+.024*max(0,level-.6)*sin(a*3))))
        rows.append(pts)
    bands=[c for j in range(6) for c in (['rope']*8 if j==2 else
           [('rye','honey','straw','ochre','silk')[(j//4+k)%5] for k in range(8)])]
    g.rings(rows,['ochre']+bands+['silk'])


def basket(g,x,y):
    # Open split-willow basket. Alternating strips pass over and beneath the uprights.
    n=10
    def point(i,z,r):
        a=i*tau/n
        return (x+r*cos(a),y+.74*r*sin(a),.060+z)
    for j in range(5):
        rows=[]
        for z in (j*.034,j*.034+.031):
            rows.append([point(i,z,.124+z*.29+.005*(-1)**(i+j)) for i in range(n)])
        surface(g,rows[0]+rows[1],[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],
                ['willow' if j%2 else 'wicker']*n)
    for i in range(0,n,2):
        g.stick(point(i,0,.125),point(i,.171,.177),.012,'peeled')
    rows=[[point(i,z,r) for i in range(n)] for z,r in
          ((.160,.169),(.174,.180),(.181,.165),(.161,.153),(.018,.109))]
    for j,tone in enumerate(('wicker','peeled','willow','willow')):
        surface(g,rows[j]+rows[j+1],[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],[tone]*n)
    surface(g,rows[-1],[tuple(range(n))],['oak'])
    for i in range(6):
        a,b=i*pi/6,(i+1)*pi/6
        g.stick((x+.17*cos(a),y,.234+.124*sin(a)),(x+.17*cos(b),y,.234+.124*sin(b)),
                .023,'wicker',n=5)


def hurdle(g, start, end, bays, phase):
    """Split hazel weavers alternate around the same oak uprights on each course."""
    x,y=start
    dx,dy=end[0]-x,end[1]-y
    length=(dx*dx+dy*dy)**.5
    nx,ny=-dy/length,dx/length
    for i in range(bays+1):
        t=i/bays
        px,py=x+t*dx,y+t*dy
        h=.318+.034*cos(2.31*i+phase)
        g.stick((px,py,.061),(px+.018*nx,py+.018*ny,h),.041,'oak',.034,n=6)
        g.stick((px+.018*nx,py+.018*ny,h-.016),(px+.014*nx,py+.014*ny,h+.013),
                .035,'cut',.018,n=6)
    for k in range(7):
        rings=[]
        for j in range(bays*3+1):
            t=j/(bays*3)
            offset=(.019*cos(pi*j/3+k*pi)+.007*t)
            z=.106+k*.028+.006*sin(t*pi*3+phase)+.002*cos(k+t*14)
            px=x+t*dx+offset*nx
            py=y+t*dy+offset*ny
            rings.append([(px+.010*nx*cos(a*tau/5),py+.010*ny*cos(a*tau/5),
                           z+.012*sin(a*tau/5)) for a in range(5)])
        g.rings(rings,('willow','oak','peeled')[k%3])


def irrigation(g):
    """Thin raised stone cheeks follow a shallow clay-lined channel below the heads."""
    path=[(-1.32,-1.09),(-1.305,-.82),(-1.32,-.57),(-1.285,-.29),(-1.30,-.04)]
    for j,((x1,y1),(x2,y2)) in enumerate(zip(path,path[1:])):
        w=.039
        surface(g,[(x1-w,y1,.075),(x1+w,y1,.075),(x2+w,y2,.075),(x2-w,y2,.075)],
                [(0,1,2,3)],['water'])
        for k in range(3):
            t=(k+.5)/3
            x=x1+(x2-x1)*t
            y=y1+(y2-y1)*t
            for side in (-1,1):
                g.bevel_box(x+side*.050,y,.060,.044+.008*cos(k+j),
                            (y2-y1)/3-.003,.028+.013*(.5+.5*sin(3*j+k)), 'grit',.008)
    for y in (-.37,-.29):
        g.stick((-1.391,y,.116),(-1.218,y,.123),.027,'peeled',n=5)
    for j in range(5):
        g.bevel_box(-1.379+j*.035,-.328,.125,.035,.141,.017,'willow',.004)


def farm(g):
    loam(g)
    wheat(g)
    irrigation(g)
    hurdle(g,(-1.26,1.315),(.52,1.322),7,.35)
    hurdle(g,(.60,1.317),(1.30,1.308),3,1.23)
    hurdle(g,(1.32,.19),(1.32,1.265),4,.89)
    sheaf(g,.664,-1.003,1.05,-.020)
    sheaf(g,.854,-.856,.92,-.079)
    basket(g,1.090,-1.154)
    # A double-tailed dyed strip marks the entry beside the harvested headland.
    x,y=1.31,-.96
    g.stick((x,y,.065),(x-.025,y,.373),.046,'oak',.027,n=7)
    g.stick((x-.024,y,.354),(x-.025,y,.383),.031,'cut',.016,n=7)
    for j in range(2):
        pts=[(x-.022,y,.335-j*.009),(x-.065,y-.005,.334-j*.013),
             (x-.120,y-.022-j*.033,.303-j*.016),(x-.161+j*.013,y-.013-j*.03,.321-j*.028),
             (x-.153+j*.012,y-.015-j*.03,.293-j*.024),(x-.118,y-.024-j*.03,.275-j*.014),
             (x-.064,y-.008,.308-j*.012),(x-.022,y,.309-j*.009)]
        surface(g,pts,[(0,1,6,7),(1,2,5,6),(2,3,4,5)],['team']*3)


def fill_fine_stems(body):
    """Reuse the two free swatches for fine awns between the sculpted stalks."""
    material=body.data.materials[0]
    maps={n.image.name.rsplit(' ',1)[-1]:n for n in material.node_tree.nodes if n.type=='TEX_IMAGE'}
    base=maps['Albedo'].image
    size=base.size[0]
    kinds=len({profile for _,profile in PAINT.values()}-{'team'})
    cols=ceil(sqrt(kinds+2))
    cell=size//cols
    assert ceil(sqrt(kinds))==cols
    span=cell-2*GUTTER
    idx=np.rint(np.linspace(0,255,span)).astype(int)
    texels=paint_headrows()[::-1].astype(np.float32)/255
    uv_boxes=[]
    for role in ('Albedo','Normal','ORM'):
        im=maps[role].image
        pixels=np.empty((size,size,4),dtype=np.float32)
        im.pixels.foreach_get(pixels.ravel())
        for variant in range(2):
            k=kinds+variant
            x,y=k%cols*cell,k//cols*cell
            sample=texels[idx[:,None],256*variant+idx[None,:]].copy()
            if role=='Albedo':
                # The generated 8-bit atlas stores sRGB bytes, as does the source painting.
                uv_boxes.append(((x+GUTTER+.5)/size,(y+GUTTER+.5)/size,(span-1)/size))
            elif role=='Normal':
                dy,dx=np.gradient(sample[:,:,3])
                n=np.stack((-.32*dx,-.32*dy,np.ones_like(dx)),axis=2)
                sample[:,:,:3]=.5+.5*n/np.linalg.norm(n,axis=2,keepdims=True)
                sample[:,:,3]=1
            else:
                sample[:]=(.96,.90,0,1)
            pixels[y:y+cell,x:x+cell]=np.pad(sample,((GUTTER,GUTTER),(GUTTER,GUTTER),(0,0)),mode='edge')
        if role=='Albedo':
            im=bpy.data.images.new('Harvest field Albedo',width=size,height=size,alpha=True)
            im.colorspace_settings.name='sRGB'
            im.alpha_mode='STRAIGHT'
            maps[role].image=im
        im.pixels.foreach_set(pixels.ravel())
        im.pack()
    # The body stays opaque. Only the folded clumps use alpha testing, with the
    # same embedded albedo, tangent normals and ORM images as the kernel geometry.
    stems=material.copy()
    stems.name='PBR Wheat awns'
    nodes=stems.node_tree.nodes
    tex=next(n for n in nodes if n.type=='TEX_IMAGE' and n.image==maps['Albedo'].image)
    cutoff=nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.42
    stems.node_tree.links.new(tex.outputs['Alpha'],cutoff.inputs[0])
    stems.node_tree.links.new(cutoff.outputs[0],nodes['Principled BSDF'].inputs['Alpha'])
    stems.use_backface_culling=False
    verts,faces,uvs=[],[],[]
    rng=Random(141)
    for row in range(8):
        start=(-1.225,-1.255,-1.212,-1.240,-1.181,-.767,-.590,-.487)[row]
        count=ceil((1.24-start)/.213)
        for j in range(count):
            y=start+(j+.5)*(1.24-start)/count
            x=row_x(row,y)+rng.uniform(-.019,.019)
            for offset in (.25,1.41,2.54):
                a=offset+rng.uniform(-.27,.27)
                sx,sy=.188*cos(a),.192*sin(a)
                x0,y0,s=uv_boxes[rng.randrange(2)]
                i=len(verts)
                for t,w in ((0,.54),(1,1)):
                    for sign in (-1,1):
                        verts.append((x+t*(.050+.064*breeze(x,y))+sign*sx*w,y+.043*t+sign*sy*w,
                                      .079+t*(stand_height(x,y)-.074)))
                faces.append((i,i+1,i+3,i+2))
                uvs.extend([(x0,y0),(x0+s,y0),(x0+s,y0+s),(x0,y0+s)])
    mesh=bpy.data.meshes.new('Fine stems')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.materials.append(stems)
    uv=mesh.uv_layers.new(name=UV_NAME)
    tint=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
    for i,p in enumerate(uvs):
        uv.uv[i].vector=p
        v=.70 if i%4<2 else .99
        tint.data[i].color=(v,.99*v,.93*v,1)
    obj=bpy.data.objects.new('Wheat awns',mesh)
    bpy.context.collection.objects.link(obj)


def build():
    reset_scene()
    g=Joinery()
    farm(g)
    obj=g.object('Harvest wheat and willow basket',palette({k:v[0] for k,v in PAINT.items()}),ao=True)
    finish_pbr(obj,[PAINT[k][1] for k in g.materials])
    fill_fine_stems(obj)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(('farm',),only,key=str):
        build()
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
