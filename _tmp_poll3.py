"""单次检查（不睡），交给外部 sleep 控制节奏。"""
import paramiko

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect("connect.westb.seetacloud.com", port=25576, username="root",
            password="8X8YapVstn7V", timeout=40)
i, o, e = cli.exec_command(
    "echo running=$(ps -eo cmd | grep -c '[r]un_tomax_infer.sh'); "
    "grep -E '^=== \\[|ALL DONE' /root/autodl-tmp/tomax_infer.log | tail -4; "
    "echo pred_pics_SA=$(ls /root/autodl-tmp/deepskin/predict_p/output/ablation_delta_lab_v3_beforelossmask/predict_p_SA/pred_pics 2>/dev/null | wc -l)",
    timeout=180)
print(o.read().decode("utf-8", "replace"))
cli.close()
