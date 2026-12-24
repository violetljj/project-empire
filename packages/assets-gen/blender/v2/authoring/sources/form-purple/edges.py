"""Fitted one-handed sword and shields. Keep the same palm and wrist frame throughout."""

from catalog import unit


def run(name, stage, command):
    import dun_issue
    import min_issue

    heavy = name == "Skouton"
    role = "Warden" if heavy else "Levy"
    layout = dun_issue if heavy else min_issue
    if command == "atlas":
        import cage
        from livery import uniform
        from qiang_cage import lacquer
        from transfer import transfer

        cage.CUTS = {**layout.CUT, **cage.CUTS}
        if heavy:
            cage.CUTS["Beast"] = [1440, 825] + [78] * 4
        cage.build(stage, role)
        (layout.levels if heavy else layout.ranks_for)(stage)
        transfer(stage, role, uniform=uniform, treatment=lacquer)
    elif command == "bake":
        import dun_motion
        import min_motion
        from field import bake
        from issue import joints

        bake(
            stage,
            stage / "issued",
            role,
            animation=dun_motion if heavy else min_motion,
            roster={role: unit(name)},
            joints=joints,
        )
    elif command == "audit":
        if heavy:
            import dun_check

            dun_check.ASSET = unit(name)
            dun_check.check(stage)
        else:
            import min_check

            min_check.ASSET = unit(name)
            min_check.inspect(stage)
            short_sword(stage, min_check)


def short_sword(stage, reader):
    """Both bevels of the short spathion must lead a cut, not an axe's off-axis hook."""
    import json

    import numpy as np
    from contacts import transfer
    from march_arms import forward, frame

    meta, xyz = reader.decode(stage)
    low = np.load(stage / "Levy.npz")
    p = low["p"].astype(float)
    g = low["groups"]
    _, _, wrist, c, axis = forward(False)
    edge = frame(axis, c - wrist)[:, 1]
    dist = (p - c) @ axis
    rad = np.linalg.norm(np.cross(p - c, axis), axis=1)
    hand = (g == "M.Body") & (abs(dist) < 0.044) & (rad < 0.031)
    grip = np.char.endswith(g, "pear haft") & (abs(dist) < 0.1) & (rad < 0.03)
    assert hand.sum() > 25 and grip.sum() > 6
    drift = np.linalg.norm(
        transfer(p[hand], xyz[:, hand], c) - transfer(p[grip], xyz[:, grip], c), axis=1
    )
    clip = next(k for k in meta["clips"] if k["name"] == "death")
    mm = drift[: clip["firstFrame"]].max() * 1000
    assert mm < 0.5
    blade = np.char.endswith(g, "Hewing hook")
    side = (p[blade] - c) @ edge
    assert dist[blade].min() > 0.08 and side.max() > 0.028 and side.min() < -0.028
    clip = next(k for k in meta["clips"] if k["name"] == "attack")
    start, n = clip["firstFrame"], clip["frameCount"]
    take = xyz[start : start + n, blade]
    pole = c + 0.43 * axis
    tip = transfer(p[blade], take, pole)
    out = transfer(p[blade], take, pole + edge) - tip
    length = transfer(p[blade], take, pole + axis) - tip
    speed = np.gradient(tip, axis=0)
    speed -= length * (length * speed).sum(1, keepdims=True)
    angle = (speed * out).sum(1) / np.maximum(1e-8, np.linalg.norm(speed, axis=1))
    impact = angle[round(0.47 * (n - 1)) : round(0.59 * (n - 1)) + 1]
    print("edge vs sweep", impact.round(4), "palm drift mm", mm, flush=True)
    assert impact.min() > 0.90
    (stage / "blade.json").write_text(
        json.dumps({"edge": impact.tolist(), "drift_mm": float(mm)})
    )
