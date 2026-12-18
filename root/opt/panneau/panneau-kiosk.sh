#!/bin/sh
umask 077
printf '%s\n' "$XAUTHORITY" > /var/lib/panneau/xauthority-path
xset s off
xset s noblank
xset +dpms
xset dpms 0 0 0
until python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8089/internal/welcome')" 2>/dev/null; do sleep 2; done
while :; do
  /usr/bin/chromium --kiosk --no-first-run --no-default-browser-check --disable-session-crashed-bubble --disable-infobars --autoplay-policy=no-user-gesture-required --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 --remote-allow-origins=http://127.0.0.1:9222 --user-data-dir=/var/lib/panneau/chromium http://127.0.0.1:8089/internal/welcome
  sleep 3
done
