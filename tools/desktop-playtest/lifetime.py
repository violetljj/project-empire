"""A PID alone cannot identify the same Windows process across many rematches."""
import ctypes as C
from ctypes import wintypes as W
import time


class Lifetimes:
    """Hold only SYNCHRONIZE handles, not a kill right or a window reference."""

    def __init__(self):
        self.active = {}
        self.observed = 0
        self.kernel = k = C.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.argtypes = W.DWORD, W.BOOL, W.DWORD
        k.OpenProcess.restype = W.HANDLE
        k.WaitForSingleObject.argtypes = W.HANDLE, W.DWORD
        k.WaitForSingleObject.restype = W.DWORD
        k.CloseHandle.argtypes = (W.HANDLE,)

    def finished(self, pid):
        handle = self.active.get(pid)
        if handle is None:
            return True
        code = self.kernel.WaitForSingleObject(handle, 0)
        if code == 258:  # WAIT_TIMEOUT
            return False
        if code != 0:
            raise C.WinError(C.get_last_error())
        self.kernel.CloseHandle(self.active.pop(pid))
        return True

    def add(self, pid):
        if not self.finished(pid):
            return
        handle = self.kernel.OpenProcess(0x100000, False, pid)
        if not handle:
            error = C.get_last_error()
            if error == 87:  # a child can exit between snapshot and OpenProcess
                return
            raise C.WinError(error)
        self.active[pid] = handle
        self.observed += 1

    def update(self, pids):
        for pid in pids:
            self.add(pid)

    def wait(self, seconds):
        deadline = time.monotonic() + seconds
        while True:
            for pid in list(self.active):
                self.finished(pid)
            if not self.active or time.monotonic() >= deadline:
                return sorted(self.active)
            time.sleep(.15)

    def close(self):
        for handle in self.active.values():
            self.kernel.CloseHandle(handle)
        self.active.clear()
