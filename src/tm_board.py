"""Offline standings with links to the original reports."""

from html import escape
from urllib.parse import quote

from tm_engine import GAP_LEVELS, LIQ_LEVELS
from tm_series import MODES, standings


def board(series, rows, links):
    table = standings(series, rows)
    total = len(series["rounds"])
    done = len(table["common"])
    demo = series["demo"]
    practice = series["mode"] == "practice"
    title = MODES[series["mode"]]
    tag = "脚本演示 · 非模型成绩" if demo else "单局练习" if practice else "同场评测"
    phase = (
        "练习记录"
        if practice
        else "最终排名"
        if done == total
        else "暂列排名"
        if done
        else "等待首轮配齐"
    )
    scores = []
    for r in table["leaders"]:
        b = "—" if r["brier"] is None else f"{r['brier']:.3f}"
        scores.append(f"""<tr><td><b>{r["rank"]:02}</b></td><th>{escape(r["name"])}</th>
            <td class="points">{float(r["points"]):.2f}</td><td>{r["hits"]} / {done}</td>
            <td>{r["equity"]:,.0f}</td><td>{r["drawdown"]:.2f}%</td>
            <td>{r["score"]:.1f}</td><td>{b} <small>({r["forecasts"]}/{done})</small></td></tr>""")
    labels = "".join(f"<th>{escape(name)}</th>" for name in series["players"])
    rounds = []
    for i, spec in enumerate(series["rounds"]):
        idx = spec["index"]
        level = GAP_LEVELS[idx % 5][0] + " / " + LIQ_LEVELS[idx // 5][0]
        cells = []
        for j, _ in enumerate(series["players"]):
            key = (i, j)
            status = table["status"][key]
            value = status
            color = "pending"
            if status == "有效":
                row = rows[key][0]
                pnl = row["final_equity"] - 1_000_000
                value = ("达标 · " if row["hit_target"] else "") + f"{pnl:+,.2f}"
                color = "gain" if pnl >= 0 else "loss"
            if key in links:
                value = f'<a href="{quote(links[key])}#replay">{value} ↗</a>'
            cells.append(f'<td class="{color}">{value}</td>')
        label = "完成" if practice else "计分"
        if i not in table["common"]:
            label = "未配齐" if not practice else "待完成"
        rounds.append(
            f"<tr><th>R{i + 1:02}　<small>{label}</small></th><td>{level}</td>{''.join(cells)}</tr>"
        )
    ranks = (
        ""
        if practice
        else f"""
    <section><h2>{phase}</h2><div><table>
    <thead><tr><th>名次</th><th>参赛者</th><th>积分</th><th>达标</th><th>权益中位数</th><th>平均回撤</th><th>决策均分</th><th>Brier（覆盖）</th></tr></thead>
    <tbody>{"".join(scores)}</tbody></table></div>
    <p>每轮与其他选手逐一比较，达标优先，其次看结算权益。胜 1 分，平 0.5 分，负 0 分，取对手均值。累计同分并列。</p>
    </section>"""
    )
    intro = (
        "先拒绝附加挑战，再定档。可在首次交易前登记计划，结束后点开战报回看。"
        if practice
        else "全员有效的轮次才计分。积分按轮累加，单次极端盈亏最多影响一分。"
    )
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tokens 竞技场 · {title}</title><style>{STYLE}</style>
    <main><header><div><strong>TOKENS　/　ARENA</strong>　 <span>{tag}</span>
    <h1>{title} <em>· {total} 局</em></h1>{intro}</div>
    <div class="meter"><b>{done} / {total}</b><br>{"有效局" if practice else "共同有效轮次"}
    <div class="track"><div style="width:{100 * done / total}%"></div></div></div></header>
    {ranks}
    <section><h2>逐局净盈亏　<small>点击 ↗ 打开该局回放</small></h2>
    <div><table><thead><tr><th>轮次</th><th>跳空 / 流动性</th>{labels}</tr></thead>
    <tbody>{"".join(rounds)}</tbody></table></div>
    <p>每轮固定同一种子和难度。附加挑战、优惠融资、老虎机和场外援助关闭。{"练习关闭随机事件。" if practice else "达标后不加速。"}</p></section>
    <details><summary>如何看这份成绩</summary>
    <p>同一轮共享行情起点和随机序列，决策时机、仓位和执行成本仍会带来差异。少量样本不足以推断模型的整体能力。</p>
    <p>决策均分仅作参考。Brier 为已登记达标概率与实际结果的均方误差，越低越好。括号表示登记局数 / 有效轮次，缺失预测不当作零误差。</p>
    <p>缺席、重复、异常退出、规则不符、账本异常和无交易评分均需单独核查。赛程未齐时只给暂列结果。</p></details>
    <footer>TMA　/　{escape(series["version"])}　 ·　{escape(series["id"])}　 ·　离线快照</footer>
    </main></html>"""


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#eff3f9;color:#172641;font:15px/1.7 'Segoe UI','Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1200px;margin:auto;padding:32px 24px}
header,section,details{padding:24px 30px;background:white;border-radius:18px;margin:0 0 18px;box-shadow:0 5px 28px #29395309}
header{display:flex;flex-wrap:wrap;align-items:center;gap:16px;justify-content:space-between;background:linear-gradient(115deg,#102442,#184577);color:#c6dcf5}
strong{letter-spacing:2px;color:#89ede1}span{color:white;background:#ffffff19;border-radius:6px;padding:5px 10px;font-size:13px}
h1{font-size:34px;margin:12px 0 2px;color:white}em{font-style:normal;font-weight:400;color:#a7c5ea}
.meter{min-width:180px}.meter b{font-size:30px;color:white}.track{height:6px;background:#ffffff30;border-radius:5px;margin-top:10px}.track div{height:100%;border-radius:5px;background:#60e5d1}
h2{font-size:20px;margin:0 0 14px}small,p,footer{font-size:13px;font-weight:400;color:#546987}
section>div{overflow-x:auto}table{width:100%;text-align:right;white-space:nowrap;border-collapse:collapse}th,td{padding:12px 14px;border-bottom:1px solid #e6ecf4}
thead{color:#445a78;font-size:13px;background:#f3f6fb}th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr:hover{background:#f6f9fc}tbody b,.points{color:#125bc2;font-weight:700;font-size:18px}
a{color:inherit;text-decoration:none;border-bottom:1px dotted}a:hover{border-bottom-style:solid}
.gain{color:#007a63}.loss{color:#be3c45}.pending{color:#926211}
summary{cursor:pointer;font-weight:600}p{margin:14px 0 0}footer{text-align:center}
@media(max-width:720px){main{padding:12px}section,header,details{padding:16px}.meter{width:100%}h1{font-size:26px}}
"""
