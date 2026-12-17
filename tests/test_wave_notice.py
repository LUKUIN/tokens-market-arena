"""Viewer warning contract. Windows delivery is replaced by a silent recorder."""

import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tm_wave_notice import WaveAlerts


class WaveTests(unittest.TestCase):
    def setUp(self):
        self.send = Mock()
        self.alerts = WaveAlerts(self.send)

    def poll(self, fired, warning, session="first", finished=False):
        self.alerts.update(
            dict(
                session_id=session,
                trader="模型甲",
                finished=finished,
                huge_wave=dict(fired=fired, warning=warning, text="一大波异常行情正在接近！"),
            )
        )

    def test_one_alert_per_warning_even_when_minimized(self):
        self.poll(0, False)
        for _ in range(35):
            self.poll(1, True)
        self.poll(1, False)
        self.assertEqual(self.send.call_count, 1)
        title, body = self.send.call_args.args
        self.assertIn("一大波", title)
        self.assertIn("模型甲", body)
        self.assertIn("接近", body)
        self.poll(2, True)
        self.assertEqual(self.send.call_count, 2)

    def test_skip_past_warning_or_reconnect(self):
        self.poll(1, False)  # joined mid-session, no replay of old warnings
        self.send.assert_not_called()
        self.poll(2, False)
        self.poll(2, False)
        self.send.assert_called_once()
        self.assertIn("已爆发", self.send.call_args.args[1])
        self.poll(3, True, finished=True)
        self.assertEqual(self.send.call_count, 1)
        self.poll(1, True, "new")
        self.poll(2, True, "new")
        self.poll(2, False, "new")
        self.assertEqual(self.send.call_count, 3)

    @unittest.skipUnless(sys.platform == "win32", "Win32 shell")
    def test_windows_sound_is_opt_out_and_icon_is_removed(self):
        import ctypes
        from unittest.mock import patch
        import tm_wave_notice as native

        requests = []

        def record(action, ptr):
            data = ptr._obj
            requests.append((action, data.dwInfoFlags, data.szInfoTitle, data.szInfo))
            return 1

        with patch.object(ctypes.windll.shell32, "Shell_NotifyIconW", side_effect=record):
            icon = native.WindowsNotice(1234)
            for muted in (False, True):
                icon.show("TMA · 一大波预警", "测试", muted=muted)
                self.assertEqual(
                    requests[-1], (1, 0x11 if muted else 1, "TMA · 一大波预警", "测试")
                )
            icon.close()
            icon.close()
            self.assertEqual([a[0] for a in requests], [0, 1, 1, 2])

    @unittest.skipUnless(sys.platform == "win32", "Win32 shell")
    def test_shell_unavailable_does_not_break_the_viewer(self):
        import ctypes
        from unittest.mock import patch
        from tm_wave_notice import WindowsNotice

        icon = WindowsNotice(1234)
        with patch.object(
            ctypes.windll.shell32, "Shell_NotifyIconW", side_effect=OSError("offline")
        ):
            self.assertFalse(icon.show("TMA", "测试", muted=True))
            icon.close()
