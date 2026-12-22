"""Local terminal-state exercises for native.py. Close only our private test relay."""
import re
import time

from lifetime import Lifetimes
from receipts import require
import runtime
import win32


def back_to_lobby(player):
    # This is the normal game -> lobby process hand-off, but kept on our
    # private background desktop by EMPIRE_PROBE_CHAIN. No lobby capture.
    from case import terminate_owned_game

    game = player.game
    game.owned()
    prior = game.game["pid"]
    lifetime = Lifetimes()
    try:
        lifetime.add(prior)
        player.proof["leaving"] = True
        game.press("menu/quit")

        def handoff():
            for line in game.lines():
                match = re.fullmatch(r"EMPIRE_HANDOFF parent=(\d+) child=(\d+)", line)
                if match and int(match[1]) == prior:
                    return int(match[2])

        next_pid = game.wait("未收到返回交接", handoff, timeout=20)
        require(next_pid != prior and runtime.process_path(next_pid) == game.run / "empire-client.exe",
                "返回窗口归属不符")
        game.game.update(pid=next_pid, hwnd=0)
        try:
            game.game["hwnd"] = game.wait("大厅没有窗口", lambda: win32.find_window(next_pid), timeout=55)
            require(win32.client_size(game.owned()) == game.size, "大厅尺寸变化")
        except BaseException:
            terminate_owned_game(game.game)
            game.game = None
            raise
        game.wait("上一局仍未退出", lambda: lifetime.finished(prior), timeout=15)
        game.ui(lambda view: view["at"].get("start", [0, 0, False])[2]
                and view["at"].get("guided", [0, 0, False])[2] and view.get("net") is None,
                "大厅不可操作", timeout=20)
        player.proof["returned"] = True
    finally:
        lifetime.close()


def shutdown_pair(primary, guest, wait, request, report):
    explicit = report["shutdown"] == "owner"
    peers = (primary, guest)
    wait(lambda: all(p.view.get("tick", 0) >= 42 for p in peers), "advancing")
    start = time.monotonic()
    require(request("shutdown").get("shutdown") == report["shutdown"], "中继未结束")
    if not explicit:
        retrying = wait(lambda: all(p.net.get("reconnecting") for p in peers), "retrying")
        report["firstRetryMs"] = round(1000 * (retrying - start))
        guest.capture("retrying")
    end = wait(lambda: all(p.net.get("offline") and p.ui.get("pauseControl") == "offline"
                           for p in peers), "offline", 10 if explicit else 65)
    report["offlineMs"] = round(1000 * (end - start))
    for p in peers:
        p.proof.update(closure=p.net.get("closure"), retrySeen=p.retried)
        require(p.retried != explicit, "主动离场和断线重试混淆")
        require(p.net.get("closure") == report["shutdown"], "离线原因与实际不符")
    guest.capture("offline")
    game = guest.game
    game.send("key", "ESC")
    menu = game.ui(lambda view: "menu/ask-quit" in view["at"], "无法打开联机菜单")
    require(not menu["at"].get("menu/ask-surrender", [0, 0, False])[2], "离线仍能认输")
    # Capture a settled menu rather than the first frame of its fade.
    game.ui(lambda view: view["pages"].get("pause") == "main", "离线菜单关闭过早")
    game.screenshot("exit-menu")
    game.press("menu/ask-quit")
    game.ui(lambda view: view["pages"].get("focus") == "back" and "menu/quit" in view["at"],
            "离开确认未聚焦取消")
    game.ui(lambda view: view["at"].get("menu/quit", [0, 0, False])[2], "离开按钮不可用")
    game.screenshot("exit-confirm")
    back_to_lobby(guest)
