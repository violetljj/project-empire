"""Named cut budgets for moving equipment. Only large islands need distant geometry."""


def equipment(key):
    if key == "Petard":
        return {
            "wine staves": [1040],
            "bell girdle": [281, 322, 204, 74, 74, 74, 74],
            "bail": [178, 143, 143, 62, 62],
            "sun boss": [345, 248],
            "votive lamp": [138, 122],
            "ember": [276, 184, 174],
            "Sword • tamga": [148, 148, 69, 54],
        }
    if key == "Dart":
        shaft = [382, 260, 142, 74, 66, 64, 64, 58, 42, 42, 42]
        return {
            "Draped mantle": [1220, 201, 176, 108],
            "Escutcheon • ram": [89, 89, 89, 89] + [35] * 4,
            "leather caps": [308, 136, 76, 76],
            "lacquer bowl": [666, 450],
            "copper welt": [446, 128, 128, 104],
            "flared umbo": [325, 168, 88, 76],
            "wrapped handle": [218, 86, 76] + [43] * 8,
            "throwing dart": shaft,
            "reserve darts": shaft,
            "quiver hoops": [162, 145, 146, 94, 76, 64, 54, 54, 46, 46, 44, 44],
        }
    if key == "Pioneer":
        return {
            "Chest | pack ram": [131, 131],
            "yoke strap": [328, 93, 93, 62, 62, 62, 62],
            "quilted roll": [385, 311, 96, 96],
            "turned cuff": [224, 66],
            "winged brace": [136, 136, 66, 66],
            "ash helve": [376, 162, 166, 84, 72, 63, 52, 52, 52, 52, 45, 45],
            "socket iron": [225, 105, 95, 73, 73, 60, 60, 47, 47],
            "driving tooth": [211, 12],
            "trench adze": [221, 12],
            "split stake": [207],
            "stake sheath": [409, 136, 136, 109, 109, 96, 96],
            "company pennon": [302, 102, 102, 80, 80],
            "hemp lashings": [174] * 4 + [54] * 4,
        }
    if key == "HeraldPike":
        return {
            "ash & ferrules": [389, 120, 96, 72, 66],
            "gambeson": [683],
            **{
                "Vigil / " + tag: budget
                for tag, budget in {
                    "Tamga": [178, 178, 88],
                    "Stave": [246],
                    "Standard": [712],
                    "Tassel": [64],
                    "Spar": [108],
                    "Binding": [58],
                    "Diamond": [114],
                    "Socket": [204],
                    "Lozenge": [186],
                    "Orphrey": [98],
                    "Centre": [35],
                    "Rack": [181],
                    "Point": [88],
                    "Wing": [165],
                    "Ferrule": [139],
                    "Harness": [186],
                    "Butt": [102],
                    "Clamp": [88],
                    "Knot": [60],
                    "Cord": [44],
                }.items()
            },
        }
    if key == "Order":
        return {
            "Watch / " + tag: [v]
            for tag, v in {
                "Ash": 474,
                "Baldric": 312,
                "Orphrey": 112,
                "Base": 102,
                "Bottle": 276,
                "Pouch": 375,
                "Stopper": 95,
                "Buckle": 81,
                "Strap": 175,
                "Wing": 211,
                "Wrap": 88,
                "Jack": 137,
                "Guard": 198,
                "Doublet": 540,
                "Lash": 96,
                "Yard": 147,
                "Spring": 213,
                "Silk": 811,
                "Braid": 108,
                "Quill": 61,
                "Seal": 125,
                "Ampulla": 182,
                "Aqua": 185,
                "Heel": 123,
                "Leather": 212,
            }.items()
        }
    return {}


def bow(stage, budgets):
    import gong_issue
    import heraldbow_issue
    from qiang_cage import team
    from unittest.mock import patch

    def panel(name, bone, fallback):
        if name.startswith("Khan ·"):
            budget = next(v for k, v in budgets.items() if k in name)
            if "Flare" in name or "Pendant" in name:
                bone = "skirt"
            if "Cowl" in name:
                bone = "spine_02"
            return bone, budget
        return gong_issue.cut(name, bone, fallback)

    with patch.multiple(
        heraldbow_issue, ROLE="Archer", cut=panel, tailor=gong_issue.tailor, uniform=team
    ):
        heraldbow_issue.issue(stage)
