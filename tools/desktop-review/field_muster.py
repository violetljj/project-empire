"""1,000 combatants in four intersecting lanes, not a thousand idle props."""

from hashlib import file_digest
import json

_AURELIAN = ("aurelian_empire", ("carbine_dragoon", "cavalry_archer", "hussar_raider", "knight",
                                 "scout_cavalry", "camel_rider", "pavise_warden", "hand_cannoneer"))
TEAMS = {
    "wings": (
        _AURELIAN,
        ("ironforge_guild", ("carbine_dragoon", "hussar_raider", "knight", "scout_cavalry",
                             "hand_cannoneer_guard", "spearman", "halberdier", "skirmisher")),
    ),
    "sun": (
        ("solaris_dominion", ("jaguar_warrior", "eagle_scout", "spearman", "archer",
                              "shield_swordsman", "militia", "halberdier", "heavy_crossbowman")),
        ("frostwolf_jarldom", ("frost_berserker", "saga_champion", "spearman", "archer",
                               "shield_swordsman", "militia", "halberdier", "heavy_crossbowman")),
    ),
    "desert": (
        ("crescent_sultanate", ("imperial_camel", "camel_rider", "spearman", "archer",
                                "shield_swordsman", "militia", "heavy_crossbowman", "scout_cavalry")),
        _AURELIAN,
    ),
}


def arrange(army, case, hold):
    """Keep the stock army rules, seed, map identity and team assignment."""
    teams = TEAMS[case]
    army["players"] = army["players"][:2]
    for player, (nation, _) in zip(army["players"], teams, strict=True):
        player["civId"] = nation
    field = army["map"]
    units = field["placements"] = []
    shift = 18 if hold else 0
    for row in range(25):
        for col in range(40):
            file = col // 5
            owner = (0, 1, 1, 0)[file % 4]
            role = teams[owner][1][(row + col + col // 8 * 2) % 8]
            # The content overlay replaces this champion after registry load.
            # Its stock HP would create early casualties in the fixed-load case.
            if hold and role == "saga_champion":
                role = "skirmisher"
            units.append(dict(ownerId=owner, defId=role, tileX=col+12+shift, tileY=row+19+shift,
                              facingMilliDeg=180000 if file % 2 else 0))
    for i, x in enumerate((2, 59)):
        units.append(dict(ownerId=i, defId="castle", tileX=x+shift, tileY=5+shift, facingMilliDeg=0))
    if hold:
        # More margin for the 42-tile camera. Keep the local focus on the same ranks.
        field.update(width=100, height=100, elevation=[0]*10000,
                     terrain=["meadow" if (x*19+y*13)%17 < 3 else "grass" for y in range(100) for x in range(100)])
    return army


def durable_copy(army, registry, folder):
    """Write a separate opt-in fixture; never touch game or source content."""
    ids = {p["defId"] for p in army["map"]["placements"]} - {"castle"}
    data = json.loads(registry.read_bytes())
    rows = [actor for actor in data["entities"] if actor["id"] in ids]
    if ids != {r["id"] for r in rows} or len(rows) != len(ids):
        raise ValueError("Fixture expects one registered definition per participant")
    for actor in rows:
        actor["health"]["maxHp"] *= 40
    path = folder / "hold.json"
    with path.open("x", encoding="utf8") as target:
        json.dump(data, target, ensure_ascii=False)
    return path


def check(report, folder, registry, hold):
    def digest(file):
        with file.open("rb") as stream:
            return file_digest(stream, "sha256").hexdigest()

    raw = json.loads((folder / "raw.json").read_bytes())
    start, end = raw["boundsUs"]
    samples = [s for s in raw["simulation"] if start <= s["unixUs"] <= end]
    report.update(scenarioSha256=digest(folder / "scenario.json"), registrySha256=digest(registry),
                  unitHpMultiplier=40 if hold else 1)
    if not samples or any(s["paused"] or s["matchEnded"] or s["aiSeats"] or s["speed"] != 1 for s in samples):
        report["errors"].append("Expected a live 1x engagement without AI for the entire window")
    if hold and any(s["entities"] != 1002 for s in samples):
        report["errors"].append("Fixed load lost units or spawned extra entities; do not use as 500 vs 500")
