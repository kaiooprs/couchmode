# CouchMode

**Turn your Linux desktop into a controller-driven console experience.**

CouchMode is a lightweight Linux project designed to make desktop navigation and gaming more comfortable using a game controller.

Originally developed to solve a simple problem: using a laptop connected to a TV without having to reach for a keyboard or mouse.

## Features

- DualSense controller detection through Linux evdev.
- Controller-based desktop shortcuts.
- Toggle the DualSense touchpad between gaming and desktop navigation.
- Open and close the native Cinnamon virtual keyboard.
- Automatic controller detection and reconnection handling.
- Desktop autostart support.
- No Steam dependency.

## Controller shortcuts

| Shortcut | Action |
|---|---|
| PS + Triangle | Toggle controller touchpad |
| PS + Square | Toggle virtual keyboard |

## Compatibility

CouchMode is currently an early proof of concept.

| Component | Tested environment |
|---|---|
| Operating system | EndeavourOS |
| Desktop environment | Cinnamon |
| Display server | X11 |
| Controller | Sony DualSense |
| Connection | Bluetooth |
| Hardware | Lenovo ThinkPad T480 |

Other Linux distributions, desktop environments, controllers, USB connections and Wayland sessions have not yet been validated.

## Dependencies

- Python 3
- python-evdev
- xinput
- Bash
- notify-send
- Cinnamon D-Bus command interface

On Arch Linux and Arch-based distributions:

```bash
sudo pacman -S python-evdev xorg-xinput libnotify
```

## Installation

Clone the repository and enter its directory.

Copy the current scripts:

```bash
mkdir -p ~/.local/bin

cp src/dualsense-shortcuts.py ~/.local/bin/
cp src/dualsense-toggle ~/.local/bin/

chmod +x ~/.local/bin/dualsense-toggle
```

Run CouchMode:

```bash
python ~/.local/bin/dualsense-shortcuts.py
```

Connect your DualSense controller and test the shortcuts.

Automatic startup can be configured through Cinnamon's Startup Applications settings.

## How it works

CouchMode listens for controller input events using Python and evdev.

When a configured button combination is detected, it executes the corresponding desktop action.

The current implementation uses XInput for touchpad management and Cinnamon's D-Bus interface for virtual keyboard control.

## Roadmap

- [x] DualSense input detection
- [x] Touchpad toggle
- [x] Virtual keyboard shortcut
- [x] Autostart configuration
- [ ] Controller reconnection validation
- [ ] Single-instance protection
- [ ] Configurable button combinations
- [ ] Volume control
- [ ] Window management
- [ ] Controller battery indicator
- [ ] Console-style overlay
- [ ] Application launcher
- [ ] Support for other controllers
- [ ] Support for other desktop environments
- [ ] Investigate Wayland compatibility

## Known limitations

- Currently designed for Cinnamon and X11.
- Controller shortcuts may also be received by running games.
- Multiple running instances may trigger actions more than once.
- Reconnection and automatic startup after reboot still require validation.
- Installation is currently manual.

## Contributing

Contributions, suggestions, bug reports and compatibility testing are welcome.

One of the project's long-term goals is to support different Linux desktop environments, display servers and game controllers.

## Project status

Early development — v0.1.0 prototype.

Built for people who want to enjoy their Linux desktop without leaving the couch.