"""Archer, skirmisher and crossbowman clocks. In particular, arrows are not fixed to the grip."""

import json

from catalog import unit


def bow(name, stage, command):
    if command == "atlas":
        import gong_issue

        gong_issue.make(stage)
    if command == "bake":
        import gong_motion
        from field import bake

        bake(
            stage,
            stage / "issued",
            "Archer",
            animation=gong_motion,
            roster={"Archer": unit(name)},
        )
    if command == "audit":
        import gong_check

        gong_check.ID = unit(name)
        gong_check.inspect(stage)


def bolt(name, stage, command):
    if command == "atlas":
        from nu_stage import cage, cuts, fitted, livery, tailor

        cage.CUTS = {
            **fitted,
            **cuts,
            **{k: v for k, v in cage.CUTS.items() if k not in cuts},
        }
        cage.CUTS.update(
            {"iron peak": [863, 132, 79], "long cheek": [698], "fish lamella": [1512]}
        )
        cage.build(stage, "Arbalest")
        livery.ranks(stage, "Arbalest", tailor=tailor)
        livery.transfer(
            stage, "Arbalest", uniform=livery.uniform, treatment=livery.treatment
        )
    if command == "bake":
        from arbalest_issue import joints
        from field import bake
        from nu_issue import bind, motion

        bind(stage)
        bake(
            stage,
            stage / "issued",
            "Arbalest",
            animation=motion,
            joints=joints,
            roster={"Arbalest": unit(name)},
        )
    if command == "audit":
        import nu_check

        class Station:
            # Reuse the production armature auditor on this asset's VAT, without aliasing the files.
            def __truediv__(self, path):
                if path == "issued/desktop/vat/v2_heavy_crossbowman_east_asia":
                    return stage / "issued/desktop/vat" / unit(name)
                return stage / path

        report = nu_check.audit(Station())
        (stage / "Contacts.json").write_text(json.dumps(report, indent=2))


def dart(name, stage, command):
    import dart_issue

    if command == "atlas":
        dart_issue.fit(stage)
    if command == "bake":
        import dart_motion
        from field import bake

        bake(
            stage,
            stage / "issued",
            "Skirmisher",
            animation=dart_motion,
            joints=dart_issue.joints,
            roster={"Skirmisher": unit(name)},
        )
    if command == "audit":
        import dart_checks

        dart_checks.check(stage, "Skirmisher", unit(name))


def run(name, stage, command):
    return {"Toxon": bow, "Cheira": bolt, "Akontion": dart}[name](name, stage, command)
