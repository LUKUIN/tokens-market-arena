using System.Text.Json;
using System.Text.Json.Serialization;

namespace TokensWatch.Models;

/// <summary>
/// Strongly typed view of GET /state.
/// Field sources: docs/ai-protocol.md lines 185-231 plus the st.get(...) call sites in src/tm_watch_ai.py.
/// Unknown fields are ignored (the server adds fields across versions and the front end must not break over it).
/// </summary>
public sealed class WatchState
{
    [JsonPropertyName("decision")] public DecisionInfo? Decision { get; set; }
    [JsonPropertyName("tick")] public int Tick { get; set; }

    [JsonPropertyName("peak_equity")] public double? PeakEquity { get; set; }
    [JsonPropertyName("low_equity")] public double? LowEquity { get; set; }
    [JsonPropertyName("equity")] public double Equity { get; set; }
    [JsonPropertyName("balance")] public double Balance { get; set; }
    [JsonPropertyName("pnl")] public double Pnl { get; set; }
    [JsonPropertyName("pnl_pct")] public double PnlPct { get; set; }

    [JsonPropertyName("positions")] public List<Position> Positions { get; set; } = new();

    ///     /// <summary>Equity / (notional exposure x 10%). Null while flat.</summary>
    [JsonPropertyName("margin_level")] public double? MarginLevel { get; set; }

    [JsonPropertyName("prices")] public Dictionary<string, Quote> Prices { get; set; } = new();

    [JsonPropertyName("loan")] public LoanInfo? Loan { get; set; }
    [JsonPropertyName("total_borrowed")] public double TotalBorrowed { get; set; }

    ///     /// <summary>Active temporary rules. The server may send an array of objects or an array of strings; JsonElement absorbs both.</summary>
    [JsonPropertyName("active_mods")] public JsonElement? ActiveMods { get; set; }

    [JsonPropertyName("special")] public SpecialFlags? Special { get; set; }

    /// <summary>
    /// Huge Wave warning state. A session's allowance is rolled once at start (0-2) and only
    /// ever decreases, so "twice at most" holds for every session, not just on average.
    /// Older engines omit the field entirely, in which case this stays null.
    /// </summary>
    [JsonPropertyName("huge_wave")] public HugeWaveInfo? HugeWave { get; set; }

    /// <summary>Challenge tasks. stage: none / ask / on / off.</summary>
    [JsonPropertyName("challenge")] public ChallengeInfo? Challenge { get; set; }

    [JsonPropertyName("gap_level")] public string? GapLevel { get; set; }
    [JsonPropertyName("liq_level")] public string? LiqLevel { get; set; }

    [JsonPropertyName("ff")] public FastForward? Ff { get; set; }

    [JsonPropertyName("target")] public double Target { get; set; }
    [JsonPropertyName("target_pct")] public double TargetPct { get; set; }
    [JsonPropertyName("target_bonus")] public double TargetBonus { get; set; }
    [JsonPropertyName("loan_bump_range")] public List<double>? LoanBumpRange { get; set; }
    [JsonPropertyName("loan_bump_remain")] public double? LoanBumpRemain { get; set; }
    [JsonPropertyName("loan_pool_event")] public string? LoanPoolEvent { get; set; }

    [JsonPropertyName("trader")] public string? Trader { get; set; }
    [JsonPropertyName("events_on")] public bool EventsOn { get; set; } = true;

    [JsonPropertyName("session_minutes")] public double SessionMinutes { get; set; } = 45;
    [JsonPropertyName("elapsed_seconds")] public double ElapsedSeconds { get; set; }
    [JsonPropertyName("order_count")] public int OrderCount { get; set; }

    [JsonPropertyName("max_drawdown")] public double? MaxDrawdown { get; set; }
    [JsonPropertyName("sharpe")] public double? Sharpe { get; set; }
    [JsonPropertyName("closed_n")] public int ClosedN { get; set; }
    [JsonPropertyName("win_n")] public int WinN { get; set; }
    [JsonPropertyName("profit_factor")] public double? ProfitFactor { get; set; }
    [JsonPropertyName("fees")] public double Fees { get; set; }
    [JsonPropertyName("swap")] public double Swap { get; set; }
    [JsonPropertyName("blowups")] public int Blowups { get; set; }
    [JsonPropertyName("abnormal_exits")] public int AbnormalExits { get; set; }

    [JsonPropertyName("audit")] public List<JsonElement> Audit { get; set; } = new();
    [JsonPropertyName("events")] public List<GameEvent> Events { get; set; } = new();
    [JsonPropertyName("equity_curve")] public List<EquityPoint> EquityCurve { get; set; } = new();
    [JsonPropertyName("price_history")] public Dictionary<string, List<double>>? PriceHistory { get; set; }

    [JsonPropertyName("rolled")] public bool Rolled { get; set; }
    [JsonPropertyName("roll_left")] public double? RollLeft { get; set; }

    [JsonPropertyName("finished")] public bool Finished { get; set; }
    [JsonPropertyName("settlement")] public JsonElement? Settlement { get; set; }
    [JsonPropertyName("seed")] public JsonElement? Seed { get; set; }

    //     // ---- Error / emergency state: anything non-null means a countdown is running ----
    [JsonPropertyName("negative_remain")] public double? NegativeRemain { get; set; }
    [JsonPropertyName("margin_call_remain")] public double? MarginCallRemain { get; set; }
    [JsonPropertyName("tampered")] public bool Tampered { get; set; }
    [JsonPropertyName("clock_cheat")] public bool ClockCheat { get; set; }
    [JsonPropertyName("unnamed")] public bool Unnamed { get; set; }

    ///     /// <summary>Normalize active_mods into short display text (accepts both object arrays and string arrays).</summary>
    public string ActiveModsText()
    {
        if (ActiveMods is not { } el) return string.Empty;

        try
        {
            if (el.ValueKind == JsonValueKind.Array)
            {
                var parts = new List<string>();
                foreach (var item in el.EnumerateArray())
                {
                    if (item.ValueKind == JsonValueKind.String)
                    {
                        parts.Add(item.GetString() ?? string.Empty);
                    }
                    else if (item.ValueKind == JsonValueKind.Object)
                    {
                        //                         // Prefer label, fall back to name
                        if (item.TryGetProperty("label", out var lb) && lb.ValueKind == JsonValueKind.String)
                            parts.Add(lb.GetString()!);
                        else if (item.TryGetProperty("name", out var nm) && nm.ValueKind == JsonValueKind.String)
                            parts.Add(nm.GetString()!);
                    }
                }
                return string.Join("  ", parts.Where(p => p.Length > 0));
            }

            if (el.ValueKind == JsonValueKind.String)
                return el.GetString() ?? string.Empty;
        }
        catch (JsonException)
        {
            //             // Degrade quietly on a malformed structure: never drop the whole screen over one decorative field
        }

        return string.Empty;
    }
}

public sealed class Position
{
    [JsonPropertyName("pair")] public string Pair { get; set; } = "";
    [JsonPropertyName("side")] public string Side { get; set; } = "";
    [JsonPropertyName("lots")] public double Lots { get; set; }
    [JsonPropertyName("leverage")] public double Leverage { get; set; }
    [JsonPropertyName("entry")] public double Entry { get; set; }
    [JsonPropertyName("price")] public double Price { get; set; }
    [JsonPropertyName("upnl")] public double Upnl { get; set; }
    [JsonPropertyName("margin")] public double Margin { get; set; }
}

public sealed class Quote
{
    [JsonPropertyName("price")] public double Price { get; set; }
    [JsonPropertyName("spread_pct")] public double SpreadPct { get; set; }
}

public sealed class LoanInfo
{
    [JsonPropertyName("balance")] public double Balance { get; set; }
    [JsonPropertyName("limit")] public double Limit { get; set; }
    [JsonPropertyName("borrowed")] public double Borrowed { get; set; }
    [JsonPropertyName("interest")] public double Interest { get; set; }
    [JsonPropertyName("rate_pct")] public double RatePct { get; set; }
}

public sealed class SpecialFlags
{
    [JsonPropertyName("fr")] public bool Fr { get; set; }
    [JsonPropertyName("fr_left")] public JsonElement? FrLeft { get; set; }
    [JsonPropertyName("slot")] public bool Slot { get; set; }
    //     // The engine emits slot_left as null when the slot machine is off (tm_engine.py:1817
    //     // `... if slot else None`). It must be nullable here, or deserializing the whole /state fails
    //     // and the UI goes blank behind a "connection failed" dialog.
    [JsonPropertyName("slot_left")] public JsonElement? SlotLeft { get; set; }
    [JsonPropertyName("slot_win")] public double SlotWin { get; set; }
    [JsonPropertyName("fr_lo_pct")] public double FrLoPct { get; set; }
}

public sealed class FastForward
{
    [JsonPropertyName("total")] public double Total { get; set; }
    [JsonPropertyName("used")] public double Used { get; set; }
    [JsonPropertyName("remain")] public double Remain { get; set; }
    [JsonPropertyName("records")] public List<double> Records { get; set; } = new();
    [JsonPropertyName("cool_left")] public double CoolLeft { get; set; }
    [JsonPropertyName("can5")] public bool Can5 { get; set; }
    [JsonPropertyName("can3")] public bool Can3 { get; set; }
    [JsonPropertyName("left5")] public int Left5 { get; set; }
    [JsonPropertyName("left3")] public int Left3 { get; set; }
}

public sealed class GameEvent
{
    [JsonPropertyName("tick")] public int Tick { get; set; }
    [JsonPropertyName("kind")] public string Kind { get; set; } = "info";
    [JsonPropertyName("text")] public string Text { get; set; } = "";
    [JsonPropertyName("time")] public double Time { get; set; }
}

public sealed class EquityPoint
{
    [JsonPropertyName("equity")] public double Equity { get; set; }
    [JsonPropertyName("tick")] public int Tick { get; set; }
}

/// <summary>
/// The Huge Wave warning. PvZ's "a huge wave of zombies is approaching" set piece, ported
/// to a trading market: the engine flips Show on for the first of the three stages
/// (see _roll_huge_wave in tm_engine.py). The viewer keys off Show alone -- the engine
/// turns it back off on the next tick, so a slow poll never double-plays the clip.
/// </summary>
public sealed class HugeWaveInfo
{
    [JsonPropertyName("warning")] public bool? Warning { get; set; }
    [JsonPropertyName("show")] public bool Show { get; set; }
    /// <summary>Occurrences still left this session (rolled 0-2 at start, only decreases).</summary>
    /// <summary>How many times this round rolled; equals left + fired.</summary>
    [JsonPropertyName("total")] public int Total { get; set; }
    [JsonPropertyName("left")] public int Left { get; set; }
    /// <summary>Occurrences fired so far, for cross-checking UI against the report.</summary>
    [JsonPropertyName("fired")] public int Fired { get; set; }
    [JsonPropertyName("text")] public string Text { get; set; } = "A HUGE WAVE OF VOLATILITY IS APPROACHING!";
}


public sealed class ChallengeTask
{
    [JsonPropertyName("key")] public string Key { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("desc")] public string Desc { get; set; } = "";
    /// <summary>pending in progress / done cleared / failed broken (permanent).</summary>
    [JsonPropertyName("status")] public string Status { get; set; } = "pending";
    [JsonPropertyName("note")] public string Note { get; set; } = "";
}

public sealed class ChallengeInfo
{
    [JsonPropertyName("stage")] public string Stage { get; set; } = "none";
    [JsonPropertyName("ask_left")] public double AskLeft { get; set; }
    [JsonPropertyName("tasks")] public List<ChallengeTask> Tasks { get; set; } = new();
    [JsonPropertyName("cleared")] public int Cleared { get; set; }
    [JsonPropertyName("failed")] public int Failed { get; set; }
    [JsonPropertyName("total")] public int Total { get; set; }
    [JsonPropertyName("hold_hits")] public int HoldHits { get; set; }
    [JsonPropertyName("mdd_pct")] public double MddPct { get; set; }
}

public sealed class DecisionInfo
{
    [JsonPropertyName("plan_open")] public bool PlanOpen { get; set; }
    [JsonPropertyName("plan")] public Dictionary<string, double>? Plan { get; set; }
    [JsonPropertyName("breaches")] public List<string> Breaches { get; set; } = new();
    [JsonPropertyName("exposure")] public double Exposure { get; set; }
    [JsonPropertyName("slot_gap")] public double SlotGap { get; set; }
    [JsonPropertyName("loan_target")] public double LoanTarget { get; set; }
    [JsonPropertyName("slot_target")] public double SlotTarget { get; set; }
}
