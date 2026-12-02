$ErrorActionPreference = 'Stop'
$log = 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_git_work.log'
"=== clone location check ===" | Out-File $log
Get-ChildItem 'd:\work' -Directory | Where-Object { $_.Name -like '*VIVO*' -or $_.Name -like '_tmp*' } | ForEach-Object { Add-Content $log $_.FullName }
$cands = @('d:\work\VIVOSkinExpe\deepskin\VIVOskinExpPhase2', 'd:\work\VIVOskinExpPhase2')
foreach ($c in $cands) {
    if (Test-Path $c) { Add-Content $log ("FOUND: " + $c) }
}
# 如果 clone 出现在工作区，移动或直接使用
if (Test-Path 'd:\work\VIVOSkinExpe\deepskin\VIVOskinExpPhase2') {
    if (Test-Path 'd:\work\_tmp_vivoskin_git') { Remove-Item -Recurse -Force 'd:\work\_tmp_vivoskin_git' }
    Move-Item 'd:\work\VIVOSkinExpe\deepskin\VIVOskinExpPhase2' 'd:\work\_tmp_vivoskin_git'
    Add-Content $log "MOVED to d:\work\_tmp_vivoskin_git"
}
if (Test-Path 'd:\work\_tmp_vivoskin_git') {
    Add-Content $log "=== branch files ==="
    Get-ChildItem 'd:\work\_tmp_vivoskin_git' -Recurse -File | ForEach-Object {
        Add-Content $log ("  " + $_.FullName.Substring('d:\work\_tmp_vivoskin_git'.Length))
    }
}
Get-Content $log
