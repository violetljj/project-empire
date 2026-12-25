"""Bind the royal and ecclesiastical station templates without changing the shared roster."""

from ledger import uid


def carry(module, friar):
    """A heavy finial should not lever a mobile wrist back at every step."""
    import numpy as np
    from motion_arms import STAFF
    from motion_math import V, align, limbs, unit

    stock = module.pose

    def pose(p, n, g, role, clip, t):
        xyz, norm = stock(p, n, g, role, clip, t)
        if clip == "death":
            return xyz, norm
        base = p
        if friar:
            from halberd_motion import unbind

            base, _ = unbind(p, n, g)

        def fit(mask, pts):
            x, y = base[mask], xyz[mask]
            a, b = x.mean(0), y.mean(0)
            u, _, v = np.linalg.svd((x - a).T @ (y - b))
            return (np.array(pts) - a) @ (u @ v) + b

        for s, side in [(-1, "_r"), (1, "_l")]:
            (_, b, c), _ = limbs(s, True)
            elbow, wrist = fit(g == "lowerarm" + side, [b, c])
            if s < 0:
                d = fit(g == "prop_r", [STAFF])[0]
            else:
                hand = (g == "hand_l") & (base[:, 2] > 0.823)
                d = fit(hand, [c + V([0.016, -0.028, -0.095])])[0]
            front = unit(wrist - elbow)
            axis = unit(d - wrist)
            limit = 0.53 if s < 0 else 0.46
            cos = float(front @ axis)
            if cos >= np.cos(limit):
                continue
            dest = front * np.cos(limit) + unit(axis - cos * front) * np.sin(limit)
            turn = align(axis, dest)
            idx = g == "hand" + side
            if s < 0:
                idx |= g == "prop_r"
            elif friar:
                knot = fit(hand, [module.KNOT])[0]
                xyz[g == "chaplet"] += (turn - np.eye(3)) @ (knot - wrist)
            xyz[idx] = wrist + (xyz[idx] - wrist) @ turn.T
            norm[idx] = norm[idx] @ turn.T
        return xyz, norm

    return pose


def run(tag, stage, op):
    from foundry import low

    if low(tag) == "Regent":
        import king_issue

        king_issue.ID = uid(tag)
        if op == "atlas":
            return king_issue.cage(stage)
        from unittest.mock import patch

        import king_motion

        original = king_motion.sceptre

        def pace(q, order):
            rod = original(q, order)
            if q.move:
                # Leave clearance to roll the weighted handle in the wrist
                # without scraping the far end against the road.
                rod.d[2] += max(1.193 - rod(king_motion.STAFF)[2], 0.038)
                rod.d[1] -= 0.051
            return rod

        with (
            patch.object(king_motion, "pose", carry(king_motion, False)),
            patch.object(king_motion, "sceptre", pace),
        ):
            return king_issue.issue(stage, False)
    import monk_field

    if op == "atlas":
        return monk_field.issue(stage)
    from types import SimpleNamespace

    import monk_motion
    from field import bake

    adapted = SimpleNamespace(pose=carry(monk_motion, True), seconds=monk_motion.seconds)
    bake(
        stage,
        stage / "issued",
        "Friar",
        animation=adapted,
        roster={"Friar": uid(tag)},
        joints=monk_field.joints,
    )
