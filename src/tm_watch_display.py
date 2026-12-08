"""Physical-pixel window profiles for the Windows tkinter spectator."""

import ctypes
from ctypes import wintypes
import os
import re
import sys

_COMPACT = (1280, 720)

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32")
else:
    _user32 = None


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
    ]


if _user32 is not None:
    _user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    _user32.GetAncestor.restype = wintypes.HWND
    _user32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
    _user32.MonitorFromWindow.restype = wintypes.HMONITOR
    _user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo))
    _user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    _user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)


def enable_physical_pixels():
    """Set DPI awareness on the GUI thread before creating the Tk window."""
    set_context = getattr(_user32, "SetThreadDpiAwarenessContext", None)
    if set_context is None:
        return False
    set_context.argtypes = (wintypes.HANDLE,)
    set_context.restype = wintypes.HANDLE
    # Per-monitor V2, with V1 for early Windows 10 releases.
    return bool(set_context(-4) or set_context(-3))


def parse_override(value):
    match = re.fullmatch(r"\s*([0-9]+)\s*[xX×]\s*([0-9]+)\s*", value or "")
    if match is None:
        return None
    try:
        width, height = map(int, match.groups())
    except ValueError:
        return None
    if not (_COMPACT[0] <= width <= 2**31 - 1 and _COMPACT[1] <= height <= 2**31 - 1):
        return None
    return width, height


def profile_size(screen, work, requested=None):
    """Select the WPF profile and fit its outer dimensions into the work area."""
    width, height = screen
    if requested is None:
        if width >= 2560 and height >= 1440:
            requested = (1920, 1080)
        elif width >= 1920 and height >= 1080:
            requested = (1600, 900)
        else:
            requested = _COMPACT
    width, height = requested
    scale = min(1, work[0] / width, work[1] / height)
    return max(1, int(width * scale)), max(1, int(height * scale))


class WindowsDisplay:
    def __init__(self, root, requested=None):
        self.root = root
        root.update_idletasks()
        # Tk's winfo ID belongs to the client. The root ancestor is the outer frame.
        self.window = _user32.GetAncestor(root.winfo_id(), 2)
        self.override = parse_override(os.environ.get("TM_WATCH_SIZE"))
        self.requested = requested or self.override

    def fit(self, *, center=False):
        monitor = _user32.MonitorFromWindow(self.window, 2)
        info = _MonitorInfo(size=ctypes.sizeof(_MonitorInfo))
        bounds = wintypes.RECT()
        if not (_user32.GetMonitorInfoW(monitor, ctypes.byref(info))
                and _user32.GetWindowRect(self.window, ctypes.byref(bounds))):
            return None

        screen = info.monitor
        work = info.work
        work_width, work_height = work.right - work.left, work.bottom - work.top
        if work_width <= 0 or work_height <= 0:
            return None
        width, height = profile_size((screen.right - screen.left, screen.bottom - screen.top),
                                     (work_width, work_height), self.requested)
        actual = bounds.right - bounds.left, bounds.bottom - bounds.top
        if center:
            x = work.left + (work_width - width) // 2
            y = work.top + (work_height - height) // 2
        elif (width, height) != actual:
            x = min(max(bounds.left, work.left), work.right - width)
            y = min(max(bounds.top, work.top), work.bottom - height)
        else:
            return actual
        if (width, height) != actual:
            # Tk geometry sizes the client, while the profiles size the whole frame.
            # Keep Tk's geometry manager in control of the client size.
            client = wintypes.RECT()
            if not _user32.GetClientRect(self.window, ctypes.byref(client)):
                return actual
            client_width = max(1, width - (actual[0] - client.right))
            client_height = max(1, height - (actual[1] - client.bottom))
            self.root.geometry(f"{client_width}x{client_height}")
            self.root.update_idletasks()
        # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE, with a physical screen origin.
        _user32.SetWindowPos(self.window, None, x, y, 0, 0, 0x0015)
        _user32.GetWindowRect(self.window, ctypes.byref(bounds))
        return bounds.right - bounds.left, bounds.bottom - bounds.top
