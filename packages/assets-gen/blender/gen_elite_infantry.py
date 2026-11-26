"""Build six late-age infantry and supporting units with painted equipment and bespoke gestures."""

import argparse
from math import radians
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_utils import export_glb, reset_scene
from infantry_costumes import BOW, CAT, GUARD, MONK, SKIRM, UNITS, WOLF, add_anatomy
from infantry_pigments import PaintedInfantry
from infantry_regalia import regalia
from unit_motion import animate_unit, ground_fall


def perform(rig,kind):
    """Preserve the established walk/idle/grounded fall; author a distinct fourth action."""
    animate_unit(rig,kind,False)
    bones=rig.pose.bones
    def clear_pose():
        rig.animation_data.action=None
        for bone in bones:
            bone.matrix_basis=Matrix.Identity(4)

    if kind in {BOW,GUARD}:
        # Two-handed equipment is parented to the primary hand. Locomotion
        # is carried by the torso to keep the off hand on the same object.
        for name, joints, frames in [("walk",("Arm.R","Arm.L"),range(1,26,3)),
                                     ("idle",("Fore.R",),range(1,50,12))]:
            rig.animation_data.action=bpy.data.actions[name]
            for joint in joints:
                bone=bones[joint]
                for frame in frames:
                    bone.rotation_euler=(0,0,0)
                    bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=joint)
            clear_pose()
    if kind==CAT:
        # The broad shield cushions a sideways fall too high. Land with the
        # pelt and back on the ground, leaving the feather shield facing up.
        rig.animation_data.action=bpy.data.actions["death"]
        root=bones["Root"]
        for frame,t in [(1,0),(7,.12),(15,.56),(22,1),(28,.96),(34,.97)]:
            root.rotation_euler=tuple(radians(v*t) for v in (-90,11,-5))
            root.keyframe_insert(data_path="rotation_euler",frame=frame,group="Root")
        ground_fall(rig,34)
        clear_pose()
    bpy.data.actions.remove(bpy.data.actions["attack"])
    action=bpy.data.actions.new("attack")
    action.use_fake_user=True
    rig.animation_data.action=action

    def rotate(name,frame,xyz):
        joint=bones[name]
        joint.rotation_mode="XYZ"
        joint.rotation_euler=tuple(radians(v) for v in xyz)
        joint.keyframe_insert(data_path="rotation_euler",frame=frame,group=name)

    def lunge(frame,forward):
        root=bones["Root"]
        root.location=(0,-forward,0)
        root.keyframe_insert(data_path="location",frame=frame,group="Root")

    if kind==MONK:
        for f,lift,bow in [(1,0,0),(9,.4,1),(18,1,.12),(27,1,.15),(35,.2,.5),(44,0,0)]:
            rotate("Head",f,(18*bow-8*lift,0,8*lift))
            rotate("Chest",f,(8*bow-4*lift,0,-4*lift))
            rotate("Arm.R",f,(-58*lift,-20*lift,0))
            rotate("Fore.R",f,(33*lift,0,-4*lift))
            rotate("Arm.L",f,(-13*bow,0,4*lift))
    elif kind==SKIRM:
        for f,wind,release in [(1,0,0),(7,.6,0),(13,1,0),(17,0,1),(24,0,.65),(35,0,0)]:
            rotate("Chest",f,(-9*wind+13*release,0,-25*wind+20*release))
            rotate("Head",f,(5*wind-6*release,0,15*wind-10*release))
            rotate("Arm.R",f,(-50*wind-82*release,-15*wind,12*wind))
            rotate("Fore.R",f,(87*wind-18*release,0,-14*wind))
            rotate("Javelin",f,(-41*wind+70*release,0,0))
            rotate("Arm.L",f,(-28*wind+16*release,0,-7*wind))
            lunge(f,.050*release)
        # The javelin leaves the hand for the end of the throw. The client
        # renders the traveling projectile separately in world space.
        for f,s in [(1,1),(15,1),(17,.001),(26,.001),(30,1),(35,1)]:
            bone=bones["Javelin"]
            bone.scale=(s,s,s)
            bone.keyframe_insert(data_path="scale",frame=f,group="Javelin")
    elif kind in {GUARD,BOW}:
        # The front hand supports the same rigid display prop throughout.
        # Animate both hands through their common shoulder girdle.
        for f,aim,kick in [(1,0,0),(8,.62,0),(15,1,0),(18,1,1),
                            (22,.92,.30),(27,.75,0),(35,0,0)]:
            rotate("Chest",f,(-6*aim-(14 if kind==GUARD else 6)*kick,-8*aim,-19*aim+6*kick))
            rotate("Head",f,(3*aim+5*kick,6*aim,15*aim))
            rotate("Thigh.R",f,(-7*aim+4*kick,0,0))
            rotate("Shin.R",f,(8*aim,0,0))
            lunge(f,.024*aim-.040*kick)
    else:
        for f,draw,swing in [(1,0,0),(7,.63,0),(12,1,0),(18,0,1),(23,0,.80),(35,0,0)]:
            rotate("Chest",f,(-8*draw+12*swing,5*draw,-27*draw+25*swing))
            rotate("Head",f,(4*draw-5*swing,0,17*draw-10*swing))
            rotate("Arm.R",f,((-103 if kind==WOLF else -78)*draw-52*swing,-17*draw,15*swing))
            rotate("Fore.R",f,(-16*draw+42*swing,0,14*swing))
            rotate("Arm.L",f,(-25*draw+8*swing,0,-10*draw))
            lunge(f,.039*swing)
    rig.animation_data.action=None
    for bone in bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def generate(kind, output):
    reset_scene()
    mesh=PaintedInfantry(kind)
    hands=add_anatomy(mesh,kind)
    regalia(mesh,kind,hands)
    rig=mesh.assemble()
    data=rig.children[0].data
    data.calc_loop_triangles()
    triangles=len(data.loop_triangles)
    if triangles>1000:
        raise ValueError(f"{kind} has {triangles} triangles; cap 1000")
    perform(rig,kind)
    export_glb(str(output/(kind+".glb")),rigid_parts=True,export_animation_mode="ACTIONS",
               export_skins=True,export_force_sampling=False)
    print(f"[infantry] {kind}: {triangles} tris")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--outdir",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for unit in UNITS:
        generate(unit,args.outdir.resolve())
