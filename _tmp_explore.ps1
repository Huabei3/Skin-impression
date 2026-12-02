$ErrorActionPreference = 'Stop'
$src = 'E:\VIVOphase2\rendered_python\gpu\phase2\CardMasked\i\f01i'
$files = Get-ChildItem -Path $src -Filter *.jpg
Write-Output ("total files: " + $files.Count)
$groups = $files | ForEach-Object {
    if ($_.Name -match '^([^_]+)_(\d{2})\[') {
        [PSCustomObject]@{ Scene = $matches[1]; Idx = $matches[2] }
    } else {
        [PSCustomObject]@{ Scene = 'NOMATCH'; Idx = $_.Name }
    }
}
$groups | Group-Object Scene | Sort-Object Name | ForEach-Object {
    Write-Output ($_.Name + " -> " + $_.Count)
}
# check min/max index per scene
Write-Output '--- index range ---'
$groups | Where-Object { $_.Scene -ne 'NOMATCH' } | Group-Object Scene | ForEach-Object {
    $idx = $_.Group | ForEach-Object { [int]$_.Idx } | Sort-Object
    Write-Output ($_.Name + " idx " + $idx[0] + ".." + $idx[-1] + " count " + $idx.Count)
}
