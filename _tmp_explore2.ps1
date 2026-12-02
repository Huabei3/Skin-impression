$ErrorActionPreference = 'Stop'
$dst = 'D:\work\AndroidStudio\f01ip2\app\src\main\res\drawable'
$files = Get-ChildItem -Path $dst
Write-Output ("total entries in drawable: " + $files.Count)
$files | Group-Object Extension | Sort-Object Name | ForEach-Object {
    Write-Output ($_.Name + " -> " + $_.Count)
}
Write-Output '--- sample non-jpg ---'
$files | Where-Object { $_.Extension -ne '.jpg' } | Select-Object -First 20 Name | ForEach-Object { Write-Output $_.Name }
