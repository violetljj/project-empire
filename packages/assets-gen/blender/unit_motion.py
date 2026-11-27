"""Shared 24 fps Blender poses. Rig-local +X leans the torso towards Blender -Y."""
from math import asin, atan2, cos, degrees, hypot, pi, radians, sin, sqrt, tau

import bpy
from mathutils import Matrix, Quaternion, Vector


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
TWO_HANDED = {"archer", "bowman", "repeater_crossbowman", "hand_cannoneer_guard",
              "heavy_crossbowman", "hand_cannoneer", "petard", "king"}
SHIELD = {"spearman", "skirmisher", "militia", "jaguar_warrior", "eagle_scout"}


def idle(p, kind, mounted):
    # Slow weight shift and two breaths. The glance has a short hold independent of respiration.
    for f, breath, weight, look, flick in [(1,0,0,0,0),(12,.8,.42,0,.1),(20,1,.71,.1,0),
            (29,.28,.78,.90,.15),(35,0,.49,1,.8),(40,.12,.22,.77,-.42),(48,.70,-.34,.18,0),
            (54,.92,-.68,-.08,0),(63,.36,-.45,-.12,-.16),(73,0,0,0,0)]:
        if "Chest" in p.bones:
            p.move("Chest",f,.005*weight,0,.006*breath)
            p.key("Chest","scale",f,(1+.015*breath,1+.022*breath,1+.006*breath))
            p.turn("Chest",f,-2.7*breath,2*weight,2.8*weight)
            p.turn("Head",f,1.5*breath,-1.4*weight,15*look-2*weight)
            if kind not in TWO_HANDED and "Weapon" not in p.bones and "UpperString" not in p.bones:
                p.turn("Arm.R",f,-2.1*breath,0,1.8*weight)
                p.turn("Fore.R",f,-3.5*breath)
        if mounted:
            unit = .34 if kind == "trade_cart" else 1.
            p.move("Withers",f,z=unit*.005*breath)
            p.turn("HorseHead",f,4*breath+4*look,0,-5*weight)
            p.turn("Tail",f,3*breath,0,17*flick)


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
    thighs = (-31,-22,-12,0,14,29,38,30,12,-8,-27,-38)
    knees = (7,10,8,4,0,4,18,35,44,39,24,11)
    locked = kind in TWO_HANDED or "Weapon" in p.bones
    for i in range(13):
        f, t = 1+2*i, tau*i/12
        sway = cos(t)
        p.turn("Root",f,0,1.7*sway,-4*sway)
        p.move("Chest",f,.004*sway,0,.0105*(1-cos(2*t)))
        p.turn("Chest",f,11+cos(2*t),-2*sway,10*sway)
        p.turn("Head",f,-8-.7*cos(2*t),.6*sway,-5.5*sway)
        for leg,side in ((i,"R"),(i+6,"L")):
            k = leg % 12
            p.turn("Thigh."+side,f,thighs[k])
            p.turn("Shin."+side,f,knees[k])
            if locked:
                continue
            swing = -thighs[k]/38
            # Spear and shield stay close to the body; compensate a long shaft at the elbow.
            if kind in SHIELD or kind == "monk":
                arm = (9 if side=="L" else 13)*swing
                p.turn("Arm."+side,f,arm)
                p.turn("Fore."+side,f,-7-.74*arm)
            else:
                p.turn("Arm."+side,f,26*swing)
                p.turn("Fore."+side,f,-37+15*swing)
    ground_stride(p)


def hoof_bind(p, name):
    mesh = next(obj for obj in p.rig.children if obj.type == "MESH")
    lower = name+".lower"
    group = mesh.vertex_groups[lower].index
    foot = [v.co.copy() for v in mesh.data.vertices if any(w.group==group and w.weight>.5 for w in v.groups)]
    hip,knee = (p.bones[n].bone.head_local for n in (name,lower))
    depth = hip.z-min(v.z for v in foot)
    sole = [v for v in foot if v.z < hip.z-.90*depth]
    center = sum(sole,Vector())/len(sole)
    return hip,knee,center,sole,depth


def place_hoof(p, name, f, u, bind, pitch, withers, surge, heave):
    """Two-link sagittal IK: the rear hoof, diagonal pair and leading hoof each own a landing.

    Solve against the lowest *rotated* edge of the hoof instead of its pivot. The
    foot rolls from heel to toe while loaded; all four clear the turf in suspension.
    """
    hip,knee,center,sole,depth = bind
    c,s = cos(pitch),sin(pitch)
    d = hip-withers
    hy = withers.y+c*d.y-s*d.z+surge
    hz = withers.z+s*d.y+c*d.z+heave
    upper,lower = knee-hip,center-knee
    dy = center.y + depth*.61*sin(tau*(u-.15))-hy
    lift = sin(pi*(u-.30)/.70)**1.6 if u>.30 else 0.
    goal = depth*.105*lift
    sign = 1 if name.startswith("Front") else -1
    # Prescribe the carpal/hock fold to stay on the same IK branch throughout
    # recovery. Find the upper joint from horizontal reach and the real sole edge.
    fold = 46*sin(pi*(u-.30)/.70)**1.3 if u>.30 else 6*sin(pi*u/.30)**2
    shin = sign*radians(fold)
    c,s = cos(shin),sin(shin)
    y,z = upper.y+c*lower.y-s*lower.z, upper.z+s*lower.y+c*lower.z
    reach = hypot(y,z)
    span = sqrt(max(.002*depth**2,reach**2-(hz-center.z-goal)**2)) + depth*.12*lift
    dy = max(-span,min(span,dy))
    rot = asin(dy/reach)-atan2(y,-z)
    sy,cz = sin(rot+shin),cos(rot+shin)
    heel = min(sy*(v.y-knee.y)+cz*(v.z-knee.z) for v in sole)
    actual,thigh = hz+sin(rot)*upper.y+cos(rot)*upper.z+heel,rot-pitch
    # A short elastic reach absorbs the residual when bounded knee flexion and
    # the curved sole cannot satisfy both coordinates. Never scale the body or cart.
    target = min(goal,max(actual,.032*depth*lift))
    # A folded, airborne leg may naturally clear its target. Release the ground
    # constraint smoothly rather than lengthening the leg to pull the hoof down.
    release = min(1.,lift/.45)
    target += release*release*(3-2*release)*max(0.,actual-goal)
    stretch = (hz-target)/(hz-actual)
    p.key(name,"scale",f,(stretch,)*3)
    p.turn(name,f,degrees(thigh))
    p.turn(name+".lower",f,degrees(shin))


def canter(p, kind):
    # Right hind lands first, then left hind + right fore, then the leading left fore.
    beats = (("Hind.R",0),("Hind.L",.275),("Front.R",.275),("Front.L",.55))
    cart = kind == "trade_cart"
    size = .34 if cart else 1.
    binds = {name:hoof_bind(p,name) for name,_ in beats}
    withers = p.bones["Withers"].bone.head_local
    for i in range(73 if cart else 25):
        t = (i%24)/24
        f, a = i+1,tau*t
        pitch = -4.8*cos(a-.5)
        surge = -size*.014*sin(a)
        heave = size*(-.017+.014*(1-cos(a)))
        flight = size*.028*sin(pi*(t-.85)/.15)**2 if t>.85 else 0.
        p.move("Withers",f,y=surge,z=heave+(flight if cart else 0.))
        if not cart:
            p.move("Root",f,z=flight)
        p.turn("Withers",f,pitch)
        p.turn("HorseHead",f,11*sin(a-.97),0,1.7*cos(a))
        p.turn("Tail",f,-9-10*cos(a-.8),0,18*sin(a-1.05))
        for name,beat in beats:
            u = (t-beat)%1
            place_hoof(p,name,f,u,binds[name],radians(pitch),withers,surge,heave)
        if not cart:
            # Both hips are siblings of Chest. Dampen the saddle pitch and post in the stirrups.
            post = .5-.5*cos(a-.49)
            p.move("Chest",f,y=-.009*post,z=.018*post)
            p.turn("Chest",f,8-1.35*pitch,0,-2*sin(a))
            p.turn("Head",f,-5+.42*pitch,0,sin(a))
            for side in ("L","R"):
                p.move("Thigh."+side,f,y=-.009*post,z=.018*post)
                p.turn("Thigh."+side,f,-5*post)
                p.turn("Shin."+side,f,8*post)
                if "BowGrip" not in p.bones and "UpperString" not in p.bones and "Sword" not in p.bones:
                    p.turn("Arm."+side,f,-2*pitch/4.5)
                    p.turn("Fore."+side,f,1.5*pitch/4.5)


# Identical impact poses hold the contact from frame 16 through frame 18.
STRIKE = ((1,0,0),(5,.30,0),(11,1,-.08),(12,.98,-.06),(15,.06,1),
          (16,0,1.06),(18,0,1.06),(21,.05,.68),(27,0,0))


def attack(p, kind, mounted):
    for f,wind,hit in STRIKE:
        if kind in {"spearman","scout_cavalry","templar_paladin","cataphract"}:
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
            p.turn("HorseHead",f,-7*wind+5*hit)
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
