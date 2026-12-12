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
- Persistent window management: switch windows, toggle fullscreen, show/restore the desktop and close windows with confirmation from the menu.
- Desktop Mode: analog cursor with progressive acceleration, mouse clicks and dragging, two-axis scrolling and adjustable sensitivity.
- Automatic touchpad suspension during Desktop Mode, with restoration of its previous state on exit.
- Virtual keyboard position toggle (top/bottom), with smooth transitions.
- Native visual feedback and optional sounds for Desktop Mode and sensitivity adjustments.
- No Steam dependency.

## Getting started

### Dependencies

On Arch Linux and Arch-based distributions, such as EndeavourOS:

```bash
sudo pacman -S python python-evdev python-gobject gtk3 xorg-xinput xdotool libnotify glib2 pipewire wireplumber wmctrl xorg-xprop libx11 libxtst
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
| PS + Cross (X) | Toggle Desktop Mode |
| PS + Options | Close active window (direct shortcut) |
| PS + R3 | Toggle fullscreen |
| PS + Create | Show / restore desktop |
| PS + L1 / R1 | Previous / next window |

Release the controller buttons after opening an overlay. Long-pressing PS retains the controller's native behavior.

### Quick Controls

Press PS to open the overlay. It provides access to system volume, mute, touchpad toggle, the virtual keyboard, Desktop Mode and a persistent Window management submenu.

| Button | Action |
|---|---|
| D-pad / Left analog stick | Navigate (hold to repeat) |
| Left / Right (volume selected) | Adjust volume |
| Cross (X) | Confirm selected action |
| Circle | Back / close main menu |
| PS (short press) | Close overlay |

The Window management submenu displays the target application and stays open after an action. It supports switching windows, fullscreen, showing/restoring the desktop and closing the selected window. Closing a window through the menu requires confirmation; Cancel is selected by default. The direct PS + Options shortcut does not require the CouchMode confirmation.

### Desktop Mode

Press **PS + Cross (X)** or choose **Desktop Mode** in Quick Controls to use the controller as a mouse.

| Button | Action |
|---|---|
| Left analog stick | Move cursor |
| Right analog stick | Vertical / horizontal scrolling |
| R2 | Left click / hold to drag |
| L2 | Right click |
| L1 / R1 | Decrease / increase cursor sensitivity by 25 percentage points |
| Square | Open virtual keyboard |
| PS (short press) | Open Quick Controls |
| Circle / PS + Cross | Exit Desktop Mode |

The default cursor sensitivity is 125% (437.5–875 px/s at full stick tilt), adjustable from 25% to 250%. The cursor uses a quadratic response to stick tilt and progressive acceleration over 700 ms, with a 15% deadzone. Sensitivity changes persist for the running CouchMode session. The scroll engine responds immediately to directional input and supports up to 12 steps per second with a 20% deadzone.

While Desktop Mode is active, the DualSense touchpad is disabled and cannot be toggled on through CouchMode. Its previous state is restored on exit. Opening Quick Controls or the virtual keyboard temporarily suspends mouse actions; closing either returns to Desktop Mode. Mode transitions and sensitivity changes provide visual and optional sound feedback.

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
| Options | Move keyboard between top and bottom of the screen |
| Circle / PS (short press) | Close keyboard |

Hold Cross, Square or Triangle to repeat a character, delete or insert spaces. The keyboard also supports mouse interaction (and touchpad interaction when enabled outside Desktop Mode). Switch between Letters, Symbols and Accents layouts using L1 and R1. The last keyboard position is remembered during the current CouchMode session.

The keyboard preserves the focus of the original application and blocks typing if the target window is no longer active. Close the keyboard before using global shortcuts again.

## Customizing shortcuts

Create a personal configuration from the default bindings:

```bash
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/couchmode"
mkdir -p "$config_dir"
cp -n config/bindings.json "$config_dir/"
```

If `XDG_CONFIG_HOME` is set, use its `couchmode` subdirectory instead.

Example configuration:

```json
{
    "modifier": "PS",
    "bindings": {
        "TRIANGLE": "toggle_touchpad",
        "CROSS": "toggle_desktop_mode",
        "SQUARE": "toggle_keyboard",
        "DPAD_UP": "volume_up",
        "DPAD_DOWN": "volume_down",
        "DPAD_LEFT": "toggle_mute",
        "OPTIONS": "close_window",
        "R3": "toggle_fullscreen",
        "CREATE": "toggle_desktop",
        "R1": "next_window",
        "L1": "previous_window"
    }
}
```

The personal configuration takes precedence over the repository defaults. Restart CouchMode after editing it. Invalid configurations are rejected. To return to the repository defaults, rename the personal file (if it exists):

```bash
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/couchmode"
mv -i "$config_dir/bindings.json" "$config_dir/bindings.json.bak"
```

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
- Some games may still receive controller input while CouchMode overlays or Desktop Mode are active. Exclusive evdev capture does not guarantee isolation from all game input backends.
- Keyboard input relies on X11 and xdotool; compatibility may vary by application and active keyboard layout.
- Transparency, glow and fade animations depend on compositor support.
- Desktop Mode relies on X11/XTEST. Other controllers and Wayland are not supported or validated yet.
- Forced process termination (such as `kill -9`) can bypass cleanup of simulated mouse buttons and touchpad state.
- Installation and autostart setup are currently manual.

## Development

CouchMode uses a modular Python architecture built on evdev, GTK 3, XInput, X11/XTEST, xdotool, wmctrl and PipeWire/WirePlumber, with optional Pygame audio. The Quick Controls and virtual keyboard share the same controller input manager, GTK event loop and sound engine.

Run the automated logic tests from the repository root:

```bash
python -m compileall -q src tools
python tools/check_key_repeat.py
python tools/check_integration.py
python tools/check_mouse_engine.py
python tools/check_mouse_buttons.py
python tools/check_scroll_engine.py
python tools/check_desktop_mode.py
```

Five optional X11 integration tests are skipped by default because they require an isolated Xvfb display. Do not enable them on your normal desktop session. These tests do not replace manual testing with a real controller and desktop session.

The original Soft Resonance audio assets are included in the repository, along with their Python generation tools.

## Roadmap

- [x] Controller detection and automatic reconnection
- [x] Configurable shortcuts and single-instance protection
- [x] Touchpad and system audio controls
- [x] Animated Quick Controls overlay
- [x] Soft Resonance sound design
- [x] Integrated controller-driven virtual keyboard
- [x] Window management and persistent Quick Controls with analog navigation
- [x] Desktop Mode — analog cursor, scrolling, mouse actions and sensitivity
- [x] Automatic touchpad management and keyboard integration
- [x] Virtual keyboard position toggle
- [ ] Architecture review and cleanup
- [ ] Additional controller support
- [ ] Graphical settings
- [ ] Automated installer and uninstaller
- [ ] First stable release
- [ ] Quick Launcher for favorite applications and games
- [ ] Additional desktop environments
- [ ] Wayland support investigation

## Contributing

Contributions, suggestions, bug reports and compatibility testing are welcome. When reporting an issue, please include your Linux distribution, desktop environment, display server and controller model.

## Project status

Working prototype — development currently paused after completing Desktop Mode and the keyboard positioning refinement. The main features have been manually tested on the environment listed above. A stable release has not yet been published here. The next planned milestone is an architecture review before expanding controller compatibility.

**Built for people who want to enjoy their Linux desktop without leaving the couch.**
