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
    $civilizations = @($launch.civilizations)
    $fixture = $launch.fixture
    if (!$maps.Count) { throw '地图目录中没有可用的骨架。' }
    if (!$civilizations.Count) { throw '文明目录为空。' }
    $civIds = @('random') + @($civilizations.id)
    $difficultyIds = @('casual', 'standard', 'hard', 'grandmaster')
    $settingsPath = Join-Path $env:APPDATA 'ProjectEmpire/skirmish-lobby.json'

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

    $columns = @(
        (Add-Label '席位' 24 263 98 24)
        (Add-Label '文明' 126 263 175 24)
        (Add-Label 'AI 难度' 318 263 135 24)
    )
    $line = Add-Control ([Windows.Forms.Label]::new()) 24 255 432 1 '席位设置'
    $line.BackColor = [Drawing.SystemColors]::ControlDark
    $army = Add-Control ([Windows.Forms.Panel]::new()) 24 288 432 180 '玩家与电脑'
    $army.AutoScroll = $true
    $skirmishControls = $columns + @($line, $army, $competitive, $start)
    function New-RosterControl($control, $text, $x, $width) {
        $control.SetBounds($x, 0, $width, 27)
        $control.AccessibleName = $text
        $army.Controls.Add($control)
        return $control
    }
    $maxSeats = ($maps.sizes | ForEach-Object { $_.seats } | Measure-Object -Maximum).Maximum
    $rows = @(for ($i = 0; $i -lt $maxSeats; $i++) {
        $team = New-RosterControl ([Windows.Forms.Label]::new()) '队伍' 0 412
        $team.TextAlign = 'MiddleLeft'
        $team.BackColor = [Drawing.SystemColors]::ControlLight
        $team.ForeColor = [Drawing.SystemColors]::ControlText
        $team.Padding = [Windows.Forms.Padding]::new(6, 0, 0, 0)
        $team.Height = 23
        $who = if (!$i) { '你' } else { "电脑 $i" }
        $role = New-RosterControl ([Windows.Forms.Label]::new()) $who 0 97
        $role.Text = $who
        $role.TextAlign = 'MiddleLeft'
        $civ = New-RosterControl ([Windows.Forms.ComboBox]::new()) "${who}的文明" 102 175
        $civ.DropDownStyle = 'DropDownList'
        $civ.Items.AddRange([object[]](@('随机') + @($civilizations.displayName)))
        $civ.SelectedIndex = 0
        if ($i) {
            $level = New-RosterControl ([Windows.Forms.ComboBox]::new()) "${who}的难度" 294 118
            $level.DropDownStyle = 'DropDownList'
            $level.Items.AddRange([object[]]@('休闲', '标准', '困难', '宗师'))
            $level.SelectedIndex = 1
        } else {
            $level = New-RosterControl ([Windows.Forms.Label]::new()) '玩家操作' 294 118
            $level.Text = '—'
            $level.ForeColor = [Drawing.SystemColors]::GrayText
            $level.TextAlign = 'MiddleLeft'
        }
        @{ team = $team; role = $role; civ = $civ; level = $level }
    })
    function Update-Seats {
        if ($seats.SelectedIndex -lt 0 -or $lan.open) { return }
        $size = $maps[$list.SelectedIndex].sizes[$seats.SelectedIndex]
        $y = 0
        $army.SuspendLayout()
        try {
            $army.AutoScrollPosition = [Drawing.Point]::Empty
            for ($i = 0; $i -lt $rows.Count; $i++) {
                $row = $rows[$i]
                $active = $i -lt $size.seats
                $group = $active -and $size.teamSize -gt 1 -and $i % $size.teamSize -eq 0
                $row.team.Visible = $group
                if ($group) {
                    $side = if ($i) { '对方' } else { '我方' }
                    $row.team.Text = '队伍 {0} · {1}' -f (1 + $i / $size.teamSize), $side
                    $row.team.Top = $y
                    $y += 28
                }
                foreach ($field in @($row.role, $row.civ, $row.level)) {
                    $field.Visible = $active
                    if ($active) { $field.Top = $y }
                }
                if ($active) { $y += 36 }
            }
            $screen = [Windows.Forms.Screen]::FromControl($dialog).WorkingArea
            $available = $screen.Height - $army.Top - 130
            $army.Height = [Math]::Min($y, [Math]::Max(66, $available))
        } finally { $army.ResumeLayout() }
        $footer = $army.Bottom + 12
        foreach ($button in @($mode, $start, $close)) { $button.Top = $footer }
        $dialog.ClientSize = [Drawing.Size]::new(480, $footer + 60)
        if ($dialog.Visible -and $dialog.Bottom -gt $screen.Bottom) {
            $dialog.Top = [Math]::Max($screen.Top, $screen.Bottom - $dialog.Height)
        }
    }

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
        foreach ($control in $skirmishControls) { $control.Visible = !$lan.open }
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
            Update-Seats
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

    $seats.add_SelectedIndexChanged({ Update-Seats })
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
    if (!$fixture) {
        try {
            $saved = [IO.File]::ReadAllText($settingsPath, $utf8) | ConvertFrom-Json
            $mapIndex = [Array]::IndexOf(@($maps.id), $saved.skeleton)
            if ($mapIndex -ge 0) {
                $list.SelectedIndex = $mapIndex
                $sizeIndex = [Array]::IndexOf(@($maps[$mapIndex].sizes.seats), $saved.seats)
                if ($sizeIndex -ge 0) { $seats.SelectedIndex = $sizeIndex }
            }
            if ($null -ne $saved.seed) { $seed.Value = [long]$saved.seed }
            $competitive.Checked = $saved.competitive -eq $true
            for ($i = 0; $i -lt $rows.Count; $i++) {
                if ($i -lt $saved.civs.Count) {
                    $rows[$i].civ.SelectedIndex = [Math]::Max(0, [Array]::IndexOf($civIds, $saved.civs[$i]))
                }
                if ($i -gt 0 -and $i -le $saved.difficulties.Count) {
                    $index = [Array]::IndexOf($difficultyIds, $saved.difficulties[$i - 1])
                    if ($index -ge 0) { $rows[$i].level.SelectedIndex = $index }
                }
            }
        } catch [IO.FileNotFoundException] {
            # No saved match yet.
        } catch [IO.DirectoryNotFoundException] {
            # First launch, before any ProjectEmpire settings have been saved.
        } catch {
            $null = [Windows.Forms.MessageBox]::Show("未能恢复上次的设置：$($_.Exception.Message)", '遭遇战设置', 'OK', 'Warning')
        }
    }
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
        $count = $chosen.sizes[$seats.SelectedIndex].seats
        $allCivs = @($rows | ForEach-Object { $civIds[$_.civ.SelectedIndex] })
        $allLevels = @($rows | Select-Object -Skip 1 | ForEach-Object { $difficultyIds[$_.level.SelectedIndex] })
        $result = @{
            skeleton = $chosen.id
            seats = $count
            seed = [long]$seed.Value
            competitive = $competitive.Checked
            civs = @(for ($i = 0; $i -lt $count; $i++) {
                if ($allCivs[$i] -eq 'random') { $null } else { $allCivs[$i] }
            })
            difficulties = @($allLevels | Select-Object -First ($count - 1))
        }
        $saved = $result.Clone()
        $saved.civs = $allCivs
        $saved.difficulties = $allLevels
        $temporary = "$settingsPath.$PID.tmp"
        try {
            $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($settingsPath))
            [IO.File]::WriteAllText($temporary, ($saved | ConvertTo-Json -Depth 4), $utf8)
            try { [IO.File]::Move($temporary, $settingsPath) }
            catch [IO.IOException] { [IO.File]::Replace($temporary, $settingsPath, [NullString]::Value) }
        } catch {
            $null = [Windows.Forms.MessageBox]::Show("本局仍将开始，但设置未保存：$($_.Exception.Message)", '遭遇战设置', 'OK', 'Warning')
        } finally {
            if ([IO.File]::Exists($temporary)) { [IO.File]::Delete($temporary) }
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
