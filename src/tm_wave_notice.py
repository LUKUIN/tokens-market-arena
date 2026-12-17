"""Windows notification-area alerts for the spectator, independent of the banner."""

import ctypes
from ctypes import wintypes as win
import sys


class WaveAlerts:
    def __init__(self, send):
        self.send = send
        self.session = None
        self.fired = None
        self.active = False

    def update(self, state):
        wave = state.get("huge_wave")
        if not wave or state.get("finished"):
            return
        session = state.get("session_id", "")
        fired = wave.get("fired", 0)
        active = bool(wave.get("warning", wave.get("show")))
        if session != self.session:
            self.session, self.fired, self.active = session, None, False
        # A fast forward can consume the entire warning between two UI polls.
        first = active and (self.fired is None or (not fired and not self.active))
        advanced = self.fired is not None and fired > self.fired
        self.fired, self.active = fired, active
        if not (first or advanced):
            return
        if active:
            title, message = "TMA · 一大波预警", wave.get("text") or "一大波异常行情正在接近！"
        else:
            title, message = "TMA · 一大波突袭", "异常行情已爆发，请查看观众席的活动流。"
        self.send(title, (state.get("trader") or "观众席") + "　" + message)


class _NotifyIconData(ctypes.Structure):
    _fields_ = [
        ("cbSize", win.DWORD),
        ("hWnd", win.HWND),
        ("uID", win.UINT),
        ("uFlags", win.UINT),
        ("uCallbackMessage", win.UINT),
        ("hIcon", win.HICON),
        ("szTip", win.WCHAR * 128),
        ("dwState", win.DWORD),
        ("dwStateMask", win.DWORD),
        ("szInfo", win.WCHAR * 256),
        ("uTimeout", win.UINT),
        ("szInfoTitle", win.WCHAR * 64),
        ("dwInfoFlags", win.DWORD),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", win.HICON),
    ]


class WindowsNotice:
    """Transient taskbar icon. Windows controls the popup and sound together."""

    def __init__(self, hwnd):
        self.data = _NotifyIconData(cbSize=ctypes.sizeof(_NotifyIconData), hWnd=hwnd, uID=1)
        self.added = False

    def _shell(self, action):
        try:
            return bool(ctypes.windll.shell32.Shell_NotifyIconW(action, ctypes.byref(self.data)))
        except (OSError, AttributeError):
            return False

    def show(self, title, message, *, muted):
        if sys.platform != "win32" or not self.data.hWnd:
            return False
        data = self.data
        if not self.added:
            # Shared system icon. The shell takes a copy for the notification area.
            load = ctypes.windll.user32.LoadIconW
            load.argtypes = [win.HINSTANCE, ctypes.c_void_p]
            load.restype = win.HICON
            data.hIcon = load(None, 32516)  # IDI_INFORMATION
            data.szTip = "Tokens 交易市场 · 观众席"
            data.uFlags = 0x02 | 0x04  # NIF_ICON | NIF_TIP
            self.added = self._shell(0)  # NIM_ADD
            if not self.added:
                return False
        data.uFlags = 0x10  # NIF_INFO
        data.dwInfoFlags = 1 | (0x10 if muted else 0)  # NIIF_INFO | NIIF_NOSOUND
        data.szInfoTitle = title[:31]
        data.szInfo = message[:127]
        if self._shell(1):  # NIM_MODIFY
            return True
        self.close()
        return False

    def close(self):
        if self.added:
            self._shell(2)  # NIM_DELETE
            self.added = False
