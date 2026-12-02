$ErrorActionPreference = 'Stop'
$local = 'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli'
$remote = 'd:\work\_tmp_vivoskin_git'
$out = @()
# 1) 脚本类文件（.m/.py/.sh/.asv/.txt/.md/.csv）逐文件对比
$exts = '.m','.py','.sh','.asv','.txt','.md','.csv'
Get-ChildItem $local -File -Recurse | Where-Object { $_.Extension.ToLower() -in $exts } | ForEach-Object {
    $rel = $_.FullName.Substring($local.Length)
    $r = Join-Path $remote $rel
    if (Test-Path $r) {
        $h1 = (Get-FileHash -Algorithm MD5 $_.FullName).Hash
        $h2 = (Get-FileHash -Algorithm MD5 $r).Hash
        if ($h1 -ne $h2) { $out += "MODIFIED $rel" } else { $out += "same     $rel" }
    } else {
        $out += "NEW      $rel"
    }
}
# 2) 远程有但本地没有的脚本
Get-ChildItem $remote -File -Recurse | Where-Object { $_.Extension.ToLower() -in $exts } | ForEach-Object {
    $rel = $_.FullName.Substring($remote.Length)
    if (-not (Test-Path (Join-Path $local $rel))) { $out += "REMOTE-ONLY $rel" }
}
$out | Out-File 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_diff_scripts.txt' -Encoding utf8
Get-Content 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_diff_scripts.txt'
