from pathlib import Path
import subprocess

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk, Gdk, GLib, Pango


class QuickControls:

    def __init__(self, actions, get_volume, sounds):
        self.actions = actions
        self.get_volume = get_volume

        self.selected = 0
        self.column = 0
        self.buttons = []
        self.pages = {}
        self.page = "main"
        self.busy = False
        self.target_title = "No active window"
        self.desktop_visible = False

        self._fade_id = None
        self.closing = False
        self.sounds = sounds
        self.volume_state = None

        self.build_window()
        self.load_styles()

    def load_styles(self):

        provider = Gtk.CssProvider()

        path = Path(__file__).with_name("styles.css")

        provider.load_from_path(str(path))

        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def build_window(self):

        # A short-lived X11 popup stays independent of Show Desktop and
        # does not become the application's active typing target.
        self.window = Gtk.Window(type=Gtk.WindowType.POPUP, title="CouchMode")
        self.window.set_accept_focus(False)
        self.window.set_focus_on_map(False)

        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()

        self.composited = (
            visual is not None
            and screen.is_composited()
        )

        context = self.window.get_style_context()
        context.add_class("couch-window")

        if self.composited:
            self.window.set_visual(visual)
        else:
            context.add_class("opaque")

        self.window.set_default_size(
            724 if self.composited else 660,
            554 if self.composited else 490
        )
        self.window.set_decorated(False)
        self.window.set_resizable(False)
        self.window.set_keep_above(True)
        self.window.set_skip_taskbar_hint(True)
        self.window.set_position(Gtk.WindowPosition.CENTER)

        self.window.connect(
            "delete-event",
            self.on_delete
        )

        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )

        outer = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL
        )

        outer.set_border_width(
            32 if self.composited else 0
        )

        self.window.add(outer)

        root.get_style_context().add_class("couch-panel")

        outer.pack_start(root, True, True, 0)

        title = Gtk.Label(label="CouchMode")
        title.set_xalign(0)
        title.get_style_context().add_class("header")

        self.subtitle = Gtk.Label(label="QUICK CONTROLS")
        self.subtitle.set_xalign(0)
        self.subtitle.get_style_context().add_class("subtitle")

        root.pack_start(title, False, False, 0)
        root.pack_start(self.subtitle, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_homogeneous(True)
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120 if self.animations_enabled() else 0)
        root.pack_start(self.stack, True, True, 0)

        # Main page: volume and four tiles, then a full-width close button.
        main = self.new_page("main")
        grid = self.new_grid()
        main.pack_start(grid, True, True, 0)
        volume_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.volume_button = self.create_button("System volume", "toggle_mute")
        self.volume_bar = Gtk.ProgressBar()
        volume_box.pack_start(self.volume_button, True, True, 0)
        volume_box.pack_start(self.volume_bar, False, False, 0)
        grid.attach(volume_box, 0, 0, 2, 1)
        grid.attach(self.create_button("Virtual keyboard", "keyboard"), 0, 1, 1, 1)
        grid.attach(self.create_button("Toggle touchpad", "toggle_touchpad"), 1, 1, 1, 1)
        self.mute_button = self.create_button("Mute audio", "toggle_mute")
        grid.attach(self.mute_button, 0, 2, 1, 1)
        grid.attach(self.create_button("Window management", "windows"), 1, 2, 1, 1)
        self.desktop_mode_button = self.create_button("Desktop Mode", "desktop_mode")
        grid.attach(self.desktop_mode_button, 0, 3, 1, 1)
        grid.attach(self.create_button("Close menu", "close"), 1, 3, 1, 1)
        self.pages["main"]["rows"] = ((0,), (1, 2), (3, 4), (5, 6))

        windows = self.new_page("windows")
        self.target_label = Gtk.Label(xalign=0)
        self.target_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.target_label.set_max_width_chars(45)
        self.target_label.get_style_context().add_class("window-target")
        windows.pack_start(self.target_label, False, False, 0)
        grid = self.new_grid()
        windows.pack_start(grid, True, True, 0)
        for i, (label, action) in enumerate((
            ("Previous window", "previous_window"), ("Next window", "next_window"),
            ("Toggle fullscreen", "toggle_fullscreen"), ("Show desktop", "toggle_desktop"),
            ("Close window", "confirm"), ("Back", "back"),
        )):
            grid.attach(self.create_button(label, action), i % 2, i // 2, 1, 1)
        self.pages["windows"]["rows"] = ((0, 1), (2, 3), (4, 5))
        self.desktop_button = self.buttons[3][0]

        confirm = self.new_page("confirm")
        self.confirm_label = Gtk.Label()
        self.confirm_label.set_line_wrap(True)
        self.confirm_label.set_max_width_chars(42)
        self.confirm_label.get_style_context().add_class("confirm-title")
        confirm.pack_start(self.confirm_label, True, True, 0)
        warning = Gtk.Label(label="Unsaved progress may be lost.")
        warning.get_style_context().add_class("window-target")
        confirm.pack_start(warning, False, False, 0)
        grid = self.new_grid()
        confirm.pack_start(grid, True, True, 0)
        grid.attach(self.create_button("Cancel", "back"), 0, 0, 1, 1)
        close = self.create_button("Close window", "close_window")
        close.get_style_context().add_class("destructive")
        grid.attach(close, 1, 0, 1, 1)
        self.pages["confirm"]["rows"] = ((0, 1),)

        self.footer = Gtk.Label()
        self.footer.get_style_context().add_class("footer")
        root.pack_end(self.footer, False, False, 0)
        self.set_page("main", 0)

    def new_grid(self):
        return Gtk.Grid(column_spacing=12, row_spacing=12,
                        column_homogeneous=True)

    def new_page(self, name):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.buttons = []
        self.pages[name] = {"buttons": self.buttons, "rows": (), "widget": page}
        self.building_page = name
        self.stack.add_named(page, name)
        return page

    def set_page(self, name, selected=0):
        self.page = name
        self.buttons = self.pages[name]["buttons"]
        self.selected = selected
        self.column = 0
        self.subtitle.set_text({"main": "QUICK CONTROLS", "windows": "WINDOW MANAGEMENT",
                                "confirm": "CONFIRM ACTION"}[name])
        self.footer.set_text("D-pad / Stick: Navigate    X: Select    O: " +
                             ("Close" if name == "main" else "Back") + "    PS: Close")
        self.target_label.set_text("Target: " + self.target_title)
        self.confirm_label.set_text("Close this window?\n" + self.target_title)
        self.stack.set_visible_child_name(name)
        self.update_selection()

    def update_desktop_mode(self, active):
        self.desktop_mode_button.set_label("Exit Desktop Mode" if active else "Desktop Mode")

    def update_target(self, title, desktop=False):
        self.target_title = title
        self.desktop_visible = desktop
        self.target_label.set_text("Target: " + title)
        self.desktop_button.set_label("Restore windows" if desktop else "Show desktop")
        if self.page != "confirm":
            self.confirm_label.set_text("Close this window?\n" + title)

    def finish_window_action(self, action):
        self.busy = False
        if action == "close_window" and self.page == "confirm":
            self.set_page("windows", 4)
        self.raise_overlay()

    def raise_overlay(self):
        if self.window.get_visible():
            window = self.window.get_window()
            if window is not None:
                window.raise_()

    def back(self):
        if self.closing or self.busy:
            return
        if self.page == "confirm":
            self.sounds.play("navigate")
            self.set_page("windows", 4)
        elif self.page == "windows":
            self.sounds.play("navigate")
            self.set_page("main", 4)
        else:
            self.actions["close"]()


    def create_button(self, label, action):

        button = Gtk.Button(label=label)

        icons = {
            "System volume": "audio-volume-high-symbolic",
            "Virtual keyboard": "input-keyboard-symbolic",
            "Toggle touchpad": "input-touchpad-symbolic",
            "Mute audio": "audio-volume-muted-symbolic",
            "Close menu": "window-close-symbolic",
            "Desktop Mode": "input-mouse-symbolic",
            "Window management": "preferences-system-windows-symbolic",
            "Previous window": "go-previous-symbolic",
            "Next window": "go-next-symbolic",
            "Toggle fullscreen": "view-fullscreen-symbolic",
            "Show desktop": "user-desktop-symbolic",
            "Close window": "window-close-symbolic",
            "Back": "go-previous-symbolic",
            "Cancel": "go-previous-symbolic"
        }
        
        icon_name = icons.get(label)
        
        if icon_name:
        
            image = Gtk.Image.new_from_icon_name(
                icon_name,
                Gtk.IconSize.BUTTON
            )
        
            image.set_pixel_size(24)
        
            button.set_image(image)
        
            button.set_image_position(
                Gtk.PositionType.LEFT
            )
        
            button.set_always_show_image(True)

        button.set_hexpand(True)
        button.set_vexpand(True)
        button.set_can_focus(False)

        index = len(self.buttons)

        page = self.building_page
        button.connect("clicked", lambda *_: self.click(page, index))

        self.buttons.append((button, action))

        return button

    def click(self, page, index):
        if self.closing or self.busy or page != self.page:
            return
        self.selected = index
        self.update_selection()
        self.activate()

    def update_selection(self):
        for index, (button, _) in enumerate(self.buttons):
            context = button.get_style_context()
            if index == self.selected:
                context.add_class("selected")
            else:
                context.remove_class("selected")

    def move(self, dx=0, dy=0):
        if self.closing or self.busy:
            return
        previous = self.selected
        previous_volume = self.volume_state
        if self.page == "main" and self.selected == 0 and dx:
            self.actions["volume_down" if dx < 0 else "volume_up"]()
        else:
            rows = self.pages[self.page]["rows"]
            row = next(i for i, values in enumerate(rows) if self.selected in values)
            values = rows[row]
            if len(values) > 1:
                self.column = values.index(self.selected)
            if dx and len(values) > 1:
                self.column = max(0, min(len(values) - 1, self.column + dx))
                self.selected = values[self.column]
            elif dy:
                target_row = max(0, min(len(rows) - 1, row + dy))
                values = rows[target_row]
                self.selected = values[min(self.column, len(values) - 1)]
        self.update_selection()
        if (previous != self.selected or
                (previous_volume is not None and self.volume_state is not None
                 and previous_volume != self.volume_state)):
            self.sounds.play("navigate")

    def activate(self):
        if self.closing or self.busy:
            return
        _, action = self.buttons[self.selected]
        if action == "windows":
            try:
                self.actions["refresh_windows"]()
            except Exception as error:
                print(f"Unable to refresh windows: {error}", flush=True)
                return
            self.sounds.play("select")
            self.set_page("windows")
        elif action == "confirm":
            if self.desktop_visible:
                return
            self.sounds.play("select")
            self.set_page("confirm", 0)
        elif action == "back":
            self.back()
        elif action in ("previous_window", "next_window", "toggle_fullscreen",
                        "toggle_desktop", "close_window"):
            self.busy = True
            try:
                accepted = self.actions["window_action"](action)
                if not accepted:
                    self.busy = False
            except Exception:
                self.busy = False
                raise
        else:
            if action not in ("close", "keyboard"):
                self.sounds.play("select")
            self.actions[action]()

    def refresh(self):

        try:
            volume, muted = self.get_volume()
            self.volume_state = (volume, muted)

        except (
            OSError,
            RuntimeError,
            subprocess.CalledProcessError
        ):
            self.volume_state = None
            self.volume_button.set_label(
                "Audio unavailable"
            )
            self.volume_bar.set_fraction(0)
            return

        status = "Muted" if muted else f"{volume}%"

        self.volume_button.set_label(
            f"System volume: {status}\n"
            "Left / Right to adjust"
        )

        self.volume_bar.set_fraction(
            0 if muted else min(1, max(0, volume / 100))
        )

        self.mute_button.set_label(
            "Unmute audio" if muted else "Mute audio"
        )

    def show(self, target_title="No active window"):

        if not self.window.get_visible() or self.closing:
            self.sounds.play("open")

        self.cancel_animation()
        self.closing = False

        self.busy = False
        self.target_title = target_title
        self.set_page("main", 0)
        self.refresh()

        if not self.window.get_visible():

            self.window.set_opacity(
                0.0 if self.animations_enabled() else 1.0
            )

        self.window.show_all()
        self.stack.set_visible_child_name("main")
        # Popup windows are not placed by the window manager.
        screen = self.window.get_screen()
        monitor = screen.get_primary_monitor()
        geometry = screen.get_monitor_geometry(max(0, monitor))
        width, height = self.window.get_size()
        self.window.move(geometry.x + (geometry.width - width) // 2,
                         geometry.y + (geometry.height - height) // 2)
        self.raise_overlay()

        self.fade_to(1.0, 200)


    def hide(self, immediate=False, on_complete=None, *, sound=True, before_hide=None):
        if immediate and sound:
            self.sounds.stop_all()
        if (
            self.window.get_visible()
            and not self.closing
            and not immediate
            and sound
        ):
            self.sounds.play("close")

        self.cancel_animation()
        self.closing = True

        def finish():

            if before_hide is not None:
                before_hide()
            self.window.hide()
            self.window.set_opacity(1.0)
            self.closing = False

            if on_complete is not None:
                on_complete()

        if immediate or not self.window.get_visible():
            finish()
            return

        self.fade_to(0.0, 150, finish)
    
    def on_delete(self, *_):
        self.actions["close"]()
        return True

    def animations_enabled(self):

        settings = Gtk.Settings.get_default()

        return (
            self.composited
            and settings is not None
            and settings.get_property("gtk-enable-animations")
        )


    def cancel_animation(self):

        if self._fade_id is not None:
            GLib.source_remove(self._fade_id)
            self._fade_id = None


    def fade_to(self, target, duration, on_complete=None):

        self.cancel_animation()

        if not self.animations_enabled():

            self.window.set_opacity(target)

            if on_complete is not None:
                on_complete()

            return

        initial = self.window.get_opacity()
        started = GLib.get_monotonic_time()

        def tick():

            elapsed = (
                GLib.get_monotonic_time() - started
            ) / 1000

            progress = min(elapsed / duration, 1.0)

            # Smoothstep easing
            eased = progress * progress * (3 - 2 * progress)

            opacity = initial + (target - initial) * eased

            self.window.set_opacity(opacity)

            if progress >= 1.0:

                self._fade_id = None

                if on_complete is not None:
                    on_complete()

                return False

            return True

        self._fade_id = GLib.timeout_add(16, tick)
