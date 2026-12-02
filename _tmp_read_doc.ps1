[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
try {
    $w = New-Object -ComObject Word.Application
    $w.Visible = $false
    $d = $w.Documents.Open('D:\work\VIVOSkin_phase2\documents\RepairingApplicationForm.doc', $false, $true)
    Write-Output '===== CONTENT TEXT ====='
    Write-Output $d.Content.Text
    Write-Output '===== TABLES ====='
    $i = 1
    foreach ($t in $d.Tables) {
        Write-Output ("--- Table " + $i + " ---")
        Write-Output $t.Range.Text
        $i++
    }
    Write-Output '===== FORM FIELDS ====='
    foreach ($f in $d.FormFields) {
        Write-Output ($f.Type.ToString() + ' | ' + $f.Name + ' | result=' + $f.Result)
    }
    $d.Close($false)
    $w.Quit()
} catch {
    Write-Output ('ERROR: ' + $_.Exception.Message)
}
