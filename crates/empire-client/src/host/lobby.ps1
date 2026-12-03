$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8

try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $wire = [IO.StreamReader]::new([Console]::OpenStandardInput(), $utf8)
    $launch = $wire.ReadLine() | ConvertFrom-Json
    $maps = @($launch.maps)
    $fixture = $launch.fixture
    if (!$maps.Count) { throw '地图目录中没有可用的骨架。' }

    $dialog = [Windows.Forms.Form]::new()
    $dialog.Text = '代号：帝国 · 遭遇战'
    $dialog.Font = [Drawing.Font]::new('Microsoft YaHei UI', 10)
    $dialog.AutoScaleMode = 'Font'
    $dialog.FormBorderStyle = 'FixedDialog'
    $dialog.StartPosition = 'CenterScreen'
    $dialog.MaximizeBox = $false
    $dialog.MinimizeBox = $false
    $dialog.ClientSize = [Drawing.Size]::new(480, 346)

    function Add-Control($control, $x, $y, $w, $h, $name) {
        $control.SetBounds($x, $y, $w, $h)
        $control.AccessibleName = $name
        $dialog.Controls.Add($control)
        return $control
    }
    function Add-Label($text, $x, $y, $w, $h) {
        $label = Add-Control ([Windows.Forms.Label]::new()) $x $y $w $h $text
        $label.Text = $text
        return $label
    }
    $null = Add-Label '地图' 24 20 415 24
    $list = Add-Control ([Windows.Forms.ComboBox]::new()) 24 47 432 32 '地图'
    $list.DropDownStyle = 'DropDownList'
    foreach ($map in $maps) { $null = $list.Items.Add($map.displayName) }
    $description = Add-Label '' 24 92 432 46
    $null = Add-Label '对局席位' 24 146 220 24
    $null = Add-Label '地图种子' 278 146 178 24
    $seats = Add-Control ([Windows.Forms.ComboBox]::new()) 24 174 230 32 '对局席位'
    $seats.DropDownStyle = 'DropDownList'
    $seed = Add-Control ([Windows.Forms.NumericUpDown]::new()) 278 174 178 32 '地图种子'
    $seed.Minimum = [long]::MinValue
    $seed.Maximum = [long]::MaxValue
    $seed.Value = Get-Random -Maximum ([int]::MaxValue)
    $competitive = Add-Control ([Windows.Forms.CheckBox]::new()) 24 222 432 32 '竞技模式'
    $competitive.Text = '竞技模式（双方获得相同的随机点位和数量）'
    $start = Add-Control ([Windows.Forms.Button]::new()) 236 286 108 36 '开始对局'
    $start.Text = '开始对局'
    $start.DialogResult = 'OK'
    $close = Add-Control ([Windows.Forms.Button]::new()) 354 286 102 36 '取消'
    $close.Text = '取消'
    $close.DialogResult = 'Cancel'
    $dialog.AcceptButton = $start
    $dialog.CancelButton = $close

    $mode = Add-Control ([Windows.Forms.Button]::new()) 24 286 140 36 '局域网联机'
    $mode.Text = '局域网联机'
    $lan = @{ open = $false; joined = $false; ready = $false; host = $false }
    $lanControls = @(
        (Add-Label '中继地址' 24 228 268 23)
        (Add-Label '玩家名' 310 228 146 23)
        (Add-Label '房间号' 24 297 160 23)
        (Add-Label '选择席位' 200 297 132 23)
    )
    $relay = Add-Control ([Windows.Forms.TextBox]::new()) 24 253 265 30 '中继地址'
    $relay.Text = 'ws://127.0.0.1:8787/'
    $name = Add-Control ([Windows.Forms.TextBox]::new()) 310 253 146 30 '玩家名'
    $nickname = [Environment]::UserName
    $name.Text = $nickname.Substring(0, [Math]::Min(24, $nickname.Length))
    $name.MaxLength = 24
    $code = Add-Control ([Windows.Forms.TextBox]::new()) 24 321 152 30 '房间号'
    $code.CharacterCasing = 'Upper'
    $code.MaxLength = 12
    $seat = Add-Control ([Windows.Forms.NumericUpDown]::new()) 200 321 115 30 '选择席位'
    $seat.Minimum = 1
    $seat.Maximum = 8
    $coRule = Add-Control ([Windows.Forms.CheckBox]::new()) 333 317 124 32 '允许共管'
    $coRule.Text = '允许共管'
    $coRule.Checked = $true
    $create = Add-Control ([Windows.Forms.Button]::new()) 24 369 106 35 '建房'
    $create.Text = '建房'
    $join = Add-Control ([Windows.Forms.Button]::new()) 142 369 106 35 '加入'
    $join.Text = '加入'
    $advance = Add-Control ([Windows.Forms.Button]::new()) 328 369 128 35 '房间操作'
    $advance.Enabled = $false
    $roster = Add-Control ([Windows.Forms.ListBox]::new()) 24 419 432 105 '房间席位与就绪状态'
    $roomStatus = Add-Label '建房使用上方地图与种子。请先启动局域网中继。' 24 531 432 48
    $lanControls += @($relay, $name, $code, $seat, $coRule, $create, $join, $advance, $roster, $roomStatus)
    foreach ($control in $lanControls) { $control.Visible = $false }

    function Send-Request($request) {
        [Console]::Out.WriteLine(($request | ConvertTo-Json -Depth 8 -Compress))
        [Console]::Out.Flush()
    }

    function Update-RoomButtons {
        $create.Enabled = !$lan.joined
        $join.Enabled = !$lan.joined
        $advance.Enabled = $lan.joined
        foreach ($field in @($relay, $name, $seat, $coRule, $list, $seed, $seats)) { $field.Enabled = !$lan.joined }
        $code.ReadOnly = $lan.joined
        $mode.Enabled = !$lan.joined
    }

    function Enter-Room([string]$action) {
        $request = @{ action = $action; relay = $relay.Text; name = $name.Text; code = $code.Text; seat = [int]$seat.Value - 1 }
        if ($action -eq 'create') {
            $chosen = $maps[$list.SelectedIndex]
            $size = $chosen.sizes[$seats.SelectedIndex]
            if ($seat.Value -gt $size.seats) { $roomStatus.Text = '请选择这张地图可用的席位。'; return }
            if ([Math]::Abs($seed.Value) -gt 9007199254740991) { $roomStatus.Text = '联机地图种子需在 ±9007199254740991 以内。'; return }
            $request.seats = $size.seats
            $request.config = @{ templateId = $chosen.id; seed = [long]$seed.Value; mapSize = $size.sizeTiles; allowCoRule = $coRule.Checked }
        }
        $roomStatus.Text = '正在连接中继…'
        $create.Enabled = $false
        $join.Enabled = $false
        $mode.Enabled = $false
        Send-Request $request
    }

    $mode.add_Click({
        $lan.open = !$lan.open
        foreach ($control in $lanControls) { $control.Visible = $lan.open }
        $competitive.Visible = !$lan.open
        $start.Visible = !$lan.open
        if ($lan.open) {
            $mode.Text = '单人遭遇战'
            $dialog.Text = '代号：帝国 · 局域网联机'
            $mode.Top = 589
            $close.Top = 589
            $dialog.ClientSize = [Drawing.Size]::new(480, 647)
            $dialog.AcceptButton = $null
        } else {
            $mode.Text = '局域网联机'
            $dialog.Text = '代号：帝国 · 遭遇战'
            $mode.Top = 286
            $close.Top = 286
            $dialog.ClientSize = [Drawing.Size]::new(480, 346)
            $dialog.AcceptButton = $start
        }
    })
    $create.add_Click({ Enter-Room 'create' })
    $join.add_Click({ Enter-Room 'join' })
    $advance.add_Click({
        $advance.Enabled = $false
        if ($lan.host) { Send-Request @{ action = 'start' } }
        else { Send-Request @{ action = 'ready'; ready = !$lan.ready } }
    })

    $wireState = @{ line = $wire.ReadLineAsync() }
    $timer = [Windows.Forms.Timer]::new()
    $timer.Interval = 45
    $timer.add_Tick({
        if (!$wireState.line.IsCompleted) { return }
        $line = $wireState.line.GetAwaiter().GetResult()
        if ($null -eq $line) { $dialog.Close(); return }
        $reply = $line | ConvertFrom-Json
        if ($reply.type -eq 'started') { $dialog.Close(); return }
        $wireState.line = $wire.ReadLineAsync()
        if ($reply.type -eq 'error') {
            if ($reply.disconnected) { $lan.joined = $false; $roster.Items.Clear() }
            Update-RoomButtons
            $roomStatus.Text = $reply.message
            return
        }
        $status = $reply.status
        if (!$status) { return }
        $lan.joined = $true
        $lan.host = $status.room.hostClientId -eq $status.you
        $code.Text = $status.room.roomCode
        $seat.Value = [int]$status.yourSeat + 1
        for ($i = 0; $i -lt $maps.Count; $i++) {
            if ($maps[$i].id -eq $status.room.config.templateId) { $list.SelectedIndex = $i; break }
        }
        for ($i = 0; $i -lt $maps[$list.SelectedIndex].sizes.Count; $i++) {
            if ($maps[$list.SelectedIndex].sizes[$i].seats -eq $status.room.seats.Count) { $seats.SelectedIndex = $i; break }
        }
        $seed.Value = [decimal]$status.room.config.seed
        $roster.BeginUpdate()
        try {
            $roster.Items.Clear()
            foreach ($entry in $status.room.seats) {
                $index = $entry.seatIndex + 1
                $players = @($entry.coRulerMembers | Where-Object { $_ } | ForEach-Object {
                    $mark = if ($_.clientId -eq $status.room.hostClientId) { '房主' } elseif ($_.ready) { '已就绪' } else { '未就绪' }
                    '{0}（{1}）' -f $_.name, $mark
                })
                if (!$players.Count -or $entry.occupant -ne 'human') { $players = @($entry.name) }
                $null = $roster.Items.Add(('{0} 席 · {1}' -f $index, ($players -join '、')))
                if ($entry.seatIndex -eq $status.yourSeat) {
                    $me = @($entry.coRulerMembers | Where-Object clientId -EQ $status.you)
                    $lan.ready = if ($me.Count) { [bool]$me[0].ready } else { [bool]$entry.ready }
                }
            }
        } finally { $roster.EndUpdate() }
        Update-RoomButtons
        $advance.Text = if ($lan.host) { '开始联机对局' } elseif ($lan.ready) { '取消准备' } else { '准备' }
        $roomStatus.Text = if ($lan.host) { '房间号可复制给队友。开局后空席由电脑接管。' } else { '准备后由房主开局。' }
        if ($fixture -and !$lan.fixtureAdvanced) {
            $shared = @($status.room.seats | Where-Object { $_.seatIndex -eq $status.yourSeat })[0]
            if ((!$lan.host -and !$lan.ready) -or ($lan.host -and $shared.ready -and $shared.coRulers.Count -ge 2)) {
                $lan.fixtureAdvanced = $true
                $advance.PerformClick()
            }
        }
    })

    $list.add_SelectedIndexChanged({
        $map = $maps[$list.SelectedIndex]
        $description.Text = $map.question
        $seats.Items.Clear()
        foreach ($size in $map.sizes) {
            $null = $seats.Items.Add(('{0} 席 · {1} × {1}' -f $size.seats, $size.sizeTiles))
        }
        $start.Enabled = $seats.Items.Count -gt 0
        if ($start.Enabled) { $seats.SelectedIndex = 0 }
    })
    $list.SelectedIndex = 0
    if ($fixture) {
        $dialog.add_Shown({
            $mode.PerformClick()
            $relay.Text = $fixture.relay
            $name.Text = $fixture.name
            $seed.Value = 1000
            $seat.Value = 1
            if ($fixture.room) {
                $code.Text = $fixture.room
                $join.PerformClick()
            } else { $create.PerformClick() }
        })
    }
    $timer.Start()
    if ($dialog.ShowDialog() -eq 'OK') {
        $chosen = $maps[$list.SelectedIndex]
        $result = @{
            skeleton = $chosen.id
            seats = $chosen.sizes[$seats.SelectedIndex].seats
            seed = [long]$seed.Value
            competitive = $competitive.Checked
        }
        Send-Request @{ action = 'skirmish'; settings = $result }
    }
} catch {
    [Console]::Error.WriteLine($_)
    exit 1
} finally {
    if ($timer) { $timer.Dispose() }
    if ($dialog) { $dialog.Dispose() }
}
