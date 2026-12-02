chmod +x /root/autodl-tmp/mofanerf/run_inference.sh
rm -f /root/_mofanerf_install.sh /root/_mofanerf_install2.sh /root/_mofanerf_install3.sh
rm -f /root/_mofanerf_install.log /root/_mofanerf_install2.log /root/_mofanerf_install3.log
rm -f /root/_mofanerf_runpre.sh /root/_mofanerf_runpre.log
rm -f /root/_mofanerf_runfit.sh /root/_mofanerf_runfit.log
rm -f /root/_mofanerf_runrender.sh /root/_mofanerf_runrender.log
rm -f /root/_dl_models.log
rm -f /root/autodl-tmp/mofanerf/pretrained_models.tar.gz
echo ===ROOT_REMAIN===
ls /root/_mofanerf* /root/_dl_models.log 2>/dev/null
echo ===REPO_ROOT===
ls -lh /root/autodl-tmp/mofanerf/ | head -22
echo ===DISK===
df -h /root/autodl-tmp / | tail -2
