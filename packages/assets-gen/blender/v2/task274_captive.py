"""Bake v2_captive from the anatomical source. Blender -b -P this_file -- [--output DIR]."""
import argparse
from math import cos, radians, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]
sys.dont_write_bytecode = True

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_b4 import finish_kit
from task269_line import finish_skin
from task271_official_clothes import panel
from task274_foot_livery import dye_fittings
from unit_mesh import UnitMesh
from vat_bake import run as bake
from villagers.aegis_infantry import use_team_material
from villagers.body import GAME_SCALE, body_subset, ease, head_proportions, merge, select, soften_skin
from villagers.motion import _curve_interpolation, _place_end
from villagers.mounted_workwear import reduce
from villagers.textiles import SWATCH, make_atlas

FPS = 30
DYE = "team"
PIGMENTS = {
    "flax": ("bea67f", "linen"), "hem": ("997e5b", "edge"), "cord": ("8a693e", "linen"),
    "knot": ("ba9663", "linen"), "hair": ("45372e", "wool"), "locks": ("574736", "wool"),
}


def smock(rig, cloth):
    # Unbleached short split hem with loose shoulders, gathered at the waist.
    profile = [
        (.738,.244,.187), (.724,.252,.196), (.744,.254,.198), (.844,.232,.185),
        (.976,.198,.148), (1.050,.180,.139), (1.115,.186,.153), (1.257,.208,.163),
        (1.376,.231,.167), (1.430,.211,.143), (1.480,.135,.095), (1.513,.087,.076),
    ]
    rows = []
    for z, width, depth in profile:
        row = []
        for i in range(24):
            a = tau*i/24
            hem = 1-ease(.75,1.04,z)
            fold = .007*cos(7*a+.32) * (.3+.7*hem)
            split = hem*(.052*abs(sin(a))**18+.009*cos(5*a+.25))
            row.append(((width+fold)*sin(a), .025-(depth+fold)*cos(a), z+split))
        rows.append(row)

    def weights(_, p):
        leg = .97*(1-ease(.775,1.04,p.z))
        left = ease(-.046,.046,p.x)
        chest = ease(1.09,1.37,p.z)
        return {"Thigh.R":leg*(1-left), "Thigh.L":leg*left, "Spine":1-leg-chest, "Chest":chest}

    return panel("Split flax smock", rows, ["hem","hem"]+["flax"]*8+["hem"], rig, cloth, weights)


def sleeve(rig, side, cloth):
    bones = rig.data.bones
    upper, elbow = [bones[name+"."+side].head_local for name in ("Arm","Fore")]
    axis = (elbow-upper).normalized()
    across = Vector((0,-1,0))
    across = (across-axis*axis.dot(across)).normalized()
    normal = axis.cross(across)
    rows = []
    for t,r in ((-.19,.063),(.10,.090),(.43,.085),(.61,.077),(.60,.070)):
        mid = upper.lerp(elbow,t)
        rows.append([mid+r*(across*cos(tau*j/14)+normal*sin(tau*j/14)) for j in range(14)])
    chest = (.94,.37,.035,0.,0.)
    return panel("Turned flax sleeve "+side,rows,["flax","flax","hem","hem"],rig,cloth,
                 lambda i,_: {"Chest":chest[i], "Arm."+side:1-chest[i]})


def wrist_point(chest, side, scale):
    return chest.head_local + scale*Vector((.060 if side=="L" else -.060, -.281, -.157))


def fittings(rig, base):
    kit = UnitMesh("Flax ties and hair")
    chest = kit.brush("Chest")
    # This is the only dyed region: a ring at the neckline, knotted off-centre with two tails.
    chest.loft(((0,.028,1.473,.106,.089),(0,.030,1.492,.098,.088),
                (0,.033,1.518,.094,.083),(0,.034,1.532,.088,.081)),
               DYE,18,(False,False))
    chest.jewel((.062,-.056,1.478),(.035,.023,.027),DYE)
    chest.plate([(.037,-.065,1.485),(.083,-.071,1.484),(.10,-.119,1.395),
                 (.076,-.153,1.331),(.049,-.145,1.348),(.058,-.112,1.412)],(0,.008,0),DYE)
    chest.plate([(.067,-.063,1.477),(.089,-.058,1.478),(.140,-.075,1.429),
                 (.151,-.084,1.390),(.116,-.103,1.414)],(0,.008,0),DYE)
    waist = kit.brush("Spine")
    waist.loft(((0,.024,1.038,.183,.144),(0,.024,1.050,.186,.148),
                (0,.024,1.066,.183,.144)),"cord",24,(False,False))
    waist.jewel((-.106,-.097,1.05),(.024,.018,.020),"knot")
    waist.rod((-.105,-.098,1.04),(-.132,-.102,.968),.008,.006,"cord",6)
    # The connector follows the same chest-space wrist targets as the arm IK.
    left, right = [wrist_point(rig.data.bones["Chest"],s,1) for s in ("L","R")]
    for i in (-1,0,1):
        shift = Vector((0,-.005,i*.010))
        chest.rod(left+shift,right+shift,.008,.008,"cord",6)
    chest.jewel((left+right)*.5+Vector((0,-.012,.004)),(.023,.017,.018),"knot")
    for side in ("L","R"):
        hand = rig.data.bones["Hand."+side]
        axis = (hand.tail_local-hand.head_local).normalized()
        wrist = kit.brush("Hand."+side)
        for start in (-.010,.003,.016):
            p = hand.head_local+axis*start
            wrist.rod(p,p+axis*.011,.044,.044,"cord",10,(False,False))
    # Project the crop onto the *actual* head: no cap brim or overhanging loaf.
    hair = kit.brush("Head")
    skull = BVHTree.FromPolygons([v.co for v in base.data.vertices],
                                 [p.vertices[:] for p in base.data.polygons])
    center = Vector((.001,.023,1.659))
    count = 28
    def lock(i, t, lift=0.):
        a = tau*i/count
        edge = -.10+.47*cos(a)-.13*sin(a)**4+.085*sin(5*a+.3)
        phi = edge+(1.52-edge)*t
        ray = Vector((sin(a)*cos(phi),-cos(a)*cos(phi),sin(phi)))
        hit,normal,_,_ = skull.ray_cast(center+.28*ray,-ray,.30)
        if hit is None:
            raise ValueError("Scalp projection missed the source head")
        return hit + normal*(.008+lift)
    hair.sections([[lock(i,t) for i in range(count)] for t in (0,.08,.22,.43,.68,.86,1.)],
                  "hair",(False,True))
    for i in range(0,count,2):
        # A few overlapping combed tufts give the crown a directed grain.
        hair.plate([lock(i+.5,.78,.002),lock(i+.82,.55,.005),lock(i+.34,.23,.003),
                    lock(i-.28,.04,.002),lock(i+.02,.36,.003)],(0,0,.0015),"locks")
    gear = finish_kit(kit,rig)
    dye,_ = make_atlas("Neck kerchief", [DYE], team=True)
    dye_fittings(gear,kit,dye)
    return gear


def bare_legs(skin):
    # The scan has grey fitted trousers painted onto the bare anatomical legs.
    # Re-pigment those grey texels only, preserving toes, UV detail and the skin normal map.
    original = skin.data.materials[0]
    material = original.copy()
    material.name = "Bare legs and feet"
    shader = material.node_tree.nodes.get("Principled BSDF")
    texture = shader.inputs["Base Color"].links[0].from_node
    source = texture.image
    pixels = np.empty((source.size[1],source.size[0],4),dtype=np.float32)
    source.pixels.foreach_get(pixels.ravel())
    rgb = pixels[:,:,:3]
    grey = (rgb.max(2)-rgb.min(2)) / np.maximum(rgb.max(2),.002)
    replace = np.clip((.38-grey)/.15,0,1)[:,:,None]
    luminance = np.clip(rgb @ np.array((.2126,.7152,.0722)),.008,.5)
    # Match this scan's own bare ankles rather than choosing a generic skin swatch.
    uv = skin.data.uv_layers.active
    def midsample(low, high):
        samples = []
        h,w = pixels.shape[:2]
        for face in skin.data.polygons:
            if low < face.center.z < high:
                u,v = sum((uv.data[i].uv for i in face.loop_indices),Vector((0,0))) / len(face.loop_indices)
                samples.append(rgb[round(v*(h-1)),round(u*(w-1))])
        return np.median(samples,axis=0)
    ankle = midsample(.055,.12)
    trouser_luma = midsample(.28,.42) @ np.array((.2126,.7152,.0722))
    pigment = ankle * np.clip((luminance/trouser_luma)**.28,.70,1.14)[:,:,None]
    rgb[:] = (1-replace)*rgb + replace*pigment
    image = bpy.data.images.new("Bare calf pigment",*source.size,alpha=True)
    image.colorspace_settings.name = source.colorspace_settings.name
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    texture.image = image
    index = len(skin.data.materials)
    skin.data.materials.append(material)
    for face in skin.data.polygons:
        if face.center.z < .81:
            face.material_index = index


def dress(base, rig):
    for v in base.data.vertices:
        v.co = head_proportions(v.co)
    base.data.update()
    tags = []
    for p in base.data.polygons:
        x,y,z = p.center
        # Below the split hem the original thighs, shins, toes and soles remain exposed.
        side = "L" if x>0 else "R"
        arm,fore = [rig.data.bones[k+"."+side].head_local for k in ("Arm","Fore")]
        bare_arm = abs(x)>.22 and z>.72 and (p.center-arm.lerp(fore,.40)).dot(fore-arm)>0
        bare = bare_arm or z<.78 or (z>1.486 and abs(x)<.14)
        tags.append(None if bare else "covered")
    skin = body_subset(base,tags,skin=True)
    soften_skin(skin)
    bare_legs(skin)
    reduce(skin,3930)
    with patch.dict(SWATCH,PIGMENTS):
        cloth = make_atlas("Undyed open-weave linen", ["hem","flax"])
        pieces = [smock(rig,cloth),sleeve(rig,"L",cloth),sleeve(rig,"R",cloth),fittings(rig,base)]
    return merge([*pieces,skin])


def nod(bone, angle):
    axis = bone.bone.matrix_local.to_quaternion().inverted() @ Vector((1,0,0))
    bone.rotation_quaternion = Quaternion(axis,angle)


def animate(rig, body, name, intervals):
    idle = name=="idle"
    bones = rig.pose.bones
    legs = {s:[bones[k+"."+s] for k in ("Thigh","Shin","Foot")] for s in ("L","R")}
    arms = {s:[bones[k+"."+s] for k in ("Arm","Fore","Hand")] for s in ("L","R")}
    scene = bpy.context.scene
    anim = rig.animation_data_create()
    action = bpy.data.actions.new(name)
    anim.action = action
    scale = GAME_SCALE
    # Select actual bare sole vertices, not an ankle pivot or a clothed donor's boot.
    soles = {s:[v.index for v in body.data.vertices if v.co.z<.018 and (v.co.x>0)==(s=="L")]
             for s in legs}
    patches = {s:[i for i in idx if body.data.vertices[i].co.z<.004] for s,idx in soles.items()}
    centers = {s:sum(body.data.vertices[i].co.y for i in ids)/len(ids) for s,ids in patches.items()}
    graph = bpy.context.evaluated_depsgraph_get()
    max_error = 0.
    for frame in range(intervals+1):
        phase = frame/intervals
        scene.frame_set(frame+1)
        for bone in bones:
            bone.matrix_basis = Matrix.Identity(4)
        root = bones["Root"]
        shift = (0.,-.008, -.235) if idle else (.0015*sin(tau*phase),0.,-.031+.002*cos(2*tau*phase))
        root.location = root.bone.matrix_local.to_quaternion().inverted() @ Vector(shift)
        nod(bones["Spine"],.12 if idle else .042)
        nod(bones["Chest"],(.21 if idle else .10)+.018*(1-cos(tau*phase)))
        nod(bones["Neck"],.22 if idle else .10)
        nod(bones["Head"],.25+.028*cos(tau*phase) if idle else .13+.012*cos(tau*phase))
        bpy.context.view_layer.update()
        chest = bones["Chest"]
        to_pose = chest.matrix @ chest.bone.matrix_local.inverted()
        for side,arm in arms.items():
            target = to_pose @ wrist_point(chest.bone,side,scale)
            left = 1 if side=="L" else -1
            # Hands point diagonally down and in toward the front, never swinging loose.
            rest_hand = arm[-1].bone.matrix_local.to_quaternion()
            orient = Quaternion((1,0,0),-.66) @ Quaternion((0,1,0),left*.33) @ rest_hand
            _place_end(arm,target,pole=to_pose.to_3x3() @ Vector((left,.18,-.7)),end_rotation=orient)
            bpy.context.view_layer.update()
            max_error = max(max_error,(arm[-1].head-target).length)
        for side,leg in legs.items():
            foot = leg[-1]
            ankle = foot.bone.head_local.copy()
            rest = foot.bone.matrix_local.to_quaternion()
            if idle:
                target = Vector((ankle.x,.040,.035))
                _place_end(leg,target,pole=Vector((0,-1,-.25)),end_rotation=Quaternion((1,0,0),radians(143)) @ rest)
            else:
                from task269_b4_motion import sole_offset
                t = (phase+(.5 if side=="L" else 0))%1
                back,lift = sole_offset(t,1.30,intervals,.245,False,upright=True)
                _place_end(leg,ankle+Vector((0,back,lift)),pole=Vector((0,-1,.05)),end_rotation=rest)
                bpy.context.view_layer.update()
                for _ in range(2):
                    mesh = body.evaluated_get(graph).data
                    y = sum(mesh.vertices[i].co.y for i in patches[side])/len(patches[side])
                    z = min(mesh.vertices[i].co.z for i in soles[side])
                    correction = Vector((0,centers[side]+back-y,lift-z))
                    _place_end(leg,foot.head+correction,pole=Vector((0,-1,.05)),end_rotation=rest)
                    bpy.context.view_layer.update()
        if idle:
            bpy.context.view_layer.update()
            floor = min(v.co.z for v in body.evaluated_get(graph).data.vertices)
            root.location += root.bone.matrix_local.to_quaternion().inverted() @ Vector((0,0,-floor))
        for bone in bones:
            bone.keyframe_insert("rotation_quaternion",frame=frame+1,group=bone.name)
        root.keyframe_insert("location",frame=frame+1,group=root.name)
    if max_error>.004:
        raise ValueError(f"{name}: a wrist missed the connection by {max_error:.5f} tiles")
    _curve_interpolation(anim)
    slot = anim.action_slot
    anim.action = None
    track = anim.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name,1,action)
    strip.action_slot = slot
    track.mute = True
    print(f"{name}: max wrist-to-rope correction {max_error:.6f} tiles",flush=True)


def build(output):
    output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output,prefix=".captive-") as temp:
        stage = Path(temp)
        bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
        scene = bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps = "FIXED",2,FPS
        base = bpy.data.objects["Human base surface"]
        rig = base.parent
        rig.animation_data_clear()
        rig.data.pose_position = "REST"
        model = dress(base,rig)
        bpy.data.objects.remove(base,do_unlink=True)
        model.name = "v2_captive"
        use_team_material(model)
        finish_skin(model,rig)
        for obj in (rig,model):
            obj.data.transform(Matrix.Scale(GAME_SCALE,4))
        floor = min(v.co.z for v in model.data.vertices)
        for obj in (rig,model):
            obj.data.transform(Matrix.Translation((0,0,-floor)))
        ao = stage/"ao.png"
        bake_scene_geometry(model,ao,resolution=512,ao_strength=.62)
        attach_geometry_ao(model,ao)
        rig.data.pose_position = "POSE"
        animate(rig,model,"idle",48)
        animate(rig,model,"walk",20)
        for track in rig.animation_data.nla_tracks:
            track.mute = False
        select(model,rig)
        pack_png_textures(768)
        raw = stage/"raw.glb"
        bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",use_selection=True,
            export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,
            export_force_sampling=True,export_animation_mode="NLA_TRACKS",export_anim_slide_to_zero=True)
        packed = stage/"v2_captive.glb"
        report = combine(raw,packed)
        if not report["teamTriangles"] or report["doubleSidedTriangles"]:
            raise ValueError(f"Invalid neck dye or facing: {report}")
        limit_material_atlases(packed)
        doc,counts = verify_glb(packed,6000)
        if {a["name"] for a in doc["animations"]}!={"idle","walk"}:
            raise ValueError("Expected just the two prisoner actions")
        bake(packed,stage/"vat",FPS,False)
        publish(packed,stage/"vat",output)
        print("CAPTIVE",counts,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output.resolve())
