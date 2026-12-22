"""Play the seven-step lesson with physical input. Check effects, not clicks."""
import re
import time
from receipts import require, commands_since, entities, resources

MARCH_MILLI = 500


def displacement(trained, end, unit_id):
    before, after = entities(trained)[unit_id], entities(end)[unit_id]
    return [after[key]-before[key] for key in ("x", "y")]


def moved_enough(delta):
    return sum(v*v for v in delta) >= MARCH_MILLI**2


def verify_lesson(start, camp, trained, end, selected, unit_id, sites):
    """Use stable entity IDs from the same quick-save lineage, not total counts."""
    new = entities(camp)
    for kind, site in sites.items():
        require(site not in entities(start) and new[site]["def_id"] == kind and new[site]["is_complete"],
                f"Missing completed {kind} #{site}")
    built = [c["buildingDefId"] for c in commands_since(start, camp) if c["type"] == "build"]
    require(built == list(sites), f"Unexpected construction sequence {built}")
    before = entities(trained)[unit_id]
    after = entities(end)[unit_id]
    require(unit_id not in new and before["def_id"] == "militia" and after["def_id"] == "militia",
            "Movement was not by the recruited militia")
    training = [cmd for cmd in commands_since(camp, trained) if cmd["type"] == "train"]
    require(len(training) == 1 and training[0]["buildingId"] == sites["barracks"],
            f"Training order sent to the wrong site: {training}")
    moves = [cmd for cmd in commands_since(trained, end) if cmd["type"] == "move"]
    require(len(moves) == 1 and unit_id in selected and sorted(moves[0]["entityIds"]) == sorted(selected),
            f"Wrong recipients: {selected}, {moves}")
    delta = displacement(trained, end, unit_id)
    require(moved_enough(delta), f"No effective march by #{unit_id}: {delta}")
    return {"sites": sites, "training": training[0], "militia":unit_id, "selected":selected,
            "deltaMilli":delta, "destination":moves[0]["target"], "endTick":end["world"]["tick"]}


def lesson(game, *, prefix="lesson"):
    game.launch()
    game.start("blackwood_pass",1000)
    stages = []
    start = game.save()

    def stage(n, title=None, timeout=12):
        wanted = re.compile(rf"\b{n}\s*/\s*7\b")
        snap = game.ui(lambda s: bool(wanted.search(s["step"])) and (not title or title in s["title"]),
                       f"Guide did not reach step {n}: {title}", timeout)
        if not stages or stages[-1]["number"] != n:
            stages.append({"number": n, "title": snap["title"]})
        return snap

    def place(kind,x,y):
        game.press("build/"+kind, timeout=25)
        game.send("hover",x,y)
        game.sample(lambda f: f.get("build")==kind and f["legal"], f"No legal preview for {kind}",frame=True)
        game.send("click",x,y)

    stage(1)
    game.screenshot(prefix + "-start")
    place("farm",809,283)
    stage(2)
    place("lumber_camp",470,280)
    stage(3)
    place("house",728,350)
    stage(4)
    game.screenshot(prefix + "-timber")
    gap=game.save()
    for _ in range(3):
        game.send("key","]")
        time.sleep(.16)
    game.press("page/mil")
    place("barracks",734,185)
    stage(5,timeout=35)
    camp=game.save()
    built={e["def_id"]:i for i,e in entities(camp).items() if i not in entities(start)}
    sites={k: built[k] for k in ("farm","lumber_camp","house","barracks")}
    game.send("click",727,167)
    stage(5,"征募")
    game.press(f"train/{sites['barracks']}/militia")
    stage(6,timeout=20)
    for _ in range(3):
        game.send("key","[")
        time.sleep(.16)
    trained=game.save()
    units=[i for i,e in entities(trained).items() if e["def_id"]=="militia"]
    require(len(units)==1,f"Expected one militia: {units}")
    game.press("guide-focus")
    time.sleep(.7)
    selected=game.drag((560,275,710,390))
    stage(6,"移动")
    game.screenshot(prefix + "-selected")
    game.send("click",897,350,button="right")
    stage(7)
    end=game.save()
    # The HUD confirms a moving recruit before it necessarily covers half a
    # tile. Allow one later observation, never another movement command.
    first_tick = end["world"]["tick"]
    if not moved_enough(displacement(trained, end, units[0])):
        game.sample(lambda frame: frame["tick"] >= first_tick + 12,
                    "Recruit stopped advancing", timeout=4)
        end = game.save()
    proof=verify_lesson(start,camp,trained,end,selected,units[0],sites)
    proof.update(stages=stages,woodAfterHouse=resources(gap)["wood"],firstMarchSample=first_tick)
    game.press("hegemony-chip")
    game.ui(lambda f:"hegemony-ledger" in f["at"],"Crown did not open victory criteria")
    game.screenshot(prefix + "-crown")
    game.press("hegemony-chip")
    next_goal=game.ui(lambda f:"hegemony-ledger" not in f["at"] and "/ 3" in f["step"] and f["title"],
                     "No independent objective after the guide")
    proof.update(next=next_goal["title"])
    game.screenshot(prefix + "-next")
    return dict(detail=f"7/7 · militia {units[0]} · {next_goal['title']}",receipt=proof)
