import subprocess
import os

from backends.x11_input import get_active_window


def close_active_window():

    try:
        window_id = get_active_window()

        if window_id <= 0:
            raise RuntimeError("No active window found.")

        subprocess.run(
            ["wmctrl", "-i", "-c", hex(window_id)],
            check=True,
            timeout=2
        )

        print(
            f"Close requested for window: {hex(window_id)}",
            flush=True
        )

    except (ValueError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(
            f"Unable to close active window: {error}"
        ) from error

def toggle_fullscreen():

    try:
        window_id = get_active_window()

        if window_id <= 0:
            raise RuntimeError("No active window found.")

        subprocess.run(
            [
                "wmctrl",
                "-i",
                "-r",
                hex(window_id),
                "-b",
                "toggle,fullscreen"
            ],
            check=True,
            timeout=2
        )

        print(
            f"Fullscreen toggle requested: {hex(window_id)}",
            flush=True
        )

    except (ValueError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(
            f"Unable to toggle fullscreen: {error}"
        ) from error

def is_desktop_visible():

    result = subprocess.run(
        ["wmctrl", "-m"],
        capture_output=True,
        text=True,
        check=True,
        timeout=2,
        env={**os.environ, "LC_ALL": "C"}
    )

    for line in result.stdout.splitlines():

        if line.startswith(
            'Window manager\'s "showing the desktop" mode:'
        ):

            state = line.rsplit(":", 1)[1].strip()

            if state == "ON":
                return True

            if state == "OFF":
                return False

    raise RuntimeError(
        "Unable to determine desktop visibility."
    )


def toggle_desktop():

    try:

        visible = is_desktop_visible()

        state = "off" if visible else "on"

        subprocess.run(
            ["wmctrl", "-k", state],
            check=True,
            timeout=2
        )

        print(
            f"Show desktop requested: {state.upper()}",
            flush=True
        )

    except subprocess.TimeoutExpired as error:

        raise RuntimeError(
            f"Unable to toggle desktop: {error}"
        ) from error


def query(*args):

    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        check=True,
        timeout=2,
        env={**os.environ, "LC_ALL": "C"}
    )

    return result.stdout


def get_current_workspace():

    for line in query("wmctrl", "-d").splitlines():

        fields = line.split()

        if len(fields) >= 2 and fields[1] == "*":
            return int(fields[0])

    raise RuntimeError(
        "Unable to determine current workspace."
    )


def is_switchable_window(window_id):

    try:

        properties = query(
            "xprop",
            "-id",
            hex(window_id),
            "_NET_WM_WINDOW_TYPE",
            "_NET_WM_STATE"
        )

    except subprocess.CalledProcessError:
        # Window may have been closed.
        return False

    excluded = (
        "_NET_WM_WINDOW_TYPE_DESKTOP",
        "_NET_WM_WINDOW_TYPE_DOCK",
        "_NET_WM_WINDOW_TYPE_NOTIFICATION",
        "_NET_WM_WINDOW_TYPE_SPLASH",
        "_NET_WM_WINDOW_TYPE_MENU",
        "_NET_WM_WINDOW_TYPE_TOOLBAR",
        "_NET_WM_STATE_SKIP_TASKBAR"
    )

    return not any(
        prop in properties for prop in excluded
    )


def get_switchable_windows():

    workspace = get_current_workspace()

    windows = []

    for line in query("wmctrl", "-lp").splitlines():

        fields = line.split(maxsplit=4)

        if len(fields) < 4:
            continue

        window_id = int(fields[0], 16)
        desktop = int(fields[1])
        pid = int(fields[2])

        if desktop not in (-1, workspace):
            continue

        # Ignore CouchMode's own windows.
        if pid == os.getpid():
            continue

        if not is_switchable_window(window_id):
            continue

        windows.append(window_id)

    return windows


def switch_window(direction):

    try:

        windows = get_switchable_windows()

        if not windows:
            return

        try:
            active = get_active_window()

        except subprocess.CalledProcessError:
            active = None

        if active in windows:

            current = windows.index(active)

            target = windows[
                (current + direction) % len(windows)
            ]

        else:

            target = (
                windows[0]
                if direction > 0
                else windows[-1]
            )

        if target == active:
            return

        query(
            "wmctrl",
            "-i",
            "-a",
            hex(target)
        )

        print(
            f"Window activation requested: {hex(target)}",
            flush=True
        )

    except (ValueError, subprocess.TimeoutExpired) as error:

        raise RuntimeError(
            f"Unable to switch window: {error}"
        ) from error


# Quick Controls operates on the captured window, not the active overlay.
def menu_target_title(target):
    if not target:
        return "No active window"
    try:
        title = query("xdotool", "getwindowname", str(target))
        title = " ".join(title.split())
        return title[:140] or "Untitled window"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return "Window unavailable"


def perform_menu_action(action, target):
    try:
        if action == "toggle_desktop":
            toggle_desktop()
            return

        windows = get_switchable_windows()
        if action in ("close_window", "toggle_fullscreen"):
            if target not in windows:
                raise RuntimeError("The original window is no longer available.")
            if action == "close_window":
                query("wmctrl", "-i", "-c", hex(target))
            else:
                query("wmctrl", "-i", "-r", hex(target), "-b", "toggle,fullscreen")
            return

        if action in ("next_window", "previous_window"):
            if not windows:
                return
            step = 1 if action == "next_window" else -1
            if target in windows:
                destination = windows[(windows.index(target) + step) % len(windows)]
            else:
                destination = windows[0 if step > 0 else -1]
            if destination != target:
                query("wmctrl", "-i", "-a", hex(destination))
            return

        raise RuntimeError("Unknown window action.")
    except (ValueError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"Unable to perform window action: {error}") from error

# Persistent Quick Controls session. The overlay does not take keyboard focus.
class PersistentWindowSession:
    def __init__(self):
        self.target = None
        self.desktop = False
        self.restore_target = None
        self.pending = None

    def active_application(self, windows=None):
        if windows is None:
            windows = get_switchable_windows()
        try:
            active = get_active_window()
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return active if active in windows else None

    def refresh(self):
        self.desktop = is_desktop_visible()
        self.target = None if self.desktop else self.active_application()
        if not self.desktop:
            self.restore_target = None
        return self.target

    def title(self):
        return 'Desktop' if self.desktop else menu_target_title(self.target)

    def cancel(self):
        # An already submitted X11 request cannot be undone. Never send a
        # deferred activation after the controller disconnects or menu closes.
        self.pending = None

    def begin(self, action, displayed_target):
        if self.pending is not None:
            raise RuntimeError('A window operation is already pending.')
        desktop = is_desktop_visible()
        windows = get_switchable_windows()
        active = None if desktop else self.active_application(windows)
        self.desktop, self.target = desktop, active
        if action in ('close_window', 'toggle_fullscreen'):
            if displayed_target is None or displayed_target != active:
                raise RuntimeError('The selected window is no longer active. Select again.')
            if action == 'close_window':
                query('wmctrl', '-i', '-c', hex(displayed_target))
                self.pending = ('close', displayed_target)
            else:
                properties = query('xprop', '-id', hex(displayed_target), '_NET_WM_STATE')
                wanted = '_NET_WM_STATE_FULLSCREEN' not in properties
                query('wmctrl', '-i', '-r', hex(displayed_target), '-b',
                      ('add' if wanted else 'remove') + ',fullscreen')
                self.pending = ('fullscreen', displayed_target, wanted)
            return
        if action == 'toggle_desktop':
            if not desktop:
                self.restore_target = active
                query('wmctrl', '-k', 'on')
                self.pending = ('desktop_on',)
            else:
                destination = self.restore_target if self.restore_target in windows else None
                query('wmctrl', '-k', 'off')
                self.pending = ('desktop_off', destination)
            return
        if action in ('next_window', 'previous_window'):
            if not windows:
                return
            step = 1 if action == 'next_window' else -1
            destination = (windows[(windows.index(active) + step) % len(windows)]
                           if active in windows else windows[0 if step > 0 else -1])
            if desktop:
                query('wmctrl', '-k', 'off')
                self.pending = ('desktop_off', destination)
            elif destination != active:
                query('wmctrl', '-i', '-a', hex(destination))
                self.pending = ('activate', destination)
            return
        raise RuntimeError('Unknown window action.')

    def poll(self):
        """Return True when the submitted request has settled; never sleep."""
        if self.pending is None:
            return True
        kind, *args = self.pending
        desktop = is_desktop_visible()
        if kind == 'desktop_on':
            done = desktop
        elif kind == 'desktop_off':
            if desktop:
                return False
            destination, = args
            windows = get_switchable_windows()
            if destination in windows and self.active_application(windows) != destination:
                query('wmctrl', '-i', '-a', hex(destination))
                self.pending = ('activate', destination)
                return False
            done = True
        elif kind == 'activate':
            destination, = args
            windows = get_switchable_windows()
            if destination not in windows:
                raise RuntimeError('The requested window disappeared.')
            done = not desktop and self.active_application(windows) == destination
        elif kind == 'close':
            original, = args
            windows = get_switchable_windows()
            # A normal close can show an unsaved-document dialog or be refused.
            done = original not in windows or self.active_application(windows) != original
        elif kind == 'fullscreen':
            original, wanted = args
            properties = query('xprop', '-id', hex(original), '_NET_WM_STATE')
            done = ('_NET_WM_STATE_FULLSCREEN' in properties) == wanted
        else:
            raise RuntimeError('Unknown pending window operation.')
        if done:
            self.pending = None
        return done
