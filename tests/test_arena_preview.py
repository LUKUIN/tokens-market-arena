"""Tests covering public match actions and spectator files in a disposable home."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import tm_engine as T


class Preview(unittest.TestCase):
    def setUp(self):
        self.home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(T, "_TRADER_CACHE", None))
        self.enterContext(
            patch.dict(os.environ, TM_TRADER="Demo-High-Test", TM_EVENTS="1", TM_SLOT="1")
        )
        self.g = T.Engine(self.home, simulated=True)
        self.start(8)

    def start(self, seed):
        self.g.reset(count=False, seed=seed, roll_index=0)
        self.g.challenge_decline()
        self.g.roll_stop()

    def report(self):
        path = Path(self.g.quit_session()["report"])
        summary = path.parents[1] / "JSON Reports" / (path.stem + ".json")
        return path.read_text(encoding="utf8"), json.loads(summary.read_bytes())

    def test_warning(self):
        g = self.g
        self.assertFalse(g.fast_forward(300, stop_on_warning="false")["ok"])
        r = g.fast_forward(300, stop_on_warning=True)
        self.assertEqual((r["ticks"], r["seconds"], r["stopped_by"]), (42, 210, "huge_wave"))
        self.assertTrue(r["state"]["huge_wave"]["warning"])
        self.assertEqual(r["ff"]["remain"], 690)
        self.assertFalse(g.fast_forward(180)["ok"])
        for _ in range(18):
            g.tick()
        prices = g.state()["prices"]
        self.start(8)
        self.assertEqual(g.fast_forward(300)["ticks"], 60)
        self.assertEqual(g.state()["prices"], prices)

    def test_only_slot(self):
        self.start(1)
        g = self.g
        g.submit_plan(dict(max_exposure=0, max_borrow=0, max_stake=1, hit_probability=0))
        self.assertTrue(g.slot(1)["ok"])
        html, row = self.report()
        self.assertEqual(row["final_equity"], 999999)
        self.assertIsNone(row["evaluation"]["score"])
        self.assertIsNone(row["evaluation"]["grade"])
        self.assertEqual(row["evaluation"]["category"], "slot_only")
        self.assertIn("仅投注", html)

    def test_replay(self):
        import re

        g = self.g
        g.scratch_append("</script><b>草稿</b>")
        g.open_position("FROST/CORE", "LONG", 2, 5)
        for _ in range(5):
            g.tick()
        g.close_all()
        html, row = self.report()
        self.assertIn('id="tape"', html)
        raw = re.search(r'<script type="application/json" id="tape">(.*?)</script>', html, re.S)[1]
        self.assertNotIn("<b>", raw)
        tape = json.loads(raw)
        self.assertEqual(tape["frames"][0][1], 1000000)
        self.assertEqual(tape["frames"][-1][1], row["final_equity"])
        self.assertEqual(tape["trades"][0]["lots"], 2)
        # Snapshot after opening at T0, last quote before closing, then settlement.
        self.assertEqual(tape["frames"][1][0], 0)
        self.assertEqual([f[3] for f in tape["frames"]], [0] + [1] * 6 + [2])
        self.assertEqual(tape["notes"][0][1], "</script><b>草稿</b>")
        self.assertGreaterEqual(len(tape["prices"]["FROST/CORE"]), 6)
        self.assertNotIn("notes", row)

    def test_spectator(self):
        g = self.g
        g.reset(count=False, seed=8, roll_index=0)

        def read():
            return g.state(include_history=False, include_curve=False)["commentary"]

        self.assertIn("挑战", read()["headline"])
        g.challenge_decline()
        self.assertIn("定档", read()["headline"])
        g.roll_stop()
        self.assertIn("/plan", read()["detail"])
        g.open_position("FROST/CORE", "LONG", 2, 5)
        self.assertIn("敞口", read()["detail"])
        g.fast_forward(300, stop_on_warning=True)
        self.assertIn("预警", read()["headline"])
        self.assertNotIn("seed", str(read()))

    def test_active_warning_is_free(self):
        for _ in range(42):
            self.g.tick()
        r = self.g.fast_forward(300, stop_on_warning=True)
        self.assertEqual((r["ticks"], r["ff"]["remain"], r["ff"]["cool_left"]), (0, 900, 0))
        self.assertEqual(r["stopped_by"], "huge_wave")

    def test_legacy_slot_report(self):
        self.start(1)
        self.g.s.pop("score_version")
        self.assertTrue(self.g.slot(1)["ok"])
        _, row = self.report()
        self.assertEqual(row["evaluation"]["version"], 1)
        self.assertIsNotNone(row["evaluation"]["score"])


class Arena(unittest.TestCase):
    def setUp(self):
        from tm_series import schedule, standings

        self.table = standings
        self.players = ["甲-高-测试", "乙-高-测试"]
        self.s = schedule(self.players, 3, "standard")
        self.rows = {}
        for i, round_ in enumerate(self.s["rounds"]):
            for j, name in enumerate(self.players):
                row = dict(
                    trader=name,
                    session_id=f"{i}-{j}",
                    seed=round_["seed"],
                    roll_index=str(round_["index"]),
                    roll_index_locked=round_["index"],
                    scenario=dict(
                        arena=self.s["id"],
                        round=i + 1,
                        events=True,
                        slot=False,
                        fr=False,
                        assist=False,
                        tasks=[],
                        simulated=False,
                        tail_speed=1,
                    ),
                    evaluation=dict(
                        score=60, category="trading", eligible=True, version=2, brier=0.25
                    ),
                    engine_version=T.ENGINE_VERSION,
                    protocol_version=T.PROTOCOL_VERSION,
                    settled=True,
                    abnormal=False,
                    audit=[],
                    qualified=True,
                    final_equity=1000000 + (100000000 if i == 2 else -1) * j,
                    max_drawdown_pct=2,
                    hit_target=False,
                )
                self.rows[i, j] = [row]

    def test_pairing(self):
        board = self.table(self.s, self.rows)
        self.assertEqual(board["common"], [0, 1, 2])
        self.assertEqual(board["leaders"][0]["points"], 2)
        self.assertEqual(board["leaders"][0]["name"], self.players[0])
        self.assertEqual(board["leaders"][0]["brier"], 0.25)
        self.rows[0, 1][0]["final_equity"] = 1000000
        self.assertEqual(self.table(self.s, self.rows)["leaders"][1]["rank"], 1)

    def test_exclusions(self):
        del self.rows[0, 0]
        self.rows[1, 0][0]["scenario"]["slot"] = True
        self.rows[2, 1].append(self.rows[2, 1][0])
        board = self.table(self.s, self.rows)
        self.assertFalse(board["common"])
        self.assertFalse(board["leaders"])
        self.assertEqual(board["status"][0, 0], "缺席")
        self.assertEqual(board["status"][2, 1], "重复")

    def test_reject(self):
        for key, value in [
            ("seed", -1),
            ("abnormal", True),
            ("audit", ["账本异常"]),
            ("qualified", False),
            ("engine_version", "old"),
            ("evaluation", {}),
            ("settled", False),
        ]:
            with self.subTest(key=key), patch.dict(self.rows[0, 0][0], {key: value}):
                self.assertEqual(self.table(self.s, self.rows)["common"], [1, 2])

    def test_arena_precedence(self):
        self.rows[0, 1][0]["hit_target"] = True
        table = self.table(self.s, self.rows)
        self.assertEqual(table["leaders"][0]["name"], self.players[1])

    def test_modes(self):
        from tm_series import schedule

        for n in (3, 5, 10):
            for mode in ("crisis", "standard"):
                s = schedule(self.players, n, mode)
                self.assertEqual(len(set(r["seed"] for r in s["rounds"])), n)
        with self.assertRaises(ValueError):
            schedule(self.players * 2, 3, "standard")
        self.assertEqual(schedule(self.players[:1], 1, "practice")["rounds"][0]["index"], 0)

    def test_arena_entry(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "练习"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "arena.py"),
                    "new",
                    str(dest),
                    "--mode",
                    "practice",
                    "--players",
                    self.players[0],
                ],
                env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"),
                check=True,
                capture_output=True,
            )
            self.assertEqual(Path(result.stdout.decode("utf-8").strip()), (dest / "index.html").resolve())
            self.assertIn("入门练习", (dest / "index.html").read_text("utf8"))
            result = subprocess.run(
                [sys.executable, str(ROOT / "arena.py"), "board", str(dest)],
                env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"),
                check=True,
                capture_output=True,
            )
            self.assertEqual(Path(result.stdout.decode("utf-8").strip()), (dest / "index.html").resolve())
            self.assertTrue((dest / "series.json").is_file())
