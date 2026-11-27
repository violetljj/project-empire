"""Shared 24 fps Blender poses. Rig-local +X leans the torso towards Blender -Y."""
from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Matrix, Quaternion, Vector
from unit_ground_actions import chant, ground_stance, strike, work_body
from unit_mounted_motion import canter, mounted_attack, mounted_idle


def ground_fall(rig, last_frame):
    """Track the actual lowest point, including equipment as the body rolls onto it."""
    mesh = next(child for child in rig.children if child.type == "MESH")
    root = rig.pose.bones["Root"]
    heights = []
    for frame in range(1, last_frame + 1):
        bpy.context.scene.frame_set(frame)
        posed = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        heights.append(root.location.z - min(v.co.z for v in posed.data.vertices))
    for frame, height in enumerate(heights, 1):
        root.location.z = height
        root.keyframe_insert(data_path="location", index=2, frame=frame, group="Root")


def animate_archer_contact(rig):
    """Legacy bow grip. M9 bow builders supply their own bind-specific two-hand IK."""
    from hero_figures import ARCHER_GRIP, ARCHER_STRING_JOIN
    bones = rig.pose.bones
    hand, bow = bones["Fore.R"], bones["Fore.L"]
    origin = bones["Root"].bone.head_local
    grip = hand.bone.matrix_local.inverted() @ (origin + Vector(ARCHER_GRIP))
    inverse = bow.bone.matrix_local.inverted()
    neutral = inverse @ (origin + Vector(ARCHER_STRING_JOIN))
    tips = [(bones[n], inverse @ bones[n].bone.head_local) for n in ("UpperString", "LowerString")]
    for frame in range(1, 31):
        bpy.context.scene.frame_set(frame)
        t = min(1., max(0., (frame-1)/10), max(0., (16-frame)/3))
        target = neutral.lerp(bow.matrix.inverted() @ (hand.matrix @ grip), t*t*(3-2*t))
        for bone, tip in tips:
            rest, posed = neutral-tip, target-tip
            bone.rotation_euler = rest.rotation_difference(posed).to_euler("XYZ")
            bone.scale = (1., 1., posed.length/rest.length)
            for channel in ("rotation_euler", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame, group=bone.name)


class Pose:
    def __init__(self, rig):
        self.rig = rig
        self.bones = rig.pose.bones

    def clear(self):
        self.rig.animation_data.action = None
        for bone in self.bones:
            # Blender samples actions using the bone's active rotation mode, even
            # when that action isn't active at export time. Keep the axe's roll.
            bone.rotation_mode = "QUATERNION" if bone.name == "WorkTool" else "XYZ"
            bone.matrix_basis = Matrix.Identity(4)

    def begin(self, name):
        self.clear()
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        self.rig.animation_data.action = action

    def key(self, name, prop, frame, value):
        bone = self.bones[name]
        setattr(bone, prop, value)
        bone.keyframe_insert(data_path=prop, frame=frame, group=name)

    def turn(self, name, frame, pitch=0., roll=0., yaw=0.):
        self.key(name, "rotation_euler", frame, tuple(map(radians, (pitch, roll, yaw))))

    def move(self, name, frame, x=0., y=0., z=0.):
        self.key(name, "location", frame, (x, y, z))

    def ease(self):
        data = self.rig.animation_data
        bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
        for curve in bag.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"


# Both hands are already sculpted on a single grip, stock, or bowstring.
TWO_HANDED = {"archer", "bowman", "royal_longbowman", "cavalry_archer", "steppe_mangudai",
              "nomad_horse_archer", "repeater_crossbowman", "hand_cannoneer_guard",
              "heavy_crossbowman", "hand_cannoneer", "petard", "king"}
SHIELD = {"spearman", "skirmisher", "militia", "jaguar_warrior", "eagle_scout", "shield_swordsman"}


def carry_bounce(p, frame, forward, rise):
    """Translate both shoulder sockets and any chest-mounted gun together.

    Writing the same armature-space displacement in each joint's rest basis
    keeps the distance from either hand to the weapon invariant between keys.
    A bow or weapon parented to a forearm already inherits this motion.
    """
    offset = Vector((0, forward, rise))
    for name in ("Arm.L", "Arm.R", "Weapon"):
        bone = p.bones.get(name)
        if bone and bone.parent == p.bones["Chest"]:
            p.key(name, "location", frame, bone.bone.matrix_local.to_3x3().inverted() @ offset)


def idle(p, kind, mounted):
    # Slow weight shift and two breaths. The glance has a short hold independent of respiration.
    for f, breath, weight, look in [(1,0,0,-.12),(12,.8,.42,-.42),(20,1,.71,-.38),
            (29,.28,.78,.69),(35,0,.49,1),(40,.12,.22,.92),(48,.70,-.34,.27),
            (54,.92,-.68,-.46),(63,.36,-.45,-.50),(73,0,0,-.12)]:
        if "Chest" in p.bones:
            p.move("Chest",f,.009*weight,0,.014*breath)
            p.key("Chest","scale",f,(1+.016*breath,1+.024*breath,1+.006*breath))
            p.turn("Chest",f,-4*breath,3.4*weight,5.3*weight)
            p.turn("Head",f,2.4*breath,-2*weight,19*look-3*weight)
            if kind in TWO_HANDED or "Weapon" in p.bones or "UpperString" in p.bones:
                carry_bounce(p,f,-.002*breath,.0035*breath)
            else:
                # The scout's sword is a chest socket; its hand follows the chest with it.
                if "Sword" not in p.bones:
                    p.turn("Arm.R",f,-3.8*breath,0,3.5*weight)
                    p.turn("Fore.R",f,-5*breath)
                p.turn("Arm.L",f,2.8*weight,1.5*breath,-2.5*weight)
            if not mounted:
                p.move("Root",f,.009*weight,0,-.008-.003*abs(weight))
                p.turn("Root",f,0,1.3*weight,-2.2*weight)
    if mounted:
        mounted_idle(p,kind)
    else:
        ground_stance(p,73)


def ground_stride(p):
    """Plant the lowest finished boot, leaving the other foot free to recover."""
    mesh = next(obj for obj in p.rig.children if obj.type == "MESH")
    groups = {mesh.vertex_groups[name].index for name in ("Shin.R","Shin.L")}
    vertices = [v for v in mesh.data.vertices if any(w.group in groups and w.weight > .5 for w in v.groups)]
    bottom = min(v.co.z for v in vertices)
    sole = [v.index for v in vertices if v.co.z < bottom + .042]
    offsets = []
    for i in range(25):
        f = i+1
        bpy.context.scene.frame_set(f)
        posed = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        offsets.append(p.bones["Root"].location.z - min(posed.vertices[v].co.z for v in sole))
    for i,height in enumerate(offsets):
        bone = p.bones["Root"]
        bone.location.z = height
        bone.keyframe_insert(data_path="location", index=2, frame=i+1, group="Root")


def foot_run(p, kind):
    # Contact, compression, passing, toe-off and recovery. One leg leads by half a cycle.
    thighs = (-29,-21,-11,0,19,34,42,32,13,-9,-30,-36)
    knees = (8,12,9,4,1,6,22,41,50,43,28,13)
    carries = kind in TWO_HANDED or "Weapon" in p.bones or "UpperString" in p.bones
    for i in range(13):
        f, t = 1+2*i, tau*i/12
        sway = cos(t)
        p.turn("Root",f,0,2*sway,-5.5*sway)
        p.move("Chest",f,.005*sway,0,.012*(1-cos(2*t)))
        p.turn("Chest",f,13+2.2*cos(2*t),-2.7*sway,13.5*sway)
        p.turn("Head",f,-9.5-1.8*cos(2*t),1.2*sway,-7.5*sway)
        if carries:
            carry_bounce(p,f,.003*sin(2*t),.0045*sin(2*t-.52))
        for leg,side in ((i,"R"),(i+6,"L")):
            k = leg % 12
            p.turn("Thigh."+side,f,thighs[k])
            p.turn("Shin."+side,f,knees[k])
            if carries:
                continue
            swing = -thighs[k]/42
            # Spear and shield stay close to the body; compensate a long shaft at the elbow.
            if kind in SHIELD or kind == "monk":
                arm = (17 if side=="L" else 20)*swing
                p.turn("Arm."+side,f,arm)
                p.turn("Fore."+side,f,-7-.74*arm)
            else:
                p.turn("Arm."+side,f,33*swing)
                p.turn("Fore."+side,f,-34-17*thighs[(k-1)%12]/42)
    ground_stride(p)


# Identical impact poses hold the contact from frame 16 through frame 18.
STRIKE = ((1,0,0),(5,.30,0),(11,1,-.08),(12,.98,-.06),(15,.06,1),
          (16,0,1.06),(18,0,1.06),(21,.05,.68),(27,0,0))


def attack(p, kind, mounted):
    if kind == "monk":
        chant(p)
        return
    for f,wind,hit in STRIKE:
        if kind in {"spearman","halberdier","scout_cavalry","templar_paladin","cataphract"}:
            aim = min(1.,wind+hit)
            p.turn("Chest",f,-7*wind+14*hit,0,-12*wind+15*hit)
            # Counter-rotate the upper arm while the hand levels the upright spear.
            # At contact the arms and forward torso sum to a nearly horizontal shaft.
            p.turn("Arm.R",f,-39*aim-4*hit)
            p.turn("Fore.R",f,64*aim+37*hit)
            p.turn("Arm.L",f,-12*aim-7*hit)
        elif kind == "archer":
            aim = min(1.,wind+hit)
            p.turn("Chest",f,-4*aim,0,-20*aim)
            p.turn("Arm.L",f,-54*aim,0,8*aim)
            p.turn("Fore.L",f,43*aim)
            p.turn("Arm.R",f,-28*aim-25*wind,-39*wind,-52*wind)
            p.turn("Fore.R",f,-37*wind,-25*wind,53*wind)
        else:
            p.turn("Chest",f,-11*wind+18*hit,0,-24*wind+22*hit)
            p.turn("Arm.R",f,-106*wind-26*hit,9*wind,18*hit)
            p.turn("Fore.R",f,-23*wind+62*hit)
            p.turn("Arm.L",f,-19*wind-12*hit)
        p.turn("Head",f,6*wind-9*hit,0,10*wind-6*hit)
    if mounted:
        mounted_attack(p,kind,STRIKE)
    elif kind not in {"archer", "bowman"}:
        strike(p,kind,STRIKE)
    if kind == "archer" and "UpperString" in p.bones and "BowGrip" not in p.bones:
        animate_archer_contact(p.rig)


def work(p, build):
    keys = ((1,0,0),(5,.42,0),(10,1,-.06),(13,.04,1),(14,0,1.06),(15,0,1.06),
            (19,.68,.05),(21,.72,0),(23,.02,.83),(24,0,.87),(25,0,.87),(31,0,0)) if build else STRIKE
    for f,lift,hit in keys:
        p.turn("Chest",f,(-4*lift+16*hit) if build else (7*lift+32*hit),0,-14*lift+13*hit)
        p.turn("Head",f,4*lift-9*hit)
        p.turn("Arm.R",f,-94*lift-23*hit,-5*lift,9*hit)
        p.turn("Fore.R",f,-16*lift+64*hit)
        p.turn("Arm.L",f,-19*lift-29*hit)
    work_body(p,build,keys)
    if build and "WorkTool" in p.bones:
        tool = p.bones["WorkTool"]
        tool.rotation_mode = "QUATERNION"
        for f,roll in ((1,0),(8,pi),(25,pi),(31,0)):
            p.key("WorkTool","rotation_quaternion",f,Quaternion(Vector((0,-.35,.94)).normalized(),roll))


def fall(p, mounted):
    for f,t,drag in ((1,0,0),(6,.08,-.07),(13,.47,.18),(19,.93,.76),(22,1,1),(26,.94,.88),(34,.97,.94)):
        p.turn("Root",f,6*t,88*t,-4*t)
        p.turn("Chest",f,17*drag,0,13*drag)
        p.turn("Head",f,-21*drag)
        p.turn("Arm.R",f,37*drag,-18*drag)
        if mounted:
            p.turn("HorseHead",f,17*drag,0,-11*drag)
            for side,sign in (("R",-1),("L",1)):
                p.turn("Front."+side,f,sign*30*drag)
                p.turn("Hind."+side,f,-sign*32*drag)
        else:
            p.turn("Thigh.R",f,-27*drag)
            p.turn("Shin.R",f,45*drag)
            p.turn("Thigh.L",f,18*drag)
    ground_fall(p.rig,34)


def animate_unit(rig, kind, mounted, *, clips=None):
    """Author actions on the source bind rig; a partial refresh leaves specialist IK to its owner."""
    bpy.context.scene.render.fps = 24
    rig.animation_data_create()
    p = Pose(rig)
    names = ["idle","walk","attack","death"]
    if kind == "villager":
        names += ["gather","build"]
    for name in names:
        if clips is not None and name not in clips:
            continue
        p.begin(name)
        if name == "idle":
            idle(p,kind,mounted)
        elif name == "walk":
            if mounted:
                canter(p,kind)
            else:
                foot_run(p,kind)
        elif name == "attack":
            attack(p,kind,mounted)
        elif name == "death":
            fall(p,mounted)
        else:
            work(p,name=="build")
        p.ease()
    p.clear()
    bpy.context.scene.frame_set(1)
