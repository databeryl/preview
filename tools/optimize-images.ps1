# Source photos (images/, gitignored) -> compressed JPEGs in assets/ (published via docs/assets).
# Windows PowerShell 5.1, System.Drawing only. Run from the project root:
#   powershell -ExecutionPolicy Bypass -File tools\optimize-images.ps1
param([string]$Src = "images", [string]$Out = "assets", [int]$Quality = 72)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq "image/jpeg" }

function Save-Jpeg([System.Drawing.Bitmap]$bmp, [string]$path, [int]$q) {
    $ps = New-Object System.Drawing.Imaging.EncoderParameters 1
    $ps.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter([System.Drawing.Imaging.Encoder]::Quality, [long]$q)
    $bmp.Save($path, $codec, $ps)
}

function Resize-Width([System.Drawing.Bitmap]$img, [int]$w) {
    if ($w -gt $img.Width) { $w = $img.Width }          # never upscale
    $h = [int][Math]::Round($img.Height * $w / $img.Width)
    $b = New-Object System.Drawing.Bitmap $w, $h
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.InterpolationMode = "HighQualityBicubic"; $g.SmoothingMode = "HighQuality"
    $g.PixelOffsetMode = "HighQuality"; $g.CompositingQuality = "HighQuality"
    $attr = New-Object System.Drawing.Imaging.ImageAttributes
    $attr.SetWrapMode([System.Drawing.Drawing2D.WrapMode]::TileFlipXY)   # no grey edge halo
    $g.DrawImage($img, (New-Object System.Drawing.Rectangle 0, 0, $w, $h), 0, 0, $img.Width, $img.Height, "Pixel", $attr)
    $g.Dispose()
    return $b
}

# Hide the printed real-university name on the white tee in student.png.
# Per row inside the box: find the jacket lapels (teal/dark) left and right of centre and
# repaint the span between them with the tee colour. Rows that are the orange top are skipped.
function Remove-ShirtPrint([System.Drawing.Bitmap]$bmp, [int]$x0, [int]$y0, [int]$x1, [int]$y1) {
    $cx = [int](($x0 + $x1) / 2)
    $rs = 0; $gs = 0; $bs = 0; $n = 0
    for ($y = $y0; $y -le $y1; $y += 2) { for ($x = $x0; $x -le $x1; $x += 2) {
        $c = $bmp.GetPixel($x, $y); if (($c.R + $c.G + $c.B) -gt 690) { $rs += $c.R; $gs += $c.G; $bs += $c.B; $n++ } } }
    $tee = if ($n) { [System.Drawing.Color]::FromArgb([int]($rs / $n), [int]($gs / $n), [int]($bs / $n)) } else { [System.Drawing.Color]::FromArgb(240, 237, 232) }
    $rows = 0
    for ($y = $y0; $y -le $y1; $y++) {
        $orange = 0
        foreach ($dx in -30, -15, 0, 15, 30) { $c = $bmp.GetPixel($cx + $dx, $y)
            if ($c.R -gt 150 -and ($c.R - $c.G) -gt 55 -and $c.B -lt 110 -and $c.G -gt 60) { $orange++ } }
        if ($orange -ge 3) { continue }
        $l = $cx; while ($l -gt $x0) { $c = $bmp.GetPixel($l, $y); if ((($c.G - $c.R) -gt 8 -and ($c.B - $c.R) -gt 8)) { break }; $l-- }
        $r = $cx; while ($r -lt $x1) { $c = $bmp.GetPixel($r, $y); if ((($c.G - $c.R) -gt 8 -and ($c.B - $c.R) -gt 8)) { break }; $r++ }
        for ($x = $l + 2; $x -le $r - 2; $x++) { $bmp.SetPixel($x, $y, $tee) }
        $rows++
    }
    return $rows
}

$jobs = @(
    @{ f = "library.png";  name = "ph-library";  widths = @(800, 1376) },
    @{ f = "group.png";    name = "ph-group";    widths = @(800) },
    @{ f = "study3d.png";  name = "ph-study";    widths = @(720) },
    @{ f = "student.png";  name = "ph-student";  widths = @(640); scrub = @(455, 442, 612, 622) },
    @{ f = "notebook.png"; name = "ph-notebook"; widths = @(1000) },
    @{ f = "food-hero.png";    name = "ph-food-hero";    widths = @(800, 1376) },
    @{ f = "food-feature.png"; name = "ph-food-feature"; widths = @(640) },
    @{ f = "food-family.png";  name = "ph-food-family";  widths = @(800) },
    @{ f = "food-kitchen.png"; name = "ph-food-kitchen"; widths = @(800) },
    @{ f = "food-spread.png";  name = "ph-food-spread";  widths = @(720) },
    @{ f = "food-texture.png"; name = "ph-food-texture"; widths = @(1000) }
)
foreach ($j in $jobs) {
    $srcPath = Join-Path (Resolve-Path $Src) $j.f
    $orig = [System.Drawing.Bitmap]::FromFile($srcPath)
    $img = New-Object System.Drawing.Bitmap $orig      # editable 32bpp copy
    $orig.Dispose()
    if ($j.scrub) { $s = $j.scrub; $n = Remove-ShirtPrint $img $s[0] $s[1] $s[2] $s[3]; "  $($j.f): repainted $n tee rows" }
    foreach ($w in $j.widths) {
        $r = Resize-Width $img $w
        $dest = Join-Path (Resolve-Path $Out) ("{0}-{1}.jpg" -f $j.name, $w)
        Save-Jpeg $r $dest $Quality
        "{0,-26} {1}x{2}  {3} KB" -f (Split-Path $dest -Leaf), $r.Width, $r.Height, [int]((Get-Item $dest).Length / 1KB)
        $r.Dispose()
    }
    $img.Dispose()
}
