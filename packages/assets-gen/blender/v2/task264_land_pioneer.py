"""The Aegis field pioneer: fitted workwear, a shouldered mattock and a loaded timber frame."""

import argparse
from math import cos, radians, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import bmesh
import bpy
from mathutils import Quaternion, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from mesh import UV_SURFACE
from single_mesh import combine
from unit_mesh import UnitMesh
from task264_land_output import publish
from units_build import bake_vat
from villagers.aegis_infantry_gear import war_hat
from villagers.body import GAME_SCALE, ease, fit, merge, select, shell
from villagers.build import MOTION_SOURCES, fit_rig
from villagers.garments import GRIP
from villagers.motion import _curve_interpolation, _place_end, _target_rotation, retarget_villager
from villagers.textiles import SWATCH, assign_atlas, make_atlas


IDENTITY = "v2_field_pioneer_west_europe"
AUTHORING = HERE / "authoring" / "desktop"
SCRATCH = HERE.parents[3] / "tmp/task-264/land/pioneer"
MOVES = {"idle": "Breathe under the timber frame with the mattock on the shoulder.",
         "walk": "March under load, steadying the tool against the shoulder.",
         "gather": "Reach forward, bite into the soil and draw it back.",
         "build": "Lift and tamp twice with the flat adze.",
         "attack": "Take the mattock off the shoulder for one descending swing.",
         "death": "Fall with the strapped timber frame and the tool."}
CARRY_AXIS = Vector((-.29, 1, .36)).normalized()
HAND = fit(GRIP)


def timber_frame(brush):
    # Each split stake has its own lean, broad bark face and fresh, offset end cut.
    for i, (base_x, tip_x, height) in enumerate(((-.122, -.080, 1.996),
                                                  (.003, .105, 2.143),
                                                  (.132, .284, 2.068))):
        base_z = .785 + .021 * (i % 2)
        r = (.075, .078, .072)[i]
        top_y = .367 + i * .011
        rings = []
        for t, size in ((0, .81), (.49, .98), (.88, 1)):
            x = base_x + (tip_x - base_x) * t
            y = .201 + (top_y - .201) * t
            z = base_z + (height - base_z) * t
            rings.append([Vector((x + r * size * cos(a), y + r * size * .86 * sin(a),
                                  z + .015 * sin(2*a + i) * t))
                          for a in (.21 + tau * j / 7 for j in range(7))])
        brush.sections(rings, ("pioneer_bark", "ash", "pioneer_bark")[i], (True, False))
        crown = (tip_x + r * .19, top_y, height)
        brush.solid([*rings[-1], crown], [(j, (j+1) % 7, 7) for j in range(7)], "pioneer_split")
    for side in (-1, 1):
        brush.rod((side*.19, .183, .76), (side*.213+.06, .307, 1.708),
                  .034, .033, "ash", 5)
    for z, shift in ((.926, .0), (1.554, .048)):
        y = .22 + .17*(z-.80)
        # Outer batten and the two leather loops bear directly against the stakes.
        brush.rod((-.210+shift, y+.086, z), (.217+shift, y+.086, z+.012),
                  .034, .035, "ash", 5)
        for x in (-.157+shift, .157+shift):
            brush.plate([(x-.020, y-.074, z-.018), (x+.020,y-.074,z-.018),
                         (x+.020,y+.121,z+.036),(x-.020,y+.121,z+.036)], (0,0,.025), "belt")
            brush.jewel((x,y+.114,z+.036),(.015,.008,.013),"fitting")


def sling(brush, side):
    # Follows the mantle at the shoulder and broadens forward where it bears the load.
    stripe = [(side*.112,.183,1.346), (side*.147,.111,1.455),
              (side*.153,.010,1.494), (side*.128,-.105,1.452),
              (side*.110,-.182,1.365), (side*.082,-.211,1.296),
              (side*.028,-.207,1.180), (-side*.046,-.179,1.078)]
    rows = [[(x-.023,y,z), (x+.023,y,z), (x+.023,y+.008,z-.006),
             (x-.023,y+.008,z-.006)] for x,y,z in stripe]
    brush.sections(rows, "hide")
    x, y, z = stripe[5]
    brush.plate([(x-.031,y-.008,z-.023),(x+.028,y-.008,z-.010),
                 (x+.034,y-.004,z+.023),(x-.022,y-.004,z+.010)],
                (0,.008,0), "fitting")


def spade(brush):
    # The spare shovel rides blade-down at the hip, outside the timber bundle.
    corner = Vector((.271,.178,.907))
    top = Vector((.140,.334,1.764))
    brush.rod(corner, top, .020,.022,"ash",8)
    brush.rod(corner-Vector((0,0,.040)),corner.lerp(top,.100),.031,.020,"steel",7)
    outline = [(-.097, .018), (-.106,-.056), (-.085,-.159), (-.022,-.226),
               (.037,-.218), (.098,-.148), (.102,-.038), (.082,.020)]
    verts = [corner + Vector((u*.85, -u*.55, z)) for u,z in outline]
    brush.plate(verts, (.008,.015,0), "steel")
    brush.plate([verts[j] for j in (2,3,4,5)] + [corner+Vector((.012,-.016,-.143))],
                (.004,.008,0),"edge")
    brush.rod(corner+Vector((-.008,-.011,.012)),corner+Vector((.012,-.008,-.152)),
              .018,.005,"steel",6)


def mattock(brush):
    grip = HAND
    peak = grip + CARRY_AXIS * .890
    butt = grip - CARRY_AXIS * .300
    brush.rod(butt, peak+.028*CARRY_AXIS, .022,.026,"ash",9)
    brush.rod(butt, butt+.086*CARRY_AXIS, .025,.023,"hide",8)
    brush.rod(peak-.085*CARRY_AXIS, peak+.035*CARRY_AXIS, .034,.040,"steel",8)
    # Cross-section changes from a tapered beak to a broad, flattened adze.
    across = Vector((1,.29,0)).normalized()
    flat = CARRY_AXIS.cross(across).normalized()
    rings = []
    for reach,drop,w,d in ((-.321,-.104,.003,.002),(-.240,-.041,.022,.015),
                           (-.131,-.002,.031,.025),(-.040,.014,.035,.033),
                           (.045,.010,.038,.031),(.159,-.027,.064,.022),
                           (.245,-.077,.082,.007)):
        center = peak + across*reach + Vector((0,0,drop))
        rings.append([center + CARRY_AXIS*(u*w) + flat*(v*d)
                      for u,v in ((-1,-.55),(-.7,1),(.7,1),(1,-.55),(0,-1))])
    brush.sections(rings[:-1], "steel", (True,False))
    brush.sections(rings[-2:], "edge", (False,True))


def gear_chart(face, vertices):
    points = [vertices[index] for index in face]
    normal = (points[1]-points[0]).cross(points[2]-points[0])
    across = max(range(3), key=lambda axis: abs(normal[axis]))
    u,v = ((1,2),(0,2),(0,1))[across]
    uv = [(p[u], p[v]) for p in points]
    ranges = [(min(p[i] for p in uv), max(p[i] for p in uv)) for i in range(2)]
    return [tuple(.045 + .91 * (p[i]-lo) / max(hi-lo, .19 if i == 0 else .60)
                  for i,(lo,hi) in enumerate(ranges)) for p in uv]


def make_gear():
    kit = UnitMesh("Surveyor harness and field tools")
    war_hat(kit)
    # Fit the iron crown outside the retained linen coif.
    for index in kit.groups["Head"]:
        p = kit.vertices[index]
        p.x *= 1.13
        p.y = .025+(p.y-.025)*1.15
        p.z += .012
    chest = kit.brush("Chest")
    timber_frame(chest)
    for side in (-1,1):
        sling(chest, side)
    spade(chest)
    mattock(kit.brush("WorkTool"))
    obj = shell(kit.name,kit.vertices,kit.faces)
    for name, ids in kit.groups.items():
        obj.vertex_groups.new(name=name).add(ids,1,"REPLACE")
    swatches = {"pioneer_bark": ("75604a","wood"), "pioneer_split": ("dcbf8b","wood")}
    with patch.dict(SWATCH,swatches):
        material,cells = make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(material)
    charts = [gear_chart(face,kit.vertices) for face in kit.faces]
    assign_atlas(obj,kit.face_materials,charts,None,cells)
    obj.data.set_sharp_from_angle(angle=.82)
    return obj


def dress(rig):
    pieces = [obj for obj in bpy.context.scene.objects if obj.type=="MESH"]
    team = bpy.data.materials["MAT_TEAM_COLOR"]
    for obj in pieces:
        # Preserve the body-boundary fit; spend the desktop geometry on the occupational silhouette.
        if obj.name == "Skin" or obj.name.startswith(("Hood","Apron","Belt")):
            select(obj)
            modifier = obj.modifiers.new("RTS scale simplification","DECIMATE")
            modifier.ratio = .62 if obj.name == "Skin" else .73
            bpy.ops.object.modifier_move_to_index(modifier=modifier.name,index=0)
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        if obj.name.startswith(("Apron","Mantle")):
            if team.name not in obj.data.materials:
                obj.data.materials.append(team)
            slot = obj.data.materials.find(team.name)
            uv = obj.data.uv_layers[UV_SURFACE]
            for face in obj.data.polygons:
                x,y,z = face.center
                field = abs(x-.014)<.140 and z>.594 if obj.name.startswith("Apron") else z>1.40
                if field and face.material_index!=slot:
                    face.material_index = slot
                    for i in face.loop_indices:
                        vertex = obj.data.vertices[obj.data.loops[i].vertex_index].co
                        uv.data[i].uv = (.5+vertex.x*1.28, .18+(vertex.z-.53)*.66)
        if obj.name.startswith("Hood"):
            for v in obj.data.vertices:
                t = ease(1.645,1.74,v.co.z)
                v.co.x *= 1-.13*t
                v.co.y = .025+(v.co.y-.025)*(1-.22*t)
                v.co.z -= .04*t
    body = merge([make_gear(), *pieces])
    body.name = IDENTITY
    body.parent = rig
    edit = bmesh.new()
    edit.from_mesh(body.data)
    bmesh.ops.triangulate(edit, faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(body.data)
    edit.free()
    body.data.update()
    return body


def working_pose(name, phase):
    """Tools start and finish on the shoulder, preventing a jump at clip transitions."""
    if name == "build":
        local = (phase*2) % 1
        engage = ease(0,.13,phase)*(1-ease(.85,1,phase))
        sweep = ease(.28,.53,local)*(1-ease(.56,.91,local))
        return engage, 64 + 162*sweep, sweep
    timings = (.18,.64,.73,.97) if name == "gather" else (.29,.56,.64,.94)
    a,b,c,d = timings
    engage = ease(.01,a,phase)*(1-ease(c,1,phase))
    sweep = ease(a,b,phase)*(1-ease(c,d,phase))
    return engage, (66 if name=="gather" else 82) + (159 if name=="gather" else 151)*sweep, sweep


def pose_tools(rig, body, *, ground_walk=False):
    scene = bpy.context.scene
    anim = rig.animation_data
    rest = rig.data.bones
    right = tuple(rig.pose.bones[x+".R"] for x in ("Arm","Fore","Hand"))
    left = tuple(rig.pose.bones[x+".L"] for x in ("Arm","Fore","Hand"))
    chest = rig.pose.bones["Chest"]
    inverse_chest = chest.bone.matrix_local.inverted()
    grip = rest["WorkTool"].head_local
    tool = rig.pose.bones["WorkTool"]
    tool_group = body.vertex_groups["WorkTool"].index
    tool_vertices = [v.co-grip for v in body.data.vertices
                     if any(g.group==tool_group for g in v.groups)]
    root = rig.pose.bones["Root"]
    rest_up = root.bone.matrix_local.to_quaternion().inverted() @ Vector((0,0,1))
    # fit_rig grounds around the soles. Recover its translation rather than assuming the source center.
    shift = grip - HAND*GAME_SCALE
    carry = Vector((-.255,-.258,1.365))
    for track in anim.nla_tracks:
        name = track.name
        strip = track.strips[0]
        anim.action, anim.action_slot = strip.action,strip.action_slot
        first,last = (round(f) for f in strip.action.frame_range)
        for f in range(first,last+1):
            scene.frame_set(f)
            phase = (f-first)/(last-first)
            frame = chest.matrix @ inverse_chest
            engaged,pitch,impact = 0.,0.,0.
            if name in ("gather","build","attack"):
                engaged,pitch,impact = working_pose(name,phase)
            sway = (.025 if name=="walk" else .006)*sin(tau*phase)
            lifting = Vector((-.122,-.233,1.495))
            contact = Vector((-.108,-.376,1.053))
            if name == "build":
                contact += Vector((.047,.075,.035))
            place = carry + Vector((0,0,sway))
            place = place.lerp(lifting.lerp(contact,impact),engaged)
            rotation = frame.to_quaternion() @ Quaternion((1,0,0),radians(engaged*pitch))
            # Let the haft turn inside the fist on a long swing. Rotating the wrist through
            # the full arc would fold the cloth and skin at the forearm into each other.
            wrist_rotation = frame.to_quaternion() @ Quaternion((1,0,0),radians(engaged*(48-62*impact)))
            target = frame @ (place*GAME_SCALE+shift)
            if engaged:
                # Contact is measured against the world floor, not the leaning torso.
                # This lets the bit enter the soil slightly without burying the head.
                lowest = target.z + min((rotation@v).z for v in tool_vertices)
                target.z += max(0.,-.004-lowest)
            wrist = target - wrist_rotation @ (grip-rest["Hand.R"].head_local)
            _place_end(right,wrist,pole=frame.to_quaternion() @ Vector((-.65,.16,-1)),
                       end_rotation=wrist_rotation @ rest["Hand.R"].matrix_local.to_quaternion())
            _target_rotation(tool,wrist_rotation @ rest["Hand.R"].matrix_local.to_quaternion(),
                             rotation @ tool.bone.matrix_local.to_quaternion())
            limbs = list(right)
            limbs.append(tool)
            if name in ("build","attack","gather") and engaged>0:
                # The guiding hand takes the haft a palm-width beyond the tool hand.
                guide = target + rotation @ (CARRY_AXIS*.160*GAME_SCALE)
                palm_offset = Vector((.010,-.026,-.069))*GAME_SCALE
                lrot = left[-1].matrix.to_quaternion() @ rest["Hand.L"].matrix_local.to_quaternion().inverted()
                guide = left[-1].head.lerp(guide-lrot@palm_offset,engaged)
                _place_end(left,guide,pole=frame.to_quaternion()@Vector((.63,-.15,-1)))
                limbs += left
            for joint in limbs:
                joint.keyframe_insert("rotation_quaternion",frame=f,group=joint.name)
            if name=="death" or (ground_walk and name=="walk"):
                # Contact follows the fitted soles and carried tools as the worker moves.
                bpy.context.view_layer.update()
                posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
                root.location -= rest_up * min(v.co.z for v in posed.data.vertices)
                root.keyframe_insert("location",frame=f,group="Root")
        _curve_interpolation(anim)
        anim.action = None
    scene.frame_set(1)


def build(output_dir: Path, *, threads=2):
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True,exist_ok=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(AUTHORING/"aegis-villager-workwear.blend"))
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    rig = bpy.data.objects["Human base rig"]
    rig.data.pose_position = "REST"
    rig["right_grip_point"] = tuple(HAND)
    body = dress(rig)
    finish_pioneer(body,rig,output_dir,IDENTITY,SCRATCH,MOTION_SOURCES/"v2_villager_west_europe.glb")


def finish_pioneer(body,rig,output_dir,identity,scratch,motion_source,*,ground_walk=False):
    """Fit the retained locomotion to the worker, then bake its world-space tool contacts."""
    fit_rig(body,rig)
    with TemporaryDirectory(dir=scratch) as work:
        stage = Path(work)
        mask = stage/"pioneer-ao.png"
        bake_scene_geometry(body,mask,resolution=512,ao_strength=.65)
        attach_geometry_ao(body,mask)
        for mat in body.data.materials:
            mat.use_backface_culling = True
        rig.data.pose_position = "POSE"
        retarget_villager(rig,body,motion_source,names=tuple(MOVES),feet_only=True)
        pose_tools(rig,body,ground_walk=ground_walk)
        select(body,rig)
        pack_png_textures(768)
        raw = stage/(identity+"-raw.glb")
        bpy.ops.export_scene.gltf(filepath=str(raw),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,
                                  export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS")
        packed = stage/(identity+".glb")
        report = combine(raw,packed,density=.8)
        glb,info = verify_glb(packed,6000)
        primitive, = glb["meshes"][0]["primitives"]
        if (set(x["name"] for x in glb["animations"])!=set(MOVES) or info["uvSets"]!=2
                or primitive["extras"].get("empireTeamColorAttribute")!="COLOR_0.r"):
            raise ValueError("Pioneer lost a clip, the ambient UV or the packed team-color mask")
        bake_vat(packed,archive=stage/"vat",desktop=stage/"vat")
        publish(packed, stage/"vat"/identity, output_dir)
        print(f"PIONEER {identity}: {info}, team triangles={report['teamTriangles']}",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=AUTHORING)
    parser.add_argument("--threads",type=int,default=2)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,threads=args.threads)
