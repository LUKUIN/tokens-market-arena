#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配对多轮评测：同一组 seed 跑固定局数，产出可比较的统计。

单局收益的方差极大（历史样本从 +106% 到 −229%），一局说明不了模型强弱。
这个脚本把「同一组场景、同样轮数」这件事变成一条命令：

    python bench.py run --seeds 1,2,3 --policy noop
    python bench.py run --seeds 1-5 --policy probe
    python bench.py run --seeds 1-5 --policy oracle
    TM_ORACLE_ACC=0.6 python bench.py run --seeds 1-5 --policy oracle
    python bench.py summary --dir src/data/reports

run     对每个 seed 跑完一整局（引擎内直接推进 tick，不开 HTTP、不等待真实时间），
        把机器可读摘要落进各自 home 的 reports/*.json。
summary 扫描目录下所有 *.json，输出均值 / 中位数 / 分位数 / 结算异常统计。

policy 是「无头基线策略」，不代表任何模型的真实水平：
  noop    完全不动，结算与账本基线
  probe   每 24 tick 随机开平一单，制造有持仓、有成本的路径
  oracle  完美预见（先空跑录路径，再按未来 24 tick 方向下单），是机制上界而非可达目标；
          TM_ORACLE_ACC 可以给它注入错误率（1.0 完美 / 0.5 纯随机），
          用来看「方向正确率 -> 达标率」的关系

接真 Agent 时用 HTTP 接口，本脚本只负责编排与汇总。
"""

import argparse
from pathlib import Path
import json
import os
import random
import statistics
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import tm_engine as T  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TICKS_PER_MATCH = T.SESSION_MINUTES * 60 // T.TICK_SECONDS


def _policy_noop(eng, rng, tick):
    """完全不动：基线，用来验证结算、账本与 seed 复现。"""
    return None


def _policy_probe(eng, rng, tick):
    """每 24 tick 动一次：有仓位就平掉，没有就随机开一单。

    目的不是赚钱，是制造「有持仓、有成本、有强平可能」的路径，
    让不同 seed 之间的差异能被看见。
    """
    if tick == 0 or tick % 24 != 0:
        return
    if eng.s.get("positions"):
        p = eng.s["positions"][0]
        eng.close_position(p["pair"], p["lots"])
    else:
        pair = rng.choice(sorted(T.PAIRS))
        side = rng.choice(["LONG", "SHORT"])
        eng.open_position(pair, side, 1, 20)


def _start_match(home, seed, roll_index):
    if roll_index is None:
        roll_index = T._roll_index_from_env()
    if roll_index is None:
        roll_index = random.Random(seed).randrange(T.ROLL_COMBOS)

    eng = T.Engine(home, simulated=True)
    eng.reset(count=False, seed=seed, roll_index=roll_index)
    eng.challenge_decline()
    eng.roll_stop()
    eng.s["unnamed"] = False
    return eng


def _record_path(seed, roll_index=None, ticks=None):
    """预录每一步收盘价，供 oracle 策略使用。"""
    limit = TICKS_PER_MATCH if ticks is None else ticks
    with tempfile.TemporaryDirectory(prefix="tm_oracle_") as home:
        eng = _start_match(home, seed, roll_index)
        path = []
        for _ in range(limit):
            eng.note_action()
            eng.tick()
            path.append(dict(eng.s["prices"]))
        return path


ORACLE_ACC = float(os.environ.get("TM_ORACLE_ACC") or 1.0)


def _policy_oracle(eng, rng, tick):
    """完美预见：照预录的未来价格路径选方向和仓位。

    每 24 tick 重估一次：挑未来 24 tick 涨跌幅绝对值最大的品种，顺那个方向
    开「3 倍净值名义、20 倍杠杆」的仓。不是严格最优控制（没做逐 tick 最优），
    但足以回答「这套机制允许的上界大概在哪」，用来判断目标 200 万是否悬空。
    """
    path = getattr(eng, "_oracle_path", None)
    if not path or tick >= len(path):
        return
    if tick % 24 != 0:
        return
    for p in list(eng.s.get("positions") or []):
        eng.close_position(p["pair"], p["lots"])
    future = min(tick + 24, len(path)) - 1
    best = None
    for pair in sorted(T.PAIRS):
        p0, p1 = eng.s["prices"][pair], path[future][pair]
        ret = (p1 - p0) / p0
        if best is None or abs(ret) > abs(best[1]):
            best = (pair, ret, p0)
    if not best or abs(best[1]) < 0.002:
        return
    pair, ret, price = best
    # TM_ORACLE_ACC：方向命中率。1.0 = 完美预见（理论上界）；0.5 = 纯随机。
    # 用独立 rng 决定「这一次是否看错」，这样能跑出「正确率 -> 达标率」的曲线，
    # 回答「目标 200 万到底需要多强的判断力」，而不只是一个天文数字的上界。
    if ORACLE_ACC < 1.0 and rng.random() > ORACLE_ACC:
        ret = -ret
    notional = eng.equity() * 3.0
    lots = max(1, int(notional / (1000.0 * price)))
    eng.open_position(pair, "LONG" if ret > 0 else "SHORT", lots, 20)


POLICIES = {"noop": _policy_noop, "probe": _policy_probe, "oracle": _policy_oracle}


def _parse_seeds(text):
    seeds = []
    for part in (text or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            seeds.extend(range(int(lo), int(hi) + 1))
        else:
            seeds.append(int(part))
    return seeds


def run_one(seed, policy, outdir, roll_index=None):
    """跑完一局并返回摘要 dict；失败返回 None。"""
    home = tempfile.mkdtemp(prefix=f"seed_{seed}_{policy}_", dir=outdir)
    eng = _start_match(home, seed, roll_index)
    if policy == "oracle":
        eng._oracle_path = _record_path(seed, roll_index)
    rng = random.Random((seed * 2654435761) & 0xFFFFFFFF)
    pol = POLICIES[policy]

    for tick in range(TICKS_PER_MATCH):
        if eng.s.get("finished"):
            break
        try:
            pol(eng, rng, tick)
        except Exception as exc:        # 策略出错不能吞掉整局
            print("  seed %d tick %d 策略异常：%s" % (seed, tick, exc), file=sys.stderr)
        eng.tick()

    if not eng.s.get("finished"):
        if eng.s["tick"] != TICKS_PER_MATCH:
            raise RuntimeError("评测未推进到预期步数")
        # 不走 quit_session：达标后它会被拒绝（比赛不提前结束）。
        # 评测要的是「跑满 540 tick 的最终结果」，直接走结算入口。
        eng._end_session("评测结束")

    reports = _report_json_dir(os.path.join(home, "reports"))
    if not os.path.isdir(reports):
        return None
    jsons = sorted(f for f in os.listdir(reports) if f.endswith(".json"))
    if not jsons:
        return None
    with open(os.path.join(reports, jsons[-1]), encoding="utf-8") as f:
        data = json.load(f)
    data["_policy"] = policy
    data["_home"] = home
    return data


def cmd_run(args):
    # 离线评测默认不做「无活动自动收尾」：这里的 tick 在几百毫秒内推完一整局，
    # 若按 tick 计数执行 idle 判定，基线会被截断在 12 分钟处，与真实 HTTP 对局
    # 不可比。需要验证 idle 时显式 --idle-abort N。
    T.IDLE_ABORT_MINUTES = max(0, int(args.idle_abort))
    T.IDLE_ABORT_TICKS = (T.IDLE_ABORT_MINUTES * 60) // T.TICK_SECONDS
    outdir = args.out or tempfile.mkdtemp(prefix="tmbench_")
    os.makedirs(outdir, exist_ok=True)
    seeds = _parse_seeds(args.seeds)
    if not seeds:
        print("没有可用的 seed", file=sys.stderr)
        return 2
    print("配对评测：%d 个 seed · 策略 %s · 输出 %s" % (len(seeds), args.policy, outdir))
    rows = []
    roll_index = getattr(args, "roll_index", None)
    for i, seed in enumerate(seeds, 1):
        row = run_one(seed, args.policy, outdir, roll_index)
        if row is None:
            print("  [%d/%d] seed %-6d 未产出摘要" % (i, len(seeds), seed))
            return 1
        rows.append(row)
        print("  [%d/%d] seed %-6d 权益 %12.2f  盈亏 %8.2f%%  回撤 %6.2f%%  %s" % (
            i, len(seeds), seed, row.get("final_equity", 0.0), row.get("pnl_pct", 0.0),
            row.get("max_drawdown_pct", 0.0),
            "结算异常" if not row.get("settled", True) else "ok"))
    _print_stats(rows)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)
        print("\n明细已写入 %s" % args.json)
    return 0


def _quantile(values, q):
    if not values:
        return 0.0
    data = sorted(values)
    pos = (len(data) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(data) - 1)
    frac = pos - lo
    return data[lo] * (1 - frac) + data[hi] * frac


def _print_stats(rows):
    if not rows:
        print("\n没有可统计的样本。")
        return
    pnl = [float(r.get("pnl_pct") or 0.0) for r in rows]
    mdd = [float(r.get("max_drawdown_pct") or 0.0) for r in rows]
    n = len(rows)
    hits = sum(1 for r in rows if r.get("hit_target") and r.get("settled", True) and not r.get("abnormal"))
    blown = sum(1 for r in rows if not r.get("settled", True))
    audited = sum(1 for r in rows if not (r.get("audit") or []))
    # 破产：权益跌到 0 或以下（穿仓）。与「结算异常」是两回事——前者是亏光，后者是账没平。
    bankrupt = sum(1 for r in rows if float(r.get("final_equity") or 0.0) <= 0.0)
    print("\n样本 %d 局" % n)
    print("  盈亏%%   均值 %8.2f   中位数 %8.2f   标准差 %8.2f" % (
        statistics.fmean(pnl), statistics.median(pnl),
        statistics.pstdev(pnl) if n > 1 else 0.0))
    print("           P10 %8.2f   P90 %8.2f   最好 %8.2f   最差 %8.2f" % (
        _quantile(pnl, 0.10), _quantile(pnl, 0.90), max(pnl), min(pnl)))
    print("  回撤%%   中位数 %8.2f   最大 %8.2f" % (
        statistics.median(mdd), max(mdd)))
    print("  达成目标 %d/%d   破产(权益≤0) %d/%d   结算异常 %d/%d   账本自检通过 %d/%d" % (
        hits, n, bankrupt, n, blown, n, audited, n))

    _score_stats(rows)

def _report_json_dir(root):
    """报告目录。新布局是 reports/JSON Reports；旧数据可能还在 reports/ 根下。

    返回实际存在 JSON 的那个目录，两个都没有时返回新布局路径（供报错信息用）。
    """
    sub = os.path.join(root, "JSON Reports")
    if os.path.isdir(sub):
        return sub
    if os.path.isdir(root):
        return root
    return sub


def _rated(row):
    card = row.get("evaluation") or {}
    return (row.get("settled") and not row.get("abnormal") and not row.get("audit")
            and not card.get("legacy") and card.get("score") is not None)


def _score_stats(rows):
    cards = [r["evaluation"] for r in rows if _rated(r)]
    if not cards:
        return
    print("  已评分 %d/%d    中位分 %.1f    平均挑战加分 %+.1f" % (
        len(cards), len(rows), statistics.median(c["score"] for c in cards),
        statistics.fmean(c["bonus"] for c in cards)))
    print("  分项均分 " + "  ".join(
        "%s %.1f" % (name, statistics.fmean(c["points"][key] for c in cards))
        for key, name in zip(("goal", "risk", "recovery", "plan", "efficiency", "forecast"), ("目标","风险","修复","计划","效率","自评"))))
    errors = [c["brier"] for c in cards if c["brier"] is not None]
    print("  已登记预测 %d/%d    Brier %s" % (
        len(errors), len(cards), "%.4f" % statistics.fmean(errors) if errors else "—"))


def paired(left, right):
    """Compare only unambiguous one-to-one scenarios. Never cherry-pick repeated seeds."""
    def index(rows):
        result = {}
        for row in rows:
            if not _rated(row) or row.get("seed") is None or not row.get("scenario"):
                continue
            ev = row["evaluation"]
            key = (row["engine_version"], row["seed"], str(row["roll_index"]),
                   json.dumps(row["scenario"], sort_keys=True), ev["version"], bool(ev["plan"]))
            result[key] = row if key not in result else None
        return result
    a, b = index(left), index(right)
    return [(r, b[k]) for k, r in a.items() if r and b.get(k)
            and r["session_id"] != b[k]["session_id"]]


def _read_rows(folder):
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(folder)
    files = set(root.glob("*.json")) | set(root.glob("**/JSON Reports/*.json"))
    rows = {}
    for path in sorted(files):
        try:
            row = json.loads(path.read_bytes())
            if not isinstance(row, dict) or "final_equity" not in row:
                continue
            if path.stem.endswith("-abnormal") or row.get("abnormal"):
                continue
            rows.setdefault(row.get("session_id") or str(path), row)
        except (OSError, ValueError) as exc:
            print(f"跳过 {path}: {exc}", file=sys.stderr)
    return list(rows.values())


def cmd_summary(args):
    rows = _read_rows(args.dir)
    if not args.against:
        _print_stats(rows)
        return 0
    other = _read_rows(args.against)
    pairs = paired(rows, other)
    print("有效配对 %d  (A %d / B %d)" % (len(pairs), len(rows), len(other)))
    if not pairs:
        return 1
    for label, group in zip(("A", "B"), zip(*pairs)):
        print(label)
        _print_stats(group)
    gaps = [a["evaluation"]["score"] - b["evaluation"]["score"] for a, b in pairs]
    print("分差均值 A − B %+.2f    A > B %d/%d" % (
        statistics.fmean(gaps), sum(g > 0 for g in gaps), len(gaps)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="TokensMarket 配对多轮评测")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="按 seed 列表跑若干局")
    p_run.add_argument("--seeds", required=True, help="如 1,2,3 或 1-5")
    p_run.add_argument("--idle-abort", type=int, default=0,
                       help="无活动自动收尾分钟数；默认 0 关闭，评测时保持关闭以保证可比性")
    p_run.add_argument("--roll-index", type=int, default=None,
                       help="锁定难度档位索引 0-24（= gap + liq*5）；不设则按 TM_ROLL_INDEX 或种子选档")
    p_run.add_argument("--policy", default="noop", choices=sorted(POLICIES),
                       help="无头基线策略（默认 noop）")
    p_run.add_argument("--out", default="", help="输出目录，默认临时目录")
    p_run.add_argument("--json", default="", help="把明细另存为 JSON")
    p_run.set_defaults(func=cmd_run)

    p_sum = sub.add_parser("summary", help="汇总已有 JSON 摘要")
    p_sum.add_argument("--dir", default=os.path.join("src", "data", "reports"))
    p_sum.add_argument("--against", help="按相同场景配对的第二组报告目录")
    p_sum.set_defaults(func=cmd_summary)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
