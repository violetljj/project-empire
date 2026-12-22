"""Win32 operations on one game's HWND. Coordinates are physical client pixels."""

import ctypes as C
from ctypes import wintypes as W
import time

from frames import Frame


USER = C.WinDLL("user32", use_last_error=True)
GDI = C.WinDLL("gdi32", use_last_error=True)
ENUM_CALLBACK = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


def _api(library, name, result, *args):
    call = getattr(library, name)
    call.argtypes = args
    call.restype = result
    return call


_set_dpi = _api(USER, "SetProcessDpiAwarenessContext", W.BOOL, W.HANDLE)
_set_dpi(W.HANDLE(-4))  # PER_MONITOR_AWARE_V2, before the first HWND query
_enum = _api(USER, "EnumWindows", W.BOOL, ENUM_CALLBACK, W.LPARAM)
_owner = _api(USER, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
_get_window = _api(USER, "GetWindow", W.HWND, W.HWND, W.UINT)
_visible = _api(USER, "IsWindowVisible", W.BOOL, W.HWND)
_iconic = _api(USER, "IsIconic", W.BOOL, W.HWND)
_client_rect = _api(USER, "GetClientRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
_client_to_screen = _api(USER, "ClientToScreen", W.BOOL, W.HWND, C.POINTER(W.POINT))
_window_rect = _api(USER, "GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
_position = _api(USER, "SetWindowPos", W.BOOL, W.HWND, W.HWND,
                 C.c_int, C.c_int, C.c_int, C.c_int, W.UINT)
_post = _api(USER, "PostMessageW", W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_scan_code = _api(USER, "MapVirtualKeyW", W.UINT, W.UINT, W.UINT)
_print = _api(USER, "PrintWindow", W.BOOL, W.HWND, W.HDC, W.UINT)
_create_dc = _api(GDI, "CreateCompatibleDC", W.HDC, W.HDC)
_delete_dc = _api(GDI, "DeleteDC", W.BOOL, W.HDC)
_select = _api(GDI, "SelectObject", W.HGDIOBJ, W.HDC, W.HGDIOBJ)
_delete_bitmap = _api(GDI, "DeleteObject", W.BOOL, W.HGDIOBJ)
_flush = _api(GDI, "GdiFlush", W.BOOL)
foreground = _api(USER, "GetForegroundWindow", W.HWND)


class BitmapInfoHeader(C.Structure):
    _fields_ = [
        ("size", W.DWORD), ("width", W.LONG), ("height", W.LONG),
        ("planes", W.WORD), ("bit_count", W.WORD), ("compression", W.DWORD),
        ("image_size", W.DWORD), ("x_ppm", W.LONG), ("y_ppm", W.LONG),
        ("used", W.DWORD), ("important", W.DWORD),
    ]


_dib = _api(GDI, "CreateDIBSection", W.HBITMAP, W.HDC, C.POINTER(BitmapInfoHeader),
            W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)


def _check(ok, operation):
    if not ok:
        error = C.get_last_error()
        raise OSError(error, f"{operation} failed ({C.FormatError(error).strip()})")
    return ok


def pid_of(hwnd):
    pid = W.DWORD()
    _owner(hwnd, C.byref(pid))
    return pid.value


def find_window(pid):
    candidates = []

    @ENUM_CALLBACK
    def visit(hwnd, _):
        # The game owns a primary top-level window. WebView helper windows can
        # share a PID but are owned/hidden, and can disappear during enumeration.
        if pid_of(hwnd) == pid and _visible(hwnd) and not _get_window(hwnd, 4):  # GW_OWNER
            rect = W.RECT()
            if _client_rect(hwnd, C.byref(rect)) and rect.right > 0 and rect.bottom > 0:
                candidates.append((rect.right * rect.bottom, hwnd))
        return True

    _check(_enum(visit, 0), "EnumWindows")
    return max(candidates)[1] if candidates else None


def _size(hwnd, get_rect):
    rect = W.RECT()
    _check(get_rect(hwnd, C.byref(rect)), get_rect.__name__)
    return rect.right - rect.left, rect.bottom - rect.top


def client_size(hwnd):
    return _size(hwnd, _client_rect)


def resize(hwnd, width, height):
    if min(width, height) <= 0:
        raise ValueError("client dimensions must be positive")
    old_width, old_height = client_size(hwnd)
    outer_width, outer_height = _size(hwnd, _window_rect)
    # HWND_BOTTOM; SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOOWNERZORDER
    _check(_position(hwnd, 1, 0, 0, width + outer_width - old_width,
                     height + outer_height - old_height, 0x0212), "SetWindowPos")
    achieved = client_size(hwnd)
    if achieved != (width, height):
        raise RuntimeError(f"requested {width}x{height}, got {achieved[0]}x{achieved[1]}")


def capture(hwnd):
    if _iconic(hwnd):
        raise ValueError("restore the minimized window before capture")
    width, height = client_size(hwnd)
    if min(width, height) < 1:
        raise ValueError("window has an empty client area")
    header = BitmapInfoHeader(size=C.sizeof(BitmapInfoHeader), width=width, height=-height,
                              planes=1, bit_count=32)  # BI_RGB, top-down rows
    pixels = C.c_void_p()
    dc = _check(_create_dc(None), "CreateCompatibleDC")
    try:
        bitmap = _check(_dib(dc, C.byref(header), 0, C.byref(pixels), None, 0),
                        "CreateDIBSection")
        try:
            previous = _check(_select(dc, bitmap), "SelectObject")
            try:
                # PW_CLIENTONLY | PW_RENDERFULLCONTENT captures composition behind other windows.
                _check(_print(hwnd, dc, 3), "PrintWindow")
                _check(_flush(), "GdiFlush")
                return Frame(width, height, C.string_at(pixels, width * height * 4))
            finally:
                _select(dc, previous)
        finally:
            _delete_bitmap(bitmap)
    finally:
        _delete_dc(dc)


def _message(hwnd, number, wparam=0, lparam=0):
    _check(_post(hwnd, number, wparam, lparam), f"PostMessageW({number:#x})")


def close(hwnd):
    _message(hwnd, 0x0010)  # WM_CLOSE


def _point(hwnd, x, y):
    width, height = client_size(hwnd)
    if not (0 <= x < min(width, 32768) and 0 <= y < min(height, 32768)):
        raise ValueError(f"({x}, {y}) lies outside the addressable {width}x{height} client area")
    return (y << 16) | x


WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
WM_MOUSEWHEEL = 0x020A
WHEEL_DELTA = 120
MK_LBUTTON = 1
# Down, up, held-state bit. Only post to this run's verified window.
BUTTONS = {"left": (WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON),
           "right": (0x0204, 0x0205, 2)}


def hover(hwnd, x, y):
    """Send a client-pixel move to this run without moving the system pointer."""
    _message(hwnd, WM_MOUSEMOVE, 0, _point(hwnd, x, y))


def click(hwnd, x, y, *, button="left"):
    down, up, held = BUTTONS[button]
    point = _point(hwnd, x, y)
    _message(hwnd, WM_MOUSEMOVE, 0, point)
    _message(hwnd, down, held, point)
    try:
        time.sleep(0.075)  # let frame-polled input see the held state
    finally:
        release_us = time.time_ns() // 1000
        _message(hwnd, up, 0, point)
    return release_us


def drag(hwnd, x1, y1, x2, y2, *, button="left"):
    down, up, held = BUTTONS[button]
    start, end = _point(hwnd, x1, y1), _point(hwnd, x2, y2)
    _message(hwnd, WM_MOUSEMOVE, 0, start)
    _message(hwnd, down, held, start)
    try:
        time.sleep(0.075)
        for step in range(1, 9):
            x = x1 + (x2 - x1) * step // 8
            y = y1 + (y2 - y1) * step // 8
            _message(hwnd, WM_MOUSEMOVE, held, (y << 16) | x)
            time.sleep(0.025)
    finally:
        release_us = time.time_ns() // 1000
        _message(hwnd, up, 0, end)
    return release_us


def wheel(hwnd, x, y, steps):
    client_point = _point(hwnd, x, y)
    delta = steps * WHEEL_DELTA
    if not -32768 <= delta <= 32767:
        raise ValueError("wheel steps must be in -273..273")
    if not delta:
        return
    screen = W.POINT(x, y)
    _check(_client_to_screen(hwnd, C.byref(screen)), "ClientToScreen")
    if not all(-32768 <= value <= 32767 for value in (screen.x, screen.y)):
        raise ValueError("wheel position exceeds the signed Win32 screen-coordinate range")
    screen_point = ((screen.y & 0xFFFF) << 16) | (screen.x & 0xFFFF)
    # Move the game's logical cursor so it can anchor zoom at the probe point.
    _message(hwnd, WM_MOUSEMOVE, 0, client_point)
    _message(hwnd, WM_MOUSEWHEEL, (delta & 0xFFFF) << 16, screen_point)


_KEYS = {
    "[": 0xDB, "]": 0xDD,  # VK_OEM_4 / VK_OEM_6: slower and faster
    "BACKSPACE": 0x08, "TAB": 0x09, "ENTER": 0x0D, "RETURN": 0x0D,
    "SHIFT": 0x10, "CTRL": 0x11, "CONTROL": 0x11, "ALT": 0x12, "PAUSE": 0x13,
    "ESC": 0x1B, "ESCAPE": 0x1B, "SPACE": 0x20, "PAGEUP": 0x21, "PAGEDOWN": 0x22,
    "END": 0x23, "HOME": 0x24, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27,
    "DOWN": 0x28, "INSERT": 0x2D, "DELETE": 0x2E, ",": 0xBC, ".": 0xBE,
}
_KEYS.update({f"F{n}": 0x6F + n for n in range(1, 25)})
_KEYS.update({c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})


def key(hwnd, name, hold_ms=75):
    key_name = name.strip().upper()
    vk = _KEYS.get(key_name)
    if vk is None:
        raise ValueError(f"unknown key {name!r}")
    scan = _scan_code(vk, 4)  # MAPVK_VK_TO_VSC_EX
    # These navigation keys share scan codes with the keypad. Some layouts omit E0 in the API result.
    extended = (scan >> 8) == 0xE0 or key_name in {
        "PAGEUP", "PAGEDOWN", "HOME", "END", "INSERT", "DELETE",
        "LEFT", "UP", "RIGHT", "DOWN",
    }
    flags = 1 | ((scan & 0xFF) << 16) | (int(extended) << 24)
    _message(hwnd, 0x0100, vk, flags)  # WM_KEYDOWN
    try:
        time.sleep(hold_ms / 1000)
    finally:
        _message(hwnd, 0x0101, vk, flags | 0xC0000000)  # WM_KEYUP
