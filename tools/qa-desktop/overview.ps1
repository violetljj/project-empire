param([Parameter(Mandatory=$true)][string]$ReportPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$quality = [IO.File]::ReadAllText($ReportPath) | ConvertFrom-Json
$folder = Split-Path -Parent $ReportPath
$tileW = 660
$tileH = 371
$gap = 24
$margin = 32
$rowH = $tileH + 72
# Avoid the wrong Bitmap overload when Measure-Object returns a floating point value.
[int]$columns = ($quality.sessions | ForEach-Object { $_.checks.Count } | Measure-Object -Maximum).Maximum
$width = 2*$margin + $columns*$tileW + ($columns-1)*$gap
$height = 126 + $quality.sessions.Count*$rowH + $margin
$sheet = [Drawing.Bitmap]::new($width, $height)
$gfx = [Drawing.Graphics]::FromImage($sheet)
$fonts = @()
$brushes = @()
function Ink([string]$hex) {
    $brush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($hex))
    $script:brushes += $brush
    return $brush
}
function Face([float]$points, [Drawing.FontStyle]$style) {
    $font = [Drawing.Font]::new('Segoe UI', $points, $style, [Drawing.GraphicsUnit]::Pixel)
    $script:fonts += $font
    return $font
}
try {
    $gfx.Clear([Drawing.ColorTranslator]::FromHtml('#15191D'))
    $gfx.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $gfx.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBilinear
    $ivory = Ink '#F1ECE1'
    $muted = Ink '#AAB4B8'
    $rule = Ink '#3D4649'
    $empty = Ink '#252C30'
    $success = Ink '#80CAA9'
    $fail = Ink '#F39C86'
    $title = Face 36 Bold
    $heading = Face 21 Bold
    $regular = Face 17 Regular
    $small = Face 15 Regular
    $caption = if ($quality.scope -eq 'focused') { 'Desktop picture checks  /  Focused' } else { 'Desktop picture checks' }
    $gfx.DrawString($caption, $title, $ivory, 30, 14)
    $info = '{0} / {1} passed     |     Tick {2}     |     Min {3} FPS     |     Frame difference < {4}' -f $quality.summary.passed, $quality.summary.total, $quality.freezeAt, $quality.limits.minimumFps, $quality.limits.maximumDifferenceExclusive
    $gfx.DrawString($info, $regular, $muted, 32, 68)
    $gfx.FillRectangle($rule, $margin, 103, $width - 2*$margin, 1)
    $index = 0
    foreach ($session in $quality.sessions) {
        $y = 119 + $index*$rowH
        $col = 0
        foreach ($row in $session.checks) {
            $x = $margin + $col*($tileW + $gap)
            $label = '{0}   /   {1} x {2}' -f $session.scene, $row.size[0], $row.size[1]
            $gfx.DrawString($label, $heading, $ivory, $x, $y)
            if ($row.passed) { $status = 'PASS'; $tint = $success } else { $status = 'FAIL'; $tint = $fail }
            $gfx.DrawString($status, $heading, $tint, $x+$tileW-59, $y)
            $viewY = $y + 33
            $gfx.FillRectangle($empty, $x, $viewY, $tileW, $tileH)
            if ($row.screenshot) {
                $img = [Drawing.Image]::FromFile((Join-Path $folder $row.screenshot))
                try { $gfx.DrawImage($img, [Drawing.Rectangle]::new($x, $viewY, $tileW, $tileH)) }
                finally { $img.Dispose() }
            } else {
                $gfx.DrawString('Capture unavailable', $regular, $muted, $x+20, $viewY+22)
            }
            if ($null -ne $row.performance -and $null -ne $row.maxDifference) {
                $peak = [Math]::Max($row.maxDifference.left,[Math]::Max($row.maxDifference.mid,$row.maxDifference.right))
                $detail = '{0:F1} FPS     |     Max difference {1:F3}     |     {2} HUD regions' -f $row.performance.fps,$peak,$row.hitRegions.Count
                if ($row.evidence) { $detail += ('     |     Peak {0} #{1}-{2}' -f $row.evidence.band,$row.evidence.pair[0],$row.evidence.pair[1]) }
                if ($row.errors.Count) { $detail += ('     |     {0} errors' -f $row.errors.Count) }
            } else { $detail = (@($row.failures) -join ', ') }
            $rect = [Drawing.RectangleF]::new($x, $viewY+$tileH+5, $tileW, 25)
            $gfx.DrawString($detail, $small, $muted, $rect)
            $col++
        }
        $index++
    }
    $sheet.Save((Join-Path $folder 'overview.png'), [Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($f in $fonts) { $f.Dispose() }
    foreach ($b in $brushes) { $b.Dispose() }
    $gfx.Dispose()
    $sheet.Dispose()
}
