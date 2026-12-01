$ErrorActionPreference = 'Stop'
$utf8 = [Text.UTF8Encoding]::new($false)
[Console]::InputEncoding = $utf8
[Console]::OutputEncoding = $utf8

try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $maps = @([Console]::In.ReadToEnd() | ConvertFrom-Json | ForEach-Object { $_ })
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
    if ($dialog.ShowDialog() -eq 'OK') {
        $chosen = $maps[$list.SelectedIndex]
        $result = @{
            skeleton = $chosen.id
            seats = $chosen.sizes[$seats.SelectedIndex].seats
            seed = [long]$seed.Value
            competitive = $competitive.Checked
        }
        [Console]::Out.WriteLine(($result | ConvertTo-Json -Compress))
    } else {
        [Console]::Out.WriteLine('null')
    }
} catch {
    [Console]::Error.WriteLine($_)
    exit 1
} finally {
    if ($dialog) { $dialog.Dispose() }
}
