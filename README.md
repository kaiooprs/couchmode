# CouchMode

**Turn your Linux desktop into a controller-driven console experience.**

CouchMode is a lightweight, open-source Linux desktop companion designed to make gaming and everyday desktop interactions more comfortable with a game controller — without reaching for a physical keyboard or mouse.

Originally built for using a laptop connected to a TV from the couch, CouchMode brings console-style controls to the Linux desktop without requiring Steam.

## Features

- Automatic DualSense detection and reconnection using Linux evdev.
- Configurable controller shortcuts and touchpad toggle.
- System volume and mute controls with Cinnamon's native volume OSD.
- Quick Controls: an animated, controller-driven desktop overlay.
- Built-in virtual keyboard with letters, numbers, symbols, accents and uppercase characters.
- D-pad and analog stick navigation, deadzone handling and automatic key repetition.
- Focus-aware typing into the active application.
- **Soft Resonance:** five original interface sounds with optional audio feedback.
- Single-instance protection and manual desktop autostart support.
- No Steam dependency.

## Getting started

### Dependencies

On Arch Linux and Arch-based distributions, such as EndeavourOS:

```bash
sudo pacman -S python python-evdev python-gobject gtk3 xorg-xinput xdotool libnotify glib2 pipewire wireplumber
```

For optional interface sound effects:

```bash
sudo pacman -S python-pygame
```

CouchMode currently targets Cinnamon on X11 with a working PipeWire/WirePlumber audio session. The user must have permission to read the controller's Linux input device. Do not run CouchMode as root.

### Installation

Clone this repository, enter the repository directory and install the dependencies listed above.

Start CouchMode:

```bash
python src/main.py
```

Connect your DualSense via Bluetooth. CouchMode automatically detects the controller and waits for it to reconnect if disconnected.

To run without interface sounds:

```bash
COUCHMODE_SOUND=0 python src/main.py
```

### Automatic startup

In Cinnamon, open **Startup Applications** and add a new entry named `CouchMode`.

Use the following command, replacing the example path with the absolute path to your repository:

```text
/usr/bin/python /home/YOUR_USERNAME/Projects/couchmode/src/main.py
```

Keep the repository in that location. CouchMode will then start when you log in to your desktop session. No automatic installer is available yet.

## Controls

### Global shortcuts (normal mode)

| Shortcut | Action |
|---|---|
| PS (short press) | Open Quick Controls |
| PS + Triangle | Enable or disable the DualSense touchpad |
| PS + Square | Open the CouchMode virtual keyboard |
| PS + D-pad Up | Increase system volume |
| PS + D-pad Down | Decrease system volume |
| PS + D-pad Left | Toggle mute |

Release the controller buttons after opening an overlay. Long-pressing PS retains the controller's native behavior.

### Quick Controls

Press PS to open the overlay. It provides access to system volume, mute, touchpad toggle and the virtual keyboard.

| Button | Action |
|---|---|
| D-pad | Navigate |
| D-pad Left / Right (volume selected) | Adjust volume |
| Cross (X) | Confirm selected action |
| Circle / PS (short press) | Close overlay |

### Virtual keyboard

Focus a text field in the target application, then press **PS + Square**, or select **Virtual keyboard** in Quick Controls.

| Button | Action |
|---|---|
| D-pad / Left analog stick | Navigate keys |
| Cross (X) | Type selected character |
| Square | Backspace |
| Triangle | Space |
| L1 / R1 | Previous / next layout |
| L2 | Toggle uppercase (Shift) |
| R2 | Enter |
| Circle / PS (short press) | Close keyboard |

Hold Cross, Square or Triangle to repeat a character, delete or insert spaces. The keyboard also supports mouse and touchpad interaction. Switch between Letters, Symbols and Accents layouts using L1 and R1.

The keyboard preserves the focus of the original application and blocks typing if the target window is no longer active. Close the keyboard before using global shortcuts again.

## Customizing shortcuts

Create a personal configuration from the default bindings:

```bash
mkdir -p ~/.config/couchmode
cp -n config/bindings.json ~/.config/couchmode/
```

If `XDG_CONFIG_HOME` is set, use its `couchmode` subdirectory instead.

Example configuration:

```json
{
    "modifier": "PS",
    "bindings": {
        "TRIANGLE": "toggle_touchpad",
        "SQUARE": "toggle_keyboard",
        "DPAD_UP": "volume_up",
        "DPAD_DOWN": "volume_down",
        "DPAD_LEFT": "toggle_mute"
    }
}
```

The personal configuration takes precedence over the repository defaults. Restart CouchMode after editing it. Invalid configurations are rejected.

Supported button names: `PS`, `TRIANGLE`, `SQUARE`, `CROSS`, `CIRCLE`, `L1`, `R1`, `L3`, `R3`, `OPTIONS`, `CREATE`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT`, `DPAD_RIGHT`.

These bindings configure normal-mode shortcuts. The PS tap gesture and overlay navigation are separate from the JSON bindings.

## Compatibility

| Component | Tested environment |
|---|---|
| Operating system | EndeavourOS |
| Desktop environment | Cinnamon |
| Display server | X11 |
| Controller | Sony DualSense |
| Connection | Bluetooth |
| Hardware | Lenovo ThinkPad T480 |

Other distributions, desktop environments, controllers, USB connections and Wayland sessions have not yet been validated.

### Known limitations

- Currently designed for Cinnamon on X11.
- Some games may still receive controller input while CouchMode overlays are open. Exclusive evdev capture does not guarantee isolation from all game input backends.
- Keyboard input relies on X11 and xdotool; compatibility may vary by application and active keyboard layout.
- Transparency, glow and fade animations depend on compositor support.
- Installation and autostart setup are currently manual.

## Development

CouchMode uses a modular Python architecture built on evdev, GTK 3, XInput, xdotool and PipeWire/WirePlumber, with optional Pygame audio. The Quick Controls and virtual keyboard share the same controller input manager, GTK event loop and sound engine.

Run the automated logic tests from the repository root:

```bash
python tools/check_key_repeat.py
python tools/check_integration.py
```

These tests do not replace manual testing with a real controller and desktop session.

The original Soft Resonance audio assets are included in the repository, along with their Python generation tools.

## Roadmap

- [x] Controller detection and automatic reconnection
- [x] Configurable shortcuts and single-instance protection
- [x] Touchpad and system audio controls
- [x] Animated Quick Controls overlay
- [x] Soft Resonance sound design
- [x] Integrated controller-driven virtual keyboard
- [ ] Desktop Mode — analog cursor, scrolling and mouse actions
- [ ] Graphical settings
- [ ] Automated installer and uninstaller
- [ ] First stable release
- [ ] Quick Launcher for favorite applications and games
- [ ] Additional controllers and desktop environments
- [ ] Wayland support investigation

## Contributing

Contributions, suggestions, bug reports and compatibility testing are welcome. When reporting an issue, please include your Linux distribution, desktop environment, display server and controller model.

## Project status

Active development — early-stage, working prototype. Quick Controls and the integrated virtual keyboard are implemented and manually tested on the environment listed above. A stable release has not yet been published here.

**Built for people who want to enjoy their Linux desktop without leaving the couch.**
