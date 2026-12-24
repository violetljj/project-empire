"""Thumb-side weapons. Author elbow and forearm arcs in the world frame,
not independent wrist targets, then limit wrist flexion in the elbow frame.
"""

from functools import lru_cache
from math import acos, sin

import numpy as np
from march_arms import POINTS, frame, through
from motion_math import Bone, align, mix, unit


def relax(fore, hand, s, grip):
    _, elbow, wrist = POINTS[True, s][:3]
    f = unit(fore.r @ (wrist - elbow))
    palm = unit(hand.r @ (grip - wrist))
    theta = acos(float(np.clip(f @ palm, -1.0, 1.0)))
    if theta < 0.32:
        return hand
    # Ease into the constraint; limit pitch, preserve the axial thumb roll.
    bend = 0.32 + 0.18 * np.tanh((theta - 0.32) / 0.18)
    closer = unit(palm * sin(bend) + f * sin(theta - bend))
    return Bone(wrist, fore(wrist), align(palm, closer) @ hand.r)


def correction(a, b, low=0.0, high=180.0):
    # Chord length limits on the unit sphere avoid polar singularities.
    delta = a - b
    length = np.linalg.norm(delta, axis=-1, keepdims=True)
    lo, hi = 2 * np.sin(np.radians([low, high]) * 0.5)
    return 0.48 * delta * (1.0 - np.clip(length, lo, hi) / np.maximum(1.0e-7, length))


@lru_cache(maxsize=4)
def solve(rest, palm, keys, frames, launch):
    # Relax neighbouring samples together, not a causal per-frame clamp:
    # the draw anticipates the release; a held last frame cannot pop.
    take = [
        (0, np.array(rest)),
        *((t, np.array(k)) for t, k in keys),
        (1, np.array(rest)),
    ]
    ref = np.array([through(take, i / frames) for i in range(frames + 1)])
    u, v, d = unit(ref.reshape(-1, 3, 3)).transpose(1, 0, 2)
    grip = unit(np.array(palm))
    theta = np.degrees(np.arccos(d[0] @ grip))
    g = unit(v - d * (v * d).sum(1, keepdims=True))
    g[0] = g[-1] = grip
    ref = np.stack((u, v, g, d), axis=1)
    solved = ref.copy()
    for step in range(512 if launch else 256):
        u, v, g, d = solved.transpose(1, 0, 2)
        if step < 96:
            solved[1:-1] += 0.07 * (solved[:-2] - 2 * solved[1:-1] + solved[2:])
            solved += 0.023 * (ref - solved)
        for a, b, lo, hi in (
            (u, v, 17.0, 119.0),
            (v, g, 0.0, 26.0),
            (g, d, theta, theta),
        ):
            slip = correction(a, b, lo, hi)
            a -= slip
            b += slip
        slip = correction(solved[1:], solved[:-1], 0.0, 18.8)
        solved[1:] -= slip
        solved[:-1] += slip
        solved = unit(solved)
        solved[[0, -1]] = ref[[0, -1]]
        if launch:
            # Remove direction cusps: distribute angular acceleration to
            # adjacent samples before re-pinning the pickup and throw.
            if step < 480:
                mid = solved[1:-1]
                err = mid - unit(solved[2:] + solved[:-2])
                err *= 0.226
                # The rail contact at frame 40 cannot move. Share its
                # directional change across the adjacent moving samples.
                err[39] *= 1.85
                mid -= err
                solved[2:] += 0.5 * err
                solved[:-2] += 0.5 * err
                solved = unit(solved)
                solved[[0, -1]] = ref[[0, -1]]
            # Preserve the missile handoff and the back socket. The three
            # soft guides route the returning hand outside the helmet.
            solved[28, 3] = ref[28, 3]
            solved[40] = ref[40]
            influence = 0.048 if step < 464 else 0.0
            solved[36, 1] = unit(
                mix(solved[36, 1], np.array([0.38, 0.15, 0.92]), influence)
            )
            solved[38, 1] = unit(
                mix(solved[38, 1], np.array([0.78, 0.55, 0.44]), influence)
            )
            solved[37, 0] = unit(
                mix(solved[37, 0], np.array([-0.75, 0.71, 0.07]), influence)
            )
    return solved


def arc(q, grip, axis, keys, launch=False):
    shoulder, elbow, wrist = POINTS[True, -1][:3]
    humerus = elbow - shoulder
    radius = wrist - elbow
    palm = grip - wrist
    rest = np.r_[unit(humerus), unit(radius), axis]
    frames = 50 if launch else 44
    take = solve(
        tuple(rest), tuple(palm), tuple((t, tuple(v)) for t, v in keys), frames, launch
    )
    u, v, guide, d = take[round(q.t * frames)]
    upper = Bone(shoulder, q.chest(shoulder), align(q.chest.r @ humerus, u) @ q.chest.r)
    fore = Bone(elbow, upper(elbow), align(upper.r @ radius, v) @ upper.r)
    r = frame(d, guide) @ frame(axis, palm).T
    hand = Bone(wrist, fore(wrist), r)
    return upper, fore, hand
