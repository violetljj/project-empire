"""Fjord generation job. Never load two civilizations in the same Blender instance."""

import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-foundry")]
import foundry
import ledger
from roll import kits, out, uid

crew = {"Spray": "Biao", "Adze": "Gong", "Gull": "Yao", "Tar": "Lei"}
guard = {
    "Ulf": "Pelekys",
    "Skald": "Pelekys",
    "Ash": "Dory",
    "Hook": "Pelekys",
    "Rim": "Skouton",
    "Keel": "Chora",
    "Rook": "Cheira",
    "Pine": "Toxon",
}


def shot(tag):
    if tag in ("Ulf", "Skald"):
        return (-0.03, 0, 0.998), -22, 2.22 if tag == "Ulf" else 2.36
    if tag in ("Ash", "Hook", "Rim", "Pine", "Rook", "Keel"):
        return foundry.profile(tag)
    if tag == "Gull":
        return (-0.09, 0, 1.199), -22, 2.721
    if tag in ("Rune", "Jarl"):
        return (-0.087, 0, 1.027), -24, 2.366
    return (-0.02, 0, 1.024), -15 if tag == "Spray" else -22, 2.433


def weave(tag, stage, op):
    if op == "model":
        from yard import build

        build(tag, stage)
        return foundry.save(tag, stage, "霜狼公国", shot(tag))
    if op == "proof":
        return foundry.proof(tag, stage)
    if op in ("rank", "verify"):
        import sight
        from verdict import evaluate

        with patch.dict(
            sight.helms,
            {
                "Ulf": "Q · Peak helm",
                "Skald": "Q · Peak helm",
                "Hook": "Q · Peak helm",
                "Ash": "Q · Peak helm",
                "Rim": "Spangenhelm • open crown",
                "Rook": "Head • iron peak",
                "Keel": "Head • kerchief",
                "Pine": "Yan / crown",
                **{k: "Spangenhelm • Border crown" for k in crew},
            },
        ):
            return evaluate(tag, stage, op)
    if op == "atlas" and tag == "Jarl":
        import king_issue

        base = king_issue.budget

        def chisel(name, bone, original):
            if name == "Regent | Chain.001":
                return bone, [207, 207] + [56] * 17
            if name == "Regent | Ermine":
                return bone, [713] + [21] * 119
            if name == "Regent | Lilies":
                return bone, [180] * 8 + [43] * 24
            if name == "Regent | Orb":
                return bone, [367, 203, 148] + [43] * 10
            return base(name, bone, original)

        with patch.object(king_issue, "budget", chisel):
            return foundry.fieldwork(tag, stage, op)
    if op == "atlas" and tag in crew:
        import cage

        cage.CUTS["Envoy fur"] = [640] + [19] * 111
    if op == "atlas" and tag in ("Ulf", "Skald", "Ash", "Hook", "Rim", "Keel", "Rook"):
        import cage

        # Retain each lock, fitted spectacle and fur point as separate islands.
        # A good budget on the shell alone bakes a bald skald.
        cage.CUTS = {
            "Peak helm": [1120, 245, 190, 153, 120, 120, 100] + [44] * 32,
            "Crest": [322, 133, 133, 96] + [42] * 30,
            "Cheek curtains": [500, 118, 100, 100, 94] + [63] * 16,
            "Cross collar": [649, 136] + [15] * 118,
            "Head • iron peak": [1052, 245, 190, 153, 120, 120, 100] + [44] * 14,
            "Head • tie": [332, 133, 133, 96] + [42] * 30,
            "Head • kerchief": [908, 100, 98] + [42] * 24,
            "open crown": [1077, 255, 223, 175, 134] + [72] * 12,
            **cage.CUTS,
        }
        if tag in ("Ulf", "Skald", "Hook"):
            cage.CUTS["Q · Shaft"] = [730]
            cage.CUTS["Socket"] = [293, 112, 74, 66, 62, 62]
            cage.CUTS["Q · Cloak"] = [450, 450, 113, 75, 66]
        if kits[tag][2] == "Spear":
            cage.CUTS["Peak helm"] = [1120, 245, 190, 153, 120, 120, 100] + [44] * 32
            cage.CUTS["Crest"] = [322, 133, 133, 96] + [42] * 30
    if tag in ("Ulf", "Skald") and op != "atlas":
        from axe_motion import issue

        return issue(tag, stage, op)
    return foundry.fieldwork(tag, stage, op)


def run(tag, stage, op):
    # Install a job-local dispatch table before adapters import the roster.
    with ExitStack() as ctx:
        for obj in [ledger, foundry]:
            ctx.enter_context(patch.multiple(obj, kits=kits, uid=uid, out=out))
        ctx.enter_context(patch.dict(foundry.regular, guard))
        ctx.enter_context(patch.dict(foundry.border, crew))
        weave(tag, stage, op)


if __name__ == "__main__":
    tag, folder, op = sys.argv[-3:]
    run(tag, Path(folder), op)
