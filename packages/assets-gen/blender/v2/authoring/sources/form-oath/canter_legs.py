"""Three-link equine legs in the baked mounted rig.

Support is evaluated in metres travelled, not a sinusoid. The articulated
pastern pivots around the heel on landing, rolls through the toe on push-off.
The scapula and pelvis follow the hoof only after the leg runs out of reach.
"""

from math import cos, pi, sin, sqrt

from motion_math import Bone, V, align, mix, rx, smooth, unit
from numpy.linalg import norm


def chain(s, fore):
    # The asymmetric parade stance is the actual fitted section of the bay.
    if fore:
        points = [
            (0.165, -0.591, 1.203),
            (0.177, -0.453, 0.879),
            (0.174, -0.528, 0.480),
            (0.178, -0.513, 0.180),
        ]
        stagger = 0.103
    else:
        points = [
            (0.160, 0.701, 1.24),
            (0.183, 0.550, 0.912),
            (0.175, 0.765, 0.556),
            (0.174, 0.749, 0.180),
        ]
        stagger = 0.076
    return V(
        [
            [
                s * (x + 0.016 * max(0.0, 1 - z)),
                y - s * stagger * max(0.0, 1 - z / 1.08),
                z,
            ]
            for x, y, z in points
        ]
    )


def flex(a, end, radius, chord, pole):
    # Sagittal IK; the fixed pole preserves the difference between knee and hock.
    d = end - a
    reach = norm(d)
    u = d / reach
    cross = unit(V([0.0, -u[2], u[1]]))
    projection = (reach * reach + radius * radius - chord * chord) / (2 * reach)
    return (
        a
        + projection * u
        + pole * sqrt(max(0.0, radius * radius - projection * projection)) * cross
    )


def solve(rest, base, target, foot, fore, compression):
    a, b, c, d = rest
    upper, mid, lower = norm(b - a), norm(c - b), norm(d - c)
    bend = 1 if fore else -1
    # Flex the lower pair early in recovery. During support the forelegs are
    # nearly straight while the hocks always keep a reserve of compression.
    l0 = norm(b - d)
    desired = l0 - compression * (0.216 if fore else 0.150)
    length = norm(target - base)
    chord = max(desired, min((mid + lower) * 0.999, length - upper + 0.015))
    if length > upper + chord - 0.002:
        base = target + unit(base - target) * (upper + chord - 0.002)
    elbow = flex(base, target, upper, chord, bend)
    knee = flex(elbow, target, mid, lower, -bend)
    return (
        Bone(a, base, align(b - a, elbow - base)),
        Bone(b, elbow, align(c - b, knee - elbow)),
        Bone(c, knee, align(d - c, target - knee)),
        foot,
    )


def pattern(anim, s, fore):
    # True four-beat walk: RH, RF, LH, LF. Run: trailing hind, diagonal
    # pair, leading fore, short suspension. Keep run and charge in phase.
    if anim.walk:
        offset = (0.5 if s > 0 else 0) + (0.25 if fore else 0)
        stance = 0.468
    else:
        offset = (0.186 if s > 0 else 0) + (0.229 if fore else 0)
        stance = 0.282 if fore else 0.304
    phase = (anim.t - offset) % 1
    span = anim.travel * stance
    if phase <= stance:
        u = phase / stance
        return span * (u - 0.5), 0.0, 0.0, 0.0, 0.0
    t = (phase - stance) / (1 - stance)
    wave = sin(t * pi)
    # Hermite return, equal forward tangent at both ends of the swing.
    y = span * (0.5 - smooth(0, 1, t)) + anim.travel * (1 - stance) * t * (1 - t) * (
        1 - 2 * t
    )
    pitch = (0.78 if anim.walk else 1.12) * wave**2 * (0.57 + 1.24 * cos(t * pi))
    elevation = (0.119 if anim.walk else 0.229) * wave**2 * (1 + 0.28 * cos(t * pi))
    # Trigger the fold before the flexed knee has passed the shoulder.
    compression = wave**2 * (0.60 if anim.walk else 0.95) * (1 + 0.25 * cos(t * pi))
    return y, elevation, pitch, 0.021 * wave**2, compression


def leg(anim, s, fore):
    rest = chain(s, fore)
    a, _b, _c, d = rest
    base = anim.back(a)
    fwd = rise = pitch = out = fold = 0.0
    if anim.move:
        y, rise, pitch, out, fold = pattern(anim, s, fore)
        fwd = y + (-0.527 if fore else 0.744) - d[1]
        base[1] += fwd * (0.21 if fore else 0.074)
        base[2] += 0.022 * fold
    elif anim.attack:
        # A short lunge, with the off hind planted through the strike.
        if fore:
            step = anim.pulse(0.225, 0.447, 0.646, 0.938) if s > 0 else anim.wind
            fwd = (-0.212 if s > 0 else 0.076) * step
            rise = 0.095 * sin(pi * step)
            fold = rise * 4.7
            pitch = 0.22 * sin(step * pi)
        elif s > 0:
            fwd = 0.096 * anim.wind
            rise = 0.042 * sin(pi * anim.wind)
        out = 0.018 * anim.hit
    elif anim.recoil:
        if fore:
            step = (
                anim.pulse(0.032, 0.235, 0.31, 0.666)
                if s > 0
                else anim.pulse(0.081, 0.286, 0.353, 0.714)
            )
            fwd = 0.219 * step
            rise = 0.256 * step
            pitch = 0.85 * step
            fold = 0.915 * step
        else:
            fwd = 0.135 * anim.rear if s < 0 else 0.0
            rise = 0.047 * sin(pi * anim.rear) if s < 0 else 0.0
    elif anim.death:
        tuck = smooth(0.094, 0.375, anim.t)
        settle = smooth(0.327, 0.834, anim.t)
        fwd = (0.292 if fore else -0.134) * tuck + (-0.873 if fore else 0.611) * settle
        rise = (0.094 if fore else 0.036) * tuck + 0.155 * settle
        pitch = (0.93 if fore else 0.4) * tuck + (-1.44 if fore else 0.28) * settle
        out = 0.04 * tuck
        fold = tuck * (0.87 if fore else 0.38)
    r = rx(pitch)
    # Bottom perimeter of the hoof from destrier.foot(), including
    # stance-dependent coronet offset. During swing roll about the joint.
    pivot = V([0.0, (-0.185 if pitch >= 0 else 0.013), -0.18])
    lift = max(0.0, -(r @ pivot)[2] - 0.18)
    goal = d + V([s * out, fwd, rise + lift])
    foot = Bone(d, goal, r)
    return rest, solve(rest, base, goal, foot, fore, fold)


def skin(anim):
    x, y, z = anim.p.T
    animal = anim.ispart("torso", "fetlock", "hoof")
    for s in (1, -1):
        for fore in (True, False):
            rest, joints = leg(anim, s, fore)
            _a, b, c, d = rest
            region = (
                animal
                & (x * s >= 0 if s > 0 else x < 0)
                & ((y < 0) if fore else y >= 0)
                & (z < 1.282)
            )
            # Attenuate into the barrel rather than splitting along its midline.
            yi, zi = y[region], z[region]
            gate = smooth(0.128, 0.417, abs(yi)) * smooth(1.268, 0.811, zi)
            gate *= mix(
                smooth(0.012, 0.118, abs(x[region])), 1.0, smooth(0.998, 0.782, zi)
            )
            weights = []
            k = gate
            for j, w in ((b, 0.145), (c, 0.087), (d, 0.072)):
                lo = smooth(j[2] + w, j[2] - w, zi)
                weights.append(k * (1.0 - lo))
                k = k * lo
            weights.append(k)
            anim.blend(region, [anim.back, *joints], [1.0 - gate, *weights])
            anim.knees[s, fore] = joints[2](c) - anim.back(c)
