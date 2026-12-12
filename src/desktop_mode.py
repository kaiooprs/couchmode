"""Desktop session: reuse the tested engines, never own the evdev grab."""
import time
import subprocess
from evdev import ecodes as e
from mouse_engine import MouseEngine, CursorSensitivity, normalize_axis
from mouse_buttons import MouseButtons, normalize_trigger
from scroll_engine import ScrollEngine
from backends.x11_pointer import X11Pointer
from backends import cinnamon_x11


class DesktopMode:
    def __init__(self, pointer_factory=X11Pointer, touchpad=cinnamon_x11, clock=time.monotonic, on_feedback=None):
        self.pointer_factory = pointer_factory
        self.touchpad = touchpad
        self.clock = clock
        self.on_feedback = on_feedback
        self.announced = False
        self.active = self.running = False
        self.pointer = None
        self.previous_touchpad = None
        self.restore_pending = None
        self.next_restore = 0
        self.percent = 125

    def emit_feedback(self, event):
        if self.on_feedback is not None:
            try:
                self.on_feedback(event, self.percent)
            except Exception as error:
                # Optional feedback must never interrupt input or cleanup.
                print(f"Desktop feedback unavailable: {error}", flush=True)

    def restore_touchpad(self):
        if self.restore_pending is None:
            return
        try:
            if self.touchpad.get_touchpad_enabled() is not None:
                self.touchpad.set_touchpad_enabled(self.restore_pending)
                self.restore_pending = None
                print("Previous touchpad state restored.", flush=True)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            print(f'Touchpad restoration pending: {error}', flush=True)

    def retry_restore(self):
        if not self.active and self.restore_pending is not None and self.clock() >= self.next_restore:
            self.next_restore = self.clock() + 2
            self.restore_touchpad()

    def begin(self, device):
        if self.active:
            self.resume(device)
            return
        self.restore_touchpad()
        self.pointer = self.pointer_factory()
        try:
            previous = self.touchpad.get_touchpad_enabled()
            # A missing touchpad is fine (e.g. future controller models).
            if self.restore_pending is not None and previous is not None:
                raise RuntimeError('Previous touchpad restoration is still pending.')
            self.previous_touchpad = previous
            if previous is None:
                print('Touchpad not found in X11; check xinput list if this controller has one.', flush=True)
            if self.previous_touchpad is not None:
                self.touchpad.set_touchpad_enabled(False)
            self.engine = MouseEngine(self.pointer.move)
            self.buttons = MouseButtons(self.pointer.button)
            self.scroll = ScrollEngine(self.pointer.scroll)
            self.sensitivity = CursorSensitivity(self.engine)
            self.sensitivity.percent = self.percent
            self.engine.max_speed = self.sensitivity.base_speed * self.percent / 100
            self.active = True
            self.resume(device)
            self.announced = True
            self.emit_feedback("enabled")
        except BaseException:
            self.end()
            raise

    def resume(self, device):
        self.running = False
        self.axes = (e.ABS_X, e.ABS_Y, e.ABS_RX, e.ABS_RY)
        self.infos = {axis: device.absinfo(axis) for axis in self.axes}
        if any(info is None or info.max <= info.min for info in self.infos.values()):
            raise RuntimeError('Controller analog axes are unavailable.')
        self.values = {axis: info.value for axis, info in self.infos.items()}
        caps = device.capabilities()
        keys = set(device.active_keys())
        self.trigger_axes = {}
        self.trigger_keys = {}
        for button, axis, key in ((1, e.ABS_RZ, e.BTN_TR2), (3, e.ABS_Z, e.BTN_TL2)):
            if axis in caps.get(e.EV_ABS, []):
                info = device.absinfo(axis)
                if info is not None and info.max > info.min:
                    self.trigger_axes[axis] = (button, info)
                    self.buttons.update(button, normalize_trigger(info.value, info.min, info.max))
                    continue
            if key not in caps.get(e.EV_KEY, []):
                raise RuntimeError('Controller trigger is unavailable.')
            self.trigger_keys[key] = button
            self.buttons.update(button, float(key in keys))
        self.sensitivity.held = {direction for key, direction in ((e.BTN_TL, -1), (e.BTN_TR, 1)) if key in keys}
        self.engine.reset()
        self.scroll.reset()
        self.armed = self.scroll_armed = False
        self.last = self.clock()
        self.running = True

    def pause(self):
        self.running = False
        if self.active:
            self.engine.reset()
            self.scroll.reset()
            self.buttons.release_all()

    def end(self):
        announced = self.announced
        self.announced = False
        try:
            self.pause()
        finally:
            self.active = False
            try:
                if self.pointer is not None:
                    self.pointer.close()
            finally:
                self.pointer = None
                if self.previous_touchpad is not None:
                    self.restore_pending = self.previous_touchpad
                self.previous_touchpad = None
                self.restore_touchpad()
                if announced:
                    self.emit_feedback("disabled")

    def handle_event(self, event):
        if not self.running:
            return
        if event.type == e.EV_ABS:
            if event.code in self.values:
                self.values[event.code] = event.value
            elif event.code in self.trigger_axes:
                button, info = self.trigger_axes[event.code]
                self.buttons.update(button, normalize_trigger(event.value, info.min, info.max))
        elif event.type == e.EV_KEY:
            if event.code in self.trigger_keys and event.value in (0, 1):
                self.buttons.update(self.trigger_keys[event.code], float(event.value))
            elif event.code in (e.BTN_TL, e.BTN_TR):
                if self.sensitivity.update(-1 if event.code == e.BTN_TL else 1, event.value):
                    self.percent = self.sensitivity.percent
                    print(f'Cursor sensitivity: {self.percent}%', flush=True)
                    self.emit_feedback("sensitivity")

    def tick(self):
        if not self.running:
            return
        now = self.clock()
        dt = now - self.last
        self.last = now
        x, y, sx, sy = [normalize_axis(self.values[a], self.infos[a].min, self.infos[a].max) for a in self.axes]
        if self.armed:
            self.engine.tick(x, y, dt)
        elif self.engine.velocity(x, y) == (0., 0.):
            self.armed = True
        if self.scroll_armed:
            self.scroll.tick(sx, sy, dt)
        elif self.scroll.neutral(sx, sy):
            self.scroll_armed = True
