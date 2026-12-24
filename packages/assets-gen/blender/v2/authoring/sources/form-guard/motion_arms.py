"""Wrist locks, attack trajectories and coupled weapon flex for guard VATs."""

from math import cos, sin, tau

import numpy as np
from motion_math import Bone, V, X, Y, Z, align, chain, mix, rx, ry, rz, smooth, unit

STAFF = V([-0.3600, -0.3492, 1.1538])
GRIP = V([0.3417, -0.2695, 1.0371])
NOCK = V([0.18979, -0.200417, 1.040])
FREE = V([0.327, -0.077, 0.821])
DRAW = V([-0.265, -0.073, 0.782])


def rest_hand(q, s, limb, full=False):
    # Free arms swing opposite the leg. Keep the fingers low and relaxed.
    shoulder, elbow, wrist = limb
    c = q.c - 0.20 * tau
    a = 0.087 * s
    swing = -0.024
    flex = -0.042
    if q.move:
        swing = -(0.78 if q.run else 0.58) * s * sin(c + 0.106)
        flex = -0.45 - 0.23 * abs(cos(c)) if q.run else -0.21 - 0.10 * cos(c) * s
        a += s * 0.048
    if q.death:
        a += s * 0.58 * q.fall
        swing = 0.213 * q.fall
        flex = -0.206 * q.fall
    u = q.chest.r @ ry(-a) @ rx(swing)
    r = u @ rx(flex)
    w = q.chest(shoulder) + u @ (elbow - shoulder) + r @ (wrist - elbow)
    if full:
        return Bone(shoulder, q.chest(shoulder), u), Bone(wrist, w, r)
    return Bone(wrist, w, r)


def spear(q):
    """Hand axes and socket: a single frame controls the entire ash shaft."""
    h = q.hit
    rest = q.chest(STAFF)
    tilt = 0.085 + 0.023 * sin(q.c)
    yaw = 0.034 * sin(q.c - 0.72)
    roll = 0.0
    if q.move:
        rest += V([-0.03, 0.095 + 0.068 * sin(q.c - 0.7), 0.104 + 0.029 * sin(q.c * 2)])
        tilt = (0.775 if q.run else 0.445) + 0.064 * cos(q.c - 0.4)
        yaw = 0.089 + 0.073 * sin(q.c)
        roll = 0.24
    if q.attack:
        ready = q.pulse(0.019, 0.344, 0.767, 1.0)
        rest = mix(rest, V([-0.308, 0.117, 1.092]), ready)
        rest += V([0.021, -0.455, 0.005]) * h
        tilt = mix(0.085, 1.275, ready) + 0.329 * h
        yaw = mix(0.0, 0.305, ready) - 0.197 * h
        roll = 0.86 * ready
    if q.brace:
        # Keep the standard legible above the helmet in defensive formation.
        rest = STAFF + V(
            [-0.021 + 0.006 * sin(q.c), 0.026 + 0.01 * cos(q.c), 0.016 + 0.012 * sin(q.c + 0.18)]
        )
        tilt = 0.295 + 0.024 * cos(q.c - 0.31)
        roll = 0.14
        yaw = -0.32 + 0.034 * sin(q.c)
    if q.death:
        release = smooth(0.038, 0.729, q.t)
        rest = mix(STAFF, V([-0.658, -0.041, 0.052]), release)
        tilt = mix(0.085, 1.572, release)
        rest[2] = max(rest[2], 1.154 * cos(tilt) + 0.024)
        yaw = -0.12 * release
        roll = -0.87 * release
    return Bone(STAFF, rest, rz(yaw) @ rx(tilt) @ rz(roll))


def bow(q):
    """Bow moves independently of wrist twist; string configuration depends on draw."""
    grip = q.chest(GRIP)
    lift, nock, draw = 0.0, 0.0, 0.0
    pitch = -0.021 + 0.023 * sin(q.c)
    cant = 0.03
    yaw = 0.0
    if q.move:
        grip += V([0.056, -0.073 + 0.085 * sin(q.c + 0.21), 0.081 - 0.017 * sin(2 * q.c)])
        cant = -0.238
        pitch = (0.677 if q.run else 0.314) - 0.08 * sin(q.c)
        yaw = -0.34
    if q.attack:
        nock = q.pulse(0.014, 0.241, 0.72, 0.968)
        lift = q.pulse(0.232, 0.484, 0.62, 0.855)
        release = smooth(0.541, 0.58, q.t)
        draw = smooth(0.262, 0.486, q.t) * (1.0 - release)
        # Keep the sight line level until the nock has cleared the draw hand.
        flex = q.pulse(0.58, 0.635, 0.648, 0.726)
        grip = mix(GRIP, V([0.043, -0.477, 1.215]), nock)
        grip = mix(grip, V([-0.147, -0.672, 1.365]), lift)
        grip[0] = mix(grip[0], -0.147, q.pulse(0.228, 0.383, 0.637, 0.794))
        grip += V([0.009, -0.014, -0.052]) * flex + V([0.07, -0.043, 0.041]) * q.pulse(
            0.752, 0.84, 0.947, 1.0
        )
        cant = 0.132 * nock + 0.194 * lift + 0.075 * flex - 0.211 * q.pulse(0.780, 0.84, 0.885, 0.988)
        pitch = -0.022 + 0.035 * lift + 0.195 * flex + -0.065 * q.pulse(0.768, 0.819, 0.858, 0.962)
        yaw = -1.144 * nock - 0.29 * q.pulse(0.786, 0.872, 0.945, 1.0)
    if q.death:
        release = smooth(0.032, 0.715, q.t)
        grip = mix(GRIP, V([0.617, -0.066, 0.102]), release)
        pitch = mix(-0.021, 1.551, release)
        yaw = -0.18 * release
        cant = -0.178 + 0.178 * release
    frame = ry(cant) @ rx(pitch) @ rz(yaw)
    return Bone(GRIP, grip, frame), nock, lift, draw


def string_pose(q, b, nock, lift, draw):
    limb = q.g == "prop_l"
    line = q.g == "string"
    # Bend horn tips towards the bowyer. Keep both endpoints welded and
    # shorten vertical span with the horizontal component of string length.
    idx = limb | line
    p = q.p[idx]
    delta = p[:, 2] - NOCK[2]
    t = abs(delta) / np.where(delta > 0.0, 0.8428, 0.91013)
    u = np.minimum(t, 1.0)
    displacement = np.where(line[idx], 0.387 - 0.282 * u, 0.105 * u**2.15)
    sag = np.where(line[idx], u, u**2.4) * 0.055 * draw**2
    x = V([-0.91, 0.414, 0.0])
    q.u[idx] = b(p + draw * displacement[:, None] * x - np.sign(delta)[:, None] * sag[:, None] * Z)
    q.v[idx] = q.n[idx] @ b.r.T
    latch = b(NOCK + 0.387 * draw * x)
    arrow = q.g == "arrow"
    # The campaign projectile takes over at release. Withdraw the source
    # within the shaft's own envelope: never sweep a loose arrow through the body.
    visible = q.pulse(0.182, 0.245, 0.556, 0.60) if q.attack else 0.0
    axis = rz(0.22 * (1 - nock)) @ rx(0.344 * (1 - lift) - 0.042 * lift)
    q.u[arrow] = latch + visible * (q.p[arrow] @ axis.T)
    q.v[arrow] = q.n[arrow] @ axis.T
    return latch


def loose(q, latch, rotation):
    """At 30 Hz the arrow travels with the string for two whole frames.
    Handoff to the campaign projectile must not pull the tip back to the face.
    At frame 30 close only the cross section. Fold the invisible line on 31.
    """
    arrow = q.g == "arrow"
    shape = q.p[arrow].copy()
    if q.t >= 0.60 and len(shape):
        # Two coincident rings stay degenerate even after 16-bit encoding.
        shape[:, [0, 2]] = 0.0
        shape[:, 1] = np.where(shape[:, 1] < -0.35, shape[:, 1].min(), 0.0)
    span = q.pulse(0.182, 0.245, 0.60, 0.62)
    q.u[arrow] = latch + span * (shape @ rotation.T)
    q.v[arrow] = q.n[arrow] @ rotation.T


def release_hand(latch, t):
    # After the fingers open the hand moves off the jaw independently of
    # the accelerating string. Never interpolate from a flying nocking point.
    if t <= 0.54:
        return latch
    seat = V([-0.141, -0.119, 1.434])
    return mix(seat, V([-0.171, -0.061, 1.448]), smooth(0.54, 0.616, t))


def bow_arms(q, s, limb):
    b, nock, lift, draw = bow(q)
    if s > 0:
        rot = rz(-0.34 * nock) @ ry(0.054 + lift * 0.167) @ rx(-0.15 * lift)
        if q.move:
            rot = q.chest.r @ ry(-0.16) @ rx(-0.26)
        grip = b(GRIP)
        if q.death:
            rot = b.r
        return Bone(GRIP, grip, rot), 0.0
    free = rest_hand(q, s, limb)
    latch = string_pose(q, b, nock, lift, draw)
    if not q.attack:
        return free, 0.0
    # The drawing fingers stay at the cheek during release, then follow
    # the draw elbow back rather than snapping forward with the string.
    anchor = q.pulse(0.001, 0.254, 0.655, 0.997)
    follow = q.pulse(0.474, 0.542, 0.658, 0.79)
    hand = mix(free(DRAW), latch, anchor)
    hand = mix(hand, V([-0.162, -0.106, 1.385]), follow)
    hand += V([-0.177, -0.135, -0.055]) * sin(tau * 0.5 * anchor)
    rot = rz(0.22 * anchor) @ ry(-0.165 * lift) @ rx(-1.476 * anchor)
    # Derived rigs (royal_motion) supply their own fitted shelf and release
    # via a temporary bow_arms override. Never load the string twice.
    if bow_arms is _field_archer:
        # The shaft points down local -Y. Fit it above the index knuckle,
        # on the left of the stave, rather than world-aligning it through the grip.
        right = unit(V([0.414, 0.91, 0.0]))
        rest = b(GRIP + Z * 0.061 - right * 0.022)
        shift = (b.r @ (Z * 0.054 - right * 0.021)) * q.pulse(0.095, 0.217, 0.633, 0.838)
        latch = latch + shift
        line = q.g == "string"
        dz = q.p[line, 2] - NOCK[2]
        w = np.clip(1 - abs(dz) / np.where(dz > 0, 0.8428, 0.91013), 0, 1)
        q.u[line] += shift * w[:, None]
        axis = align(-Y, unit(rest - latch))
        loose(q, latch, axis)
        pin = smooth(0.182, 0.248, q.t) * smooth(0.714, 0.639, q.t)
        target = release_hand(latch, q.t)
        hand = mix(hand, target + V([-0.003, -0.007, 0.001]), pin)
        anchor *= 1 - 0.76 * q.pulse(0.54, 0.606, 0.713, 0.847)
    return Bone(DRAW, hand, rot), anchor


_field_archer = bow_arms


def spear_arms(q, s, limb):
    staff = spear(q)
    if s < 0:
        q.apply(q.g == "prop_r", staff)
        idx = q.g == "flag"
        p = q.p[idx]
        u = smooth(-0.342, -0.072, p[:, 0])
        wave = 0.033 * sin(q.c - 0.22) if q.move else 0.019 * sin(2 * q.c)
        w = np.sin(35 * p[:, 0] + q.c * (2 if q.move else 4) + 5 * p[:, 2])
        flutter = (wave + 0.020 * w + 0.041 * q.hit) * u
        q.u[idx] = staff(p + flutter[:, None] * Y)
        q.v[idx] = q.n[idx] @ staff.r.T
        return staff, 0.0
    hand = rest_hand(q, s, limb)
    if not q.attack:
        return hand, 0.0
    attach = q.pulse(0.019, 0.279, 0.794, 0.975)
    # Slide the palm back along the pole as the rear hand punches forward.
    point = staff(STAFF + Z * (0.476 - 0.117 * q.hit))
    grip = mix(hand(FREE), point, attach)
    grip += V([0.016, -0.126, 0.097]) * sin(attach * tau * 0.5)
    return Bone(FREE, grip, rz(0.236 * attach) @ ry(1.94 * attach)), attach


def arm(q, s, side, limb):
    shoulder, elbow, wrist = limb
    hand, close = (spear_arms if q.man else bow_arms)(q, s, limb)
    a = q.chest(shoulder)
    w = hand(wrist)
    if q.death:
        # Equipment leaves the hand after the first knee buckle.
        drop = smooth(0.024, 0.52, q.t)
        free = rest_hand(q, s, limb)
        hand = Bone(wrist, mix(w, free(wrist), drop), q.chest.r @ ry(-s * 0.28 * drop))
        w = hand(wrist)
    pole = V([s * 0.084, 0.70, -0.78])
    if q.man:
        if s > 0:
            pole = mix(pole, V([0.8, -0.76, -0.072]), close)
        else:
            pole = mix(pole, V([-0.56, 0.75, -0.267]), q.ready)
    elif s < 0:
        pole = mix(pole, V([-0.79, 0.34, -0.69]), close)
        pole = mix(pole, V([-0.62, 0.86, 0.29]), q.pulse(0.265, 0.482, 0.67, 0.853) if q.attack else 0.0)
    if q.death:
        pole = rx(-1.331 * q.fall) @ pole
    if q.move and ((s > 0) == q.man):
        # Free arm is a pendulum: no elbow pole ambiguity at toe-off.
        upper, fore = rest_hand(q, s, limb, full=True)
    else:
        upper, fore = chain(limb, a, w, pole, q.chest.r)
    q.apply(q.g == "upperarm" + side, upper)
    q.apply(q.g == "lowerarm" + side, fore)
    # Pauldrons articulate around the shoulder instead of following elbow roll.
    idx = q.g == "pauldron" + side
    if idx.any():
        # Polar projection removes linear blend shrinkage on rigid armour.
        left, _, right = np.linalg.svd(mix(q.chest.r, upper.r, 0.18))
        shell = Bone(shoulder, a + V([s * 0.002, 0.0, -0.003]), left @ right)
        q.apply(idx, shell)
    idx = q.g == "mantle"
    if idx.any():
        p = q.p[idx]
        idx = np.flatnonzero(idx)
        w = smooth(0.115, 0.286, s * p[:, 0]) * smooth(1.404, 1.19, p[:, 2])
        add = (upper(p) - q.chest(p)) * (0.68 * w[:, None])
        q.u[idx] += add
    # The skinned wrist extends 36 mm back into its rigid cuff.
    idx = np.isin(
        q.g,
        [stem + side for stem in ("hand", "palm")]
        + [
            f"{digit}_0{i}" + side
            for digit in ["thumb", "index", "middle", "ring", "pinky"]
            for i in range(1, 4)
        ],
    )
    p = q.p[idx]
    distal = (p - wrist) @ ((wrist - elbow) / np.linalg.norm(wrist - elbow))
    q.apply(idx, fore, hand, smooth(-0.031, 0.026, distal))
    if close:
        # Curve the unarmed fingers around the shaft/string.
        palm = FREE if q.man else DRAW
        flex = smooth(0.018, -0.06, p[:, 2] - palm[2])
        # Fold the finger tips onto the opposite wall instead of closing
        # the whole hand into a single point.
        x = p - palm
        theta = close * flex * 2.04
        u = (np.cos(theta) - 1.0) * x[:, 0] + s * np.sin(theta) * x[:, 2]
        v = -s * np.sin(theta) * x[:, 0] + (np.cos(theta) - 1.0) * x[:, 2]
        q.u[idx] += (u[:, None] * X + v[:, None] * Z) @ hand.r.T
