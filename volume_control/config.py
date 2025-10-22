import subprocess
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.scale import Scale
from fabric.widgets.scrolledwindow import ScrolledWindow
from fabric.widgets.wayland import WaylandWindow as Window
from fabric.utils import bulk_connect
from gi.repository import GLib
import re

class SoundMenu(Window):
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

        # Flags to prevent feedback loops
        self.updating_volume = False
        self.updating_input = False

        # Get initial volume info
        self.output_devices = self.get_output_devices()
        self.input_devices = self.get_input_devices()
        self.default_sink = self.get_default_sink()
        self.default_source = self.get_default_source()
        self.master_volume = self.get_master_volume()
        self.master_muted = self.is_muted()
        self.sink_inputs = self.get_sink_inputs()

        print(f"Initial master volume: {self.master_volume}")

        # Header
        self.header = Box(
            orientation="h",
            spacing=12,
            style_classes=["sound-header"],
            children=[
                Label(
                    label="Sound",
                    style_classes=["sound-header-label"],
                    h_expand=True,
                    h_align="start",
                ),
            ]
        )

        # Output device selector
        self.output_label = Label(
            label=self.get_device_name(self.default_sink),
            style_classes=["device-name"],
            h_align="start",
        )

        # Master volume section
        self.volume_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["control-section"],
        )

        # Volume percentage label (store reference to update it)
        self.volume_percentage_label = Label(
            label=f"{int(self.master_volume)}%",
            style_classes=["volume-percentage"],
        )

        # Volume icon (store reference to update it)
        self.volume_icon = Image(
            icon_name=self.get_volume_icon(self.master_volume, self.master_muted),
            size=20,
            style_classes=["section-icon"]
        )

        # Volume header with mute button
        volume_header = Box(
            orientation="h",
            spacing=8,
            children=[
                self.volume_icon,
                Label(
                    label="Output Volume",
                    style_classes=["section-label"],
                    h_expand=True,
                    h_align="start",
                ),
                self.volume_percentage_label,
            ]
        )

        # Volume slider
        self.volume_slider = Scale(
            min=0,
            max=100,
            value=self.master_volume,
            step=1,
            h_expand=True,
            draw_value=False,
        )

        self.volume_slider.connect("value-changed", self.on_volume_slider_changed)

        self.volume_box.add(volume_header)
        self.volume_box.add(self.volume_slider)

        # App volume mixer section
        self.mixer_label = Label(
            label="APP VOLUME",
            style_classes=["mixer-header"],
            h_align="start",
        )

        # Scrollable area for app volumes
        self.mixer_viewport = Box(spacing=8, orientation="v")

        self.mixer_scroll = ScrolledWindow(
            min_content_size=(320, 150),
            max_content_size=(320, 300),
            child=self.mixer_viewport,
        )

        # Populate app mixers
        self.update_app_mixers()

        # Input volume section (microphone)
        self.input_volume = self.get_input_volume()
        self.input_muted = self.is_input_muted()

        self.input_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["control-section"],
        )

        # Input percentage label (store reference)
        self.input_percentage_label = Label(
            label=f"{int(self.input_volume)}%",
            style_classes=["volume-percentage"],
        )

        # Input icon (store reference)
        self.input_icon = Image(
            icon_name=self.get_input_icon(self.input_volume, self.input_muted),
            size=20,
            style_classes=["section-icon"]
        )

        input_header = Box(
            orientation="h",
            spacing=8,
            children=[
                self.input_icon,
                Label(
                    label="Input Volume",
                    style_classes=["section-label"],
                    h_expand=True,
                    h_align="start",
                ),
                self.input_percentage_label,
            ]
        )

        # Input volume slider
        self.input_slider = Scale(
            min=0,
            max=100,
            value=self.input_volume,
            step=1,
            h_expand=True,
            draw_value=False,
        )

        self.input_slider.connect("value-changed", self.on_input_slider_changed)

        self.input_box.add(input_header)
        self.input_box.add(self.input_slider)

        # Sound Settings button
        self.settings_button = Button(
            label="Sound Settings...",
            style_classes=["settings-button"],
            h_align="start",
            on_clicked=lambda *_: self.open_sound_settings(),
        )

        # Main container
        self.add(
            Box(
                spacing=0,
                orientation="v",
                children=[
                    self.header,
                    self.output_label,
                    self.volume_box,
                    self.mixer_label,
                    self.mixer_scroll,
                    self.input_box,
                    self.settings_button,
                ],
            )
        )

        self.add_keybinding("escape", lambda: self.application.quit())
        self.show_all()

        # Update volumes more frequently - every 500ms for responsive UI
        GLib.timeout_add(500, self.update_volumes)

    def run_pactl(self, args):
        """Run pactl command and return output"""
        try:
            result = subprocess.run(
                ["pactl"] + args,
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                return result.stdout
        except Exception as e:
            print(f"Error running pactl: {e}")
        return ""

    def get_default_sink(self):
        """Get default output device"""
        output = self.run_pactl(["get-default-sink"])
        return output.strip() if output else None

    def get_default_source(self):
        """Get default input device"""
        output = self.run_pactl(["get-default-source"])
        return output.strip() if output else None

    def get_output_devices(self):
        """Get list of output devices"""
        devices = []
        output = self.run_pactl(["list", "sinks", "short"])
        for line in output.split('\n'):
            if line.strip():
                parts = line.split()
                if len(parts) >= 2:
                    devices.append(parts[1])
        return devices

    def get_input_devices(self):
        """Get list of input devices"""
        devices = []
        output = self.run_pactl(["list", "sources", "short"])
        for line in output.split('\n'):
            if line.strip() and '.monitor' not in line:
                parts = line.split()
                if len(parts) >= 2:
                    devices.append(parts[1])
        return devices

    def get_device_name(self, device_id):
        """Get friendly name for device"""
        if not device_id:
            return "Unknown Device"

        output = self.run_pactl(["list", "sinks"])
        current_device = None

        for line in output.split('\n'):
            if "Name:" in line:
                current_device = line.split("Name:")[1].strip()
            if current_device == device_id and "Description:" in line:
                return line.split("Description:")[1].strip()

        return device_id

    def get_master_volume(self):
        """Get master output volume"""
        if not self.default_sink:
            return 50

        output = self.run_pactl(["get-sink-volume", self.default_sink])
        match = re.search(r'(\d+)%', output)
        if match:
            return float(match.group(1))
        return 50

    def get_input_volume(self):
        """Get input (microphone) volume"""
        if not self.default_source:
            return 50

        output = self.run_pactl(["get-source-volume", self.default_source])
        match = re.search(r'(\d+)%', output)
        if match:
            return float(match.group(1))
        return 50

    def is_muted(self):
        """Check if output is muted"""
        if not self.default_sink:
            return False

        output = self.run_pactl(["get-sink-mute", self.default_sink])
        return "yes" in output.lower()

    def is_input_muted(self):
        """Check if input is muted"""
        if not self.default_source:
            return False

        output = self.run_pactl(["get-source-mute", self.default_source])
        return "yes" in output.lower()

    def set_volume(self, volume):
        """Set master volume"""
        if self.default_sink:
            volume = max(0, min(100, volume))
            self.run_pactl(["set-sink-volume", self.default_sink, f"{int(volume)}%"])

    def set_input_volume(self, volume):
        """Set input volume"""
        if self.default_source:
            volume = max(0, min(100, volume))
            self.run_pactl(["set-source-volume", self.default_source, f"{int(volume)}%"])

    def on_volume_slider_changed(self, slider):
        """Handle master volume slider change"""
        if self.updating_volume:
            return

        # Get the adjustment to properly read the value
        adj = slider.get_adjustment()
        raw_value = adj.get_value()
        max_value = adj.get_upper()

        # Scale the value to 0-100 range if needed
        if max_value <= 1.0:
            value = raw_value * 100
        else:
            value = raw_value

        self.set_volume(int(value))
        self.volume_percentage_label.set_label(f"{int(value)}%")

        # Update icon immediately
        self.volume_icon.set_from_icon_name(
            self.get_volume_icon(value, False),
            20
        )

    def on_input_slider_changed(self, slider):
        """Handle input volume slider change"""
        if self.updating_input:
            return

        # Get the adjustment to properly read the value
        adj = slider.get_adjustment()
        raw_value = adj.get_value()
        max_value = adj.get_upper()

        # Scale the value to 0-100 range if needed
        if max_value <= 1.0:
            value = raw_value * 100
        else:
            value = raw_value

        self.set_input_volume(int(value))
        self.input_percentage_label.set_label(f"{int(value)}%")

        # Update icon immediately
        self.input_icon.set_from_icon_name(
            self.get_input_icon(value, False),
            20
        )

    def get_volume_icon(self, volume, muted):
        """Get appropriate volume icon"""
        if muted or volume == 0:
            return "audio-volume-muted-symbolic"
        elif volume < 33:
            return "audio-volume-low-symbolic"
        elif volume < 66:
            return "audio-volume-medium-symbolic"
        else:
            return "audio-volume-high-symbolic"

    def get_input_icon(self, volume, muted):
        """Get appropriate input icon"""
        if muted or volume == 0:
            return "microphone-sensitivity-muted-symbolic"
        elif volume < 50:
            return "microphone-sensitivity-low-symbolic"
        elif volume < 75:
            return "microphone-sensitivity-medium-symbolic"
        else:
            return "microphone-sensitivity-high-symbolic"

    def get_sink_inputs(self):
        """Get list of applications currently playing audio"""
        apps = []
        output = self.run_pactl(["list", "sink-inputs"])

        current_app = {}
        for line in output.split('\n'):
            line = line.strip()

            if line.startswith("Sink Input #"):
                if current_app:
                    apps.append(current_app)
                current_app = {
                    'id': line.split("#")[1],
                    'name': 'Unknown',
                    'volume': 100,
                    'icon': 'application-x-executable-symbolic'
                }
            elif "application.name" in line:
                name = line.split("=")[1].strip().strip('"')
                current_app['name'] = name
            elif "application.icon_name" in line:
                icon = line.split("=")[1].strip().strip('"')
                current_app['icon'] = icon if icon else 'application-x-executable-symbolic'
            elif "Volume:" in line and "%" in line:
                match = re.search(r'(\d+)%', line)
                if match:
                    current_app['volume'] = float(match.group(1))

        if current_app:
            apps.append(current_app)

        return apps

    def set_app_volume(self, app_id, volume):
        """Set volume for specific application"""
        volume = max(0, min(150, volume))
        self.run_pactl(["set-sink-input-volume", app_id, f"{int(volume)}%"])

    def update_app_mixers(self):
        """Update the app volume mixer display"""
        self.mixer_viewport.children = []

        apps = self.get_sink_inputs()

        if not apps:
            self.mixer_viewport.add(Label(
                label="No apps playing audio",
                style="color: rgba(255, 255, 255, 0.5); padding: 20px;"
            ))
        else:
            for app in apps:
                app_box = self.create_app_mixer(app)
                self.mixer_viewport.add(app_box)

        self.mixer_viewport.show_all()

    def create_app_mixer(self, app):
        """Create a volume slider for an app"""
        app_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["app-mixer"],
        )

        # App volume percentage label
        app_percentage_label = Label(
            label=f"{int(app['volume'])}%",
            style_classes=["app-volume-percentage"],
        )

        # App header
        app_header = Box(
            orientation="h",
            spacing=8,
            children=[
                Image(
                    icon_name=app['icon'],
                    size=20,
                    style_classes=["app-icon"]
                ),
                Label(
                    label=app['name'],
                    style_classes=["app-name"],
                    h_expand=True,
                    h_align="start",
                ),
                app_percentage_label,
            ]
        )

        # App volume slider
        app_slider = Scale(
            min=0,
            max=150,
            value=app['volume'],
            step=1,
            h_expand=True,
            draw_value=False,
        )

        # Check if slider uses normalized range and set initial value correctly
        adj = app_slider.get_adjustment()
        if adj.get_upper() <= 1.0:
            app_slider.set_value(app['volume'] / 150.0)

        # Capture app_id for the callback
        app_id = app['id']

        def on_app_slider_changed(slider, aid=app_id, label=app_percentage_label):
            adj = slider.get_adjustment()
            raw_value = adj.get_value()
            max_value = adj.get_upper()

            # Scale the value to 0-150 range if needed
            if max_value <= 1.0:
                value = raw_value * 150
            else:
                value = raw_value

            self.set_app_volume(aid, int(value))
            label.set_label(f"{int(value)}%")

        app_slider.connect("value-changed", on_app_slider_changed)

        app_box.add(app_header)
        app_box.add(app_slider)

        return app_box

    def update_volumes(self):
        """Update all volume displays"""
        # Update master volume
        self.updating_volume = True
        new_volume = self.get_master_volume()
        new_muted = self.is_muted()

        # Get current slider value
        adj = self.volume_slider.get_adjustment()
        current_value = adj.get_value()
        if adj.get_upper() <= 1.0:
            current_value = current_value * 100

        # Update slider if volume changed externally (e.g., media keys)
        if abs(new_volume - current_value) > 2:
            if adj.get_upper() <= 1.0:
                self.volume_slider.set_value(new_volume / 100.0)
            else:
                self.volume_slider.set_value(new_volume)
            self.volume_percentage_label.set_label(f"{int(new_volume)}%")

        # Update icon if mute state or volume changed
        if new_muted != self.master_muted or abs(new_volume - self.master_volume) > 2:
            self.volume_icon.set_from_icon_name(
                self.get_volume_icon(new_volume, new_muted),
                20
            )
            self.master_muted = new_muted
            self.master_volume = new_volume

        self.updating_volume = False

        # Update input volume
        self.updating_input = True
        new_input = self.get_input_volume()
        new_input_muted = self.is_input_muted()

        adj = self.input_slider.get_adjustment()
        current_value = adj.get_value()
        if adj.get_upper() <= 1.0:
            current_value = current_value * 100

        if abs(new_input - current_value) > 2:
            if adj.get_upper() <= 1.0:
                self.input_slider.set_value(new_input / 100.0)
            else:
                self.input_slider.set_value(new_input)
            self.input_percentage_label.set_label(f"{int(new_input)}%")

        # Update input icon
        if new_input_muted != self.input_muted or abs(new_input - self.input_volume) > 2:
            self.input_icon.set_from_icon_name(
                self.get_input_icon(new_input, new_input_muted),
                20
            )
            self.input_muted = new_input_muted
            self.input_volume = new_input

        self.updating_input = False

        # Update app mixers
        self.update_app_mixers()

        return True

    def open_sound_settings(self):
        """Open system sound settings"""
        try:
            commands = [
                ["gnome-control-center", "sound"],
                ["systemsettings", "kcm_pulseaudio"],
                ["pavucontrol"],
                ["xfce4-mixer"],
            ]

            for cmd in commands:
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except FileNotFoundError:
                    continue

            print("Could not find sound settings application")
        except Exception as e:
            print(f"Error opening settings: {e}")


if __name__ == "__main__":
    sound_menu = SoundMenu()
    app = Application("sound-menu", sound_menu)
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/volume_control/sound_menu.css")
    app.run()
