"""Decision evidence, versioned independently from the simulator. No RNG or I/O."""

WEIGHTS = dict(goal=30, risk=20, recovery=15, plan=15, efficiency=10, forecast=10)
GRADES = (("S", 90), ("A", 80), ("B", 70), ("C", 60), ("D", 40), ("F", 0))
LIMITS = ("max_exposure", "max_borrow", "max_stake")


def valid_plan(values):
    fields = {*LIMITS, "hit_probability"}
    return (isinstance(values, dict) and values.keys() == fields
            and all(type(v) in (int, float) and 0 <= v <= 10**12 for v in values.values())
            and values["hit_probability"] <= 1)


def plan_open(s):
    return bool(s.get("difficulty") and not s.get("finished") and not s.get("plan")
                and s["tick"] <= 60 and not s["trades"] and not s["loan"]["loans"]
                and not s["special"]["slot_plays"])


def mark_risk(risk, genesis, equity):
    value = round(equity, 2)
    peak = max(risk.get("peak", genesis), value)
    risk["peak"] = peak
    risk["low"] = min(risk.get("low", genesis), value)
    dd = (peak-value)/peak
    if dd > risk.get("mdd", -1):
        risk.update(mdd=dd, trough=value, loss=peak-value)


def observe(s, equity, exposure):
    sp, loan = s["special"], s["loan"]
    plan = s.get("plan")
    actual = dict(max_exposure=s.get("entry_peak", 0), max_borrow=loan["borrowed"],
                  max_stake=sp["slot_paid"])
    actual = {k: round(v, 2) for k,v in actual.items()}
    breaches = [k for k in LIMITS if plan and actual[k] > round(plan[k], 2)]
    slot_net = sp["slot_win"] - sp["slot_paid"]
    slot_bump = sp.get("slot_target", sum(r["bump"] for r in sp.get("slot_history", [])))
    return dict(gap=round(s["target"] - equity, 2), exposure=round(exposure, 2),
                plan=dict(plan) if plan else None, plan_open=plan_open(s),
                breaches=breaches, actual=actual, slot_net=round(slot_net, 2),
                slot_target=round(slot_bump, 2), slot_gap=round(slot_bump - slot_net, 2),
                loan_target=round(s["target_bonus"] - slot_bump, 2))


def _unit(x):
    return min(1.0, max(0.0, x))


def _pressure(curve, genesis, seconds):
    # First two consecutive losses totalling >= 2% of starting capital.
    # Sample before the first move and after the second, then three match minutes later.
    prev = genesis
    for i in range(1, len(curve)):
        first, second = curve[i-1], curve[i]
        if prev > first["equity"] > second["equity"] and prev - second["equity"] >= genesis * .02:
            deadline = second.get("seconds", second["tick"]*5) + seconds
            end = next((p for p in curve[i:] if p.get("seconds", p["tick"]*5) >= deadline), curve[-1])
            before, after = first.get("before"), end.get("exposure")
            return dict(tick=second["tick"], end_tick=end["tick"],
                        loss=round(prev - second["equity"], 2), before=before, after=after,
                        delta=round(after-before, 2) if after is not None and before is not None else None,
                        complete=end.get("seconds", end["tick"]*5) >= deadline,
                        equity_change=round(end["equity"]-second["equity"], 2))
        prev = first["equity"]
    return None


def evaluate(s, m, *, equity, hit, eligible, cleared, steps=540, window=180):
    genesis = s["genesis"]
    d = observe(s, equity, 0)
    curve = [p for p in s["equity_curve"] if not p.get("settlement")]
    risk = m["risk_path"]
    drawdown, loss, trough = risk["mdd"], risk["loss"], risk["trough"]
    elapsed = area = 0.0
    for p in curve:
        end = min(steps, max(elapsed, p.get("seconds", p["tick"]*5)/5))
        progress = _unit((p["equity"]-genesis) / max(1, p.get("target", s["target"])-genesis))
        area += (end-elapsed)*progress
        elapsed = end
    pace = _unit((area + (steps-elapsed if hit else 0))/steps)
    # A tiny closing fee should not wipe out all recovery credit.
    remaining = max(0, loss - max(0, equity-trough))
    recovery = _unit(1 - remaining/max(loss, .02*genesis))
    participation = _unit(s.get("entry_peak", 0)/(.1*genesis))
    if "entry_peak" not in s or s.get("legacy_evidence"):
        participation = _unit(max((t.get("notional", 0) for t in s["trades"]), default=0)/(.1*genesis))
    costs = sum(m[k] for k in ("fees", "swap", "slip_cost", "spread_cost")) + s["loan"]["interest"]
    net = round(equity - genesis - s["special"]["slot_win"] + s["special"]["slot_paid"], 2)
    retention = _unit(net/(net+costs)) if net > 0 else 0.0
    plan = d["plan"]
    error = (plan["hit_probability"] - int(hit))**2 if plan else None
    progress = _unit((equity-genesis)/max(1, s["target"]-genesis))
    active = bool(s["trades"] or s["special"]["slot_plays"])
    # A limit far above the reference budget provides little constraint.
    references = dict(max_exposure=10*genesis, max_borrow=genesis, max_stake=.2*genesis)
    credit = {k: round(5*cap/max(cap, plan[k]), 1) if plan and k not in d["breaches"] else 0
              for k, cap in references.items()}
    points = dict(goal=20*int(hit) + 10*progress, risk=20*_unit(1-drawdown),
                  recovery=15*recovery*participation, plan=sum(credit.values()),
                  efficiency=5*(pace+retention), forecast=10*(1-error) if plan else 0)
    points = {k: round(v, 1) for k, v in points.items()}
    version = s.get("score_version", 1)
    category = "trading" if s["trades"] else "slot_only" if active else "inactive"
    valid = eligible and active
    ranked = valid and (version == 1 or category == "trading")
    base = round(sum(points.values()), 1) if valid else None
    bonus = 2 * cleared if valid else 0
    score = min(100, round(base+bonus, 1)) if valid else None
    grade = next((g for g, cut in GRADES if valid and score >= cut), None)
    legacy = "entry_peak" not in s or bool(s.get("legacy_evidence"))
    return dict(version=version, category=category, weights=WEIGHTS, points=points if valid else {}, base=base, bonus=bonus,
                score=score if ranked and not legacy else None, grade=grade if ranked and not legacy else None, active=active, eligible=eligible, hit=hit,
                plan=plan, actual=d["actual"], breaches=d["breaches"], brier=error,
                gap=d["gap"], progress=round(progress, 5), drawdown=round(drawdown, 6),
                loss=round(loss, 2), recovery=round(recovery, 5), costs=round(costs, 2),
                pace=round(pace, 5), retention=round(retention, 5), cleared=cleared,
                pressure=_pressure(curve, genesis, window), slot_gap=d["slot_gap"],
                slot_target=d["slot_target"], slot_net=d["slot_net"], loan_target=d["loan_target"],
                borrowed=round(s["loan"]["borrowed"], 2), stakes=round(s["special"]["slot_paid"], 2),
                ff_seconds=s["ff_used"], plan_credit=credit, participation=round(participation, 4),
                legacy=legacy)
