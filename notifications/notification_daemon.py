from typing import cast
from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.image import Image
from fabric.widgets.button import Button
from fabric.widgets.wayland import WaylandWindow
from fabric.notifications import Notifications, Notification
from fabric.utils import invoke_repeater
from gi.repository import GdkPixbuf
import os
from pathlib import Path

# Import config
try:
    from widget_config import (
        NOTIFICATION_CSS, DND_FILE, is_dnd_enabled,
        ensure_dirs, get_css_path
    )
except ImportError:
    # Fallback if config not available
    HOME = Path.home()
    NOTIFICATION_CSS = HOME / "Syncthing/widgets/notifications/style.css"
    DND_FILE = HOME / ".config/fabric/dnd"
    ensure_dirs = lambda: None
    is_dnd_enabled = lambda: DND_FILE.exists()
    get_css_path = lambda x: str(x)

NOTIFICATION_WIDTH = 360
NOTIFICATION_IMAGE_SIZE = 64
NOTIFICATION_TIMEOUT = 5 * 1000  # 5 seconds

class NotificationWidget(Box):
    def __init__(self, notification: Notification, **kwargs):
        super().__init__(
            size=(NOTIFICATION_WIDTH, -1),
            name="notification",
            spacing=8,
            orientation="v",
            **kwargs,
        )

        self._notification = notification

        body_container = Box(spacing=12, orientation="h", style_classes=["notification-body"])

        # Image/Icon
        if image_pixbuf := self._notification.image_pixbuf:
            body_container.add(
                Image(
                    pixbuf=image_pixbuf.scale_simple(
                        NOTIFICATION_IMAGE_SIZE,
                        NOTIFICATION_IMAGE_SIZE,
                        GdkPixbuf.InterpType.BILINEAR,
                    ),
                    style_classes=["notification-image"],
                )
            )
        elif self._notification.app_icon:
            body_container.add(
                Image(
                    icon_name=self._notification.app_icon,
                    size=NOTIFICATION_IMAGE_SIZE,
                    style_classes=["notification-icon"],
                )
            )

        # Text content
        body_container.add(
            Box(
                spacing=4,
                orientation="v",
                children=[
                    # Header with summary and close button
                    Box(
                        orientation="h",
                        children=[
                            Label(
                                label=self._notification.summary or "Notification",
                                ellipsization="end",
                                h_expand=True,
                                h_align="start",
                                style_classes=["notification-summary"],
                            ),
                            Button(
                                child=Image(
                                    icon_name="window-close-symbolic",
                                    size=16,
                                ),
                                style_classes=["notification-close"],
                                on_clicked=lambda *_: self._notification.close(),
                            ),
                        ],
                        h_expand=True,
                    ),
                    # Body text
                    Label(
                        label=self._notification.body or "",
                        line_wrap="word-char",
                        v_align="start",
                        h_align="start",
                        style_classes=["notification-body-text"],
                    ) if self._notification.body else None,
                ],
                h_expand=True,
                v_expand=True,
            )
        )

        self.add(body_container)

        # Action buttons
        if actions := self._notification.actions:
            self.add(
                Box(
                    spacing=8,
                    orientation="h",
                    style_classes=["notification-actions"],
                    children=[
                        Button(
                            h_expand=True,
                            label=action.label,
                            style_classes=["notification-action-button"],
                            on_clicked=lambda *_, action=action: (action.invoke(), self._notification.close()),
                        )
                        for action in actions
                    ],
                )
            )

        # Auto-close notification
        self._notification.connect(
            "closed",
            lambda *_: (
                parent.remove(self) if (parent := self.get_parent()) else None,
                self.destroy(),
            ),
        )

        invoke_repeater(
            NOTIFICATION_TIMEOUT,
            lambda: self._notification.close("expired"),
            initial_call=False,
        )


if __name__ == "__main__":
    # Ensure directories exist
    ensure_dirs()

    # Create viewport for notifications
    viewport = Box(
        size=2,
        spacing=8,
        orientation="v",
        style_classes=["notifications-container"],
    )

    def on_notification_added(notifs_service, nid):
        """Handle new notifications, respect DND"""
        # Check DND status
        if is_dnd_enabled():
            print(f"DND enabled, suppressing notification {nid}")
            # Still store notification in history, just don't show popup
            return

        notification = cast(Notification, notifs_service.get_notification_from_id(nid))
        if notification:
            viewport.add(NotificationWidget(notification))

    # Build notification service
    notif_service = Notifications()
    notif_service.connect("notification-added", on_notification_added)

    app = Application(
        "notification-daemon",
        WaylandWindow(
            margin="8px 8px 8px 8px",
            anchor="top right",
            layer="overlay",
            exclusivity="none",
            child=viewport,
            visible=True,
            all_visible=True,
        ),
    )

    # Load CSS
    css_file = get_css_path(NOTIFICATION_CSS)
    if os.path.exists(css_file):
        app.set_stylesheet_from_file(css_file)
        print(f"Loaded CSS from: {css_file}")
    else:
        print(f"Warning: CSS file not found: {css_file}")

    print("Notification daemon started")
    print(f"DND status: {'Enabled' if is_dnd_enabled() else 'Disabled'}")

    app.run()
