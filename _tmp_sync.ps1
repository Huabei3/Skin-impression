$ErrorActionPreference = 'Stop'

$srcRoot = 'E:\VIVOphase2\rendered_python\gpu\phase2\CardMasked\i'
$dstRoot = 'D:\work\AndroidStudio'

$models = @()
1..10 | ForEach-Object { $models += ('f{0:d2}' -f $_) }
1..10 | ForEach-Object { $models += ('m{0:d2}' -f $_) }

$totalDeleted = 0
$totalCopied = 0
$log = New-Object System.Collections.Generic.List[string]

foreach ($model in $models) {
    $srcDir = Join-Path $srcRoot ($model + 'i')
    $dstDir = Join-Path $dstRoot ($model + 'ip2\app\src\main\res\drawable')

    if (-not (Test-Path $srcDir)) {
        $log.Add("SKIP  $model : source not found -> $srcDir")
        Write-Output ("SKIP  $model : source not found")
        continue
    }
    if (-not (Test-Path $dstDir)) {
        $log.Add("SKIP  $model : dest not found -> $dstDir")
        Write-Output ("SKIP  $model : dest not found")
        continue
    }

    # ① delete existing jpg images
    $existingJpg = Get-ChildItem -Path $dstDir -Filter *.jpg -File
    $deleted = 0
    foreach ($f in $existingJpg) {
        Remove-Item -LiteralPath $f.FullName -Force
        $deleted++
    }
    $totalDeleted += $deleted

    # ② copy + rename
    $srcFiles = Get-ChildItem -Path $srcDir -Filter *.jpg -File
    $copied = 0
    $skippedMatch = 0
    foreach ($f in $srcFiles) {
        if ($f.Name -match '^([^_]+)_(\d{2})\[') {
            $scene = $matches[1].ToLowerInvariant()
            $idx = $matches[2]
            $newName = ('{0}i{1}_{2}.jpg' -f $model, $scene, $idx)
            $destPath = Join-Path $dstDir $newName
            Copy-Item -LiteralPath $f.FullName -Destination $destPath -Force
            $copied++
        } else {
            $skippedMatch++
            Write-Output ("  WARN no-match: " + $f.Name)
        }
    }
    $totalCopied += $copied

    $line = ('{0} : deleted={1}, copied={2}, source={3}, noMatch={4}' -f $model, $deleted, $copied, $srcFiles.Count, $skippedMatch)
    $log.Add($line)
    Write-Output $line
}

Write-Output '==== SUMMARY ===='
Write-Output ("models processed: " + $models.Count)
Write-Output ("total deleted: " + $totalDeleted)
Write-Output ("total copied: " + $totalCopied)
