param([string]$Only = '')
$ErrorActionPreference = 'Stop'
$logFile = 'd:\work\VIVOSkinExpe\deepskin\scripts\_gen_android_apps.log'
Set-Content -Path $logFile -Value ('=== gen start {0} ===' -f (Get-Date))

function Log($msg) {
  $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $msg
  Write-Output $line
  Add-Content -Path $logFile -Value $line
}

function EditFile($path, $old, $new, [bool]$regexMode = $false) {
  $content = [System.IO.File]::ReadAllText($path)
  $newContent = if ($regexMode) { [regex]::Replace($content, $old, $new) } else { $content.Replace($old, $new) }
  if ($newContent -ne $content) {
    [System.IO.File]::WriteAllText($path, $newContent, (New-Object System.Text.UTF8Encoding($false)))
  } else {
    Log "WARN no-change: $(Split-Path $path -Leaf) pat=$old"
  }
}

$template = 'D:\work\AndroidStudio\f01i'
$destBase = 'D:\work\AndroidStudio'
$srcBase = 'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python\rendered_python\phase2'

$scenesI = @('h3k','h4k','h5k','h6k','h7k','h8k','hd65','l3k','l4k','l5k','l6k','l7k','l8k','ld65','m3k','m4k','m5k','m6k','m7k','m8k','md65')
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

$models = @()
foreach ($g in @('f','m')) {
  foreach ($n in 1..10) {
    $nn = '{0}{1:00}' -f $g, $n
    $models += $nn + 'i'
    $models += $nn + 'r'
  }
}
Log ("total models: {0}" -f $models.Count)

foreach ($m in $models) {
  if ($Only -ne '' -and $m -ne $Only) { continue }
  $isR = $m.EndsWith('r')
  $dest = Join-Path $destBase $m
  if (Test-Path -LiteralPath $dest) { Log "SKIP (exists): $m"; continue }
  Log "=== PROCESS $m (r=$isR) ==="

  # ---------- 1. copy template tree ----------
  robocopy $template $dest /E /XD '.gradle' 'build' '.idea' /XF 'f01i.zip' '*.jpg' /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { Log "ROBOCOPY FAILED $m rc=$LASTEXITCODE"; continue }

  # ---------- 2. copy images with rename ----------
  $drawable = Join-Path $dest "app\src\main\res\drawable"
  $srcDir = Join-Path $srcBase $(if ($isR) { "rs\$m" } else { "i\$m" })
  if (-not (Test-Path -LiteralPath $srcDir)) { Log "SRC DIR MISSING: $srcDir"; continue }
  $imgCount = 0
  $anomaly = @()
  foreach ($f in Get-ChildItem -LiteralPath $srcDir -Filter *.jpg -File) {
    if ($f.Name -match '^(.+?)_(\d+)\[.*\]\.jpg$') {
      $target = '{0}{1}_{2}.jpg' -f $m, $matches[1].ToLowerInvariant(), $matches[2]
      Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $drawable $target)
      $imgCount++
    } else { $anomaly += $f.Name }
  }
  if ($anomaly.Count -gt 0) { Log "ANOMALY files in $m : $($anomaly -join '; ')" }
  Log "images copied: $imgCount -> $drawable"

  # ---------- 3. text edits ----------
  $pSettings = Join-Path $dest 'settings.gradle.kts'
  $pBuild = Join-Path $dest 'app\build.gradle.kts'
  $pStrings = Join-Path $dest 'app\src\main\res\values\strings.xml'
  $pColors = Join-Path $dest 'app\src\main\res\values\colors.xml'
  $pLayout = Join-Path $dest 'app\src\main\res\layout\activity_main.xml'
  $pMain = Join-Path $dest 'app\src\main\java\com\example\f01i\MainActivity.java'
  $pUnit = Join-Path $dest 'app\src\test\java\com\example\f01i\ExampleUnitTest.java'
  $pInst = Join-Path $dest 'app\src\androidTest\java\com\example\f01i\ExampleInstrumentedTest.java'

  EditFile $pSettings 'rootProject.name = "f01i"' "rootProject.name = `"$m`""
  EditFile $pBuild '"com.example.f01i"' "`"com.example.$m`""
  EditFile $pStrings '>f01i<' ">$m<"
  EditFile $pLayout '@color/f01im3k' $(if ($isR) { "@color/${m}rs07" } else { "@color/${m}m3k" })

  # colors.xml full rewrite
  $groups = if ($isR) { 1..14 | ForEach-Object { $m + 'rs' + $_.ToString('00') } } else { $scenesI | ForEach-Object { $m + $_ } }
  $col = "<?xml version=""1.0"" encoding=""utf-8""?>`r`n<resources>`r`n    <color name=""black"">#FF000000</color>`r`n    <color name=""white"">#FFFFFFFF</color>`r`n`r`n"
  foreach ($g in $groups) {
    $scene = $g.Substring($m.Length)
    $val = if ($isR) { '#414141' } elseif ($scene.StartsWith('l')) { '#212121' } elseif ($scene.StartsWith('m')) { '#414141' } else { '#555555' }
    $col += "    <color name=""$g"">$val</color>`r`n"
  }
  $col += '</resources>' + "`r`n"
  [System.IO.File]::WriteAllText($pColors, $col, $utf8NoBom)

  # MainActivity.java: package, TOTAL_GROUPS, GROUP_NAMES
  EditFile $pMain 'package com.example.f01i;' "package com.example.$m;"
  if ($isR) { EditFile $pMain 'private static final int TOTAL_GROUPS = 21;' 'private static final int TOTAL_GROUPS = 14;' }
  $nb = ''
  $line = '            '
  for ($i = 0; $i -lt $groups.Count; $i++) {
    $item = '"' + $groups[$i] + '", '
    if ($i -eq $groups.Count - 1) { $item = '"' + $groups[$i] + '"' }
    $line += $item
    if ((($i + 1) % 4) -eq 0 -or $i -eq $groups.Count - 1) { $nb += $line + "`r`n"; $line = '            ' }
  }
  $newBlock = "`r`n    private static final String[] GROUP_NAMES = {`r`n$nb    };"
  EditFile $pMain '\s*private static final String\[\] GROUP_NAMES = \{[\s\S]*?\};' $newBlock $true

  # test files
  EditFile $pUnit 'package com.example.f01i;' "package com.example.$m;"
  EditFile $pInst 'package com.example.f01i;' "package com.example.$m;"
  EditFile $pInst '"com.example.f01i"' "`"com.example.$m`""

  # move java package dirs
  $jMain = Join-Path $dest 'app\src\main\java\com\example'
  $jTest = Join-Path $dest 'app\src\test\java\com\example'
  $jInst = Join-Path $dest 'app\src\androidTest\java\com\example'
  foreach ($j in @($jMain, $jTest, $jInst)) {
    $oldDir = Join-Path $j 'f01i'
    if (Test-Path -LiteralPath $oldDir) { Rename-Item -LiteralPath $oldDir -NewName $m }
  }

  Log "DONE $m (groups=$($groups.Count))"
}

Log '=== gen finished ==='
