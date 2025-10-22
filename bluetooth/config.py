import gi
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.label import Label
from fabric.widgets.scrolledwindow import ScrolledWindow
from fabric.widgets.entry import Entry
from fabric.widgets.wayland import WaylandWindow as Window
from fabric.bluetooth import BluetoothClient

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk


class BluetoothWidget(Window):
    def __init__(self):
        super().__init__(
            layer="top",
            anchor="top right",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="0px 12px 0px 0px",
            visible=False,
            all_visible=False,
        )

        # Initialize bluetooth service
        self.bluetooth = BluetoothClient()

        # Main container
        main_box = Box(
            orientation="vertical",
            spacing=0,
            children=self.build_ui()
        )

        self.add(main_box)

        # Add escape keybinding to close
        self.add_keybinding("escape", lambda: self.application.quit())
        
        self.show_all()

        # Connect to bluetooth signals
        self.bluetooth.connect("changed", self.on_bluetooth_changed)
        self.bluetooth.connect("device-added", self.on_device_added)
        self.bluetooth.connect("device-removed", self.on_device_removed)

    def build_ui(self):
        """Build the UI components"""
        return [
            self.build_header(),
            self.build_search(),
            self.build_device_list(),
            self.build_settings_button(),
        ]

    def build_header(self):
        """Build bluetooth header with toggle"""
        header_box = Box(
            orientation="horizontal",
            spacing=12,
            style_classes="bluetooth-header",
            h_align="fill",
        )

        # Bluetooth label
        bt_label = Label(
            label="Bluetooth",
            style_classes="bluetooth-header-label",
            h_expand=True,
            h_align="start",
        )

        # Toggle button
        toggle_button = Button(
            style_classes="bluetooth-toggle-button",
            on_clicked=self.toggle_bluetooth,
        )

        # Toggle switch visual
        is_powered = self.bluetooth.get_powered()
        toggle_switch = Box(
            style_classes=["bluetooth-toggle-switch", "on" if is_powered else "off"],
            children=[
                Box(
                    style_classes=["bluetooth-toggle-indicator", "on" if is_powered else "off"]
                )
            ]
        )
        toggle_button.add(toggle_switch)

        self.toggle_switch = toggle_switch

        header_box.add(bt_label)
        header_box.add(toggle_button)

        return header_box

    def build_search(self):
        """Build search entry"""
        search_entry = Entry(
            placeholder_text="Search Devices...",
            on_changed=self.on_search_changed,
        )
        self.search_entry = search_entry
        return search_entry

    def build_device_list(self):
        """Build scrollable device list"""
        self.device_list_box = Box(
            orientation="vertical",
            spacing=4,
        )

        scrolled = ScrolledWindow(
            min_content_size=(340, 200),
            max_content_size=(340, 400),
            child=self.device_list_box,
        )

        # Populate initial devices
        self.update_device_list()

        return scrolled

    def update_device_list(self):
        """Update the device list"""
        # Clear existing
        for child in self.device_list_box.get_children():
            self.device_list_box.remove(child)

        # Get devices
        devices = self.bluetooth.get_devices()

        if not devices:
            no_devices = Label(
                label="No devices found",
                style="color: rgba(255, 255, 255, 0.5); padding: 40px 20px;",
            )
            self.device_list_box.add(no_devices)
        else:
            # Separate paired and available devices
            paired_devices = [d for d in devices if getattr(d, 'paired', False)]
            available_devices = [d for d in devices if not getattr(d, 'paired', False)]

            if paired_devices:
                header = Label(
                    label="PAIRED DEVICES",
                    style_classes="section-header",
                    h_align="start",
                )
                self.device_list_box.add(header)

                for device in paired_devices:
                    self.device_list_box.add(self.create_device_item(device))

            if available_devices:
                header = Label(
                    label="AVAILABLE DEVICES",
                    style_classes="section-header",
                    h_align="start",
                )
                self.device_list_box.add(header)

                for device in available_devices:
                    self.device_list_box.add(self.create_device_item(device))

        self.device_list_box.show_all()

    def create_device_item(self, device):
        """Create a device list item"""
        # Safely get device properties
        is_connected = getattr(device, 'connected', False)
        is_paired = getattr(device, 'paired', False)
        device_name = getattr(device, 'name', None) or getattr(device, 'address', 'Unknown Device')
        battery_percentage = getattr(device, 'battery_percentage', -1)

        device_button = Button(
            style_classes=["device-button", "connected" if is_connected else ""],
            on_clicked=lambda *_: self.toggle_device_connection(device),
        )

        device_box = Box(
            orientation="horizontal",
            style_classes="device-item",
        )

        # Device icon
        icon_name = self.get_device_icon(device)
        device_icon = Image(
            icon_name=icon_name,
            pixel_size=20,
            style_classes="device-icon",
        )

        # Device info
        info_box = Box(
            orientation="vertical",
            h_expand=True,
            h_align="start",
        )

        device_label = Label(
            label=device_name,
            style_classes=["device-label", "connected" if is_connected else ""],
            h_align="start",
        )

        # Device status with battery if available
        status_text = "Connected" if is_connected else ("Paired" if is_paired else "Available")

        # Add battery percentage if connected and available
        if is_connected and battery_percentage >= 0:
            status_text = f"{status_text} • {int(battery_percentage)}%"

        device_status = Label(
            label=status_text,
            style_classes="device-status",
            h_align="start",
        )

        info_box.add(device_label)
        info_box.add(device_status)

        # Right side elements
        right_box = Box(
            orientation="horizontal",
            spacing=8,
        )

        # Battery icon if available and connected
        if is_connected and battery_percentage >= 0:
            battery_icon = self.get_battery_icon(battery_percentage)
            battery_img = Image(
                icon_name=battery_icon,
                pixel_size=16,
                style_classes="battery-icon",
            )
            right_box.add(battery_img)

        # Connection indicator
        if is_connected:
            check_icon = Image(
                icon_name="object-select-symbolic",
                pixel_size=16,
                style_classes="connected",
            )
            right_box.add(check_icon)

        device_box.add(device_icon)
        device_box.add(info_box)
        if right_box.get_children():
            device_box.add(right_box)

        device_button.add(device_box)

        return device_button

    def get_device_icon(self, device):
        """Get appropriate icon for device type"""
        # Try to get icon from device, fallback to None
        device_icon = getattr(device, 'icon_name', None)

        if not device_icon:
            return "bluetooth-symbolic"

        icon_map = {
            "audio-card": "audio-headphones-symbolic",
            "audio-headset": "audio-headphones-symbolic",
            "audio-headphones": "audio-headphones-symbolic",
            "computer": "computer-symbolic",
            "phone": "phone-symbolic",
            "input-keyboard": "input-keyboard-symbolic",
            "input-mouse": "input-mouse-symbolic",
            "input-gaming": "input-gaming-symbolic",
        }

        return icon_map.get(device_icon, "bluetooth-symbolic")

    def get_battery_icon(self, percentage):
        """Get appropriate battery icon based on percentage"""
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

    def build_settings_button(self):
        """Build settings button at bottom"""
        settings_button = Button(
            label="Bluetooth Settings...",
            style_classes="settings-button",
            on_clicked=lambda *_: self.open_settings(),
        )
        return settings_button

    def toggle_bluetooth(self, *args):
        """Toggle bluetooth on/off"""
        self.bluetooth.powered = not self.bluetooth.powered

    def toggle_device_connection(self, device):
        """Toggle device connection"""
        is_connected = getattr(device, 'connected', False)

        # Use the connecting property which handles connect/disconnect
        device.connecting = not is_connected

    def open_settings(self):
        """Open bluetooth settings"""
        import subprocess
        try:
            subprocess.Popen(["gnome-control-center", "bluetooth"])
        except:
            try:
                subprocess.Popen(["blueman-manager"])
            except:
                print("Could not open bluetooth settings")

    def on_bluetooth_changed(self, bluetooth, *args):
        """Handle bluetooth state changes"""
        # Update toggle switch
        is_powered = self.bluetooth.powered
        if is_powered:
            self.toggle_switch.get_style_context().add_class("on")
            self.toggle_switch.get_style_context().remove_class("off")
            for child in self.toggle_switch.get_children():
                child.get_style_context().add_class("on")
                child.get_style_context().remove_class("off")
        else:
            self.toggle_switch.get_style_context().add_class("off")
            self.toggle_switch.get_style_context().remove_class("on")
            for child in self.toggle_switch.get_children():
                child.get_style_context().add_class("off")
                child.get_style_context().remove_class("on")

        # Update device list
        self.update_device_list()

    def on_device_added(self, bluetooth, device, *args):
        """Handle device added"""
        self.update_device_list()

    def on_device_removed(self, bluetooth, device, *args):
        """Handle device removed"""
        self.update_device_list()

    def on_search_changed(self, entry, *args):
        """Handle search text changes"""
        # Filter devices based on search
        search_text = entry.get_text().lower()

        for child in self.device_list_box.get_children():
            if isinstance(child, Button):
                # Get device name from button
                box = child.get_child()
                if box:
                    for widget in box.get_children():
                        if isinstance(widget, Box):
                            for label in widget.get_children():
                                if isinstance(label, Label):
                                    device_name = label.get_text().lower()
                                    if search_text in device_name:
                                        child.show()
                                    else:
                                        child.hide()
                                    break


if __name__ == "__main__":
    # Create widget instance
    bluetooth_widget = BluetoothWidget()
    app = Application("bluetooth-menu", bluetooth_widget)
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/bluetooth/bluetooth.css")
    app.run()
