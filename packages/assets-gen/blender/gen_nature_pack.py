"""
Generate stylized natural resource .glb models (pine_tree, gold_mine, stone_mine, berry_bush, sheep)
in a single headless Blender 5.3.0 execution.
"""

import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from common_utils import (
    add_box,
    add_cylinder,
    add_icosphere,
    export_glb,
    make_pbr_material,
    normalize_and_export_glb,
    reset_scene,
)


def build_pine_tree(out_path: str) -> None:
    reset_scene()
    mat_bark = make_pbr_material("MAT_BARK", (0.28, 0.17, 0.09, 1.0), roughness=0.92)
    mat_leaf_dark = make_pbr_material("MAT_PINE_DARK", (0.11, 0.29, 0.14, 1.0), roughness=0.82)
    mat_leaf_mid = make_pbr_material("MAT_PINE_MID", (0.15, 0.37, 0.17, 1.0), roughness=0.80)
    mat_leaf_top = make_pbr_material("MAT_PINE_TOP", (0.21, 0.45, 0.21, 1.0), roughness=0.78)

    add_cylinder("Trunk", 0.13, 0.07, 0.85, 6, (0.0, 0.0, 0.42), mat_bark)
    add_cylinder("Canopy_Low", 0.56, 0.16, 0.78, 7, (0.0, 0.0, 0.92), mat_leaf_dark)
    add_cylinder("Canopy_Mid", 0.44, 0.11, 0.72, 7, (0.0, 0.0, 1.44), mat_leaf_mid, rotation=(0.0, 0.0, 0.45))
    add_cylinder("Canopy_Top", 0.30, 0.02, 0.66, 7, (0.0, 0.0, 1.92), mat_leaf_top, rotation=(0.0, 0.0, 0.90))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_gold_mine(out_path: str) -> None:
    reset_scene()
    mat_rock = make_pbr_material("MAT_MINE_ROCK", (0.38, 0.34, 0.30, 1.0), roughness=0.90)
    mat_gold = make_pbr_material(
        "MAT_GOLD_ORE",
        (0.95, 0.75, 0.16, 1.0),
        roughness=0.28,
        metallic=0.85,
        emission_color=(0.95, 0.72, 0.12, 1.0),
        emission_strength=0.18,
    )

    add_icosphere("RockBase_Main", 0.42, 1, (-0.06, -0.04, 0.24), mat_rock, scale=(1.12, 0.96, 0.68))
    add_icosphere("RockBase_Side", 0.30, 1, (0.24, 0.16, 0.18), mat_rock, scale=(0.95, 1.05, 0.62))
    # Gleaming angular gold crystal veins poking out
    add_box("GoldVein_1", (0.24, 0.20, 0.38), (0.05, -0.02, 0.42), mat_gold, rotation=(0.25, -0.2, 0.5))
    add_box("GoldVein_2", (0.18, 0.16, 0.32), (-0.22, 0.12, 0.34), mat_gold, rotation=(-0.3, 0.35, 1.1))
    add_box("GoldVein_3", (0.20, 0.14, 0.26), (0.26, 0.12, 0.28), mat_gold, rotation=(0.4, 0.25, -0.6))

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_stone_mine(out_path: str) -> None:
    reset_scene()
    shadow = make_pbr_material("MAT_QUARRY_SHALE", (.24, .25, .27, 1))
    granite = make_pbr_material("MAT_QUARRY_GRANITE", (.45, .46, .46, 1))
    pale = make_pbr_material("MAT_QUARRY_SILVER", (.59, .59, .55, 1))
    quartz = make_pbr_material("MAT_QUARRY_QUARTZ", (.74, .73, .65, 1))
    # Battered corners and a shared dipping seam give the formation a cut face.
    rng = random.Random(214)
    for index, (cx, cy, width, depth, height, turn) in enumerate([
        (-.16,.09,.57,.42,.48,-.28), (.21,.10,.45,.36,.37,.31),
        (.02,-.18,.52,.30,.23,-.17), (-.35,-.12,.22,.19,.15,-.55),
        (.34,-.17,.22,.20,.12,-.36), (-.24,.34,.27,.17,.17,.35),
        (.08,.34,.26,.20,.22,.40),
    ]):
        corners = [(-.48,-.28),(-.25,-.51),(.32,-.46),(.52,-.18),
                   (.46,.30),(.27,.50),(-.33,.46),(-.51,.22)]
        levels = [(0,.88),(.17,1.02),(.52,.94),(.59,.96),(.84,.89),(1,.71)]
        bands = [0,1,3,1,2]
        if index >= 3:
            # Small fragments are too short to read a quartz seam at game scale.
            corners = [corners[j] for j in (0,1,3,4,6,7)]
            levels, bands = [(0,.88),(.53,1),(1,.79)], [0,2]
        count = len(corners)
        verts, faces, slots = [], [], []
        for level, radius in levels:
            for x, y in corners:
                px, py = x*width*radius, y*depth*radius
                z = height*level + (px*.12 - py*.12 + rng.uniform(-.008,.008))*min(1,level*4)
                verts.append((cx+px*math.cos(turn)-py*math.sin(turn), cy+px*math.sin(turn)+py*math.cos(turn), z))
        for ring, material in enumerate(bands):
            for j in range(count):
                k = count*ring+j
                next_k = count*ring+(j+1)%count
                faces.append((k,next_k,next_k+count,k+count))
                slots.append(material)
        faces += [tuple(range(count-1,-1,-1)),tuple(range(len(verts)-count,len(verts)))]
        slots += [0,2]
        sculpt_mesh(f"Granite ledge {index+1}", verts, faces, [shadow,granite,pale,quartz], slots)

    join_pieces("Silver granite outcrop")

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def build_berry_bush(out_path: str) -> None:
    reset_scene()
    foliage = make_pbr_material("MAT_CURRANT_FOLIAGE", (.11,.25,.095,1))
    laurel = make_pbr_material("MAT_CURRANT_LAUREL", (.20,.36,.11,1))
    fresh = make_pbr_material("MAT_CURRANT_NEW_LEAF", (.36,.47,.14,1))
    crimson = make_pbr_material("MAT_CURRANT_CRIMSON", (.55,.031,.044,1), roughness=.63)
    vermilion = make_pbr_material("MAT_CURRANT_VERMILION", (.82,.074,.049,1), roughness=.55)
    twig = make_pbr_material("MAT_CURRANT_BARK", (.24,.14,.075,1))
    add_cylinder("Cane",.050,.037,.23,6,(0,0,.115),twig)
    add_icosphere("Crown",.29,1,(0,0,.32),foliage,(1.08,1.04,.83))
    for i in range(5):
        a = 2*math.pi*i/5 - .84
        ca, sa = math.cos(a), math.sin(a)
        z = .26 + .035*math.sin(2*a)
        add_icosphere("Leaf cushion",.22,1,(.23*ca,.23*sa,z),laurel if i%2 else foliage,(1.05,1,.9))
        for side in (-1,1):
            x, y = .29*ca - side*.047*sa, .29*sa + side*.047*ca
            add_icosphere("Ripe currant",.068 if side==-1 else .052,1,(x,y,z+.15),crimson if side==-1 else vermilion)
        # The leaf blade's central ridge catches light from each camera angle.
        axis = Vector((ca,sa,.24))
        cross = Vector((-sa,ca,0))
        base = Vector((.06*ca,.06*sa,.48+.018*math.cos(a)))
        verts = [base, base+.14*axis+.054*cross, base+.26*axis,
                 base+.14*axis-.054*cross, base+.12*axis+Vector((0,0,.034))]
        sculpt_mesh("Pointed leaf",verts,[(0,4,1),(1,4,2),(2,4,3),(3,4,0)],[fresh,laurel],[0,0,1,1])
    join_pieces("Red currant bush")

    normalize_and_export_glb(out_path, center_xy=True, ground_z_zero=True)


def sculpt_mesh(name, vertices, faces, materials, slots):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for material in materials:
        mesh.materials.append(material)
    for face, slot in zip(mesh.polygons, slots):
        face.material_index = slot
    return obj


def join_pieces(name):
    """Bake rigid meshes into one grounded mesh, retaining face slots and groups."""
    bpy.context.view_layer.update()
    parts = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.data.transform(part.matrix_world)
        part.matrix_world = Matrix.Identity(4)
        part.select_set(True)
    active = parts[0]
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()
    active.name = name
    return active


def build_sheep(out_path):
    """A dark-faced sheep, with a single rigidly weighted mesh and six joints."""
    reset_scene()
    wool = make_pbr_material("MAT_FLEECE_ECRU", (.80,.72,.56,1), roughness=.96)
    cream = make_pbr_material("MAT_FLEECE_IVORY", (.92,.84,.68,1), roughness=.94)
    brown = make_pbr_material("MAT_SHEEP_MOCHA", (.15,.106,.080,1))
    hoof = make_pbr_material("MAT_SHEEP_HOOF", (.067,.055,.050,1))
    rose = make_pbr_material("MAT_SHEEP_EAR", (.49,.30,.24,1))
    black = make_pbr_material("MAT_SHEEP_EYE", (.019,.015,.013,1), roughness=.30)
    origins = {"Fleece":(0,.04,.32), "Face":(0,-.18,.40)}

    def bind(part, joint):
        group = part.vertex_groups.new(name=joint)
        group.add(list(range(len(part.data.vertices))), 1, 'REPLACE')
        return part

    def puff(name, pos, size, mat, joint="Fleece", level=1):
        return bind(add_icosphere(name,1,level,pos,mat,size),joint)

    puff("Fleece", (0,.04,.34), (.205,.305,.197), wool, level=2)
    for side in (-1,1):
        puff("Rump curl", (side*.106,.18,.383),(.124,.163,.125),wool)
        puff("Shoulder curl", (side*.120,-.096,.38),(.11,.139,.136),cream)
    puff("Docked tail",(0,.32,.326),(.067,.078,.092),cream)
    puff("Forehead",(0,-.228,.452),(.104,.118,.109),brown,"Face")
    muzzle = puff("Muzzle",(0,-.296,.387),(.079,.097,.092),brown,"Face")
    muzzle.rotation_euler.x = -.36
    puff("Crown of fleece",(0,-.207,.527),(.124,.104,.068),cream,"Face")
    for side in (-1,1):
        ear = puff("Pendant ear",(side*.124,-.215,.462),(.089,.041,.043),brown,"Face")
        ear.rotation_euler.y = side*.32
        # A triangular inset shows warm inner skin without a second solid ear.
        lining = [(side*.089,-.249,.475),(side*.193,-.229,.438),(side*.124,-.252,.447)]
        face = (0,2,1) if side > 0 else (0,1,2)
        bind(sculpt_mesh("Ear lining",lining,[face],[rose],[0]),"Face")
        puff("Bright eye",(side*.077,-.291,.463),(.014,.014,.014),black,"Face")
        for y, end in [(-.137,"Fore"),(.212,"Hind")]:
            joint = end + ("L" if side < 0 else "R")
            x = side*.111
            origins[joint] = (x,y,.251)
            bind(add_cylinder("Shank",.034,.045,.205,5,(x,y,.139),brown), joint)
            bind(add_box("Cloven hoof",(.062,.088,.052),(x,y-.009,.026),hoof), joint)
    body = join_pieces("Sheep")
    vertices = [v.co for v in body.data.vertices]
    shift = Vector(tuple(-(min(v[i] for v in vertices)+max(v[i] for v in vertices))/2 for i in (0,1)) + (-min(v.z for v in vertices),))
    body.data.transform(Matrix.Translation(shift))

    armature = bpy.data.armatures.new("Sheep joints")
    rig = bpy.data.objects.new("Sheep rig", armature)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for name, pos in origins.items():
        bone = armature.edit_bones.new(name)
        bone.head = Vector(pos) + shift
        bone.tail = bone.head + Vector((0,0,.075))
        if name == "Face":
            bone.parent = armature.edit_bones["Fleece"]
    bpy.ops.object.mode_set(mode='OBJECT')
    body.parent = rig
    modifier = body.modifiers.new('Gait', 'ARMATURE')
    modifier.object = rig

    # Cyclic endpoint equals frame one for both GLTF clips.
    rig.animation_data_create()
    for clip, period in [('idle',48), ('walk',24)]:
        action = bpy.data.actions.new(clip)
        action.use_fake_user = True
        rig.animation_data.action = action
        for step in range(9):
            phase = (step % 8) * math.tau / 8
            frame = 1 + step*period//8
            for name in origins:
                bone = rig.pose.bones[name]
                bone.rotation_mode = 'XYZ'
                if name == "Face":
                    angle = (.115 if clip=='idle' else .082)*math.sin(phase)
                    bone.rotation_euler = (angle,0,0)
                    bone.keyframe_insert('rotation_euler',frame=frame)
                elif name == "Fleece":
                    # Local Y follows the rest bone's vertical axis.
                    lift = (.009 if clip=='idle' else .014) * (1-math.cos(phase*(1 if clip=='idle' else 2)))/2
                    bone.location = (0, lift, 0)
                    bone.keyframe_insert('location',frame=frame)
                elif clip=='walk':
                    sign = 1 if name in ('ForeL','HindR') else -1
                    bone.rotation_euler = (.43*sign*math.sin(phase),0,0)
                    bone.keyframe_insert('rotation_euler',frame=frame)
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)
    export_glb(out_path, rigid_parts=True, export_animation_mode='ACTIONS')


if __name__ == "__main__":
    argv = sys.argv
    out_dir = argv[argv.index("--") + 1] if "--" in argv else "."
    build_pine_tree(os.path.join(out_dir, "pine_tree.glb"))
    build_gold_mine(os.path.join(out_dir, "gold_mine.glb"))
    build_stone_mine(os.path.join(out_dir, "stone_mine.glb"))
    build_berry_bush(os.path.join(out_dir, "berry_bush.glb"))
    build_sheep(os.path.join(out_dir, "sheep.glb"))
