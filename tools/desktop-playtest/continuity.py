"""Real background launches, explicit GPU lease. No machine-wide changes or input injection.

Examples:
 node tools/job-lock/cli.mjs run --name handoff --resource gpu -- python -B tools/desktop-playtest/continuity.py handoff
 node tools/job-lock/cli.mjs run --name backends --resource gpu -- python -B tools/desktop-playtest/continuity.py backends
 node tools/job-lock/cli.mjs run --name screens --resource gpu -- python -B tools/desktop-playtest/continuity.py screens
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

from session import ROOT, Session
from lifetime import Lifetimes
from receipts import check_trade, entities, rematched, require, saved_state, session_spec
from preferences import frame_windows
from provenance import capture, identity, reconcile, sha
import runtime
import win32

sys.path.insert(0, str(ROOT / "tools" / "desktop-review"))
from field_counters import Counters


def distribution(values):
    data = sorted(values)
    if not data:
        return {"intervals":0}
    return {"intervals":len(data),"over33ms":sum(v>33333 for v in data),
            **{label:round(data[math.ceil(q*len(data))-1]/1000,3)
               for label,q in [("median",.5),("p95",.95),("p99",.99),("max",1)]}}


def present_intervals(log, start, end):
    for last, batch in frame_windows(log):
        t = last - sum(batch)
        for delta in batch:
            if start <= t and t + delta <= end:
                yield delta
            t += delta


def profile(folder, report, backend, adapter=None, quality=None, saved=None):
    # Explicit, sealed child environment. We do not clear any driver caches.
    game = Session(folder, report, "market")
    try:
        extra = ["EMPIRE_FRAME_US=1","EMPIRE_PROBE_FPS=1"]
        if quality:
            extra.append(f"EMPIRE_GRAPHICS={quality}")
        game.launch(clean_backend=backend, adapter=adapter, extra_env=extra, saved_quality=saved)
        report.update(pid=game.game["pid"], launchUs=game.game["createdUs"])
        # Keep the regular QA budget; time slow starts to completion instead
        # of discarding all their latency, visual and input measurements.
        game.start("market_street", 813, timeout=90)
        report["within30s"]=report["marketOpening"]["processToShotMs"] <= 30_000
        at=report["marketOpening"]["firstShotUs"]
        select_start=time.monotonic()
        game.send("click",632,305)
        selected=game.sample(lambda v:v["selected"], "No market",frame=True)["selected"]
        report["selectionReceiptMs"]=round(1000*(time.monotonic()-select_start),2)
        before = game.save()
        require(len(selected)==1 and entities(before)[selected[0]]["def_id"]=="market","Wrong market selected")
        game.send("click",599,648)
        game.sample(lambda v:v["tick"]>before["world"]["tick"]+2,"Trade did not advance")
        report["trade"]=check_trade(before,game.save())
        report["tradeMs"]=round((time.time_ns()//1000-report["launchUs"])/1000)
        start=time.time_ns()//1000
        boxes=[]
        for i in range(10):
            t = time.time_ns() // 1000
            release = game.send("drag",411,216,833-i*6,490-i*2)
            boxes.append([t,release])
        end=time.time_ns()//1000
        final=game.sample(lambda v:v["tick"]>0,"Time stopped")
        game.screenshot("drag")
        # Intervals arrive as a whole second at a time.
        game.sample(lambda v:v["tick"]>final["tick"]+26,"No post-drag frames")
        log=(game.run/"game.log").read_text(encoding="utf8",errors="replace")
        found=re.search(r'AdapterInfo \{ name: "([^"]+)".*?backend: (\w+)',log)
        require(found and found[2].lower()==backend,"Requested backend not selected")
        report.update(adapter=found[1],actualBackend=found[2],boxesUs=boxes,
                      startupPresentMs=distribution(present_intervals(log,report["launchUs"],at)),
                      dragPresentMs=distribution(present_intervals(log,start,end)))
        require(not adapter or adapter.casefold() in found[1].casefold(),
                f"Adapter mismatch: requested {adapter!r}, actually used {found[1]!r}")
        levels=re.findall(r"graphics quality: (\w+)",log)
        device=re.search(r'device_type: (\w+)',found[0])
        require(device, "Missing adapter type")
        auto = "low" if device[1] in ("IntegratedGpu", "Cpu") else "high"
        requested = quality or saved or auto
        report.update(graphics=levels,deviceType=device[1],expectedQuality=requested,
                      qualitySource="override" if quality else "saved" if saved else "adapter")
        require(levels and all(level == requested for level in levels),
                f"Expected {requested} graphics, engine reported {levels}")
        pref = game.profile / "ProjectEmpire" / "graphics.txt"
        require((pref.read_text(encoding="utf8") if pref.is_file() else None) == saved,
                "A one-time override or an automatic choice changed the player preference")
        report["postDragProcess"]=counters(game)
        require(report["dragPresentMs"]["intervals"]>20,"No meaningful drag sample")
        errors=[line for line in log.splitlines() if " ERROR " in line or "panicked at" in line]
        report["errorCount"]=len(errors)
        require(not errors,"Asset or engine error: "+str(errors[:2]))
        require(report["within30s"], "Playable market exceeded 30 s; measurements retained")
    finally:
        game.close()


class Entry(C.Structure):
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD), ("heap", C.c_size_t),
                ("module", W.DWORD), ("threads", W.DWORD), ("parent", W.DWORD), ("priority", W.LONG),
                ("flags", W.DWORD), ("exe", W.WCHAR * 260)]


def descendants(pid):
    """Only retain direct and indirect children of our verified probe process."""
    k = C.WinDLL("kernel32",use_last_error=True)
    k.CreateToolhelp32Snapshot.restype=W.HANDLE
    table = k.CreateToolhelp32Snapshot(2,0)
    if table == C.c_void_p(-1).value:
        raise C.WinError(C.get_last_error())
    rows = []
    try:
        entry=Entry(size=C.sizeof(Entry))
        ok=k.Process32FirstW(W.HANDLE(table), C.byref(entry))
        while ok:
            rows.append((entry.pid,entry.parent))
            ok=k.Process32NextW(W.HANDLE(table), C.byref(entry))
    finally:
        k.CloseHandle(W.HANDLE(table))
    owned={pid}
    while True:
        children={child for child,parent in rows if parent in owned}
        if not children-owned:
            return owned-{pid}
        owned.update(children)


def counters(game):
    game.owned()
    pid = game.game["pid"]
    reader = Counters(pid)
    try:
        reader.sample()
        time.sleep(.15)
        row=reader.sample()
        handles=W.DWORD()
        if not reader.kernel.GetProcessHandleCount(reader.handle,C.byref(handles)):
            raise C.WinError(C.get_last_error())
        row.update(handles=handles.value, descendants=len(descendants(pid)))
        return row
    finally:
        reader.close()


def reload_cycles(game, count, row):
    game.pause(True)
    first = game.save()
    row.update(spec=session_spec(first), saved=saved_state(first), initial=counters(game), loads=[])
    for i in range(count):
        game.pause(False)
        game.sample(lambda f:f["tick"]>=first["world"]["tick"]+12, "No progress after restore")
        end=game.pause(True)
        game.send("key","F8")
        game.sample(lambda f:f["paused"] and f["tick"]==first["world"]["tick"],"Wrong quick-load tick")
        check = game.save()
        require(saved_state(check)==saved_state(first), "Saved state changed after quick-load")
        row["loads"].append({"from":end["tick"],"back":check["world"]["tick"], **counters(game)})
    game.pause(False)


def handoff(game, action, row, owned):
    from case import terminate_owned_game
    prior=game.game["pid"]
    group = {prior, *descendants(prior)}
    owned.update(group)
    game.press("btn-game-menu")
    game.press("menu/ask-surrender")
    game.press("menu/surrender")
    finished = game.ui(lambda f:f["result"]=="败北","Surrender did not reach a defeat page")
    if game.scenario != "challenge":
        book = finished["chronicle"]
        totals = dict(book["totals"])
        require(totals.get("损失单位") == "0" and totals.get("损失建筑") == "0"
                and not any("损失" in s for s in book["rows"]), f"Bogus casualties after resignation: {book}")
        row["concession"] = totals
    game.screenshot("end-"+str(prior))
    row["handoff"]=action
    row["priorChildren"]=len(group)-1
    hashes = {p:sha(p) for p in (game.profile/"ProjectEmpire/saves").glob("*.empiresave")}
    if action.startswith(("civ/", "map/")):
        def choose():
            game.press("variate-open")
            return game.ui(lambda f: "variate-back" in f["at"] and "match/"+action in f["at"]
                           and "match/exit" not in f["at"], "Variation sheet missing")
        page=choose()
        row["available"] = sorted(id for id in page["at"] if id.startswith(("match/civ/", "match/map/")))
        require("match/civ/"+row["spec"]["civs"][0] not in page["at"]
                and "match/map/"+row["spec"]["map"] not in page["at"], "Current setting offered again")
        game.screenshot("variations-"+str(prior))
        game.press("variate-back")
        game.ui(lambda f:"variate-open" in f["at"] and f["result"]=="败北",
                "Back did not restore the battle report")
        choose()
    game.press("match/"+action)

    def receipt():
        for text in game.lines():
            match=re.fullmatch(r"EMPIRE_HANDOFF parent=(\d+) child=(\d+)",text)
            if match and int(match[1])==prior:
                return int(match[2])

    child=game.wait("No rematch handoff",receipt,timeout=20)
    require(child!=prior and runtime.process_path(child)==game.run/"empire-client.exe","Unrelated handoff")
    game.game["pid"] = child
    game.game["hwnd"] = 0
    owned.add(child)
    try:
        hwnd=game.wait("No new window",lambda:win32.find_window(child),timeout=55)
        game.game["hwnd"]=hwnd
        require(win32.client_size(game.owned())==(1280,720),"New window dimensions changed")
    except BaseException:
        terminate_owned_game(game.game)
        game.game=None
        raise
    game.wait("Previous client remained alive",lambda: owned.finished(prior),timeout=12)
    require(hashes and all(p.is_file() and sha(p)==h for p,h in hashes.items()), "Rematch overwrote a save")
    row.update(nextPid=child, preserved=len(hashes))


def chain(folder,report,args):
    game=Session(folder,report,"lobby")
    owned=Lifetimes()
    try:
        game.launch(extra_env=("EMPIRE_PROBE_CHAIN=1","EMPIRE_PROBE_UI=1"))
        report["sessions"]=[]
        mode,previous,seed=None,None,1000
        loop=["again","swap","reroll","civ/ironforge_guild","map/twin_river_crossings","exit"]
        for i, action in enumerate((loop*args.cycles)+["chapter", None]):
            row=dict(pid=game.game["pid"],number=i)
            report["sessions"].append(row)
            owned.add(row["pid"])
            if action in ("chapter",None):
                game.scenario="challenge"
                game.start("blackwood_pass",1207,rematch=mode=="chapter")
            else:
                field = mode.removeprefix("map/") if mode and mode.startswith("map/") else "blackwood_pass"
                game.start(field,seed,rematch=mode not in (None,"exit"),sentinel=True)
            game.screenshot(f"start-{i}")
            reload_cycles(game,args.loads,row)
            if game.scenario == "challenge":
                require(row["spec"]["chapter"]=="hearthford_relief","Wrong chapter after handoff")
            else:
                require(row["spec"]["roles"] == ["native","sentinel"], "Lost selected strategy")
            if mode not in (None,"exit"):
                rematched(previous,row["spec"],mode)
            print("[continuity]",row["pid"],row["spec"],"loads",len(row["loads"]),flush=True)
            if action:
                previous=row["spec"]
                mode=action
                seed=previous["seed"]%999999+1 if mode=="reroll" else 1000 if action=="exit" else previous["seed"]
                handoff(game,action,row,owned)
    except Exception:
        if game.game:
            try:game.screenshot("failure")
            except Exception:pass
        raise
    finally:
        try:
            if game.game and runtime.process_path(game.game["pid"])==game.run/"empire-client.exe":
                try:
                    owned.update(descendants(game.game["pid"]))
                finally:
                    game.close()
            report["residue"]=owned.wait(15)
            report["observedProcesses"]=owned.observed
        finally:
            owned.close()
    require(not report["residue"],"A sampled client or child process is still present")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("handoff","backends","screens"))
    parser.add_argument("--cycles",type=int,choices=range(1,10),default=1)
    parser.add_argument("--loads",type=int,choices=range(1,51),default=3)
    parser.add_argument("--backend",choices=("vulkan","dx12","both"),default="both")
    parser.add_argument("--adapter", help="Require this case-insensitive substring in the actual adapter name")
    parser.add_argument("--quality", choices=("low","medium","high"))
    parser.add_argument("--saved-quality", choices=("low","medium","high"))
    args=parser.parse_args()
    if args.mode != "backends" and (args.adapter or args.quality or args.saved_quality):
        parser.error("--adapter, --quality and --saved-quality require backends")
    lease=json.loads(os.environ.get("EMPIRE_JOB_LOCK_LEASE","{}"))
    require(lease.get("resource")=="gpu" or lease.get("exclusive") is True,
            "Run through the GPU queue or use an exclusive timing slot")
    folder=ROOT/"tmp/desktop-playtest"/uuid4().hex
    folder.mkdir(parents=True)
    dest=folder/"report.json"
    report=dict(schema=1,mode=args.mode,passed=False,exclusive=lease.get("exclusive") is True,
                started=datetime.now(timezone.utc).isoformat())
    try:
        primary=runtime.primary_checkout()
        assets=runtime.asset_root(primary,os.environ)
        binary=Path(os.environ.get("EMPIRE_PROBE_EXE",primary/"target/debug/empire-client.exe")).resolve()
        evidence=report["provenance"]=capture(assets,binary)
        options=dict(vars(args), size=[1280,720],scale=1,ai="off",seat=0)
        if args.mode=="screens":
            from screens import WINDOWS, verify_screens
            options.update(size=None,scale=None,overrides=WINDOWS)
        report["identity"]=identity(evidence,args.mode,options)
        if args.mode=="handoff":
            chain(folder,report,args)
        elif args.mode=="screens":
            verify_screens(folder, report)
        else:
            rows=report["cases"]=[]
            for api in (["vulkan","dx12"] if args.backend=="both" else [args.backend]):
                for i in range(2*args.cycles):
                    child=folder/(api+"-"+str(i+1))
                    child.mkdir()
                    row=dict(backend=api,run=i+1,seed=813,scene="market_street",profile="private",sdkPath=False)
                    rows.append(row)
                    try:
                        profile(child,row,api,args.adapter,args.quality,args.saved_quality)
                        require(row["binarySha256"]==evidence["exeSha256"],"Build changed")
                        print("[continuity]",api,i+1,row["marketOpening"],row["dragPresentMs"],flush=True)
                    except Exception as error:
                        row["error"]=str(error)
                        print("[continuity]",api,i+1,row["error"][:400],flush=True)
                    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
            require(not any("error" in row for row in rows),"Backend cases failed")
        reconcile(evidence,capture(assets,binary))
        report["passed"]=True
    except Exception as error:
        report["error"]=str(error) or type(error).__name__
        print("[continuity]",report["error"][:1200],file=sys.stderr)
    finally:
        report["finished"]=datetime.now(timezone.utc).isoformat()
        dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        print("[continuity]",dest)
    return 0 if report["passed"] else 1


if __name__=="__main__":
    sys.exit(main())
