import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


class TestSpectatorDisplayProfile(unittest.TestCase):
    def test_resolution_tiers_use_physical_screen_pixels(self):
        from tm_watch_display import profile_size

        for screen, expected in (
            ((2560, 1440), (1920, 1080)),
            ((3440, 1440), (1920, 1080)),
            ((1920, 1080), (1600, 900)),
            ((2560, 1080), (1600, 900)),
            ((1366, 768), (1280, 720)),
        ):
            with self.subTest(screen=screen):
                self.assertEqual(profile_size(screen, screen), expected)

    def test_fit_and_fixed_size_override_match_wpf(self):
        from tm_watch_display import parse_override, profile_size

        self.assertIsNone(parse_override("1279x720"))
        self.assertIsNone(parse_override("bad"))
        self.assertEqual(parse_override(" 1600 × 900 "), (1600, 900))
        self.assertEqual(profile_size((2560, 1440), (2560, 1400), (1280, 720)), (1280, 720))
        self.assertEqual(profile_size((1366, 768), (1366, 695)), (1235, 695))
