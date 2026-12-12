"""Manual hardware prototype; intentionally independent of main.py."""
import argparse
import os
from pathlib import Path
import select
import signal
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mouse_engine import CursorSensitivity, MouseEngine, normalize_axis
from mouse_buttons import MouseButtons, normalize_trigger
from scroll_engine import ScrollEngine
from backends.x11_pointer import X11Pointer
from instance import single_instance


def run(speed, deadzone, ramp_time=0.7, start_ratio=0.5, scroll_rate=12.0):
    from evdev import ecodes as e
    from controller import find_controller
    if os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland':
        raise RuntimeError('This prototype requires an X11 session.')
    with single_instance():
        device = find_controller()
        if device is None:
            raise RuntimeError('Connect your supported controller first.')
        try:
            axes = (e.ABS_X, e.ABS_Y)
            infos = [device.absinfo(axis) for axis in axes]
            if any(info is None or info.max <= info.min for info in infos):
                raise RuntimeError('Left analog axes are unavailable.')
            scroll_axes = (e.ABS_RX, e.ABS_RY)
            scroll_infos = [device.absinfo(axis) for axis in scroll_axes]
            if any(info is None or info.max <= info.min for info in scroll_infos):
                raise RuntimeError('Right analog axes are unavailable.')
            # Prefer analog pressure; digital-only controllers can use key events.
            capabilities = device.capabilities()
            trigger_axes = {}
            trigger_keys = {}
            for button, axis, key in ((1, e.ABS_RZ, e.BTN_TR2), (3, e.ABS_Z, e.BTN_TL2)):
                if axis in capabilities.get(e.EV_ABS, []):
                    info = device.absinfo(axis)
                    if info is not None and info.max > info.min:
                        trigger_axes[axis] = (button, info)
                        continue
                if key in capabilities.get(e.EV_KEY, []):
                    trigger_keys[key] = button
                else:
                    raise RuntimeError(f'No supported trigger for mouse button {button}.')
            with X11Pointer() as pointer:
                engine = MouseEngine(pointer.move, deadzone, speed, ramp_time, start_ratio)
                buttons = MouseButtons(pointer.button)
                scroll = ScrollEngine(pointer.scroll, max_rate=scroll_rate)
                device.grab()
                try:
                    active = set(device.active_keys())
                    sensitivity_keys = {e.BTN_TL: -1, e.BTN_TR: 1}
                    sensitivity = CursorSensitivity(engine, (
                        direction for key, direction in sensitivity_keys.items()
                        if key in active
                    ))

                    def report_sensitivity():
                        print(f'Cursor sensitivity: {sensitivity.percent}% '
                              f'({sensitivity.initial_speed:g}–{engine.max_speed:g} px/s)', flush=True)
                    for axis, (button, info) in trigger_axes.items():
                        buttons.update(button, normalize_trigger(device.absinfo(axis).value, info.min, info.max))
                    for key, button in trigger_keys.items():
                        buttons.update(button, float(key in active))
                    # A pre-existing held direction must not move the pointer.
                    armed = False
                    values = [device.absinfo(axis).value for axis in axes]
                    scroll_armed = False
                    scroll_values = [device.absinfo(axis).value for axis in scroll_axes]
                    period = 1 / 120
                    last = time.monotonic()
                    deadline = last + period
                    print('Mouse prototype running. Release the stick to start.', flush=True)
                    print('R2: left click/drag; L2: right click. Release triggers to arm.', flush=True)
                    print('Right stick: vertical/horizontal scroll. Release to arm.', flush=True)
                    print('L1 / R1: decrease / increase cursor sensitivity.', flush=True)
                    report_sensitivity()
                    print('Circle or Ctrl+C exits.', flush=True)
                    while True:
                        ready, _, _ = select.select([device.fd], [], [], max(0, deadline - time.monotonic()))
                        if ready:
                            try:
                                events = device.read()
                                for event in events:
                                    if event.type == e.EV_SYN and event.code == e.SYN_DROPPED:
                                        raise RuntimeError('Input synchronization lost; restart prototype.')
                                    if event.type == e.EV_KEY and event.code == e.BTN_EAST and event.value == 1:
                                        return
                                    if event.type == e.EV_KEY and event.code in sensitivity_keys:
                                        if sensitivity.update(sensitivity_keys[event.code], event.value):
                                            report_sensitivity()
                                    if event.type == e.EV_ABS and event.code in axes:
                                        values[axes.index(event.code)] = event.value
                                    if event.type == e.EV_ABS and event.code in scroll_axes:
                                        scroll_values[scroll_axes.index(event.code)] = event.value
                                    if event.type == e.EV_ABS and event.code in trigger_axes:
                                        button, info = trigger_axes[event.code]
                                        buttons.update(button, normalize_trigger(event.value, info.min, info.max))
                                    if event.type == e.EV_KEY and event.code in trigger_keys and event.value in (0, 1):
                                        buttons.update(trigger_keys[event.code], float(event.value))
                            except BlockingIOError:
                                pass
                        now = time.monotonic()
                        if now < deadline:
                            continue
                        x, y = [normalize_axis(v, info.min, info.max) for v, info in zip(values, infos)]
                        if armed:
                            engine.tick(x, y, now - last)
                        elif engine.velocity(x, y) == (0.0, 0.0):
                            armed = True
                        sx, sy = [normalize_axis(v, info.min, info.max) for v, info in zip(scroll_values, scroll_infos)]
                        if scroll_armed:
                            scroll.tick(sx, sy, now - last)
                        elif scroll.neutral(sx, sy):
                            scroll_armed = True
                        last = now
                        deadline += period
                        if deadline <= now:
                            deadline = now + period
                finally:
                    scroll.reset()
                    buttons.release_all()
        finally:
            # Closing evdev also releases its exclusive grab, even on errors.
            device.close()
            print('Controller released.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--speed', type=float, default=700, help='Maximum cursor speed in px/s')
    parser.add_argument('--deadzone', type=float, default=0.15)
    parser.add_argument('--ramp', type=float, default=0.7, help='Seconds to reach maximum speed; 0 disables ramp')
    parser.add_argument('--start-ratio', type=float, default=0.5, help='Initial fraction of maximum speed')
    parser.add_argument('--scroll-rate', type=float, default=12, help='Maximum wheel steps per second (1–60)')
    args = parser.parse_args()
    if not 1 <= args.scroll_rate <= 60:
        parser.error('scroll-rate: 1–60')
    if not 100 <= args.speed <= 5000 or not 0 <= args.deadzone <= 0.5 or not 0 <= args.ramp <= 5 or not 0 < args.start_ratio <= 1:
        parser.error('speed: 100–5000; deadzone: 0–0.5; ramp: 0–5; start-ratio: (0, 1]')
    # Let normal termination unwind the same cleanup as Ctrl+C.
    def terminate(signum, frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, terminate)
    try:
        run(args.speed, args.deadzone, args.ramp, args.start_ratio, args.scroll_rate)
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, ValueError) as error:
        print(f'Prototype stopped: {error}', file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, previous)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
