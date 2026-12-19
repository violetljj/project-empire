"""Verify the private client's v1 saves. Input echoes alone do not establish game effects."""
import struct
import zlib


def require(value, reason):
    if not value:
        raise AssertionError(reason)


def read_quick(data):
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
    if header["summary"]["slot"] != "quick":
        return None
    image = unpack(zlib.decompress(data[14+length:]))
    engine = image["engine"]
    require(header["summary"]["tick"] == engine["world"]["tick"], "Save tick mismatch")
    require(image["viewer"] == 0, "Expected human seat 0")
    return engine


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
