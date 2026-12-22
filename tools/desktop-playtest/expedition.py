"""Real market and diplomacy paths, held to visible receipts and save data."""
import time
from receipts import require, entities, commands_since


def land(engine):
    return engine["world"]["territory"]


def districts(engine):
    return {r["id"]: r for r in land(engine)["regions"]}


def verify_exchange(stakes, before, after):
    printed = dict(stakes)
    require(len(stakes) == len(printed) == 2 and set(printed) == {"gain", "loss"},
            f"Expected two distinct named sides, got {stakes}")
    for key, heading, label, forbidden in (("gain", "我方获得", "东岸关口", "西岸林地"),
                                           ("loss", "我方让出", "西岸林地", "东岸关口")):
        require(heading in printed[key] and label in printed[key] and forbidden not in printed[key],
                f"Exchange presented on wrong side: {printed[key]}")
    replies = [c for c in commands_since(before, after) if c["type"] == "respond_terms"]
    require(len(replies) == 1 and replies[0]["offerId"] == 1 and replies[0]["accept"] is True,
            f"Wrong or duplicate reply: {replies}")
    for name, old, new in (("west_bank", 0, 1), ("east_gate", 1, 0)):
        first, last = districts(before)[name], districts(after)[name]
        require((first["owner"], first["controller"]) == (old, new)
                and (last["owner"], last["controller"]) == (new, new),
                f"Wrong deed transfer: {name}, {first} -> {last}")
    return dict(offerId=1, before=before["world"]["tick"], signed=after["world"]["tick"], displayed=printed)


def treaty(game):
    game.launch()
    game.start("border_war", 1000)
    game.send("key", "]")
    game.press("terms", timeout=30)
    wire = game.ui(lambda v: v["treaty"], "Visible reply has no named exchange")
    before = game.save()
    game.screenshot("exchange-open")
    game.press("accept")
    game.ui(lambda v: not v["treaty"] and "terms" not in v["at"], "The accepted letter did not close")
    after = game.save()
    proof = verify_exchange(wire["treaty"], before, after)
    game.screenshot("exchange-signed")
    return dict(detail="offer 1 · gained East Gate / ceded West Bank", receipt=proof)


def verify_escort(begin, sent, active, unguarded, stalled, restored, cart, expected_guards):
    trade = [cmd for cmd in commands_since(begin, sent) if cmd["type"]=="trade"]
    require(len(trade) == 1 and list(trade[0]["entityIds"]) == [cart],
            f"Expected one actual trade order for {cart}, got {trade}")
    wagon=entities(sent)[cart]
    require(wagon["action"] == "trading" and wagon["trade_remote_market_id"] == trade[0]["targetMarketId"],
            "Cart not trading with the selected market")
    require(land(sent)["trial"]["path"] == "opening", "An unguarded wagon triggered the route")
    for frame in [active,restored]:
        require(set(districts(frame)["west"]["participants"]).issuperset(expected_guards),
                "West post did not receive the troops")
        require(land(frame)["trial"]["path"] == "road","A different choice was recorded")
    for frame in [unguarded,stalled]:
        post = districts(frame)["west"]
        require(not post["participants"], f"The escort has not left the post: {post}")
    progress = [land(f)["trial"]["held"] for f in (sent,active,unguarded,stalled,restored)]
    require(0 == progress[0] < progress[1] <= progress[2] == progress[3] < progress[4],
            f"Guarded timer did not pause and resume: {progress}")
    return dict(cart=cart, market=trade[0]["targetMarketId"], guards=expected_guards,
                ticks=[f["world"]["tick"] for f in (sent,active,unguarded,stalled,restored)], guarded=progress)


def escort(game):
    game.launch()
    game.start("blackwood_pass",1207)
    game.press("site/1")
    time.sleep(.55)
    begin = game.save()
    start=entities(begin)
    carts = [i for i,e in start.items() if e["def_id"] == "trade_cart"]
    guards = sorted(i for i,e in start.items() if e["def_id"]=="spearman" and e["x"]<31000)
    require(len(carts)==1 and len(guards)==2, "Expected a single west convoy and two escorts")
    game.screenshot("convoy")
    game.send("click",640,377)
    selected = game.sample(lambda v:v["selected"], "Missed the wagon", frame=True)
    require(selected["selected"]==carts, f"Wrong trade selection: {selected}")
    game.send("click",517,327,button="right")
    for _ in range(2):
        game.send("key","]")
        time.sleep(.15)
    game.sample(lambda f:f["tick"]>350,"Trade did not advance",timeout=12)
    sent = game.save()
    escort_ids = game.drag((563,152,724,273))
    require(sorted(escort_ids)==guards,f"Wrong escort: {escort_ids} vs {guards}")

    def march(x,y):
        game.send("click", x,y,button="right")
        game.sample(lambda f: (f["echo"] or {}).get("kind")=="Move" and sorted(f["selected"])==guards,
                    "Wrong march recipients", frame=True)
    march(639,349)
    game.ui(lambda f:"护商累计" in f["goal"], "Active route never appeared",timeout=20)
    time.sleep(.9)
    active = game.save()
    game.screenshot("convoy-protected")
    march(342,320)
    game.ui(lambda f: "西驿缺守，护商暂停" in f["goal"], "Missing unguarded warning", timeout=12)
    # The order suspends the timer at once, but bodies take several game
    # seconds to leave the six-tile circle. Check the actual evacuation.
    departure = game.sample(lambda f:True, "Missing withdrawal tick")["tick"]
    game.sample(lambda f:f["tick"] >= departure + 320, "Escort did not march",timeout=12)
    away = game.save()
    game.screenshot("convoy-break")
    time.sleep(.9)
    stalled = game.save()
    march(639,349)
    game.ui(lambda f:"护商累计" in f["goal"], "The route did not recover",timeout=12)
    time.sleep(.85)
    restored = game.save()
    proof=verify_escort(begin,sent,active,away,stalled,restored,carts[0],guards)
    game.send("key","]")
    end = game.sample(lambda f: f["matchEnded"], "No victory at the end of the escort",timeout=26)
    win = end["outcome"]
    require(win["result"]=="victory" and win["reason"]=="challenge", f"Unexpected verdict: {end}")
    result = game.ui(lambda f:f["result"]=="胜利" and f.get("chronicle"),"Verdict missing on screen")
    summary = result["chronicle"]
    require("90 / 90 秒" in summary["reason"] and "护商暂停" in str(summary["rows"])
            and "守军到位" in str(summary["rows"]), f"Lost the convoy break or recovery: {summary}")
    cells = ["".join(c.split()) for c in summary["scores"]]
    require(len(cells)==5 and "中断满1秒1次" in cells and "恢复护商1次" in cells
            and any(s.startswith("最长连续护商") for s in cells)
            and any(s.startswith("中断合计") and not s.endswith("00:00") for s in cells)
            and result["at"].get("match/chapter",[None,None,False])[2],
            f"Missing trial statistics or retry: {summary}")
    proof["summary"] = summary
    time.sleep(.45)
    game.screenshot("convoy-result")
    proof.update(outcome=win)
    return dict(detail=f"trade {carts} · escorted by {guards} · suspend, resume, win",receipt=proof)
