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

## Development

CouchMode now uses a modular architecture that separates
controller input, shortcut handling, instance management
and desktop-specific integrations.

To run the modular implementation directly from the repository:

    python src/main.py

The legacy scripts are temporarily retained for compatibility
with the original installation method.

## Customizing shortcuts

CouchMode supports configurable controller shortcuts through a JSON configuration file.

To create a personal configuration:

```bash
mkdir -p ~/.config/couchmode
cp -n config/bindings.json ~/.config/couchmode/
```

Example configuration:

```json
{
    "modifier": "L1",
    "bindings": {
        "TRIANGLE": "toggle_touchpad",
        "SQUARE": "toggle_keyboard"
    }
}
```

The user configuration takes precedence over the default configuration.

Supported modifiers and buttons:

`PS`, `TRIANGLE`, `SQUARE`, `CROSS`, `CIRCLE`, `L1`, `R1`, `L3`, `R3`, `OPTIONS`, `CREATE`.

Available actions:

- `toggle_touchpad`
- `toggle_keyboard`

Invalid configurations are rejected with an error message.

Restart CouchMode after modifying the configuration.

Controller shortcuts are not intercepted exclusively and may also be received by running games.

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

- Currently tested only on Cinnamon with X11.
- Controller shortcuts may also be received by running games.
- Installation is currently manual.
- Other desktop environments and controllers are not yet supported.
- The modular implementation has not yet been integrated
  into the autostart configuration.

## Contributing

Contributions, suggestions, bug reports and compatibility testing are welcome.

One of the project's long-term goals is to support different Linux desktop environments, display servers and game controllers.

## Project status

Early development — v0.1.0 prototype.

Built for people who want to enjoy their Linux desktop without leaving the couch.