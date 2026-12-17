"""Fixed blocks of common scenarios. Each complete block carries one point."""

import math
import secrets
from collections import Counter
from fractions import Fraction
from statistics import mean, median

from tm_contestant import parse_contestant_id
from tm_engine import ENGINE_VERSION, PROTOCOL_VERSION

MODES = {"practice": "入门练习", "standard": "综合赛", "crisis": "危机赛"}
LEVELS = {
    "practice": (0,),
    "standard": (0, 12, 24, 4, 20, 6, 18, 8, 16, 13),
    "crisis": (19, 23, 24, 18, 22, 14, 21, 9, 20, 4),
}


def schedule(players, count, mode, *, demo=False):
    players = [parse_contestant_id(p) for p in players]
    if None in players or len({p.casefold() for p in players}) != len(players):
        raise ValueError("请使用不同的 模型名-思考强度-平台 标识，每人不超过 60 字。")
    if mode == "practice":
        if len(players) != 1 or count != 1:
            raise ValueError("练习为单人单局。")
    elif mode not in MODES or count not in (3, 5, 10) or len(players) < 2:
        raise ValueError("综合赛与危机赛至少两人，局数可选 3、5、10。")
    seeds = secrets.SystemRandom().sample(range(1, 2**31), count)
    return dict(
        id=secrets.token_hex(8),
        mode=mode,
        demo=demo,
        players=players,
        version=ENGINE_VERSION,
        protocol=PROTOCOL_VERSION,
        rounds=[dict(index=k, seed=v) for k, v in zip(LEVELS[mode], seeds)],
    )


def _status(s, i, name, r):
    spec = s["rounds"][i]
    if (
        not isinstance(r, dict)
        or not isinstance(r.get("session_id"), str)
        or not r["session_id"]
        or type(r.get("hit_target")) is not bool
    ):
        return "损坏"
    if (
        r.get("abnormal") is not False
        or r.get("abnormal_exits")
        or r.get("settled") is not True
        or r.get("qualified") is not True
    ):
        return "异常"
    if r.get("audit") != [] or r.get("settle_warnings"):
        return "待核账"
    expected = dict(
        arena=s["id"],
        round=i + 1,
        events=s["mode"] != "practice",
        slot=False,
        fr=False,
        assist=False,
        tasks=[],
        simulated=s["demo"],
        tail_speed=1,
    )
    if (
        r.get("trader") != name
        or r.get("engine_version") != s["version"]
        or r.get("protocol_version") != s["protocol"]
        or r.get("seed") != spec["seed"]
        or r.get("roll_index_locked") != spec["index"]
        or r.get("roll_index") != str(spec["index"])
        or r.get("scenario") != expected
    ):
        return "条件不符"
    card = r.get("evaluation")
    if not isinstance(card, dict) or card.get("version") != 2 or card.get("category") != "trading":
        return "无交易评分"
    if not card.get("eligible") or card.get("legacy") or card.get("score") is None:
        return "无资格"
    for n in (r.get("final_equity"), r.get("max_drawdown_pct"), card["score"]):
        if type(n) not in (int, float) or not math.isfinite(n):
            return "损坏"
    b = card.get("brier")
    if b is not None and (type(b) not in (int, float) or not 0 <= b <= 1):
        return "损坏"
    return "有效"


def standings(s, rows):
    status, common, leaders = {}, [], []
    ids = Counter(
        r["session_id"]
        for group in rows.values()
        for r in group
        if isinstance(r, dict) and isinstance(r.get("session_id"), str)
    )
    for i in range(len(s["rounds"])):
        for j, name in enumerate(s["players"]):
            group = rows.get((i, j), [])
            state = (
                "缺席" if not group else "重复" if len(group) > 1 else _status(s, i, name, group[0])
            )
            if state == "有效" and ids.get(group[0]["session_id"], 0) != 1:
                state = "重复"
            status[i, j] = state
        if all(status[i, j] == "有效" for j in range(len(s["players"]))):
            common.append(i)
    if common and s["mode"] != "practice":
        for j, name in enumerate(s["players"]):
            entries = [rows[i, j][0] for i in common]
            points = Fraction()
            for i, entry in zip(common, entries):
                x = (entry["hit_target"], entry["final_equity"])
                for k in range(len(s["players"])):
                    if k != j:
                        other = rows[i, k][0]
                        y = (other["hit_target"], other["final_equity"])
                        points += Fraction(2 if x > y else int(x == y), 2 * (len(s["players"]) - 1))
            errors = [
                r["evaluation"]["brier"]
                for r in entries
                if r["evaluation"].get("brier") is not None
            ]
            leaders.append(
                dict(
                    name=name,
                    points=points,
                    hits=sum(bool(r["hit_target"]) for r in entries),
                    equity=median(r["final_equity"] for r in entries),
                    drawdown=mean(r["max_drawdown_pct"] for r in entries),
                    brier=mean(errors) if errors else None,
                    forecasts=len(errors),
                    score=mean(r["evaluation"]["score"] for r in entries),
                )
            )
        leaders.sort(key=lambda r: -r["points"])
        for k, r in enumerate(leaders):
            r["rank"] = (
                leaders[k - 1]["rank"] if k and r["points"] == leaders[k - 1]["points"] else k + 1
            )
    return dict(common=common, leaders=leaders, status=status)
