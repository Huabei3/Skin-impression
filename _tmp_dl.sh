cd /root/autodl-tmp/mofanerf
nohup setsid wget -c --no-check-certificate -O /root/autodl-tmp/mofanerf/pretrained_models.tar.gz "https://box.nju.edu.cn/f/8e6a8048dfc14ef99c7a/?dl=1" > /root/_dl_models.log 2>&1 < /dev/null &
sleep 6
echo ===DL_LOG===
tail -c 600 /root/_dl_models.log
echo ===PS===
ps aux | grep "[w]get" | awk '{print $2}' | head -2
