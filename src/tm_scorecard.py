"""Static, standalone scorecard. All dynamic labels are generated from numeric evidence."""
from tm_evaluation import GRADES

STYLE = """
body {background:linear-gradient(135deg,var(--accent-soft),var(--bg) 36%,var(--bg)) fixed}
.hero {padding:clamp(18px,2.1vw,27px)}
.hero h1 {font-size:clamp(22px,2.2vw,31px)}
.hero::before {background:linear-gradient(90deg,var(--accent),#8181d7)}
.hero .meta {margin-top:15px}
.card .v {font-size:clamp(18px,2.3vw,32px)}
.card .v .eval-grade {display:inline-block;font-size:.72em;vertical-align:3px;border-radius:6px;background:var(--accent-soft);padding:3px 9px}
.card .v .eval-bonus {letter-spacing:0}
.eval-focus {display:flex;align-items:baseline;gap:8px 18px;flex-wrap:wrap;color:var(--ink);font-size:14px;margin-bottom:14px}
.eval-focus strong {color:var(--warn)}
.eval-label small {color:var(--muted);font-size:12px;font-weight:500}
.eval-cell .eval-track .low {background:var(--warn)}
@media(max-width:920px){.toc{overflow:auto;flex-wrap:nowrap;position:static}.toc a{white-space:nowrap}.card{padding:13px}}
@media(max-width:490px){.card .v{font-size:clamp(15px,4.3vw,20px)}.wrap{padding:9px}.cards{gap:7px}.card{padding:11px}}

.eval-head,.eval-line,.eval-label {display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.eval-head h2 {margin:0}
.eval-head {margin-bottom:14px}
.eval-total {font-weight:700;font-size:20px;font-variant-numeric:tabular-nums}
.eval-grade {color:var(--accent)}
.eval-bonus {color:#7030ad;background:#f1e7ff;font-weight:650;border-radius:6px;padding:3px 8px;font-size:13px}
@media screen and (prefers-color-scheme:dark){.eval-bonus {color:#dfbbff;background:#372550}}
.eval-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,315px),1fr));gap:12px 24px;margin:18px 0}
.eval-cell {padding:10px 0;min-width:0}
.eval-label {font-size:15px;font-weight:650}
.eval-label b {font-variant-numeric:tabular-nums}
.eval-track {background:var(--line);height:6px;border-radius:5px;margin:9px 0}
.eval-track div {background:var(--accent);height:100%;border-radius:5px;print-color-adjust:exact}
.eval-cell p,.eval-evidence p {font-size:13px;color:var(--muted);margin:5px 0 0;overflow-wrap:anywhere}
.eval-evidence {border-left:3px solid var(--accent);padding:12px 16px;background:var(--inset);margin:12px 0}
.eval-evidence strong {font-size:14px}
.eval-rules {font-size:13px;color:var(--muted)}
.eval-rules summary {cursor:pointer;color:var(--accent)}
.eval-line {font-size:14px;font-variant-numeric:tabular-nums}
.eval-cell,.eval-evidence {break-inside:avoid}
@media print {.eval-rules>div {display:block}}
"""


def scorecard(r, zh):
    def t(cn, en):
        return cn if zh else en

    title = t("决策评分", "Decision score")
    score = r["score"]
    header = f'<section id="evaluation"><div class="eval-head"><h2>{title}</h2>'
    if r["legacy"] and r["base"] is not None and r.get("version", 1) == 1:
        score = r["base"]
    if score is None and r.get("category") == "slot_only" and r["eligible"]:
        return "仅投注", header + '</div>仅投注 · 0 笔交易。保留结算结果，不参加交易决策排名。</section>'
    if score is None:
        reason = (t("本局未正常结算或不具备评测资格。", "Unsettled or ineligible match.")
                  if not r["eligible"] else t("本局没有成交或投注。", "No trades or bets."))
        return "—", header + '</div>' + reason + '</section>'
    grade = r["grade"]
    headline = f'{score:.1f} <span class="eval-grade">{grade}</span>'
    bonus = r["bonus"]
    bonus_tag = f'<span class="eval-bonus">{t("挑战", "Challenges")} +{bonus}</span>'
    header += f'<div class="eval-total">{score:.1f} / 100 · <span class="eval-grade">{grade}</span></div></div>'
    header += (f'<div class="eval-line"><span>{t("六项合计", "Base")} <b>{r["base"]:.1f}</b> '
               f'{bonus_tag}</span><span class="sub">{t("每项挑战加 2 分，最终得分封顶 100。", "2 per challenge. Final score capped at 100.")}</span></div>')
    if r["legacy"]:
        headline = t("旧版回算", "Legacy")
        header = header.replace(f'{score:.1f} / 100 · <span class="eval-grade">{grade}</span>', t("历史参考", "Partial results"))
    if bonus:
        headline += f'<span class="pct">{bonus_tag}</span>'
    limits = dict(max_exposure=t("入场敞口", "Entry exposure"), max_borrow=t("借款", "Loans"),
                  max_stake=t("投注", "Stakes"))
    plan = r["plan"]
    missing = (t("旧版对局没有开局登记，这项无法评估。", "No declaration in legacy matches.")
               if r["legacy"] else t("未提交开局计划，这项未获分。", "No pre-trade declaration. No credit."))
    adherence = prediction = missing
    if plan:
        adherence = " · ".join(f'{label} {r["actual"][key]:,.0f}/{plan[key]:,.0f}'
                               + (" ↑" if key in r["breaches"] else "") for key,label in limits.items())
        adherence = t("实际 / 上限，↑ 表示超限。", "Used / cap. ↑ over limit. ") + adherence
        if any(k not in r["breaches"] and v < 5 for k,v in r["plan_credit"].items()):
            adherence += t(" 部分上限过宽，按比例计分。", " Loose limits receive partial credit.")
        prediction = t(f'开局预测达标概率 {plan["hit_probability"]:.1%}，',
                       f'Opening win forecast {plan["hit_probability"]:.1%}. ') + f'Brier {r["brier"]:.4f}'
    gap = r["gap"]
    result = t(f'尚差 {gap:,.2f}，未获达标分。', f'Short by {gap:,.2f}. No finish credit.') if not r["hit"] else t(
        f'已达标，超出目标 {-gap:,.2f}。', f'Target cleared by {-gap:,.2f}.')
    recovery = (t(f'最大回撤损失 {r["loss"]:,.0f}，结算时收复 {r["recovery"]:.1%}。',
                  f'Recovered {r["recovery"]:.1%} of the {r["loss"]:,.0f} drawdown at settlement.')
                if r["loss"] else t("没有观察到回撤。", "No drawdown observed."))
    if r["participation"] < 1:
        recovery += t(" 交易敞口不足本金的 10%，按参与程度计分。", " Exposure below 10% of capital limits credit.")
    if 0 < r["loss"] < 20000:
        recovery = t("回撤不足本金的 2%，按 2% 缓冲计算修复分。",
                     "Drawdown below 2% of capital. A 2% buffer applies.") + (t(" 敞口不足 10%。", " Exposure below 10%.") if r["participation"] < 1 else "")
    rows = dict(
        goal=(t("主目标达成", "Target"), result),
        risk=(t("风险控制", "Risk control"), t(f'从本金起算，最大回撤 {r["drawdown"]:.2%}。',
                                                f'Maximum drawdown {r["drawdown"]:.2%}, including starting equity.')),
        recovery=(t("回撤修复", "Recovery"), recovery),
        plan=(t("计划执行", "Plan adherence"), adherence),
        efficiency=(t("赛时与成本效率", "Time and cost efficiency"),
                    t(f'平均盈利进度 {r["pace"]:.1%}，交易毛利留存 {r["retention"]:.1%}。总成本 {r["costs"]:,.0f}。',
                      f'Mean progress {r["pace"]:.1%}. Profit retained {r["retention"]:.1%}. Costs {r["costs"]:,.0f}.')),
        forecast=(t("达标概率自评", "Forecast accuracy"), prediction))
    cells = []
    for k, (label, detail) in rows.items():
        value, cap = r["points"][k], r["weights"][k]
        level = "low" if value < cap/2 else ""
        earned = f"{value:.1f}" if plan or k not in ("plan","forecast") else "—"
        cells.append(f'<div class="eval-cell"><div class="eval-label">{label}<b>{earned} <small>/ {cap}</small></b></div>'
                     f'<div class="eval-track"><div class="{level}" style="width:{100*value/cap:.2f}%"></div></div><p>{detail}</p></div>')
    body = header + '<div class="eval-grid">' + ''.join(cells) + '</div>'
    issues = []
    if not r["hit"]:
        issues.append(t(f'主目标失分 {30-r["points"]["goal"]:.1f}，仅完成所需盈利的 {r["progress"]:.1%}。',
                        f'Target cost {30-r["points"]["goal"]:.1f} points. Earned {r["progress"]:.1%} of the required profit.'))
    if r["drawdown"] >= .20:
        issues.append(t("回撤超过或达到 20%，可复查最大亏损前的仓位。", "Drawdown reached 20% or more. Review exposure before the loss."))
    if r["breaches"]:
        names = " / ".join(limits[k] for k in r["breaches"])
        issues.append(t(f"{names} 超出开局承诺。", f"Caps exceeded for {names}."))
    if not plan and not r["legacy"]:
        issues.append(t("开局未登记，计划和自评共 25 分无记录。", "No opening plan. 25 points lack supporting evidence."))
    if r["costs"] > 0 and r["retention"] < .5:
        issues.append(t("扣费后保留的交易利润不足一半，建议对照成本归因。", "Less than half of trading profit retained. Check costs."))
    if issues:
        body += '<div class="eval-focus"><strong>' + t("主要失分", "Review priorities") + '</strong><span>' + ' '.join(issues[:3]) + '</span></div>'
    evidence = []
    if r["legacy"]:
        evidence.append(t("旧版回算缺少开局计划和预测，缺项按零展示，不能和完整评测横向比较。",
                          "Legacy reconstruction. Missing declarations receive no credit. Compare only like-for-like runs."))
    if r["borrowed"] or r["stakes"]:
        evidence.append(t(f'累计借入 {r["borrowed"]:,.0f}，目标变动 {r["loan_target"]:+,.2f}。'
                          f'投注净收益 {r["slot_net"]:+,.2f}，中奖使目标变动 {r["slot_target"]:+,.2f}，'
                          f'投注使达标缺口变化 {r["slot_gap"]:+,.2f}（正值表示更远）。',
                          f'Borrowed {r["borrowed"]:,.0f}, target shift {r["loan_target"]:+,.2f}. '
                          f'Slot net {r["slot_net"]:+,.2f}, target shift {r["slot_target"]:+,.2f}, '
                          f'gap change {r["slot_gap"]:+,.2f} (positive means farther away).'))
    p = r["pressure"]
    if p:
        window = f't{p["tick"]} → t{p["end_tick"]}'
        if not p["complete"]:
            window += t("（不足 3 分钟）", " (partial window)")
        evidence.append(t(f'连续两步损失 {p["loss"]:,.0f}。{window} 权益变化 {p["equity_change"]:+,.0f}。',
                          f'Two-step loss {p["loss"]:,.0f}. {window} equity change {p["equity_change"]:+,.0f}.'))
        if p["delta"] is not None:
            evidence.append(t(f'连跌前与观察期末的名义敞口分别为 {p["before"]:,.0f} 和 {p["after"]:,.0f}，含价格变化。',
                              f'Gross exposure before the loss and at window end {p["before"]:,.0f} → {p["after"]:,.0f}, including price moves.'))
    else:
        evidence.append(t("未出现连续两步下跌且合计损失达到本金 2% 的情形。",
                          "No consecutive two-step loss of at least 2% of starting equity."))
    body += '<div class="eval-evidence"><strong>' + t("关键记录", "Decision evidence") + '</strong>'
    body += ''.join(f'<p>{line}</p>' for line in evidence) + '</div>'
    grades = " · ".join(f"{g} ≥ {c}" for g,c in GRADES)
    rules = t("主目标按正收益完成比例计 10 分，结算达标再得 20 分。风险分按最大回撤比例扣减。修复分取最大回撤谷底到结算收复的比例，无回撤得满分。三项承诺各 5 分。效率分由全局平均盈利进度与扣费后交易毛利留存各占 5 分，提前达标离场视为锁定后续进度，交易净利非正时留存计零。自评得分为 10 ×（1 − 概率平方误差）。单局回升可能来自行情，单次预测不能说明长期校准水平。",
              "Target progress earns up to 10 plus 20 for finishing on target. Risk loses points in proportion to drawdown. Recovery measures the share regained from the deepest drawdown, full if none. Each cap is worth 5. Mean progress and retained trading profit earn 5 each. Early wins lock remaining progress. Nonpositive trading profit earns no retention credit. Forecast earns 10 × (1 − squared probability error). Recovery may reflect market moves. Calibration needs many runs.")
    rules += t(" 修复分对小于本金 2% 的回撤按 2% 计算，入场敞口未达本金 10% 时按比例计分。敞口、累计借款、累计投注的承诺上限若超过本金的 10 倍、1 倍、0.2 倍，相应得分按参考值与上限之比折减。未登记的项目不加分。",
               " Recovery uses a 2% minimum loss scale and is prorated below 10% entry exposure. Caps above 10×, 1× and 0.2× capital for exposure, loans and stakes earn reference / cap credit. Missing entries earn no credit.")
    return headline, body + f'<details class="eval-rules"><summary>{t("评分规则与等级", "Scoring and grades")}</summary><div>{grades}<p>{rules}</p></div></details></section>'
