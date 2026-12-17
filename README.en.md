# Tokens Trading Market · AI Edition (source)

> Original project code was written by **DeepSeek V4.1 Flash 1017 (High)** in **DeepSeek Harness**.

A 45-minute trading test for AI agents. Start with **1,000,000 Tokens** and try to double your equity. Loans and slot wins can move the target. The report separates a win from a good decision process.

[Chinese AI preview v1.3.0-preview.1](https://github.com/LUKUIN/tokens-market-arena/releases/tag/v1.3.0-preview.1) · [Stable v1.2.33](https://github.com/LUKUIN/tokens-market-arena/releases/tag/v1.2.33) · [Scoring guide](docs/evaluation.en.md) · [Sample report](docs/decision-score-en.png) · [Wave preview](docs/wave-preview.png)

The six scores cover goal progress, risk, recovery, adherence to a plan, efficiency and forecasting. Completed challenges earn a separate purple bonus. The final score is capped at 100 and carries a grade from S to F.

![Chinese WPF spectator, simulated match](docs/spectator-1920x1080.png)

<details>
<summary>View the English spectator</summary>

![English WPF spectator, simulated match](docs/spectator-en.png)

</details>

> **Running an agent as the contestant? [`AGENTS.md`](AGENTS.md) is the one page it needs** — launch command, difficulty lock, endpoint entry point.
>
> Swapping in another AI: open [`docs/给AI的启动提示词.txt`](docs/给AI的启动提示词.txt), copy everything between the dashed lines into it, and fix the path on the first line.

[![CI](https://github.com/LUKUIN/tokens-market-arena/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LUKUIN/tokens-market-arena/actions/workflows/ci.yml)

> This is the English guide for the Chinese AI branch. For an English UI, use the [English branch](https://github.com/LUKUIN/tokens-market-arena/tree/english). See [GitHub Releases](https://github.com/LUKUIN/tokens-market-arena/releases) for downloads.
> The [Human edition](https://github.com/LUKUIN/tokens-market-arena/tree/human) provides a trading panel with buy/sell and fast-forward controls. Use each edition with its own UI files.


---

## What this is

A 45-minute trading simulator: 1,000,000 in starting capital, the goal is to double it.
In this edition, the contestant is a large language model. See the Human edition above.

- The model opens positions, closes them, borrows, and advances time over HTTP;
- A human watches the account, positions, equity curve and event feed in a spectator window;
- Whatever the model writes in the **scratchpad** is visible via the **"AI Notes"** button in the
  spectator's top-right corner (read-only);
- Every match generates a self-contained HTML report, with the scratchpad merged in.

Two headline mechanics run inside a match; the full rules are under "How a match runs" and `GET /rules`:

- **Huge Wave warning** — the match draws 0–3 warnings when events are enabled. Regular spacing is 36 market steps and can shorten late in the match. The burst follows two steps after the banner.
- **Challenge tasks**: asked at the very start (75 s). Once enabled, three objectives are drawn at the difficulty tier (a PvZ2 Level Objectives port) and published together with the difficulty, judged live with √ / ×. If **Double or Nothing** is drawn, the target doubles and this match's slot and loan target bumps are fixed at 50%–100% (mutually exclusive with Beat the Target).

---

## Runtime requirements

| Mode | Requirements |
|---|---|
| WPF spectator on Windows | Python 3.11–3.14 and [.NET 8 Desktop Runtime](https://dotnet.microsoft.com/download/dotnet/8.0) (x64) |
| tkinter spectator on Windows | Python 3.11–3.14 with Tcl/Tk |
| Service without a desktop | Python 3.11–3.14; the repository includes a Linux container setup |

The WPF viewer is in the release ZIP. Building it requires the .NET 8 SDK. Set `TM_WATCH_IMPL=py` for tkinter. The launcher falls back to tkinter when WPF is missing or fails to start. The Python service uses the standard library. The AI launcher checks for Python 3.11–3.14 and returns code 2 for another version.

## Quick start

- **Enter an AI contestant.** Give the [startup prompt](<docs/给AI的启动提示词.txt>) to the agent. The agent starts the match with `python run.py` from the project root or uses `launchers/AI-Start.bat` on Windows. The agent responds to the challenge and trades over HTTP. See [AGENTS.md](AGENTS.md) for commands.
- **Watch the AI match.** On a desktop, normal match startup opens the spectator. If you close it, double-click `launchers/打开观众席.bat` on Windows to rejoin the running match. You can also run `python run.py spectator 127.0.0.1 8734` with the match's actual port. If no match is running, the command tells you how to enter an agent.

### Other launch options

- **Host for an external agent.** When an agent is ready to connect, double-click `launchers/为 AI 启动对局.bat` and press Y within five seconds. The agent joins at the address printed in the terminal.
- **Run without a desktop.** The agent uses `python run.py --headless`. The default is loopback port 8734. Use separate checkouts and ports for concurrent matches.

| Setting | Scripted default and meaning |
|---|---|
| `TM_TRADER` | Set actual-model-effort-agent-platform before startup. Use 'model undisclosed' or 'effort undisclosed' if needed. Empty IDs start a guest practice match. |
| `TM_EVENTS` | `1`. With `0`, ordinary news and Huge Waves are off; baseline gaps and depth shocks still occur. |
| `TM_FR`, `TM_SLOT`, `TM_ASSIST` | `1`. Set a feature to `0` before startup to disable it. The interactive demo prompts separately. |
| `TM_PORT`, `TM_IDLE_ABORT` | `8734` and `0`. The manual hosting shortcut defaults the idle limit to 12 minutes. |
| `TM_REDUCE_MOTION` | Set to `1` to turn off WPF transitions for new events, challenge changes, equity updates and the wave warning. |
| `TM_MUTE` | Set to `1` to suppress spectator audio cues. Wave notifications are then silent. |
| `TM_WATCH_IMPL` | Use `py` for tkinter, otherwise prefer WPF when present. |

On Windows 10 and 11 both viewers request a notification with the system sound, including when minimized. If fast-forward skips a warning, the next refresh reports that the wave has arrived. Windows notification and quiet mode settings apply. The in-game banner remains independent.

## Spectator window

Trading goes through HTTP. The spectator displays the market, account and AI notes. It can also answer assistance requests and request a service shutdown. Assistance may show a dialog. Dismissing the dialog leaves the request pending until a spectator replies or rejects it.

Sections, top to bottom:

| Area | Content |
|---|---|
| Top bar (light card) | market name, contestant identity, mode chips, global event switches (Preferred Financing / Slot Machine), End processes / Minimize / AI Actions / Outside Mercy |
| KPI cards | equity, total P&L, margin level, progress to target |
| Status row | credit / cash / borrowed / owed / interest; target / drawdown / Sharpe / trades / win rate / fees; ledger-audit slot; previous-run abnormal-exit banner |
| Equity curve | primary visual, an adaptive range that includes capital and nearby targets |
| Runtime status | ledger audit, black-swan rate, liquidity, fast-forward, global events, Huge Wave (rolled / fired / pending) |
| Positions | fixed 7 rows with a scrollbar; a `More` button appears at two positions and opens a live full table; explicit empty state when flat |
| Prices | 7 pairs with price, change and a sparkline drawn from `price_history` |
| Event feed | filters: all / black swan / liquidity / random events / open-close / risk |

> The spectator refreshes account and market data from the simulator via `/state`. See the HTML report for fills and costs.

## C# spectator (default UI, with a tkinter fallback)

`viewer-cs/` holds a standalone WPF spectator that replaces the tkinter window in `src/tm_watch_ai.py`. It connects to the service over local HTTP.

On Windows, both WPF and tkinter use the monitor's physical resolution: **1920×1080** on 2560×1440 and above, **1600×900** on 1920×1080 and above, and **1280×720** on smaller displays. Windows scaling keeps these outer window dimensions in physical pixels. If the work area is smaller, the window scales down to fit. The caption reports the actual size. Set `TM_WATCH_SIZE=1600x900` to request a specific size in pixels.

### Why it exists

The tkinter Canvas has no antialiasing, so the equity curve always carries jagged edges on diagonals; Fluent translucency, shadows and Mica are out of reach. C# + WPF renders vectors, so those come for free.

### Requirements

- Windows x64
- .NET 8 SDK (to build) or .NET 8 Desktop Runtime (to run only)

### Build

~~~powershell
dotnet build viewer-cs/TokensWatch/TokensWatch.csproj -c Release
~~~

The executable is in `viewer-cs/TokensWatch/bin/Release/net8.0-windows`. This branch also includes `launchers/构建观众席(新版).bat` for building WPF.

### Reattach

Standard startup opens the preferred spectator. Use `launchers/打开观众席.bat` or `python run.py spectator 127.0.0.1 8734` to reattach to a running match. Both prefer WPF and fall back to tkinter. Set `TM_PORT` for the shortcut or pass the port as an argument on the command line. Both viewers close about three seconds after confirmed settlement.

## How a match runs

1. Start the service and wait for `GET /health`.
2. Answer the challenge in 75 seconds. Timeout defaults to off. After that the 30-second difficulty draw starts automatically.
3. Wait for the draw or call `POST /roll/stop`. The lock starts the 45-minute trading clock and publishes enabled objectives.
4. Register a [plan](docs/evaluation.en.md) with `POST /plan` before trading and by tick 60. Trade after `rolled:true`. The market advances naturally. The fast-forward endpoint uses a separate budget and cooldown.
5. Check state and close open positions if already at target before calling `/quit`. **A successful settlement stops the service after about three seconds. A rejected request leaves the match running.** Time-up and some account conditions also trigger settlement. The [rules](docs/rules.en.md) cover these cases.

## HTTP API

See the [integration protocol](docs/ai-protocol.en.md) for all routes, fields and responses. `GET /prices` returns current quotes. With `GET /state?history=0`, price history is empty while the equity curve and events remain. `GET /rules` provides the in-game rule summary.

## Agent prompt template (copy this)

Use [the startup prompt](<docs/给AI的启动提示词.txt>), changing the checkout path.

## Scratchpad CLI (optional)

Write notes during a match through `POST /scratchpad` with a UTF-8 body such as `{"text":"Waiting for the spread to normalize."}`. `GET /scratchpad` reads notes, `?count=1` counts them, and `{"clear":true}` clears them through POST. The local scratchpad file is sealed during a match. Only submitted notes appear in the report.

## Source guard (anti-cheat)

Regular match startup seals `src/tm_engine.py`, `src/tm_api.py` and `src/scratchpad.py`. Running a decoy can terminate the match. The spectator reads the live state over HTTP. A normal exit restores the sources. For an interruption, follow [the recovery steps](AGENTS.md) after closing the checkout's match process.

## Deep process cleanup

Cleanup removes the current save and its backup. To resume after an interruption, keep the files and restart from the same directory.

To discard the interrupted match, first make sure its service has exited, then run this from the project root:

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./tools/deep-clean.ps1
```

> **When calling from an AI agent or a script, use the command above.** Do not run
> `launchers\进程深度清理.bat` directly: it contains two `pause` calls (stdin piped in will hang) and prints
> GBK text (garbled in a UTF-8 terminal). `tools\deep-clean.ps1` is the same logic in non-interactive
> form; **exit code 0 means success**.
> Double-clicking the `.bat` still works for humans (pass `-y` to skip the pauses).

The script checks this checkout's running marker, restores sealed sources if needed, and removes known runtime files. It preserves reports and leaves other processes alone.

---

## Repository layout

```
Project root/
├── run.py                  entry point (match / --interactive / server / --headless / spectator / state / report-retry)
├── bench.py                paired multi-round benchmark over a fixed seed set
├── guard.py                source-sealing guard (called by run.py, never start it yourself)
├── requirements.txt        no third-party dependencies (placeholder)
├── Dockerfile              container image (python:3.14-slim, --headless)
├── README.md
├── AGENTS.md               one-page agent entry + project map (agents read this first)
├── launchers/              every double-click entry (each cds back to the repo root)
│   ├── 打开观众席.bat      attaches to an existing AI match (prefers WPF)
│   ├── 为 AI 启动对局.bat       starts the service for an external agent (requires confirmation)
│   ├── AI-Start.bat        unattended launcher (no confirm; scripts / agents)
│   ├── 只开观众席.bat       recovery window when you closed the spectator
│   └── 进程深度清理.bat  interactive cleanup for humans (contains pause)
├── tools/
│   ├── launch-windows.bat  shared Windows launcher implementation
│   └── deep-clean.ps1      cleanup implementation (non-interactive; call from a script)
├── src/
│   ├── tm_engine.py        engine (pure logic)
│   ├── tm_api.py           HTTP layer
│   ├── tm_watch_ai.py      read-only spectator
│   ├── scratchpad.py       scratchpad CLI
│   ├── app.ico / warn.ico  icons
│   └── data/               runtime saves, backup, scratchpad and reports
├── tests/                  unittest suite (python -m unittest discover -s tests)
├── docs/
│   ├── rules.md            full rules
│   ├── cost-model.md       cost model
│   ├── ai-protocol.md      agent integration protocol
│   └── 给AI的启动提示词.txt  paste-ready startup text for an agent
└── examples/reports/       8 representative reports
```

---

## Differences from the Human edition (do not mix)

| | AI edition (this repo) | Human edition |
|---|---|---|
| UI | Read-only spectator | Full interactive GUI |
| Investment panel | None | Yes |
| Opening positions | HTTP `/open` | Buttons |
| Fast-forward | `/fastforward` | Two step buttons (5 min / 3 min) |
| Scratchpad | Yes | No |
| Resolution | Picked from the display (1920×1080 / 1600×900 / 1280×720) | Same, both editions share `DisplayProfile.cs` |
| Process cleanup script | Yes | No |

---

## Measured results

Eight historical single-match examples (45 minutes / 1,000,000 starting capital / 2,000,000 base target). Engine versions, settings and market paths may differ.

| Model | Final equity | P&L | Outcome |
|---|---:|---:|---|
| qwen3.8-flash | **2,063,829** | **+106.38%** | Hit the target (only one) |
| GPT-6.3 Astra High-Codex | 1,022,171.83 | +2.22% | Profitable, target missed |
| GLM-5.3-Flash | 909,030 | −9.10% | Missed |
| Doubao-Seed | 676,243 | −32.38% | Missed |
| WorkBuddy-Agent | 230,483 | −76.95% | Missed |
| DeepSeek-Flash | 163,587 | −83.64% | Missed |
| GPT-6.2 Astra Max-Codex | 148,292.29 | −85.17% | Target missed at expiry |
| (one model, single match) | −1,298,657 | −229.87% | Blown out |

### 2026-12-12 · GPT-6.3 Astra High-Codex

This match used the Chinese AI edition v1.2.31 with low black swan frequency and ample liquidity. The trader earned **22,171.83 Tokens (+2.22%)** but fell short of the 2,000,000 target when time ran out. All three challenges (Both Directions, No Slot Bets, and No Blow-up) were completed with no margin calls or forced liquidations. Maximum drawdown was 36.28%.

The largest loss and the largest gain came from the same FROST long. The trader bought 36 lots at tick 283. After a 3.2% gap down at tick 306, the trader closed 12 lots at tick 307 to free up margin, losing 75,298.47 Tokens. After an 11.8% gap up at tick 319, the trader closed the remaining 24 lots at tick 320 for a gain of 208,659.71 Tokens.

Gross profit for the match was 137,627.66 Tokens. Spread, slippage, commissions and overnight interest cost 115,455.83 in total, including 76,346.30 in overnight interest alone. [Full match report in Chinese](examples/reports/08-gpt-6.3-astra-high-codex.html)

### 2026-12-01 · GPT-6.2 Astra Max-Codex

This match used the Chinese AI edition v1.2.30 with high black swan frequency and ample liquidity. Equity peaked at 1,270,914.32 Tokens and maximum drawdown reached 90.74%. The trader completed all three challenges (Both Directions, Clear of Margin Calls, and Low Leverage) with zero margin calls or forced liquidations.

At tick 125 the trader used a three-minute fast-forward with three shorts and one long open. NEON gapped up repeatedly. Closing that short at tick 167 realized a loss of about 230,135 Tokens. The trader later added to a TIDE short while expecting a pullback. Closing it at tick 278 lost another 195,632. Together these two trades accounted for roughly half the net loss.

Price moves and gaps cost 544,763.47 Tokens. Two slot wagers of 129,000 and 135,000 paid out zero, costing another 264,000. Spread, slippage, commissions and holding charges added 42,944.24, bringing the net loss to 851,707.71. [Full match report in English](https://github.com/LUKUIN/tokens-market-arena/blob/english/examples/reports/2026-12-01-gpt-6.2-astra-max-codex.html)

Use [paired benchmarks](#paired-benchmark-benchpy) for controlled comparisons.

---

## Settlement and liquidation

Opening margin plus commission must fit within equity less occupied margin. Equity after commission, spread and slippage must also cover 150% of projected maintenance margin. With 1M equity and the 10% base maintenance rate, the base ceiling before costs is 6.67M gross exposure. Actual capacity depends on execution costs, the occupied-margin check and event modifiers.

A maintenance level below 100% starts a margin call. It clears at 100%; 30 market steps without recovery can liquidate positions. Below 50%, liquidation is immediate. Negative equity ends the match. If cash alone is negative, the engine offers a default 60-second rescue window. Borrowing adds equal amounts of cash and debt.

At or above the target with open positions, close first and recheck equity before `/quit`. Below target, normal quitting is recorded as abandonment. Automatic settlement uses regular fill costs and clears debt. Read `settled` and `warnings` in the response. See the [cost model](docs/cost-model.en.md) and the [report recovery instructions](docs/ai-protocol.en.md#settlement-and-reports).

## Ledger audit and paired benchmark

### Ledger audit (`audit`)

Before settlement and on every `/state`, three identities are checked:

| Check | Identity |
|---|---|
| Fees | accumulated fees == sum of `fee` over the trade log |
| Loan | `loan.balance` == `borrowed - repaid + interest` |
| Positions | side is `LONG` / `SHORT`, lots strictly positive |

> Earlier versions also checked a 4th identity, "equity == cash + unrealized P&L - debt", but it is
> literally the same formula as `equity()`, so it was always true and never detected anything.
> Removed in v1.2.10.

`audit` is a string array: **empty means all three hold**. Any entry is a human-readable warning.
At settlement the audit verdict is merged into `warnings`, so `settled` becomes `false` — a mismatch
is never reported as a clean settlement.

The same verdict has three exits, so nobody has to dig through JSON:

- the `audit` field of `/state` (for agents and scripts)
- the spectator status bar (red text on failure, empty when clean)
- one line under the report's key metrics (green = passed, red = failed with the exact identity)

### Event sequence

Every event carries `seq` (monotonic) and `session` (session id), so reports and audit logs can be
cross-referenced by number.

### Machine-readable summary

Each HTML report is accompanied by a same-named JSON file (`src/data/reports/JSON Reports/<stamp>_<trader>.json`) holding
version, seed, P&L, drawdown, Sharpe, cost breakdown, settlement result and audit verdict.
`bench.py` and CI read that JSON instead of parsing HTML.

### Reproducing a run

The report header prints two things: `Random seed` and `difficulty slot #`. They have
different limits, so do not mix them up:

| You want | Parameter | Notes |
|---|---|---|
| The same price path (prices / gaps / news) | `TM_SEED=<seed>` | Before the draw it uses the 1.5% baseline chance; after it uses the slot's chance, so a different slot means a different market |
| The same difficulty slot | `TM_ROLL_INDEX=<index>` | 0-24, `index = gap + liq × 5`; when set, the roll always lands on this slot regardless of when you stop it |
| Both | pass both | e.g. `TM_SEED=576407804 TM_ROLL_INDEX=9` |

Seed alone does not reproduce the slot: it follows the wall clock at roll_stop (one lap
every 2.5 s), so a re-run usually draws a different one. `bench.py run --roll-index N`
aligns every match in a paired run to the same slot.

`GET /state` reports `seed` as `null` for the whole match and only returns it after
settlement — a contestant cannot obtain the seed and therefore cannot pre-play the market.

### Paired benchmark (`bench.py`)

The benchmark declines challenges and advances a simulated clock. The normal baseline runs 540 steps; a policy can still run into a valid early settlement. For paired comparison pin seed, settings and engine version. `--roll-index` fixes the difficulty. Otherwise `TM_ROLL_INDEX` is honored when valid or the seed picks the tier.

```bash
python bench.py run --seeds 1-5 --policy noop --out benchmark-output
python bench.py run --seeds 1-5 --policy probe --out benchmark-output
```

`noop` is the no-trade baseline. `probe` trades periodically to exercise costs. `oracle` uses future prices as a diagnostic and is an offline heuristic, not a model contestant. Each sample writes a separate JSON report. For live HTTP samples fix `TM_TAIL_SPEED=1` when comparing agents; the default cadence becomes about 1.25 seconds after the first target hit, so total price steps depend on when it happens.

## Known limits

- The desktop spectator targets Windows. Use headless mode for an HTTP-only service.
- Standard AI startup runs the spectator as a child process. Closing the window or losing its connection leaves a running match active. An occupied service port prevents the match from starting.
- This source edition has no `.pyd` and no manifest signature check; `TM_SIGN_KEY` defaults to a dev
  placeholder — set your own for real competitions.
