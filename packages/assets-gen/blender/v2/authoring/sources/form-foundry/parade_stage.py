"""Seat and pole / sabre / carbine attachment channels."""

from ledger import uid


def run(tag, source, stage, op):
    import shuo_stage

    shuo_stage.ID = uid(tag)
    if op == "atlas":
        import cage
        import front

        cage.CUTS.update(
            {
                "Kettle": [1220, 333, 211, 160] + [49] * 12,
                "shaft Guard": [190, 84],
                "shaft Bell": [290, 98, 82, 74],
                "shaft Pennon": [380, 380, 108, 108],
                "Courier": [203, 81, 77],
                "Charge": [85] * 8,
                "Braid": [120] * 3,
            }
        )
        if tag in ("Swift", "Porter"):
            from unittest.mock import patch

            import numpy as np
            import ranks

            if tag == "Swift":
                cage.CUTS = {
                    "Seat lining": [571, 97],
                    "Panache": [152, 139, 134, 120, 101, 84] + [34] * 5,
                    **{k: v for k, v in cage.CUTS.items() if k != "Panache"},
                }
            normal = ranks.ranks

            def plume(stage, role, *, tailor):
                def preserve(data, labels, budgets):
                    tailor(data, labels, budgets)
                    for prefix, key, count in (
                        ("Panache • Eagles", "wings", [803, 391, 177]),
                        ("Panache • Crown", "crest", [314, 134, 57]),
                        ("Skirts • Apron", "armor", [1187, 566, 252]),
                        ("Skirts • Seat", "seatcloth", [272, 138, 86]),
                        ("Destrier • Eyes", "ears", [498, 196, 124]),
                    ):
                        if tag == "Porter" and key not in ("armor", "ears"):
                            continue
                        labels[np.char.startswith(data["groups"], prefix)] = key
                        budgets[key] = count

                return normal(stage, role, tailor=preserve)

            with patch.object(ranks, "ranks", plume):
                return front.atlas(stage, "Long")
        return front.atlas(stage, "Long")
    if tag == "Breech":
        import mounted_shot

        shuo_stage.pose = mounted_shot.pose
    if tag in ("Swift", "Porter"):
        import edge

        shuo_stage.pose = edge.pose
    shuo_stage.bake(stage)
