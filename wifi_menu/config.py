import operator
from collections.abc import Iterator
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.entry import Entry
from fabric.widgets.scrolledwindow import ScrolledWindow
from fabric.widgets.wayland import WaylandWindow as Window
from fabric.utils import idle_add, remove_handler, bulk_connect
import gi
gi.require_version('NM', '1.0')
from gi.repository import GLib, NM
import subprocess

class WifiMenu(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="top",
            anchor="top right",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="2px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )

        self._arranger_handler: int = 0
        self._scan_timeout = None

        # NetworkManager setup using gi.repository
        self.nm_client = NM.Client.new(None)

        # Get WiFi device
        self.wifi_device = None
        for device in self.nm_client.get_devices():
            if device.get_device_type() == NM.DeviceType.WIFI:
                self.wifi_device = device
                break

        if not self.wifi_device:
            print("No WiFi device found!")
            return

        # Layout Setup
        self.viewport = Box(spacing=0, orientation="v")
        self.search_entry = Entry(
            placeholder="Search Networks...",
            h_expand=True,
            notify_text=lambda entry, *_: self.arrange_viewport(entry.get_text()),
        )

        self.scrolled_window = ScrolledWindow(
            min_content_size=(300, 320),
            max_content_size=(420, 420),
            child=self.viewport,
        )

        # WiFi Toggle - create as a switch-like button
        self.wifi_toggle_box = Box(
            orientation="h",
            spacing=0,
            style_classes=["wifi-toggle-switch"],
            h_align="end",
        )
        self.wifi_toggle_indicator = Box(
            style_classes=["wifi-toggle-indicator"],
        )
        self.wifi_toggle_box.add(self.wifi_toggle_indicator)

        self.wifi_toggle_btn = Button(
            child=self.wifi_toggle_box,
            style_classes=["wifi-toggle-button"],
            h_align="end",
            on_clicked=lambda *_: self.toggle_wifi()
        )
        self.update_toggle_appearance()

        # Status label for connection messages
        self.status_label = Label(
            label="",
            h_expand=True,
            h_align="center",
            style="color: rgba(255, 255, 255, 0.6); font-size: 11px; padding: 4px;"
        )

        # Add Widgets
        self.add(
            Box(
                spacing=0,
                orientation="v",
                children=[
                    # Wi-Fi Header with toggle
                    Box(
                        spacing=0,
                        orientation="h",
                        style_classes=["wifi-header"],
                        children=[
                            Label(
                                label="Wi-Fi",
                                h_expand=True,
                                h_align="start",
                                style_classes=["wifi-header-label"]
                            ),
                            self.wifi_toggle_btn,
                        ],
                    ),
                    # Status message
                    self.status_label,
                    # Search Bar
                    self.search_entry,
                    # Network List
                    self.scrolled_window,
                    # Settings Button
                    Button(
                        label="Wi-Fi Settings...",
                        name="settings-button",
                        style_classes=["settings-button"],
                        h_align="center",
                        on_clicked=lambda *_: self.open_wifi_settings(),
                    ),
                ],
            )
        )

        self.add_keybinding("escape", lambda: self.application.quit())

        # Connect to NetworkManager signals for live updates
        self.nm_client.connect("notify::wireless-enabled", lambda *_: self.on_wifi_state_changed())
        if self.wifi_device:
            self.wifi_device.connect("notify::active-access-point", lambda *_: self.on_connection_changed())
            self.wifi_device.connect("access-point-added", lambda *_: self.on_access_points_changed())
            self.wifi_device.connect("access-point-removed", lambda *_: self.on_access_points_changed())

        # Initial scan and periodic refresh
        self.scan_networks()
        self.arrange_viewport()
        self.show_all()

        # Refresh networks every 10 seconds
        GLib.timeout_add_seconds(10, self.scan_networks)

        # Update UI more frequently (every 2 seconds)
        GLib.timeout_add_seconds(2, self.update_ui)

    def on_wifi_state_changed(self):
        """Called when WiFi is enabled/disabled"""
        self.update_toggle_appearance()
        GLib.timeout_add(100, self.arrange_viewport)

    def on_connection_changed(self):
        """Called when connection state changes"""
        GLib.timeout_add(100, self.arrange_viewport)

    def on_access_points_changed(self):
        """Called when access points are added/removed"""
        GLib.timeout_add(500, self.arrange_viewport)

    def update_ui(self):
        """Periodic UI update to catch any missed changes"""
        self.update_toggle_appearance()
        return True  # Keep the timeout running

    def get_wifi_enabled(self):
        """Check if WiFi is enabled"""
        try:
            return self.nm_client.wireless_get_enabled()
        except:
            return False

    def update_toggle_appearance(self):
        """Update the toggle button to look like a macOS switch"""
        wifi_on = self.get_wifi_enabled()
        if wifi_on:
            self.wifi_toggle_box.style_classes = ["wifi-toggle-switch", "on"]
            self.wifi_toggle_indicator.style_classes = ["wifi-toggle-indicator", "on"]
        else:
            self.wifi_toggle_box.style_classes = ["wifi-toggle-switch", "off"]
            self.wifi_toggle_indicator.style_classes = ["wifi-toggle-indicator", "off"]

    def toggle_wifi(self):
        """Toggle WiFi on/off"""
        try:
            current_state = self.nm_client.wireless_get_enabled()
            self.nm_client.wireless_set_enabled(not current_state)
            self.update_toggle_appearance()

            if not current_state:
                self.show_status("Wi-Fi enabled")
                GLib.timeout_add(500, self.scan_networks)
            else:
                self.show_status("Wi-Fi disabled")

            GLib.timeout_add(100, self.arrange_viewport)
        except Exception as e:
            self.show_status(f"Error: {str(e)}")
            print(f"Error toggling WiFi: {e}")

    def show_status(self, message):
        """Show a status message that fades after 3 seconds"""
        self.status_label.set_label(message)
        GLib.timeout_add_seconds(3, lambda: self.status_label.set_label(""))

    def scan_networks(self):
        """Request a network scan"""
        try:
            if self.wifi_device and self.get_wifi_enabled():
                self.wifi_device.request_scan_async(None, None, None)
        except Exception as e:
            print(f"Scan error: {e}")
        return True  # Keep the timeout running

    def get_networks(self):
        """Get all available WiFi networks"""
        if not self.wifi_device or not self.get_wifi_enabled():
            return []

        networks = []
        access_points = self.wifi_device.get_access_points()

        # Get active connection
        active_ap = self.wifi_device.get_active_access_point()

        seen_ssids = set()

        for ap in access_points:
            try:
                ssid_bytes = ap.get_ssid()
                if not ssid_bytes:
                    continue

                ssid_str = NM.utils_ssid_to_utf8(ssid_bytes.get_data())

                # Skip duplicates, keep the one with best signal
                if ssid_str in seen_ssids:
                    continue
                seen_ssids.add(ssid_str)

                # Calculate signal strength percentage
                strength = ap.get_strength()

                # Check if secured - simpler approach
                wpa_flags = ap.get_wpa_flags()
                rsn_flags = ap.get_rsn_flags()
                # A network is secured if it has any WPA or RSN security
                secured = bool(wpa_flags or rsn_flags)

                # Check if connected
                connected = (active_ap and ap.get_bssid() == active_ap.get_bssid())

                networks.append({
                    "name": ssid_str,
                    "strength": strength,
                    "secured": secured,
                    "connected": connected,
                    "ap": ap,
                    "bssid": ap.get_bssid(),
                })
            except Exception as e:
                print(f"Error processing AP: {e}")
                continue

        # Sort by connected first, then by signal strength
        networks.sort(key=lambda x: (not x["connected"], -x["strength"]))

        return networks

    def open_wifi_settings(self):
        """Open system WiFi settings"""
        try:
            # Try different settings applications
            commands = [
                ["nm-connection-editor"],
                ["gnome-control-center", "wifi"],
                ["kde-settings", "network"],
                ["xfce4-settings-manager", "--socket-id=0"],
            ]

            for cmd in commands:
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    print(f"Opened settings with: {' '.join(cmd)}")
                    return
                except FileNotFoundError:
                    continue

            print("Could not find network settings application")
            self.show_status("Could not open settings")
        except Exception as e:
            print(f"Error opening settings: {e}")
            self.show_status("Error opening settings")

    def arrange_viewport(self, query: str = ""):
        """Arrange the network list"""
        # Resetting viewport
        if self._arranger_handler:
            remove_handler(self._arranger_handler)
            self._arranger_handler = 0

        self.viewport.children = []

        if not self.get_wifi_enabled():
            self.viewport.add(Label(
                label="Wi-Fi is turned off",
                style="color: rgba(255, 255, 255, 0.5); padding: 20px;"
            ))
            return False

        # Get fresh network list
        all_networks = self.get_networks()

        # Separate connected and other networks
        connected_networks = [n for n in all_networks if n.get("connected", False)]
        other_networks = [n for n in all_networks if not n.get("connected", False)]

        # Filter based on query
        if query:
            connected_networks = [n for n in connected_networks if query.casefold() in n["name"].casefold()]
            other_networks = [n for n in other_networks if query.casefold() in n["name"].casefold()]

        # Add "Known Network" section
        if connected_networks:
            self.viewport.add(Label(
                label="KNOWN NETWORK",
                style_classes="section-header",
                h_align="start"
            ))
            for network in connected_networks:
                self.viewport.add(self.bake_network_slot(network))

        # Add "Other Networks" section
        if other_networks:
            self.viewport.add(Label(
                label="OTHER NETWORKS",
                style_classes="section-header",
                h_align="start"
            ))

            for network in other_networks:
                self.viewport.add(self.bake_network_slot(network))

        if not connected_networks and not other_networks:
            self.viewport.add(Label(
                label="No networks found" if not query else "No matching networks",
                style="color: rgba(255, 255, 255, 0.5); padding: 20px;"
            ))

        self.viewport.show_all()
        return False

    def bake_network_slot(self, network: dict) -> Button:
        """Create a network list item button"""
        # Choose icon based on signal strength
        if network["strength"] > 75:
            icon = "network-wireless-signal-excellent-symbolic"
        elif network["strength"] > 50:
            icon = "network-wireless-signal-good-symbolic"
        elif network["strength"] > 25:
            icon = "network-wireless-signal-ok-symbolic"
        else:
            icon = "network-wireless-signal-weak-symbolic"

        children = [
            Image(
                icon_name=icon,
                h_align="start",
                size=20,
                style_classes="network-icon"
            ),
            Label(
                label=network['name'],
                v_align="center",
                h_align="start",
                h_expand=True,
                style_classes=["network-label", "connected"] if network.get("connected") else ["network-label"]
            ),
        ]

        # Add lock icon for secured networks
        if network.get("secured"):
            children.append(Image(
                icon_name="system-lock-screen-symbolic",
                size=14,
                style_classes="lock-icon"
            ))

        # Add checkmark for connected network
        if network.get("connected"):
            children.append(Image(
                icon_name="emblem-ok-symbolic",
                size=14,
                style="color: #007AFF;"
            ))

        security_info = f"Secured" if network.get("secured") else "Open"
        tooltip = f"Signal: {network['strength']}%\n{security_info}\nBSSID: {network['bssid']}"

        return Button(
            child=Box(
                orientation="h",
                spacing=12,
                style_classes="network-item",
                children=children,
            ),
            style_classes=["network-button", "connected"] if network.get("connected") else ["network-button"],
            tooltip_text=tooltip,
            on_clicked=lambda *_, net=network: self.connect_to_network(net),
        )

    def connect_to_network(self, network: dict):
        """Connect to a WiFi network"""
        if network.get("connected"):
            self.show_status(f"Already connected to {network['name']}")
            return

        self.show_status(f"Connecting to {network['name']}...")

        # Check if we have a saved connection for this network
        connections = self.nm_client.get_connections()
        saved_connection = None

        for conn in connections:
            try:
                settings = conn.get_setting_wireless()
                if settings:
                    ssid_bytes = settings.get_ssid()
                    if ssid_bytes:
                        ssid_str = NM.utils_ssid_to_utf8(ssid_bytes.get_data())
                        if ssid_str == network['name']:
                            saved_connection = conn
                            break
            except:
                continue

        if saved_connection:
            # Activate existing connection
            def activate_callback(client, result, user_data):
                try:
                    active_conn = client.activate_connection_finish(result)
                    if active_conn:
                        self.show_status(f"Connected to {network['name']}")
                        GLib.timeout_add(500, self.arrange_viewport)
                except Exception as e:
                    error_msg = str(e)
                    self.show_status(f"Connection failed")
                    print(f"Activation error: {error_msg}")

            self.nm_client.activate_connection_async(
                saved_connection,
                self.wifi_device,
                None,
                None,
                activate_callback,
                None
            )
        else:
            # Need to create new connection - prompt for password if secured
            if network.get("secured"):
                self.prompt_for_password(network)
            else:
                self.create_and_connect(network, None)

    def prompt_for_password(self, network: dict):
        """Prompt for network password"""
        dialog_box = Box(
            orientation="v",
            spacing=8,
            style_classes=["password-dialog"],
        )

        password_entry = Entry(
            placeholder=f"Password for {network['name']}",
            visibility=False,
            h_expand=True,
        )

        # Handle Enter key in password entry
        def on_activate(entry):
            password = entry.get_text()
            self.connect_with_password(network, password, dialog_box)

        password_entry.connect("activate", on_activate)

        button_box = Box(
            orientation="h",
            spacing=8,
            h_align="end",
            children=[
                Button(
                    label="Cancel",
                    on_clicked=lambda *_: self.close_password_dialog(dialog_box)
                ),
                Button(
                    label="Connect",
                    style_classes=["connect-button"],
                    on_clicked=lambda *_: self.connect_with_password(
                        network, password_entry.get_text(), dialog_box
                    )
                ),
            ]
        )

        dialog_box.add(Label(
            label=f"Enter password for\n{network['name']}",
            style_classes=["dialog-title"]
        ))
        dialog_box.add(password_entry)
        dialog_box.add(button_box)

        self.viewport.add(dialog_box)
        self.viewport.show_all()
        password_entry.grab_focus()

    def close_password_dialog(self, dialog_box):
        """Close password dialog"""
        self.viewport.remove(dialog_box)

    def connect_with_password(self, network: dict, password: str, dialog_box):
        """Connect to network with password"""
        self.close_password_dialog(dialog_box)

        if not password:
            self.show_status("Password required")
            return

        security_type = network.get("security_type", "wpa-psk")
        self.create_and_connect(network, password, security_type)

    def connect_with_enterprise(self, network: dict, username: str, password: str, dialog_box):
        """Connect to enterprise network"""
        self.close_password_dialog(dialog_box)

        if not username or not password:
            self.show_status("Username and password required")
            return

        self.create_and_connect(network, password, "enterprise", username=username)

    def create_and_connect(self, network: dict, password: str = None, security_type: str = "open", username: str = None):
        """Create a new connection and connect"""
        try:
            # Create connection using NM.SimpleConnection
            connection = NM.SimpleConnection.new()

            # Connection settings
            s_con = NM.SettingConnection.new()
            s_con.set_property(NM.SETTING_CONNECTION_ID, network['name'])
            s_con.set_property(NM.SETTING_CONNECTION_UUID, NM.utils_uuid_generate())
            s_con.set_property(NM.SETTING_CONNECTION_TYPE, "802-11-wireless")
            s_con.set_property(NM.SETTING_CONNECTION_AUTOCONNECT, True)

            # Wireless settings
            s_wifi = NM.SettingWireless.new()
            ssid = GLib.Bytes.new(network['name'].encode('utf-8'))
            s_wifi.set_property(NM.SETTING_WIRELESS_SSID, ssid)
            s_wifi.set_property(NM.SETTING_WIRELESS_MODE, "infrastructure")

            # Add settings
            connection.add_setting(s_con)
            connection.add_setting(s_wifi)

            # Security settings based on type
            if security_type == "wpa-psk" and password:
                s_wsec = NM.SettingWirelessSecurity.new()
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, "wpa-psk")
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_PSK, password)
                connection.add_setting(s_wsec)

            elif security_type == "wep" and password:
                s_wsec = NM.SettingWirelessSecurity.new()
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, "none")
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_WEP_KEY0, password)
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_WEP_KEY_TYPE, NM.WepKeyType.PASSPHRASE)
                connection.add_setting(s_wsec)

            elif security_type == "enterprise" and username and password:
                # Wireless security for 802.1X
                s_wsec = NM.SettingWirelessSecurity.new()
                s_wsec.set_property(NM.SETTING_WIRELESS_SECURITY_KEY_MGMT, "wpa-eap")
                connection.add_setting(s_wsec)

                # 802.1X settings for PEAP/MSCHAPv2
                s_8021x = NM.Setting8021x.new()
                s_8021x.add_eap_method("peap")
                s_8021x.set_property(NM.SETTING_802_1X_IDENTITY, username)
                s_8021x.set_property(NM.SETTING_802_1X_PASSWORD, password)
                s_8021x.set_property(NM.SETTING_802_1X_PHASE2_AUTH, "mschapv2")
                connection.add_setting(s_8021x)

            # IPv4 settings
            s_ip4 = NM.SettingIP4Config.new()
            s_ip4.set_property(NM.SETTING_IP_CONFIG_METHOD, "auto")
            connection.add_setting(s_ip4)

            # IPv6 settings
            s_ip6 = NM.SettingIP6Config.new()
            s_ip6.set_property(NM.SETTING_IP_CONFIG_METHOD, "auto")
            connection.add_setting(s_ip6)

            # Callback for connection
            def add_and_activate_callback(client, result, user_data):
                try:
                    active_conn = client.add_and_activate_connection_finish(result)
                    if active_conn:
                        self.show_status(f"Connected to {network['name']}")
                        GLib.timeout_add(500, self.arrange_viewport)
                    else:
                        self.show_status(f"Connection failed")
                except Exception as e:
                    error_msg = str(e)
                    if "802-1x" in error_msg.lower() or "secrets" in error_msg.lower():
                        self.show_status("Authentication failed")
                    else:
                        self.show_status(f"Connection failed")
                    print(f"Connection error: {error_msg}")

            # Add and activate
            self.nm_client.add_and_activate_connection_async(
                connection,
                self.wifi_device,
                network['ap'].get_path(),
                None,
                add_and_activate_callback,
                None
            )

        except Exception as e:
            self.show_status(f"Failed: {str(e)}")
            print(f"Connection error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    wifi_menu = WifiMenu()
    app = Application("wifi-menu", wifi_menu)
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/wifi_menu/wifi_menu.css")
    app.run()
