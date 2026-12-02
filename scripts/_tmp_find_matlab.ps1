$out = @()
$cmd = Get-Command matlab -ErrorAction SilentlyContinue
if ($cmd) { $out += ("PATH matlab: " + $cmd.Source) } else { $out += "PATH matlab: NOT FOUND" }
foreach ($base in @('C:\Program Files\MATLAB','C:\Program Files\Polyspace','D:\MATLAB','D:\Program Files\MATLAB','D:\work\MATLAB')) {
    if (Test-Path $base) {
        Get-ChildItem $base -Directory -ErrorAction SilentlyContinue | ForEach-Object { $out += ("DIR: " + $_.FullName) }
    }
}
# 检查远程分支的 compare_phase12.m 与本地差异
$out | Out-File 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_find_matlab.txt' -Encoding utf8
Get-Content 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_find_matlab.txt'
