"""Verify the private client's v1 saves. Input echoes alone do not establish game effects."""
import math
import re
import struct
import zlib


def require(value, reason):
    if not value:
        raise AssertionError(reason)


def covers_lobby(line, size, ratio):
    # WebView reports integer CSS dimensions rounded up to cover the
    # composition surface. E.g. 1280 / 1.5 → 854 CSS pixels → 1281.
    match = re.search(r"physical hit regions: \[\[0, 0, (\d+), (\d+)\]\]", line)
    return bool(match) and all(p <= int(edge) <= math.floor(math.ceil(p / ratio) * ratio + .5)
                               for p, edge in zip(size, match.groups()))


def field_picture(frame):
    """Fixed QA views only. A clear colour, banners and a few units don't make a map."""
    require(frame.width >= 800 and frame.height >= 450, "Field probe needs a readable client")
    # Keep the same 6×4 sample footprint in the clearing at 16:9.
    # For wider/narrower windows sample its centre, not the minimap or the sidebars.
    scale = min(frame.width/1280, frame.height/720)
    xs = {x: round(frame.width/2 + (x-640)*scale) for x in range(275, 995, 5)}
    detailed = 0
    bright = 0
    for top in range(155, 495, 85):
        for left in range(275, 995, 120):
            lit, colours = 0, set()
            for y in range(top, top+85, 5):
                line = round(frame.height/2 + (y-360)*scale) * frame.width
                for x in range(left, left+120, 5):
                    i = (line + xs[x])*4
                    b, g, r = frame.bgra[i:i+3]
                    if g > 55:
                        lit += 1
                        colours.add((r >> 4, g >> 4, b >> 4))
            bright += lit
            detailed += lit > 204 and len(colours) >= 6
    return {"lit": round(bright/(144*68), 4), "detailedTiles": detailed, "tiles": 24}


def require_field_picture(sample):
    require(sample["tiles"] == 24 and sample["detailedTiles"] >= 7 and sample["lit"] > .35,
            f"Missing battlefield at visible handoff: {sample}")


def market_picture(frame):
    """Visible terrain AND a detailed market at the point of the first command, before clicking."""
    require((frame.width, frame.height) == (1280, 720), "Market probe expects a 1280×720 client")

    def patch(x0, y0, x1, y1):
        lit, colors, count = 0, set(), 0
        for y in range(y0, y1, 5):
            for x in range(x0, x1, 5):
                i = (y * frame.width + x) * 4
                blue, green, red = frame.bgra[i:i + 3]
                lit += green > 62
                colors.add((red >> 4, green >> 4, blue >> 4))
                count += 1
        return {"lit": round(lit / count, 4), "tones": len(colors)}

    return {"terrain": patch(390, 160, 880, 470), "target": patch(565, 260, 700, 355)}


def require_market_picture(picture):
    for key, minimum in (("terrain", 48), ("target", 29)):
        patch = picture[key]
        require(patch["lit"] > .55 and patch["tones"] >= minimum,
                f"First actionable frame missing {key}: {patch}")


def read_snapshot(data, slot="quick"):
    try:
        import msgpack
    except ImportError:
        from pip._vendor import msgpack

    def unpack(blob):
        # Some simulation maps have tuple keys.
        return msgpack.unpackb(blob, raw=False, strict_map_key=False, use_list=False)

    magic, version, length = struct.unpack_from("<8sHI", data)
    require(magic == b"EMPSAVE\0" and version == 1 and length <= 1024**2, "Unknown save format")
    header = unpack(data[14:14+length])
    if header["summary"]["slot"] != slot:
        return None
    image = unpack(zlib.decompress(data[14+length:]))
    engine = image["engine"]
    require(header["summary"]["tick"] == engine["world"]["tick"], "Save tick mismatch")
    require(image["viewer"] == 0, "Expected human seat 0")
    return header, image


def read_quick(data, slot="quick"):
    snapshot = read_snapshot(data, slot)
    return snapshot[1]["engine"] if snapshot else None


def saved_state(engine):
    return (engine["world"]["tick"], engine["state_hash"], engine["checkpoint"])


def entities(engine):
    return {row["id"]: row for row in engine["world"]["entities"]["slots"]
            if row and row["owner_id"] == 0}


def resources(engine):
    return engine["world"]["players"][0]["resources"]


def commands_since(before, after):
    start = before["world"]["tick"]
    return [cmd for frame in after["replay"]["commandLog"] if frame["tick"] >= start
            for cmd in frame["commands"] if cmd["playerId"] == 0]


def check_mixed(engine, selected):
    rows = entities(engine)
    require(selected and all(key in rows for key in selected), "Selection includes a foreign or missing ID")
    soldiers = [key for key, row in rows.items() if row["def_id"] == "eagle_scout"]
    villagers = [key for key, row in rows.items() if row["def_id"] == "villager"]
    require(len(soldiers) == 1 and len(villagers) == 5, "Unexpected starting group")
    require(list(selected) == soldiers, f"Expected military priority {soldiers}, got {selected}")
    return {key: rows[key]["def_id"] for key in selected}


def check_redirect(initial, moved, redirected, selected):
    positions = [entities(image) for image in (initial, moved, redirected)]
    targets = []
    for i, (start, end) in enumerate(((initial, moved), (moved, redirected))):
        orders = [cmd for cmd in commands_since(start, end) if cmd["type"] == "move"]
        require(len(orders) == 1 and sorted(orders[0]["entityIds"]) == sorted(selected),
                f"Move {i+1}: expected one order for {selected}, got {orders}")
        dest = orders[0]["target"]
        targets.append(dest)
        for key in selected:
            a, b = positions[i][key], positions[i+1][key]
            dx, dy = b["x"]-a["x"], b["y"]-a["y"]
            require(dx or dy, f"Move {i+1}: {key} never moved")
    require(targets[0] != targets[1], "Both moves have the same target")
    # Formation slots can move sideways; measure progress towards each new goal as a group.
    for i, dest in enumerate(targets):
        def distance(group):
            return sum((group[k]["x"]-dest["x"])**2 + (group[k]["y"]-dest["y"])**2 for k in selected)
        require(distance(positions[i+1]) < distance(positions[i]), f"Group missed target {dest}")
    return targets


def check_build(before, after, builders, tile):
    orders = [cmd for cmd in commands_since(before, after) if cmd["type"] == "build"]
    require(len(orders) == 1, f"Expected one build order, got {orders}")
    cmd = orders[0]
    require(cmd["buildingDefId"] == "house" and [cmd["tileX"], cmd["tileY"]] == list(tile)
            and sorted(cmd["builderIds"]) == sorted(builders), f"Wrong build order: {cmd}")
    old, new = entities(before), entities(after)
    houses = [row for key, row in new.items() if key not in old and row["def_id"] == "house"]
    require(len(houses) == 1, "House missing or duplicated")
    house = houses[0]
    require([house["x"], house["y"]] == [(axis+1)*1000 for axis in tile]
            and house["construction_work_total"] > 0, "Wrong foundation")
    wood = [resources(image)["wood"] for image in (before, after)]
    require(wood[0]-wood[1] == 25, f"Expected 25 wood, got {wood}")
    return {"house": house["id"], "tile": tile, "wood": wood, "builders": list(builders)}


def check_trade(before, after):
    orders = [cmd for cmd in commands_since(before, after) if cmd["type"] == "market_trade"]
    require(len(orders) == 1 and orders[0]["action"] == "buy" and orders[0]["resource"] == "wood"
            and orders[0]["amount"] == 100, f"Wrong market order: {orders}")
    a, b = resources(before), resources(after)
    ask, new_price = [item["world"]["market_prices"]["wood"] for item in (before, after)]
    require(b["wood"] - a["wood"] == 100 and new_price > ask, "Missing wood or quote change")
    # The city can receive passive gold during the trade. Record net spend separately.
    require(0 < a["gold"] - b["gold"] <= ask, f"Unexpected gold balance: {a} -> {b}")
    return {"wood": [a["wood"], b["wood"]], "gold": [a["gold"], b["gold"]], "quote": [ask, new_price]}


def session_spec(state):
    config = state["config"]
    field = config["map"]
    players = config["players"]
    roles = (state.get("desktop_ai") or {}).get("seats", {})
    return dict(map=field["templateId"],seed=config["seed"],reversed=field["id"].endswith("_reversed"),
                roles=[roles.get(p["playerId"],{}).get("persona", "native") for p in players],
                chapter=field["id"] if field["id"].startswith("hearthford_") else None,
                civs=[p["civId"] for p in players],levels=[p.get("aiDifficulty") for p in players],
                teams=[p["team"] for p in players],
                starts=[[p["tileX"],p["tileY"]] for p in field["playerStarts"]])


def rematched(before, after, action):
    count = len(before["starts"])
    require(count > 0 and len(after["starts"]) == count
            and len(set(map(tuple, after["starts"]))) == count, "Lost or duplicate start")
    expected = dict(before)
    if action == "swap":
        require(count % 2 == 0, "Need opposing spawns")
        half = count // 2
        expected.update(reversed=not before["reversed"], starts=before["starts"][half:]+before["starts"][:half])
    elif action == "reroll":
        expected["seed"] = before["seed"]%999999+1
        expected["starts"] = after["starts"]  # regenerated geography may or may not move a specific start
    elif action.startswith("civ/"):
        civ = action.removeprefix("civ/")
        require(civ and civ != before["civs"][0], "Same civilization is not a variation")
        expected["civs"] = [civ, *before["civs"][1:]]
    elif action.startswith("map/"):
        field = action.removeprefix("map/")
        require(field and field != before["map"],
                "Expected a different map")
        expected.update(map=field, starts=after["starts"])
    else:
        require(action in ("again", "chapter"), f"Unknown variation {action}")
    require(after == expected, f"Rematch {action} lost the setup: {before} -> {after}")
