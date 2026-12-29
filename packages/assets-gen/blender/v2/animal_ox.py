"""Measured joints, skin and motion for the supplied work ox."""

from math import cos, hypot, pi, sin, sqrt, tau

from land_animal_motion import folded_leg
from sheep_motion import eased


SOURCE_YAW = 0.0
SOURCE_WITHERS = 1.043
SHOULDER_HEIGHT = .645
TRIANGLE_LIMIT = 3_000
WALK_FRAMES = 33
WALK_SCALE = 1.0
NECK_PITCH = 1.25

BONES = {
    "Torso": ((.001, .106, .669), None),
    "Neck": ((.049, -.387, .675), "Torso"),
    "Nape": ((.068, -.485, .740), "Neck"),
    "Head": ((.106, -.681, .880), "Nape"),
    "Jaw": ((.114, -.758, .803), "Head"),
    "EarL": ((-.057, -.696, .925), "Head"),
    "EarR": ((.218, -.645, .917), "Head"),
    "Tail": ((.073, .852, .913), "Torso"),
}

# Preserve the stagger in the donor's four feet. Stations come from the side and sole sections.
LEGS = {
    "ForeL": (-.161, -.349, .535, -.346, .267, -.332, .077),
    "ForeR": (.102, -.270, .539, -.257, .266, -.234, .073),
    "HindL": (-.080, .606, .643, .582, .311, .500, .077),
    "HindR": (.084, .734, .647, .796, .303, .780, .073),
}

# The hind hoof touches down shortly before the forehoof on the same side.
PHASE = {"HindL": 0.0, "ForeL": .80, "HindR": .50, "ForeR": .30}
SOLE_LIFT = {"ForeL": .0048, "ForeR": .0024, "HindL": .0096, "HindR": 0.0}


def _leg_skin(x, y, z):
    fore = y < .18
    seam = -.023 if fore else -.013
    name = ("Fore" if fore else "Hind") + ("L" if x < seam else "R")
    leg_x, hip, hip_z, knee, knee_z, ankle, ankle_z = LEGS[name]
    t = max(0.0, min(1.0, (z - knee_z) / (hip_z - knee_z)))
    axis_y = knee + t * (hip - knee)
    upper = (1.0 - eased((abs(y - axis_y) - .116) / .129))
    upper *= 1.0 - eased((abs(x - leg_x) - .091) / .139)
    inner = 1.0 - eased((abs(x - seam) - .010) / .052)
    # The dewlap hangs between the forelegs. The rear legs stay separate down to the hock.
    if not fore:
        inner *= eased((z - .452) / .105)
    upper *= 1.0 - inner
    blend = eased((z - .307) / .105)
    strength = (1.0 - blend + blend * upper) * (1.0 - eased((z - .392) / (hip_z - .367)))
    shin = 1.0 - eased((z - knee_z + .074) / .136)
    # Carry the flex through the pastern above the cloven hoof.
    hoof = 1.0 - eased((z - ankle_z + .039) / .118)
    return name, strength, shin, hoof


def weights(x, y, z):
    # The tail tuft and the right hock overlap in side view. Fit their separation
    # across the oblique cross-sections to keep the tuft off both rear leg chains.
    tail_edge = .861 + .030 * (1 - eased((z - .242) / .055)) + .046 * eased((z - .50) / .175)
    tail_blend = .004 + .023 * eased((z - .60) / .14)
    tail = eased((y + .55 * x - tail_edge + tail_blend) / (2 * tail_blend))
    tail *= eased((z - .132) / .024) * (1.0 - eased((z - .714) / .170))
    if z > 1.045 and y < -.66:
        return {"Head": 1.0}

    leg, strength, shin, hoof = _leg_skin(x, y, z)
    strength *= 1.0 - tail
    body = 1.0 - tail - strength
    neck = eased((-y - .330 - (z - .72) * .09) / .327)
    head = eased((-y - .632 + (z - .82) * .174) / .151)
    neck = max(neck, head)
    nape = max(head, min(neck, eased((-y - .500 - (z - .72) * .06) / .235)))

    ear_window = eased((z - .849) / .044) * (1.0 - eased((z - .948) / .039))
    ear_window *= eased((-y - .571) / .058) * (1.0 - eased((-y - .740) / .054))
    ear_left = ear_window * eased((-.046 - x) / .081)
    ear_right = ear_window * eased((x - .215) / .070)
    jaw = eased((-y - .759) / .086) * (1.0 - eased((z - .697) / .075))
    skull = (1.0 - ear_left - ear_right) * body * head

    influence = {
        "Torso": body * (1.0 - neck),
        "Tail": tail,
        "Neck": body * (neck - nape),
        "Nape": body * (nape - head),
        "Head": skull * (1.0 - jaw),
        "Jaw": skull * jaw,
        "EarL": body * head * ear_left,
        "EarR": body * head * ear_right,
        leg: strength * (1.0 - shin),
        leg + "Shin": strength * shin * (1.0 - hoof),
        leg + "Hoof": strength * shin * hoof,
    }
    strongest = sorted(influence, key=influence.get, reverse=True)[:4]
    total = sum(influence[name] for name in strongest)
    return {name: influence[name] / total for name in strongest if influence[name] > 0.0}


def walk(pose, t, legs, scale):
    phase = tau * t
    rise = scale * (-.017 + .008 * (1.0 - cos(2.0 * phase)) * .5)
    pose["Neck"].rotation_euler.x = .039 * sin(2.0 * phase + .37)
    pose["Head"].rotation_euler.x = -.027 * sin(2.0 * phase + .37)
    pose["Tail"].rotation_euler.y = .066 * sin(phase + .38)
    feet = {}
    for name, stance in legs.items():
        fore = name.startswith("Fore")
        on_ground = .67 if fore else .64
        travel = scale * (.091 if fore else .097)
        lift = scale * (.050 if fore else .042)
        _, hip, hip_z, knee, knee_z, ankle, ankle_z = stance
        height = ankle_z - SOLE_LIFT[name]
        step = (t + PHASE[name]) % 1.0
        if step < on_ground:
            y = ankle + travel * (2.0 * step / on_ground - 1.0)
            z, tip = height, 0.0
        else:
            swing = (step - on_ground) / (1.0 - on_ground)
            y = ankle + travel * (1.0 - 2.0 * eased(swing))
            z = height + lift * sin(pi * swing) ** 1.35
            tip = -.125 * sin(tau * swing)
        reach = hypot(knee - hip, knee_z - hip_z) + hypot(ankle - knee, ankle_z - knee_z) - .002
        rise = min(rise, z + sqrt(reach * reach - (y - hip) ** 2) - hip_z)
        feet[name] = y, z, tip
    pose["Torso"].location.z = rise
    for name, (y, z, tip) in feet.items():
        folded_leg(pose, name, legs[name], y, z - rise, tip)


def graze(pose, t, legs, scale):
    down = eased(t / .28) * eased((1.0 - t) / .27)
    search = sin(tau * 2.0 * t)
    pitch = .070 * down
    lower = -.034 * down
    torso = pose["Torso"]
    torso.rotation_euler.x = pitch
    torso.location.z = lower
    pose["Neck"].rotation_euler = (.69 * NECK_PITCH * down, 0, .052 * search * down)
    pose["Nape"].rotation_euler.x = .31 * NECK_PITCH * down
    pose["Nape"].location.y = -.024 * down
    pose["Head"].rotation_euler.x = down * (-.237 + .026 * sin(tau * 5.0 * t))
    pose["Jaw"].rotation_euler.x = -.045 * down * (.5 + .5 * sin(tau * 8.0 * t))
    pose["Tail"].rotation_euler.y = .047 * down * sin(tau * t)
    origin = torso.bone.head_local
    # Solve against the original ground targets while the ox shifts its weight forward.
    for name, stance in legs.items():
        ankle, height = stance[-2:]
        y = ankle - origin.y
        z = height - origin.z - lower - SOLE_LIFT[name] * down
        target_y = origin.y + cos(pitch) * y + sin(pitch) * z
        target_z = origin.z - sin(pitch) * y + cos(pitch) * z
        folded_leg(pose, name, stance, target_y, target_z, -pitch)
