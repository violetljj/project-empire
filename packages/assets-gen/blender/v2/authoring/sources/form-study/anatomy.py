"""Skeletal-space relief for the editable hm08 cage, in metres.

Rather than scale the whole limb, vary its section along anatomical landmarks.
The amounts below are in millimetres at the reference worker stature.
"""

from math import radians

import numpy as np


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def bell(t, origin, width):
    return np.exp(-np.square((t - origin) / width))


def section(p, joints, side, offset=0):
    """Proximodistal coordinate, then outward and forward around this bone."""
    start, end = joints
    axis = unit(end - start)
    outer = unit(np.cross(axis, (0, 1, 0))) * side
    front = np.cross(axis, outer) * side
    t = ((p - start) @ axis) / np.linalg.norm(end - start)
    u = (p - start) @ outer
    z = (p - start) @ front
    if offset:
        # The tibia lies ahead of the centre of the calf.
        u -= 0.008
        z += 0.019 * bell(t, 0.36, 0.45)
    rho = np.maximum(np.hypot(u, z), 1e-5)
    u, z = u / rho, z / rho
    direction = u[:, None] * outer + z[:, None] * front

    def lobe(pos, span, angle, arc, tilt=0):
        phi = np.deg2rad(angle + tilt * (t - pos))
        # Chordal distance is continuous where the section wraps.
        angular = (u * np.cos(phi) + z * np.sin(phi) - 1.0) * 2 / radians(arc) ** 2
        return bell(t, pos, span) * np.exp(angular)

    return t, direction, lobe


def upper_arm(t, lobe):
    # Acromion, the three heads of the deltoid, its oblique insertion.
    form = 2.5 * lobe(-0.015, 0.075, 2, 36)
    form += 13 * lobe(0.155, 0.177, 7, 44, -55)
    form += 8 * lobe(0.155, 0.184, 61, 29, -84)
    form += 8 * lobe(0.180, 0.18, -54, 30, 81)
    form -= 4 * lobe(0.345, 0.08, 53, 31, -105)
    form -= 3 * lobe(0.364, 0.10, -39, 30, 117)
    # The biceps tapers into the crook; triceps reaches lower at the back.
    form += 12 * lobe(0.535, 0.235, 99, 41, -46)
    form += 5 * lobe(0.655, 0.15, 35, 29, 42)
    form += 6 * lobe(0.54, 0.255, 156, 43)
    form += 9 * lobe(0.55, 0.25, -106, 41, 60)
    form += 5 * lobe(0.505, 0.201, -46, 32, -47)
    form -= 2.8 * lobe(0.62, 0.19, -5, 20)
    form -= 4 * lobe(0.842, 0.11, 77, 52, -18)
    form -= 3 * lobe(0.863, 0.092, -54, 44)
    form += 2.6 * lobe(0.963, 0.085, 178, 26)
    form += 4 * lobe(0.952, 0.09, -95, 31)
    return form


def forearm(t, lobe):
    # Supinator ridge spiralling into the thumb-side wrist; the ulnar
    # edge stays nearly straight, against the fuller flexor side.
    form = 7.7 * lobe(0.247, 0.225, 42, 40, 83)
    form += 5.4 * lobe(0.22, 0.21, 146, 45, -62)
    form += 4.0 * lobe(0.299, 0.228, -31, 38, 54)
    form -= 2.3 * lobe(0.378, 0.19, 1, 16, 61)
    form -= 2.8 * lobe(0.46, 0.236, 95, 20, 29)
    form += 2.7 * lobe(0.525, 0.239, -77, 25, 54)
    form += 2.1 * lobe(0.706, 0.21, 26, 16, 27)
    form += 1.6 * lobe(0.761, 0.25, 103, 18, -45)
    form -= 1.35 * lobe(0.743, 0.24, 61, 15)
    form += 3.1 * lobe(0.925, 0.055, 42, 30)
    form += 3.3 * lobe(0.895, 0.069, -96, 30)
    form += 2.0 * lobe(0.08, 0.109, -96, 44)
    return form


def lower_leg(t, lobe):
    # Patellar tendon and long tibial ridge, then the paired, staggered
    # gastrocnemius bellies. Hollow out either side of the Achilles.
    form = 3.7 * lobe(0.151, 0.099, 94, 24)
    form += 4.4 * lobe(0.494, 0.315, 118, 16, -23)
    form += 3.5 * lobe(0.331, 0.274, 53, 30, -34)
    form -= 2.4 * lobe(0.485, 0.245, 87, 13, -17)
    form += 5.5 * lobe(0.273, 0.165, -33, 33)
    form += 8.0 * lobe(0.348, 0.139, -137, 42)
    form -= 2.1 * lobe(0.365, 0.126, -88, 25)
    form -= 3.5 * bell(t, 0.603, 0.139)
    form += 4.6 * lobe(0.604, 0.235, -83, 17, -10)
    form -= 2.2 * lobe(0.715, 0.195, -41, 18)
    form -= 1.6 * lobe(0.727, 0.192, -131, 20)
    form += 3.8 * lobe(0.966, 0.079, -7, 27)
    form += 3.2 * lobe(0.908, 0.057, 179, 22)
    return form


def hand_relief(p, lookup, weights, side):
    # Shallow extensor cords converge at the carpus. Separate knuckle peaks
    # on each finger; no detail is projected across the interdigital webs.
    palm = lookup("hand")[0]
    along = unit(lookup("middle_01")[0] - palm)
    wide = lookup("index_01")[0] - lookup("pinky_01")[0]
    dorsal = side * unit(np.cross(wide, along))
    h = (p - palm) @ dorsal
    raised = np.zeros(len(p))
    for digit in ("index", "middle", "ring", "pinky", "thumb"):
        for j in (1, 2, 3):
            name = f"{digit}_0{j}"
            joint = lookup(name)[0]
            dist = np.linalg.norm(p - joint, axis=1)
            if j == 1 and digit != "thumb":
                axis = joint - palm
                t = ((p - palm) @ axis) / (axis @ axis)
                across = (p - palm) @ unit(np.cross(axis, dorsal))
                raised += 1.6 * bell(across, 0, 0.006) * bell(t, 0.651, 0.349)
            raised += (2.2 if j == 1 else 1.0) * bell(dist, 0, 0.022 if j == 1 else 0.013) * weights(name)
    return raised[:, None] * dorsal * np.clip(h[:, None] / 0.010, 0.0, 1.0)


def refine(points, source, female, style):
    """Refine each independent basis or shape key, keeping vertex IDs intact."""
    p = points.astype(float)
    indices = {n: i for i, n in enumerate(source["names"])}
    joints = source["joints"]
    weight = source["weights"]
    mm = 0.001 * (0.70 if female else 1.0)
    muscle = mm * {"base": 1.0, "power": 1.19, "lean": 0.73, "stout": 0.64, "veteran": 0.60}[style]
    delta = np.zeros_like(p)
    for side, suffix in [(1, "_l"), (-1, "_r")]:

        def lookup(name, suffix=suffix):
            return joints[indices[name + suffix]]

        def weights(name, suffix=suffix):
            return weight[:, indices[name + suffix]]

        for name, brush in [("upperarm", upper_arm), ("lowerarm", forearm), ("calf", lower_leg)]:
            t, normal, stroke = section(p, lookup(name), side, name == "calf")
            relief = brush(t, stroke)
            delta += normal * (relief * weights(name) * muscle)[:, None]
        delta += hand_relief(p, lookup, weights, side) * mm
    # Two neck bands narrow at the sternal notch; do not affect the face.
    x, _y, z = p.T
    h = z.max()
    t = (z / h - 0.835) / 0.044
    cord = bell(np.abs(x), 0.021 + 0.044 * t, 0.011) * bell(t, 0.55, 0.47)
    neck = weight[:, indices["neck_01"]] * np.clip((0.879 - z / h) * 110, 0.0, 1.0)
    delta[:, 1] -= (4.5 * cord + 2.0 * bell(x, 0, 0.018) * bell(t, 0.56, 0.25)) * neck * muscle
    return (p + delta).astype(points.dtype)


def finger_rotation(n, parent, bones, sign, load, rig):
    """Curl and adduct around the palm, not around a fixed world Y axis."""
    from mathutils import Quaternion

    digit, number, hand = n.split("_")
    j = int(number) - 1

    def at(stem):
        return rig.data.bones[stem + "_" + hand].head_local

    long = (at("middle_01") - at("hand")).normalized()
    lateral = at("index_01") - at("pinky_01")
    dorsal = lateral.cross(long).normalized() * sign
    hinge = long.cross(dorsal).normalized()
    # The cage already bends the fingers modestly. Curl increases towards
    # the little finger; fan angles bring the extended fingers together.
    spread, free, grip = {
        "thumb": (8.0, (-6.0, -4.0, 6.0), (-7.0, 7.0, 12.0)),
        "index": (12.0, (-2.0, 7.0, 2.0), (9.0, 21.0, 6.0)),
        "middle": (-1.0, (1.0, 13.0, 4.0), (13.0, 23.0, 9.0)),
        "ring": (-8.0, (6.0, 17.0, 5.0), (16.0, 26.0, 9.0)),
        "pinky": (-15.0, (6.0, 18.0, 6.0), (18.0, 27.0, 10.0)),
    }[digit]
    fan = spread if j == 0 else 0.0
    curl = (grip if load else free)[j]
    return parent @ Quaternion(dorsal, radians(sign * fan)) @ Quaternion(hinge, radians(-curl))


def wrist_rotation(axis, direction, forearm, aim):
    """Share palm roll with the limb instead of twisting a short wrist 120°."""
    straight = (forearm @ axis).rotation_difference(direction) @ forearm
    if straight.dot(aim) < 0:
        aim = aim.copy()
        aim.negate()
    angle = (straight.inverted() @ aim).angle
    return straight.slerp(aim, min(1.0, radians(32.0) / max(angle, 1e-6)))
