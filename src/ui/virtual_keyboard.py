from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk, Gdk, GLib, Pango
from evdev import ecodes as e

from backends.x11_input import KeyboardTarget
from navigation import NavigationController
from keyboard_layouts import KeyboardLayout
from key_repeat import KeyRepeater


class VirtualKeyboard:
    """Reusable keyboard view; controller ownership belongs to the application."""

    def __init__(self, sounds, on_close):
        self.target = KeyboardTarget()
        self.navigation = None
        self.layout = KeyboardLayout()
        self.repeater = KeyRepeater(initial_delay=0.400, interval=0.045)
        self.pressed = set()
        self.sounds = sounds
        self.on_close = on_close
        self.stopping = True
        self.fade_id = None
        self.position_id = None
        self.position_top = False
        self.rows = []
        self.selected_row = 0
        self.selected_column = 0
        self.build_window()
        self.load_styles()

    def build_window(self):
        self.window = Gtk.Window(title="CouchMode Keyboard")
        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()
        self.composited = visual is not None and screen.is_composited()
        context = self.window.get_style_context()
        context.add_class("couch-keyboard")
        if self.composited:
            self.window.set_visual(visual)
        else:
            context.add_class("opaque")
        self.window.set_default_size(880, 450)
        self.window.set_decorated(False)
        self.window.set_keep_above(True)
        self.window.set_resizable(False)
        self.window.set_skip_taskbar_hint(True)
        self.window.set_skip_pager_hint(True)
        self.window.set_accept_focus(False)
        self.window.set_focus_on_map(False)
        self.window.connect("delete-event", self.on_delete)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_border_width(30 if self.composited else 0)
        self.window.add(outer)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        root.get_style_context().add_class("keyboard-panel")
        outer.pack_start(root, True, True, 0)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        identity = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label="CouchMode", xalign=0)
        title.get_style_context().add_class("keyboard-title")
        subtitle = Gtk.Label(label="VIRTUAL KEYBOARD", xalign=0)
        subtitle.get_style_context().add_class("keyboard-subtitle")
        identity.pack_start(title, False, False, 0)
        identity.pack_start(subtitle, False, False, 0)
        header.pack_start(identity, True, True, 0)
        self.shift_status = Gtk.Label(label="SHIFT OFF")
        self.shift_status.get_style_context().add_class("keyboard-chip")
        header.pack_end(self.shift_status, False, False, 0)
        root.pack_start(header, False, False, 0)

        tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        left = Gtk.Label(label="L1")
        left.get_style_context().add_class("keyboard-hint")
        tabs.pack_start(left, False, False, 0)
        self.layout_tabs = []
        for name in ("Letters", "Symbols", "Accents"):
            tab = Gtk.Label(label=name)
            tab.get_style_context().add_class("keyboard-tab")
            self.layout_tabs.append(tab)
            tabs.pack_start(tab, True, True, 0)
        right = Gtk.Label(label="R1")
        right.get_style_context().add_class("keyboard-hint")
        tabs.pack_start(right, False, False, 0)
        root.pack_start(tabs, False, False, 0)

        for keys in self.layout.get_rows():
            entries = [(char, self.target.type_text, (char,)) for char in keys]
            self.add_row(root, entries)

        self.add_row(root, [
            ("⇧ Shift", self.toggle_shift, ()),
            ("Layout", self.change_layout, (1,)),
            ("Space", self.target.press_key, ("space",)),
            ("⌫ Delete", self.target.press_key, ("BackSpace",)),
            ("↵ Enter", self.target.press_key, ("Return",)),
            ("Close", self.request_close, ()),
        ])
        self.status = Gtk.Label(label="Waiting for target…", xalign=0)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.get_style_context().add_class("keyboard-status")
        root.pack_start(self.status, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for label in ("D-pad / Stick · Navigate", "✕ Type", "□ Delete", "△ Space",
                      "L2 Shift", "R2 Enter", "Options Move", "○ Close"):
            hint = Gtk.Label(label=label)
            hint.get_style_context().add_class("keyboard-hint")
            footer.pack_start(hint, True, True, 0)
        root.pack_start(footer, False, False, 0)
        self.refresh_layout()

    def load_styles(self):
        provider = Gtk.CssProvider()
        path = Path(__file__).with_name("keyboard.css")
        provider.load_from_path(str(path))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def add_row(self, root, entries):
        container = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        container.set_homogeneous(True)
        row_index = len(self.rows)
        row = []
        for column, (label, action, args) in enumerate(entries):
            button = Gtk.Button(label=label)
            button.set_can_focus(False)
            context = button.get_style_context()
            context.add_class("keyboard-key")
            if row_index == 4:
                context.add_class("action-key")
            button.connect("clicked", self.on_click, row_index, column)
            container.pack_start(button, True, True, 0)
            row.append((button, action, args))
        self.rows.append(row)
        root.pack_start(container, True, True, 0)

    def place_window(self, *, animate=False):
        # Use the monitor of the active application, falling back to primary.
        screen = self.window.get_screen()
        active = screen.get_active_window()
        monitor = (screen.get_monitor_at_window(active) if active is not None
                   else screen.get_primary_monitor())
        if monitor < 0:
            monitor = 0
        area = screen.get_monitor_workarea(monitor)
        minimum, natural = self.window.get_preferred_size()
        default_width, default_height = self.window.get_default_size()
        width = max(minimum.width, min(default_width, area.width))
        height = max(minimum.height, min(default_height, area.height))
        if animate and self.window.get_visible():
            # Use the actual allocated size when moving an open keyboard.
            width, height = self.window.get_size()
        else:
            self.window.resize(width, height)
        x = area.x + max(0, (area.width - width) // 2)
        available = max(0, area.height - height)
        y = area.y + (min(8, available) if self.position_top else max(0, available - 8))
        self.cancel_position_animation()
        if not animate or not self.animations_enabled():
            self.window.move(x, y)
            return

        initial_x, initial_y = self.window.get_position()
        if (initial_x, initial_y) == (x, y):
            return
        start = GLib.get_monotonic_time()

        def tick():
            if self.stopping or not self.window.get_visible():
                self.position_id = None
                return False
            progress = min(1.0, (GLib.get_monotonic_time() - start) / 200_000)
            eased = progress * progress * (3 - 2 * progress)
            self.window.move(round(initial_x + (x - initial_x) * eased),
                             round(initial_y + (y - initial_y) * eased))
            if progress >= 1:
                self.position_id = None
                return False
            return True

        self.position_id = GLib.timeout_add(16, tick)

    def cancel_position_animation(self):
        if self.position_id is not None:
            GLib.source_remove(self.position_id)
            self.position_id = None

    def toggle_position(self):
        if self.stopping:
            return
        self.position_top = not self.position_top
        self.place_window(animate=True)
        self.sounds.play("select")

    def animations_enabled(self):
        settings = Gtk.Settings.get_default()
        return self.composited and settings is not None and settings.get_property("gtk-enable-animations")

    def cancel_fade(self):
        if self.fade_id is not None:
            GLib.source_remove(self.fade_id)
            self.fade_id = None

    def fade_to(self, target, duration, complete=None):
        self.cancel_fade()
        if not self.animations_enabled():
            self.window.set_opacity(target)
            if complete is not None:
                complete()
            return
        initial = self.window.get_opacity()
        start = GLib.get_monotonic_time()

        def tick():
            progress = min(1.0, (GLib.get_monotonic_time() - start) / (duration * 1000))
            eased = progress * progress * (3 - 2 * progress)
            self.window.set_opacity(initial + (target - initial) * eased)
            if progress >= 1:
                self.fade_id = None
                if complete is not None:
                    complete()
                return False
            return True

        self.fade_id = GLib.timeout_add(16, tick)

    def on_delete(self, *_):
        self.request_close()
        return True

    def request_close(self):
        if self.stopping:
            return
        self.block_input()
        self.on_close()

    def suspend_input(self):
        self.repeater.cancel()
        self.pressed.clear()
        if self.navigation is not None:
            self.navigation.reset()

    def block_input(self):
        self.stopping = True
        self.cancel_position_animation()
        self.suspend_input()
        self.window.set_sensitive(False)

    def execute(self, action, *args):
        if self.stopping:
            return False
        try:
            action(*args)
            if not self.stopping and action in (self.target.type_text, self.target.press_key):
                self.sounds.play("type")
            if not self.stopping:
                self.status.set_text("Ready · Typing into the focused application")
                self.status.get_style_context().remove_class("keyboard-error")
            return True
        except Exception as error:
            self.status.set_text(str(error))
            self.status.get_style_context().add_class("keyboard-error")
            print(error, flush=True)
            self.repeater.cancel()
            return False

    def on_click(self, button, row, column):
        if self.stopping:
            return
        self.repeater.cancel()
        self.selected_row = row
        self.selected_column = column
        self.update_selection()
        self.activate()

    def update_selection(self):
        for r, row in enumerate(self.rows):
            for c, (button, _, _) in enumerate(row):
                context = button.get_style_context()
                if r == self.selected_row and c == self.selected_column:
                    context.add_class("selected")
                else:
                    context.remove_class("selected")

    def refresh_layout(self):
        for row_index, row in enumerate(self.layout.get_rows()):
            for column, char in enumerate(row):
                button, _, _ = self.rows[row_index][column]
                button.set_label(char)
                self.rows[row_index][column] = (button, self.target.type_text, (char,))
        self.shift_status.set_text("SHIFT ON" if self.layout.shift else "SHIFT OFF")
        shift_context = self.shift_status.get_style_context()
        key_context = self.rows[4][0][0].get_style_context()
        for context in (shift_context, key_context):
            if self.layout.shift:
                context.add_class("shift-active")
            else:
                context.remove_class("shift-active")
        for index, tab in enumerate(self.layout_tabs):
            context = tab.get_style_context()
            if index == self.layout.index:
                context.add_class("active-layout")
            else:
                context.remove_class("active-layout")
        self.update_selection()

    def change_layout(self, direction):
        self.repeater.cancel()
        self.layout.cycle(direction)
        self.refresh_layout()
        self.sounds.play("select")

    def toggle_shift(self):
        self.repeater.cancel()
        self.layout.toggle_shift()
        self.refresh_layout()
        self.sounds.play("select")

    def move(self, dx=0, dy=0):
        if self.stopping:
            return
        previous = (self.selected_row, self.selected_column)
        if dy:
            old_row = self.selected_row
            new_row = max(0, min(len(self.rows) - 1, old_row + dy))
            if new_row != old_row:
                old_length = len(self.rows[old_row])
                new_length = len(self.rows[new_row])
                position = (self.selected_column + 0.5) / old_length
                self.selected_column = min(new_length - 1, int(position * new_length))
                self.selected_row = new_row
        if dx:
            self.selected_column = max(0, min(
                len(self.rows[self.selected_row]) - 1, self.selected_column + dx
            ))
        if previous != (self.selected_row, self.selected_column):
            self.repeater.cancel()
            self.sounds.play("navigate")
        self.update_selection()

    def activate(self):
        _, action, args = self.rows[self.selected_row][self.selected_column]
        self.execute(action, *args)

    def run_repeatable(self, code, action, *args):
        if self.execute(action, *args):
            self.repeater.start(code, lambda: self.execute(action, *args))

    def handle_button(self, code):
        # A new action supersedes any held typing action.
        self.repeater.cancel()
        if code == e.BTN_SOUTH:
            _, action, args = self.rows[self.selected_row][self.selected_column]
            repeatable = action == self.target.type_text or (
                action == self.target.press_key and args in (("space",), ("BackSpace",))
            )
            if repeatable:
                self.run_repeatable(code, action, *args)
            else:
                self.execute(action, *args)
        elif code == e.BTN_WEST:
            self.run_repeatable(code, self.target.press_key, "BackSpace")
        elif code == e.BTN_NORTH:
            self.run_repeatable(code, self.target.press_key, "space")
        elif code == e.BTN_TL:
            self.change_layout(-1)
        elif code == e.BTN_TR:
            self.change_layout(1)
        elif code == e.BTN_TL2:
            self.toggle_shift()
        elif code == e.BTN_TR2:
            self.execute(self.target.press_key, "Return")
        elif code == e.BTN_START:
            self.toggle_position()
        elif code == e.BTN_EAST:
            self.request_close()

    def handle_event(self, event):
        if self.stopping or self.navigation is None:
            return
        if self.navigation.handle_event(event):
            return
        if event.type != e.EV_KEY:
            return
        if event.value == 0:
            self.pressed.discard(event.code)
            self.repeater.release(event.code)
        elif event.value == 1 and event.code not in self.pressed:
            self.pressed.add(event.code)
            self.handle_button(event.code)

    def show(self, device, window_id, *, sound=True):
        """Open after the owner has captured input and restored target focus."""
        self.hide(immediate=True, sound=False)
        self.target.window_id = window_id
        try:
            self.target.ensure_active()
            self.navigation = NavigationController(device=device, on_move=self.move)
            self.layout.reset()
            self.selected_row = 0
            self.selected_column = 0
            self.refresh_layout()
            self.status.set_text("Ready · Typing into the focused application")
            self.status.get_style_context().remove_class("keyboard-error")
            self.window.set_sensitive(True)
            self.stopping = False
            self.window.get_child().show_all()
            self.place_window()
            self.window.set_opacity(0.0 if self.animations_enabled() else 1.0)
            self.window.show_all()
            self.fade_to(1.0, 200)
            if sound:
                self.sounds.play("open")
        except Exception:
            self.hide(immediate=True, sound=False)
            raise

    def tick(self):
        """Called by the existing controller loop, including idle polls."""
        if not self.stopping and self.navigation is not None:
            self.navigation.tick()
            self.repeater.tick()

    def hide(self, *, immediate=False, sound=True, on_complete=None):
        """Disable input before fading; never grab or release the controller here."""
        self.stopping = True
        self.repeater.cancel()
        self.pressed.clear()
        if self.navigation is not None:
            self.navigation.reset()
        self.navigation = None
        self.target.clear()
        self.cancel_position_animation()
        self.cancel_fade()
        self.window.set_sensitive(False)
        visible = self.window.get_visible()

        def finish():
            self.window.hide()
            self.window.set_opacity(1.0)
            if on_complete is not None:
                on_complete()

        if immediate or not visible:
            finish()
        else:
            if sound:
                self.sounds.play("close")
            self.fade_to(0.0, 150, finish)
