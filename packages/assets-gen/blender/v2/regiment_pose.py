"""Asset-space pose direction for the regiment actions."""

from math import cos, radians, sin, tau

from mathutils import Quaternion, Vector

import numpy as np

from regiment_rig import FORWARD, SIDE, UP, skinned_points


BRACE_SECONDS = 1.8
RECOIL_SECONDS = 1.0


def ease(a):
    return a*a*(3 - 2*a)


def envelope(seconds, keys):
    for (start, first), (end, second) in zip(keys, keys[1:]):
        if seconds <= end:
            return first + ease((seconds-start) / (end-start)) * (second-first)
    return keys[-1][1]


def support_spear(rig, aim, contact, palm, finger_tip):
    wrist, knuckle = (rig.at(name) for name in ("Hand.L", "Fingers.L"))
    direction = Vector((-.39, -.29, .87))
    direction = (direction - aim * direction.dot(aim)).normalized()
    turn = (knuckle - wrist).normalized().rotation_difference(direction)
    thumb = turn @ (rig.at("Thumb.L") - wrist)
    across = thumb - direction * thumb.dot(direction)
    twist = across.rotation_difference(aim) if across.length_squared > 1e-8 else Quaternion()
    palm_rotation = twist @ turn @ rig.matrix("Hand.L").to_quaternion()
    rig.place(("Arm.L", "Fore.L", "Hand.L"), contact - palm_rotation @ palm - UP * .004,
              Vector((.58, .25, -.60)), palm_rotation)

    # Curl toward the actual shaft instead of making a fist around an offset.
    knuckle = rig.at("Fingers.L")
    relative = rig.point("Fingers.L", finger_tip) - knuckle

    def gap(turn_angle):
        offset = knuckle + Quaternion(aim, radians(turn_angle)) @ relative - contact
        return (offset - aim * offset.dot(aim)).length_squared

    rig.turn("Fingers.L", min((-64, 64), key=gap), aim)


def brace(rig, times):
    rig.base("idle", 0)
    anchors = {
        "L": rig.at("Foot.L") + Vector((.026, -.107, .002)),
        "R": rig.at("Foot.R") + Vector((-.027, .093, .012)),
    }
    foot_rotation = {
        "L": rig.matrix("Foot.L").to_quaternion(),
        "R": Quaternion(SIDE, radians(16)) @ rig.matrix("Foot.R").to_quaternion(),
    }
    aim = Vector((.19, -.93, .38)).normalized()
    wrist, knuckle = (rig.bone_rest[name] for name in ("Hand.L", "Fingers.L"))
    palm = wrist.inverted() @ wrist.translation.lerp(knuckle.translation, .65)
    fingers = skinned_points(rig.glb, "Fingers.L")
    lengths = np.linalg.norm(fingers - np.asarray(knuckle.translation), axis=1)
    finger_tip = Vector(fingers[lengths >= np.percentile(lengths, 85)].mean(axis=0))
    first = None
    for i, seconds in enumerate(times):
        if i == len(times)-1:
            yield first
            continue
        t = tau * float(seconds) / BRACE_SECONDS
        pressure = .5 - .5 * cos(t)
        rig.base("idle", 0)
        rig.shift("Root", Vector((.006*sin(t), -.024-.008*pressure, -.078-.006*pressure)))
        rig.turn("Pelvis", 6)
        rig.turn("Chest", 13 + 2*pressure)
        rig.turn("Chest", -12, UP)
        rig.turn("Head", -9 - 2*pressure)
        rig.turn("Head", 10, UP)
        for side, goal in anchors.items():
            names = tuple(f"{name}.{side}" for name in ("Thigh", "Shin", "Foot"))
            pole = FORWARD + SIDE * (.17 if side == "L" else -.19)
            rig.place(names, goal, pole, foot_rotation[side])
        grip = rig.aim_weapon(aim, Vector((-.105 + .004*sin(t), .014-.005*pressure, .274-.004*pressure)))
        # The lead hand supports the shaft. Keep the two hand contacts on the
        # same axis while the compressed stance breathes underneath them.
        support_spear(rig, aim, grip + aim * .164, palm, finger_tip)
        current = rig.transforms()
        if first is None:
            first = current
        yield current


def charge_pose(rig, seconds):
    rig.base("run", seconds)
    beat = tau * seconds / rig.durations["run"]
    if "Spine" in rig.bones:
        rig.turn("Spine", 9)
        rig.turn("Chest", 20 + 3*cos(beat))
    else:
        rig.turn("Chest", 25 + 3*cos(beat))
    rig.turn("Head", -17 - 2*cos(beat))
    if "HorseNeck" in rig.bones:
        rig.turn("HorseNeck", 5)
    rig.turn("HorseHead", 4 + 1.5*sin(beat))
    aim = Vector((-.028 + .018*sin(beat), -1, .02 + .014*cos(beat)))
    rig.aim_weapon(aim)


def charge(rig, times):
    first = None
    for i, seconds in enumerate(times):
        if i == len(times)-1:
            yield first
            continue
        charge_pose(rig, float(seconds))
        current = rig.transforms()
        if first is None:
            first = current
        yield current


def recoil(rig, times):
    charge_pose(rig, 0)
    impact = rig.pose()
    impact_aim = rig.weapon_direction()
    rig.base("idle", 0)
    resting_aim = rig.weapon_direction()
    peak_aim = Vector((-.080, .087, 1)).normalized()
    idle = rig.transforms()
    for index, values in rig.idle_keys.items():
        if index in idle:
            idle[index].update(values)
    hind_names = ("Hind.L", "Hind.R")
    soles = {name: rig.ground_sample(name + ".lower") for name in hind_names}
    feet = {name: rig.point(name + ".lower", sole) for name, sole in soles.items()}
    pivot = (feet["Hind.L"] + feet["Hind.R"]) * .5
    rear_keys = ((0, 0), (.075, -.075), (.19, .64), (.33, 1), (.48, .77),
                 (.66, .11), (.74, -.085), (.86, .032), (1, 0))
    tuck_keys = ((0, 0), (.08, 0), (.23, .92), (.32, 1), (.52, .55), (.68, 0), (1, 0))
    stumble = ((0, 0), (.08, .023), (.31, .062), (.63, .023), (.84, .006), (1, 0))
    for i, seconds in enumerate(times):
        if i == len(times)-1:
            yield idle
            continue
        t = float(seconds)
        rear = envelope(t, rear_keys)
        tuck = envelope(t, tuck_keys)
        back = envelope(t, stumble)
        rig.base("idle", 0)
        if t < .18:
            rig.blend(impact, 1 - ease(t/.18))
        rig.rotate("Root", Quaternion(SIDE, radians(-40*rear)), pivot)
        rig.shift("Root", -FORWARD * back + UP * min(0, .14*rear))
        for side, skew in (("L", 1.0), ("R", .85)):
            rig.turn(f"Front.{side}", -49*tuck*skew)
            rig.turn(f"Front.{side}.lower", 101*tuck*skew)
        if .08 < t < .89:
            # Plant the hind hooves during the rear. This tracks the skinned
            # hoof contact and does not use Blender's display bone tail.
            weight = envelope(t, ((.08, 0), (.18, 1), (.65, 1), (.89, 0)))
            for name, sole in soles.items():
                goal = feet[name] - FORWARD * (back*.44)
                rig.place_hoof(name, sole, goal, weight)
        if "HorseNeck" in rig.bones:
            rig.turn("HorseNeck", -9*rear)
        rig.turn("HorseHead", 15*rear)
        rig.turn("Chest", -16*rear)
        rig.turn("Head", 10*rear)
        rig.turn("Arm.R", -17*tuck)
        rig.turn("Arm.L", -11*tuck)
        rig.turn("Fore.R", 12*tuck)
        rig.turn("Fore.L", 18*tuck)
        # The weapon has more inertia than the rider's torso. Ease it through
        # the rear separately so the long blade does not whip at the blend cut.
        if t <= .36:
            aim = impact_aim.slerp(peak_aim, ease(t/.36))
        else:
            aim = peak_aim.slerp(resting_aim, ease((t-.36)/.64))
        rig.aim_weapon(aim)
        if "Tail" in rig.bones:
            rig.turn("Tail", 17*rear)
        yield rig.transforms()
