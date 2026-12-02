cd /root
nohup setsid bash /root/_mofanerf_install3.sh > /root/_mofanerf_install3.log 2>&1 < /dev/null &
sleep 12
echo ===PS===
ps aux | grep -E "[p]ip install|[t]ar -zxf" | awk '{print $2}' | head -3
echo ===LOG===
tail -c 800 /root/_mofanerf_install3.log
