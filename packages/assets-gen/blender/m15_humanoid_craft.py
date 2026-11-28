"""Tailored M15 infantry garments and material-aware surface refinement."""
from contextlib import ExitStack, contextmanager
from math import ceil, cos, pi, radians, sin, sqrt, tau
from unittest.mock import patch

import bmesh
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

import gen_m9_core_military as army
import gen_m9_organic_core as organic
import pbr_craft as pbr
from hero_figures import OPEN, drape
from unit_mesh import Brush, UnitMesh


def piping(b, points, radius, material, sides=8):
    """A continuous cord with round joins, including at tightly turned hemlines."""
    path = [Vector(p) for p in points]
    rows = []
    for i, p in enumerate(path):
        axis = (path[min(i+1,len(path)-1)] - path[max(i-1,0)]).normalized()
        guide = Vector((0,0,1)) if abs(axis.z)<.88 else Vector((1,0,0))
        u = axis.cross(guide).normalized()
        v = axis.cross(u).normalized()
        rows.append([p+radius*(u*cos(j*tau/sides)+v*sin(j*tau/sides)) for j in range(sides)])
    b.sections(rows, material, OPEN)


def bead(b, center, radii, material, sides=12):
    x,y,z = center
    w,d,h = radii
    b.loft([(x,y,z+h*sin(a),w*cos(a),d*cos(a))
            for a in (-1.47,-1.0,-.48,0,.48,1.0,1.47)],material,sides)


def apron_and_tools(m):
    b, hat, tool = (m.brush(k) for k in ('Chest','Head','WorkTool'))
    # Raised split-reed spiral follows the warped crown just above the lifted brim.
    for ring in range(4):
        zz = .971+.010*ring
        r = .073-.0022*ring
        ringpath = [(r*cos(a),.006+r*.99*sin(a),zz+.0016*cos(2*a-.26))
                    for a in (j*tau/36 for j in range(37))]
        piping(hat,ringpath,.0017,'reed',6)
    # Folds push up against the neck scarf and the tightly rolled sleeve.
    for sign in (-1,1):
        arm = m.brush('Arm.'+('L' if sign>0 else 'R'))
        for z,w,d in ((.663,.042,.046),(.650,.043,.046)):
            arm.loft([(sign*.167,-.010,z-.003,w*.96,d*.96),
                      (sign*.168,-.010,z,w,d),(sign*.170,-.010,z+.004,w*.97,d*.97)],'oat',18,OPEN)
        for j in range(4):
            x = sign*(.077+.010*j)
            piping(b,[(x,-.078,.599),(x+sign*.008,-.081,.630+.004*j),
                      (x+sign*.007,-.075,.670+.005*j)],.0027,'moss')
    # Copper eyelets, hand-stitched pocket and rubbed steel pins at the axe socket.
    for sign in (-1,1):
        bead(b,(sign*.066,-.110,.735),(.005,.0035,.005),'gilt')
        for i in range(8):
            z=.387+.008*i
            piping(b,[(sign*.064,-.125,z),(sign*.065,-.125,z+.0035)],.0014,'oat',6)
    for x in (-.204,-.176):
        bead(tool,(x,-.178,.665),(.0021,.006,.006),'pewter',10)
    for i in range(4):
        t = .381+.010*i
        tool.loft([(-.190,-.055-.003*i,t,.013,.012),
                   (-.190,-.055-.003*i,t+.003,.013,.012)],'welt',16,OPEN)
    for s in (-1,1):
        drape(b,[[(s*(.007+.123*j/5),-.112+.037*(j/5)**2,z+.009*(j/5)**2)
                  for j in range(6)] for z in (.400,.340,.277)],'team')


def embroidered_kirtle(m):
    from villager_kirtle import skirt_point
    b = m.brush('Chest')
    h=m.brush('Head')
    for s in (-1,1):
        for strand,tag in enumerate(('chestnut_hair','beard_brown','chestnut_hair')):
            path=[]
            for i in range(23):
                t=i/22
                a=3.7*t*tau+strand*tau/3
                path.append((s*(.074+.026*t+.007*cos(a)),.011-.107*sin(t*pi*.52)+.005*sin(a),
                             .920-.171*t))
            piping(h,path,.0057,tag,8)
        bead(h,(s*.100,-.097,.747),(.009,.008,.011),'ochre')
    drape(h,[[((i/8-1)*w,.06+d*(1-abs(i/8-1))+.004*cos(i*1.4),z+.018*(i/8-1)**2)
             for i in range(17)] for w,d,z in ((.071,.018,.972),(.081,.029,.928),
                                                (.086,.044,.871),(.076,.052,.835))],'bleached')
    for i in range(-4,5):
        mid = i*.153
        # The saffron leaves and ochre stem follow the skirt pleats.
        def pt(a,z):
            return Vector(skirt_point(z,a,.016))
        stem = [pt(mid-.047,.247),pt(mid,.265),pt(mid+.051,.286)]
        piping(b,stem,.0015,'ochre',6)
        for side,j in ((-1,0),(1,1)):
            x,z = mid+side*.021,.256+j*.012
            pts = [pt(x,z),pt(x+side*.039,z+.004),pt(x+side*.067,z+.012),
                   pt(x+side*.021,z+.010)]
            b.solid(pts,[(0,1,2,3)],'oat')
    # Tiny brass grommets catch the light at each crossing of the bodice cord.
    for i,(z,y) in enumerate(((.607,-.081),(.638,-.088),(.668,-.095),(.702,-.106),(.734,-.106))):
        for s in (-1,1):
            bead(b,(s*.014,y,z),(.0043,.002,.0043),'gilt',8)
        if i<4:
            piping(b,[(.013,y-.002,z),(-.013,y-.008,z+.029)],.0017,'flax',6)


def ranger(m):
    h,b=m.brush('Head'),m.brush('Chest')
    m.bone('Cape',(0,.008*organic.BODY_SCALE,.804*organic.BODY_SCALE),'Chest')
    m.bone('Quiver',(-.035*organic.BODY_SCALE,.114*organic.BODY_SCALE,.675*organic.BODY_SCALE),'Chest')
    cape,quiver=m.brush('Cape'),m.brush('Quiver')
    rim=[]
    for i in range(37):
        a = i*tau/36
        rim.append((.071*cos(a)*(1+.06*max(0,-sin(a))),
                    -.055-.043*sin(a)-.011*max(0,sin(a))**5,.914+.089*sin(a)))
    piping(h,rim,.0027,'ochre')
    shoulder=((.60,.228,.139),(.66,.228,.135),(.721,.216,.128),(.771,.203,.118),
              (.797,.179,.105),(.809,.116,.082),(.83,.064,.06))
    for layer,(count,z,length) in enumerate(((17,.714,.087),(14,.766,.090),(11,.814,.080))):
        for j in range(count):
            a=(j+.47*layer)*tau/count
            side=Vector((-sin(a),.7*cos(a),0))
            def point(t,w,bulge):
                h=z-length*t
                low,high=next((p,q) for p,q in zip(shoulder,shoulder[1:]) if p[0]<=h<=q[0])
                k=(h-low[0])/(high[0]-low[0])
                relief=.007+.005*layer+bulge
                return Vector(((low[1]*(1-k)+high[1]*k+relief)*cos(a),
                               .004+(low[2]*(1-k)+high[2]*k+relief)*sin(a),
                               h+.020*cos(a)**2-.016*max(0,sin(a))))+w*side
            rows=[[point(t,-w,0),point(t,0,d),point(t,w,0)] for t,w,d in
                  ((0,.006,.001),(.27,.039,.008),(.63,.031,.009),(1,.001,.001))]
            before=len(m.faces)
            drape(cape,rows,'moss' if (j+layer)%3 else 'fern')
            for i in range(before,len(m.faces)):
                p,q,r=(m.vertices[n] for n in m.faces[i][:3])
                if (q-p).cross(r-p).dot(Vector((cos(a),sin(a),.2)))<0:
                    m.faces[i]=m.faces[i][::-1]
            piping(cape,[row[1] for row in rows[1:]],.0017,'moss',5)
    # The visible fletching alternates pale goose feathers and a dark cock feather.
    p,q=Vector((.064,.112,.517)),Vector((-.122,.115,.800))
    axis=(q-p).normalized()
    u=axis.cross(Vector((0,1,0))).normalized()
    v=axis.cross(u)
    for t in (.15,.71,.90):
        c=p.lerp(q,t)
        radius=.037+.008*t
        piping(quiver,[c+radius*(u*cos(i*tau/20)+v*sin(i*tau/20)) for i in range(21)],.0022,'ochre')
    for i in range(4):
        center=q+u*(.027*cos(i*tau/4))+v*(.024*sin(i*tau/4))
        tip=center+axis*(.166-.010*i)
        quiver.rod(center,tip,.0026,.002,'bark',10)
        for spin in range(3):
            a=tau*spin/3+.25*i
            side=u*cos(a)+v*sin(a)
            quiver.plate([tip-axis*.056,tip-axis*.037+side*.014,
                     tip+side*.010,tip-axis*.008],tuple(v*.001),'quill' if spin!=1 else 'oat')
    # A bright brass crescent clasp anchors the cross-body quiver strap.
    bead(b,(-.082,-.110,.755),(.013,.005,.016),'gilt')
    bead(b,(-.082,-.116,.755),(.008,.0028,.009),'fern')
    # The blue split belt tail remains visible beneath the olive hunting coat.
    drape(b,[[(x-.013,y,z),(x+.013,y,z+.004)] for x,y,z in
             ((.017,-.097,.577),(.026,-.100,.534),(.031,-.113,.465),(.038,-.118,.386))],'team')
    grip=Vector((.204,-.115,.475))
    cant=Quaternion((0,1,0),radians(23))
    stave=m.brush('BowGrip')
    for s in (-1,1):
        pts=[grip+cant@Vector((0,y,s*t)) for y,t in ((.006,.083),(.035,.186),(.063,.277),(.074,.338),(.074,.365))]
        piping(stave,pts,.0035,'oat',8)


def add_costume(m,kind,foot_armour):
    # Re-cut the livery on the existing garment panels before attaching metalwork.
    chest=set(m.groups['Chest'])
    if kind=='spearman':
        head=set(m.groups['Head'])
        parts=[(f,tag) for f,tag in zip(m.faces,m.face_materials)
               if f[0] not in head or tag not in ('helmsteel','pewter','silver','gilt','iron')]
        m.faces,m.face_materials=map(list,zip(*parts))
        # Discard the kettle brim's unused points before centring the nasal helmet.
        used=sorted({v for face in m.faces for v in face})
        remap={v:i for i,v in enumerate(used)}
        m.vertices=[m.vertices[v] for v in used]
        m.faces=[tuple(remap[v] for v in face) for face in m.faces]
        m.groups={name:[remap[v] for v in indices if v in remap] for name,indices in m.groups.items()}
        chest=set(m.groups['Chest'])
    for i,(f,tag) in enumerate(zip(m.faces,m.face_materials)):
        if kind=='militia' and (f[0] in chest and tag in ('team','quill') or tag=='ringmail' and f[0] not in m.groups['Head']):
            m.face_materials[i]='gambeson'
        elif kind=='villager' and f[0] in chest:
            m.face_materials[i]={'apron':'team','moss':'linen_sleeve','team':'welt','quill':'moleskin'}.get(tag,tag)
        elif kind=='villager_female' and tag=='russet':
            m.face_materials[i]='team'
        elif kind=='archer' and tag=='team':
            m.face_materials[i]='fern'
    if kind in ('militia','spearman'):
        foot_armour(m,kind)
    elif kind in ('villager','villager_female','archer'):
        start=len(m.vertices)
        head_count=len(m.groups['Head'])
        {'villager':apron_and_tools,'villager_female':embroidered_kirtle,'archer':ranger}[kind](m)
        h=m.brush('Head')
        for s in (-1,1):
            piping(h,[(s*.016,-.071,.919),(s*.026,-.070,.922),(s*.036,-.068,.922),
                      (s*.047,-.064,.919)],.00165,'beard_brown',8)
            bead(h,(s*.009,-.084,.888),(.0041,.0027,.0022),'lip',8)
        pivot=Vector((0,0,.813))
        lift=Quaternion((1,0,0),radians(-10))
        for i in m.groups['Head'][head_count:]:
            m.vertices[i]=pivot+lift@(m.vertices[i]-pivot)
        for i in range(start,len(m.vertices)):
            m.vertices[i]*=organic.BODY_SCALE


def refine(model,profiles):
    """Refine the longest silhouette edges first. Keep bind weights on interpolated vertices."""
    mesh=model.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    layer=bm.faces.layers.int.new('M15 surface')
    kinds=list(dict.fromkeys(profiles))
    for f,p in zip(bm.faces,profiles,strict=True):
        f[layer]=kinds.index(p)
    # Each inserted midpoint then adds exactly one triangle per incident face.
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
    # Reserve more silhouette samples for the pleated kirtle, fletching and lamellar lames.
    target={'villager':11960,'villager_female':13200,'militia':10640,'spearman':11800,
            'archer':12100,'frost_berserker':22600,'repeater_crossbowman':24600}.get(model.name,11700)
    soft={'cloth','quilt','silk','skin','armour','mail','fur','leather','team','hair'}
    def triangle_count():
        return sum(len(f.verts)-2 for f in bm.faces)
    for _ in range(3):
        needed=target-triangle_count()
        if needed<2: break
        bm.normal_update()
        def cost(e):
            material=kinds[e.link_faces[0][layer]]
            return e.calc_length()*(1.45 if material in soft else .78)
        edges=sorted((e for e in bm.edges if e.link_faces),key=cost,reverse=True)
        selected=[]
        for e in edges:
            n=len(e.link_faces)
            if n<=needed:
                selected.append(e)
                needed-=n
            if needed==0: break
        # New midpoints bow toward the endpoint tangent planes on curved surfaces.
        # Lock borders, metal facets and horizontal soles to their designed contour.
        curved={}
        for e in selected:
            a,b=e.verts
            if (e.is_manifold and all(kinds[f[layer]] in soft for f in e.link_faces)
                    and e.calc_face_angle(0)<.77 and min(a.co.z,b.co.z)>.018
                    and a.normal.dot(b.normal)>.35):
                v=b.co-a.co
                delta=(b.normal*v.dot(b.normal)-a.normal*v.dot(a.normal))*.125
                if delta.length>v.length*.12: delta=delta.normalized()*v.length*.12
                if delta.length>.0001:
                    midpoint=(a.co+b.co)*.5
                    curved[tuple(round(n,7) for n in midpoint)] = delta
        out=bmesh.ops.subdivide_edges(bm,edges=selected,cuts=1,use_grid_fill=True)
        for v in out['geom_split']:
            if isinstance(v,bmesh.types.BMVert):
                offset=curved.get(tuple(round(n,7) for n in v.co))
                if offset is not None: v.co+=offset
    bm.faces.index_update()
    surfaces={f.index:kinds[f[layer]] for f in bm.faces}
    bm.faces.layers.int.remove(layer)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return [surfaces[p.index] for p in mesh.polygons]


def tailoring_swatch(original, kind, size, hero):
    albedo, normal, orm=original(kind,size)
    v,u=(np.indices((size,size))+.5)/size
    if hero and kind=='fur':
        # Silvered guard hairs change direction in overlapping locks. The
        # underfur is charcoal at each root and opens into split white tips.
        row=np.floor(v*6)
        lane=(u*8+.47*(row%2))%1-.5
        t=(v*6+.12*np.cos(tau*lane))%1
        plume=np.clip(1-np.abs(lane)*1.82-.41*t,0,1)
        comb=2.7*t*t*np.sin(tau*(u*2+.12*row))
        filament=(.5+.5*np.cos(tau*(u*97+.77*row+comb)))**7
        stroke=filament*plume*(.2+.8*t)
        root=np.exp(-((t-.04)/.15)**2)*plume
        albedo=np.clip(albedo*(.89+.14*t-.20*root)[:,:,None]+stroke[:,:,None]*np.array([.13,.14,.15]),0,1)
        height=.13*stroke-.06*root
        orm[:,:,0]*=1-.15*root
        orm[:,:,1]=np.clip(orm[:,:,1]-.13*stroke,0,1)
    elif kind in ('cloth','silk','leather'):
        # Running stitch on a turned welt, or interlaced goldwork on heroic cloth.
        if hero and kind!='leather':
            strands=np.minimum(abs(np.sin(pi*(4*v+.39*np.sin(tau*3*u)))),
                               abs(np.sin(pi*(4*v-.39*np.sin(tau*3*u)))))
            raised=np.exp(-(strands/.16)**2)
        else:
            seam=abs((v*3+.02*np.sin(tau*u))%1-.5)
            raised=np.exp(-(seam/.047)**2)*np.maximum(0,np.sin(tau*21*u))**.7
        albedo=np.clip(albedo+raised[:,:,None]*np.array([.072,.046,.014]),0,1)
        orm[:,:,0]*=.99-.085*raised
        orm[:,:,1]*=1-.14*raised
        height=.06*raised
    elif kind in ('mail','quilt','lamellar'):
        from gen_m9_core_military import textile_swatch
        a,n,o=textile_swatch(kind,size)
        albedo=albedo*.25+a*.75
        normal=normal*.28+n*.72
        orm=orm*.24+o*.76
        height=np.zeros_like(u)
    elif kind=='skin':
        # Warm pinprick freckles and minute pores over the cheek and hand tint.
        dye=np.maximum(0,np.sin(tau*(u*37+np.sin(v*61)))*np.sin(tau*v*29)-.84)
        albedo*=1-dye[:,:,None]*np.array([.12,.29,.39])
        height=-.04*dye
    else:
        return albedo,normal,orm
    dy,dx=np.gradient(height)
    tangent=2*normal-1
    tangent[:,:,0]-=dx*size/24
    tangent[:,:,1]-=dy*size/24
    tangent/=np.linalg.norm(tangent,axis=2,keepdims=True)
    return albedo,tangent*.5+.5,orm


def team_surface(model,profiles):
    """Share garment normals and baked cavity with an independent, recolorable dye."""
    mesh=model.data
    mat=mesh.materials.get('MAT_TEAM_COLOR')
    if not mat: return
    kinds=sorted(set(profiles)-{'team','amber'})
    fabric=next((kind for kind in ('silk','cloth','quilt','leather') if kind in kinds),kinds[0])
    cols=ceil(sqrt(len(kinds)))
    index=kinds.index(fabric)
    cell=1024//cols
    uv=mesh.uv_layers[pbr.UV_NAME]
    pigment=mesh.color_attributes['Pigment']
    hull=BVHTree.FromPolygons([vertex.co for vertex in mesh.vertices],[f.vertices[:] for f in mesh.polygons])
    for f in mesh.polygons:
        if mesh.materials[f.material_index]!=mat: continue
        # Transfer geometric occlusion as neutral pigment; each faction can
        # still replace the dye without losing the shadow under a belt or brim.
        n=f.normal
        side=n.orthogonal().normalized()
        across=n.cross(side)
        rays=[n, .58*n+.815*side, .58*n-.815*side, .58*n+.815*across, .58*n-.815*across]
        for i in f.loop_indices:
            u,v=uv.data[i].uv
            uv.data[i].uv=((index%cols*cell+pbr.GUTTER+.5+u*(cell-2*pbr.GUTTER-1))/1024,
                           (index//cols*cell+pbr.GUTTER+.5+v*(cell-2*pbr.GUTTER-1))/1024)
            point=mesh.vertices[mesh.loops[i].vertex_index].co.lerp(f.center,.10)+n*.0011
            depth=[hull.ray_cast(point,ray,.075)[3] for ray in rays]
            shade=1-.085*sum(1-distance/.075 for distance in depth if distance is not None)
            color=pigment.data[i].color
            color[:]=(color[0]*shade,color[1]*shade,color[2]*shade,1)
    nodes,link=mat.node_tree.nodes,mat.node_tree.links.new
    shader=nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=(.032,.083,.245,1)
    maps={node.image.name.rsplit(' ',1)[-1]:node.image for node in mesh.materials[0].node_tree.nodes
          if node.type=='TEX_IMAGE'}
    coords=nodes.new('ShaderNodeUVMap')
    coords.uv_map=pbr.UV_NAME
    for role in ('Normal','ORM'):
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=maps[role]
        link(coords.outputs['UV'],tex.inputs['Vector'])
        if role=='Normal':
            detail=nodes.new('ShaderNodeNormalMap')
            detail.uv_map=pbr.UV_NAME
            link(tex.outputs['Color'],detail.inputs['Color'])
            link(detail.outputs['Normal'],shader.inputs['Normal'])
        else:
            lanes=nodes.new('ShaderNodeSeparateColor')
            link(tex.outputs['Color'],lanes.inputs[0])
            link(lanes.outputs['Green'],shader.inputs['Roughness'])
            link(lanes.outputs['Blue'],shader.inputs['Metallic'])
            cavity=nodes.new('ShaderNodeGroup')
            cavity.node_tree=pbr.bpy.data.node_groups['glTF Material Output']
            link(lanes.outputs['Red'],cavity.inputs['Occlusion'])


def finish(model,profiles,**kwargs):
    profiles=refine(model,list(profiles))
    original=pbr.swatch
    hero=model.name in ('frost_berserker','repeater_crossbowman')
    with patch.object(pbr,'swatch',lambda kind,size:tailoring_swatch(original,kind,size,hero)), \
            patch.object(pbr,'face_uv',garment_uv):
        pbr.finish_pbr(model,profiles,texture_size=1024,**kwargs)
    team_surface(model,profiles)


def garment_uv(face,points,kind):
    # A fixed cloth grain continues across neighbouring triangles and seams.
    # Front/back panels share the warp direction, as do cuffs and boot welts.
    n=face.normal
    axes=(0,1) if abs(n.z)>.74 else (1,2) if abs(n.x)>abs(n.y) else (0,2)
    xy=np.array([(p[axes[0]],p[axes[1]]) for p in points])
    xy/=np.maximum(pbr.SURFACES[kind][:2],np.ptp(xy,axis=0)*1.015)
    xy-=np.floor(xy.min(axis=0))
    return xy-np.maximum(0.,xy.max(axis=0)-1.)


@contextmanager
def highcraft(kind,foot_armour,dress_faces,cap_helmet):
    from m15_humanoid_motion import fit_adult_bind
    original_assemble=UnitMesh.assemble
    original_loft=Brush.loft
    def assemble(mesh):
        add_costume(mesh,kind,foot_armour)
        dress_faces(mesh,kind)
        rise,chin,crown=fit_adult_bind(mesh,kind)
        cap_helmet(mesh,kind,chin,crown)
        rig=original_assemble(mesh)
        shift=rig.data.bones['Root'].head_local-mesh.bones['Root'][0]
        rig['m15_upper_offset']=(0,0,rise)
        rig['m15_chin']=tuple(chin+shift)
        rig['m15_crown']=tuple(crown+shift)
        return rig
    def precise_loft(brush,levels,material,sides=6,caps=(True,True)):
        # Shoulders, trouser folds and helmet domes get true elliptical sections.
        radius=max(max(row[3:5]) for row in levels)
        return original_loft(brush,levels,material,max(sides,18) if radius>.016 else sides,caps)
    with ExitStack() as stack:
        if kind=='archer':
            original_cape=organic.short_cape
            def lining(brush):
                start=len(brush.mesh.vertices)
                original_cape(brush)
                for v in brush.mesh.vertices[start:]:
                    v.x*=.93
                    v.y*=.91
                    v.z=.822+(v.z-.822)*.90
            stack.enter_context(patch.object(organic,'short_cape',lining))
        for obj,name,implementation in ((UnitMesh,'assemble',assemble),(Brush,'loft',precise_loft),
                                        (army,'finish_military_pbr',finish),(organic,'finish_pbr',finish)):
            stack.enter_context(patch.object(obj,name,implementation))
        yield
