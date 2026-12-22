"""Focus/pacing checks shared by both variants of the native escort trial."""
from math import dist

from receipts import require
import win32


def phase(frames):
    # EMPIRE_MATCH_FRAMES measures all rendered-client updates between two
    # monotonic instants. Keep only whole five-second windows in this phase.
    milliseconds = sum(row["elapsedMs"] for row in frames)
    require(milliseconds >= 4900, "缺少完整的五秒采样")
    count = sum(row["frames"] for row in frames)
    ticks = sum(row["endTick"] - row["beginTick"] for row in frames)
    return dict(windows=frames, frames=count, ticks=ticks, elapsedMs=round(milliseconds),
                fps=round(count * 1000 / milliseconds, 2),
                ticksPerSecond=round(ticks * 1000 / milliseconds, 2))


class FocusCheck:
    def __init__(self, report, saver):
        self.saver = saver
        self.report = report["focus"] = dict(saver=saver, mode="private WM_ACTIVATEAPP")
        self.frames = []
        self.first_restored = None

    @staticmethod
    def activate(guest, active):
        # Address only the game on its isolated desktop. Do not activate a real
        # foreground window, simulate Alt+Tab or move the user's system cursor.
        win32._message(guest.game.owned(), 0x001C, int(active), -1)
        guest.wait(lambda: guest.frame.get("active") is active,
                   "application/" + ("on" if active else "off"))

    def prepare(self, guest):
        self.activate(guest, True)
        if self.saver:
            for name in ("btn-game-menu", "menu/settings", "toggle/powerSaver",
                         "menu/back", "menu/resume"):
                guest.click(name)
            guest.wait(lambda: "menu/resume" not in guest.ui.get("at", {}), "menu-closed")
        require(guest.ui.get("pauseControl") == "guest", "联机副手不能误停全局")

    def interrupt(self, guest, scout):
        guest.wait(lambda: "net/close" not in guest.ui.get("at", {}), "marker-closed")
        self.activate(guest, False)
        before = guest.frame
        require(before["selected"] == [scout], "失焦前侦骑未选中")
        first = len(self.frames) + 1  # discard window crossing the transition
        self.report["beginTick"] = guest.state["tick"]
        try:
            hwnd = guest.game.owned()
            win32.click(hwnd, 750, 343, button="right")
            win32.wheel(hwnd, 782, 346, 1)
            win32.click(hwnd, 750, 343)
            guest.wait(lambda: "halt" in guest.progress and guest.net.get("signals", [])[:1] == [1],
                       "received-while-inactive", 135)
            after = guest.frame
            guest.game.screenshot("inactive")
            self.report.update(inactive=phase(self.frames[first:]), endTick=guest.state["tick"],
                               selected=after["selected"], synced=guest.net.get("synced"),
                               zoom=[before["zoom"], after["zoom"]],
                               drift=round(dist(before["camera"], after["camera"]), 4))
            require(after["active"] is False and after["selected"] == [scout],
                    "后台误选或焦点提前恢复")
            require(self.report["drift"] < .04 and before["zoom"] == after["zoom"],
                    "后台滚轮或点击移动了镜头")
            require(not guest.net.get("offline") and not guest.net.get("reconnecting")
                    and guest.net.get("synced") == 0 and not guest.net.get("pending"),
                    "失焦时掉线或发出意外命令")
        finally:
            self.activate(guest, True)
        self.first_restored = len(self.frames) + 1

    def verify(self, delivery_tick):
        active = [f for f in self.frames[self.first_restored:] if f["endTick"] < delivery_tick]
        self.report["restored"] = phase(active)
        inactive = self.report["inactive"]
        restored = self.report["restored"]
        if self.saver:
            require(inactive["fps"] <= 16.5 and restored["fps"] > 16.5, "节能未降帧或重新聚焦后未解除")
        else:
            require(inactive["fps"] > 16.5, "未开启节能的后台对照组也被错误限帧")
        for window in (inactive, restored):
            require(36 < window["ticksPerSecond"] < 44, "联机双倍速偏离 40 刻/秒")


class PairCheck:
    """Two real clients: keep the guest inactive across the connection cut."""

    def __init__(self, report, primary, guest, wait):
        self.measures = report["focus"] = dict(mode="private WM_ACTIVATEAPP")
        self.primary, self.guest, self.wait = primary, guest, wait
        self.game = guest.game

    @property
    def frame(self):
        return self.guest.frame

    def prepare(self):
        FocusCheck.activate(self, True)
        for name in ("btn-game-menu", "menu/settings", "toggle/powerSaver", "menu/back", "menu/resume"):
            self.wait(lambda: self.guest.ui.get("at", {}).get(name, [0, 0, False])[2], name)
            x, y, _ = self.guest.ui["at"][name]
            win32.click(self.game.owned(), x, y)
        self.wait(lambda: "menu/resume" not in self.guest.ui.get("at", {}), "menu-closed")

    def interrupt(self):
        require(2 not in self.guest.net.get("signals", []), "静音消息在取消静音后重现")
        FocusCheck.activate(self, False)
        self.first = len(self.guest.frames) + 1
        self.peer = len(self.primary.frames) + 1
        self.measures["inactiveAt"] = self.guest.view["tick"]

    def before_cut(self):
        self.measures.update(inactive=phase(self.guest.frames[self.first:]),
                             activePeer=phase(self.primary.frames[self.peer:]))
        require(self.frame["active"] is False and not self.guest.observed_move,
                "断线前焦点意外激活或提前发令")
        self.guest.capture("inactive")

    def returned(self):
        require(self.frame["active"] is False, "断线重连时焦点意外变化")
        self.measures["connectedAt"] = self.guest.view["tick"]
        FocusCheck.activate(self, True)
        self.after = len(self.guest.frames) + 1

    def verify(self, end):
        complete = [w for w in self.guest.frames[self.after:] if w["endTick"] < end]
        self.measures["restored"] = phase(complete)
        require(self.measures["inactive"]["fps"] <= 16.5 < self.measures["restored"]["fps"],
                "未降低非活动帧率或重获焦点后仍受限")
        for key in ("inactive", "activePeer", "restored"):
            require(17 < self.measures[key]["ticksPerSecond"] < 23,
                    "联机正常推进阶段偏离 20 刻/秒：" + key)
