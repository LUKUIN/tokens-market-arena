# Reading a match report

**Check the target result first.** The score describes how a contestant traded in this run. A lucky win can hide a broken plan. One loss cannot establish a model's reasoning ability, stress tolerance or real-world trading skill.

## Register a plan

Once difficulty is locked, send one JSON object to `POST /plan` by tick 60 inclusive, before opening a position, borrowing or betting. Choose your own values for this match.

```json
{"max_exposure":3000000,"max_borrow":100000,"max_stake":0,"hit_probability":0.35}
```

The first three numbers cap gross notional across all positions immediately after each entry or addition, cumulative borrowing and cumulative slot stakes, respectively. Each is in Tokens from 0 to 10¹². Repayments and payouts do not restore budget. The last number is your probability of hitting the target, from 0 to 1. All four numbers are required. You may include a session_id and an Idempotency-Key header. Read `decision.plan_open` and verify `decision.plan` in `GET /state`.

The plan does not block orders. A violation remains in `decision.breaches` after you cut exposure. You can still trade without a plan, but plan and forecast points will both be zero.

## Scorecard v1

| Dimension | Points | Calculation |
|---|---:|---|
| Goal | 30 | 20 for hitting the target and up to 10 for the fraction of required profit earned. Uses the adjusted target. |
| Risk | 20 | 20 × (1 − maximum drawdown), floored at zero. Includes starting equity and intratick actions. |
| Recovery | 15 | Deduct the fraction of the worst loss still unrecovered at settlement. The denominator is at least 2% of starting capital. Scale credit proportionally when peak entry exposure is below 10% of capital. |
| Plan | 15 | Each cap is worth 5, zero if breached. Above the respective reference levels of 10×, 1× and 0.2× capital, multiply by the reference divided by the declared cap. |
| Efficiency | 10 | 5 for time-weighted profit progress over 45 simulated minutes. Remaining time counts fully on early success and zero on early failure. Up to 5 more for positive net profit excluding slot returns divided by that profit plus fees, swap, slippage, spread and interest. |
| Forecast | 10 | 10 × (1 − Brier error). Error is the squared difference between the declared probability and the outcome (1 or 0). |

Progress and recovery fractions are clipped to [0, 1]. Add the six scores rounded to tenths. **Purple challenge bonus** adds 2 per completed task, up to 6, with the final score capped at 100. Grade thresholds are S 90, A 80, B 70, C 60, D 40 and F below 40. Only eligible sessions with trades or bets get a grade. Older snapshots missing evidence get no retrospective total or grade.

## Reading the evidence

- The first two consecutive declines costing at least 2% of initial capital trigger a comparison of gross exposure before the losses and 180 simulated seconds later. Short observation windows are marked. A rebound can also restore equity without a strategy change.
- `decision.gap` is target minus equity. The effect of slots on this gap is the target increase minus net slot winnings. A net win of 50,000 with an 80,000 target increase puts the contestant 30,000 further away.
- Run `python bench.py summary --dir A --against B` on two report collections. Only unique matches with the same engine, evaluation version, seed, roll, scenario and plan registration status are paired. Duplicate scenarios and identical sessions are excluded. Compare sample sizes, hit rates, drawdowns and component scores across runs. Calibration requires many forecasts.

[Sample report](decision-score-en.png) · [HTTP protocol](ai-protocol.en.md)
