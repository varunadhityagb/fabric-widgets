import subprocess
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.scale import Scale
from fabric.widgets.wayland import WaylandWindow as Window
from fabric.utils import bulk_connect
import gi
gi.require_version('UPowerGlib', '1.0')
from gi.repository import GLib, UPowerGlib
import os

class PowerMenu(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="top",
            anchor="top right",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="0px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )
        
        # Flag to prevent feedback loop
        self.updating_brightness = False
        
        # Initialize services
        self.upower = UPowerGlib.Client.new()
        self.display_device = self.upower.get_display_device()
        
        # Get current values
        self.current_brightness = self.get_brightness()
        self.max_brightness = self.get_max_brightness()
        self.current_profile = self.get_power_profile()
        
        # Get battery info
        battery_info = self.get_battery_info()
        
        # Display info
        display_name = self.get_display_name()
        
        # Battery header and info (only show if battery exists)
        battery_widgets = []
        if battery_info['has_battery']:
            battery_header = Box(
                orientation="h",
                spacing=12,
                style_classes=["power-header"],
                children=[
                    Label(
                        label="Battery",
                        style_classes=["power-header-label"],
                        h_expand=True,
                        h_align="start",
                    ),
                ]
            )
            battery_widgets.append(battery_header)
            
            # Battery status info
            battery_status_box = Box(
                orientation="h",
                spacing=12,
                style_classes=["battery-status"],
                children=[
                    Image(
                        icon_name=self.get_battery_icon(battery_info),
                        size=24,
                        style_classes=["battery-icon"]
                    ),
                    Box(
                        orientation="v",
                        spacing=2,
                        h_expand=True,
                        children=[
                            Label(
                                label=f"{battery_info['percentage']}%",
                                style_classes=["battery-percentage"],
                                h_align="start",
                            ),
                            Label(
                                label=battery_info['status_text'],
                                style_classes=["battery-status-text"],
                                h_align="start",
                            ),
                        ]
                    ),
                ]
            )
            battery_widgets.append(battery_status_box)
        
        # Header with display info
        self.header = Box(
            orientation="h",
            spacing=12,
            style_classes=["power-header"],
            children=[
                Label(
                    label="Display",
                    style_classes=["power-header-label"],
                    h_expand=True,
                    h_align="start",
                ),
            ]
        )
        
        # Display name label
        self.display_label = Label(
            label=display_name,
            style_classes=["display-name"],
            h_align="start",
        )
        
        # Brightness section
        self.brightness_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["control-section"],
        )
        
        # Brightness percentage label
        self.brightness_percentage_label = Label(
            label=f"{int(self.current_brightness)}%",
            style_classes=["brightness-percentage"],
        )
        
        # Brightness header
        brightness_header = Box(
            orientation="h",
            spacing=8,
            children=[
                Image(
                    icon_name="display-brightness-symbolic",
                    size=16,
                    style_classes=["section-icon"]
                ),
                Label(
                    label="Brightness",
                    style_classes=["section-label"],
                    h_expand=True,
                    h_align="start",
                ),
                self.brightness_percentage_label,
            ]
        )
        
        # Brightness slider
        self.brightness_slider = Scale(
            min=0,
            max=100,
            value=self.current_brightness,
            step=1,
            h_expand=True,
            draw_value=False,
        )
        
        # Connect to value-changed signal
        self.brightness_slider.connect("value-changed", self.on_brightness_slider_changed)
        
        self.brightness_box.add(brightness_header)
        self.brightness_box.add(self.brightness_slider)
        
        # Power Profile buttons
        self.profile_box = Box(
            orientation="h",
            spacing=8,
            style_classes=["profile-buttons"],
            h_expand=True,
        )
        
        # Profile button data
        self.profiles = [
            {"name": "power-saver", "label": "Power Saver", "icon": "battery-symbolic"},
            {"name": "balanced", "label": "Balanced", "icon": "weather-few-clouds-symbolic"},
            {"name": "performance", "label": "Performance", "icon": "weather-clear-symbolic"},
        ]
        
        self.profile_buttons = {}
        for profile in self.profiles:
            btn = self.create_profile_button(profile)
            self.profile_buttons[profile["name"]] = btn
            self.profile_box.add(btn)
        
        # Update active profile button
        self.update_profile_buttons()
        
        # Display Settings button
        self.settings_button = Button(
            label="Display Settings...",
            style_classes=["settings-button"],
            h_align="start",
            on_clicked=lambda *_: self.open_display_settings(),
        )
        
        # Build main container with battery widgets if available
        main_children = []
        if battery_widgets:
            main_children.extend(battery_widgets)
        
        main_children.extend([
            self.header,
            self.display_label,
            self.brightness_box,
            self.profile_box,
            self.settings_button,
        ])
        
        # Main container
        self.add(
            Box(
                spacing=0,
                orientation="v",
                children=main_children,
            )
        )
        
        self.add_keybinding("escape", lambda: self.application.quit())
        self.show_all()
        
        # Update battery and brightness display every 10 seconds
        GLib.timeout_add_seconds(10, self.update_battery_display)
        GLib.timeout_add_seconds(2, self.update_brightness_display)

    def get_battery_info(self):
        """Get battery information using UPower"""
        try:
            device = self.display_device
            
            # Check if device is a battery
            device_type = device.get_property("kind")
            if device_type == UPowerGlib.DeviceKind.BATTERY or device_type == UPowerGlib.DeviceKind.UPS:
                percentage = device.get_property("percentage")
                state = device.get_property("state")
                time_to_empty = device.get_property("time-to-empty")
                time_to_full = device.get_property("time-to-full")
                
                # Get status text
                if state == UPowerGlib.DeviceState.CHARGING:
                    if time_to_full > 0:
                        hours = time_to_full // 3600
                        minutes = (time_to_full % 3600) // 60
                        status_text = f"Charging - {hours}h {minutes}m until full"
                    else:
                        status_text = "Charging"
                elif state == UPowerGlib.DeviceState.DISCHARGING:
                    if time_to_empty > 0:
                        hours = time_to_empty // 3600
                        minutes = (time_to_empty % 3600) // 60
                        status_text = f"{hours}h {minutes}m remaining"
                    else:
                        status_text = "Discharging"
                elif state == UPowerGlib.DeviceState.FULLY_CHARGED:
                    status_text = "Fully Charged"
                elif state == UPowerGlib.DeviceState.PENDING_CHARGE:
                    status_text = "Pending Charge"
                elif state == UPowerGlib.DeviceState.PENDING_DISCHARGE:
                    status_text = "Pending Discharge"
                else:
                    status_text = "Unknown"
                
                return {
                    'has_battery': True,
                    'percentage': int(percentage),
                    'state': state,
                    'status_text': status_text,
                }
        except Exception as e:
            print(f"Error getting battery info: {e}")
        
        return {
            'has_battery': False,
            'percentage': 0,
            'state': None,
            'status_text': '',
        }

    def get_battery_icon(self, battery_info):
        """Get appropriate battery icon based on percentage and state"""
        percentage = battery_info['percentage']
        state = battery_info['state']
        
        if state == UPowerGlib.DeviceState.CHARGING or state == UPowerGlib.DeviceState.FULLY_CHARGED:
            return "battery-full-charging-symbolic"
        
        # Battery level icons
        if percentage >= 90:
            return "battery-full-symbolic"
        elif percentage >= 70:
            return "battery-good-symbolic"
        elif percentage >= 40:
            return "battery-medium-symbolic"
        elif percentage >= 20:
            return "battery-low-symbolic"
        else:
            return "battery-caution-symbolic"

    def update_battery_display(self):
        """Update battery information"""
        # Note: To fully update the UI, we would need to rebuild the widgets
        # For simplicity, battery info updates on next menu open
        return True

    def get_display_name(self):
        """Get the primary display name"""
        try:
            result = subprocess.run(
                ["xrandr", "--query"],
                capture_output=True,
                text=True,
                timeout=1
            )
            for line in result.stdout.split('\n'):
                if ' connected primary' in line:
                    return line.split()[0]
                elif ' connected' in line and 'disconnected' not in line:
                    return line.split()[0]
            return "Built-in Display"
        except:
            # Fallback for Wayland
            try:
                result = subprocess.run(
                    ["wlr-randr"],
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                for line in result.stdout.split('\n'):
                    if line and not line.startswith(' '):
                        return line.split()[0]
            except:
                pass
        return "Built-in Display"

    def get_brightness(self):
        """Get current brightness percentage"""
        try:
            # Try brightnessctl first
            result = subprocess.run(
                ["brightnessctl", "get"],
                capture_output=True,
                text=True,
                timeout=1
            )
            if result.returncode == 0:
                current = int(result.stdout.strip())
                
                # Get max brightness
                result_max = subprocess.run(
                    ["brightnessctl", "max"],
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                if result_max.returncode == 0:
                    max_val = int(result_max.stdout.strip())
                    percentage = (current / max_val) * 100
                    return round(percentage, 1)
        except:
            pass
        
        # Fallback to sysfs
        try:
            brightness_path = "/sys/class/backlight/"
            devices = os.listdir(brightness_path)
            if devices:
                device = devices[0]
                with open(f"{brightness_path}{device}/brightness", "r") as f:
                    current = int(f.read().strip())
                with open(f"{brightness_path}{device}/max_brightness", "r") as f:
                    max_val = int(f.read().strip())
                percentage = (current / max_val) * 100
                return round(percentage, 1)
        except:
            pass
        
        return 50  # Default

    def get_max_brightness(self):
        """Get maximum brightness value"""
        try:
            result = subprocess.run(
                ["brightnessctl", "max"],
                capture_output=True,
                text=True,
                timeout=1
            )
            if result.returncode == 0:
                return int(result.stdout.strip())
        except:
            pass
        
        try:
            brightness_path = "/sys/class/backlight/"
            devices = os.listdir(brightness_path)
            if devices:
                device = devices[0]
                with open(f"{brightness_path}{device}/max_brightness", "r") as f:
                    return int(f.read().strip())
        except:
            pass
        
        return 100

    def set_brightness(self, percentage):
        """Set brightness percentage"""
        # Clamp percentage between 0 and 100
        percentage = max(0, min(100, percentage))
        
        try:
            # Use brightnessctl with exact percentage
            subprocess.run(
                ["brightnessctl", "set", f"{percentage}%"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1,
                check=False
            )
            return
        except:
            pass
            
        # Fallback to direct sysfs write
        try:
            brightness_path = "/sys/class/backlight/"
            devices = os.listdir(brightness_path)
            if devices:
                device = devices[0]
                with open(f"{brightness_path}{device}/max_brightness", "r") as f:
                    max_val = int(f.read().strip())
                new_val = int((percentage / 100) * max_val)
                # Ensure minimum brightness of 1 to avoid completely dark screen
                new_val = max(1, new_val)
                with open(f"{brightness_path}{device}/brightness", "w") as f:
                    f.write(str(new_val))
        except Exception as e:
            print(f"Error setting brightness: {e}")

    def on_brightness_slider_changed(self, slider):
        """Handle brightness slider change"""
        if self.updating_brightness:
            return
        
        # Get the adjustment to properly read the value
        adj = slider.get_adjustment()
        raw_value = adj.get_value()
        max_value = adj.get_upper()
        
        # Scale the value to 0-100 range if needed
        if max_value <= 1.0:
            # Value is normalized (0-1), scale to 0-100
            value = raw_value * 100
        else:
            value = raw_value
        
        self.set_brightness(int(value))
        self.brightness_percentage_label.set_label(f"{int(value)}%")

    def update_brightness_display(self):
        """Update brightness slider to reflect current value"""
        self.updating_brightness = True
        current = self.get_brightness()
        
        adj = self.brightness_slider.get_adjustment()
        current_slider_value = adj.get_value()
        
        # Convert slider value to percentage if normalized
        if adj.get_upper() <= 1.0:
            current_slider_value = current_slider_value * 100
        
        if abs(current - current_slider_value) > 2:
            # Set value as fraction if the scale uses 0-1 range
            if adj.get_upper() <= 1.0:
                self.brightness_slider.set_value(current / 100.0)
            else:
                self.brightness_slider.set_value(current)
            self.brightness_percentage_label.set_label(f"{int(current)}%")
        
        self.updating_brightness = False
        return True

    def find_powerprofilesctl(self):
        """Find the powerprofilesctl binary"""
        # Try common locations
        possible_paths = [
            "/usr/bin/powerprofilesctl",
            "/usr/local/bin/powerprofilesctl",
            "/bin/powerprofilesctl",
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        # Try using 'which' as fallback
        try:
            result = subprocess.run(
                ["which", "powerprofilesctl"],
                capture_output=True,
                text=True,
                timeout=1
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
        
        return "powerprofilesctl"  # Fallback to hoping it's in PATH

    def get_power_profile(self):
        """Get current power profile using gdbus"""
        try:
            # Use gdbus to query the power profiles daemon directly
            result = subprocess.run(
                [
                    "gdbus", "call", "--system",
                    "--dest", "net.hadess.PowerProfiles",
                    "--object-path", "/net/hadess/PowerProfiles",
                    "--method", "org.freedesktop.DBus.Properties.Get",
                    "net.hadess.PowerProfiles",
                    "ActiveProfile"
                ],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                # Output is like: (<'balanced'>,)
                # Extract the profile name
                import re
                match = re.search(r"'([^']+)'", result.stdout)
                if match:
                    return match.group(1)
        except Exception as e:
            print(f"Error getting power profile: {e}")
        return "balanced"

    def set_power_profile(self, profile):
        """Set power profile using gdbus"""
        try:
            print(f"Setting power profile to {profile} using gdbus")
            
            # Use gdbus to set the power profile directly
            result = subprocess.run(
                [
                    "gdbus", "call", "--system",
                    "--dest", "net.hadess.PowerProfiles",
                    "--object-path", "/net/hadess/PowerProfiles",
                    "--method", "org.freedesktop.DBus.Properties.Set",
                    "net.hadess.PowerProfiles",
                    "ActiveProfile",
                    f"<'{profile}'>"
                ],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            print(f"Return code: {result.returncode}")
            if result.stdout:
                print(f"Stdout: '{result.stdout}'")
            if result.stderr:
                print(f"Stderr: '{result.stderr}'")
            
            if result.returncode == 0:
                self.current_profile = profile
                self.update_profile_buttons()
                print(f"Successfully set profile to {profile}")
                return
            else:
                print(f"Failed to set profile: {result.stderr}")
                
        except Exception as e:
            import traceback
            print(f"Error setting power profile: {e}")
            print(traceback.format_exc())

    def create_profile_button(self, profile):
        """Create a power profile button"""
        btn_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["profile-button-content"],
            children=[
                Image(
                    icon_name=profile["icon"],
                    size=32,
                    style_classes=["profile-icon"]
                ),
                Label(
                    label=profile["label"],
                    style_classes=["profile-label"]
                ),
            ]
        )
        
        button = Button(
            child=btn_box,
            style_classes=["profile-button"],
            h_expand=True,
            on_clicked=lambda *_: self.set_power_profile(profile["name"]),
        )
        
        return button

    def update_profile_buttons(self):
        """Update active state of profile buttons"""
        for profile_name, button in self.profile_buttons.items():
            if profile_name == self.current_profile:
                button.style_classes = ["profile-button", "active"]
            else:
                button.style_classes = ["profile-button"]

    def open_display_settings(self):
        """Open display settings"""
        try:
            commands = [
                ["gnome-control-center", "display"],
                ["systemsettings", "kcm_kscreen"],
                ["xfce4-display-settings"],
            ]
            
            for cmd in commands:
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except FileNotFoundError:
                    continue
            
            print("Could not find display settings application")
        except Exception as e:
            print(f"Error opening settings: {e}")


if __name__ == "__main__":
    power_menu = PowerMenu()
    app = Application("power-menu", power_menu)
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/power_menu/power_menu.css")
    app.run()
