"""Natural mineral outcrops and a ripe medieval grainfield."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import imbuf
import numpy as np
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_landscape import surface
from pbr_craft import UV_NAME, atlas_images, finish_pbr, painted_material
from wilds_paint import texture_image


FIELD_PAINTS = {
    'tilth':('856345','earth'), 'loam':('725239','earth'), 'crumb':('96714d','earth'),
    'verge':('939157','earth'), 'grass':('8d9054','leaf'), 'blade':('a7a164','leaf'),
    'culm':('c2a553','thatch'), 'rye':('ddb25b','thatch'), 'kernel':('dfac4b','thatch'),
    'glume':('f2cf80','thatch'), 'shade':('b68237','thatch'), 'straw':('edcd82','thatch'),
    'rope':('986f43','rope'), 'bark':('8c7758','bark'), 'split':('bcaa86','wood'),
}


def wind(x,y):
    return .5+.5*sin(2.9*y+2.1*x+.5*sin(1.7*x-1.3*y))


def row_center(row,y):
    return -1.052+.411*row+.044*sin(y*2.7+.36*row)+.018*y


def field_ground(g):
    rng=Random(1064)
    verts,faces,tags=[],[],[]
    nx,ny=33,13
    for j in range(ny):
        y0=2.82*j/(ny-1)-1.41
        for i in range(nx):
            x0=2.82*i/(nx-1)-1.41
            # A pinched corner and worn scallops give the ploughland a feather edge.
            u,v=x0/1.41,y0/1.41
            x=x0-u**7*(.052*(1-cos(11*v))+.12*abs(v)**5)
            y=y0-v**7*(.041*(1-cos(14*u))+.10*abs(u)**5)
            edge=min(i,nx-1-i,j,ny-1-j,2)/2
            crest=.5+.5*cos(tau*(x-row_center(0,y))/.411)
            z=edge*(.012+.032*crest+.003*sin(15*y+2*x))
            verts.append((x,y,z))
            if i and j:
                n=j*nx+i
                faces.append((n-nx-1,n-nx,n,n-1))
                tags.append('tilth')
    surface(g,verts,faces,tags)
    for i in range(144):
        side=i%4
        t=rng.uniform(-1.19,1.19)
        r=rng.uniform(1.255,1.337)-.08*(abs(t)/1.2)**5
        x,y=((t,r),(r,t),(t,-r),(-r,t))[side]
        for angle in (rng.random()*tau,rng.random()*tau):
            dx,dy=.038*cos(angle),.038*sin(angle)
            surface(g,[(x,y,.006),(x+dx-dy*.12,y+dy+dx*.12,.031),
                       (x+1.8*dx,y+1.8*dy,.046),(x+dx+dy*.12,y+dy-dx*.12,.031)],
                    [(0,1,2,3)],[rng.choice(('grass','verge','blade'))])


def hand_cut_ear(g,root,height,sway,theta):
    """A bowed culm and a heavy ear, with paired chaff and fine terminal awns."""
    root=Vector(root)
    ahead=Vector((cos(theta),sin(theta),0))
    across=Vector((-ahead.y,ahead.x,0))
    up=Vector((0,0,1))
    middle=root+up*height*.60+ahead*sway*.18
    neck=root+up*height+ahead*sway
    tip=neck+ahead*(.087*height/.50)-up*.026
    surface(g,[root-across*.004,root+across*.004,middle-across*.004,middle+across*.004,
               neck-across*.0024,neck+across*.0024],[(0,1,3,2),(2,3,5,4)],['culm','rye'])
    centre=neck.lerp(tip,.46)+up*.012
    wing=across*.011
    pts=[neck,centre-wing,centre+up*.010,centre+wing,centre-up*.008,tip]
    sides=[(0,1,2),(0,2,3),(0,3,4),(0,4,1),(1,5,2),(2,5,3),(3,5,4),(4,5,1)]
    surface(g,pts,sides,['kernel','glume','shade','kernel','rye','glume','shade','kernel'])
    for i in range(3):
        mid=neck.lerp(tip,.22+.22*i)+up*.005
        for sign in (-1,1):
            wing=sign*across
            hook=mid+wing*.013+ahead*.012+up*.006
            surface(g,[mid-ahead*.012,mid+up*.007,hook,hook+ahead*.020+wing*.003],
                    [(0,2,1),(1,2,3)],['glume' if sign>0 else 'kernel','straw'])


def harvest_stook(g):
    rng=Random(864)
    x,y=.85,-1.02
    rings=[]
    for t,r,z in ((0,.143,.021),(.30,.078,.163),(.43,.050,.216),(.78,.073,.280),(1,.067,.307)):
        rings.append([(x+.032*t+r*(1+.08*sin(5*a))*cos(a),y+r*.85*sin(a),z+.009*t*sin(4*a))
                      for a in [tau*j/14 for j in range(14)]])
    tags=['straw']+[('rye','straw','shade','kernel','straw','culm','rye')[j%7]
                    for _ in range(4) for j in range(14)]+['rye']
    g.rings(rings,tags)
    for i in range(3):
        z=.207+i*.009
        g.pillar(x+.014,y,z,.056,.055,.008,'rope',12)
    for j in range(27):
        a=tau*j/27+.05
        lower=(x+.149*cos(a),y+.125*sin(a),.017)
        waist=(x+.015+.054*cos(a),y+.048*sin(a),.207)
        g.stick(lower,waist,.007,'straw' if j%3 else 'culm',n=3)
        hand_cut_ear(g,(x+.021+.044*cos(a),y+.036*sin(a),.225),
                     rng.uniform(.18,.30),rng.uniform(.061,.103),a)
    for x0,z in ((-1.22,.280),(-.60,.245)):
        g.stick((x0,-1.255,.008),(x0+.019,-1.23,z),.042,'bark',end_width=.035,n=6)
    g.stick((-1.25,-1.225,.174),(-.551,-1.221,.148),.034,'split',n=6)


def wheat_brush():
    """Paint separate bent culms, glumes and awns using the reference's honey palette."""
    src=Path(__file__).resolve().parents[1]/'concepts/farm_concept.png'
    image=imbuf.load(str(src))
    with image.with_buffer() as buf:
        art=np.asarray(buf)[::-1,:,:3].copy()
    image.free()
    size=256
    canvas=np.zeros((size,size*4,4),np.uint8)
    canvas[:,:,:3]=[215,178,89]
    rng=Random(1764)
    for k in range(4):
        patch=canvas[:,k*size:(k+1)*size]
        def stroke(a,b,ra,rb,colour):
            # A tapered brush capsule, clipped to its small pixel window.
            a,b=np.asarray(a),np.asarray(b)
            lo=np.maximum(0,np.floor(np.minimum(a,b)-max(ra,rb)-1).astype(int))
            hi=np.minimum(size,np.ceil(np.maximum(a,b)+max(ra,rb)+1).astype(int))
            if (hi<=lo).any(): return
            yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
            axis=b-a
            t=np.clip(((xx-a[0])*axis[0]+(yy-a[1])*axis[1])/max(.001,axis@axis),0,1)
            dist=np.hypot(xx-a[0]-axis[0]*t,yy-a[1]-axis[1]*t)
            coverage=np.clip(.65+ra+(rb-ra)*t-dist,0,1)
            pix=patch[lo[1]:hi[1],lo[0]:hi[0]]
            pix[:,:,:3]=pix[:,:,:3]*(1-coverage[:,:,None])+colour*coverage[:,:,None]
            pix[:,:,3]=np.maximum(pix[:,:,3],coverage*255)
        for stalk in range(14):
            # Roots converge, the heads fan out. Air between stems stays transparent.
            f=(stalk+.5)/14
            base=np.array([51+142*f+rng.uniform(-10,10),-3])
            crown=np.array([11+193*f+rng.uniform(-9,9),rng.uniform(154,222)])
            elbow=base*.48+crown*.52+[-rng.uniform(8,17),10]
            stem=np.array([rng.uniform(164,198),rng.uniform(153,177),rng.uniform(81,103)])
            straw=np.array([225,191,109])
            stroke(base,elbow,1.5,1.3,stem); stroke(elbow,crown,1.3,.9,straw)
            for side in (-1,1):
                start=.62*elbow+.38*(base if side<0 else crown)
                mid=start+np.array([rng.uniform(8,17)*side,rng.uniform(12,28)])
                leaf=mid+np.array([rng.uniform(8,22)*side,rng.uniform(0,13)])
                stroke(start,mid,.7,2.25,stem+[9,8,-4]); stroke(mid,leaf,2.25,.13,stem+[19,13,0])
            # Alternating plump spikelet pairs follow the sagging rachis of each ear.
            length=rng.uniform(23,39)
            rise=rng.uniform(9,25)
            sample=art[rng.randrange(124,170),rng.randrange(1050,1440)].astype(float)
            pig=np.clip(.26*sample+.74*np.array([242,190,88]),[207,147,59],[255,211,120])
            for j in range(8):
                t=j/8
                c=crown+np.array([length*t,rise*sin(t*pi*.80)])
                tangent=np.array([length,rise*pi*.80*cos(t*pi*.80)])
                tangent/=np.linalg.norm(tangent)
                perp=np.array([-tangent[1],tangent[0]])
                for sign in (-1,1):
                    hook=c+tangent*4+sign*perp*(3.8*(1-.62*t))
                    tone=np.clip(pig+(9 if sign==1 else -15),0,255)
                    stroke(c-tangent*2,hook,2.05*(1-.45*t),.72,tone)
                    end=hook+tangent*(7+5*t)+sign*perp*2.7
                    stroke(hook,end,.63,.15,np.array([255,220,141]))
    mat=make_pbr_material('Bread wheat ears and awns',(1,1,1,1),roughness=.84)
    nodes,links=mat.node_tree.nodes,mat.node_tree.links
    shader=nodes['Principled BSDF']
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=texture_image('Ripe grain study',canvas)
    tex.extension='EXTEND'
    links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    # Backlit straw transmits a small amount of its honey colour through the awns.
    links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
    shader.inputs['Emission Strength'].default_value=.12
    mask=nodes.new('ShaderNodeMath')
    mask.operation='GREATER_THAN'
    mask.inputs[1].default_value=.47
    links.new(tex.outputs['Alpha'],mask.inputs[0])
    links.new(mask.outputs[0],shader.inputs['Alpha'])
    mat.use_backface_culling=False
    return mat


def wheat_field():
    rng=Random(2064)
    verts,faces,uvs=[],[],[]
    seed_heads=Joinery()
    for row in range(6):
        start=-1.095 if row<4 else -.576
        end=1.107
        count=round((end-start)/.163)
        for j in range(count+1):
            y=start+(end-start)*j/count+rng.uniform(-.015,.015)
            x=row_center(row,y)
            gust=wind(x,y)
            h=.454+.149*gust+.034*sin(5*y-row*.63)
            # Three non-coplanar folded fans per tuft. The last segment droops
            # outward, so the gameplay view sees both the ear backs and fronts.
            for blade in range(3):
                a=.12+blade*pi/3+.41*sin(j*2.39+row)+rng.uniform(-.28,.28)
                reach=.286+rng.uniform(-.021,.020)
                half=Vector((cos(a)*reach,sin(a)*reach,0))
                cx,cy=x+rng.uniform(-.050,.050),y+rng.uniform(-.020,.020)
                top=h+rng.uniform(-.028,.025)
                patch=(j+2*row+blade)%4
                k=len(verts)
                for z,span,lean,v in ((.031,.45,0,.008),(.52*top,.75,.021,.42),
                                      (.88*top,1.05,.078,.72),(top,1.10,.133,.89),
                                      (top-.045,1.12,.207,.992)):
                    for sign in (-1,1):
                        px=cx+sign*span*half.x+lean*(.60+.39*gust)
                        py=cy+sign*span*half.y+lean*.28
                        px=min(1.298,max(-1.298,px))
                        if py<-.796 and px>.435:
                            if row<=3: px=min(px,.435)
                            else: py=max(py,-.795)
                        py=min(1.298,max(-1.298,py))
                        verts.append((px,py,z))
                        uvs.append(((patch+(.003 if sign==-1 else .997))/4,v))
                for n in range(k,k+8,2):
                    faces.append((n,n+1,n+3,n+2))
            hand_cut_ear(seed_heads,(x+.016,y,.034),h-.018,rng.uniform(.078,.113),
                         rng.uniform(.07,.50))
    mesh=bpy.data.meshes.new('Wheat ears in six drill rows')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.materials.append(wheat_brush())
    uv=mesh.uv_layers.new(name='Grain study')
    for loop in mesh.loops:
        uv.data[loop.index].uv=uvs[loop.vertex_index]
    obj=bpy.data.objects.new('Wheat swells',mesh)
    bpy.context.collection.objects.link(obj)
    return seed_heads


def build_farm():
    soil,stook=Joinery(),Joinery()
    field_ground(soil)
    harvest_stook(stook)
    wheat=wheat_field()
    paints=palette({k:v[0] for k,v in FIELD_PAINTS.items()})
    for g,name in ((soil,'Furrows and meadow'),(stook,'Tied stook and coppice rail'),(wheat,'Wheat spikelets')):
        obj=g.object(name,paints,ao=True)
        if g is soil:
            # Evaluate the headland blend at shared vertices; a continuous glaze
            # crosses the furrow mesh instead of tinting its individual rectangles.
            attr=obj.data.color_attributes['Pigment']
            tones=[np.array(paints[t][1][:3]) for t in ('loam','crumb','verge')]
            for face,tag in zip(obj.data.polygons,g.materials):
                if tag!='tilth': continue
                for loop_id in face.loop_indices:
                    x,y,z=obj.data.vertices[obj.data.loops[loop_id].vertex_index].co
                    distance=max(abs(x),abs(y))+.38*max(0,min(abs(x),abs(y))-1.02)
                    verge=np.clip((distance-1.14+.045*sin(9*x+8*y))/.23,0,1)
                    lift=np.clip(z/.055+.09*sin(6*x-11*y),0,1)
                    pigment=(tones[0]*(1-lift)+tones[1]*lift)*(1-verge)+tones[2]*verge
                    attr.data[loop_id].color=(*pigment,1)
        finish_pbr(obj,[FIELD_PAINTS[tag][1] for tag in g.materials])


# Native mineral outcrops are built in local strike/dip coordinates. Each harvest
# stage has a complete exterior, including the surfaces revealed by the previous cut.
ROCK_PAINT = {
    'patina': 'e7dfcb', 'light': 'fff4df', 'plane': 'ece5d9', 'fracture': 'b1b2ac',
    'joint': '85817d', 'lichen': '9d9c7b', 'matrix': 'e1d7bf',
    'native': 'ffca50', 'electrum': 'ffe398', 'ochre': 'e4a637',
}
METAL = {'native', 'electrum', 'ochre'}


def chip(g, rng, x, y, z, length, width, height, yaw, metal=False, dip=0.):
    """Flattish fractured scree or a crumpled, blunt native-metal bleb."""
    sides = rng.choice((5, 6, 7))
    plan = []
    for k in range(sides):
        a = tau * (k+rng.uniform(-.12,.12))/sides
        scale = rng.uniform(.80,1.10)
        plan.append((.5*length*scale*cos(a), .5*width*scale*sin(a)))
    loops = []
    levels = ((0,.65),(.56,1.),(1.,.61)) if metal else ((0,.79),(.47,1.),(1.,.68))
    for level, radius in levels:
        ring = []
        for k,(a,b) in enumerate(plan):
            u,v = a*radius + level*length*.044, b*radius
            ring.append((x+u*cos(yaw)-v*sin(yaw), y+u*sin(yaw)+v*cos(yaw),
                         z+level*height*(1+.14*sin(2.1*k+yaw))+dip*u))
        loops.append(ring)
    if metal:
        tags = ['ochre']+['native']*sides+[rng.choice(('native','native','electrum')) for _ in plan]+['native']
    else:
        tags = ['joint']+['fracture' if k%4 else 'lichen' for k in range(sides)]+['plane']*sides+['light']
    g.rings(loops,tags)


def stringer(g, a, b, c, rng):
    """A tapering offshoot lies on a single host facet, anchored to the primary seam."""
    normal=(b-a).cross(c-a).normalized()
    if normal.z<0:
        normal.negate()
    base=a.lerp(b,rng.uniform(.28,.54))
    tip=base.lerp(c,rng.uniform(.70,.96))
    side=(b-a).normalized()
    pts=[]
    for t,w,step in ((0,.007,0),(.23,.005,.005),(.43,.003,-.004),(.71,.003,.003),(1.,.0005,0)):
        p=base.lerp(tip,t)+normal*.0012+side*step
        pts.extend((p-side*w,p+normal*.0014,p+side*w))
    offset=len(g.verts)
    g.verts.extend(pts)
    for j in range(0,12,3):
        for k in (j,j+1):
            g.faces.append(tuple(offset+i for i in (k,k+1,k+4,k+3)))
            g.materials.append('native' if k==j else 'ochre')


def ridge(g, rng, center, length, width, height, heading, floor, has_gold, limestone=False):
    """A broken, asymmetric rock rib. Native metal replaces a band of the actual crest."""
    f = Vector((cos(heading),sin(heading),0))
    side = Vector((-f.y,f.x,0))
    up = Vector((0,0,1))
    origin = Vector((*center,0))
    phase = rng.uniform(0,tau)
    # End faces are genuinely fractured cross sections rather than pointed tips.
    stations = (0,.12,.32,.51,.69,.86,1)
    breadth = (.50,.88,1.03,1.,.99,.89,.64)
    elevation = (.20,.31,.51,.66,.86,1.,.79)
    rings, trace = [], []
    samples=np.linspace(0,1,13) if has_gold else stations[::2] if height<.30 else stations
    for i,s in enumerate(samples):
        s += rng.uniform(-.013,.013) if 0<i<len(samples)-1 else 0
        spread = width*np.interp(s,stations,breadth)*rng.uniform(.92,1.07)
        z = height*(np.interp(s,stations,elevation)+rng.uniform(-.030,.030))
        heel = .20*sin(4.6*s+phase)+.10*cos(9*s+phase)
        seam = .45+.11*sin(7*s+phase)+.055*sin(25*s+phase)+rng.uniform(-.023,.023)
        ore_width = (.015+.12*(.5+.5*sin(18*s+phase))**.85)*rng.uniform(.74,1.21)
        if i in (0,len(samples)-1):
            ore_width *= .16
        across = [0,.12,seam-ore_width,seam,seam+ore_width,.82,1.] if has_gold else [0,.32,.73,1.]
        centerline = origin+f*((s-.5)*length)+side*(.075*width*sin(s*6+phase))
        def point(t,h,forward=0.):
            fractured_end=.078*length*abs(2*s-1)**3*sin(3.6*t+phase)
            return centerline+side*((t-.5)*spread)+f*(width*(t-.5)*heel+fractured_end+forward)+up*h
        crown = []
        for j,t in enumerate(across):
            broad = 1.+.21*(t-.58)-.14*(2*t-1)**2
            tilt = .034*sin(7*s+phase+3*t)-.04*(j==0)
            rise = z*(broad+tilt)
            if has_gold and j==3:
                rise += height*(.013+.020*sin(s*4+1)**2)
            crown.append(point(t,rise))
        trace.append(crown[3])
        # Physical recesses under the pale ledges catch light even on the depleted model.
        ring = list(crown)
        for edge,reverse in ((1,False),(0,True)):
            high = crown[-1 if edge else 0].z
            toe = floor*z*(.88+.12*cos(s*5))
            sign = 1 if edge else -1
            if limestone:
                profile = ((.83,.025),(.78,-.016),(.46,.009),(.415,-.017),(.13,.035),(0,-.088))
            else:
                profile = ((.70,.040),(.27,.061),(0,-.070))
            wall=[point(edge+sign*d,toe+(high-toe)*h,.009*length*sin(i+4*h)) for h,d in profile]
            ring.extend(reversed(wall) if reverse else wall)
        rings.append(ring)
    n=len(rings[0])
    start=len(g.verts)
    g.verts.extend(v for ring in rings for v in ring)
    # The crown runs from left to right. The other faces wrap under the rock.
    crest=len(across)-1
    for row in range(len(rings)-1):
        for j in range(n):
            k=(j+1)%n
            corners=(start+row*n+j,start+(row+1)*n+j,start+(row+1)*n+k,start+row*n+k)
            if j<crest:
                tag = 'plane' if (row+j)%4 else 'patina'
                if has_gold and j in (2,3):
                    tag = ('native','electrum','native','ochre')[(row+j)%4]
            else:
                flank=j-crest
                if j>n//2:
                    flank=n-1-j
                tag='joint' if flank in ((1,3) if limestone else (2,)) else 'matrix'
                if flank==4 and row%3==0:
                    tag='lichen'
            # Split broad uneven quads into cleavage facets.
            a,b,c,d=corners
            g.faces.extend(((a,b,c),(a,c,d)) if (j+row)%2 else ((a,b,d),(b,c,d)))
            g.materials.extend((tag,tag))
            if has_gold and (row,j) in ((1,1),(5,4),(8,1),(10,4)):
                # Choose the triangle sharing the crown's gold edge.
                edge=(c,d,a if (j+row)%2 else b) if j==1 else (a,b,c if (j+row)%2 else d)
                stringer(g,*(g.verts[v] for v in edge),rng)
    for row,reverse in ((0,False),(len(rings)-1,True)):
        # A fan triangulates the irregular cross section without concave cap n-gons.
        ring=rings[row]
        hub=sum(ring,Vector())/n
        at=len(g.verts)
        g.verts.append(hub)
        for j in range(n):
            a=start+row*n+j
            b=start+row*n+(j+1)%n
            # In the side/up plane the ring runs clockwise as seen from positive strike.
            g.faces.append((at,b,a) if reverse else (at,a,b))
            g.materials.append('fracture' if j%4 else 'plane')
    # These nuggets sit partway inside the outcrop; the flattened lobes follow its dip.
    if has_gold:
        for j in (2,5,8,10):
            p=trace[j].lerp(trace[j+1],rng.uniform(.22,.65))
            chip(g,rng,p.x,p.y,p.z-.012,.055+rng.random()*.027,.047,.041,heading,True,.38)


def build_outcrop(asset_id):
    ore=asset_id=='gold_mine'
    rng=Random(6401 if ore else 6402)
    prefix='Ore' if ore else 'Rock'
    parts={f'{prefix}_Tier_{i}':Joinery() for i in (1,2,3)}
    cap,middle,foot=parts.values()
    if ore:
        # Displaced, veined plates rise beside one another; the low toe opens southwest.
        layout=[(foot,(-.13,-.26),.68,.32,.23,.34,0,False),
                (foot,(.05,.24),.87,.35,.26,.31,0,False),
                (foot,(.03,-.02),1.03,.62,.235,.27,0,False),
                (middle,(.06,-.18),1.02,.39,.46,.42,.025,True),
                (middle,(-.06,.17),.92,.34,.43,.32,0,False),
                (cap,(-.03,.014),.99,.39,.65,.43,.14,True)]
    else:
        # A broad bed dips towards its broken southwest edge. The lower beds
        # occupy the entire cap footprint so each newly exposed level is continuous.
        layout=[(foot,(-.02,.015),1.04,.73,.24,.32,0,False),
                (foot,(-.21,-.26),.48,.30,.20,.49,0,False),
                (middle,(.013,.030),1.01,.62,.46,.32,.025,False),
                (middle,(.01,-.235),.77,.27,.32,.40,0,False),
                (cap,(-.025,.038),.95,.56,.68,.32,.46,False),
                (cap,(-.20,.252),.53,.20,.40,.49,.19,False)]
    for group,xy,ln,w,h,yaw,base,gilt in layout:
        ridge(group,rng,xy,ln,w,h,yaw,base,gilt,not ore)
    # A few substantial breakaway toes anchor the bed; scree tapers away into terrain.
    for x,y,w,h,yaw in ((-.32,-.27,.305,.143,.51),(.19,-.33,.245,.154,1.34),
                         (.34,.14,.261,.202,.30),(-.13,.32,.238,.143,.56)):
        chip(foot,rng,x,y,0,w,w*.79,h,yaw)
    for j in range(18):
        a=tau*j/18+rng.uniform(-.12,.12)
        w=rng.uniform(.047,.115) if j%4 else rng.uniform(.12,.20)
        x=(.49+rng.uniform(-.03,.045))*cos(a)
        y=(.395+rng.uniform(-.024,.042))*sin(a)
        chip(foot,rng,x,y,0,w,w*rng.uniform(.56,.88),w*rng.uniform(.33,.66),a)
    if ore:
        for x,y,w in ((-.45,-.24,.045),(-.36,-.32,.033),(.31,-.30,.048)):
            chip(foot,rng,x,y,0,w,w*.70,w*.31,rng.random()*tau,True)
    verts=[v for part in parts.values() for v in part.verts]
    low,high=[Vector([fn(v[d] for v in verts) for d in range(3)]) for fn in (min,max)]
    pivot=Vector(((low.x+high.x)/2,(low.y+high.y)/2,low.z))
    spans=(1.21,1.12,.635) if ore else (1.20,1.10,.655)
    scale=Vector([extent/(high[i]-low[i]) for i,extent in enumerate(spans)])
    materials=stone_materials(asset_id)
    swatches=palette(ROCK_PAINT)
    for i,(name,part) in enumerate(parts.items()):
        part.verts=[(v-pivot)*scale for v in part.verts]
        obj=part.object(name,swatches,ao=True)
        mesh=obj.data
        # Three creates children for material draws; only the parent may match Ore/Rock_Tier.
        mesh.name=f'Outcrop surface {i+1}'
        mesh.materials.clear()
        for mat in materials:
            mesh.materials.append(mat)
        uv=mesh.uv_layers.new(name=UV_NAME)
        for poly,tag in zip(mesh.polygons,part.materials,strict=True):
            top=poly.normal.z>.69
            poly.material_index=2 if tag in METAL else (0 if top else 1)
            is_end=abs(poly.normal.x)>.74
            for loop in poly.loop_indices:
                x,y,z=mesh.vertices[mesh.loops[loop].vertex_index].co
                if top:
                    u,v=(x+.36*y)/.53,(y-.29*x)/.55
                else:
                    u,v=(y if is_end else x+.16*y)/.54,(z-.34*x-.095*y)/.40
                uv.data[loop].uv=(u,v)
        mesh.update()

def stone_materials(asset_id):
    """Keep lighting in glTF's PBR maps; the plate supplies mineral grain and tonal variation."""
    ore=asset_id=='gold_mine'
    study=Path(__file__).resolve().parents[1]/'concepts'/f'{asset_id}_v2_concept.png'
    plate=imbuf.load(str(study))
    with plate.with_buffer() as buffer:
        source=np.asarray(buffer)[::-1,:,:3].copy()
    plate.free()
    if ore:
        # Four points on the weathered brow, then on the darker exposed fracture.
        quads=[((1199,727),(1303,654),(1273,623),(1163,702)),
               ((486,287),(580,218),(565,184),(463,252))]
        colors=[(143,127,112),(114,98,86)]
    else:
        quads=[((1161,762),(1444,584),(1406,549),(1131,725)),
               ((460,326),(701,254),(697,224),(454,292))]
        colors=[(218,214,201),(188,187,176)]
    materials=[]
    size=256
    v,u=np.mgrid[:size,:size]/size
    # Reflect the specimen into a continuous tile, perturbing the reflection axes.
    uu=.5-.5*np.cos(tau*(u+.035*np.sin(tau*v)))
    vv=.5-.5*np.cos(tau*(v+.025*np.sin(2*tau*u)))
    for i,quad in enumerate(quads):
        name=(('Granite weathering','Granite cleavage') if ore else
              ('Sun bleached limestone','Limestone bedding'))[i]
        images,_,_=atlas_images(name,['granite' if ore else 'stone'],size)
        bl,br,tr,tl=map(np.array,quad)
        a,b=uu[:,:,None],vv[:,:,None]
        xy=(1-b)*((1-a)*bl+a*br)+b*((1-a)*tl+a*tr)
        sample=source[xy[:,:,1].astype(int),xy[:,:,0].astype(int)].astype(float)
        gray=sample @ np.array([.30,.57,.13])
        pigment=np.clip((gray/np.median(gray))**(.84 if ore else .74),.50,1.39)
        if i and not ore:
            phase=v+.018*np.sin(tau*u)+.006*np.sin(tau*(3*u+v))
            fissure=np.exp(-(np.sin(pi*phase*13)/.17)**2)
            pigment*=1-.23*fissure
        rgb=pigment[:,:,None]*np.array(colors[i])
        if not ore:
            rgb+=(sample-gray[:,:,None])*.10
        else:
            rgb+=(sample-gray[:,:,None])*.07
        rgba=np.ones((size,size,4),np.float32)
        rgba[:,:,:3]=np.clip(rgb/255,0,1)
        images[0].pixels.foreach_set(rgba.ravel())
        images[0].update()
        images[0].pack()
        materials.append(painted_material(name,images))
    if ore:
        name='Native gold ore'
        maps,_,_=atlas_images(name,['gold'],size)
        orm=np.ones((size,size,4),np.float32)
        maps[2].pixels.foreach_get(orm.ravel())
        orm[:,:,1]=.32
        orm[:,:,2]=.81
        maps[2].pixels.foreach_set(orm.ravel())
        maps[2].update()
        maps[2].pack()
        materials.append(painted_material(name,maps))
    return materials


def main():
    root,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models')
    for name in selected_assets(('gold_mine','stone_mine','farm'),only,key=str):
        reset_scene()
        is_field=name=='farm'
        if is_field:
            build_farm()
        else:
            build_outcrop(name)
        meshes=[o.data for o in bpy.context.scene.objects if o.type=='MESH']
        count=sum(len(p.vertices)-2 for m in meshes for p in m.polygons)
        limit=7500 if is_field else 2400
        if count>limit:
            raise ValueError(f'{name}: {count} triangles exceed {limit}')
        target=root/('buildings' if is_field else 'nature')/(name+'.glb')
        export_glb(str(target),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    main()

