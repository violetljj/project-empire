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
    $lan = @{ joined = $false; ready = $false; host = $false }

    $dialog = [Windows.Forms.Form]::new()
    $dialog.Text = '代号：帝国 · 局域网联机'
    $dialog.Font = [Drawing.Font]::new('Microsoft YaHei UI', 11)
    $dialog.AutoScaleMode = 'Font'
    $dialog.FormBorderStyle = 'FixedDialog'
    $dialog.StartPosition = 'CenterScreen'
    $dialog.MaximizeBox = $false
    $dialog.MinimizeBox = $false
    $dialog.ShowIcon = $false
    $dialog.ClientSize = [Drawing.Size]::new(644, 548)

    function Get-Ink($hex) { [Drawing.ColorTranslator]::FromHtml("#$hex") }
    $night = Get-Ink '17252E'
    $paper = Get-Ink 'FAF8EE'
    $silver = Get-Ink 'CAD4D3'
    $gold = Get-Ink 'FFE0A4'
    $brass = Get-Ink 'CDAC73'
    $line = Get-Ink '506065'
    $fieldInk = Get-Ink '0F1D26'
    $alert = Get-Ink 'FFA18C'
    $dialog.BackColor = $night
    $dialog.ForeColor = $paper
    $headFont = [Drawing.Font]::new($dialog.Font.FontFamily, 16, [Drawing.FontStyle]::Bold)
    $groupFont = [Drawing.Font]::new($dialog.Font, [Drawing.FontStyle]::Bold)

    function Add-Control($parent, $control, $x, $y, $w, $h, $caption) {
        $control.SetBounds($x, $y, $w, $h)
        $control.AccessibleName = $caption
        $parent.Controls.Add($control)
        return $control
    }
    function Add-Label($parent, $text, $x, $y, $w, $h, $color = $silver) {
        $label = Add-Control $parent ([Windows.Forms.Label]::new()) $x $y $w $h $text
        $label.Text = $text
        $label.UseMnemonic = $false
        $label.AutoEllipsis = $true
        $label.TextAlign = 'MiddleLeft'
        $label.ForeColor = $color
        return $label
    }
    function Add-Group($parent, $text, $y) {
        $label = Add-Label $parent $text 0 $y 94 28 $gold
        $label.Font = $groupFont
        $rule = Add-Control $parent ([Windows.Forms.Panel]::new()) 96 ($y + 14) 476 1 ''
        $rule.BackColor = $line
    }
    function Add-Field($parent, $control, $x, $y, $w, $caption) {
        $frame = Add-Control $parent ([Windows.Forms.Panel]::new()) $x $y $w 36 $caption
        $frame.BackColor = $fieldInk
        $frame.add_Paint({
            $ink = if ($this.ContainsFocus) { $gold } else { $line }
            $pen = [Drawing.Pen]::new($ink)
            try { $_.Graphics.DrawLine($pen, 0, 35, $this.Width, 35) } finally { $pen.Dispose() }
        })
        $control.BackColor = $fieldInk
        $control.ForeColor = $paper
        $top = 7
        if ($control -is [Windows.Forms.ComboBox]) {
            $control.DropDownStyle = 'DropDownList'
            $control.FlatStyle = 'Popup'
            $top = 4
        } else { $control.BorderStyle = 'None' }
        $control.add_GotFocus({ $this.Parent.Invalidate() })
        $control.add_LostFocus({ $this.Parent.Invalidate() })
        $frame.add_Click({ $this.Controls[0].Select() })
        Add-Control $frame $control 9 $top ($w - 16) 26 $caption
    }
    function Add-Action($parent, $text, $x, $y, $primary = $false) {
        $button = Add-Control $parent ([Windows.Forms.Button]::new()) $x $y 130 38 $text
        $button.Text = $text
        $button.FlatStyle = 'Flat'
        $button.FlatAppearance.BorderColor = $brass
        $button.ForeColor = $gold
        $button.FlatAppearance.MouseOverBackColor = Get-Ink '30414A'
        $button.FlatAppearance.MouseDownBackColor = $line
        if ($primary) {
            $button.ForeColor = $night
            $button.BackColor = $gold
            $button.FlatAppearance.BorderSize = 0
            $button.FlatAppearance.MouseOverBackColor = $paper
            $button.FlatAppearance.MouseDownBackColor = $brass
            $button.Font = $groupFont
        }
        return $button
    }

    # Draw the two gilded branches of the field clock at native resolution.
    $heading = Add-Label $dialog '局域网联机' 0 0 644 76 $paper
    $heading.Font = $headFont
    $heading.TextAlign = 'MiddleCenter'
    $heading.add_Paint({
        $g = $_.Graphics
        $g.SmoothingMode = 'AntiAlias'
        $pen = [Drawing.Pen]::new($brass, 1.2)
        $brush = [Drawing.SolidBrush]::new($gold)
        try {
            foreach ($side in -1,1) {
                $g.ResetTransform()
                $g.TranslateTransform(322, 38)
                $g.ScaleTransform($side, 1)
                $g.DrawLine($pen, 115, 0, 286, 0)
                $g.DrawBezier($pen, 67, 13, 83, 6, 91, -2, 94, -16)
                foreach ($p in @(@(82,1,-65), @(88,-5,-70), @(85,-1,-22), @(78,6,-4))) {
                    $save = $g.Save()
                    $g.TranslateTransform($p[0], $p[1])
                    $g.RotateTransform($p[2])
                    $g.FillEllipse($brush, 0, -2, 11, 4)
                    $g.Restore($save)
                }
            }
        } finally { $g.ResetTransform(); $brush.Dispose(); $pen.Dispose() }
    })

    # Only show the roster after a room exists. Both pages share a status and exit rail.
    $setup = Add-Control $dialog ([Windows.Forms.Panel]::new()) 36 78 572 388 '联机设置'
    $room = Add-Control $dialog ([Windows.Forms.Panel]::new()) 36 78 572 388 '房间'
    $room.Visible = $false
    $null = Add-Label $setup '玩家名' 0 0 160 24
    $null = Add-Label $setup '我的席位' 176 0 96 24
    $null = Add-Label $setup '中继地址' 288 0 284 24
    $name = Add-Field $setup ([Windows.Forms.TextBox]::new()) 0 30 160 '玩家名'
    $nickname = [Environment]::UserName
    $name.Text = $nickname.Substring(0, [Math]::Min(24, $nickname.Length))
    $name.MaxLength = 24
    $seat = Add-Field $setup ([Windows.Forms.NumericUpDown]::new()) 176 30 96 '我的席位'
    $seat.Minimum = 1
    $seat.Maximum = 8
    $relay = Add-Field $setup ([Windows.Forms.TextBox]::new()) 288 30 284 '中继地址'
    $relay.Text = 'ws://127.0.0.1:8787/'

    Add-Group $setup '新建对局' 92
    $null = Add-Label $setup '地图' 0 132 160 24
    $null = Add-Label $setup '对局席位' 176 132 180 24
    $null = Add-Label $setup '地图种子' 372 132 200 24
    $list = Add-Field $setup ([Windows.Forms.ComboBox]::new()) 0 162 160 '地图'
    foreach ($map in $maps) { $null = $list.Items.Add($map.displayName) }
    $seats = Add-Field $setup ([Windows.Forms.ComboBox]::new()) 176 162 180 '对局席位'
    $seed = Add-Field $setup ([Windows.Forms.NumericUpDown]::new()) 372 162 200 '地图种子'
    $seed.Minimum = [long]::MinValue
    $seed.Maximum = [long]::MaxValue
    $seed.Value = Get-Random -Maximum ([int]::MaxValue)
    $description = Add-Label $setup '' 0 203 572 28
    $coRule = Add-Control $setup ([Windows.Forms.CheckBox]::new()) 2 244 284 32 '允许共管'
    $coRule.Text = '允许多人共管同一席位'
    $coRule.Checked = $true
    $coRule.FlatStyle = 'Flat'
    $coRule.ForeColor = $gold
    $coRule.FlatAppearance.CheckedBackColor = $fieldInk
    $create = Add-Action $setup '创建房间' 442 241 $true

    Add-Group $setup '已有房间' 304
    $null = Add-Label $setup '房间号' 0 347 76 36
    $code = Add-Field $setup ([Windows.Forms.TextBox]::new()) 88 347 326 '房间号'
    $code.CharacterCasing = 'Upper'
    $code.MaxLength = 12
    $join = Add-Action $setup '加入房间' 442 346

    $null = Add-Label $room '房间号' 0 2 76 36
    $roomCode = Add-Field $room ([Windows.Forms.TextBox]::new()) 88 2 208 '房间号'
    $roomCode.ReadOnly = $true
    $roomCode.ForeColor = $gold
    $roomCode.Font = $groupFont
    $identity = Add-Label $room '' 310 2 262 36 $paper
    $identity.TextAlign = 'MiddleRight'
    $summary = Add-Label $room '' 0 46 572 32
    Add-Group $room '对局席位' 94
    $roster = Add-Control $room ([Windows.Forms.ListBox]::new()) 0 136 572 194 '房间席位与就绪状态'
    $roster.ForeColor = $paper
    $roster.BackColor = $night
    $roster.BorderStyle = 'None'
    $roster.IntegralHeight = $false
    $roster.DrawMode = 'OwnerDrawFixed'
    $roster.ItemHeight = 46
    $roster.add_DrawItem({
        if ($_.Index -lt 0) { return }
        $bounds = $_.Bounds
        $selected = $_.State.HasFlag([Windows.Forms.DrawItemState]::Selected)
        $g = $_.Graphics
        $index = $lan.entries[$_.Index].seatIndex
        $mine = $index -eq $lan.seat
        $tint = if ($mine) { $gold } else { $silver }
        $bg = if ($selected) { $line } elseif ($mine) { $fieldInk } else { $night }
        $flags = [Windows.Forms.TextFormatFlags]'VerticalCenter,SingleLine,NoPrefix,EndEllipsis'
        $brush = [Drawing.SolidBrush]::new($bg)
        try { $g.FillRectangle($brush, $bounds) } finally { $brush.Dispose() }
        $number = [Drawing.Rectangle]::new(10, $bounds.Y, 90, $bounds.Height)
        $names = [Drawing.Rectangle]::new(108, $bounds.Y, ($bounds.Width - 112), $bounds.Height)
        [Windows.Forms.TextRenderer]::DrawText($g, ('第 {0} 席' -f ($index + 1)), $groupFont, $number, $tint, $flags)
        [Windows.Forms.TextRenderer]::DrawText($g, $this.Items[$_.Index], $this.Font, $names, $paper, $flags)
        $_.DrawFocusRectangle()
    })
    $playerTip = [Windows.Forms.ToolTip]::new()
    $roster.add_MouseMove({
        $i = $this.IndexFromPoint($_.Location)
        if ($i -ne $lan.tipIndex) {
            $lan.tipIndex = $i
            $text = if ($i -ge 0) { $this.Items[$i] } else { '' }
            $playerTip.SetToolTip($this, $text)
        }
    })
    $advance = Add-Action $room '准备' 442 346 $true
    $advance.Enabled = $false
    $rule = Add-Control $dialog ([Windows.Forms.Panel]::new()) 36 488 572 1 ''
    $rule.BackColor = $line
    $roomStatus = Add-Label $dialog '联机前请先启动中继服务。' 36 493 468 50
    $close = Add-Action $dialog '取消' 516 499
    $close.Width = 92
    $close.FlatAppearance.BorderSize = 0
    $close.ForeColor = $silver
    $close.DialogResult = 'Cancel'
    $dialog.CancelButton = $close

    function Send-Request($request) {
        [Console]::Out.WriteLine(($request | ConvertTo-Json -Depth 8 -Compress))
        [Console]::Out.Flush()
    }

    function Update-RoomButtons {
        $switching = $room.Visible -ne $lan.joined
        $setup.Visible = !$lan.joined
        $room.Visible = $lan.joined
        $create.Enabled = !$lan.joined
        $join.Enabled = !$lan.joined
        $advance.Enabled = $lan.joined
        $close.Text = if ($lan.joined) { '离开房间' } else { '取消' }
        $close.AccessibleName = $close.Text
        if ($switching) {
            if ($lan.joined) { $roomCode.Select() } else { $name.Select() }
        }
    }

    function Enter-Room([string]$action) {
        $roomStatus.ForeColor = $alert
        if (!$name.Text.Trim()) { $name.Select(); $roomStatus.Text = '请填写玩家名。'; return }
        if (!$relay.Text.Trim()) { $relay.Select(); $roomStatus.Text = '请填写中继地址。'; return }
        if ($action -eq 'join' -and !$code.Text.Trim()) { $code.Select(); $roomStatus.Text = '请输入房间号。'; return }
        $request = @{ action = $action; relay = $relay.Text; name = $name.Text; code = $code.Text; seat = [int]$seat.Value - 1 }
        if ($action -eq 'create') {
            $chosen = $maps[$list.SelectedIndex]
            $size = $chosen.sizes[$seats.SelectedIndex]
            if ($seat.Value -gt $size.seats) { $seat.Select(); $roomStatus.Text = "请选择第 1 至 $($size.seats) 席。"; return }
            if ([Math]::Abs($seed.Value) -gt 9007199254740991) { $seed.Select(); $roomStatus.Text = '联机地图种子需在 ±9007199254740991 以内。'; return }
            $request.seats = $size.seats
            $request.config = @{ templateId = $chosen.id; seed = [long]$seed.Value; mapSize = $size.sizeTiles; allowCoRule = $coRule.Checked }
        }
        $roomStatus.ForeColor = $silver
        $roomStatus.Text = '正在连接中继…'
        $create.Enabled = $false
        $join.Enabled = $false
        Send-Request $request
    }

    $create.add_Click({ Enter-Room 'create' })
    $join.add_Click({ Enter-Room 'join' })
    $code.add_KeyDown({
        if ($_.KeyCode -eq 'Enter') { $_.SuppressKeyPress = $true; $join.PerformClick() }
    })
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
            $roomStatus.ForeColor = $alert
            $roomStatus.Text = $reply.message
            return
        }
        $status = $reply.status
        if (!$status) { return }
        $lan.joined = $true
        $lan.host = $status.room.hostClientId -eq $status.you
        $code.Text = $status.room.roomCode
        $roomCode.Text = $code.Text
        $seat.Value = [int]$status.yourSeat + 1
        for ($i = 0; $i -lt $maps.Count; $i++) {
            if ($maps[$i].id -eq $status.room.config.templateId) { $list.SelectedIndex = $i; break }
        }
        for ($i = 0; $i -lt $maps[$list.SelectedIndex].sizes.Count; $i++) {
            if ($maps[$list.SelectedIndex].sizes[$i].seats -eq $status.room.seats.Count) { $seats.SelectedIndex = $i; break }
        }
        $seed.Value = [decimal]$status.room.config.seed
        $identity.Text = '{0}   ·   第 {1} 席' -f $name.Text, $seat.Value
        $ruleText = if ($status.room.config.allowCoRule) { '允许共管' } else { '独立席位' }
        $summary.Text = '{0}     {1}     种子 {2}     {3}' -f $list.Text, $seats.Text, $seed.Value, $ruleText
        $roster.BeginUpdate()
        try {
            $roster.Items.Clear()
            $lan.seat = [int]$status.yourSeat
            $lan.tipIndex = -1
            $playerTip.RemoveAll()
            $lan.entries = $status.room.seats
            foreach ($entry in $lan.entries) {
                $players = @($entry.coRulerMembers | Where-Object { $_ } | ForEach-Object {
                    $mark = if ($_.clientId -eq $status.room.hostClientId) { '房主' } elseif ($_.ready) { '已就绪' } else { '未就绪' }
                    '{0}（{1}）' -f $_.name, $mark
                })
                if (!$players.Count -or $entry.occupant -ne 'human') { $players = @($entry.name) }
                $null = $roster.Items.Add(($players -join '、'))
                if ($entry.seatIndex -eq $status.yourSeat) {
                    $me = @($entry.coRulerMembers | Where-Object clientId -EQ $status.you)
                    $lan.ready = if ($me.Count) { [bool]$me[0].ready } else { [bool]$entry.ready }
                }
            }
        } finally { $roster.EndUpdate() }
        Update-RoomButtons
        $advance.Text = if ($lan.host) { '开始联机对局' } elseif ($lan.ready) { '取消准备' } else { '准备' }
        $advance.AccessibleName = $advance.Text
        $roomStatus.ForeColor = $silver
        $roomStatus.Text = if ($lan.host) { '复制房间号邀请队友。空席由电脑接管。' } else { '准备后由房主开局。' }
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
        if ($seats.Items.Count -gt 0) { $seats.SelectedIndex = 0 }
    })
    $list.SelectedIndex = 0
    if ($launch.saved -and !$fixture) {
        try {
            $saved = $launch.saved
            $mapIndex = [Array]::IndexOf(@($maps.id), $saved.skeleton)
            if ($mapIndex -ge 0) {
                $list.SelectedIndex = $mapIndex
                $sizeIndex = [Array]::IndexOf(@($maps[$mapIndex].sizes.seats), $saved.seats)
                if ($sizeIndex -ge 0) { $seats.SelectedIndex = $sizeIndex }
            }
            if ($null -ne $saved.seed) { $seed.Value = [long]$saved.seed }
        } catch {
            $roomStatus.Text = "未能恢复上次的设置：$($_.Exception.Message)"
        }
    }
    if ($fixture) {
        $dialog.add_Shown({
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
    $null = $dialog.ShowDialog()
} catch {
    [Console]::Error.WriteLine($_)
    exit 1
} finally {
    if ($timer) { $timer.Dispose() }
    if ($playerTip) { $playerTip.Dispose() }
    if ($dialog) { $dialog.Dispose() }
    if ($headFont) { $headFont.Dispose() }
    if ($groupFont) { $groupFont.Dispose() }
}
