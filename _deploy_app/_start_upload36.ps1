$models = @('f03i','f03r','f04i','f04r','f05i','f05r','f06i','f06r','f07i','f07r','f08i','f08r','f09i','f09r','f10i','f10r','m01i','m01r','m02i','m02r','m03i','m03r','m04i','m04r','m05i','m05r','m06i','m06r','m07i','m07r','m08i','m08r','m09i','m09r','m10i','m10r')
$args = @('d:\work\VIVOSkinExpe\deepskin\_deploy_app\_ssh_upload_drawable3.py') + $models
$p = Start-Process python -ArgumentList $args -WindowStyle Hidden -RedirectStandardOutput 'd:\work\VIVOSkinExpe\deepskin\_deploy_app\_upload36_log.txt' -RedirectStandardError 'd:\work\VIVOSkinExpe\deepskin\_deploy_app\_upload36_err.txt' -PassThru
Write-Output "PID=$($p.Id)"
