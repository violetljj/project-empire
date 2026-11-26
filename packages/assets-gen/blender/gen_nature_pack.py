"""
Generate stylized natural resource .glb models (pine_tree, gold_mine, stone_mine, berry_bush, sheep)
in a single headless Blender 5.3.0 execution.
"""

import math
import os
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
    reset_scene,
)


from hero_ecology import build_gold_mine, build_pine_tree
from forage_quarry import build_berry_bush
from marble_quarry import build_stone_mine
from generator_cli import generator_args, selected_assets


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
    directory, only = generator_args(default_directory=".")
    recipes = (("pine_tree", build_pine_tree), ("gold_mine", build_gold_mine),
               ("stone_mine", build_stone_mine), ("berry_bush", build_berry_bush), ("sheep", build_sheep))
    for name, recipe in selected_assets(recipes, only):
        recipe(str(directory / (name + ".glb")))
