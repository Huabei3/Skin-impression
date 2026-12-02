$ErrorActionPreference = 'Continue'
$base = 'D:\work\AndroidStudio'
$srcBase = 'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli_python\rendered_python\phase2'
$models = @()
foreach ($g in @('f','m')) { foreach ($n in 1..10) { $nn = '{0}{1:00}' -f $g,$n; $models += $nn+'i'; $models += $nn+'r' } }

$fail = 0
foreach ($m in $models) {
  $isR = $m.EndsWith('r')
  $dir = Join-Path $base $m
  $drawable = Join-Path $dir 'app\src\main\res\drawable'
  $main = Join-Path $dir "app\src\main\java\com\example\$m\MainActivity.java"
  $exp = if ($isR) { 462 } else { 693 }
  $issues = @()

  if (-not (Test-Path -LiteralPath $dir)) { $issues += "DIR MISSING" }
  else {
    $cnt = (Get-ChildItem -LiteralPath $drawable -Filter *.jpg -File | Measure-Object).Count
    if ($cnt -ne $exp) { $issues += "drawable count=$cnt (exp $exp)" }

    if (Test-Path -LiteralPath $main) {
      $c = [System.IO.File]::ReadAllText($main)
      if (-not $c.Contains("package com.example.$m;")) { $issues += "package wrong" }
      $expGroups = if ($isR) { 14 } else { 21 }
      if ($c -notmatch "TOTAL_GROUPS = $expGroups;") { $issues += "TOTAL_GROUPS wrong" }
      # check GROUP_NAMES entries all present
      if ($isR) { foreach ($s in 1..14) { $gn = '{0}rs{1:00}' -f $m,$s; if (-not $c.Contains('"'+$gn+'"')) { $issues += "missing group $gn" } } }
      else {
        $sc = @('h3k','h4k','h5k','h6k','h7k','h8k','hd65','l3k','l4k','l5k','l6k','l7k','l8k','ld65','m3k','m4k','m5k','m6k','m7k','m8k','md65')
        foreach ($s in $sc) { $gn = $m + $s; if (-not $c.Contains('"'+$gn+'"')) { $issues += "missing group $gn" } }
      }
      # merged-line bug check
      if ($c -match '打分的时间\s+private static final String\[\] GROUP_NAMES') { $issues += "MERGED LINE BUG" }
    } else { $issues += "MainActivity missing" }

    # leftover template refs
    foreach ($f in Get-ChildItem -LiteralPath $dir -Recurse -File | Where-Object { $_.Extension -in @('.kts','.java','.xml') }) {
      $t = [System.IO.File]::ReadAllText($f.FullName)
      if ($t.Contains('com.example.f01i') -or ($t -match 'rootProject\.name = "f01i"')) { $issues += "LEFTOVER f01i ref in $($f.FullName.Substring($base.Length))" }
    }

    # every group has frames 01..33
    $prefixes = Get-ChildItem -LiteralPath $drawable -Filter *.jpg -File | ForEach-Object {
      if ($_.Name -match '^(.+?)_\d+\.jpg$') { $matches[1] }
    }
    $missingFrame = @()
    foreach ($p in ($prefixes | Sort-Object -Unique)) {
      $frames = Get-ChildItem -LiteralPath $drawable -Filter "$p`_*.jpg" -File | ForEach-Object { if ($_.Name -match '(\d+)\.jpg$') { [int]$matches[1] } }
      if ($frames.Count -ne 33) { $missingFrame += "$p frames=$($frames.Count)" }
      elseif (($frames | Sort-Object)[0] -ne 1 -or ($frames | Sort-Object)[-1] -ne 33) { $missingFrame += "$p range wrong" }
    }
    if ($missingFrame.Count -gt 0) { $issues += "frame issue: $($missingFrame -join '; ')" }
  }

  if ($issues.Count -gt 0) {
    $fail++
    Write-Output "FAIL $m : $($issues -join ' | ')"
  } else {
    Write-Output "OK   $m"
  }
}
Write-Output ""
Write-Output "FAILED PROJECTS: $fail / $($models.Count)"
