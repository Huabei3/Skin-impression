$ErrorActionPreference = 'Continue'
$outDir = 'D:\work\secondYearMaster\apply\cold email\emailed\Jonathan Chan UVB\RP\papers'
$UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'

function Sanitize($s) {
    $s = $s -replace '[\\/:*?"<>|]', ' '
    $s = $s -replace '\s+', ' '
    return $s.Trim()
}

function IsPdf($path) {
    if (-not (Test-Path $path)) { return $false }
    $fs = [System.IO.File]::OpenRead($path)
    $buf = New-Object byte[] 5
    $n = $fs.Read($buf, 0, 5)
    $fs.Close()
    if ($n -lt 5) { return $false }
    $magic = [System.Text.Encoding]::ASCII.GetString($buf)
    return $magic -eq '%PDF-'
}

$papers = @(
  @{ t='Challenges of pulse oximetry in Ethiopian healthcare';
     u=@('https://link.springer.com/content/pdf/10.1186/s12982-026-01954-7.pdf',
         'https://doi.org/10.1186/s12982-026-01954-7') },
  @{ t='Systematic review of frugal digital health innovations in low-resource settings';
     u=@('https://link.springer.com/content/pdf/10.1007/s43621-026-04429-6.pdf',
         'https://doi.org/10.1007/s43621-026-04429-6') },
  @{ t='PPG EduKit An Adjustable Photoplethysmography Evaluation System for Educational Activities';
     u=@('https://www.mdpi.com/1424-8220/22/4/1389/pdf') },
  @{ t='Novel Multi-Parametric Sensor System for Comprehensive Multi-Wavelength Photoplethysmography Characterization';
     u=@('https://www.mdpi.com/1424-8220/23/14/6628/pdf') },
  @{ t='The Impact of Contact Force on Signal Quality Indices in Photoplethysmography Measurements';
     u=@('https://www.mdpi.com/2076-3417/14/13/5704/pdf') },
  @{ t='Evaluating Vascular Depth-Dependent Changes in Multi-Wavelength PPG Signals Due to Contact Force';
     u=@('https://www.mdpi.com/1424-8220/24/9/2692/pdf') },
  @{ t='Exploring Near- and Far-Field Effects in PPG Signals Across Different Source-Detector Distances';
     u=@('https://www.mdpi.com/1424-8220/25/1/99/pdf') },
  @{ t='Evaluation of the impact of LED viewing angle and optical window choice on PPG signal quality';
     u=@('https://doi.org/10.1117/12.3001707') },
  @{ t='Effect of the Transimpedance Amplifier Topology on the PPG Signal';
     u=@('https://doi.org/10.1109/IECON49645.2022.9968674') },
  @{ t='Anomaly Detection in Multi-Wavelength PPG Using Lightweight Machine Learning Algorithms';
     u=@('https://www.mdpi.com/1424-8220/23/15/6947/pdf') },
  @{ t='A Taxonomy of Low-Power Techniques in Wearable Medical Devices';
     u=@('https://www.mdpi.com/2079-9292/13/15/3097/pdf') },
  @{ t='Harnessing FPGA Technology for Energy-Efficient Wearable Medical Devices';
     u=@('https://www.mdpi.com/2079-9292/13/20/4094/pdf') },
  @{ t='Power Saving Techniques for Wearable Devices in Medical Applications';
     u=@('https://doi.org/10.1109/IECON49645.2022.9968977') },
  @{ t='Lightweight AI for Sensor Fault Monitoring';
     u=@('https://www.mdpi.com/2079-9292/14/22/4532/pdf') },
  @{ t='Evaluating a Wearable-Based Pain Monitoring System in Palliative Cancer Care';
     u=@('https://formative.jmir.org/2026/1/e78098/PDF',
         'https://formative.jmir.org/2026/1/e78098/pdf',
         'https://doi.org/10.2196/78098') },
  @{ t='OMES An Open-Source Multi-Sensor Modular Electronic Stethoscope';
     u=@('https://www.mdpi.com/2076-3417/15/21/11569/pdf') },
  @{ t='Mitigating melanin-induced bias in pulse oximetry Optical algorithmic engineering hardware and modeling tools';
     u=@('https://www.sciencedirect.com/science/article/pii/S2214180425001228/pdfft?isDTMRedir=true&download=true',
         'https://doi.org/10.1016/j.sbsr.2025.100876') },
  @{ t='The Impact of Different Skin Colors on the Accuracy of Pulse Oximetry';
     u=@('https://doi.org/10.1007/978-3-031-93412-4_22') },
  @{ t='Racial Bias in Pulse Oximetry Measurement';
     u=@('https://doi.org/10.1056/NEJMc2029240') },
  @{ t='Compressed Sensing';
     u=@('https://doi.org/10.1109/TIT.2006.871582') },
  @{ t='An Introduction to Compressive Sampling';
     u=@('https://doi.org/10.1109/MSP.2007.914731') },
  @{ t='Machine learning and computation-enabled intelligent sensor design';
     u=@('https://doi.org/10.1038/s42256-021-00311-6') },
  @{ t='A Review of Deep Learning Methods for Photoplethysmography Analysis';
     u=@('https://arxiv.org/pdf/2401.12783') },
  @{ t='Multi-wavelength SPAD photoplethysmography for cardio-respiratory monitoring';
     u=@('https://www.frontiersin.org/articles/10.3389/fphy.2023.952103/pdf') },
  @{ t='Examining the challenges of blood pressure estimation via PPG';
     u=@('https://www.nature.com/articles/s41598-024-68862-1.pdf') },
  @{ t='A multiwavelength photoplethysmography dataset with blood pressure labels';
     u=@('https://doi.org/10.1016/j.dib.2025.111487') }
)

$results = @()
foreach ($p in $papers) {
    $fname = (Sanitize $p.t) + '.pdf'
    $outPath = Join-Path $outDir $fname
    if ((IsPdf $outPath)) {
        $results += [PSCustomObject]@{ Title=$p.t; Status='EXISTS' }
        continue
    }
    $ok = $false
    foreach ($url in $p.u) {
        $tmp = Join-Path $outDir ('_tmp_' + [guid]::NewGuid().ToString('N') + '.pdf')
        & curl.exe -L -A $UA --fail --silent --show-error --max-time 90 -o $tmp $url 2>$null
        if ($LASTEXITCODE -eq 0 -and (IsPdf $tmp)) {
            Move-Item -Force $tmp $outPath
            $ok = $true
            break
        } else {
            if (Test-Path $tmp) { Remove-Item -Force $tmp }
        }
    }
    $results += [PSCustomObject]@{ Title=$p.t; Status= if($ok){'OK'}else{'FAIL'} }
}

$results | Format-Table -AutoSize -Wrap | Out-String -Width 200
$results | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $outDir '_download_log.csv')
