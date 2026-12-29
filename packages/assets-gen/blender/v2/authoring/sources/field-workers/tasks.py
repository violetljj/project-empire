"""Tool-agnostic shoulder and foot chains, shared for both villagers.

Impact at 24 and 64 (wood), 15 and 39 (hammer), 25 and 63 (pick), 16 (strike).
The two gathering sweeps alternate hands and leave the feet planted.
"""

from math import sin, cos, tau
import numpy as np
from hinges import Fit, sample, smooth, stroke


_last = None


def pose(p, n, groups, clip, t):
    """Return independent position and unit normal arrays; inputs are read-only."""
    global _last
    if _last is None or _last.p is not p or _last.groups is not groups:
        _last = Fit(p, groups)
    rig = _last
    out = p.copy()
    norm = n.copy()

    def rotate(i, axis, pivot, angle):
        if np.isscalar(angle):
            if abs(angle) < 1e-7:
                return
            c, s = cos(angle), sin(angle)
        else:
            c, s = np.cos(angle), np.sin(angle)
        a, b = (axis + 1) % 3, (axis + 2) % 3
        xa, xb = pivot[a], pivot[b]
        u = out[i, a] - xa
        v = out[i, b] - xb
        out[i, a] = xa + u * c - v * s
        out[i, b] = xb + u * s + v * c
        u = norm[i, a].copy()
        v = norm[i, b].copy()
        norm[i, a] = u * c - v * s
        norm[i, b] = u * s + v * c

    t = float(t)
    phase = tau * t
    mine = clip == "mine"
    forage = clip == "forage"
    x, y, z = p.T
    hammer = clip == "build"
    attack = clip == "attack"
    if attack:
        frames = 34
        at = 16
        split = 34
    elif mine:
        frames = 78
        at = 25
        split = 42
    elif hammer:
        frames = 54
        at = 15
        split = 27
    else:
        frames = 84
        at = 24
        split = 46
    frame = t * frames
    second = frame >= split and not attack
    if second:
        at = 39 if hammer else 63 if mine else 64
    start, end = (split, frames) if second else (0, split)
    # Retiming only the breathing space; keep impact and release intervals tight.
    beat = (frame - at) / (at - start if frame <= at else end - at)
    # The last 10 percent of the cleave traverses most of the arc.
    # Spend some of the overhead pause on that section so the silhouette
    # survives 30 Hz baking. The actual contact keys stay on their beats.
    if not forage and beat < 0.0:
        shape = 1.0 if hammer else 0.77 if mine else 0.61 if attack else 0.38
        (swing_time,) = sample(
            beat,
            [
                (-1.0, -1.0),
                (-0.72, -0.726),
                (-0.63, -0.556),
                (-0.54, -0.326),
                (-0.432, -0.227),
                (-0.272, -0.132),
                (-0.142, -0.056),
                (-0.068, -0.025),
                (0.0, 0.0),
                (0.06, 0.026),
            ],
        )
        beat += shape * (swing_time - beat)
    elif not forage and beat > 0.0:
        (recovery,) = sample(
            beat,
            [
                (0.0, 0.0),
                (0.086, 0.118),
                (0.176, 0.211),
                (0.327, 0.295),
                (0.46, 0.411),
                (0.701, 0.614),
                (0.858, 0.78),
                (1.0, 1.0),
            ],
        )
        beat += (0.97 if hammer or mine else 0.52) * (recovery - beat)
    # Two segments: one low, heavy blow and a shorter, more upright cleave.
    # Wind up in the upper arm before firing the elbow, then the wrist.
    a, b, c, abduct, plane = sample(
        beat,
        [
            (-1.00, 0.64, 0.602, 0.09, 0.114, 0.076),
            (-0.774, 0.81, 1.01, 0.24, 0.182, 0.071),
            (-0.550, 1.28, 1.44, 0.47, 0.357, 0.154),
            (-0.369, 1.59, 1.45, 0.51, 0.446, 0.222),
            (-0.288, 1.68, 1.36, 0.51, 0.449, 0.171),
            (-0.192, 1.77, 1.13, 0.408, 0.346, 0.132),
            (-0.103, 1.83, 0.824, 0.235, 0.213, 0.142),
            (-0.044, 1.79, 0.476, -0.081, 0.143, 0.163),
            (0.0, 1.689, 0.238, -0.27, 0.132, 0.179),
            (0.047, 1.671, 0.245, -0.305, 0.135, 0.169),
            (0.125, 1.661, 0.313, -0.273, 0.139, 0.17),
            (0.208, 1.638, 0.352, -0.26, 0.154, 0.175),
            (0.289, 1.495, 0.612, -0.055, 0.157, 0.167),
            (0.468, 1.084, 0.845, 0.095, 0.145, 0.123),
            (0.754, 0.659, 0.681, 0.023, 0.13, 0.075),
            (1.0, 0.64, 0.602, 0.09, 0.114, 0.076),
        ],
    )
    # Throw the pelvis before the rib cage and bring the body a fraction
    # farther against the planted tool. Unweight the rear heel, not the toe.
    coil, drive, press, recoil = sample(
        beat,
        [
            (-1.0, 0.0, 0.0, 0.0, 0.0),
            (-0.786, 0.38, 0, 0.105, 0.0),
            (-0.53, 0.975, 0.0, 0, 0.0),
            (-0.425, 1.0, 0.0, 0.0, 0.0),
            (-0.335, 0.88, 0.05, 0.0, 0.0),
            (-0.247, 0.57, 0.28, 0.0, 0.0),
            (-0.136, 0.203, 0.723, 0.03, 0.0),
            (-0.044, 0.02, 0.949, 0.42, 0.0),
            (0.0, 0.0, 1.0, 0.703, 0.0),
            (0.061, 0.0, 1.021, 1.0, 0.63),
            (0.118, 0.0, 0.991, 0.976, 1.0),
            (0.197, 0.0, 0.97, 0.941, 0.23),
            (0.25, 0.0, 0.921, 0.871, 0.0),
            (0.376, 0.0, 0.617, 0.473, 0.4),
            (0.66, 0.0, 0.198, 0.056, 0.0),
            (1.0, 0.0, 0.0, 0.0, 0.0),
        ],
    )
    load = coil
    hit = drive
    release = recoil
    pulse = stroke(beat, -1.0, -0.335, 0.0)
    accent = stroke(beat, -0.33, 0.012, 0.511)
    wind = stroke(beat, -0.39, -0.282, -0.161)
    swing = stroke(beat, -0.25, -0.125, 0.025)
    hips = stroke(beat, -0.415, -0.05, 0.69)
    lag = stroke(beat, -0.218, 0.112, 0.631)
    if second:
        a -= 0.294 * pulse - 0.053 * accent
        b -= 0.139 * pulse
        c -= 0.073 * pulse
        abduct += 0.139 * pulse
        plane -= 0.06 * pulse
        load *= 0.74
        press *= 0.7
    if hammer:
        a -= 0.537 * pulse + 0.363 * accent
        b -= 0.477 * pulse
        c -= 0.088 * pulse
        abduct -= 0.156 * pulse
        load *= 0.59
        press *= 1.25
    if mine:
        # Carry higher overhead; straighten the arm late, then draw the point
        # toward the boot before unloading the wrist and regaining height.
        rake = stroke(beat, 0.038, 0.29, 0.64)
        a += 0.09 * pulse - 0.438 * accent - 0.161 * rake
        b += 0.08 * pulse - 0.102 * accent + 0.223 * rake
        c -= 0.075 * accent + 0.08 * rake
        plane -= 0.089 * pulse + 0.027 * accent
        abduct -= 0.108 * pulse
        press += 0.29 * rake
    if attack:
        plane += 0.11 * swing
        abduct += 0.162 * pulse
    sink = -0.039 - 0.042 * hit - 0.071 * press + 0.014 * load + 0.014 * release
    advance = -0.069 - 0.128 * hit + 0.102 * load - 0.011 * press + 0.02 * release
    sway = -0.002 + 0.036 * load - 0.048 * hit + 0.008 * release
    lean = (
        0.137 + (0.422 if hammer else 0.516 if mine else 0.249) * hit - 0.204 * load + 0.052 * press - 0.018 * release
    )
    yaw = 0.006 - 0.415 * load + 0.307 * hit + 0.071 * swing
    bank = 0.022 + 0.029 * load - 0.11 * hit + 0.023 * release
    gaze = -yaw * 0.85 - 0.04 * swing
    nod = (0.38 if hammer else 0.445 if mine else 0.18) + 0.142 * load - 0.811 * lean + 0.043 * press - 0.032 * release
    pelvis = 0.025 - 0.087 * load + 0.099 * hips
    if forage:
        # Transfer weight diagonally before each reach; pause for a pluck,
        # then draw the bent elbow past a cupped supporting hand.
        right = stroke(t, 0.004, 0.207, 0.447)
        left = stroke(t, 0.438, 0.678, 0.921)
        pick_r = stroke(t, 0.175, 0.271, 0.408)
        pick_l = stroke(t, 0.639, 0.724, 0.89)
        tuck_r = stroke(t, 0.23, 0.399, 0.559)
        tuck_l = stroke(t, 0.691, 0.89, 0.999)
        stand = stroke(t, 0.805, 0.937, 1)
        reach = right + left
        pick = pick_l + pick_r
        tuck = tuck_r + tuck_l
        load = 0.0
        hit = 0.295 + 0.59 * reach + 0.084 * pick
        release = 0.095 * pick
        swing = 0.27 * right - 0.24 * left
        press = 0.26 * reach + 0.49 * pick
        lag = 0.25 + 0.5 * reach
        sink = -0.096 - 0.073 * reach - 0.022 * pick + 0.028 * stand
        advance = -0.073 - 0.078 * reach - 0.016 * pick + 0.024 * tuck
        sway = -0.012 - 0.061 * right + 0.064 * left + 0.017 * tuck_r - 0.011 * tuck_l
        lean = 0.324 + 0.428 * reach + 0.084 * pick - 0.132 * tuck - 0.03 * stand
        yaw = 0.036 + 0.412 * right - 0.382 * left + 0.132 * pick_r - 0.118 * pick_l
        bank = 0.014 + 0.126 * right - 0.134 * left
        gaze = -0.66 * yaw - 0.124 * pick_r + 0.114 * pick_l
        nod = 0.608 - 0.54 * lean - 0.046 * tuck
        pelvis = 0.017 + 0.121 * right - 0.089 * left
    for side, arm, shoe, shoulder, elbow, wrist in rig.chains:
        tool = side < 0
        if tool:
            flex, bend, hand, lift, turn = -a, -b, -c, abduct, plane
            out[arm, 2] += shoulder * (0.066 * load + 0.027 * hit + 0.036 * wind - 0.015 * press)
            out[arm, 1] -= shoulder * (0.026 * drive + 0.019 * swing)
        else:
            # Keep fingers lower than the load. On impact the elbow opens
            # behind the hip, the forearm follows with a small delay.
            flex = 0.077 - 0.286 * load + 0.32 * hit + 0.018 * press
            bend = -0.638 - 0.19 * load + 0.19 * lag - 0.13 * swing
            lift = 0.089 + 0.054 * load + 0.142 * hit + 0.089 * swing
            turn = -0.245 * load - 0.126 * hit
            hand = -0.088 * load + 0.107 * press
        if forage:
            reach, pinch, draw = (right, pick_r, tuck_r) if tool else (left, pick_l, tuck_l)
            cup = tuck_l if tool else tuck_r
            flex = -0.43 - 0.62 * reach - 0.125 * pinch + 0.104 * draw - 0.264 * cup
            bend = -0.93 + 0.734 * reach + 0.158 * pinch - 0.46 * draw - 0.268 * cup
            lift = 0.096 + 0.106 * reach + 0.065 * pinch + 0.148 * draw + 0.021 * cup
            turn = -side * (0.11 + 0.023 * reach + 0.128 * pinch + 0.195 * draw + 0.318 * cup)
            hand = 0.105 - 0.18 * pinch - 0.27 * draw + 0.122 * cup
            out[arm, 1] -= shoulder * (0.045 * reach + 0.017 * pinch)
            out[arm, 2] -= shoulder * (0.026 * reach + 0.021 * pinch - 0.028 * draw)
        # x-rotation negative raises a downward arm toward -Y.
        rotate(arm, 0, (side * 0.237, 0.011, 0.893), hand * wrist)
        rotate(arm, 0, (side * 0.185, 0.023, 1.122), bend * elbow)
        joint = (side * 0.149, 0.017, 1.359)
        rotate(arm, 1, joint, -side * lift * shoulder)
        rotate(arm, 0, joint, flex * shoulder)
        rotate(arm, 2, joint, turn * shoulder)
        if not len(shoe):
            continue
        if tool:
            rotate(shoe, 2, (-0.087, 0.0, 0.0), -0.025)
            out[shoe, 1] -= 0.241 if attack else 0.215
            out[shoe, 0] -= 0.036
        else:
            rotate(shoe, 0, (0.08, -0.149, 0), 0.237 * hit + 0.055 * release)
            rotate(shoe, 2, (0.08, -0.149, 0), 0.287)
            out[shoe, 1] += 0.121
            out[shoe, 0] += 0.089
        out[shoe, 2] -= out[shoe, 2].min()
        out[shoe, 1] -= (0.034 * hit + 0.039 * press) * smooth(0.077, 0.223, z[shoe])
    S = rig.all
    rotate(S, 2, (0.0, 0.0, 0.913), pelvis * rig.waist)
    rotate(S, 2, (0.0, -0.01, 1.454), gaze * rig.head)
    rotate(S, 0, (0.0, -0.01, 1.454), nod * rig.head)
    rotate(S, 2, (0.0, 0.0, 1.014), yaw * rig.chest)
    rotate(S, 1, (0.0, 0.0, 1.014), bank * rig.chest)
    rotate(S, 0, (0.0, 0.0, 0.98), lean * rig.chest)
    out[:, 0] += rig.hips * sway
    out[:, 1] += rig.hips * advance
    out[:, 2] += rig.hips * sink
    # The two shoes strain different folds. A short second wave after
    # impact and a longer settling wave travel all the way down to the hem.
    near = 1 - rig.left
    trim = rig.under
    wave = stroke(beat, -0.18, 0.174, 0.41) - 0.54 * stroke(beat, 0.181, 0.409, 0.716)
    if forage:
        wave = 0.37 * sin(2 * phase - 0.54)
    out[:, 1] += trim * (0.035 - 0.203 * near - 0.1 * lag + 0.024 * wave * np.sin(x * 8))
    out[:, 0] += trim * (0.031 + 0.057 * np.tanh(7 * x) + 0.033 * wave)
    out[:, 2] += trim * (0.018 + 0.042 * press + 0.014 * wave * np.sin(x * 8))
    rotate(S, 2, (0.0, 0.0, 0.0), trim * (-0.039 * lag + 0.025 * wave))
    loose = rig.braid * rig.cheeks
    out[:, 0] += loose * (0.031 * swing - 0.028 * wave)
    out[:, 1] -= loose * (0.034 * hit + 0.021 * wave + 0.011 * load + 0.011)
    out[:, 1] -= rig.purse * smooth(1.05, 0.862, z) * (0.004 + 0.011 * wave)
    return out, norm
