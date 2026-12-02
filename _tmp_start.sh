cd /root
nohup setsid bash /root/_mofanerf_install2.sh > /root/_mofanerf_install2.log 2>&1 < /dev/null &
sleep 10
echo ===PS===
ps aux | grep "[p]ip install" | awk '{print $2}' | head -2
echo ===LOG===
tail -c 900 /root/_mofanerf_install2.log
