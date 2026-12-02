$dir = 'D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\papers'
Get-ChildItem -LiteralPath $dir -Filter *.pdf | ForEach-Object {
    $b = [System.IO.File]::ReadAllBytes($_.FullName)
    $head = [System.Text.Encoding]::ASCII.GetString($b[0..3])
    [PSCustomObject]@{ Name = $_.Name; SizeKB = [math]::Round($_.Length/1KB,1); Header = $head }
} | Format-Table -AutoSize -Wrap
