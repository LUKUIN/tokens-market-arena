"""Public engine, settlement and JSON/HTML export contracts."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tm_engine as T


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(T, "_TRADER_CACHE", None))
        self.enterContext(patch.dict(os.environ, TM_TRADER="Test-High-Codex", TM_SLOT="1"))
        self.game = T.Engine(self.home, simulated=True)
        self.game.reset(count=False, seed=8, roll_index=1)
        self.game.challenge_decline()
        self.game.roll_stop()

    def summary(self, path):
        html = Path(path)
        self.html = html.read_text(encoding="utf-8")
        return json.loads((html.parents[1] / "JSON Reports" / (html.stem + ".json")).read_bytes())

    def test_interrupted_run_is_never_a_win(self):
        self.game.s["balance"] = 2200000
        data = self.summary(self.game.abnormal_exit_report())
        self.assertFalse(data["hit_target"])
        self.assertFalse(data["settled"])

    def test_instant_loss_is_measured_from_starting_cash(self):
        self.game.s["balance"] = 750000
        self.assertEqual(self.game.state()["max_drawdown"], 25)
        data = self.summary(self.game.quit_session()["report"])
        self.assertEqual(data["max_drawdown_pct"], 25)
        self.assertEqual(data["peak_equity"], 1000000)

    def test_plan_is_locked_before_risk_and_records_same_tick_roundtrip(self):
        g = self.game
        plan = dict(max_exposure=0, max_borrow=0, max_stake=0, hit_probability=0.2)
        self.assertFalse(g.submit_plan(dict(plan, hit_probability=float("nan")))["ok"])
        self.assertTrue(g.submit_plan(plan)["ok"])
        self.assertTrue(g.open_position("FROST/CORE", "LONG", 1, 5)["ok"])
        self.assertTrue(g.close_all()["ok"])
        self.assertFalse(g.submit_plan(dict(plan, max_exposure=4))["ok"])
        self.assertTrue(g.borrow(1000)["ok"])
        self.assertTrue(g.slot(10)["ok"])
        self.assertEqual(sorted(g.state()["decision"]["breaches"]), ["max_borrow", "max_exposure", "max_stake"])
        g.scratch_append("original note")
        data = self.summary(g.quit_session()["report"])
        r = data["evaluation"]
        self.assertEqual(r["points"]["plan"], 0)
        self.assertEqual(r["points"]["forecast"], 9.6)
        self.assertAlmostEqual(sum(r["points"].values()), r["base"])
        self.assertEqual(r["score"], r["base"])
        self.assertIn('id="evaluation"', self.html)
        g.reset(count=False)
        g.scratch_append("unrelated session")
        replay = T.Engine.reexport_report(self.home, data["session_id"])
        self.assertEqual(self.summary(replay["html"]["path"])["evaluation"], r)
        self.assertIn("original note", self.html)
        self.assertNotIn("unrelated session", self.html)

    def test_cents_and_plan_idempotency(self):
        g = self.game
        plan = dict(max_exposure=1, max_borrow=0, max_stake=3.3, hit_probability=0.4)
        self.assertFalse(g.submit_plan(plan, expected_session="not-this-run")["ok"])
        self.assertTrue(g.submit_plan(plan, request_id="decl")["ok"])
        self.assertTrue(g.submit_plan(plan, request_id="decl")["replayed"])
        g.slot(1.1)
        g.slot(2.2)
        self.assertEqual(g.state()["decision"]["breaches"], [])

    def test_same_tick_slot_drawdown_and_cash_vs_target(self):
        g = self.game
        with patch.object(g._player_rng, "random", side_effect=[0.1, 0.88, 0.5]):
            g.slot(200000)
            g.slot(200000)
        st = g.state()
        self.assertEqual(st["decision"]["slot_net"], 600000)
        self.assertEqual(st["decision"]["slot_gap"], -125000)
        self.assertEqual(st["max_drawdown"], 20)
        data = self.summary(g.quit_session()["report"])
        self.assertEqual(data["evaluation"]["points"]["risk"], 16)
        self.assertEqual(data["evaluation"]["points"]["recovery"], 0)

    def test_benchmark_pairs_only_matching_scenarios(self):
        import bench
        self.game.open_position("FROST/CORE", "LONG", 1, 5)
        row = self.summary(self.game.quit_session()["report"])
        other = dict(row, session_id="other")
        self.assertEqual(len(bench.paired([row], [other])), 1)
        self.assertFalse(bench.paired([row], [dict(other, seed=123)]))
        self.assertFalse(bench.paired([row], [dict(other, scenario=dict(row["scenario"], slot=False))]))
        self.assertFalse(bench.paired([row], [dict(other, abnormal=True)]))
        self.assertFalse(bench.paired([row, dict(row, session_id="repeat")], [other]))

    def test_pressure_window_uses_game_seconds_even_after_acceleration(self):
        g = self.game
        g.open_position("FROST/CORE", "LONG", 1, 5)
        g.close_all()
        g.s["equity_curve"] = [
            {"tick": i, "seconds": i*1.25, "equity": max(960000, 1000000-i*20000),
             "before": 500000, "exposure": i*1000, "target": 2000000}
            for i in range(1, 148)]
        data = self.summary(g.quit_session()["report"])
        pressure = data["evaluation"]["pressure"]
        self.assertEqual(pressure["tick"], 2)
        self.assertEqual(pressure["end_tick"], 146)
        self.assertEqual(pressure["delta"], -354000)
        self.assertTrue(pressure["complete"])

    def test_challenge_bonus_does_not_turn_a_miss_into_a_win(self):
        g = self.game
        g.reset(count=False, seed=21, roll_index=1)
        g.challenge_accept()
        g.roll_stop()
        g.submit_plan(dict(max_exposure=2000000, max_borrow=0, max_stake=0, hit_probability=.5))
        g.open_position("FROST/CORE", "LONG", 1, 5)
        g.close_all()
        data = self.summary(g.quit_session()["report"])
        ev = data["evaluation"]
        self.assertFalse(data["hit_target"])
        self.assertGreater(ev["bonus"], 0)
        self.assertEqual(ev["bonus"], 2*data["challenge"]["cleared"])
        self.assertEqual(ev["score"], round(ev["base"]+ev["bonus"],1))
        self.assertIn('class="eval-bonus"', self.html)

    def test_loan_interest_stays_out_of_market_pnl(self):
        self.game.borrow(100000)
        for _ in range(8):
            self.game.tick()
        data = self.summary(self.game.quit_session()["report"])
        self.assertGreater(data["loan_interest"], 0)
        self.assertEqual(data["gross_market_pnl"], 0)
        self.assertIsNone(data["evaluation"]["grade"])
