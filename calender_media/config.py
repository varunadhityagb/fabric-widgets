#!/usr/bin/env python3
"""
Notification Center Widget
Displays calendar, media player, and notification history with DND toggle
"""

import subprocess
import json
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.scrolledwindow import ScrolledWindow
from fabric.widgets.wayland import WaylandWindow as Window
from gi.repository import GLib
import datetime
import calendar
import os
from pathlib import Path

# Storage paths
CACHE_DIR = Path.home() / ".cache" / "fabric-notifications"
NOTIFICATIONS_FILE = CACHE_DIR / "notifications.json"
DND_FILE = CACHE_DIR / "dnd"

class NotificationCenter(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="top",
            anchor="right top",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="70px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )

        # Album art script path
        self.album_art_script = "/home/varunadhityagb/dotfiles/.config/hypr/scripts/album_art.sh"

        # Get current date/time
        now = datetime.datetime.now()
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day

        # Main scrollable container
        self.main_viewport = Box(
            spacing=12,
            orientation="v",
            style_classes=["notification-center"],
        )

        main_scroll = ScrolledWindow(
            min_content_size=(360, 400),
            max_content_size=(360, 800),
            child=self.main_viewport,
        )

        # Build header with DND
        self.header = self.build_header()

        # Build all cards
        self.calendar_card = self.build_calendar_card(now)
        self.media_card = self.build_media_card()
        self.notifications_card = self.build_notifications_card()

        # Add to viewport
        self.main_viewport.add(self.calendar_card)
        self.main_viewport.add(self.media_card)
        self.main_viewport.add(self.notifications_card)

        # Main container
        self.add(
            Box(
                spacing=0,
                orientation="v",
                children=[
                    self.header,
                    main_scroll,
                ],
            )
        )

        self.add_keybinding("escape", lambda: self.set_visible(False))
        self.show_all()

        # Update timers
        GLib.timeout_add_seconds(2, self.update_media)
        GLib.timeout_add_seconds(60, self.update_date)
        GLib.timeout_add_seconds(5, self.update_notifications)

        # Watch for visibility changes
        self.connect("notify::visible", self.on_visibility_changed)

    def build_header(self):
        """Build header with DND toggle"""
        header = Box(
            orientation="h",
            spacing=12,
            style_classes=["notification-header"],
        )

        header_label = Label(
            label="Notifications",
            style_classes=["notification-header-label"],
            h_expand=True,
            h_align="start",
        )

        # DND toggle
        dnd_enabled = DND_FILE.exists()

        dnd_toggle_btn = Button(
            style_classes=["dnd-toggle-button"],
            on_clicked=self.toggle_dnd,
        )

        dnd_toggle_box = Box(
            style_classes=["dnd-toggle-switch", "on" if dnd_enabled else "off"],
            children=[
                Box(style_classes=["dnd-toggle-indicator", "on" if dnd_enabled else "off"])
            ]
        )
        dnd_toggle_btn.add(dnd_toggle_box)
        self.dnd_toggle_box = dnd_toggle_box

        dnd_label = Label(
            label="DND",
            style_classes=["dnd-label"],
        )

        # Clear all button
        clear_btn = Button(
            child=Image(icon_name="edit-clear-all-symbolic", size=16),
            style_classes=["clear-button"],
            on_clicked=lambda *_: self.clear_notifications(),
            tooltip_text="Clear all notifications",
        )

        header.add(header_label)
        header.add(dnd_label)
        header.add(dnd_toggle_btn)
        header.add(clear_btn)

        return header

    def toggle_dnd(self, *args):
        """Toggle DND state"""
        if DND_FILE.exists():
            DND_FILE.unlink()
            self.dnd_toggle_box.style_classes = ["dnd-toggle-switch", "off"]
            for child in self.dnd_toggle_box.get_children():
                child.style_classes = ["dnd-toggle-indicator", "off"]
        else:
            DND_FILE.touch()
            self.dnd_toggle_box.style_classes = ["dnd-toggle-switch", "on"]
            for child in self.dnd_toggle_box.get_children():
                child.style_classes = ["dnd-toggle-indicator", "on"]

    def build_calendar_card(self, now):
        """Build calendar card"""
        card = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "calendar-card"],
        )

        # Header with navigation
        header = Box(
            orientation="h",
            spacing=8,
            style_classes=["card-header"],
        )

        prev_btn = Button(
            child=Image(icon_name="go-previous-symbolic", size=16),
            style_classes=["calendar-nav-button"],
            on_clicked=lambda *_: self.prev_month(),
        )

        self.month_label = Label(
            label=now.strftime("%B %Y"),
            style_classes=["card-title"],
            h_expand=True,
            h_align="center",
        )

        next_btn = Button(
            child=Image(icon_name="go-next-symbolic", size=16),
            style_classes=["calendar-nav-button"],
            on_clicked=lambda *_: self.next_month(),
        )

        header.add(prev_btn)
        header.add(self.month_label)
        header.add(next_btn)

        # Calendar grid
        self.calendar_grid_container = Box(
            orientation="v",
            spacing=0,
            style_classes=["calendar-container"],
        )
        self.build_calendar()

        # Date display
        self.date_label = Label(
            label=now.strftime("%A, %B %d"),
            style_classes=["date-label"],
            h_align="center",
        )

        card.add(header)
        card.add(self.calendar_grid_container)
        card.add(self.date_label)

        return card

    def build_calendar(self):
        """Build calendar grid"""
        for child in self.calendar_grid_container.get_children():
            self.calendar_grid_container.remove(child)

        # Day headers
        day_header_box = Box(
            orientation="h",
            spacing=0,
            style_classes=["calendar-day-headers"],
            h_expand=True,
        )

        for day_name in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
            day_header_box.add(Label(
                label=day_name,
                style_classes=["calendar-day-header"],
                h_expand=True,
                h_align="center",
            ))

        self.calendar_grid_container.add(day_header_box)

        # Calendar days
        cal = calendar.monthcalendar(self.current_year, self.current_month)
        now = datetime.datetime.now()

        for week in cal:
            week_box = Box(
                orientation="h",
                spacing=0,
                style_classes=["calendar-week"],
                h_expand=True,
            )

            for day in week:
                if day == 0:
                    day_label = Label(
                        label="",
                        style_classes=["calendar-day", "calendar-day-empty"],
                        h_expand=True,
                        h_align="center",
                    )
                else:
                    is_today = (day == now.day and
                               self.current_month == now.month and
                               self.current_year == now.year)

                    classes = ["calendar-day"]
                    if is_today:
                        classes.append("calendar-day-today")

                    day_label = Label(
                        label=str(day),
                        style_classes=classes,
                        h_expand=True,
                        h_align="center",
                    )

                week_box.add(day_label)

            self.calendar_grid_container.add(week_box)

        self.calendar_grid_container.show_all()

    def prev_month(self):
        """Previous month"""
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self.update_calendar_display()

    def next_month(self):
        """Next month"""
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self.update_calendar_display()

    def update_calendar_display(self):
        """Update calendar after navigation"""
        date = datetime.datetime(self.current_year, self.current_month, 1)
        self.month_label.set_label(date.strftime("%B %Y"))
        self.build_calendar()

    def update_date(self):
        """Update date label"""
        now = datetime.datetime.now()
        self.date_label.set_label(now.strftime("%A, %B %d"))

        if now.day != self.today:
            self.today = now.day
            self.current_year = now.year
            self.current_month = now.month
            self.month_label.set_label(now.strftime("%B %Y"))
            self.build_calendar()

        return True

    def build_media_card(self):
        """Build media player card"""
        self.media_card_widget = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "media-card"],
        )

        # Header
        header = Box(
            orientation="h",
            spacing=8,
            style_classes=["card-header"],
            children=[
                Label(
                    label="Now Playing",
                    style_classes=["card-title"],
                    h_expand=True,
                    h_align="start",
                ),
            ]
        )

        self.media_card_widget.add(header)

        # Get initial media info
        self.update_album_art()
        self.media_info = self.get_media_info()
        self.last_art_url = self.media_info.get('metadata', {}).get('art_url', '')

        if self.media_info['playing']:
            self.media_card_widget.add(self.create_media_content())
        else:
            self.media_card_widget.add(Label(
                label="No media playing",
                style_classes=["no-media"],
            ))

        return self.media_card_widget

    def on_visibility_changed(self, widget, param):
        """Update when visibility changes"""
        if self.get_visible():
            self.update_album_art()
            GLib.timeout_add(300, self.force_media_update)
            self.update_notifications_display()

    def force_media_update(self):
        """Force media update"""
        new_info = self.get_media_info()
        if new_info != self.media_info:
            self.media_info = new_info
            self.rebuild_media_card()
        return False

    def update_album_art(self):
        """Run album art script"""
        try:
            subprocess.Popen(
                ["bash", self.album_art_script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            print(f"Error running album art script: {e}")

    def get_media_info(self):
        """Get media player info"""
        try:
            status_result = subprocess.run(
                ["playerctl", "status"],
                capture_output=True,
                text=True,
                timeout=1
            )

            if status_result.returncode != 0:
                return {'playing': False}

            status = status_result.stdout.strip()
            metadata = {}

            for field, cmd in [
                ('title', 'title'),
                ('artist', 'artist'),
                ('album', 'album'),
                ('art_url', 'mpris:artUrl'),
            ]:
                result = subprocess.run(
                    ["playerctl", "metadata", cmd],
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                metadata[field] = result.stdout.strip() if result.returncode == 0 else ""

            return {
                'playing': True,
                'status': status,
                'metadata': metadata
            }
        except:
            return {'playing': False}

    def create_media_content(self):
        """Create media player content"""
        metadata = self.media_info['metadata']
        status = self.media_info['status']

        content = Box(orientation="v", spacing=12, style_classes=["media-content"])
        group = Box(orientation="h", spacing=20, style_classes=["media-content"])

        # Album art
        art_box = Box(style_classes=["album-art"], h_align="center")
        art_path = "/tmp/cover.jpeg"

        if os.path.exists(art_path) and os.path.getsize(art_path) > 0:
            try:
                art_box.add(Image(image_file=art_path, size=120, style_classes=["album-art-image"]))
            except:
                art_box.add(Image(icon_name="multimedia-player-symbolic", size=64, style_classes=["album-art-icon"]))
        else:
            art_box.add(Image(icon_name="multimedia-player-symbolic", size=64, style_classes=["album-art-icon"]))

        # Track info
        track_info = Box(
            orientation="v",
            spacing=4,
            v_align="center",
            children=[
                Label(label=metadata['title'][:50], style_classes=["track-title"], h_align="center"),
                Label(label=metadata['artist'][:40], style_classes=["track-artist"], h_align="center"),
            ]
        )

        if metadata['album']:
            track_info.add(Label(label=metadata['album'][:40], style_classes=["track-album"], h_align="center"))

        # Controls
        controls = Box(orientation="h", spacing=16, h_align="center", style_classes=["media-controls"])

        play_icon = "media-playback-pause-symbolic" if status == "Playing" else "media-playback-start-symbolic"

        controls.add(Button(
            child=Image(icon_name="media-skip-backward-symbolic", size=24),
            style_classes=["media-button"],
            on_clicked=lambda *_: self.media_previous(),
        ))
        controls.add(Button(
            child=Image(icon_name=play_icon, size=32),
            style_classes=["media-button", "play-button"],
            on_clicked=lambda *_: self.media_play_pause(),
        ))
        controls.add(Button(
            child=Image(icon_name="media-skip-forward-symbolic", size=24),
            style_classes=["media-button"],
            on_clicked=lambda *_: self.media_next(),
        ))

        group.add(art_box)
        group.add(track_info)
        content.add(group)
        content.add(controls)

        return content

    def media_play_pause(self):
        """Toggle play/pause"""
        try:
            subprocess.run(["playerctl", "play-pause"], timeout=1)
            GLib.timeout_add(200, self.update_media)
        except:
            pass

    def media_next(self):
        """Next track"""
        try:
            subprocess.run(["playerctl", "next"], timeout=1)
            self.update_album_art()
            GLib.timeout_add(500, self.update_media)
        except:
            pass

    def media_previous(self):
        """Previous track"""
        try:
            subprocess.run(["playerctl", "previous"], timeout=1)
            self.update_album_art()
            GLib.timeout_add(500, self.update_media)
        except:
            pass

    def update_media(self):
        """Update media info"""
        new_info = self.get_media_info()

        should_rebuild = False

        if new_info['playing'] != self.media_info['playing']:
            should_rebuild = True
        elif new_info['playing']:
            old_title = self.media_info['metadata'].get('title', '')
            new_title = new_info['metadata'].get('title', '')
            old_status = self.media_info.get('status', '')
            new_status = new_info.get('status', '')

            if old_title != new_title:
                self.update_album_art()
                should_rebuild = True
            elif old_status != new_status:
                should_rebuild = True

        if should_rebuild:
            self.media_info = new_info
            self.rebuild_media_card()

        return True

    def rebuild_media_card(self):
        """Rebuild media card"""
        children = self.media_card_widget.get_children()
        if len(children) > 1:
            self.media_card_widget.remove(children[1])

        if self.media_info['playing']:
            self.media_card_widget.add(self.create_media_content())
        else:
            self.media_card_widget.add(Label(
                label="No media playing",
                style_classes=["no-media"],
            ))

        self.media_card_widget.show_all()

    def build_notifications_card(self):
        """Build notifications list card"""
        self.notifications_card_widget = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "notifications-card"],
        )

        # Header
        header = Box(
            orientation="h",
            spacing=8,
            style_classes=["card-header"],
            children=[
                Label(
                    label="History",
                    style_classes=["card-title"],
                    h_expand=True,
                    h_align="start",
                ),
            ]
        )

        self.notifications_card_widget.add(header)

        # Scrollable notifications list
        self.notifications_viewport = Box(
            orientation="v",
            spacing=8,
        )

        notifications_scroll = ScrolledWindow(
            min_content_size=(340, 150),
            max_content_size=(340, 300),
            child=self.notifications_viewport,
        )

        self.notifications_card_widget.add(notifications_scroll)

        # Load initial notifications
        self.update_notifications_display()

        return self.notifications_card_widget

    def load_notifications(self):
        """Load notifications from file"""
        try:
            if NOTIFICATIONS_FILE.exists():
                with open(NOTIFICATIONS_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get('notifications', [])
        except Exception as e:
            print(f"Error loading notifications: {e}")
        return []

    def update_notifications_display(self):
        """Update notifications list display"""
        # Clear existing
        for child in self.notifications_viewport.get_children():
            self.notifications_viewport.remove(child)

        notifications = self.load_notifications()

        if not notifications:
            self.notifications_viewport.add(Label(
                label="No notifications",
                style_classes=["no-notifications"],
            ))
        else:
            for notif in notifications[:20]:  # Show last 20
                self.notifications_viewport.add(self.create_notification_item(notif))

        self.notifications_viewport.show_all()

    def create_notification_item(self, notif):
        """Create a notification list item"""
        item = Box(
            orientation="v",
            spacing=4,
            style_classes=["notification-item"],
        )

        # Header with app name and time
        header = Box(
            orientation="h",
            spacing=8,
        )

        # App icon
        if notif.get('app_icon'):
            try:
                header.add(Image(
                    icon_name=notif['app_icon'],
                    size=16,
                    style_classes=["notification-app-icon"],
                ))
            except:
                header.add(Image(
                    icon_name="dialog-information-symbolic",
                    size=16,
                    style_classes=["notification-app-icon"],
                ))

        # App name
        header.add(Label(
            label=notif.get('app_name', 'Unknown'),
            style_classes=["notification-app-name"],
            h_expand=True,
            h_align="start",
        ))

        # Timestamp
        try:
            timestamp = datetime.datetime.fromisoformat(notif['timestamp'])
            time_str = timestamp.strftime("%H:%M")
        except:
            time_str = ""

        header.add(Label(
            label=time_str,
            style_classes=["notification-time"],
        ))

        # Close button
        close_btn = Button(
            child=Image(icon_name="window-close-symbolic", size=12),
            style_classes=["notification-close"],
            on_clicked=lambda *_: self.remove_notification(notif['id']),
        )
        header.add(close_btn)

        # Summary
        summary = Label(
            label=notif.get('summary', ''),
            style_classes=["notification-summary"],
            h_align="start",
            wrap=True,
            max_width_chars=50,
        )

        # Body (if exists)
        body = None
        if notif.get('body'):
            body = Label(
                label=notif['body'][:100],  # Truncate long bodies
                style_classes=["notification-body"],
                h_align="start",
                wrap=True,
                max_width_chars=50,
            )

        item.add(header)
        item.add(summary)
        if body:
            item.add(body)

        return item

    def remove_notification(self, notif_id):
        """Remove a notification"""
        try:
            if NOTIFICATIONS_FILE.exists():
                with open(NOTIFICATIONS_FILE, 'r') as f:
                    data = json.load(f)

                notifications = data.get('notifications', [])
                notifications = [n for n in notifications if n['id'] != notif_id]

                data['notifications'] = notifications

                with open(NOTIFICATIONS_FILE, 'w') as f:
                    json.dump(data, f, indent=2)

                self.update_notifications_display()
        except Exception as e:
            print(f"Error removing notification: {e}")

    def update_notifications(self):
        """Periodic notification update"""
        self.update_notifications_display()
        return True

    def clear_notifications(self):
        """Clear all notifications"""
        try:
            if NOTIFICATIONS_FILE.exists():
                with open(NOTIFICATIONS_FILE, 'r') as f:
                    data = json.load(f)

                data['notifications'] = []

                with open(NOTIFICATIONS_FILE, 'w') as f:
                    json.dump(data, f, indent=2)

                self.update_notifications_display()
        except Exception as e:
            print(f"Error clearing notifications: {e}")


if __name__ == "__main__":
    notification_center = NotificationCenter()
    app = Application("notification-center", notification_center)
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/calender_media/notification_center.css")
    app.run()
