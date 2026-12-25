"""Support and court role staging: preserve rig contracts while using the purple issue IDs."""

import json

from continuity_13 import ROLES
from taxis import AT


def fit(r, stage):
    if r.code in ROLES:
        import foot

        foot.dress(r, stage, ROLES[r.code])
    else:
        import palace

        palace.dress(r, stage)


def motion_for(stage, role):
    import watch_stage

    motion, joints = watch_stage.setup(stage, role)
    if role == "Yao":

        class StandardBearer(motion.Reader):
            gait_speed = 4.20

        motion.Reader = StandardBearer
    return motion, joints


def stance(r, stage):
    if r.code not in ("Doma", "Ambrosia"):
        return
    from mounted_proof import strike

    motion, _ = motion_for(stage, ROLES[r.code])

    def idle(p, n, g, node, clip, t):
        g[g == "Armet • Face"] = "Iris"
        g[(g == "M.Body") & (p[:, 2] < 0.816)] = "Lower | pelvis | lining"
        return motion.pose(p, n, g, r.node, clip, t)

    strike(idle, "idle", 0)


def name_source(r, stage, stem):
    for suffix in ["Source.json", "Source.npz"]:
        source = stage / (r.code + suffix)
        if source.exists():
            source.replace(stage / (stem + suffix))


def act(r, stage, action):
    if r.code not in ROLES:
        if action == "audit":
            import court_check

            return court_check.audit(r, stage)
        if r.node == "Regent":
            import king_issue

            king_issue.ID = r.asset
            if action == "atlas":
                name_source(r, stage, r.node)
                king_issue.cage(stage)
            else:
                from robe import bake

                bake(stage)
        else:
            import monk_field

            if action == "atlas":
                name_source(r, stage, "Spear")
                monk_field.issue(stage)
            else:
                import monk_motion
                from field import bake

                bake(
                    stage,
                    stage / "issued",
                    r.node,
                    animation=monk_motion,
                    roster={r.node: r.asset},
                    joints=monk_field.joints,
                )
        return
    role = ROLES[r.code]
    import watch_stage

    if action == "atlas":
        import cage

        cage.CUTS = {
            "Porphyry": [620, 185, 142, 93, 74] + [52] * 9,
            "Clavi": [288, 117, 94, 84, 83],
            "Reserve": [340, 139, 118] + [47] * 8,
            **cage.CUTS,
        }
        name_source(r, stage, role)
        watch_stage.atlas(stage, role)
    elif action == "bake":
        from field import bake

        if role == "Yan":
            import gunner_hand

            gunner_hand.release(AT / (r.code + ".blend"), stage)
        motion, joints = motion_for(stage, role)
        if role == "Yan":
            from fire_pad import Firelock

            motion.Gunner = Firelock
        bake(
            stage,
            stage / "issued",
            r.node,
            animation=motion,
            roster={r.node: r.asset},
            joints=joints,
        )
    elif action == "audit":
        import contact

        # Use the neutral weapon-frame auditor, resolving only this issue and its private output.
        class Source:
            def __truediv__(self, other):
                if other == "_scratch":
                    return self
                if other == role:
                    return stage
                raise KeyError(other)

        contact.root, contact.out, contact.uid = Source(), stage, lambda _: r.asset
        contact.qa(role)
        report = json.loads((stage / (role + "QA.json")).read_text())
        print("FIT", report, flush=True)
        import support_check

        support_check.measure(stage, r, report)
