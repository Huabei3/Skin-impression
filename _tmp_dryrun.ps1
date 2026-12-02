$ErrorActionPreference = 'Stop'
$srcDir = 'E:\VIVOphase2\rendered_python\gpu\phase2\CardMasked\i\f01i'
$model = 'f01'
$names = New-Object System.Collections.Generic.List[string]
$srcFiles = Get-ChildItem -Path $srcDir -Filter *.jpg -File
foreach ($f in $srcFiles) {
    if ($f.Name -match '^([^_]+)_(\d{2})\[') {
        $scene = $matches[1].ToLowerInvariant()
        $idx = $matches[2]
        $newName = ('{0}i{1}_{2}.jpg' -f $model, $scene, $idx)
        $names.Add($newName)
    }
}
Write-Output ("source count: " + $srcFiles.Count)
Write-Output ("mapped count: " + $names.Count)
Write-Output ("unique count: " + ($names | Sort-Object -Unique).Count)
Write-Output '--- sample mapping ---'
$names | Select-Object -First 5 | ForEach-Object { Write-Output $_ }
$names | Select-Object -Last 5 | ForEach-Object { Write-Output $_ }
# collisions
$dup = $names | Group-Object | Where-Object { $_.Count -gt 1 }
Write-Output ("duplicates: " + $dup.Count)
