"""Windows counters for the validated client PID and its private WebView tree.

GPU Process Memory PDH counters are per-process allocations, not a board's
resident VRAM. They do not include external WebView child processes.
Unsupported counters are missing, never silently estimated from system totals.
"""
import ctypes as C
from ctypes import wintypes as W


class _Memory(C.Structure):
    _fields_ = [
        ("cb", W.DWORD), ("faults", W.DWORD), ("peakWorking", C.c_size_t),
        ("working", C.c_size_t), ("quota", C.c_size_t * 4),
        ("pagefile", C.c_size_t), ("peakPagefile", C.c_size_t), ("private", C.c_size_t),
    ]


class _MemoryEx2(_Memory):
    _fields_ = [("privateWorking", C.c_size_t), ("sharedCommit", C.c_uint64)]


class _Process(C.Structure):
    _fields_ = [
        ("size", W.DWORD), ("refs", W.DWORD), ("pid", W.DWORD), ("heap", C.c_size_t),
        ("module", W.DWORD), ("threads", W.DWORD), ("parent", W.DWORD),
        ("priority", W.LONG), ("flags", W.DWORD), ("name", W.WCHAR * 260),
    ]


class _Pressure(C.Structure):
    _fields_ = [("size", W.DWORD), ("load", W.DWORD), ("total", C.c_uint64),
                ("available", C.c_uint64), ("rest", C.c_uint64 * 5)]


def _descendants(pid, parents):
    """Parent always precedes child, even for an unordered snapshot."""
    seen = {pid}
    while True:
        found = {p: owner for p, owner in parents.items() if owner in seen and p not in seen}
        if not found:
            return
        yield from found.items()
        seen.update(found)


def _webviews(kernel):
    kernel.CreateToolhelp32Snapshot.restype = W.HANDLE
    snapshot = W.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0))
    if not snapshot or snapshot.value == W.HANDLE(-1).value:
        return None
    try:
        peers = {}
        item = _Process(size=C.sizeof(_Process))
        ok = kernel.Process32FirstW(snapshot, C.byref(item))
        while ok:
            if item.name.lower() == "msedgewebview2.exe":
                peers[item.pid] = item.parent
            ok = kernel.Process32NextW(snapshot, C.byref(item))
        return peers if C.get_last_error() == 18 else None  # ERROR_NO_MORE_FILES
    finally:
        kernel.CloseHandle(snapshot)


def _memory(handle):
    for cls in (_MemoryEx2, _Memory):
        memory = cls(cb=C.sizeof(cls))
        if C.windll.psapi.GetProcessMemoryInfo(handle, C.byref(memory), memory.cb):
            return memory
    return None


def _children(kernel, pid, created, totals):
    # The field runner gives every session an independent WebView profile.
    # Don't count a browser in another game, or reuse a counter across PIDs.
    peers = _webviews(kernel)
    if peers is None:
        return None
    started = {pid: created}
    private, resident = 0, 0
    for child, parent in _descendants(pid, peers):
        handle = W.HANDLE(kernel.OpenProcess(0x0410, False, child))
        if not handle:
            return None
        try:
            memory = _memory(handle)
            times = [C.c_uint64() for _ in range(4)]
            if memory is None or not kernel.GetProcessTimes(handle, *(C.byref(t) for t in times)):
                return None
            if times[0].value < started[parent] or times[1].value:
                return None
            started[child] = times[0].value
            # Retain CPU already seen even if a renderer exits before the
            # next sample. Memory on the other hand is instantaneous.
            totals[child, started[child]] = times[2].value + times[3].value
            private += memory.private
            if resident is not None:
                resident = resident + memory.privateWorking if isinstance(memory, _MemoryEx2) else None
        finally:
            kernel.CloseHandle(handle)
    return len(started) - 1, private, resident


class _Sample(C.Structure):
    _fields_ = [("status", W.DWORD), ("number", C.c_double)]


class _Item(C.Structure):
    _fields_ = [("instance", W.LPWSTR), ("sample", _Sample)]


def _series(pdh, counter, prefix):
    # Ask PDH for the needed size, then filter by the complete pid_123_ prefix.
    size, count = W.DWORD(), W.DWORD()
    fmt = 0x200 | 0x8000  # PDH_FMT_DOUBLE | PDH_FMT_NOCAP100
    read = pdh.PdhGetFormattedCounterArrayW
    read(counter, fmt, C.byref(size), C.byref(count), None)
    if not size.value:
        return []
    data = C.create_string_buffer(size.value)
    if read(counter, fmt, C.byref(size), C.byref(count), data):
        return []
    items = C.cast(data, C.POINTER(_Item))
    return [(items[i].instance, items[i].sample.number) for i in range(count.value)
            if items[i].sample.status <= 1 and items[i].instance.startswith(prefix)]


def _busiest_3d(pairs):
    # NOCAP100 matters for byte counts, but stale engine instances can briefly
    # return an absurd percentage after the driver recycles a context.
    return max((v for k, v in pairs if "_engtype_3D" in k and 0 <= v <= 100), default=None)


class Counters:
    def __init__(self, pid, *, include_hud=False):
        self.pid = pid
        self.hud = {} if include_hud else None
        self.prefix = f"pid_{pid}_"
        self.query, self.counters = W.HANDLE(), {}
        self.kernel = C.WinDLL("kernel32", use_last_error=True)
        self.kernel.OpenProcess.restype = W.HANDLE
        self.handle = W.HANDLE(self.kernel.OpenProcess(0x0410, False, pid))
        if not self.handle:
            raise C.WinError(C.get_last_error())
        self.pdh = C.WinDLL("pdh")
        if not self.pdh.PdhOpenQueryW(None, 0, C.byref(self.query)):
            for key, path in [
                ("gpuDedicatedMiB", r"\GPU Process Memory(*)\Dedicated Usage"),
                ("gpuSharedMiB", r"\GPU Process Memory(*)\Shared Usage"),
                ("gpu3dPct", r"\GPU Engine(*)\Utilization Percentage"),
            ]:
                counter = W.HANDLE()
                if not self.pdh.PdhAddEnglishCounterW(self.query, path, 0, C.byref(counter)):
                    self.counters[key] = counter

    def sample(self):
        memory = _memory(self.handle)
        if memory is None:
            raise C.WinError()
        times = [C.c_ulonglong() for _ in range(4)]
        if not self.kernel.GetProcessTimes(self.handle, *(C.byref(t) for t in times)):
            raise C.WinError(C.get_last_error())
        result = {
            "cpuMs": round((times[2].value + times[3].value) / 10000, 2),
            "workingMiB": round(memory.working / 1048576, 2),
            "privateMiB": round(memory.private / 1048576, 2),
            "peakWorkingMiB": round(memory.peakWorking / 1048576, 2),
            "peakPrivateMiB": round(memory.peakPagefile / 1048576, 2),
        }
        if memory.cb == C.sizeof(_MemoryEx2):
            result["privateWorkingMiB"] = round(memory.privateWorking / 1048576, 2)
        if self.hud is not None:
            children = _children(self.kernel, self.pid, times[0].value, self.hud)
            if children is not None:
                count, private, resident = children
                result.update(webviewCount=count,
                              familyCpuMs=round(result["cpuMs"]+sum(self.hud.values())/10000, 2),
                              familyPrivateMiB=round((memory.private+private)/1048576, 2))
                if resident is not None and isinstance(memory, _MemoryEx2):
                    result["familyPrivateWorkingMiB"] = round((memory.privateWorking+resident)/1048576, 2)
            pressure = _Pressure(size=C.sizeof(_Pressure))
            if self.kernel.GlobalMemoryStatusEx(C.byref(pressure)):
                result["availableMiB"] = round(pressure.available/1048576, 1)
            idle, kernel, user = C.c_uint64(), C.c_uint64(), C.c_uint64()
            if self.kernel.GetSystemTimes(C.byref(idle), C.byref(kernel), C.byref(user)):
                result["busyMs"] = (kernel.value+user.value-idle.value)/10000
        # IO_COUNTERS includes cached and device I/O, not physical disk traffic.
        io = (C.c_uint64 * 6)()
        if self.kernel.GetProcessIoCounters(self.handle, C.byref(io)):
            result.update(readTransferMiB=round(io[3] / 1048576, 3),
                          writeTransferMiB=round(io[4] / 1048576, 3))
        if self.query and not self.pdh.PdhCollectQueryData(self.query):
            for key, counter in self.counters.items():
                pairs = _series(self.pdh, counter, self.prefix)
                if key == "gpu3dPct":
                    value = _busiest_3d(pairs)
                    if value is not None:
                        result[key] = round(value, 2)
                elif pairs:
                    result[key] = round(sum(v for _,v in pairs)/1048576, 2)
        return result

    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query = None
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None
