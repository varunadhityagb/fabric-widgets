"""
Popup Center - Calendar, Notifications History, Media Controls
Toggle with script or keybind
"""
import subprocess
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.wayland import WaylandWindow as Window
from fabric.widgets.scrolledwindow import ScrolledWindow
from fabric.notifications import Notifications, Notification
from gi.repository import GLib
import datetime
import calendar
import os

class NotificationHistoryWidget(Box):
    """Single notification in history"""
    def __init__(self, notification: Notification, on_clear=None, **kwargs):
        super().__init__(
            orientation="h",
            spacing=12,
            style_classes=["history-notification"],
            **kwargs,
        )
        
        # Icon
        if notification.app_icon:
            self.add(Image(
                icon_name=notification.app_icon,
                size=32,
                style_classes=["history-icon"],
            ))
        
        # Content
        content = Box(
            orientation="v",
            spacing=2,
            h_expand=True,
            children=[
                Label(
                    label=notification.summary or "Notification",
                    ellipsization="end",
                    h_align="start",
                    style_classes=["history-summary"],
                ),
                Label(
                    label=notification.body or "",
                    ellipsization="end",
                    h_align="start",
                    style_classes=["history-body"],
                ) if notification.body else None,
            ],
        )
        self.add(content)
        
        # Clear button
        clear_btn = Button(
            child=Image(icon_name="edit-delete-symbolic", size=16),
            style_classes=["history-clear"],
            on_clicked=lambda *_: on_clear() if on_clear else None,
        )
        self.add(clear_btn)


class PopupCenter(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="overlay",
            anchor="right top",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="8px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )
        
        # State
        now = datetime.datetime.now()
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day
        
        # Get notification service
        self.notif_service = Notifications()
        self.notification_widgets = []
        
        # Main container
        main_box = Box(
            spacing=12,
            orientation="v",
            style_classes=["popup-center"],
            size=(380, -1),
        )
        
        # Header with DND toggle
        header = Box(
            orientation="h",
            spacing=12,
            style_classes=["popup-header"],
            children=[
                Label(
                    label="Control Center",
                    style_classes=["popup-title"],
                    h_expand=True,
                    h_align="start",
                ),
                Button(
                    child=Image(icon_name="notification-symbolic", size=20),
                    style_classes=["dnd-toggle"],
                    on_clicked=lambda *_: self.toggle_dnd(),
                    tooltip_text="Toggle Do Not Disturb",
                ),
            ],
        )
        main_box.add(header)
        
        # Calendar Card
        self.calendar_card = self.build_calendar_card()
        main_box.add(self.calendar_card)
        
        # Notifications Card
        self.notifications_card = self.build_notifications_card()
        main_box.add(self.notifications_card)
        
        # Media Card
        self.media_card = self.build_media_card()
        main_box.add(self.media_card)
        
        self.add(main_box)
        
        # Keybindings
        self.add_keybinding("escape", lambda: self.toggle_visibility())
        
        self.show_all()
        
        # Update timers
        GLib.timeout_add_seconds(2, self.update_media)
        GLib.timeout_add_seconds(60, self.update_date)
        GLib.timeout_add_seconds(5, self.update_notifications)
    
    def toggle_visibility(self):
        """Toggle popup visibility"""
        self.set_visible(not self.get_visible())
    
    def toggle_dnd(self):
        """Toggle Do Not Disturb"""
        subprocess.Popen(["bash", os.path.expanduser("~/dotfiles/.config/hypr/scripts/toggle_dnd.sh")])
    
    # ==================== CALENDAR ====================
    
    def build_calendar_card(self):
        """Build calendar card"""
        now = datetime.datetime.now()
        
        card = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "calendar-card"],
        )
        
        # Header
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
        
        # Calendar weeks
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
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self.update_calendar_display()
    
    def next_month(self):
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self.update_calendar_display()
    
    def update_calendar_display(self):
        date = datetime.datetime(self.current_year, self.current_month, 1)
        self.month_label.set_label(date.strftime("%B %Y"))
        self.build_calendar()
    
    def update_date(self):
        now = datetime.datetime.now()
        old_day = self.today
        
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day
        
        self.date_label.set_label(now.strftime("%A, %B %d"))
        
        if old_day != self.today:
            self.month_label.set_label(now.strftime("%B %Y"))
            self.build_calendar()
        
        return True
    
    # ==================== NOTIFICATIONS ====================
    
    def build_notifications_card(self):
        """Build notifications history card"""
        card = Box(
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
                    label="Notifications",
                    style_classes=["card-title"],
                    h_expand=True,
                    h_align="start",
                ),
                Button(
                    child=Label(label="Clear All", style_classes=["clear-all-text"]),
                    style_classes=["clear-all-button"],
                    on_clicked=lambda *_: self.clear_all_notifications(),
                ),
            ],
        )
        
        # Scrolled window for notifications
        self.notifications_scroll = ScrolledWindow(
            min_content_height=100,
            max_content_height=300,
        )
        
        self.notifications_container = Box(
            orientation="v",
            spacing=8,
            style_classes=["notifications-list"],
        )
        
        self.notifications_scroll.add(self.notifications_container)
        
        card.add(header)
        card.add(self.notifications_scroll)
        
        # Initial load
        self.load_notifications()
        
        return card
    
    def load_notifications(self):
        """Load notification history"""
        # Clear existing
        for widget in self.notification_widgets:
            self.notifications_container.remove(widget)
        self.notification_widgets.clear()
        
        # Get notifications
        notifications = self.notif_service.notifications
        
        if not notifications:
            no_notif = Label(
                label="No notifications",
                style_classes=["no-notifications"],
            )
            self.notifications_container.add(no_notif)
            self.notification_widgets.append(no_notif)
        else:
            for notif in reversed(list(notifications.values())[-10:]):  # Last 10
                widget = NotificationHistoryWidget(
                    notif,
                    on_clear=lambda n=notif: self.clear_notification(n),
                )
                self.notifications_container.add(widget)
                self.notification_widgets.append(widget)
        
        self.notifications_container.show_all()
    
    def clear_notification(self, notification):
        """Clear single notification"""
        notification.close()
        GLib.timeout_add(100, self.load_notifications)
    
    def clear_all_notifications(self):
        """Clear all notifications"""
        for notif in list(self.notif_service.notifications.values()):
            notif.close()
        GLib.timeout_add(100, self.load_notifications)
    
    def update_notifications(self):
        """Periodic update of notifications"""
        self.load_notifications()
        return True
    
    # ==================== MEDIA ====================
    
    def build_media_card(self):
        """Build media card"""
        card = Box(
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
            ],
        )
        
        card.add(header)
        
        # Media content container
        self.media_container = Box(
            orientation="v",
            spacing=12,
            style_classes=["media-content"],
        )
        
        self.update_media_content()
        card.add(self.media_container)
        
        return card
    
    def get_media_info(self):
        """Get media info via playerctl"""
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
            
            # Get metadata
            for key, cmd in [
                ('title', 'title'),
                ('artist', 'artist'),
                ('album', 'album'),
            ]:
                result = subprocess.run(
                    ["playerctl", "metadata", cmd],
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                metadata[key] = result.stdout.strip() if result.returncode == 0 else ""
            
            metadata['art_url'] = "/tmp/cover.jpeg"
            
            return {
                'playing': True,
                'status': status,
                'metadata': metadata
            }
        except:
            return {'playing': False}
    
    def update_media_content(self):
        """Update media content"""
        # Clear existing
        for child in self.media_container.get_children():
            self.media_container.remove(child)
        
        media_info = self.get_media_info()
        
        if not media_info['playing']:
            self.media_container.add(Label(
                label="No media playing",
                style_classes=["no-media"],
            ))
        else:
            metadata = media_info['metadata']
            status = media_info['status']
            
            # Album art and info
            info_box = Box(
                orientation="h",
                spacing=12,
            )
            
            # Album art
            art_box = Box(style_classes=["album-art"])
            try:
                art_box.add(Image(
                    image_file="/tmp/cover.jpeg",
                    size=80,
                    style_classes=["album-art-image"],
                ))
            except:
                art_box.add(Image(
                    icon_name="multimedia-player-symbolic",
                    size=48,
                    style_classes=["album-art-icon"],
                ))
            
            info_box.add(art_box)
            
            # Track info
            track_info = Box(
                orientation="v",
                spacing=2,
                v_align="center",
                children=[
                    Label(
                        label=metadata['title'][:40] or "Unknown",
                        ellipsization="end",
                        h_align="start",
                        style_classes=["track-title"],
                    ),
                    Label(
                        label=metadata['artist'][:35] or "Unknown Artist",
                        ellipsization="end",
                        h_align="start",
                        style_classes=["track-artist"],
                    ),
                ],
            )
            
            if metadata.get('album'):
                track_info.add(Label(
                    label=metadata['album'][:35],
                    ellipsization="end",
                    h_align="start",
                    style_classes=["track-album"],
                ))
            
            info_box.add(track_info)
            self.media_container.add(info_box)
            
            # Controls
            controls = Box(
                orientation="h",
                spacing=12,
                h_align="center",
                style_classes=["media-controls"],
            )
            
            controls.add(Button(
                child=Image(icon_name="media-skip-backward-symbolic", size=20),
                style_classes=["media-button"],
                on_clicked=lambda *_: subprocess.run(["playerctl", "previous"]),
            ))
            
            play_icon = "media-playback-pause-symbolic" if status == "Playing" else "media-playback-start-symbolic"
            controls.add(Button(
                child=Image(icon_name=play_icon, size=28),
                style_classes=["media-button", "play-button"],
                on_clicked=lambda *_: subprocess.run(["playerctl", "play-pause"]),
            ))
            
            controls.add(Button(
                child=Image(icon_name="media-skip-forward-symbolic", size=20),
                style_classes=["media-button"],
                on_clicked=lambda *_: subprocess.run(["playerctl", "next"]),
            ))
            
            self.media_container.add(controls)
        
        self.media_container.show_all()
    
    def update_media(self):
        """Periodic media update"""
        self.update_media_content()
        return True


if __name__ == "__main__":
    popup = PopupCenter()
    app = Application("popup-center", popup)
    # Load CSS
    css_path = os.path.expanduser("~/Syncthing/widgets/calender_media/notification_center.css")
    if os.path.exists(css_path):
        app.set_stylesheet_from_file(css_path)
    app.run()
