#!/usr/bin/env python3
"""
Bluetooth Control Widget for Fabric
Displays bluetooth status and allows connecting/disconnecting devices
"""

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
from gi.repository import Gtk, GLib


class BluetoothWidget(Window):
    def __init__(self):
        super().__init__(
            layer="top",
            anchor="top right",
            exclusivity="none",
            margin="2px 12px 0px 0px",
            keyboard_mode="on-demand",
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
        self.is_discovering = False
        self.discovery_timeout = None
        self.show_all()

        # Connect to bluetooth signals
        self.bluetooth.connect("changed", self.on_bluetooth_changed)
        self.bluetooth.connect("device-added", self.on_device_added)
        self.bluetooth.connect("device-removed", self.on_device_removed)

        # Start discovery immediately
        self.start_discovery()

    def build_ui(self):
        """Build the UI components"""
        return [
            self.build_header(),
            self.build_discover_button(),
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

    def build_discover_button(self):
        """Build discover/scan button"""
        discover_box = Box(
            orientation="horizontal",
            style="padding: 8px 16px;",
        )

        self.discover_button = Button(
            style_classes="discover-button",
            h_expand=True,
            on_clicked=self.toggle_discovery,
        )

        discover_content = Box(
            orientation="horizontal",
            spacing=8,
            h_align="center",
        )

        self.discover_icon = Image(
            icon_name="view-refresh-symbolic",
            pixel_size=16,
            style_classes="discover-icon",
        )

        self.discover_label = Label(
            label="Stop Discovery",
            style_classes="discover-label",
        )

        discover_content.add(self.discover_icon)
        discover_content.add(self.discover_label)
        self.discover_button.add(discover_content)
        discover_box.add(self.discover_button)

        return discover_box

    def build_search(self):
        """Build search entry"""
        search_entry = Entry(
            placeholder="Search Devices...",
            h_expand=True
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
            # Separate connected, paired and available devices
            connected_devices = [d for d in devices if getattr(d, 'connected', False)]
            paired_devices = [d for d in devices if getattr(d, 'paired', False) and not getattr(d, 'connected', False)]
            available_devices = [d for d in devices if not getattr(d, 'paired', False)]

            if connected_devices:
                header = Label(
                    label="CONNECTED DEVICES",
                    style_classes="section-header",
                    h_align="start",
                )
                self.device_list_box.add(header)

                for device in connected_devices:
                    self.device_list_box.add(self.create_device_item(device))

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

        # Device name with battery if connected
        if is_connected and battery_percentage >= 0:
            name_label_text = f"{device_name} • {int(battery_percentage)}%"
        else:
            name_label_text = device_name

        device_label = Label(
            label=name_label_text,
            style_classes=["device-label", "connected" if is_connected else ""],
            h_align="start",
        )

        # Device status
        status_text = "Connected" if is_connected else ("Paired" if is_paired else "Available")
        device_status = Label(
            label=status_text,
            style_classes="device-status",
            h_align="start",
        )

        info_box.add(device_label)
        info_box.add(device_status)

        # Right side indicators
        right_box = Box(
            orientation="horizontal",
            spacing=8,
        )

        # Battery icon if connected and has battery info
        if is_connected and battery_percentage >= 0:
            battery_icon_name = self.get_battery_icon(battery_percentage)
            battery_icon = Image(
                icon_name=battery_icon_name,
                pixel_size=16,
                style_classes="battery-icon",
            )
            right_box.add(battery_icon)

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

    def get_battery_icon(self, percentage):
        """Get appropriate battery icon based on percentage"""
        if percentage >= 90:
            return "battery-level-100-symbolic"
        elif percentage >= 70:
            return "battery-level-90-symbolic"
        elif percentage >= 50:
            return "battery-level-70-symbolic"
        elif percentage >= 30:
            return "battery-level-50-symbolic"
        elif percentage >= 10:
            return "battery-level-30-symbolic"
        else:
            return "battery-level-10-symbolic"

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

    def build_settings_button(self):
        """Build settings button at bottom"""
        settings_button = Button(
            label="Bluetooth Settings...",
            style_classes="settings-button",
            h_align="center",
            on_clicked=lambda *_: self.open_settings(),
        )
        return settings_button

    def open_settings(self):
        """Open bluetooth settings"""
        import subprocess
        subprocess.Popen(["blueman-manager"])
        self.application.quit()

    def toggle_bluetooth(self, *args):
        """Toggle bluetooth on/off"""
        if self.bluetooth.get_powered():
            self.bluetooth.set_powered(False)
        else:
            self.bluetooth.set_powered(True)

    def start_discovery(self):
        """Start device discovery"""
        if not self.is_discovering:
            self.bluetooth.scan()
            self.is_discovering = True
            self.discover_label.set_text("Stop Discovery")
            self.discover_button.get_style_context().add_class("discovering")

            # Refresh device list periodically during discovery
            if self.discovery_timeout:
                GLib.source_remove(self.discovery_timeout)

            def refresh_devices():
                if self.is_discovering:
                    self.update_device_list()
                    return True  # Continue timeout
                return False  # Stop timeout

            # Refresh every 2 seconds during discovery
            self.discovery_timeout = GLib.timeout_add(2000, refresh_devices)

    def stop_discovery(self):
        """Stop device discovery"""
        if self.is_discovering:
            self.bluetooth.toggle_scan()
            self.is_discovering = False
            self.discover_label.set_text("Discover Devices")
            self.discover_button.get_style_context().remove_class("discovering")

            if self.discovery_timeout:
                GLib.source_remove(self.discovery_timeout)
                self.discovery_timeout = None

    def toggle_discovery(self, *args):
        """Toggle device discovery/scanning"""
        if self.is_discovering:
            self.stop_discovery()
        else:
            self.start_discovery()

    def toggle_device_connection(self, device):
        """Toggle device connection"""
        is_connected = getattr(device, 'connected', False)
        is_paired = getattr(device, 'paired', False)

        if is_connected:
            device.connected = False
        elif is_paired:
            device.connected = True
        else:
            # Pair first
            device.paired = True

    def on_bluetooth_changed(self, bluetooth, *args):
        """Handle bluetooth state changes"""
        # Update toggle switch
        is_powered = self.bluetooth.get_powered()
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

    def on_device_added(self, bluetooth, address, *args):
        """Handle device added"""
        self.update_device_list()

    def on_device_removed(self, bluetooth, address, *args):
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

    # Create application
    app = Application("bluetooth-menu", bluetooth_widget)

    # Load CSS
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/bluetooth/bluetooth.css")

    # Run
    app.run()
