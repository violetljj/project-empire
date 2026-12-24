"""Author and test each Purple formation using its weapon's own V2 clock."""

from catalog import unit


def polearm(name, stage, command):
    if command == "atlas":
        import cage
        import ji_cage
        from livery import uniform
        from qiang_cage import lacquer
        from transfer import transfer

        cage.CUTS = {"Banded": [348, 288, 74, 69], "Split Skirt": [1120], **cage.CUTS}
        ji_cage.anchors(stage)
        transfer(stage, "Spear", uniform=uniform, treatment=lacquer)
    elif command == "bake":
        from field import bake
        from ji_motion import TwinMoons
        from qiang_field import Pike
        from spear_cast import capture

        capture().bind(stage)
        motion = Pike if name == "Dory" else TwinMoons
        bake(
            stage,
            stage / "issued",
            "Spear",
            animation=motion(stage),
            roster={"Spear": unit(name)},
        )
    elif command == "audit":
        if name == "Dory":
            import qiang_check

            qiang_check.ASSET = unit(name)
            qiang_check.check(stage)
        else:
            import ji_review

            ji_review.ASSET = unit(name)
            ji_review.inspect(stage)


def run(name, stage, command):
    if name in ["Dory", "Pelekys"]:
        return polearm(name, stage, command)
    if name in ["Chora", "Skouton"]:
        import edges

        return edges.run(name, stage, command)
    import flight

    return flight.run(name, stage, command)
