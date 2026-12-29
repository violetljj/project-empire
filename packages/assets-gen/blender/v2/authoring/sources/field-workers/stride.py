"""Indigo: cloth-aware procedural motion in Blender world space (+Z up, -Y travel).

Angles are local anatomical hinge rotations in radians. The forearm and hatchet
are a single rigid chain beyond the wrist; the petticoat has a roomy moving bell,
not a second pair of skin-tight trouser legs. Sample closed cycles including both
endpoints; the fall is a one-shot.
"""

from math import pi, sin, cos, tau
import numpy as np


def smooth(a, b, t):
    u = (t - a) / (b - a)
    u = np.clip(u, 0.0, 1.0) if isinstance(u, np.ndarray) else min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def stroke(t, a, b, c):
    return smooth(a, b, t) - smooth(b, c, t)


class Fit:
    def __init__(self, p, groups):
        self.p = p
        self.groups = groups
        x, y, z = p.T
        u = np.abs(x)
        g = np.asarray(groups)
        names, id = np.unique(g, return_inverse=True)
        id = id.ravel()

        def matches(*part):
            return np.array([str(k).startswith(part) for k in names])[id]

        sleeves = matches(
            "04   /",
            "Rolled edge.078",
            "Rolled edge.079",
            "Rolled edge.080",
            "Rolled edge.081",
            "Rolled edge.082",
            "Rolled edge.083",
            "Rolled edge.084",
            "Rolled edge.085",
            "Rolled edge.086",
            "Rolled edge.087",
            "Running stitch.03",
            "Running stitch.040",
            "Running stitch.041",
        )
        arm = sleeves | matches("Nail", "Hand", "Hatchet")
        shoe = matches("Shoes |")
        self.braid = matches("Three-way", "Chestnut", "Ribbon", "Loose ends")
        self.apron = matches("07   /   Apron")
        self.stocking = matches("Shoes | stockings")
        self.hood = matches("Kerchief", "Selvedge")
        self.cloth = (z < 1.075) & ~(arm | shoe | matches("Pouch", "Girdle"))
        self.hips = smooth(0.11, 0.84, z)
        self.hips[arm] = 1
        self.hips[shoe] = 0
        self.chest = smooth(0.85, 1.23, z)
        self.chest[arm] = 1
        self.head = smooth(1.393, 1.472, z)
        self.head[self.hood] = 1
        self.chains = []
        for side in (-1, 1):
            ai = np.flatnonzero(arm & (x * side > 0))
            si = np.flatnonzero(shoe & (x * side > 0))
            # Anchor the inside of the gathered sleeve to the yoke, allowing
            # cloth on the outside to travel around the shoulder capsule.
            shoulder = np.maximum(smooth(1.393, 1.24, z[ai]), smooth(0.107, 0.183, u[ai]))
            elbow = smooth(1.187, 1.065, z[ai])
            wrist = smooth(0.97, 0.884, z[ai])
            wrist[~sleeves[ai] & (z[ai] < 0.918)] = 1
            self.chains.append((side, ai, si, shoulder, elbow, wrist))
        self.all = slice(None)
        self.cheeks = smooth(1.338, 1.28, z)
        self.under = smooth(1.05, 0.18, z) * self.cloth
        self.left = smooth(-0.138, 0.138, x)
        self.tool = matches("Hatchet")
        self.waist = np.where(arm | shoe, 0, smooth(0.21, 0.74, z) * smooth(1.28, 0.92, z))


_last = None


DURATIONS = {"idle": 5.0, "walk": 2.0 / 3.0, "run": 0.6}


def foot(phase, run):
    # Units in the source are metres. At map speed a brisk trot must
    # cover 2.17 m in a full gait cycle. The toe roll trims ankle reach.
    stance = 0.326 if run else 0.375
    cycle = (2.18 if run else 1.70) * DURATIONS["run" if run else "walk"] / 0.522
    start = -0.384 if run else -0.369
    toe = 0.72 if run else 0.571
    if phase <= stance:
        q = phase / stance
        pitch = toe * smooth(0.48, 1, q) - 0.126 * smooth(0.198, 0, q)
        return start + phase * cycle, 0.0, pitch
    q = (phase - stance) / (1 - stance)
    # Swing: first tuck the heel, then drive the knee; straighten and
    # retract before contact. Endpoint velocity exactly matches the floor.
    y = start + cycle * (stance * (1 - smooth(0, 1, q)) + (1 - stance) * q * (1 - q) * (1 - 2 * q))
    pitch = toe + (0.51 if run else 0.41) * stroke(q, 0, 0.246, 0.67)
    pitch -= (toe + 0.126) * smooth(0.292, 0.867, q)
    lift = (0.162 if run else 0.106) * sin(pi * q) ** 1.38 * (1 + 0.374 * sin(tau * q))
    return y, lift, pitch


def solve_knee(hip, ankle):
    # Equal-length femur and tibia with the knee pointing down and
    # forward. Only the distal shin is visible; the knee drives cloth.
    y, z = hip
    a, b = ankle
    d = max(1.0e-6, ((y - a) ** 2 + (z - b) ** 2) ** 0.5)
    h = max(0.0, 0.42**2 - 0.25 * d * d) ** 0.5
    return (0.5 * (y + a) - h * (z - b) / d, 0.5 * (b + z) + h * (y - a) / d)


def sample(t, keys):
    # Slope-limited cubic through force, follow-through and recovery poses.
    # Explicit near-contact keys keep the cutting arc fast without overshoot.
    table = np.asarray(keys)
    ts = table[:, 0]
    values = table[:, 1:]
    i = max(0, min(len(ts) - 2, np.searchsorted(ts, t) - 1))
    d = np.diff(values, axis=0) / np.diff(ts)[:, None]
    v = np.zeros_like(values)
    left, right = d[:-1], d[1:]
    same = left * right > 0
    v[1:-1][same] = (2 * left * right)[same] / (left + right)[same]
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    return (
        values[i]
        + (values[i + 1] - values[i]) * u * u * (3 - 2 * u)
        + (ts[i + 1] - ts[i]) * u * (1 - u) * ((1 - u) * v[i] - u * v[i + 1])
    )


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
    walk = clip in ("walk", "run")
    run = clip == "run"
    death = clip == "death"
    x, y, z = p.T
    # Unequal pauses: settle over the left hip, hear something, look,
    # then soften back. The look is initiated by eyes (baked separately).
    breath = 0.84 * sin(phase - 0.47) + 0.16 * sin(2 * phase - 0.41)
    shift = stroke(t, 0.15, 0.41, 0.91)
    look = stroke(t, 0.306, 0.379, 0.604) + 0.37 * stroke(t, 0.56, 0.624, 0.725)
    sway = 0.035 - 0.061 * shift
    sink = -0.009 - 0.009 * stroke(t, 0.17, 0.31, 0.44) - 0.006 * stroke(t, 0.55, 0.71, 0.96)
    advance = 0.003 + 0.009 * shift
    lean = 0.021 - 0.013 * breath - 0.018 * shift
    yaw = -0.047 + 0.066 * stroke(t, 0.26, 0.46, 0.74)
    bank = -0.041 + 0.074 * stroke(t, 0.194, 0.44, 0.96)
    gaze = 0.051 + 0.203 * look - 0.077 * stroke(t, 0.706, 0.772, 0.958)
    nod = 0.037 - 0.038 * stroke(t, 0.32, 0.409, 0.619) + 0.071 * stroke(t, 0.677, 0.79, 0.92)
    pelvis = 0.041 - 0.096 * shift
    roll = -0.018 + 0.026 * stroke(t, 0.333, 0.498, 0.697)
    hit = 0.0
    feet = [(0.0, 0.0, 0.0)] * 2
    if walk:
        feet = [foot(t % 1, run), foot((t + 0.5) % 1, run)]
        knees = []
        ankles = []
        # Low around loaded midstance; apex just before opposite contact.
        strike = 2 * phase - (2.02 if run else 2.22)
        sway = -(0.019 if run else 0.024) * sin(phase + 0.074)
        sink = (-0.071 if run else -0.063) - (0.039 if run else 0.029) * cos(strike)
        advance = 0.007 * sin(strike - 0.12)
        lean = (0.204 if run else 0.138) + 0.019 * cos(strike - 0.64)
        yaw = -(0.215 if run else 0.159) * cos(phase + 0.371)
        pelvis = (0.158 if run else 0.126) * cos(phase + 0.922)
        bank = 0.042 * sin(phase + 0.29)
        gaze = -0.90 * yaw + 0.017 * cos(phase - 0.64)
        roll = -0.67 * bank
        nod = -0.82 * lean + 0.012 * sin(strike - 0.94)
    elif death:
        buckle = stroke(t, 0.015, 0.29, 0.72)
        sink = -0.21 * buckle
        sway = 0.078 * buckle
        advance = 0.135 * buckle
        lean = 0.36 * buckle + 0.055 * smooth(0.56, 0.80, t)
        yaw = 0.16 * buckle
        bank = 0.11 * buckle
        gaze = -yaw - 0.37 * smooth(0.3, 0.7, t)
        nod = -0.24 * stroke(t, 0, 0.13, 0.33) + 0.22 * stroke(t, 0.28, 0.55, 0.72)

    # A slightly longer ash handle for the standing blow. Keep the grip
    # untouched and move wedge and head together along the grain.
    haft = rig.tool
    ds = smooth(0.756, 0.669, p[haft, 2])
    out[haft] += ds[:, None] * np.array([-0.022, -0.068, -0.111], dtype=p.dtype)
    for j, (side, arm, shoe, shoulder, elbow, wrist) in enumerate(rig.chains):
        tool = side < 0
        flex = (0.097 if tool else -0.049) + 0.013 * breath + side * 0.069 * shift
        bend = (-0.196 if tool else -0.127) + 0.017 * cos(phase - 0.9 * side)
        lift = (0.055 if tool else 0.014) + 0.01 * breath + 0.021 * shift
        turn = -0.102 if not tool else 0.041
        hand = 0.035 * sin(phase - 0.63) + 0.041 * shift
        if walk:
            # The loaded hand swings in a narrower, delayed arc. Keep the
            # blade low and take up much more flexion on the empty arm.
            swing = side * cos(phase + (0.045 if tool else 0.275))
            follow = side * cos(phase - (0.52 if tool else 0.201))
            flex = (0.249 if tool else 0.211) - (0.595 if run else 0.468) * swing * (0.644 if tool else 1.0)
            bend = -(0.54 if tool else 0.796) - (0.103 if tool else 0.191) * follow - (0.205 if run else 0.0)
            lift = (0.098 if tool else 0.070) + 0.032 * sin(phase + 0.44) * side
            turn = -0.078 * side - 0.076 * max(swing, 0) * side
            hand = (0.201 if tool else -0.037) + 0.099 * side * cos(phase - 0.891)
            out[arm, 2] += shoulder * (0.013 * follow - 0.012 * tool)
        elif clip == "idle":
            # The arms hang off the ribcage; a resting worker isn't bracing
            # an invisible shaft. Carry the elbow, then roll the palm in.
            lift = 0.094 + 0.019 * side + 0.013 * breath - 0.009 * shift * side
            flex = 0.059 + 0.054 * side + 0.034 * shift
            bend = -0.236 - 0.028 * side + 0.028 * breath
            if tool:
                rotate(arm, 2, (-0.235, 0.011, 0.893), -0.38 * wrist)
            out[arm, 2] += shoulder * (0.007 * breath + 0.004 * tool + 0.012 * shift * side)
        elif death:
            lift = (0.73 if tool else 1.09) * smooth(0.16, 0.56, t)
            flex = -0.23 * stroke(t, 0.075, 0.38, 0.79) + 0.018
            bend = -0.34 * stroke(t, 0.06, 0.41, 0.7) - 0.10
        # x-rotation negative raises a downward arm toward -Y.
        rotate(arm, 0, (side * 0.237, 0.011, 0.893), hand * wrist)
        rotate(arm, 0, (side * 0.185, 0.023, 1.122), bend * elbow)
        joint = (side * 0.149, 0.017, 1.359)
        rotate(arm, 1, joint, -side * lift * shoulder)
        rotate(arm, 0, joint, flex * shoulder)
        rotate(arm, 2, joint, turn * shoulder)
        if not len(shoe):
            continue
        if walk:
            yy, up, pitch = feet[j]
            pin = -0.143 if pitch > 0 else 0.082
            rotate(shoe, 0, (0, pin, 0), pitch)
            out[shoe, 1] += yy
            out[shoe, 0] -= side * (0.032 - 0.014 * up / 0.14)
            dz = up - out[shoe, 2].min()
            out[shoe, 2] += dz
            ay = yy + pin + (0.037 - pin) * cos(pitch) - 0.078 * sin(pitch)
            az = dz + (0.037 - pin) * sin(pitch) + 0.078 * cos(pitch)
            ky, kz = solve_knee((advance + side * 0.093 * sin(pelvis), 0.891 + sink), (ay, az))
            knees.append(ky)
            ankles.append(ay)
            shin = shoe[rig.stocking[shoe]]
            # Roll foot and shin independently. Continue stockings behind
            # the hem, blending to the shoe through the rolled collar.
            mix = smooth(0.069, 0.119, z[shin])
            L = np.maximum(z[shin] - 0.078, 0) * 1.82
            l = (ky - ay) / 0.42
            h = (kz - az) / 0.42
            targetY = ay + L * l + (y[shin] - 0.037) * h
            targetZ = az + L * h - (y[shin] - 0.037) * l
            targetY += 0.49 * mix * (ky * 0.65 - targetY) * smooth(0.115, 0.27, targetZ)
            out[shin, 1] += (targetY - out[shin, 1]) * mix
            out[shin, 2] += (targetZ - out[shin, 2]) * mix
            out[shin, 0] += mix * L * (side * 0.071 + sway * 1.4)
        elif clip == "idle":
            out[shoe, 1] -= side * 0.064
            out[shoe, 0] += side * 0.012
            out[shoe, 1] += side * 0.039 * smooth(0.081, 0.215, z[shoe])
    S = rig.all
    rotate(S, 2, (0.0, 0.0, 0.913), pelvis * rig.waist)
    if walk or clip == "idle":
        rotate(S, 1, (0.0, -0.01, 1.454), roll * rig.head)
        if not walk:
            out[:, 2] += 0.006 * breath * rig.chest
    rotate(S, 2, (0.0, -0.01, 1.454), gaze * rig.head)
    rotate(S, 0, (0.0, -0.01, 1.454), nod * rig.head)
    rotate(S, 2, (0.0, 0.0, 1.014), yaw * rig.chest)
    rotate(S, 1, (0.0, 0.0, 1.014), bank * rig.chest)
    rotate(S, 0, (0.0, 0.0, 0.98), lean * rig.chest)
    out[:, 0] += rig.hips * sway
    out[:, 1] += rig.hips * advance
    out[:, 2] += rig.hips * sink
    if walk:
        # Cloth spans both knees. Feed the front through the higher knee,
        # fan out over a lifted heel and trail the folds on a longer phase.
        shell = rig.under
        lf = rig.left
        kmin = min(knees)
        kmax = max(knees)
        amin = min(ankles)
        amax = max(ankles)
        ky = knees[0] * (1 - lf) + knees[1] * lf
        ay = ankles[0] * (1 - lf) + ankles[1] * lf
        low = smooth(0.60, 0.15, z)
        front = smooth(0.112, -0.114, y)
        pull = 0.58 * amin + 0.24 * ay
        push = 0.61 * amax + 0.21 * ay
        # Retain the heavy sweep while the feet pass each other.
        pull = 0.5 * (pull - 0.14 - np.sqrt((pull + 0.14) ** 2 + 0.008))
        push = 0.5 * (push + 0.126 + np.sqrt((push - 0.126) ** 2 + 0.006))
        knee = 0.63 * kmin + 0.28 * ky
        elev = 0.062 if run else 0.044
        wind = np.sin(phase + z * 2.65 - 0.78)
        wave = np.cos(2 * phase + z * 3.64 - 0.628)
        offset = (1 - low) * (front * (knee + 0.061) + (1 - front) * (0.40 * kmax + 0.105))
        offset += low * (front * (pull + 0.023) + (1 - front) * (push - 0.036))
        out[:, 1] -= 0.020 * shell * rig.apron
        out[:, 1] += shell * (offset + 0.014 * wave + 0.012)
        out[:, 0] += shell * (0.029 * wind + 0.013 * wave * np.tanh(x * 9))
        out[:, 2] += shell * (0.029 + low * (0.034 + elev * 0.61 * wave + 0.028 * wind * np.tanh(x * 10)))
        rotate(S, 2, (0.0, 0.0, 0.0), -0.064 * shell * sin(phase - 0.4))
    elif clip == "idle":
        out[:, 0] += 0.009 * rig.under * sin(phase - 0.75)
        out[:, 1] += rig.under * (0.008 * sin(phase + 0.98) + 0.028 * (0.5 - rig.left))
    if not death:
        loose = rig.braid * smooth(1.469, 1.308, z)
        if walk:
            out[:, 0] += loose * 0.022 * cos(phase - 0.495)
            out[:, 1] -= loose * (0.013 + 0.009 * sin(strike - 0.8))
        elif clip == "idle":
            out[:, 0] += loose * (0.008 * look + 0.006 * shift)
            out[:, 1] -= loose * 0.004 * breath
        out[:, 0] += loose * (0.012 * sin(phase - 0.87) if walk else 0.006 * sin(phase + 0.34))
        out[:, 1] -= loose * (0.033 * hit + 0.006 * (1 + sin(phase - 0.34)))
    else:
        land = smooth(0.206, 0.683, t)
        rebound = stroke(t, 0.678, 0.744, 0.87)
        rotate(S, 0, (0.0, 0.0, 0.065), -1.555 * land + 0.075 * rebound)
        out[:, 1] -= 0.575 * land
        # Spread the rear hem on the ground while the head and arms settle.
        out[:, 2] += smooth(0.19, 0.646, t) * (0.094 + 0.077 * rig.under) + 0.024 * rebound
        out[:, 2] -= max(0.0, out[:, 2].min())
        out[:, 2] = np.maximum(out[:, 2], 0.002 * smooth(0.185, 0.69, t))
    return out, norm
