$ErrorActionPreference = 'Stop'
$d = 'D:\work\AndroidStudio\f02ip2\app\src\main\res\drawable'
$old = Get-ChildItem $d -Filter *.jpg -File | ForEach-Object { $_.Name }
Write-Output ('old jpg count: ' + $old.Count)
$old | ForEach-Object {
    if ($_ -match '^f02i(.+)_(\d{2})\.jpg$') { $matches[1] } else { 'NOMATCH' }
} | Group-Object | Sort-Object Name | ForEach-Object {
    Write-Output ($_.Name + ' -> ' + $_.Count)
}
