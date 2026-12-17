using System.Runtime.InteropServices;
using System.Windows.Threading;
using TokensWatch.Models;

namespace TokensWatch.Helpers;

internal sealed class WaveAlerts(Action<string, string> send)
{
    private string? _session;
    private int? _fired;
    private bool _active;

    public void Update(WatchState state)
    {
        if (state.Finished || state.HugeWave is not { } wave) return;
        if (_session != state.SessionId)
        {
            _session = state.SessionId;
            _fired = null;
            _active = false;
        }
        // A fast forward may consume the entire warning between two polls.
        bool active = wave.Warning ?? wave.Show;
        bool first = active && (_fired == null || (wave.Fired == 0 && !_active));
        bool advanced = wave.Fired > _fired;
        _fired = wave.Fired;
        _active = active;
        if (!first && !advanced) return;
        string trader = string.IsNullOrWhiteSpace(state.Trader) ? "观众席" : state.Trader;
        send(active ? "TMA · 一大波预警" : "TMA · 一大波突袭",
             trader + "　" + (active ? wave.Text : "异常行情已爆发，请查看观众席的活动流。"));
    }
}

/// <summary>Let the Windows shell deliver the popup and its system sound together.</summary>
internal sealed class WaveNotice : IDisposable
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct NotifyIconData
    {
        public uint Size;
        public IntPtr Window;
        public uint Id, Flags, Message;
        public IntPtr Icon;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string Tip;
        public uint State, StateMask;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)] public string Info;
        public uint Timeout;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)] public string Title;
        public uint InfoFlags;
        public Guid Guid;
        public IntPtr BalloonIcon;
    }

    [DllImport("shell32.dll", ExactSpelling = true)]
    private static extern bool Shell_NotifyIconW(uint action, ref NotifyIconData data);

    [DllImport("user32.dll", ExactSpelling = true)]
    private static extern IntPtr LoadIconW(IntPtr module, IntPtr id);

    private const uint Add = 0, Modify = 1, Delete = 2;
    private const uint Icon = 2, Tip = 4, Info = 0x10;
    private const uint Information = 1, NoSound = 0x10;
    private NotifyIconData _data;
    private bool _added;
    private readonly DispatcherTimer _expiry = new() { Interval = TimeSpan.FromSeconds(15) };

    public WaveNotice() => _expiry.Tick += (_, _) => Dispose();

    public bool Show(IntPtr window, string title, string body, bool muted)
    {
        if (window == IntPtr.Zero) return false;
        if (!_added)
        {
            _data = new NotifyIconData
            {
                Size = (uint)Marshal.SizeOf<NotifyIconData>(), Window = window, Id = 1,
                Icon = LoadIconW(IntPtr.Zero, (IntPtr)32516), // IDI_INFORMATION, shared
                Tip = "Tokens 交易市场 · 观众席", Flags = Icon | Tip
            };
            _added = Shell_NotifyIconW(Add, ref _data);
            if (!_added) return false;
        }
        _data.Flags = Info;
        _data.InfoFlags = Information | (muted ? NoSound : 0);
        _data.Title = title;
        _data.Info = body;
        if (!Shell_NotifyIconW(Modify, ref _data))
        {
            Dispose();
            return false;
        }
        _expiry.Stop();
        _expiry.Start();
        return true;
    }

    public void Dispose()
    {
        _expiry.Stop();
        if (_added) Shell_NotifyIconW(Delete, ref _data);
        _added = false;
    }
}
