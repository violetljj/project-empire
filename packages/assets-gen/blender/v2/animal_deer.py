"""Skin and motion fitting for the reviewed antlerless deer."""

from math import cos, pi, sin, tau

from land_animal_motion import folded_leg
from sheep_motion import eased


SOURCE_YAW = 0.0
SOURCE_WITHERS = 1.245
SHOULDER_HEIGHT = .50
TRIANGLE_LIMIT = 2800
WALK_FRAMES = 28
WALK_SCALE = 1.0
NECK_PITCH = .91

BONES = {
    "Torso": ((0, .235, .925), None),
    "Neck": ((.006, -.155, 1.030), "Torso"),
    "NeckLower": ((.027, -.348, 1.014), "Neck"),
    "NeckMid": ((.055, -.468, 1.175), "NeckLower"),
    "Head": ((.076, -.602, 1.427), "NeckMid"),
    "Jaw": ((.079, -.671, 1.337), "Head"),
    "EarL": ((.021, -.571, 1.507), "Head"),
    "EarR": ((.125, -.548, 1.513), "Head"),
    "Tail": ((.082, .843, 1.163), "Torso"),
}

# The source stands with its fore and hind hooves staggered rather than mirrored.
LEGS = {
    "ForeL": (-.147, -.164, .785, -.083, .460, -.043, .121),
    "ForeR": (+.148, -.188, .788, -.206, .466, -.254, .119),
    "HindL": (-.061, .553, .827, .651, .492, .545, .110),
    "HindR": (+.128, .637, .840, .841, .481, .856, .109),
}

# Time of touchdown, from a left hind step through the next one.
CONTACTS = {"HindL": 0.0, "ForeL": .28, "HindR": .50, "ForeR": .78}


def blend(start, end, value):
    return eased((value - start) / (end - start))


def leg_center(leg, z):
    _, hip_y, hip_z, joint_y, joint_z, ankle_y, ankle_z = leg
    if z > joint_z:
        fraction = min(1, (z - joint_z) / (hip_z - joint_z))
        return joint_y + fraction * (hip_y - joint_y)
    fraction = max(-.18, (z - ankle_z) / (joint_z - ankle_z))
    return ankle_y + fraction * (joint_y - ankle_y)


def leg_weights(x, y, z):
    name, leg = min(
        LEGS.items(),
        key=lambda pair: (x - pair[1][0]) ** 2 + (y - leg_center(pair[1], z)) ** 2,
    )
    leg_x, _, hip_z, _, joint_z, _, ankle_z = leg
    along = 1 - blend(.62, hip_z + .095, z)
    along *= 1 - blend(.105, .218, abs(y - leg_center(leg, z)))
    along *= 1 - blend(.095, .175, abs(x - leg_x))
    hoof = 1 - blend(ankle_z - .022, ankle_z + .075, z)
    shin = 1 - blend(joint_z - .064, joint_z + .064, z)
    return {
        "Torso": 1 - along,
        name: along * (1 - shin),
        name + "Shin": along * shin * (1 - hoof),
        name + "Hoof": along * shin * hoof,
    }


def head_weights(x, y, z):
    ear_left = blend(.036, -.011, x)
    ear_right = blend(.117, .158, x)
    ear = blend(1.508, 1.588, z) * max(ear_left, ear_right)
    if z > 1.57:
        ear = max(ear, blend(1.57, 1.634, z))
    jaw = .80 * blend(-.672, -.782, y) * (1 - blend(1.282, 1.323, z))
    return {"Head": (1 - ear) * (1 - jaw), "Jaw": (1 - ear) * jaw,
            "EarL" if x < .074 else "EarR": ear}


def weights(x, y, z):
    # Keep the tail tuft free but ease its root into the haunch on both
    # sides of the UV seam as the short tail flicks.
    tail = blend(.791, .919, y) * blend(.735, .793, z) * (1 - blend(1.133, 1.232, z))
    if tail > 0:
        return {"Tail": tail, "Torso": 1 - tail}
    neck_axis = -y + .53 * (z - 1.03)
    if z < .94 and (z < .815 or neck_axis <= .205):
        return leg_weights(x, y, z)

    # Overlapping diagonal bands distribute the neck bend across the shoulder and throat.
    neck = blend(.205, .474, neck_axis) * blend(.815, 1.124, z)
    lower = blend(.320, .580, neck_axis)
    mid = blend(.465, .675, neck_axis)
    head = max(blend(1.241, 1.493, z), blend(-.605, -.774, y))
    if neck > .999 and mid > .999 and head > .999:
        return head_weights(x, y, z)
    return {
        "Torso": 1 - neck,
        "Neck": neck * (1 - lower),
        "NeckLower": neck * lower * (1 - mid),
        "NeckMid": neck * lower * mid * (1 - head),
        "Head": neck * lower * mid * head,
    }


def walk(pose, t, legs, scale):
    phase = tau * t
    rise = scale * (-.016 + .011 * (1 - cos(phase * 4)) / 2)
    pose["Torso"].location.z = rise
    pose["Neck"].rotation_euler.x = .025 * sin(phase * 2 + .38)
    pose["NeckLower"].rotation_euler.x = .017 * sin(phase * 2 + .52)
    pose["NeckMid"].rotation_euler.x = .017 * sin(phase * 2 + .9)
    pose["Head"].rotation_euler.x = -.042 * sin(phase * 2 + .72)
    pose["Tail"].rotation_euler.y = .13 * sin(phase + .35)
    pose["EarL"].rotation_euler.z = .035 * sin(phase)
    pose["EarR"].rotation_euler.z = .042 * sin(phase + 1.16)
    support = .67
    for name, stance in legs.items():
        offset = (t - CONTACTS[name]) % 1
        amplitude = scale * (.064 if name.startswith("Fore") else .081)
        ankle_y, ankle_z = stance[-2:]
        if offset < support:
            y = ankle_y + amplitude * (2 * offset / support - 1)
            z, tip = ankle_z - rise, 0
        else:
            swing = (offset - support) / (1 - support)
            y = ankle_y + amplitude * (1 - 2 * eased(swing))
            z = ankle_z - rise + scale * .041 * sin(pi * swing) ** 1.3
            tip = -.18 * sin(tau * swing)
        folded_leg(pose, name, stance, y, z, tip)


def graze(pose, t, _legs, _scale):
    down = eased(t / .28) * eased((1 - t) / .27)
    search = sin(tau * 1.4 * t)
    nibble = sin(tau * 6 * t)
    pose["Neck"].rotation_euler = ((NECK_PITCH + .013 * search) * down, 0, .026 * search * down)
    pose["NeckLower"].rotation_euler.x = (1.10 + .009 * search) * down
    pose["NeckMid"].rotation_euler.x = (.33 + .014 * search) * down
    pose["Head"].rotation_euler.x = (-1.52 + .015 * nibble) * down
    pose["Jaw"].rotation_euler.x = .063 * down * (.5 + .5 * nibble)
    pose["EarL"].rotation_euler.z = .12 * down * max(0, sin(tau * 3 * t)) ** 2
    pose["EarR"].rotation_euler.z = -.11 * down * max(0, sin(tau * 3 * t + 1.1)) ** 2
