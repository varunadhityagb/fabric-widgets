from fabric import Application
from fabric.widgets.box import Box
from fabric.widgets.label import Label
from fabric.widgets.button import Button
from fabric.widgets.image import Image
from fabric.widgets.wayland import WaylandWindow as Window
from gi.repository import GLib
import datetime
import calendar


class CalendarPopup(Window):
    def __init__(self, **kwargs):
        super().__init__(
            layer="top",
            anchor="right top",
            exclusivity="none",
            keyboard_mode="on-demand",
            margin="2px 12px 0px 0px",
            visible=False,
            all_visible=False,
            **kwargs,
        )

        now = datetime.datetime.now()
        self.current_year = now.year
        self.current_month = now.month
        self.today = now.day

        # ───────── Header ─────────
        header = Box(
            orientation="h",
            spacing=8,
            style_classes=["card-header"],
        )

        header.add(
            Button(
                child=Image(icon_name="go-previous-symbolic", size=16),
                style_classes=["calendar-nav-button"],
                on_clicked=lambda *_: self.prev_month(),
            )
        )

        self.month_label = Label(
            label=now.strftime("%B %Y"),
            style_classes=["card-title"],
            h_expand=True,
            h_align="center",
        )
        header.add(self.month_label)

        header.add(
            Button(
                child=Image(icon_name="go-next-symbolic", size=16),
                style_classes=["calendar-nav-button"],
                on_clicked=lambda *_: self.next_month(),
            )
        )

        # ───────── Viewport (dynamic only) ─────────
        self.viewport = Box(
            orientation="v",
            spacing=0,
            style_classes=["calendar-container"],
        )

        # ───────── Footer ─────────
        self.date_label = Label(
            label=now.strftime("%A, %B %d"),
            style_classes=["date-label"],
            h_align="center",
        )

        # ───────── Card ─────────
        self.calendar_card = Box(
            orientation="v",
            spacing=0,
            style_classes=["card", "calendar-card"],
            children=[
                header,
                self.viewport,
                self.date_label,
            ],
        )

        self.add(self.calendar_card)

        self.arrange_viewport()
        self.add_keybinding("escape", lambda: self.application.quit())
        self.show_all()

        GLib.timeout_add_seconds(60, self.update_date)

    # ───────── Viewport builder ─────────
    def arrange_viewport(self):
        self.viewport.children = []

        # Day headers
        header_row = Box(
            orientation="h",
            spacing=0,
            style_classes=["calendar-day-headers"],
        )

        for name in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
            header_row.add(
                Label(
                    label=name,
                    style_classes=["calendar-day-header"],
                    h_expand=True,
                    h_align="center",
                )
            )

        self.viewport.add(header_row)

        cal = calendar.monthcalendar(self.current_year, self.current_month)
        now = datetime.datetime.now()

        for week in cal:
            row = Box(
                orientation="h",
                spacing=0,
                style_classes=["calendar-week"],
            )

            for day in week:
                if day == 0:
                    row.add(
                        Label(
                            label="",
                            style_classes=["calendar-day", "calendar-day-empty"],
                            h_expand=True,
                            h_align="center",
                        )
                    )
                else:
                    classes = ["calendar-day"]
                    if (
                        day == now.day
                        and self.current_month == now.month
                        and self.current_year == now.year
                    ):
                        classes.append("calendar-day-today")

                    row.add(
                        Label(
                            label=str(day),
                            style_classes=classes,
                            h_expand=True,
                            h_align="center",
                        )
                    )

            self.viewport.add(row)

        self.viewport.show_all()

    # ───────── Navigation ─────────
    def prev_month(self):
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self.refresh()

    def next_month(self):
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self.refresh()

    def refresh(self):
        date = datetime.datetime(self.current_year, self.current_month, 1)
        self.month_label.set_label(date.strftime("%B %Y"))
        self.arrange_viewport()

    def update_date(self):
        now = datetime.datetime.now()
        self.today = now.day
        self.date_label.set_label(now.strftime("%A, %B %d"))
        return True


if __name__ == "__main__":
    popup = CalendarPopup()
    app = Application("calendar-popup", popup)
    app.set_stylesheet_from_file(
        "/home/varunadhityagb/Syncthing/widgets/calender_media/notification_center.css"
    )
    app.run()
