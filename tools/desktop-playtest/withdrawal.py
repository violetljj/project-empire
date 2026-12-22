"""Restore a real withdrawal, then recover the discarded relief order.

node tools/job-lock/cli.mjs run --name convoy-restore --resource gpu -- python -B tools/desktop-playtest/withdrawal.py
"""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time
from uuid import uuid4
import zlib

from session import ROOT, Session
from archive import _confirm_return, _selection
from expedition import districts, land
from provenance import capture, identity, reconcile, sha
from receipts import commands_since, entities, read_quick, require, saved_state
import runtime


def _snapshot(game, manual=False):
    try:
        import msgpack
    except ImportError:
        from pip._vendor import msgpack

    def unpack(b):
        return msgpack.unpackb(b, raw=False, strict_map_key=False, use_list=False)

    for path in (game.profile / "ProjectEmpire" / "saves").glob("*.empiresave"):
        data = path.read_bytes()
        length = struct.unpack_from("<I", data, 10)[0]
        slot = unpack(data[14:14 + length])["summary"]["slot"]
        if (slot.startswith("manual-") if manual else slot == "quick"):
            engine = read_quick(data, slot)
            image = unpack(zlib.decompress(data[14 + length:]))
            return dict(engine=engine, watch=image["watch"], sha256=hashlib.sha256(data).hexdigest())


def _waypoint(snapshot, guards):
    engine = snapshot["engine"]
    trial = land(engine)["trial"]
    require(trial["path"] == "road", "不是护商分支")
    soldiers = entities(engine)
    party = districts(engine)["west"]["participants"]
    return dict(state=saved_state(engine), held=trial["held"], watch=snapshot["watch"],
                present=sorted(set(guards).intersection(party)),
                positions=[[soldiers[i]["x"], soldiers[i]["y"]] for i in guards])


def _check_reset(game, last_frame):
    def reset():
        v = _selection(game)
        if v.get("frame", -1) <= last_frame or not v.get("camera"):
            return None
        if any(v.get(key) for key in ("selected", "echo", "line", "build", "box")):
            return None
        return v["camera"]
    return game.wait("还留有旧选中、指令或拖动预览", reset)


def withdrawal(game, proof):
    game.launch()
    game.start("blackwood_pass", 1207)
    initial_camera = game.wait("主城镜头未落定", lambda: _selection(game).get("camera"))
    game.press("site/1")
    time.sleep(.55)
    begin = game.save()
    roster = entities(begin)
    carts = [i for i, e in roster.items() if e["def_id"] == "trade_cart"]
    guards = sorted(i for i, e in roster.items() if e["def_id"] == "spearman" and e["x"] < 31000)
    require(len(carts) == 1 and len(guards) == 2, "需要一辆商车和两名西驿守军")
    game.send("click", 640, 377)
    require(game.sample(lambda v: v["selected"], "未选中商车", frame=True)["selected"] == carts,
            "选错商车")
    game.send("click", 517, 327, button="right")
    for _ in range(2):
        game.send("key", "]")
        time.sleep(.15)
    game.sample(lambda f: f["tick"] > 350, "未能起运", timeout=12)
    require(sorted(game.drag((563, 152, 724, 273))) == guards, "护卫框选错误")

    def march(x, y, expected):
        game.send("click", x, y, button="right")
        game.sample(lambda f: (f["echo"] or {}).get("kind") == "Move" and sorted(f["selected"]) == guards,
                    "错误的护卫受令者", frame=True)
        game.ui(lambda f: expected in f["goal"], expected, timeout=18)

    march(639, 349, "护商累计")
    time.sleep(.85)
    active = game.save()
    require(set(guards) <= set(districts(active)["west"]["participants"]), "守军未抵驿")
    trades = [c for c in commands_since(begin, active) if c["type"] == "trade"]
    require(len(trades) == 1 and list(trades[0]["entityIds"]) == carts, "商车指令缺失或重复")
    proof.update(cart=carts[0], guards=guards, tradeTarget=trades[0]["targetMarketId"])

    # Pause mid-march, after the objective has stopped accruing credit.
    march(342, 320, "西驿缺守，护商暂停")
    time.sleep(.34)
    first = game.pause(True)
    game.save()
    quick = _snapshot(game)
    retreat = proof["retreat"] = _waypoint(quick, guards)
    require(retreat["watch"]["stopped"] is not None and retreat["watch"]["score"]["stops"] == 1,
            "存档中没有首次中断")
    require(retreat["state"][0] == first["tick"] and first["speed"] == 4, "撤军时间不符")
    game.screenshot("in-motion")
    game.pause(False)
    game.sample(lambda f: f["tick"] > first["tick"] + 320, "未能撤离", timeout=14)
    march(639, 349, "护商累计")
    time.sleep(.85)
    second = game.pause(True)

    # A new manual save independently witnesses the exact state we expect
    # to recover with Undo. No slot files are replaced by this script.
    game.press("btn-game-menu")
    game.press("menu/save")
    game.press("archive/new")
    manual = game.wait("手动档未落盘", lambda: _snapshot(game, manual=True), timeout=12)
    relief = proof["relief"] = _waypoint(manual, guards)
    require(_snapshot(game)["sha256"] == quick["sha256"], "新建手动档覆盖了 F5")
    require(relief["state"][0] == second["tick"] and relief["held"] > retreat["held"]
            and relief["present"] == guards and relief["watch"]["score"]["recoveries"] == 1,
            "守军没有重新到位")
    game.ui(lambda v: all(v["at"].get("archive/" + key, [0, 0, False])[2]
                          for key in ("manual", "quick")), "新建存档后没有同时显示两份档案")
    game.screenshot("manual-and-quick")
    game.press("archive/close")
    game.press("menu/resume")
    game.ui(lambda f: "护商累计" in f["goal"] and f["paused"], "菜单返回后非原状态")
    prior = _selection(game)
    require(sorted(prior["selected"]) == guards, "F8 前已丢选中")

    game.send("key", "F8")
    game.sample(lambda f: f["paused"] and f["tick"] == first["tick"] and f["speed"] == 4,
                "F8 没有精确回到撤军点")
    game.ui(lambda f: "西驿缺守，护商暂停" in f["goal"], "仍显示旧的商路状态")
    home = _check_reset(game, prior["frame"])
    require(math.dist(prior["camera"], home) > 4 and math.dist(initial_camera, home) < .1,
            "读档没有从岗哨切回主城视角")
    proof.update(initialCamera=initial_camera, postCamera=prior["camera"], resetCamera=home)
    game.save()
    loaded = proof["loaded"] = _waypoint(_snapshot(game), guards)
    require(loaded == retreat, "读回时世界、驻军、护商计时或暂停账本不符")
    game.screenshot("withdrawal-reloaded")

    # Let the original retreat run without any new command. A stale return
    # order, resumed timer or duplicated suspension will fail this section.
    game.pause(False)
    game.sample(lambda f: f["tick"] > first["tick"] + 350, "重载后战局未推进", timeout=14)
    game.pause(True)
    game.save()
    abandoned = _snapshot(game)
    midway = proof["midway"] = _waypoint(abandoned, guards)
    post = retreat["watch"]["post"]
    require(all(math.dist(post, q) > math.dist(post, p) + 500
                for p, q in zip(retreat["positions"], midway["positions"])),
            "读档后两名守军未持续远离岗哨")
    require(midway["held"] == retreat["held"]
            and not commands_since(quick["engine"], abandoned["engine"]), "途中混入旧的返程或商路进度")
    # Preserve the early position witness. Leaving a six-tile capture circle
    # can take longer than 350 ticks on a slow formation or an indirect path.
    if midway["present"]:
        game.pause(False)
        game.sample(lambda f: f["tick"] > first["tick"] + 1000, "撤军遇阻", timeout=18)
        game.pause(True)
        game.save()
        abandoned = _snapshot(game)
    away = proof["away"] = _waypoint(abandoned, guards)
    require(not away["present"], "两名守军未撤出岗哨驻守范围")
    require(away["held"] == retreat["held"] and not commands_since(quick["engine"], abandoned["engine"]),
            "混入旧的返程或商路进度")
    score = away["watch"]["score"]
    require(score["stops"] == 1 and score["recoveries"] == 0
            and score["idle"] - retreat["watch"]["score"]["idle"] == away["state"][0] - retreat["state"][0],
            "重载丢失、重复计算或缩短了中断")

    _confirm_return(game)
    game.sample(lambda f: f["paused"] and f["tick"] == second["tick"] and f["speed"] == 4,
                "撤销后不是原来守住的分支")
    game.ui(lambda f: "护商累计" in f["goal"], "撤销后商路仍显示中断")
    game.save()
    resumed = _snapshot(game)
    proof["returned"] = _waypoint(resumed, guards)
    require(proof["returned"] == relief, "撤销没有恢复独立手动档记录的世界和账本")
    orders = [c for c in commands_since(quick["engine"], resumed["engine"]) if c["type"] == "move"]
    require(len(orders) == 1 and sorted(orders[0]["entityIds"]) == guards, "返程受令者或次数不符")
    require(_snapshot(game, manual=True)["sha256"] == manual["sha256"], "F5 或撤销修改了手动档")
    proof["manualSha256"] = manual["sha256"]
    game.screenshot("relief-returned")


def main():
    folder = ROOT / "tmp" / "desktop-playtest" / uuid4().hex
    folder.mkdir(parents=True)
    print(folder.relative_to(ROOT).as_posix(), flush=True)
    main_root = runtime.primary_checkout()
    assets = runtime.asset_root(main_root, os.environ)
    exe = Path(os.environ.get("EMPIRE_PROBE_EXE", main_root / "target/debug/empire-client.exe")).resolve()
    scan = capture(assets, exe)
    inputs = dict(scene="withdrawal", map="blackwood_pass", mapId="hearthford_relief",
                  seed=1207, script=sha(Path(__file__)))
    report = dict(started=datetime.now(timezone.utc).isoformat(), identity=identity(scan, "fresh", inputs),
                  proof={}, passed=False)
    game = Session(folder, report, "challenge")
    try:
        try:
            withdrawal(game, report["proof"])
            require(report["binarySha256"] == report["identity"]["exeSha256"], "验收中途切换了程序")
        except Exception as error:
            report["failure"] = type(error).__name__
            if game.game:
                game.screenshot("failure")
            raise
        finally:
            game.close()
        report["passed"] = True
    finally:
        reconcile(scan, capture(assets, exe))
        report["tree"] = {k: scan.get(k) for k in ("sourceSha256", "assetsSha256", "end")}
        report.update(finished=datetime.now(timezone.utc).isoformat(), freshness=scan["freshness"])
        report["logs"] = {k: Path(v).parent.name for k, v in report.get("logs", {}).items()}
        (folder / "withdrawal.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf8")


if __name__ == "__main__":
    main()
