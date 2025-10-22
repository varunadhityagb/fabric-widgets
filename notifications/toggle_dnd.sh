#!/bin/bash
# Toggle Do Not Disturb for Fabric notification daemon

DND_FILE="$HOME/.config/fabric/dnd"

# Create config directory if it doesn't exist
mkdir -p "$HOME/.config/fabric"

# Check if DND is currently enabled
if [ -f "$DND_FILE" ]; then
  # DND is ON, turn it OFF
  rm "$DND_FILE"
  # Send test notification
  notify-send -a "System" "Do Not Disturb" "Notifications enabled" -t 3000

  echo "DND: OFF"
else
  # DND is OFF, turn it ON
  touch "$DND_FILE"
  # Send notification that DND is enabled
  notify-send -a "System" "Do Not Disturb" "Notifications silenced" -t 3000

  echo "DND: ON"
fi
