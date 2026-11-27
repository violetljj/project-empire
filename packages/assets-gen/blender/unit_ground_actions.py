"""Planted two-link leg poses for the M9 infantry rigs, in Blender metres and frames."""
from math import pi, radians, sin, sqrt

import bpy
from mathutils import Quaternion, Vector


UP = Vector((0, 0, 1))


def _bind_leg(mesh, p, side):
    thigh, shin = (p.bones[name + "." + side] for name in ("Thigh", "Shin"))
    hip, knee = thigh.bone.head_local.copy(), shin.bone.head_local.copy()
    group = mesh.vertex_groups[shin.name].index
    points = [v.co.copy() for v in mesh.data.vertices
              if any(w.group == group and w.weight > .5 for w in v.groups)]
    floor = min(v.z for v in points)
    sole = [v for v in points if v.z <= floor + .020]
    ankle = sum(sole, Vector()) / len(sole)
    upper, lower = knee - hip, ankle - knee
    # Long pointed boots can put their sole centroid in front of the bind knee.
    # Both knees still flex forward, with a little space for the surcoat.
    pole = Vector((.07 if side == "L" else -.07, -1, 0))
    return (thigh, shin, hip, ankle, upper, lower, pole,
            [v - ankle for v in points], floor)


def _plant(p, frame, bind, root_matrix, offset):
    thigh, shin, hip, ankle, upper, lower, pole, foot, floor = bind
    root_rot = root_matrix.to_quaternion()
    # Anchor the middle of the boot in XY. The sole can roll from heel to toe
    # while flexing, so solve against its actual rotated lowest vertex in Z.
    target = ankle + offset
    target.z -= floor
    world_to_bind = root_matrix.inverted()
    # Blend from the actual bind pose as the leg first takes load. This avoids
    # snapping a straight ornamental boot to the other IK branch at loop closure.
    loading = _ease(((root_matrix @ hip - hip).length + offset.length)/.015)
    rest = Quaternion()
    for _ in range(5):
        ray = world_to_bind @ target - hip
        direction = ray.normalized()
        bend = (pole - direction * pole.dot(direction)).normalized()
        a, b = upper.length, lower.length
        reach = max(abs(a-b)+1e-6, min(ray.length, a+b-1e-7))
        along = (a*a + reach*reach - b*b)/(2*reach)
        upper_pos = direction*along + bend*sqrt(max(0., a*a-along*along))
        lower_pos = direction*reach - upper_pos
        upper_q = rest.slerp(upper.rotation_difference(upper_pos), loading)
        lower_q = rest.slerp(lower.rotation_difference(lower_pos), loading)
        world_up = (root_rot @ lower_q).inverted() @ UP
        center = root_matrix @ (hip + upper_q @ upper + lower_q @ lower)
        lowest = center.z + min(world_up.dot(v) for v in foot)
        error = offset.z - lowest
        if abs(error) < .00005:
            break
        target.z += error
    # If the joint is fully extended, absorb its last millimetres of reach
    # at the hip. This leaves the sole anchored even on a straight bind leg.
    residual = Vector((ankle.x + offset.x - center.x, ankle.y + offset.y - center.y, error))
    p.key(thigh.name, "location", frame, root_rot.inverted() @ residual)
    p.key(thigh.name, "rotation_euler", frame, upper_q.to_euler("XYZ"))
    p.key(shin.name, "rotation_euler", frame, (upper_q.inverted() @ lower_q).to_euler("XYZ"))


def ground_stance(p, last_frame, steps=None):
    """Visit both posed soles at every exported frame; steps returns a bind-space XYZ goal."""
    mesh = next(o for o in p.rig.children if o.type == 'MESH')
    legs = [(side, _bind_leg(mesh, p, side)) for side in ("L", "R")]
    root = p.bones["Root"]
    rest_inv = root.bone.matrix_local.inverted()
    for frame in range(1, last_frame + 1):
        bpy.context.scene.frame_set(frame)
        root_matrix = root.matrix @ rest_inv
        for side, bind in legs:
            offset = Vector(steps(frame, side)) if steps else Vector()
            _plant(p, frame, bind, root_matrix, offset)


def _ease(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def _lead_step(wind, hit, recoil, end, length):
    def position(frame, side):
        if side == "R":
            return (0, 0, 0)
        if frame <= hit:
            t = max(0., min(1., (frame - .55*wind)/(hit-.55*wind)))
            distance = _ease(t)
        else:
            t = max(0., min(1., (frame-recoil)/(end-recoil)))
            distance = 1 - _ease(t)
        return (.012*distance, -length*distance, .031*sin(pi*t)**2)
    return position


def strike(p, kind, keys):
    """Complete the generic weapon take with a planted drive, shield and counterbalance."""
    thrust = kind in {"spearman", "halberdier"}
    for frame, wind, hit in keys:
        p.move("Root", frame, .013*hit-.011*wind, .014*wind-.064*hit,
               -.021*wind-.026*hit)
        p.turn("Root", frame, 0, 2*wind-3*hit, 6*wind-5*hit)
        if thrust:
            p.turn("Chest", frame, -8*wind+15*hit, -2*wind+3*hit, -25*wind+24*hit)
        p.turn("Arm.L", frame, -20*wind-13*hit, 3*wind-5*hit, 5*wind-7*hit)
        p.turn("Fore.L", frame, -13*wind+8*hit, 0, 3*hit)
    end = keys[-1][0]
    ground_stance(p, end, _lead_step(11, 15, 20, end, .091 if thrust else .077))


def work_body(p, build, keys):
    """The pelvis loads both legs as the tool rises and follows it through contact."""
    for frame, lift, hit in keys:
        p.move("Root", frame, -.009*lift+.013*hit, .011*lift-.027*hit,
               -.014*lift-(.027 if build else .037)*hit)
        p.turn("Root", frame, 0, 2*lift-3*hit, 6*lift-7*hit)
        p.turn("Fore.L", frame, -9*lift-12*hit, 0, -5*hit)
    ground_stance(p, keys[-1][0])


def chant(p):
    """A bow of the head, a rising crozier, a held benediction and a soft landing."""
    # The crozier and prayer book are bound to opposing forearms.
    for f in range(1, 33):
        bow = _ease((f-1)/6) * (1-_ease((f-7)/9))
        raise_staff = _ease((f-5)/12) * (1-_ease((f-23)/9))
        settle = _ease((f-15)/6) * (1-_ease((f-23)/8))
        p.move("Root", f, .012*raise_staff, -.009*settle, -.023*bow-.010*settle)
        p.turn("Root", f, 0, 1.8*raise_staff, -3*raise_staff)
        p.turn("Chest", f, 11*bow-8*raise_staff, -4*raise_staff, 9*raise_staff)
        p.turn("Head", f, 15*bow-11*raise_staff+4*settle, 2*raise_staff, -6*raise_staff)
        p.turn("Arm.R", f, -68*raise_staff-35*bow, -14*raise_staff, -9*raise_staff)
        p.turn("Fore.R", f, 33*raise_staff+6*settle, 2*raise_staff, -4*settle)
        p.turn("Arm.L", f, -22*bow-27*raise_staff, 8*raise_staff, -7*raise_staff)
        p.turn("Fore.L", f, -18*bow-17*raise_staff+5*settle, -5*raise_staff, 8*raise_staff)
    ground_stance(p, 32)


def specialist_body(p, kind, frames):
    """Layer underneath the original hands, attached weapon, nock and projectile tracks."""
    wind, contact, recoil = frames
    end = int(round(p.rig.animation_data.action.frame_range[1]))
    heavy = kind in {"hand_cannoneer", "hand_cannoneer_guard"}
    melee = kind in {"frost_berserker", "jaguar_warrior", "king", "petard", "skirmisher"}
    # Capture before writing. Reading a partially rewritten F-curve would apply
    # the torso additive twice on the interpolated source frames.
    shoulder, head = p.bones["Chest"], p.bones["Head"]
    authored = []
    for f in range(1, end+1):
        bpy.context.scene.frame_set(f)
        authored.append((shoulder.rotation_euler.copy(), head.rotation_euler.copy()))
    for f, (trunk, gaze) in enumerate(authored, 1):
        aim = _ease((f-1)/(wind-1)) * (1-_ease((f-contact)/(end-contact)))
        kick = _ease((f-wind)/(contact-wind)) * (1-_ease((f-contact)/(recoil-contact)))
        if melee:
            p.move("Root", f, -.007*aim+.015*kick, .012*aim-.073*kick,
                   -.021*aim-.017*kick)
            p.turn("Root", f, 0, 2*aim-4*kick, 5*aim-7*kick)
            yaw = (-8*aim+12*kick) if kind in {"king", "petard"} else 0
            pitch = 5*kick
        else:
            p.move("Root", f, .014*aim-.006*kick, -.023*aim+(.055 if heavy else .019)*kick,
                   -.026*aim-.008*kick)
            p.turn("Root", f, 0, 2*aim-2*kick, 5*aim-4*kick)
            yaw = -11*aim+4*kick
            pitch = -3*aim-(9 if heavy else 4)*kick
        trunk.x += radians(pitch)
        trunk.z += radians(yaw)
        gaze.x += radians(-.62*pitch)
        gaze.z += radians(-.72*yaw)
        p.key("Chest", "rotation_euler", f, trunk)
        p.key("Head", "rotation_euler", f, gaze)
    stride = .079 if melee else .043
    ground_stance(p, end, _lead_step(wind, contact, recoil, end, stride))
