"""Windows game-process counters. Only report this run's validated PID.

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


class Counters:
    def __init__(self, pid):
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
        memory = _Memory(cb=C.sizeof(_Memory))
        if not C.windll.psapi.GetProcessMemoryInfo(self.handle, C.byref(memory), memory.cb):
            raise C.WinError()
        times = [C.c_ulonglong() for _ in range(4)]
        if not self.kernel.GetProcessTimes(self.handle, *(C.byref(t) for t in times)):
            raise C.WinError(C.get_last_error())
        result = {
            "cpuMs": round((times[2].value + times[3].value) / 10000, 2),
            "workingMiB": round(memory.working / 1048576, 2),
            "privateMiB": round(memory.private / 1048576, 2),
            "peakWorkingMiB": round(memory.peakWorking / 1048576, 2),
        }
        if self.query and not self.pdh.PdhCollectQueryData(self.query):
            for key, counter in self.counters.items():
                pairs = _series(self.pdh, counter, self.prefix)
                if key == "gpu3dPct":
                    values = [v for k,v in pairs if "_engtype_3D" in k]
                    if values:
                        result[key] = round(max(values), 2)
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
