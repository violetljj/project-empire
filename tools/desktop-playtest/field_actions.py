"""Addressed-window line orders, their actual recipients, and their facing."""
import math
import time

from receipts import commands_since, entities, require


def expected_facing(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    return round(math.degrees(math.atan2(dx, -dy)) * 1000) % 360000


def check_order(before, after, selected, ends):
    moves = [cmd for cmd in commands_since(before, after) if cmd["type"] == "move"]
    require(len(moves) == 1, f"Expected one line move, got {moves}")
    order = moves[0]
    require(sorted(order["entityIds"]) == sorted(selected), f"Wrong recipients: {order}")
    require(order.get("lineEnd") and order.get("facingMilliDeg") is not None, f"Not a line: {order}")
    for field, preview in zip(("target", "lineEnd"), ends):
        actual = order[field]
        require(all(abs(actual[k] - coord * 1000) <= 1 for k, coord in zip(("x", "y"), preview)),
                f"Preview {ends} and order differ: {order}")
    desired = expected_facing(*ends)
    require(abs((order["facingMilliDeg"] - desired + 180000) % 360000 - 180000) <= 2,
            f"Wrong normal: {order}, desired {desired}")
    initial, current = entities(before), entities(after)
    shifted = {key: [current[key][axis] - initial[key][axis] for axis in ("x", "y")] for key in selected}
    require(all(math.hypot(*delta) > 250 for delta in shifted.values()), f"Unmoved recipient: {shifted}")
    return {"order": order, "displacements": shifted}


def check_tactics(game, selected, before):
    """A diagonal to a distant option crosses the neighbouring menu trigger."""
    orders = []
    for key, value in (("stance", "stand_ground"), ("stance", "no_attack"),
                       ("formation", "staggered")):
        trigger, target = f"tactics/{key}s", f"{key}/{value}"
        dock = game.ui(lambda f: trigger in f["at"], f"Missing {trigger}")["at"][trigger][:2]
        game.send("hover", *dock)
        fan = game.ui(lambda f: target in f["at"], f"Missing {target}")
        goal = fan["at"][target][:2]
        for step in range(1, 16):
            game.send("hover", *(round(a + (b - a) * step / 15) for a, b in zip(dock, goal)))
            time.sleep(.027)
        time.sleep(.22)
        game.screenshot(f"field-{value}")
        aimed = game.press(target, 3)
        require(aimed["at"][target][:2] == goal, f"{target} shifted during hover")
        time.sleep(.45)
        after = game.save()
        sent = commands_since(before, after)
        require(len(sent) == 1 and sent[0]["type"] == f"set_{key}" and sent[0][key] == value
                and sorted(sent[0]["entityIds"]) == sorted(selected), f"Wrong {target} order: {sent}")
        roster = entities(after)
        require(all(roster[i][key] == value for i in selected), f"{target} not applied")
        orders.append(sent[0])
        before = after
    return orders


def field(game):
    game.launch(extra_env=["EMPIRE_PROBE_UI=1"])
    game.start("blackwood_pass", 1000)
    initial = game.save()
    selected = game.drag((413, 214, 915, 465))
    expected = [key for key, entity in entities(initial).items() if entity["def_id"] == "militia"]
    require(len(expected) == 2 and sorted(selected) == sorted(expected), f"Unexpected infantry {selected} vs {expected}")
    time.sleep(.3)
    game.screenshot("field-selected")
    start, end = (732, 340), (814, 385)

    def preview(a, b):
        game.press("target/deploy_line")
        time.sleep(.24)
        game.send("click", *a)
        time.sleep(.12)
        game.send("hover", *b)
        return game.sample(lambda v: v["line"], "Missing two-point preview", frame=True)["line"]

    outbound = preview(start, end)
    game.screenshot("field-aim")
    game.send("key", "ESC")
    game.sample(lambda v: not v["line"] and v["selected"] == selected, "Escape failed to cancel", frame=True)
    cancelled = game.save()
    require(not commands_since(initial, cancelled), "Cancellation submitted a command")
    returned = preview(end, start)
    require(abs((expected_facing(*outbound) - expected_facing(*returned)) % 360000 - 180000) <= 2,
            f"Reversing the endpoints did not reverse the facing: {outbound}, {returned}")
    game.send("click", *start)
    game.sample(lambda v: (v["echo"] or {}).get("kind") == "Move" and not v["line"],
                "No released order", frame=True)
    time.sleep(.85)
    moved = game.save()
    receipt = check_order(cancelled, moved, selected, returned)
    game.screenshot("field-march")
    tactics = check_tactics(game, selected, moved)
    return dict(detail=f"militia {selected}, cancel, reverse, deploy, hold, cease fire, stagger",
                preview=returned, tactics=tactics, **receipt)


def interrupt(game):
    """Addressed WM_ACTIVATEAPP probes, not a desktop-wide Alt+Tab."""
    import json
    import win32

    game.launch()
    game.start("blackwood_pass", 1000)
    initial = game.save()
    selected = game.drag((413, 214, 915, 465))
    militia = [key for key, row in entities(initial).items() if row["def_id"] == "militia"]
    require(len(militia) == 2 and sorted(selected) == sorted(militia), f"Wrong group: {selected}")
    start, end, map_center = (732, 340), (814, 385), (1135, 624)
    proof = game.report.setdefault("activation", {})
    frames = []

    def wait(label, condition):
        def read():
            for line in game.lines():
                if line.startswith("EMPIRE_INPUT_FRAME "):
                    frames.append(json.loads(line.split(" ", 1)[1]))
            for i, sample in enumerate(frames):
                if condition(sample):
                    del frames[:i + 1]
                    proof[label] = sample
                    return sample
        return game.wait(f"Missing activation edge: {label}", read)

    def activate(active):
        # Sent only to this run's verified probe window; -1 is not a peer
        # thread id. No system cursor, desktop focus or keyboard injection.
        win32._message(game.owned(), 0x001C, int(active), -1)

    def hold(button, a, b):
        down, _, keys = win32.BUTTONS[button]
        hwnd = game.owned()
        win32.hover(hwnd, *a)
        win32._message(hwnd, down, keys, win32._point(hwnd, *a))
        time.sleep(.12)
        win32._message(hwnd, win32.WM_MOUSEMOVE, keys, win32._point(hwnd, *b))

    def release(button, point):
        _, up, _ = win32.BUTTONS[button]
        hwnd = game.owned()
        win32._message(hwnd, up, 0, win32._point(hwnd, *point))

    def arrow(message, flags):
        vk = win32._KEYS["RIGHT"]
        scan = win32._scan_code(vk, 4) & 255
        win32._message(game.owned(), message, vk, 1 | (scan << 16) | (1 << 24) | flags)

    hold("right", start, end)
    locked = wait("aim", lambda f: f["active"] and f["line"])
    game.screenshot("before-loss")
    activate(False)
    wait("lost", lambda f: f["active"] is False and not f["line"])
    release("right", end)
    # All of these would change the real map, camera or selection if accepted.
    win32.click(game.owned(), *end, button="right")
    win32.click(game.owned(), *map_center)
    win32.click(game.owned(), *map_center, button="right")
    win32.wheel(game.owned(), *end, 1)
    win32.hover(game.owned(), 1279, 310)
    arrow(0x0100, 0)
    try:
        time.sleep(.25)
        game.screenshot("inactive")
        activate(True)
        wait("returned", lambda f: f["active"] is True)
        arrow(0x0100, 1 << 30)  # WM_KEYDOWN with previous-state (repeat) bit
        time.sleep(.32)
    finally:
        arrow(0x0101, 3 << 30)
    # A second interruption comes back before button-up and may even
    # arrive in one render frame. It must still break the box.
    hold("left", (695, 300), end)
    wait("box", lambda f: f["box"] and f["active"])
    activate(False)
    activate(True)
    wait("box-lost", lambda f: f["active"] is False and not f["box"])
    wait("box-returned", lambda f: f["active"] is True)
    release("left", end)
    time.sleep(.26)
    cancelled = game.save()
    blocked = commands_since(initial, cancelled)
    proof["blockedCommands"] = blocked
    require(not blocked, f"Posted an inactive order: {blocked}")
    hold("right", start, end)
    renewed = wait("renewed", lambda f: f["active"] and f["line"])
    game.screenshot("renewed-gesture")
    release("right", end)
    wait("placed", lambda f: (f["echo"] or {}).get("kind") == "Move" and not f["line"])
    time.sleep(.85)
    moved = game.save()
    proof["receipt"] = check_order(cancelled, moved, selected, renewed["line"])
    for label in ("lost", "returned", "box", "box-lost", "box-returned", "renewed"):
        row = proof[label]
        require(row["selected"] == selected, f"{label} changed selection: {row}")
        require(locked["camera"] == row["camera"] and locked["zoom"] == row["zoom"],
                f"{label} changed the camera: {row}")
    require(locked["line"] == renewed["line"], "The ground under the cursor changed")
    # A positive control: exactly the same minimap input works after return.
    win32.click(game.owned(), *map_center)
    wait("jump", lambda f: f["camera"] and math.dist(f["camera"], locked["camera"]) > 4)
    game.screenshot("accepted-jump")
    win32.key(game.owned(), "BACKSPACE")
    wait("home", lambda f: f["camera"] and math.dist(f["camera"], locked["camera"]) < .05)
    require(not commands_since(moved, game.save()), "Camera jump issued a military order")
    game.screenshot("accepted-return")
    return proof
