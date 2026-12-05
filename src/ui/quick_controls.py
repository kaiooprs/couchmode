from pathlib import Path
import subprocess

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk, Gdk, GLib


class QuickControls:

    def __init__(self, actions, get_volume, sounds):
        self.actions = actions
        self.get_volume = get_volume

        self.selected = 0
        self.column = 0
        self.buttons = []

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

        self.window = Gtk.Window(title="CouchMode")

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
            684 if self.composited else 620,
            484 if self.composited else 420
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

        subtitle = Gtk.Label(label="QUICK CONTROLS")
        subtitle.set_xalign(0)
        subtitle.get_style_context().add_class("subtitle")

        root.pack_start(title, False, False, 0)
        root.pack_start(subtitle, False, False, 0)

        grid = Gtk.Grid(
            column_spacing=12,
            row_spacing=12,
            column_homogeneous=True
        )

        root.pack_start(grid, True, True, 0)

        # Volume section

        volume_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )

        self.volume_button = self.create_button(
            "System volume",
            "toggle_mute"
        )

        self.volume_bar = Gtk.ProgressBar()

        volume_box.pack_start(
            self.volume_button, True, True, 0
        )

        volume_box.pack_start(
            self.volume_bar, False, False, 0
        )

        grid.attach(volume_box, 0, 0, 2, 1)

        # Action tiles

        keyboard = self.create_button(
            "Virtual keyboard",
            "keyboard"
        )

        touchpad = self.create_button(
            "Toggle touchpad",
            "toggle_touchpad"
        )

        self.mute_button = self.create_button(
            "Mute audio",
            "toggle_mute"
        )

        close = self.create_button(
            "Close menu",
            "close"
        )

        grid.attach(keyboard, 0, 1, 1, 1)
        grid.attach(touchpad, 1, 1, 1, 1)
        grid.attach(self.mute_button, 0, 2, 1, 1)
        grid.attach(close, 1, 2, 1, 1)

        footer = Gtk.Label(
            label="D-pad: Navigate    X: Select    O / PS: Close"
        )

        footer.get_style_context().add_class("footer")

        root.pack_end(footer, False, False, 0)

        self.update_selection()

    def create_button(self, label, action):

        button = Gtk.Button(label=label)

        icons = {
            "System volume": "audio-volume-high-symbolic",
            "Virtual keyboard": "input-keyboard-symbolic",
            "Toggle touchpad": "input-touchpad-symbolic",
            "Mute audio": "audio-volume-muted-symbolic",
            "Close menu": "window-close-symbolic"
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

        button.connect(
            "clicked",
            lambda *_: self.click(index, action)
        )

        self.buttons.append((button, action))

        return button

    def click(self, index, action):

        if self.closing:
            return

        self.selected = index

        if index > 0:
            self.column = (index - 1) % 2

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

        if self.closing:
            return

        previous = self.selected
        previous_volume = self.volume_state

        if self.selected == 0:

            if dx < 0:
                self.actions["volume_down"]()

            elif dx > 0:
                self.actions["volume_up"]()

            elif dy > 0:
                self.selected = 1 + self.column

        else:

            row, column = divmod(self.selected - 1, 2)

            if dx:
                column = max(0, min(1, column + dx))

            self.column = column

            if dy < 0 and row == 0:
                self.selected = 0

            else:
                row = max(0, min(1, row + dy))
                self.selected = 1 + row * 2 + column

        self.update_selection()

        selection_changed = self.selected != previous

        volume_changed = (
            previous == 0
            and self.selected == 0
            and previous_volume is not None
            and self.volume_state is not None
            and previous_volume != self.volume_state
        )

        if selection_changed or volume_changed:
            self.sounds.play("navigate")
    
    def activate(self):

        if self.closing:
            return

        _, action = self.buttons[self.selected]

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

    def show(self):

        if not self.window.get_visible() or self.closing:
            self.sounds.play("open")

        self.cancel_animation()
        self.closing = False

        self.selected = 0
        self.column = 0

        self.update_selection()
        self.refresh()

        if not self.window.get_visible():

            self.window.set_opacity(
                0.0 if self.animations_enabled() else 1.0
            )

        self.window.show_all()
        self.window.present()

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
