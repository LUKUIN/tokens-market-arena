"""Short, read-only match commentary shared by both spectators."""


def commentary(st):
    def line(title, detail):
        return {"headline": title, "detail": detail}

    d = st["decision"]
    if st["finished"]:
        return line("本局结束", "查看赛后报告的回放、交易明细与结算结果。")
    if st["challenge"]["stage"] == "ask":
        if st["arena_round"]:
            return line(
                "同场赛 · 确认开局",
                "赛程已锁定，调用 POST /challenge/decline，再调用 POST /roll/stop。",
            )
        return line(
            "等待选择挑战",
            "初次参赛可先拒绝附加挑战，专注交易。\nPOST /challenge/decline 或 /challenge/accept",
        )
    if not st["rolled"]:
        return line("等待行情定档", "定档后开始计时。等待自动定档，或调用 POST /roll/stop。")
    risk = f"名义敞口 {d['exposure']:,.0f} Tokens，距离目标 {d['gap']:+,.0f}。"
    if st["margin_call_remain"] is not None:
        return line(
            f"正在追缴保证金 · 余 {st['margin_call_remain']} 步",
            risk + " 保证金水平过低可能提前强平。",
        )
    if st["huge_wave"]["warning"]:
        return line(
            "事件预警 · 即将集中爆发", risk + " 快进可传 stop_on_warning=true，遇到预警就停。"
        )
    if d["plan_open"]:
        return line(
            "可登记交易计划",
            "第 60 步结束前，首次开仓、借款或投注前可提交一次 POST /plan。\n未登记仍可交易，计划和预测没有得分。",
        )
    if d["gap"] <= 0:
        return line("权益已过目标线", risk + " 最终结果以平仓还款后的结算权益为准。")
    if st["hit_at_tick"] is not None:
        return line("已从目标线上方回落", risk + " 曾经达标不会锁定胜局。")
    if not st["positions"]:
        return line(
            "目前空仓" if st["closed_n"] else "等待首笔交易",
            risk + " 下单可用 POST /open，只有投注的对局不参与交易评分。",
        )
    dd = 100 * (1 - st["equity"] / max(1, st["peak_equity"]))
    if dd > 5:
        return line(f"权益从峰值回落 {dd:.1f}%", risk + " 当前回撤按本局最高权益计算。")
    p = max(st["positions"], key=lambda x: abs(x["upnl"]))
    return line(
        f"{p['pair']} 浮盈亏 {p['upnl']:+,.0f}",
        risk + " 当前浮盈亏绝对值最大的持仓，未计未来平仓成本。",
    )
