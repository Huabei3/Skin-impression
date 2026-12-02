$ErrorActionPreference = 'Stop'
$root = 'D:\work\VIVOSkinExpe\PeggySkinBackup\A_code\C_VIVO_skin_project\I_render_stimuli'
$out = @()
Get-ChildItem $root -File -Recurse | Where-Object { $_.Extension -in '.m','.py','.sh','.txt','.md','.asv','.csv','.xlsx' } | Sort-Object Length -Descending | ForEach-Object {
    $out += ('{0,10:N0}  {1}' -f $_.Length, $_.FullName.Substring($root.Length))
}
$out | Out-File 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_list_scripts.txt' -Encoding utf8
Get-Content 'd:\work\VIVOSkinExpe\deepskin\scripts\_tmp_list_scripts.txt'
