# RitikTheme

**Day & night wallpapers, on autopilot.** A friendly command-line app for **Windows, macOS and Linux** that changes your desktop wallpaper by time of day. Add as many wallpapers as you like, give each a start time (12-hour clock, e.g. `6:30 AM`), and RitikTheme does the rest, even after a restart.

```
  ╭────────────────────────────────────────────────────────────╮
  │                    R i t i k T h e m e                     │
  │            Day & Night wallpapers, on autopilot            │
  │                           v1.0.0                           │
  ╰────────────────────────────────────────────────────────────╯

  Now 04:16 PM   Scheduler ● RUNNING   Auto-start ON   Wallpapers 3

   1  Add a wallpaper
   2  My schedule
   ...
```

## Features

- **Any number of wallpapers**, each with its own start time. A wallpaper stays until the next one's time. The schedule wraps around midnight automatically.
- **12-hour clock everywhere**: `6:30 AM`, `7pm`, `630 pm`, `noon`, `midnight`. (24-hour input like `18:30` works too.) A bare `6:30` is rejected on purpose, because it could mean morning or evening.
- **Add by path, drag-and-drop, or browse**: type the location, drop the file into the terminal, or type `browse` to pick it from your folders.
- **Friendly errors**: a wrong path gets a gentle message asking you to add some other wallpaper, never a stack trace.
- **Accurate timing**: the scheduler wakes exactly at each change time (not on a coarse poll), and notices when the laptop wakes from sleep or the clock jumps.
- **Starts at login**, applies the right wallpaper immediately, and retries for a few seconds while your desktop finishes loading.
- **Safe copies**: each wallpaper is copied into RitikTheme's own folder, so moving or deleting the original never breaks your schedule.
- **Zero dependencies**: pure Python standard library.

## Install

You need **Python 3.8 or newer**.

```bash
# Recommended (works the same on Windows, macOS, Linux)
pipx install git+https://github.com/<your-username>/RitikTheme

# or, from a clone of this repository
pip install .
```

Then run:

```bash
ritiktheme
```

No install at all? From the repository folder you can run `python -m ritiktheme` (keep the folder where it is, because auto-start points to it).

## Quick start

```bash
ritiktheme                       # open the menu
```

1. Choose **1. Add a wallpaper**, give a location (or `browse`) and a start time such as `6:30 AM`.
2. Add another one, for example `6:30 PM`.
3. Choose **5. Start scheduler**. That's it. It now runs in the background and starts by itself at every login.

### Commands (for scripts and power users)

```bash
ritiktheme add ~/Pictures/day.png   --at "6:30 AM" --name Sunrise
ritiktheme add ~/Pictures/night.png --at "6:30 PM" --name Night
ritiktheme list
ritiktheme time 2 "7:15 PM"          # change wallpaper #2's start time
ritiktheme remove 2
ritiktheme start                     # start in the background + auto-start at login
ritiktheme stop                      # stop + turn auto-start off
ritiktheme restart
ritiktheme status
ritiktheme apply                     # apply the right wallpaper once, right now
ritiktheme autostart on|off
ritiktheme doctor                    # diagnostics, handy for bug reports
```

## Supported desktops

| System  | How the wallpaper is set | Auto-start |
|---------|--------------------------|------------|
| Windows 10/11 | `SystemParametersInfo` (built in) | Startup-folder script (no console window) |
| macOS   | AppleScript (`System Events`, Finder fallback) | LaunchAgent |
| Linux   | XFCE, Cinnamon (Linux Mint), GNOME/Ubuntu/Pop!_OS, MATE, KDE Plasma, Sway, LXQt/LXDE, plus `feh`/`nitrogen` | `~/.config/autostart` |

Image types: PNG, JPG, BMP, GIF, TIFF (+ WebP on Linux/macOS, HEIC on macOS).

**macOS note:** the first time, macOS may ask to let Terminal control "System Events". Click *Allow*.

## Where things live

| | Location |
|---|---|
| Windows | `%APPDATA%\RitikTheme` |
| macOS | `~/Library/Application Support/RitikTheme` |
| Linux | `~/.config/ritiktheme` |

That folder holds `config.json`, your wallpaper copies, and `ritiktheme.log` (look here if something misbehaves).

## Uninstall

```bash
ritiktheme stop          # stops the scheduler and removes auto-start
pipx uninstall ritiktheme   # or: pip uninstall ritiktheme
```

Optionally delete the folder from the table above.

## Development

```bash
python -m unittest discover -s tests -v
```

Setting `RITIKTHEME_BACKEND=dummy` makes the app write the chosen wallpaper path to a text file instead of touching the real desktop, and `RITIKTHEME_HOME=/some/folder` relocates all settings. Both are used by the tests. GitHub Actions runs the suite on Ubuntu, macOS and Windows.

## License

MIT, see [LICENSE](LICENSE).
