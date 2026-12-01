"""Grounded quadruped motion based on the sheep's two-bone leg solve."""

from math import acos, atan2, cos, hypot, pi, sin, tau

from sheep_motion import eased


WALK_PHASE = {"HindL": 0, "ForeL": .23, "HindR": .50, "ForeR": .73}


def folded_leg(pose, name, stance, y, z, tip):
    _, hip, hip_z, joint, joint_z, ankle, ankle_z = stance
    upper = hypot(joint - hip, joint_z - hip_z)
    lower = hypot(ankle - joint, ankle_z - joint_z)
    reach = hypot(y - hip, z - hip_z)
    reach = max(abs(upper - lower) + .001, min(upper + lower - .001, reach))
    towards = atan2(z - hip_z, y - hip)
    cosine = (upper * upper + reach * reach - lower * lower) / (2 * upper * reach)
    bend = acos(max(-1, min(1, cosine)))
    upper_rest = atan2(joint_z - hip_z, joint - hip)
    lower_rest = atan2(ankle_z - joint_z, ankle - joint)
    side = -1 if upper_rest < atan2(ankle_z - hip_z, ankle - hip) else 1
    proximal = towards + side * bend
    distal = atan2(reach * sin(towards) - upper * sin(proximal),
                   reach * cos(towards) - upper * cos(proximal))
    hip_turn = proximal - upper_rest
    shin_turn = distal - lower_rest
    pose[name].rotation_euler.x = hip_turn
    pose[name + "Shin"].rotation_euler.x = shin_turn - hip_turn
    pose[name + "Hoof"].rotation_euler.x = tip - shin_turn


def rest_motion(pose, phase):
    breath = sin(2 * phase)
    pose["Torso"].scale = (1 + .004 * breath, 1, 1 + .007 * breath)
    pose["Neck"].rotation_euler = (.024 * sin(phase), .012 * sin(2 * phase), .024 * sin(phase + .2))
    pose["Head"].rotation_euler.x = .022 * cos(phase)
    pose["Jaw"].rotation_euler.x = -.019 * (.5 + .5 * sin(phase * 5)) ** 3
    pose["EarL"].rotation_euler.z = .19 * max(0, sin(phase + .45)) ** 6
    pose["EarR"].rotation_euler.z = -.17 * max(0, sin(phase - 1.08)) ** 6
    pose["Tail"].rotation_euler.y = .075 * sin(2 * phase)


def walk_motion(pose, t, legs, scale):
    phase = tau * t
    rise = scale * (-.012 + .008 * (1 - cos(phase * 4)) / 2)
    pose["Torso"].location.z = rise
    pose["Neck"].rotation_euler.x = .046 * sin(phase * 2 + .46)
    pose["Head"].rotation_euler.x = -.028 * sin(phase * 2 + .46)
    pose["Tail"].rotation_euler.y = .105 * sin(phase + .5)
    for name, stance in legs.items():
        offset = (t + WALK_PHASE[name]) % 1
        support = .63
        step = scale * (.078 if name.startswith("Fore") else .091)
        ankle_y, ankle_z = stance[-2:]
        if offset < support:
            y = ankle_y + step * (2 * offset / support - 1)
            z, tip = ankle_z - rise, 0
        else:
            swing = (offset - support) / (1 - support)
            y = ankle_y + step * (1 - 2 * eased(swing))
            z = ankle_z - rise + scale * .060 * sin(pi * swing) ** 1.35
            tip = -.16 * sin(tau * swing)
        folded_leg(pose, name, stance, y, z, tip)


def graze_motion(pose, t, neck_pitch):
    down = eased(t / .24) * eased((1 - t) / .24)
    searching = sin(tau * 2 * t)
    pose["Neck"].rotation_euler = (neck_pitch * down + .022 * searching * down, 0, .065 * searching * down)
    pose["Head"].rotation_euler.x = .10 * down + .022 * down * sin(tau * 5 * t)
    pose["Jaw"].rotation_euler.x = -.070 * down * (.5 + .5 * sin(tau * 10 * t))
    pose["EarL"].rotation_euler.z = .11 * down * searching
    pose["EarR"].rotation_euler.z = -.115 * down * sin(tau * 2 * t + .9)
