"""Nocturne • fitted V2 mounted blade arm, asymmetric cloth and feather response."""

from math import sin

import canter
import canter_rider
import hussar_reins
import numpy as np
from hussar_stations import ARMS, REIN
from motion_math import Bone, V, align, chain, mix, rx, ry, rz, smooth, unit

seconds = {"Hussar": canter.seconds["Knight"].copy()}
CLOTH = ("Chest | Pelisse", "Chest | Satin lining", "Chest | Cloak cross")


def joints(mesh, role):
    import issue

    links = issue.joints(mesh, "Knight")
    links[mesh["groups"] == "M.Body", 0] = 3 * 17
    # The wing belongs to the saddle; the flying corner of the mantle trails
    # the torso rather than following the face in live correction.
    cloth = np.isin(mesh["groups"], CLOTH)
    links[cloth, 0] = 2 + 16
    links[cloth, 1] = 0.64 * smooth(0.138, 0.9, mesh["p"][cloth, 1])
    return links


def flutter(a, groups):
    k = np.isin(groups, CLOTH)
    p = a.p[k]
    x, y, z = p.T
    free = smooth(0.037, 0.963, y)
    # Add open folds and let the cloth flatten out in a gallop.
    mix = free[:, None] * 0.74
    a.u[k] += mix * (a.back(p) - a.u[k])
    a.v[k] += mix * (a.n[k] @ a.back.r.T - a.v[k])
    air = 0.23 * a.walk + a.fast + 0.49 * a.hit
    wave = np.sin(2 * a.wave - 7.2 * y + 4.5 * x)
    a.u[k, 0] += free * (0.027 + 0.044 * air) * np.sin(a.wave - 5 * y)
    a.u[k, 1] += free * (0.123 * air + 0.016 * wave)
    a.u[k, 2] += free * (0.221 * air + (0.024 + 0.028 * air) * wave)
    # The bolted arch stays fixed. Free vane ends lag behind the rail.
    k = groups == "Saddle • Falcon wing"
    _, y, z = a.p[k].T
    free = smooth(0.576, 1.043, y)
    a.u[k, 0] += free * (0.013 + 0.023 * air) * np.sin(a.wave * 2.0 - 7 * z)
    a.u[k, 2] += free * (0.012 + 0.015 * air) * np.sin(a.wave * 2.0 - 5.6 * z)


def stroke(phase):
    """Continuous shoulder, elbow, fist. Angles relative to the saddle;
    yaw is the outward swing and depression is positive below horizontal.
    The elbow leads out, then lengthens forward rather than lifting to
    shoulder height. The edge carries on after the shoulder slows.
    """
    table = np.array(
        [
            # frame, upper yaw/drop, fore yaw/drop, fist yaw/drop, pronation
            [0, 75, 45, 16, -12, 0, 0, 0],
            [6, 84, 37, 29, -25, 22, -26, -4],
            [13, 79, 24, 35, -56, 33, -62, -17],
            [17, 62, 20, 17, -43, 18, -51, -11],
            [21, 39, 15, 4, -18, 4, -19, -3],
            [25, 25, 24, 5, 18, 4, 38, 0],
            [30, 45, 57, 13, 68, 8, 90, -8],
            [34, 72, 61, 28, 58, 23, 73, -9],
            [39, 81, 55, 29, 13, 32, 18, -7],
            [45, 75, 45, 16, -12, 0, 0, 0],
        ],
        dtype=float,
    )
    f = phase * 45
    x, y = table[:, 0], table[:, 1:]
    slope = np.zeros_like(y)
    slope[1:-1] = (y[2:] - y[:-2]) / (x[2:] - x[:-2])[:, None]
    k = max(np.searchsorted(x, f) - 1, 0)
    span = x[k + 1] - x[k]
    t = (f - x[k]) / span
    v = mix(y[k], y[k + 1], t * t * (3 - 2 * t)) + t * (1 - t) * span * (
        (1 - t) * slope[k] - t * slope[k + 1]
    )
    ua, ub, fa, fb, yaw, drop, roll = np.radians(v)

    def axis(a, b):
        return rz(-a) @ rx(b) @ V([0.0, -1.0, 0.0])

    # Roll the working edge into the forward lane as the elbow opens.
    # Let the elbow track slightly wider as the fist turns in; a rigid
    # rotation of the whole arm would drive the guard into the off rein.
    inward = smooth(22, 26.75, f) * smooth(33.8, 26.75, f)
    return (
        axis(ua + 0.104 * inward, ub),
        axis(fa - 0.032 * inward, fb),
        -yaw + 0.326 * inward,
        drop - 0.044 * inward,
        roll + 0.018 * inward,
    )


def sword_arm(a, chest):
    """Cut by shoulder and elbow, not a wrist rotating in isolation.
    The bevel follows the velocity of the working third of the blade.
    """
    a.chest = chest
    shoulder, elbow, wrist = ARMS[-1]
    upper_vector = elbow - shoulder
    fore_vector = wrist - elbow
    base = a.back.r
    from_chest = base.T @ chest.r
    u = from_chest @ unit(upper_vector)
    v = from_chest @ unit(fore_vector)
    tilt = 0.024 * sin(a.c) + 0.063 * a.walk + 0.153 * a.fast - 0.17 * a.rear
    roll = -0.065 * a.fast
    yaw = -0.048 * a.move
    if a.attack:
        up, front, yaw, tilt, roll = stroke(a.t)
        weight = a.pulse(0.0, 0.085, 0.915, 1.0)
        u = mix(u, up, weight)
        v = mix(v, front, weight)
    elif a.charge or a.recoil:
        load = 1.0 if a.charge else 1 - smooth(0.0, 0.41, a.t)
        u = mix(u, V([-0.68, -0.679, 0.227]), load)
        v = mix(v, V([-0.235, -0.901, -0.37]), load)
        tilt += load * (0.58 if a.charge else 0.73)
        yaw -= 0.073 * load
    else:
        tilt += a.fall * 0.93
    arm = Bone(shoulder, chest(shoulder), base @ align(upper_vector, u))
    fore = Bone(elbow, arm(elbow), base @ align(fore_vector, v))
    hand = Bone(wrist, fore(wrist), base @ rz(yaw) @ rx(tilt) @ ry(roll))
    left = a.p[:, 0] < 0
    upper = a.ispart("upper") & left
    blend = smooth(-0.047, 0.103, (a.p[upper] - shoulder) @ unit(upper_vector))
    a.blend(upper, [chest, arm], [1 - blend, blend])
    a.apply(a.ispart("bracer") & left, fore)
    a.apply((a.ispart("gauntlet") & left) | a.ispart("lance"), hand)
    a.sword = hand
    a.forearm = fore


def rein_arm(a, chest):
    # Keep the off-side leather above the withers, even when leaning
    # through contact. The left elbow absorbs the forward movement.
    shoulder, _elbow, wrist = ARMS[1]
    start = chest(shoulder)
    anchor = a.back(
        REIN
        + V(
            [
                0.019 * a.hit,
                -0.112 * a.hit - 0.055 * a.set,
                0.024 * a.hit - 0.025 * a.set + 0.014 * a.move * sin(a.c),
            ]
        )
    )
    rotation = a.back.r @ rx(0.17 * a.lean)
    end = anchor + rotation @ (wrist - REIN)
    line = end - start
    end = start + unit(line) * min(np.linalg.norm(line), 0.521)
    pole = a.back.r @ V([0.36, 0.195, -0.874])
    arm, fore = chain(ARMS[1], start, end, pole, chest.r)
    hand = Bone(wrist, end, rotation)
    left = a.p[:, 0] > 0
    a.apply(a.ispart("upper") & left, arm)
    a.apply(a.ispart("bracer") & left, fore)
    a.apply(a.ispart("gauntlet") & left, hand)
    a.reins = hand


def pose(p, n, groups, role, clip, t):
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0
    a = canter.Canter(p, n, groups, clip, t)
    a.parts["helmet"] |= a.ispart("skin")
    a.parts["skin"][:] = False
    a.lean += 0.086 * a.hit - 0.18 * a.charge
    a.travel = 3.24 * 2 * seconds[role][clip]
    a.apply(slice(None), a.back)
    a.horse()
    canter.canter_legs.skin(a)
    a.cloth()
    # Share the fitted Oath rein-side contact solver, but scope its temporary
    # stations to this evaluation so callers can bake other units afterwards.
    arm, arms, neck = canter_rider.arm, canter_rider.ARMS, canter_rider.NECK
    try:
        canter_rider.arm = lambda a, s, c: sword_arm(a, c) if s < 0 else rein_arm(a, c)
        canter_rider.ARMS = {s: V(rows) for s, rows in ARMS.items()}
        canter_rider.NECK = V([0.0, -0.015, 2.306])
        canter_rider.rider(a)
    finally:
        canter_rider.arm, canter_rider.ARMS, canter_rider.NECK = arm, arms, neck
    # Turn the throat into the collar, keeping shoulder skin under wool
    # when the head counter-rotates against the torso at full extension.
    throat = (groups == "M.Body") & (p[:, 2] < 2.336)
    weight = smooth(2.296, 2.336, p[throat, 2])[:, None]
    a.u[throat] = mix(a.chest(p[throat]), a.u[throat], weight)
    a.v[throat] = mix(n[throat] @ a.chest.r.T, a.v[throat], weight)
    hussar_reins.route(a, groups)
    flutter(a, groups)
    if a.death:
        a.drop()
    return a.u, unit(a.v)
