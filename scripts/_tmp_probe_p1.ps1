$ErrorActionPreference = 'Stop'
$p1 = 'D:\work\VIVOSkinExpe\toMax\rendered_2max'
$out = @()
# 1) 40 个 model 目录与文件数
$dirs = Get-ChildItem $p1 -Directory | Where-Object { $_.Name -match '^[fm]\d{2}[ir]$' } | Sort-Object Name
$out += ("P1 dirs: " + $dirs.Count)
foreach ($d in $dirs) {
    $n = (Get-ChildItem $d.FullName -File -Filter *.jpg).Count
    $out += ("  {0}  {1} files" -f $d.Name, $n)
}
# 2) f01i 前 5 个文件名（小写 scene?）
$out += "--- f01i sample names ---"
Get-ChildItem (Join-Path $p1 'f01i') -File | Select-Object -First 5 | ForEach-Object { $out += "  " + $_.Name }
# 3) drawable f01i 前 5 个文件名
$out += "--- drawable f01i sample names ---"
Get-ChildItem 'D:\work\AndroidStudio\f01i\app\src\main\res\drawable' -File | Select-Object -First 5 | ForEach-Object { $out += "  " + $_.Name }
# 4) 交叉验证：对 f01i、m10r，p1 与 drawable 文件名集合是否完全一致
foreach ($m in @('f01i','m10r')) {
    $a = (Get-ChildItem (Join-Path $p1 $m) -File | ForEach-Object Name | Sort-Object)
    $b = (Get-ChildItem "D:\work\AndroidStudio\$m\app\src\main\res\drawable" -File | ForEach-Object Name | Sort-Object)
    $onlyP1 = @($a | Where-Object { $_ -notin $b })
    $onlyDraw = @($b | Where-Object { $_ -notin $a })
    $out += ("--- cross-check {0}: p1={1} drawable={2} onlyP1={3} onlyDraw={4}" -f $m, $a.Count, $b.Count, $onlyP1.Count, $onlyDraw.Count)
    if ($onlyP1.Count -gt 0) { $out += ("   onlyP1 sample: " + (($onlyP1 | Select-Object -First 3) -join ', ')) }
    if ($onlyDraw.Count -gt 0) { $out += ("   onlyDraw sample: " + (($onlyDraw | Select-Object -First 3) -join ', ')) }
}
# 5) 每个 model 的 scene 前缀（去掉 _NN.jpg），确认 i=21 r=14
$out += "--- scene prefixes per model ---"
foreach ($d in $dirs) {
    $prefixes = Get-ChildItem $d.FullName -File | ForEach-Object { ($_.Name -replace '_\d+\.jpg$','') } | Sort-Object -Unique
    $out += ("  {0}: {1} scenes: {2}" -f $d.Name, $prefixes.Count, ($prefixes -join ','))
}
$out | Out-File 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_probe_p1.txt' -Encoding utf8
Get-Content 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_probe_p1.txt'
