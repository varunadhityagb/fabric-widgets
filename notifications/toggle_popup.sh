#!/bin/bash
# Toggle the popup center visibility

POPUP_PID=$(pgrep -f "home/varunadhityagb/Syncthing/widgets/.venv/bin/python3 /home/varunadhityagb/Syncthing/widgets/popup_center.py")

if [ -z "$POPUP_PID" ]; then
  # Popup not running, start it
  /home/varunadhityagb/Syncthing/widgets/.venv/bin/python3 ~/Syncthing/widgets/popup_center.py &
  echo "Popup center started"
else
  # Popup running, toggle visibility by sending a signal
  # Since we can't easily toggle visibility externally, restart it
  pkill -f "home/varunadhityagb/Syncthing/widgets/.venv/bin/python3 /home/varunadhityagb/Syncthing/widgets/popup_center.py"
  # /home/varunadhityagb/Syncthing/widgets/.venv/bin/python3 ~/Syncthing/widgets/popup_center.py &
  echo "Popup center toggled"
fi
