"""Anatomical field specialists on the released national field uniforms."""
from pathlib import Path
from math import tan, tanh
import sys
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures
from task269_b4_motion import march, resample
from task269_line import COMMON, dress_west, finish_skin
from task269_sources import motion_source, _read_blob, ROSTER_REVISION
from unit_mesh import UnitMesh
from villagers.body import GAME_SCALE, merge, select, shell
from villagers.build import fit_rig, verify
from villagers.motion import MOTION_FPS, _read_clips, retarget_villager
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear_parts import surface_tree

SPEED = {"halberdier":2., "pavise_warden":1.58, "petard":2.24}


def finish_kit(kit, rig):
    obj = shell(kit.name,kit.vertices,kit.faces)
    for name,vertices in kit.groups.items():
        obj.vertex_groups.new(name=name).add(vertices,1.,"REPLACE")
    mat,cells = make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(mat)
    assign_atlas(obj,kit.face_materials,None,"gear",cells,[v.co for v in obj.data.vertices])
    obj.parent = rig
    return obj


def halberd(model,rig,east):
    kit = UnitMesh("Steppe crescent halberd" if east else "Aegis hooked halberd")
    iron = kit.brush("Hand.R")
    axis = Vector((.10,-.23,.98) if east else (-.059,-.087,1)).normalized()
    anchor = Vector(rig["right_grip_point"])+axis*(1.14 if east else 1.09)
    across = Vector((.67,.74,0))
    across = (across-axis*across.dot(axis)).normalized()
    thick = axis.cross(across).normalized()
    for side,profile in (
        (1,((0,.101),(.12,.126),(.226,.19),(.214,.098),(.197,.016),(.148,-.064),(.064,-.104),(0,-.059)) if east
         else ((0,.077),(.12,.124),(.20,.159),(.188,.043),(.174,-.059),(.224,-.153),(.119,-.093),(.045,-.063),(0,-.08))),
        (-1,((0,.047),(.07,.055),(.148,.019),(.172,-.045),(.103,-.012),(.05,-.039),(0,-.036)))):
        rim = [anchor+axis*z+across*(side*x) for x,z in profile]
        # A convex forged cheek and a lit, chamfered outer edge read on both faces.
        center = sum(rim,Vector())/len(rim)
        for sign in (-1,1):
            scaled = [center.lerp(v,.86)+sign*.009*thick for v in rim]
            n = len(rim)
            vertices = [*rim,*scaled,center+sign*.022*thick]
            faces = [(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)]
            faces.extend((n+k,n+(k+1)%n,2*n) for k in range(n))
            if sign*side<0:
                faces = [tuple(reversed(f)) for f in faces]
            index = len(kit.faces)
            iron.solid(vertices,faces,"steel")
            for k in range(n):
                kit.face_materials[index+k] = "edge"
    for z in (-.09,.058):
        iron.rod(anchor+axis*z,anchor+axis*(z+.028),.024,.024,"fitting",8,(False,False))
    return merge([finish_kit(kit,rig),model])


def remove_spear(model):
    edit = bmesh.new()
    edit.from_mesh(model.data)
    faces = [f for f in edit.faces if model.data.materials[f.material_index].name.startswith("Scavenged spear")]
    if not faces:
        raise ValueError("Expected the original spear component")
    bmesh.ops.delete(edit,geom=faces,context="FACES")
    edit.to_mesh(model.data)
    edit.free()


def livery(model,east):
    team = model.data.materials.find("MAT_TEAM_COLOR")
    if team < 0:
        raise ValueError("Uniform has no team dye")
    for face in model.data.polygons:
        mat = model.data.materials[face.material_index].name
        x,y,z = face.center
        outer = .068 < abs(y-.025) and abs(x)<(.183 if east else .237)
        coat = mat.startswith(("Slate campaign wool","Undyed grey-brown infantry wool"))
        if east:
            coat = mat.startswith("Steppe fitted cloth") and (.66<z<.958 or 1.08<z<1.46)
        shoulder = mat.startswith("Ochre linen quilt") and abs(x)>.21 and 1.249<z<1.427
        if shoulder or (coat and outer and .62<z<1.50 and not 1.00<z<1.09):
            face.material_index = team


def cover_mark(kit,east,front):
    mark=kit.brush("Chest")
    shapes = [[(-.068,1.128),(0,1.171),(.068,1.128),(.063,1.105),(0,1.147),(-.063,1.105)],
              [(-.068,1.073),(0,1.116),(.068,1.073),(.063,1.051),(0,1.09),(-.063,1.051)]] if east else [
              [(-.014,1.035),(.014,1.035),(.014,1.186),(-.014,1.186)],
              [(-.055,1.12),(.055,1.12),(.055,1.144),(-.055,1.144)]]
    for poly in shapes:
        mark.plate([front(x,z,.023) for x,z in poly],(0,-.005,0),"linen_edge")


def pack_repeating_paint(barrel,layer,index):
    """Move the scenery prop's repeated UVs into one non-repeating PBR rectangle."""
    loops=[i for f in barrel.data.polygons if f.material_index==index for i in f.loop_indices]
    coords=np.array([layer.data[i].uv[:] for i in loops])
    low=np.floor(coords.min(0)).astype(int)
    high=np.ceil(coords.max(0)).astype(int)
    nx,ny=np.maximum(1,high-low)
    for i,coord in zip(loops,coords):
        layer.data[i].uv=tuple((coord-low)/(nx,ny))
    mat=barrel.data.materials[index]
    images={}
    for node in mat.node_tree.nodes:
        if node.type!="TEX_IMAGE" or node.image is None:
            continue
        original=node.image
        if original not in images:
            # Preserve the full tile, including its seams; downsample at the outset
            # to fit the carried prop's screen-space texel budget rather than clamping UVs.
            tile=original.copy()
            tile.scale(256,256)
            pixels=np.empty((256,256,4),dtype=np.float32)
            tile.pixels.foreach_get(pixels.ravel())
            repeated=np.tile(pixels,(ny,nx,1))
            atlas=bpy.data.images.new(mat.name+" "+original.name,int(nx)*256,int(ny)*256,alpha=True)
            atlas.colorspace_settings.name=original.colorspace_settings.name
            atlas.pixels.foreach_set(repeated.ravel())
            atlas.pack()
            bpy.data.images.remove(tile)
            images[original]=atlas
        node.image=images[original]


def baggage(model,rig,east,scratch):
    from villagers.mounted_workwear import reduce
    remove_spear(model)
    source = scratch/"coopered-barrel.glb"
    source.write_bytes(_read_blob(ROSTER_REVISION,"packages/client/public/assets/models/v2/v2_barrel.glb"))
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(source))
    objects = sorted((o for o in set(bpy.data.objects)-old if o.type=="MESH"),key=lambda o:o.name)
    for obj in objects:
        obj.data.transform(obj.matrix_world)
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
    barrel = merge(objects)
    reduce(barrel,320)
    # The scenery GLB already has baked UV0/UV1. Only keep the source paint
    # layout: the shared body gets a new, single continuous AO UV at export.
    surface = barrel.data.uv_layers[0]
    for uv in list(barrel.data.uv_layers)[1:]:
        barrel.data.uv_layers.remove(uv)
    surface.name = "Surface"
    # The original scenery shaders use KHR_texture_transform for their UV density.
    # Fold the actual source Mapping transform into each polygon's UV corners,
    # retaining the original maps with no texture-transform extension in the unit.
    for index,material in enumerate(barrel.data.materials):
        scales = []
        for node in material.node_tree.nodes:
            if node.type=="UVMAP":
                node.uv_map = "Surface"
            elif node.type=="MAPPING":
                scale = node.inputs["Scale"].default_value.copy()
                offset = node.inputs["Location"].default_value.copy()
                scales.append((scale[:2],offset[:2]))
                node.inputs["Scale"].default_value = (1,1,1)
                node.inputs["Location"].default_value = (0,0,0)
        if not scales or len(set(scales))!=1:
            raise ValueError(f"Unexpected source barrel UV transforms: {material.name} {scales}")
        scale,offset=scales[0]
        for f in barrel.data.polygons:
            if f.material_index==index:
                for i in f.loop_indices:
                    uv=surface.data[i].uv
                    uv.x,uv.y=uv.x*scale[0]+offset[0],uv.y*scale[1]+offset[1]
        pack_repeating_paint(barrel,surface,index)

    xyz = np.array([v.co for v in barrel.data.vertices])
    center = Vector((xyz.min(0)+xyz.max(0))/2)
    packing = .55/(xyz.max(0)[2]-xyz.min(0)[2])
    tilt = Matrix.Rotation(.20 if east else -.08,3,"Y")
    for vertex in barrel.data.vertices:
        vertex.co = Vector((.018 if east else -.012,-.263,1.071))+tilt@((vertex.co-center)*packing)
    barrel.vertex_groups.new(name="Chest").add(range(len(barrel.data.vertices)),1.,"REPLACE")
    barrel.parent = rig
    barrel.data.update()
    cask = surface_tree(barrel)
    def front(x,z,clearance):
        # Woven bands follow the tilted cask's centreline in each national sling.
        x += (.018 if east else -.012)+tan(.20 if east else -.08)*(z-1.071)
        place,_,_,_ = cask.ray_cast(Vector((x,-.8,z)),Vector((0,1,0)),1.2)
        if place is None:
            raise ValueError(f"Carrier's pad extends past cask at {x}, {z}")
        return place+Vector((0,-clearance,0))
    kit = UnitMesh("Carrier's crossed hide sling" if east else "Cooper's cradle straps")
    strap = kit.brush("Chest")
    for side in (-1,1):
        points = [(side*.158,.054,1.428),(side*.164,-.073,1.447),(side*.151,-.219,1.342),
                  (side*(.104 if east else .158),-.416,1.242),(side*.102,-.467,1.032),
                  (side*.118,-.414,.874),(side*.124,-.246,.803),(side*.173,-.095,.955)]
        points = [front(x,z,.011) if y<-.36 else Vector((x,y,z)) for x,y,z in points]
        for a,b in zip(points,points[1:]):
            vertices = (a+Vector((-.015,0,0)),a+Vector((.015,0,0)),b+Vector((.015,0,0)),b+Vector((-.015,0,0)))
            strap.plate(vertices,Vector((0,-.005,0)),"hide")
    cover_mark(kit,east,front)
    pad = UnitMesh("Dyed carrier's padded canvas")
    cloth = pad.brush("Chest")
    rows=[]
    for z in (.912,.95,1.111,1.271):
        rows.append([front(x,z,.015) for x in (-.148,-.074,0,.074,.148)])
    positions = [p for row in rows for p in row]
    faces = [(r*5+j,r*5+j+1,r*5+j+6,r*5+j+5) for r in range(3) for j in range(4)]
    n = len(positions)
    boundary = [0,1,2,3,4,9,14,19,18,17,16,15,10,5]
    sides = [(a,b,b+n,a+n) for a,b in zip(boundary,boundary[1:]+boundary[:1])]
    cloth.solid([*positions,*[p+Vector((0,.007,0)) for p in positions]],
                [*faces,*[tuple(n+i for i in reversed(f)) for f in faces],*sides],"team")
    canvas=finish_kit(pad,rig)
    canvas.data.materials[0]=model.data.materials["MAT_TEAM_COLOR"]
    chest = rig.data.bones["Chest"].head_local
    for side,sign in (("L",1),("R",-1)):
        rig["cradle_"+side] = tuple(GAME_SCALE*(Vector((sign*.207,-.325,1.015))-chest))
    return merge([barrel,canvas,finish_kit(kit,rig),model])


def pavise(base,rig,scratch):
    from task269_militia_steppe_shield import FILE
    names = ["Rodin Aegis shield","Aegis shield · continuous dyed canvas","Aegis shield cross"]
    with bpy.data.libraries.load(str(FILE),link=False) as (_,inc):
        inc.objects = names
    source = [o for o in inc.objects if o]
    coords = {tuple(round(float(c),5) for c in v.co) for o in source for v in o.data.vertices}
    cloth = np.array([v.co for v in source[1].data.vertices])
    for obj in source:
        bpy.data.objects.remove(obj,do_unlink=True)
    model = dress_west(base,rig,"v2_shield_swordsman_west_europe",scratch)
    center = Vector((cloth.max(0)+cloth.min(0))*.5)
    normal = Vector(np.linalg.svd(cloth-cloth.mean(0))[2][-1])
    right = Vector((0,0,1)).cross(normal).normalized()
    up = normal.cross(right).normalized()
    xy = np.array([((Vector(p)-center).dot(right),(Vector(p)-center).dot(up)) for p in cloth])
    extent = np.maximum(np.abs(xy.min(0)),np.abs(xy.max(0)))
    edited = 0
    for v in model.data.vertices:
        if tuple(round(float(c),5) for c in v.co) not in coords:
            continue
        d = v.co-center
        x,z = d.dot(right),d.dot(up)
        # Flatten the taper to near-vertical sides, leaving round clipped corners.
        broad = 1.29+1.18*(max(0.,-z/extent[1])**1.25)
        broad = min(broad,1.38*extent[0]/max(.001,abs(x)))
        # Spread the bottom half of the donor escutcheon onto a level foot.
        # Keep a small gradient at the tip, rather than clipping vertices to a plane.
        height = z
        if z<0:
            h = extent[1]
            height = -.96*h*(.93*tanh(-z/(.36*h))+.07*(-z/h))
        v.co = center+right*x*broad+up*(1.30*height)+normal*d.dot(normal)
        edited += 1
    if edited<60:
        raise ValueError(f"Source shield not found in uniform: {edited}")
    model.data.update()
    # Needle-thin overlock returns in the skirt source have areas below
    # 0.00021 square millimetres in game. Splitting the broader dyed panels at
    # those corners leaves Blender unable to calculate a posed corner normal.
    edit=bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    tips=[f for f in edit.faces if abs(f.calc_center_median().x)<.08 and f.calc_area()<1.e-8]
    bmesh.ops.delete(edit,geom=tips,context="FACES")
    edit.to_mesh(model.data)
    edit.free()
    return model


def field_uniform(identity,base,rig,scratch):
    east = identity.endswith("steppe_nomad")
    if "pavise_warden" in identity:
        model = pavise(base,rig,scratch)
        livery(model,False)
        return model
    if east:
        from task269_line_steppe import dress
        model = dress(base,rig,True,scratch)
    else:
        from task269_core_spearman import dress
        model = dress(base,rig,scratch)
    livery(model,east)
    if "petard" in identity:
        if east:
            # The carried cask hides the central placket. Dye the intact upper
            # sleeves and both outside riding gores instead of painting the wood.
            dye=model.data.materials.find("MAT_TEAM_COLOR")
            for f in model.data.polygons:
                if not model.data.materials[f.material_index].name.startswith("Steppe fitted cloth"):
                    continue
                x,y,z=f.center
                sleeve=abs(x)>.19 and 1.065<z<1.46
                coat=abs(x)<.30 and abs(y-.025)>.049 and (.64<z<.976 or 1.10<z<1.49)
                if sleeve or coat:
                    f.material_index=dye
        return baggage(model,rig,east,scratch)
    return halberd(model,rig,east)


def build(identity,raw_dir,threads,outfit,speed,role):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(exist_ok=True,parents=True)
    donor = motion_source(identity,raw_dir)
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",threads,MOTION_FPS
    base = bpy.data.objects["Human base surface"]
    rig = base.parent
    rig.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    motions,hips = _read_clips(donor,scene,names=COMMON,feet_only=True)
    king = role=="king"
    if king:
        # The old ceremonial gait remains available in the compatibility run slot.
        motions["run"] = resample(motions["walk"],21)
    motions["walk"] = resample(motions["walk"],18 if king else 20)
    if king:
        last,first = motions["walk"][-1],motions["walk"][0]
        motions["walk"][-1] = (last[0],first[1],first[2])
    scene.frame_set(1)
    model = outfit(identity,base,rig,raw_dir)
    model.name = identity
    finish_skin(model,rig)
    fit_rig(model,rig)
    model.data.calc_loop_triangles()
    print("[kit triangles]",identity,len(model.data.loop_triangles),flush=True)
    bake_scene_geometry(model,raw_dir/"wardrobe-ao.png",resolution=512,ao_strength=.64)
    attach_geometry_ao(model,raw_dir/"wardrobe-ao.png")
    rig.data.pose_position = "POSE"
    retarget_villager(rig,model,donor,clips=(motions,hips),names=COMMON,feet_only=True)
    march(rig,model,speed,king=king,polearm=role=="halberdier")
    if king:
        from task269_b6_motion import step_cloth
        step_cloth(rig)
        march(rig,model,.60,king=True,clip="run")
    if role=="petard":
        from task269_b4_motion import cradle
        cradle(rig)
    select(model,rig)
    pack_png_textures(768)
    path = raw_dir/(identity+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_vertex_color="NONE",
        export_tangents=True,export_yup=True,export_skins=True,export_force_sampling=True,
        export_animation_mode="ACTIONS",export_anim_slide_to_zero=True)
    print("[wardrobe]",verify(path,identity,COMMON,"FieldLivery"),flush=True)
    return path


def build_unit(identity,raw_dir,threads=2):
    role = next(s for s in SPEED if identity.startswith("v2_"+s+"_"))
    return build(identity,raw_dir,threads,field_uniform,SPEED[role],role)
