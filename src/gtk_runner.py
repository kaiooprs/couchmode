import time
import signal
import traceback

from evdev import ecodes as e
from gi.repository import Gtk, GLib

from controller import find_controller


class GtkRunner:

    def __init__(self, input_manager, on_disconnect):
        self.input_manager = input_manager
        self.on_disconnect = on_disconnect

        self.device = None
        self.next_scan = 0

    def disconnect(self):

        if self.device is not None:

            try:
                self.device.close()
            finally:
                self.device = None

                try:
                    self.input_manager.on_disconnect()
                finally:
                    self.on_disconnect()

            print("DualSense disconnected.", flush=True)

        self.next_scan = time.monotonic() + 2

    def poll(self):

        try:
            return self.process_events()

        except OSError as error:
            print(f"Controller error: {error}", flush=True)

            self.disconnect()
            return True

        except Exception:
            traceback.print_exc()
            Gtk.main_quit()
            return True

    def process_events(self):

        if self.device is None:

            # X11 may expose the touchpad before evdev rediscovers the gamepad.
            self.input_manager.tick()

            if time.monotonic() < self.next_scan:
                return True

            self.device = find_controller()

            self.next_scan = time.monotonic() + 2

            if self.device is not None:
                self.input_manager.on_connect(self.device)

                print("DualSense connected.", flush=True)

            return True

        try:
            events = list(self.device.read())

        except BlockingIOError:
            events = []

        for event in events:

            if (
                event.type == e.EV_SYN
                and event.code == e.SYN_DROPPED
            ):
                self.disconnect()
                return True

            self.input_manager.handle_event(event)

        # Transition only after draining the batch, so old button events
        # cannot be delivered to the newly opened overlay.
        self.input_manager.apply_pending_mode()
        self.input_manager.tick()

        return True

    def stop(self):
        Gtk.main_quit()
        return True

    def run(self):

        timer = GLib.timeout_add(8, self.poll)

        sigint = GLib.unix_signal_add(
            GLib.PRIORITY_DEFAULT,
            signal.SIGINT,
            self.stop
        )

        sigterm = GLib.unix_signal_add(
            GLib.PRIORITY_DEFAULT,
            signal.SIGTERM,
            self.stop
        )

        try:
            Gtk.main()

        finally:
            GLib.source_remove(timer)
            GLib.source_remove(sigint)
            GLib.source_remove(sigterm)

            self.disconnect()
