"""One nocking point shared by the string, arrow flight line and draw hand."""

import motion
import motion_arms
import numpy as np
from motion_math import Bone, V, Z, align, mix, smooth, unit

seconds = motion.seconds
AXIS = unit(V([-0.91, 0.414, 0.0]))
RIGHT = unit(V([0.414, 0.91, 0.0]))
GRIP = motion_arms.GRIP
NOCK = motion_arms.NOCK


def release(q):
    b, _, _, draw = motion_arms.bow(q)
    # The arrow is on the left of the stave, above the index knuckle.
    # As the arrow is nocked, the drawing fingers
    # take up the slight lateral bias of the shelf as they load the string.
    rest = b(GRIP + Z * 0.061 - RIGHT * 0.022)
    change = q.pulse(0.095, 0.217, 0.633, 0.838)
    old = b(NOCK + 0.387 * draw * AXIS)
    latch = old + (b.r @ (Z * 0.054 - RIGHT * 0.021)) * change
    idx = q.g == "string"
    delta = q.p[idx, 2] - NOCK[2]
    phase = np.clip(abs(delta) / np.where(delta > 0, 0.8428, 0.91013), 0, 1)
    q.u[idx] += (latch - old) * (1 - phase[:, None])
    # The preexisting shaft points down -Y. Aim THROUGH the shelf
    # instead of using a world pitch unrelated to the bow's cant.
    direction = unit(rest - latch)
    rot = align(V([0, -1.0, 0]), direction)
    motion_arms.loose(q, latch, rot)
    return latch


def pose(p, n, groups, role, clip, t):
    if clip != "attack":
        return motion.pose(p, n, groups, role, clip, t)
    original = motion_arms.bow_arms

    # Scope the fit override to this single-threaded preparation pass.
    def grip(q, s, limb):
        hand, flex = original(q, s, limb)
        if s > 0:
            return hand, flex
        latch = release(q)
        pin = smooth(0.182, 0.248, t) * smooth(0.714, 0.639, t)
        anchor = motion_arms.release_hand(latch, t)
        # Seat the thread inside the curled first joint, not the wrist.
        target = mix(hand(motion_arms.DRAW), anchor + V([-0.003, -0.007, 0.001]), pin)
        return Bone(motion_arms.DRAW, target, hand.r), flex * (1 - 0.76 * q.pulse(0.54, 0.606, 0.713, 0.847))

    try:
        motion_arms.bow_arms = grip
        return motion.pose(p, n, groups, role, clip, t)
    finally:
        motion_arms.bow_arms = original
