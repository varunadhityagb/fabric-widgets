"""
Centralized configuration for widget paths
"""
import os
from pathlib import Path

# Base paths
HOME = Path.home()
WIDGETS_DIR = HOME / "Syncthing" / "widgets"
DOTFILES_DIR = HOME / "dotfiles"
CONFIG_DIR = HOME / ".config"

# Widget-specific paths
CALENDAR_MEDIA_DIR = WIDGETS_DIR / "calender_media"
NOTIFICATIONS_DIR = WIDGETS_DIR / "notifications"

# CSS paths
WAYBAR_COLORS = DOTFILES_DIR / ".config" / "waybar" / "colors.css"
NOTIFICATION_CSS = NOTIFICATIONS_DIR / "style.css"
CALENDAR_CSS = CALENDAR_MEDIA_DIR / "notification_center.css"

# Script paths
ALBUM_ART_SCRIPT = DOTFILES_DIR / ".config" / "hypr" / "scripts" / "album_art.sh"
TOGGLE_DND_SCRIPT = DOTFILES_DIR / ".config" / "hypr" / "scripts" / "toggle_dnd.sh"

# Media paths
COVER_ART_PATH = "/tmp/cover.jpeg"

# DND state file
DND_FILE = CONFIG_DIR / "fabric" / "dnd"

def ensure_dirs():
    """Create necessary directories"""
    (CONFIG_DIR / "fabric").mkdir(parents=True, exist_ok=True)
    
def is_dnd_enabled():
    """Check if Do Not Disturb is enabled"""
    return DND_FILE.exists()

def get_css_path(css_file: Path) -> str:
    """Get CSS path, fallback to alternative locations"""
    if css_file.exists():
        return str(css_file)
    
    # Try alternative locations
    alternatives = [
        HOME / ".config" / "fabric" / css_file.name,
        WIDGETS_DIR / css_file.name,
    ]
    
    for alt in alternatives:
        if alt.exists():
            return str(alt)
    
    print(f"Warning: CSS file not found: {css_file}")
    return str(css_file)  # Return original, let app handle error
