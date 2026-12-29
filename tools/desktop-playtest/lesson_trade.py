"""Play the guided Blackwood opening through its first paid crossing.

No fixture or map oracle: only aim at visible controls, the guide's camera
targets and the hovered station. Read the player's saves to verify effects.
"""
from concurrent.futures import ThreadPoolExecutor
import time

from lesson import lesson
from receipts import commands_since, entities, require, saved_state


def _chord(game, *keys):
    import win32

    modifiers, key = keys[:-1], keys[-1]
    hwnd = game.owned()
    # Hold the modifiers on our private HWND only. win32.key releases each
    # modifier in a finally block, even if checking the foreground key fails.
    with ThreadPoolExecutor(max_workers=len(modifiers)) as pool:
        held = [pool.submit(win32.key, hwnd, name, 600) for name in modifiers]
        time.sleep(.2)
        require(game.owned() == hwnd, "Input target changed during chord")
        game.send("key", key)
        for result in held:
            result.result(timeout=2)


def _aim(game, control="guide-focus"):
    game.press(control)
    time.sleep(.75)  # camera easing, not proof of the target


def _select(game, unit):
    game.sample(lambda f: f["selected"] == [unit], f"Expected only #{unit}", frame=True)


def _turn(game, key, count):
    for _ in range(count):
        game.send("key", key)
        time.sleep(.16)


def _one(image, kind):
    keys = [i for i, e in entities(image).items() if e["def_id"] == kind and e["hp"] > 0]
    require(len(keys) == 1, f"Expected one living {kind}: {keys}")
    return keys[0]


def _order(before, after, kind):
    orders = commands_since(before, after)
    require(len(orders) == 1 and orders[0]["type"] == kind, f"Expected a single {kind}: {orders}")
    return orders[0]


def _advance(game):
    game.pause(True)
    game.press("guide-path")
    game.ui(lambda f: "/ 3" in f["step"] and "市场" in f["title"], "No trade branch")
    choice = game.save()
    center = _one(choice, "town_center")
    _aim(game)
    game.send("click", 640, 330)
    _select(game, center)
    require(saved_state(game.save()) == saved_state(choice), "Inspecting town modified the match")
    game.pause(False)
    game.press("guide-focus")
    frame = game.ui(lambda f: any(k.startswith("advance/") and v[2] for k, v in f["at"].items()),
                    "No available age choice")
    choices = [k for k, v in frame["at"].items()
               if k.startswith(f"advance/{center}/") and not k.endswith("/landmark") and v[2]]
    require(len(choices) == 1, f"Unexpected first age options: {choices}")
    game.screenshot("trade-chooser")
    game.press(choices[0])
    _turn(game, "]", 3)
    # A queued upgrade alone is not sufficient. Observe the age and enough
    # wood for the actual build action in this opening.
    game.ui(lambda f: f["title"] in ("开一条商街", "筹建市场"), "Market not unlocked", timeout=40)
    after = game.save()
    require(_order(choice, after, "advance_age")["buildingId"] == center, "Wrong town center")
    require(after["world"]["players"][0]["age"] == "feudal", "Age never completed")
    return choice, after


def _market(game, before):
    _aim(game, "btn-center-tc")
    game.send("click", 898, 400)
    frame = game.ui(lambda f: "page/eco" in f["at"] or "build/market" in f["at"],
                    "No economic tools")
    if "build/market" not in frame["at"]:
        game.press("page/eco")
    game.press("build/market", timeout=20)
    # A fixed open lot in this lesson's starting town, not a shortcut to a
    # hidden trade post. Placement must be legal and actually completed.
    # At village framing the old pixel lands on the lumber camp apron.
    lot = (440, 431)
    game.send("hover", *lot)
    game.sample(lambda f: f.get("build") == "market" and f["legal"], "No market lot", frame=True)
    game.send("click", *lot)
    game.ui(lambda f: "施工" in f["title"] or "备一辆" in f["title"], "No construction")
    game.screenshot("trade-site")
    game.ui(lambda f: "备一辆" in f["title"], "Market not completed", timeout=36)
    built = game.save()
    require(_order(before, built, "build")["buildingDefId"] == "market", "Not a market")
    market = _one(built, "market")
    require(entities(built)[market]["is_complete"], "Foundation mistaken for a market")
    _aim(game)
    game.send("click", 640, 340)
    _select(game, market)
    game.press(f"train/{market}/trade_cart", timeout=22)
    game.ui(lambda f: "商驿" in f["title"], "No scouting prompt after training", timeout=25)
    ready = game.save()
    cart = _one(ready, "trade_cart")
    wagon = entities(ready)[cart]
    # The guide may notice the cart on its short walk out of the market.
    # Do not use an idle-unit shortcut until that same cart has really stopped.
    if wagon["action"] == "moving" and wagon["trade_leg"] is None:
        game.sample(lambda f: f["tick"] >= ready["world"]["tick"] + 80,
                    "No progress on the market exit", timeout=6)
        ready = game.save()
    require(_one(ready, "trade_cart") == cart and entities(ready)[cart]["action"] == "idle",
            f"Expected an idle cart #{cart}")
    order = _order(built, ready, "train")
    require((order["buildingId"], order["unitDefId"], order.get("count", 1)) ==
            (market, "trade_cart", 1), f"Wrong order: {order}")
    return ready, market, cart


def _expedition(game, ready, militia, cart):
    squad = sorted([militia, _one(ready, "scout_cavalry")])
    _chord(game, "CTRL", "SHIFT", "A")
    game.sample(lambda f: sorted(f["selected"]) == squad, f"Expected escort party {squad}", frame=True)
    waypoints = []
    for index in range(4):
        frame = game.ui(lambda f: "guide-focus" in f["at"])
        if "派车" in frame["title"]:
            break
        require("商驿" in frame["title"] and "待查" in frame["reason"], "Missing fog boundary")
        _aim(game)
        game.screenshot(f"trade-frontier-{index}")
        game.send("click", 640, 354, button="right")
        try:
            game.ui(lambda f: "派车" in f["title"], "Still scouting", timeout=3.5)
        except TimeoutError:
            pass  # Another visible waypoint is allowed, not a known-map fallback.
        visited = game.save()
        order = _order(ready, visited, "move")
        require(sorted(order["entityIds"]) == squad, f"Wrong scout party: {order}")
        require(order["target"] not in waypoints, "Guidance returned to a blocked location")
        waypoints.append(order["target"])
        ready = visited
    game.ui(lambda f: "派车" in f["title"], "Could not discover a trade post")
    game.pause(True)
    _chord(game, "ALT", "1")
    _select(game, cart)
    _aim(game)
    game.send("hover", 640, 342)
    station = game.sample(lambda f: f.get("hover") and f["selected"] == [cart],
                          "No visible trade destination", frame=True)["hover"]
    require(waypoints and not commands_since(ready, game.save()), "Guide issued an order")
    game.screenshot("trade-station")
    _turn(game, "[", 2)
    game.pause(False)
    game.send("click", 640, 342, button="right")
    game.ui(lambda f: "3 / 3" in f["step"], "No active trade route")
    sent = game.save()
    route = _order(ready, sent, "trade")
    require(list(route["entityIds"]) == [cart] and route["targetMarketId"] == station,
            f"Unexpected trade order: {route}")
    return sent, station, waypoints


def _watch(image, cart, market, station):
    wagon = entities(image).get(cart)
    require(wagon and wagon["def_id"] == "trade_cart" and wagon["hp"] > 0 and
            wagon["action"] == "trading" and wagon["trade_home_market_id"] == market and
            wagon["trade_remote_market_id"] == station, "Cart left the selected route")
    paid = image["world"]["analytics"]["players"][0]["tradeGoldEarned"]
    return dict(tick=image["world"]["tick"], paid=paid, cargo=wagon["trade_gold_carried"],
                leg=wagon["trade_leg"])


def verify_delivery(sent, loaded, delivered, *, cart, market, station):
    # The cart can carry the same amount as a previously delivered load.
    # Require three distinct observations, not a wallet delta or an order echo.
    first, cargo, now = [_watch(frame, cart, market, station)
                         for frame in (sent, loaded, delivered)]
    require(first["tick"] < cargo["tick"] < now["tick"], "Out-of-order samples")
    require(first["paid"] == first["cargo"] == 0 and first["leg"] == "to_remote",
            "Premature credit or cargo")
    require(cargo["leg"] == "to_home" and cargo["cargo"] > 0 and not cargo["paid"],
            "Returning is not delivery")
    require(not now["cargo"] and now["leg"] == "to_remote" and now["paid"] == cargo["cargo"],
            f"Missing actual unloading: {cargo} → {now}")
    return dict(dispatch=first, loaded=cargo, payment=now)


def _delivery(game, sent, cart, market, station):
    loaded = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        time.sleep(.18)
        image = game.save()
        now = _watch(image, cart, market, station)
        if not loaded and now["cargo"]:
            loaded = image
            game.screenshot("trade-loaded")
        if now["paid"]:
            require(loaded is not None, "Payment without observed cargo")
            receipt = verify_delivery(sent, loaded, image, cart=cart, market=market, station=station)
            break
    else:
        raise AssertionError("Trade route did not deliver")
    paid = game.ui(lambda f: f.get("earned"), "No payment drawn on the trade route")
    require(paid["earned"] == f'+{now["paid"]}' and not paid["direction"],
            "Receipt must show the unloaded amount without an explanation")
    game.screenshot("trade-paid")
    game.press("guide-more")
    message = game.ui(lambda f: "归来" in f["title"] and f["direction"], "No receipt details")
    require("跨了区" in message["direction"] and f'{now["paid"]}金' in message["direction"],
            "Guide did not acknowledge the paid crossing")
    game.press("guide-skip")
    game.ui(lambda f: "guide-path" not in f["at"] and "guide-skip" not in f["at"],
            "Trade objective did not exit")
    game.sample(lambda v: v["tick"] >= now["tick"] + 100 and not v["paused"],
                "Game did not continue")
    after = game.save()
    require(not commands_since(sent, after), "Unexpected orders during the crossing")
    return dict(continued=after["world"]["tick"], **receipt)


def lesson_trade(game):
    opening = lesson(game, prefix="trade-opening")["receipt"]
    choice, advanced = _advance(game)
    ready, market, cart = _market(game, advanced)
    sent, post, waypoints = _expedition(game, ready, opening["militia"], cart)
    crossing = _delivery(game, sent, cart, market, post)
    receipt = dict(opening=opening, market=market, cart=cart, post=post, waypoints=waypoints,
                   orders=commands_since(choice, sent), **crossing)
    return dict(detail=f'7/7 · #{cart} → #{post} · +{crossing["payment"]["paid"]} gold',
                receipt=receipt)
