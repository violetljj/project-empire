"""Anatomy and motion fitted to the reviewed dromedary source mesh."""

from math import cos, hypot, pi, sin, sqrt, tau

from land_animal_motion import folded_leg, rest_motion
from sheep_motion import eased


SOURCE_YAW = 0.0
SOURCE_WITHERS = 1.150
SHOULDER_HEIGHT = .84
TRIANGLE_LIMIT = 3200
WALK_FRAMES = 34
WALK_SCALE = SHOULDER_HEIGHT / SOURCE_WITHERS

BONES = {
    "Torso": ((0, .195, .850), None),
    "Neck": ((0, -.205, .865), "Torso"),
    "NeckMid": ((-.004, -.435, .858), "Neck"),
    "NeckUpper": ((-.008, -.556, 1.040), "NeckMid"),
    "Head": ((-.006, -.657, 1.152), "NeckUpper"),
    "Jaw": ((.005, -.743, 1.125), "Head"),
    "EarL": ((-.077, -.648, 1.203), "Head"),
    "EarR": ((.055, -.644, 1.207), "Head"),
    "Tail": ((.038, .842, .924), "Torso"),
}

# The reviewed mesh stands with all four pads at different fore-aft positions.
LEGS = {
    "ForeL": (-.119, .005, .733, .0842, .360, .1058, .065),
    "ForeR": (.119, -.086, .733, -.1402, .360, -.2114, .065),
    "HindL": (-.065, .588, .835, .6598, .380, .5368, .065),
    "HindR": (.075, .713, .850, .8592, .385, .8291, .065),
}
PAD_FLOOR = {"ForeL": .0156, "ForeR": .0078, "HindL": .0078, "HindR": 0.0}
TOUCHDOWN = {"HindL": 0.0, "ForeL": .12, "HindR": .50, "ForeR": .62}
WALK_CENTER = {"ForeL": .044, "ForeR": -.139, "HindL": .593, "HindR": .743}
GRAZE_STEP = {
    "ForeL": (.125, (.02, .12), (.86, .98)),
    "ForeR": (-.170, (.13, .27), (.72, .85)),
}


def _leg_weights(x, y, z):
    name = ("Fore" if y < .33 else "Hind") + ("L" if x < 0 else "R")
    _, hip_y, _, _, joint_z, _, _ = LEGS[name]
    thigh = 1 - eased((z - .58) / .32)
    # Below the belly, the cross-sections already separate into the four limbs.
    hip_zone = eased((abs(x) - .024) / .069) * eased((.275 - abs(y - hip_y)) / .109)
    limb = thigh * (1 - eased((z - .553) / .106) * (1 - hip_zone))
    shin = limb * (1 - eased((z - joint_z + .065) / .130))
    pad = shin * (1 - eased((z - .058) / .072))
    return {name: limb - shin, name + "Shin": shin - pad, name + "Hoof": pad}, limb


def weights(x, y, z):
    # The tail tip lies immediately behind the right hock in this source pose.
    tail_edge = max(.863, .916 - .39 * (z - .450))
    tail = (eased((y - tail_edge + .004) / .008)
            * eased((.095 - abs(x - .055)) / .040)
            * eased((z - .437) / .017) * (1 - eased((z - .868) / .088)))
    legs, limb = _leg_weights(x, y, z)
    # The heavy neck rolls over the brisket. A narrow weight band folds
    # the underside through itself just before the muzzle reaches the grass.
    neck = eased((-y - .101) / .277) * eased((z - .58) / .204)
    middle = neck * eased((-y - .341 + .35 * (z - .867)) / .189)
    upper = middle * eased((z - .882 + .90 * (-y - .533)) / .177)
    # Keep the crown on the skull and let the bend fall across the throat and poll.
    head = upper * eased((-y - .505 + .94 * (z - 1.083)) / .208)
    ear = (eased((z - 1.178) / .086) * eased((abs(x) - .045) / .057)
           * eased((y + .750) / .071) * (1 - eased((y + .610) / .075)))
    jaw = head * eased((-y - .696) / .124) * eased((1.155 - z) / .066)
    skin = (1 - limb) * (1 - tail) * (1 - ear)
    shares = {name: weight * (1 - tail) for name, weight in legs.items()}
    shares.update({
        "Torso": skin * (1 - neck),
        "Neck": skin * (neck - middle),
        "NeckMid": skin * (middle - upper),
        "NeckUpper": skin * (upper - head),
        "Head": skin * (head - jaw),
        "Jaw": skin * jaw,
        "EarL" if x < 0 else "EarR": (1 - limb) * (1 - tail) * ear,
        "Tail": tail,
    })
    largest = sorted(shares.items(), key=lambda weight: -weight[1])[:4]
    total = sum(weight for _, weight in largest)
    return {name: weight / total for name, weight in largest if weight > 1e-6}


def _fit_soles(pose, legs, feet, rise):
    # Keep the torso as high as the current steps allow, with room to bend the knee.
    for name, (_, hip, hip_z, knee, knee_z, ankle, ankle_z) in legs.items():
        y, z, _ = feet[name]
        length = hypot(knee - hip, knee_z - hip_z) + hypot(ankle - knee, ankle_z - knee_z)
        reach = sqrt((length - .0017) ** 2 - (y - hip) ** 2)
        rise = min(rise, z + reach - hip_z)
    pose["Torso"].location.z = rise
    for name, (y, z, tip) in feet.items():
        folded_leg(pose, name, legs[name], y, z - rise, tip)


def idle(pose, t, legs, scale):
    rest_motion(pose, tau * t)
    pose["Torso"].scale.z = 1.0
    feet = {
        name: (stance[-2], stance[-1] - scale * PAD_FLOOR[name], 0.0)
        for name, stance in legs.items()
    }
    _fit_soles(pose, legs, feet, scale * -.010)


def walk(pose, t, legs, scale):
    phase = tau * t
    rise = scale * (-.009 + .008 * cos(2 * phase + .31))
    pose["Neck"].rotation_euler.x = .048 * sin(phase * 2 + .22)
    pose["NeckMid"].rotation_euler.x = -.039 * sin(phase * 2 - .17)
    pose["NeckUpper"].rotation_euler.x = -.023 * sin(phase * 2 - .40)
    pose["Head"].rotation_euler.x = .020 * sin(phase * 2 - .70)
    pose["Tail"].rotation_euler.y = .118 * sin(phase + .30)
    feet = {}
    for name, stance in legs.items():
        # Start the loop close to the source's staggered stand.
        offset = (t - .14 - TOUCHDOWN[name]) % 1
        support = .65
        step = scale * .128
        ankle_y, ankle_z = stance[-2:]
        center = ankle_y + scale * (WALK_CENTER[name] - LEGS[name][-2])
        floor = ankle_z - scale * PAD_FLOOR[name]
        if offset < support:
            y = center + step * (2 * offset / support - 1)
            z, tip = floor, 0.0
        else:
            swing = (offset - support) / (1 - support)
            y = center + step * (1 - 2 * eased(swing))
            z = floor + scale * .083 * sin(pi * swing) ** 1.45
            tip = .115 * sin(tau * swing)
        feet[name] = (y, z, tip)
    _fit_soles(pose, legs, feet, rise)


def graze(pose, t, legs, scale):
    down = eased((t - .05) / .29) * eased((.99 - t) / .31)
    reaching = sin(tau * 2 * t)
    chew = .5 + .5 * sin(tau * 8 * t)
    rise = scale * (-.010 - .073 * down)
    pose["Neck"].rotation_euler = (1.00 * down, 0, .036 * down * reaching)
    pose["NeckMid"].rotation_euler.x = (1.00 + .020 * reaching) * down
    pose["NeckUpper"].rotation_euler.x = -.290 * down
    pose["Head"].rotation_euler.x = (-.915 + .012 * reaching) * down
    pose["Jaw"].rotation_euler.x = .082 * chew * down
    pose["EarL"].rotation_euler.z = .099 * down * reaching
    pose["EarR"].rotation_euler.z = -.086 * down * sin(tau * 2 * t + .75)
    pose["Tail"].rotation_euler.y = .065 * down * sin(tau * t)
    feet = {}
    for name, stance in legs.items():
        ankle_y, ankle_z = stance[-2:]
        y = ankle_y
        z = ankle_z - scale * PAD_FLOOR[name]
        if name in GRAZE_STEP:
            stride, outward, home = GRAZE_STEP[name]
            out_phase = max(0.0, min(1.0, (t - outward[0]) / (outward[1] - outward[0])))
            home_phase = max(0.0, min(1.0, (t - home[0]) / (home[1] - home[0])))
            y += scale * stride * eased(out_phase) * (1 - eased(home_phase))
            z += scale * .055 * (sin(pi * out_phase) + sin(pi * home_phase))
        feet[name] = (y, z, 0.0)
    _fit_soles(pose, legs, feet, rise)
