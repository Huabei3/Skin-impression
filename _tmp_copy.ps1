$ErrorActionPreference = 'Stop'

$srcRoot = 'E:\VIVOphase2\rendered_python\gpu\phase2\CardMasked\i'
$dstRoot = 'D:\work\AndroidStudio'

$models = @()
1..10 | ForEach-Object { $models += ('f{0:d2}' -f $_) }
1..10 | ForEach-Object { $models += ('m{0:d2}' -f $_) }

$totalCopied = 0
$staleReport = New-Object System.Collections.Generic.List[string]

foreach ($model in $models) {
    $srcDir = Join-Path $srcRoot ($model + 'i')
    $dstDir = Join-Path $dstRoot ($model + 'ip2\app\src\main\res\drawable')

    if (-not (Test-Path $srcDir)) { Write-Output ("SKIP $model : no source"); continue }
    if (-not (Test-Path $dstDir)) { Write-Output ("SKIP $model : no dest"); continue }

    # copy + rename (overwrite)
    $srcFiles = Get-ChildItem -Path $srcDir -Filter *.jpg -File
    $copied = 0
    $expectedNames = New-Object System.Collections.Generic.HashSet[string]
    foreach ($f in $srcFiles) {
        if ($f.Name -match '^([^_]+)_(\d{2})\[') {
            $scene = $matches[1].ToLowerInvariant()
            $idx = $matches[2]
            $newName = ('{0}i{1}_{2}.jpg' -f $model, $scene, $idx)
            [void]$expectedNames.Add($newName)
            Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $dstDir $newName) -Force
            $copied++
        } else {
            Write-Output ("  WARN no-match: " + $f.Name)
        }
    }
    $totalCopied += $copied

    # check for stale files (jpg not in expected set)
    $existing = Get-ChildItem -Path $dstDir -Filter *.jpg -File
    $stale = @($existing | Where-Object { -not $expectedNames.Contains($_.Name) })
    $line = ('{0} : copied={1}, dest_jpg={2}, stale={3}' -f $model, $copied, $existing.Count, $stale.Count)
    Write-Output $line
    foreach ($s in $stale) {
        $staleReport.Add($dstDir + '\' + $s.Name)
        Write-Output ('   STALE: ' + $s.Name)
    }
}

Write-Output '==== SUMMARY ===='
Write-Output ("total copied: " + $totalCopied)
Write-Output ("total stale files: " + $staleReport.Count)
