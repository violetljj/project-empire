"""Pike and guidon are independent. The attack never drags the standard through a forearm."""

from math import cos, sin

import numpy as np
from motion import Character
from motion import seconds as guard_seconds
from motion_arms import STAFF
from motion_math import Bone, V, mix, rx, rz, smooth, unit
from spear_cast import march, two_hands

seconds = {"HeraldPike": guard_seconds["Spear"]}
grip = {}
liner = None


def load(work):
    global liner
    import json

    parts = json.loads((work / "SpearSource.json").read_text("utf8"))
    i = next(i for i, item in enumerate(parts) if item[0].endswith("Undercoat"))
    liner = np.load(work / "Spear.npz")["obj"] == i
    with np.load(work / "Hand.npz") as data:
        grip.update(dict(data))


def pike(q):
    if q.brace:
        return (
            V(
                [
                    -0.274 + 0.006 * sin(q.c),
                    -0.127 + 0.01 * cos(q.c),
                    1.015 + 0.011 * sin(q.c),
                ]
            ),
            0.374 + 0.014 * sin(q.c),
            1.089 + 0.025 * cos(q.c),
            1,
            0.392,
            0.0,
        )
    ready = q.pulse(0.01, 0.301, 0.732, 0.991)
    # At frame 22 the point is level; the palm gives under the stop and recovers before lifting.
    recoil = q.pulse(0.559, 0.643, 0.654, 0.74)
    tilt = 0.085 + 1.14 * ready + 0.308 * q.hit - 0.074 * recoil
    yaw = 0.37 * ready - 0.201 * q.hit - 0.034 * recoil
    moment = mix(q.chest(STAFF), V([-0.291, -0.044, 1.059]), ready)
    moment += V([0.047, -0.371, 0.003]) * q.hit + V([-0.012, 0.031, 0.009]) * recoil
    moment[2] = max(moment[2], 1.154 * cos(tilt) + 0.017)
    reach = 0.435 - 0.144 * q.hit - 0.073 * q.pulse(0.56, 0.679, 0.746, 0.851)
    return moment, yaw, tilt, ready, reach, recoil


def salute(q):
    moment, yaw, tilt, ready, reach, recoil = pike(q)
    frame = rz(yaw) @ rx(tilt)
    q.apply(
        q.g == "prop_r", Bone(STAFF, moment, frame @ rz(0.86 * ready + 0.064 * recoil))
    )
    # In brace the catch is already complete for the entire breathing loop.
    phase = q.t
    if q.brace:
        q.t = 0.5
    two_hands(
        q,
        grip,
        grip["orientation"],
        moment,
        frame,
        yaw,
        tilt,
        ready,
        reach,
        front_roll=-1.62 + 0.092 * recoil,
        front_ease=0.61,
        rear_roll=0.65 + 0.118 * recoil,
        bend=(-0.87, 0.342, 0.41),
    )
    q.t = phase


def fly(q):
    mast = q.g == "mast"
    fabric = q.g == "silk"
    rack = q.chest
    if q.death:
        # The straps part as the soldier topples; the broad reverse side lands last.
        slip = smooth(0.20, 0.74, q.t)
        anchor = V([0.025, 0.167, 1.04])
        shoe = mix(q.chest(anchor), V([0.57, 0.55, 0.044]), slip)
        rack = Bone(anchor, shoe, rz(-0.16 * slip) @ rx(-1.42 * slip))
    q.apply(mast, rack)
    x, _, z = q.p[fabric].T
    fraction = np.clip((2.515 - z) / 0.63, 0, 1.25)
    amp = (0.052 if q.move else 0.029) * (1 - q.fall)
    phase = (2 if q.move else 3) * q.c - 10 * x + 7 * z
    # A single continuous field displaces the gold, silk, piping and both tassels.
    u = q.p[fabric].copy()
    u[:, 1] += fraction * (
        amp * np.sin(phase) + (0.106 if q.move else 0.005) + 0.082 * q.hit
    )
    u[:, 2] += fraction * 0.012 * (1 - q.fall) * np.sin(phase - 0.46)
    q.u[fabric] = rack(u)
    norm = q.n[fabric].copy()
    norm[:, 0] += norm[:, 1] * 10 * amp * fraction * np.cos(phase)
    norm[:, 2] -= (
        norm[:, 1] * amp * (7 * fraction * np.cos(phase) - np.sin(phase) / 0.63)
    )
    q.v[fabric] = norm @ rack.r.T
    if q.death:
        q.u[mast | fabric, 2] += max(0.0, 0.009 - q.u[mast | fabric, 2].min())


def pose(p, n, g, role, clip, t):
    q = Character(p, n, g, "Spear", clip, t)
    q.produce()
    if q.attack or q.brace:
        salute(q)
    if q.move:
        march(q)
    # Keep the linked underskirt below the oncoming knee fold.
    under = (g == "skirt") & liner
    extent = smooth(1.11, 0.872, p[under, 2])
    q.u[under, :2] -= 0.019 * extent[:, None] * unit(p[under, :2] + [0, 0.035])
    fly(q)
    if q.death:
        prop = g == "prop_r"
        q.u[prop, 2] += max(0.0, 0.002 - q.u[prop, 2].min())
    return q.u, unit(q.v)
