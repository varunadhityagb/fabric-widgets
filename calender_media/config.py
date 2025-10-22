import subprocess
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.wayland import WaylandWindow as Window
from gi.repository import GLib
import datetime
import calendar

class NotificationCenter(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="top",
            anchor="right top",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="0px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )
        
        # Get current date/time
        now = datetime.datetime.now()
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day
        
        print(f"Current date: {now.strftime('%A, %B %d, %Y')}")
        print(f"Year: {self.current_year}, Month: {self.current_month}, Day: {self.today}")
        
        # Calendar Card
        self.calendar_card = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "calendar-card"],
        )
        
        # Calendar header with navigation
        self.calendar_header = Box(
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
        
        self.calendar_header.add(prev_btn)
        self.calendar_header.add(self.month_label)
        self.calendar_header.add(next_btn)
        
        # Calendar grid container
        self.calendar_grid_container = Box(
            orientation="v",
            spacing=0,
            style_classes=["calendar-container"],
        )
        
        self.build_calendar()
        
        # Date display - use the same 'now' variable
        self.date_label = Label(
            label=now.strftime("%A, %B %d"),
            style_classes=["date-label"],
            h_align="center",
        )
        
        print(f"Date label text: {now.strftime('%A, %B %d')}")
        
        self.calendar_card.add(self.calendar_header)
        self.calendar_card.add(self.calendar_grid_container)
        self.calendar_card.add(self.date_label)
        
        # Media Card
        self.media_card = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "media-card"],
        )
        
        # Get media info
        self.media_info = self.get_media_info()
        
        # Media header
        media_header = Box(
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
        
        self.media_card.add(media_header)
        
        # Media content
        if self.media_info['playing']:
            self.media_content = self.create_media_content()
            self.media_card.add(self.media_content)
        else:
            no_media = Label(
                label="No media playing",
                style_classes=["no-media"],
            )
            self.media_card.add(no_media)
        
        # Main container with transparent background
        self.add(
            Box(
                spacing=12,
                orientation="v",
                style_classes=["notification-center"],
                children=[
                    self.calendar_card,
                    self.media_card,
                ],
            )
        )
        
        self.add_keybinding("escape", lambda: self.application.quit())
        self.show_all()
        
        # Update media info every 2 seconds
        GLib.timeout_add_seconds(2, self.update_media)
        
        # Update date display daily
        GLib.timeout_add_seconds(60, self.update_date)

    def update_date(self):
        """Update the current date"""
        now = datetime.datetime.now()
        old_day = self.today
        
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day
        
        # Update date label
        self.date_label.set_label(now.strftime("%A, %B %d"))
        
        # If day changed, rebuild calendar to update "today" highlight
        if old_day != self.today:
            self.month_label.set_label(now.strftime("%B %Y"))
            self.build_calendar()
        
        return True

    def build_calendar(self):
        """Build the calendar grid"""
        # Clear existing calendar
        for child in self.calendar_grid_container.get_children():
            self.calendar_grid_container.remove(child)
        
        # Day headers (Sun, Mon, Tue, etc.)
        day_header_box = Box(
            orientation="h",
            spacing=0,
            style_classes=["calendar-day-headers"],
            h_expand=True,
        )
        
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for day_name in day_names:
            day_label = Label(
                label=day_name,
                style_classes=["calendar-day-header"],
                h_expand=True,
                h_align="center",
            )
            day_header_box.add(day_label)
        
        self.calendar_grid_container.add(day_header_box)
        
        # Get calendar data
        cal = calendar.monthcalendar(self.current_year, self.current_month)
        
        # Get actual current date for comparison
        now = datetime.datetime.now()
        
        # Build weeks
        for week in cal:
            week_box = Box(
                orientation="h",
                spacing=0,
                style_classes=["calendar-week"],
                h_expand=True,
            )
            
            for day in week:
                if day == 0:
                    # Empty day
                    day_label = Label(
                        label="",
                        style_classes=["calendar-day", "calendar-day-empty"],
                        h_expand=True,
                        h_align="center",
                    )
                else:
                    # Check if it's today - use actual current date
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
        """Go to previous month"""
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        
        self.update_calendar_display()

    def next_month(self):
        """Go to next month"""
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        
        self.update_calendar_display()

    def update_calendar_display(self):
        """Update calendar display after navigation"""
        date = datetime.datetime(self.current_year, self.current_month, 1)
        self.month_label.set_label(date.strftime("%B %Y"))
        self.build_calendar()

    def get_media_info(self):
        """Get current media player information using playerctl"""
        try:
            # Get player status
            status_result = subprocess.run(
                ["playerctl", "status"],
                capture_output=True,
                text=True,
                timeout=1
            )
            
            if status_result.returncode != 0:
                return {'playing': False}
            
            status = status_result.stdout.strip()
            
            # Get metadata
            metadata = {}
            
            # Title
            title_result = subprocess.run(
                ["playerctl", "metadata", "title"],
                capture_output=True,
                text=True,
                timeout=1
            )
            metadata['title'] = title_result.stdout.strip() if title_result.returncode == 0 else "Unknown"
            
            # Artist
            artist_result = subprocess.run(
                ["playerctl", "metadata", "artist"],
                capture_output=True,
                text=True,
                timeout=1
            )
            metadata['artist'] = artist_result.stdout.strip() if artist_result.returncode == 0 else "Unknown Artist"
            
            # Album
            album_result = subprocess.run(
                ["playerctl", "metadata", "album"],
                capture_output=True,
                text=True,
                timeout=1
            )
            metadata['album'] = album_result.stdout.strip() if album_result.returncode == 0 else ""
            
            # Album art URL
            # art_result = subprocess.run(
            #     ["playerctl", "metadata", "mpris:artUrl"],
            #     capture_output=True,
            #     text=True,
            #     timeout=1
            # )
            # metadata['art_url'] = art_result.stdout.strip() if art_result.returncode == 0 else ""
            metadata['art_url'] = "file:///tmp/cover.jpeg"
            
            # Player name
            player_result = subprocess.run(
                ["playerctl", "metadata", "playerName"],
                capture_output=True,
                text=True,
                timeout=1
            )
            metadata['player'] = player_result.stdout.strip() if player_result.returncode == 0 else "Media Player"
            
            # Position and length
            position_result = subprocess.run(
                ["playerctl", "position"],
                capture_output=True,
                text=True,
                timeout=1
            )
            
            length_result = subprocess.run(
                ["playerctl", "metadata", "mpris:length"],
                capture_output=True,
                text=True,
                timeout=1
            )
            
            if position_result.returncode == 0 and length_result.returncode == 0:
                try:
                    position = float(position_result.stdout.strip())
                    length = float(length_result.stdout.strip()) / 1000000  # Convert to seconds
                    metadata['position'] = position
                    metadata['length'] = length
                    metadata['progress'] = (position / length * 100) if length > 0 else 0
                except:
                    metadata['position'] = 0
                    metadata['length'] = 0
                    metadata['progress'] = 0
            else:
                metadata['position'] = 0
                metadata['length'] = 0
                metadata['progress'] = 0
            
            return {
                'playing': True,
                'status': status,
                'metadata': metadata
            }
            
        except Exception as e:
            print(f"Error getting media info: {e}")
            return {'playing': False}

    def format_time(self, seconds):
        """Format seconds into MM:SS"""
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}:{secs:02d}"

    def create_media_content(self):
        """Create media player content"""
        metadata = self.media_info['metadata']
        status = self.media_info['status']
        
        content_box = Box(
            orientation="v",
            spacing=12,
            style_classes=["media-content"],
        )

        group_box = Box(
            orientation="h",
            spacing=20,
            style_classes=["media-content"],
        )
        
        # Album art - try to load actual image or show placeholder
        album_art_box = Box(
            style_classes=["album-art"],
            h_align="center",
        )
        
        art_path = "/tmp/cover.jpeg"
        try:
            album_art_image = Image(
                image_file=art_path,
                size=120,
                style_classes=["album-art-image"],
            )
            album_art_box.add(album_art_image)
        except:
            album_art_placeholder = Image(
                icon_name="multimedia-player-symbolic",
                size=64,
                style_classes=["album-art-icon"],
            )
            album_art_box.add(album_art_placeholder)
        
        # Track info
        track_info = Box(
            orientation="v",
            spacing=4,
            children=[
                Label(
                    label=metadata['title'][:50],  # Truncate long titles
                    style_classes=["track-title"],
                    h_align="center",
                ),
                Label(
                    label=metadata['artist'][:40],
                    style_classes=["track-artist"],
                    h_align="center",
                ),
            ],
            v_align = "center",

        )
        
        if metadata['album']:
            track_info.add(Label(
                label=metadata['album'][:40],
                style_classes=["track-album"],
                h_align="center",
            ))
        
        
        # Media controls
        controls = Box(
            orientation="h",
            spacing=16,
            h_align="center",
            style_classes=["media-controls"],
        )
        
        prev_btn = Button(
            child=Image(
                icon_name="media-skip-backward-symbolic",
                size=24,
            ),
            style_classes=["media-button"],
            on_clicked=lambda *_: self.media_previous(),
        )
        
        # Play/Pause button
        play_icon = "media-playback-pause-symbolic" if status == "Playing" else "media-playback-start-symbolic"
        play_btn = Button(
            child=Image(
                icon_name=play_icon,
                size=32,
            ),
            style_classes=["media-button", "play-button"],
            on_clicked=lambda *_: self.media_play_pause(),
        )
        
        next_btn = Button(
            child=Image(
                icon_name="media-skip-forward-symbolic",
                size=24,
            ),
            style_classes=["media-button"],
            on_clicked=lambda *_: self.media_next(),
        )
        
        controls.add(prev_btn)
        controls.add(play_btn)
        controls.add(next_btn)
        
        # Add all elements
        group_box.add(album_art_box)
        group_box.add(track_info)
        content_box.add(group_box)
        content_box.add(controls)
        
        return content_box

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
            GLib.timeout_add(200, self.update_media)
        except:
            pass

    def media_previous(self):
        """Previous track"""
        try:
            subprocess.run(["playerctl", "previous"], timeout=1)
            GLib.timeout_add(200, self.update_media)
        except:
            pass

    def update_media(self):
        """Update media information"""
        new_info = self.get_media_info()
        
        # Only rebuild if playing status changed or metadata changed significantly
        if new_info['playing'] != self.media_info['playing']:
            self.media_info = new_info
            self.rebuild_media_card()
        elif new_info['playing']:
            old_title = self.media_info['metadata'].get('title', '')
            new_title = new_info['metadata'].get('title', '')
            if old_title != new_title:
                self.media_info = new_info
                self.rebuild_media_card()
        
        return True

    def rebuild_media_card(self):
        """Rebuild media card content"""
        # Remove old content (keep header)
        children = self.media_card.get_children()
        if len(children) > 1:
            self.media_card.remove(children[1])
        
        # Add new content
        if self.media_info['playing']:
            self.media_content = self.create_media_content()
            self.media_card.add(self.media_content)
        else:
            no_media = Label(
                label="No media playing",
                style_classes=["no-media"],
            )
            self.media_card.add(no_media)
        
        self.media_card.show_all()


if __name__ == "__main__":
    notification_center = NotificationCenter()
    app = Application("notification-center", notification_center)
    subprocess.run(["bash", "/home/varunadhityagb/dotfiles/.config/hypr/scripts/album_art.sh"])
    app.set_stylesheet_from_file("/home/varunadhityagb/Syncthing/widgets/calender_media/notification_center.css")
    app.run()
