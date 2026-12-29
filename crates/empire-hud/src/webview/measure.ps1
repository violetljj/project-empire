[CmdletBinding()]
param(
    [string] $Executable = 'target/debug/empire-client.exe',
    [string] $Output = 'target/webview2-hud-probe',
    [ValidateSet('dx12', 'vulkan')][string[]] $Backend = @('dx12', 'vulkan'),
    [ValidateSet('interactive', 'benchmark')][string] $Mode = 'benchmark',
    [ValidateRange(1, 10)][int] $Rounds = 3,
    [switch] $Capture
)

$ErrorActionPreference = 'Stop'
$Executable = (Resolve-Path -LiteralPath $Executable).Path
$Output = [IO.Path]::GetFullPath($Output)
[IO.Directory]::CreateDirectory($Output) | Out-Null
$Profile = Join-Path $Output ("profile-" + [Guid]::NewGuid().ToString('N'))
$RustLib = & rustc --print target-libdir
if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $RustLib -PathType Container)) {
    throw 'Cannot locate the Rust dynamic standard library used by desktop-dev.'
}

Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public static class EmpireHudProbe
{
    [StructLayout(LayoutKind.Sequential)]
    private struct Rect { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)]
    private struct Point { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)]
    private struct ThreadInfo {
        public uint Size, Flags;
        public IntPtr Active, Focus, Capture, MenuOwner, MoveSize, Caret;
        public Rect CaretRect;
    }

    private delegate bool WindowVisitor(IntPtr hwnd, IntPtr data);
    [DllImport("kernel32.dll")] private static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] private static extern bool EnumWindows(WindowVisitor visitor, IntPtr data);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern int GetWindowText(IntPtr hwnd, StringBuilder title, int length);
    [DllImport("user32.dll")] private static extern bool SetProcessDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] private static extern bool GetWindowRect(IntPtr hwnd, out Rect rect);
    [DllImport("user32.dll")] private static extern bool GetClientRect(IntPtr hwnd, out Rect rect);
    [DllImport("user32.dll")] private static extern bool MoveWindow(IntPtr hwnd, int x, int y, int width, int height, bool repaint);
    [DllImport("user32.dll")] private static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x, int y, int width, int height, uint flags);
    [DllImport("user32.dll")] private static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] private static extern bool AttachThreadInput(uint thread, uint target, bool attach);
    [DllImport("user32.dll")] private static extern bool BringWindowToTop(IntPtr hwnd);
    [DllImport("user32.dll")] private static extern bool ClientToScreen(IntPtr hwnd, ref Point point);
    [DllImport("user32.dll")] private static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32.dll")] private static extern IntPtr GetAncestor(IntPtr hwnd, uint flags);
    [DllImport("user32.dll")] private static extern bool PostMessageW(IntPtr hwnd, uint msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint processId);
    [DllImport("user32.dll")] private static extern bool GetGUIThreadInfo(uint idThread, ref ThreadInfo info);

    public static IntPtr FindWindow(uint processId)
    {
        var target = IntPtr.Zero;
        EnumWindows((hwnd, data) => {
            uint owner;
            GetWindowThreadProcessId(hwnd, out owner);
            if (owner != processId) return true;
            var title = new StringBuilder(128);
            GetWindowText(hwnd, title, title.Capacity);
            if (title.ToString() != "\u4ee3\u53f7\uff1a\u5e1d\u56fd") return true;
            target = hwnd;
            return false;
        }, IntPtr.Zero);
        return target;
    }

    public static bool PrepareWindow(IntPtr hwnd)
    {
        SetProcessDpiAwarenessContext((IntPtr)(-4));
        Rect outer, client;
        if (!GetWindowRect(hwnd, out outer) || !GetClientRect(hwnd, out client))
            throw new InvalidOperationException("Cannot read the game window geometry.");
        var width = 1280 + (outer.Right - outer.Left) - client.Right;
        var height = 720 + (outer.Bottom - outer.Top) - client.Bottom;
        if (!MoveWindow(hwnd, 32, 32, width, height, true))
            throw new InvalidOperationException("Cannot resize the game window.");
        // Keep only the disposable probe viewport visible to the desktop compositor.
        if (!SetWindowPos(hwnd, (IntPtr)(-1), 0, 0, 0, 0, 0x0053))
            throw new InvalidOperationException("Cannot keep the probe viewport visible.");
        if (!SetForegroundWindow(hwnd)) {
            uint unused;
            var active = GetForegroundWindow();
            var thread = GetCurrentThreadId();
            var foreground = GetWindowThreadProcessId(active, out unused);
            if (foreground != 0 && thread != foreground && AttachThreadInput(thread, foreground, true)) {
                try { BringWindowToTop(hwnd); SetForegroundWindow(hwnd); }
                finally { AttachThreadInput(thread, foreground, false); }
            }
        }
        return GetForegroundWindow() == hwnd;
    }

    public static void Mouse(IntPtr hwnd, uint msg, int x, int y, int buttons)
    {
        if (!PostMessageW(hwnd, msg, (IntPtr)buttons, (IntPtr)((y << 16) | (x & 0xffff))))
            throw new InvalidOperationException("Cannot deliver a mouse event to the game window.");
    }

    public static int[] VisibleClientRect(IntPtr hwnd)
    {
        Rect size;
        var origin = new Point();
        if (!GetClientRect(hwnd, out size) || !ClientToScreen(hwnd, ref origin) ||
            GetAncestor(WindowFromPoint(new Point { X = origin.X + 20, Y = origin.Y + 20 }), 2) != hwnd ||
            GetAncestor(WindowFromPoint(new Point { X = origin.X + size.Right / 2, Y = origin.Y + size.Bottom / 2 }), 2) != hwnd)
            return null;
        return new[] { origin.X, origin.Y, size.Right, size.Bottom };
    }

    public static void TypeW(IntPtr hwnd)
    {
        uint unused;
        var thread = GetWindowThreadProcessId(hwnd, out unused);
        var info = new ThreadInfo { Size = (uint)Marshal.SizeOf(typeof(ThreadInfo)) };
        var focus = GetGUIThreadInfo(thread, ref info) && info.Active == hwnd && info.Focus != IntPtr.Zero
            ? info.Focus : hwnd;
        PostMessageW(focus, 0x0100, (IntPtr)0x57, (IntPtr)0x00110001);
        PostMessageW(focus, 0x0101, (IntPtr)0x57, (IntPtr)unchecked((int)0xc0110001));
    }

    public static void ReadLogs(Process process, string path)
    {
        var gate = new object();
        var onLine = new DataReceivedEventHandler((sender, args) => {
            if (args.Data == null) return;
            lock (gate) File.AppendAllText(path, args.Data + Environment.NewLine);
        });
        process.OutputDataReceived += onLine;
        process.ErrorDataReceived += onLine;
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
    }
}
'@

function Invoke-Click([IntPtr] $Window, [int] $X, [int] $Y) {
    [EmpireHudProbe]::Mouse($Window, 0x0200, $X, $Y, 0)
    [EmpireHudProbe]::Mouse($Window, 0x0201, $X, $Y, 1)
    Start-Sleep -Milliseconds 45
    [EmpireHudProbe]::Mouse($Window, 0x0202, $X, $Y, 0)
    Start-Sleep -Milliseconds 200
}

function Invoke-HudRun([string] $Gpu, [bool] $Overlay, [int] $Round) {
    $variant = if ($Overlay) { 'overlay' } else { 'baseline' }
    $name = "$Gpu-$Mode-$variant-$Round"
    $report = Join-Path $Output "$name.json"
    $log = Join-Path $Output "$name.log"
    [IO.File]::WriteAllText($log, '')
    $game = [Diagnostics.Process]::new()
    $game.StartInfo = [Diagnostics.ProcessStartInfo]::new($Executable, '--windowed')
    $game.StartInfo.WorkingDirectory = (Resolve-Path -LiteralPath 'crates/empire-client').Path
    $game.StartInfo.UseShellExecute = $false
    $game.StartInfo.CreateNoWindow = $true
    $game.StartInfo.RedirectStandardOutput = $true
    $game.StartInfo.RedirectStandardError = $true
    $envs = $game.StartInfo.EnvironmentVariables
    $envs['PATH'] = "$RustLib;$($envs['PATH'])"
    $envs['WGPU_BACKEND'] = $Gpu
    if (-not $envs.ContainsKey('WGPU_DEBUG')) { $envs['WGPU_DEBUG'] = '0' }
    $envs['EMPIRE_WEBVIEW2_HUD'] = [string][int]$Overlay
    $envs['EMPIRE_WEBVIEW2_PAGE'] = 'prototype'
    $envs['EMPIRE_WEBVIEW2_REPORT'] = $report
    $envs['EMPIRE_WEBVIEW2_DATA_DIR'] = $Profile
    $envs['EMPIRE_LAB_UNITS'] = '48'
    $envs['EMPIRE_LAB_OLD_TC'] = '1'
    $envs['EMPIRE_LOOK'] = 'golden'
    $envs['BEVY_ASSET_ROOT'] = $game.StartInfo.WorkingDirectory
    $envs['RUST_LOG'] = 'info,empire_client::hud::webview::native=debug'
    $envs['NO_COLOR'] = '1'
    foreach ($setting in @('EMPIRE_FAKE_UNITS', 'EMPIRE_MATCH_CONFIG', 'EMPIRE_CONTENT_REGISTRY', 'EMPIRE_LAB_SECONDS', 'EMPIRE_LAB_SKINNED', 'EMPIRE_LAB_MOVE', 'EMPIRE_LAB_FOCUS')) {
        $envs.Remove($setting)
    }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $started = $false
    try {
        $started = $game.Start()
        if (!$started) { throw 'Game process did not start.' }
        [EmpireHudProbe]::ReadLogs($game, $log)
        do {
            $game.Refresh()
            if ($game.HasExited) { throw "Game exited before creating a window. See $log" }
            $window = [EmpireHudProbe]::FindWindow($game.Id)
            if ($window -eq [IntPtr]::Zero) { Start-Sleep -Milliseconds 100 }
        } until ($window -ne [IntPtr]::Zero -or $timer.Elapsed.TotalSeconds -ge 8)
        if ($window -eq [IntPtr]::Zero) { throw "Game window was not ready. See $log" }
        $focused = [EmpireHudProbe]::PrepareWindow($window)
        Write-Verbose ("Tracing game HWND 0x{0:x}, foreground {1}" -f $window.ToInt64(), $focused)

        if ($Mode -eq 'interactive') {
            $pattern = 'rally \[(\d+), (\d+), (\d+), (\d+)\], note \[(\d+), (\d+), (\d+), (\d+)\]'
            do {
                $regions = [regex]::Match([string](Get-Content -LiteralPath $log -Raw), $pattern)
                if (!$regions.Success) { Start-Sleep -Milliseconds 80 }
            } until ($regions.Success -or $timer.Elapsed.TotalSeconds -ge 10)
            if (!$regions.Success) { throw "HUD never published hit regions. See $log" }
            Start-Sleep -Milliseconds 300
            $bounds = 1..8 | ForEach-Object { [int]$regions.Groups[$_].Value }
            Invoke-Click $window (($bounds[0] + $bounds[2]) / 2) (($bounds[1] + $bounds[3]) / 2)
            [EmpireHudProbe]::TypeW($window)
            Invoke-Click $window (($bounds[4] + $bounds[6]) / 2) (($bounds[5] + $bounds[7]) / 2)
            [EmpireHudProbe]::TypeW($window)
            Start-Sleep -Milliseconds 200
            Invoke-Click $window ([Math]::Max(500, $bounds[6] + 80)) 350
            [EmpireHudProbe]::TypeW($window)
        }

        # One middle-button gesture starts in the battlefield and repeatedly crosses the HUD.
        while ($timer.Elapsed.TotalSeconds -lt 6.0) { Start-Sleep -Milliseconds 40 }
        $camera = [Diagnostics.Stopwatch]::StartNew()
        [EmpireHudProbe]::Mouse($window, 0x0200, 640, 105, 0)
        [EmpireHudProbe]::Mouse($window, 0x0207, 640, 105, 16)
        $last = -1
        $posted = 0
        $shotTaken = $false
        $shotAt = if ($Capture) { 10.6 } else { 4.0 }
        while (!$game.HasExited -and $camera.Elapsed.TotalSeconds -lt 14.0) {
            if (($Mode -eq 'interactive' -or $Capture) -and !$shotTaken -and $camera.Elapsed.TotalSeconds -gt $shotAt) {
                $shotTaken = $true
                if ($screen = [EmpireHudProbe]::VisibleClientRect($window)) {
                    $shot = [Drawing.Bitmap]::new($screen[2], $screen[3])
                    $graphics = [Drawing.Graphics]::FromImage($shot)
                    try {
                        $graphics.CopyFromScreen($screen[0], $screen[1], 0, 0, $shot.Size)
                        $shot.Save((Join-Path $Output "$name.png"), [Drawing.Imaging.ImageFormat]::Png)
                    } finally { $graphics.Dispose(); $shot.Dispose() }
                }
            }
            $step = [int][Math]::Floor($camera.Elapsed.TotalSeconds * 60)
            if ($step -eq $last) {
                Start-Sleep -Milliseconds 6
                continue
            }
            $last = $step
            $x = [int](410 + 190 * [Math]::Cos($step * 0.031))
            $y = [int](105 + 32 * [Math]::Sin($step * 0.031))
            try { [EmpireHudProbe]::Mouse($window, 0x0200, $x, $y, 16); $posted++ }
            catch { if (!$game.HasExited) { throw } }
        }
        if (!$game.HasExited) { [EmpireHudProbe]::Mouse($window, 0x0208, 640, 105, 0) }
        if (!$game.WaitForExit(10000)) { throw "Game did not exit after the probe. See $log" }
        $game.WaitForExit()
        if ($game.ExitCode -ne 0 -or !(Test-Path -LiteralPath $report -PathType Leaf)) {
            throw "Game exited without a frame report. See $log"
        }
        $expectedBackend = if ($Gpu -eq 'dx12') { 'Dx12' } else { 'Vulkan' }
        if (!(Select-String -LiteralPath $log -Pattern "gpu: .* backend $expectedBackend ") -or
            !(Select-String -LiteralPath $log -SimpleMatch 'spawned 48 VAT villagers')) {
            throw "The requested graphics backend or the 48-unit scene did not load. See $log"
        }
        $result = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
        $minDragMoves = if ($Mode -eq 'interactive') { 1 } else { 200 }
        if ($result.cameraDragMoves -lt $minDragMoves -or ($Overlay -and $result.hudStatePushes -lt 10)) {
            throw "Only $($result.cameraDragMoves) of $posted cursor drag messages reached the scene or HUD is inactive. See $report"
        }
        if ($Mode -eq 'interactive') {
            $panel = $result.hudRegions[0]
            $hitsInPanel = @($result.gameLeftPresses | Where-Object { $_[0] -ge $panel[0] -and $_[0] -lt $panel[2] -and $_[1] -ge $panel[1] -and $_[1] -lt $panel[3] })
            if ($result.hudCommands -ne 1 -or $result.hudNoteLength -ne 1 -or $result.hudLeftPresses -lt 2 -or
                $hitsInPanel.Count -ne 0 -or @($result.gameLeftPresses).Count -lt 1 -or $result.gameWPresses -lt 2 -or !$result.rallyApplied) {
                throw "Unexpected pointer, editor ownership or command delivery in $report"
            }
        }
        [pscustomobject]@{
            backend = $Gpu; overlay = $Overlay; round = $Round
            meanMs = [Math]::Round($result.meanMs, 2); p99Ms = [Math]::Round($result.p99Ms, 2)
            maxMs = [Math]::Round($result.maxMs, 2); over50Ms = $result.over50Ms
            drag = $result.cameraDragMoves; report = $report
        }
    }
    finally {
        if ($started -and !$game.HasExited -and (!$game.CloseMainWindow() -or !$game.WaitForExit(3000))) {
            $game.Kill()
            $game.WaitForExit()
        }
        $game.Dispose()
    }
}

try {
    if ($Mode -eq 'interactive' -or $Capture) { Add-Type -AssemblyName System.Drawing }
    foreach ($gpu in $Backend) {
        if ($Mode -eq 'interactive') {
            Invoke-HudRun $gpu $true 1
        } else {
            foreach ($round in 1..$Rounds) {
                foreach ($overlay in $(if ($round % 2) { @($false, $true) } else { @($true, $false) })) {
                    Invoke-HudRun $gpu $overlay $round
                }
            }
        }
    }
} finally {
    if (Test-Path -LiteralPath $Profile -PathType Container) {
        $owned = Get-Item -LiteralPath $Profile
        if ($owned.Parent.FullName -eq (Get-Item -LiteralPath $Output).FullName -and
            !($owned.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
            !(Get-ChildItem -LiteralPath $owned.FullName -Force -Recurse -Attributes ReparsePoint)) {
            for ($attempt = 1; $attempt -le 3; $attempt++) {
                try {
                    Remove-Item -LiteralPath $owned.FullName -Recurse -ErrorAction Stop
                    break
                } catch {
                    if ($attempt -eq 3) { Write-Warning "Cannot delete the temporary profile $($owned.FullName). $_" }
                    else { Start-Sleep -Milliseconds 350 }
                }
            }
        }
    }
}
