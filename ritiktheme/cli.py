"""RitikTheme command line app: interactive menu + scriptable sub-commands."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from . import (
    __version__,
    autostart,
    browse,
    daemon,
    lock,
    manager,
    paths,
    schedule,
    service,
    store,
    timeutil,
    ui,
    validators,
    wallpaper,
)
from .errors import StoreError, UserError, WallpaperError
from .store import Config, Entry
from .timeutil import format_duration, format_time, parse_time


# ============================================================================ shared views
def _now() -> datetime:
    return datetime.now()


def _file_size(p: Path) -> str:
    try:
        n = p.stat().st_size
    except OSError:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return ""


def render_schedule(cfg: Config) -> None:
    items = manager.entries_in_order(cfg)
    if not items:
        ui.panel(
            f"{ui.FLOWER} Nothing scheduled yet",
            ["Your schedule is empty."],
            ui.yellow,
            "Choose \"Add a wallpaper\" to get started.",
        )
        return
    now = _now()
    active = schedule.active_entry(cfg.entries, schedule.minute_of_day(now))
    rows = []
    for i, e in enumerate(items, start=1):
        end = schedule.span_end(cfg.entries, e)
        span = "All day" if end is None else f"{format_time(e.start)} {ui.ARROW} {format_time(end)}"
        is_active = active is not None and e.id == active.id
        marker = ui.green(ui.DOT) if is_active else " "
        missing = not os.path.isfile(e.path)
        shown = Path(e.original).name if e.original else Path(e.path).name
        shown = ui.shorten(shown, 26) + (ui.red("  (file missing!)") if missing else "")
        name = ui.bold(ui.shorten(e.name, 18)) if is_active else ui.shorten(e.name, 18)
        rows.append([str(i), marker, span, name, shown])
    ui.table(["#", "", "TIME", "NAME", "FILE"], rows, ["r", "l", "l", "l", "l"])
    if active is not None:
        print("\n  " + ui.dim(f"{ui.DOT} = showing right now"))


def _status_bar(cfg: Config) -> None:
    pid = lock.running_pid()
    running = ui.green(f"{ui.DOT} RUNNING") if pid else ui.red(f"{ui.DOT} STOPPED")
    auto = ui.green("ON") if autostart.is_enabled() else ui.dim("OFF")
    n = len(cfg.entries)
    print()
    print(
        f"  Now {ui.bold(format_time(schedule.minute_of_day(_now())))}   "
        f"Scheduler {running}   Auto-start {auto}   "
        f"Wallpapers {ui.bold(str(n))}"
    )


def _next_change_text(cfg: Config) -> Optional[str]:
    nxt = schedule.next_change(cfg.entries, _now())
    if not nxt:
        return None
    entry, when = nxt
    secs = (when - _now()).total_seconds()
    return f"{format_time(entry.start)}  ({entry.name}, in {format_duration(secs)})"


def _apply_quietly(cfg: Config) -> None:
    """After a change, show the right wallpaper straight away - but only if the scheduler is on."""
    if lock.running_pid():
        try:
            daemon.apply_now(cfg)
        except WallpaperError:
            pass  # the background scheduler keeps retrying and logs the reason


# ============================================================================ actions
def action_add(cfg: Config, path_text: Optional[str] = None, time_text: Optional[str] = None,
               name: Optional[str] = None, interactive: bool = True) -> Optional[Entry]:
    if interactive:
        ui.section("Add a wallpaper")

    # ---- 1. where is the picture?
    source: Optional[Path] = None
    while source is None:
        if path_text is None:
            print("  " + ui.dim("Type or drag-and-drop the picture's location, or type ") + ui.bold("browse")
                  + ui.dim(" to pick it from your folders (c = cancel)."))
            raw = ui.ask("Wallpaper location")
        else:
            raw = path_text
        low = raw.strip().lower()
        if low in ("c", "cancel", "q"):
            return None
        if low in ("b", "browse"):
            chosen = browse.browse()
            if not chosen:
                continue
            raw = chosen
        elif low == "gui":
            chosen = browse.gui_pick()
            if not chosen:
                ui.info("No file was chosen. Try 'browse' instead.")
                continue
            raw = chosen
        try:
            source = validators.resolve_image_path(raw)
        except UserError as err:
            if not interactive or path_text is not None:
                raise  # scripted use: main() shows the message once
            ui.sweet_error(err)
    ui.info(f"Found it: {ui.bold(source.name)} {ui.dim('(' + _file_size(source) + ')')}")

    # ---- 2. when should it start?
    taken = ", ".join(format_time(e.start) for e in manager.entries_in_order(cfg))
    minutes: Optional[int] = None
    while minutes is None:
        if time_text is None:
            print()
            if taken:
                print("  " + ui.dim(f"Already used: {taken}"))
            print("  " + ui.dim(f"It stays on screen until the next wallpaper's time. Examples: {timeutil.EXAMPLES}"))
            raw_t = ui.ask("Start time")
        else:
            raw_t = time_text
        if raw_t.strip().lower() in ("c", "cancel"):
            return None
        try:
            minutes = parse_time(raw_t)
            manager.check_time_free(cfg, minutes)
        except UserError as err:
            minutes = None
            if not interactive or time_text is not None:
                raise
            ui.sweet_error(err)
    ui.info(f"Starts at {ui.bold(format_time(minutes))}")

    # ---- 3. name
    if name is None and interactive:
        print()
        name = ui.ask("Give it a name", default=source.stem[:40])
    entry = manager.add_entry(cfg, source, minutes, name or "")

    ui.ok(
        f"\"{entry.name}\" will show from {format_time(entry.start)}.",
        [f"{len(cfg.entries)} wallpaper(s) in your schedule."],
    )
    _apply_quietly(cfg)
    return entry


def action_remove(cfg: Config, ref: Optional[str] = None, interactive: bool = True) -> None:
    if interactive:
        ui.section("Remove a wallpaper")
        if not cfg.entries:
            ui.warn("There's nothing to remove yet.")
            return
        render_schedule(cfg)
        print()
        ref = ui.ask("Which number should I remove? (Enter = cancel)")
        if not ref:
            return
    entry = manager.find(cfg, ref or "")
    if interactive and not ui.confirm(f"Remove \"{entry.name}\" ({format_time(entry.start)})?", default=False):
        ui.info("Okay, I kept it.")
        return
    manager.remove_entry(cfg, entry)
    ui.ok(f"Removed \"{entry.name}\".")
    _apply_quietly(cfg)


def action_time(cfg: Config, ref: Optional[str] = None, time_text: Optional[str] = None,
                interactive: bool = True) -> None:
    if interactive:
        ui.section("Change a wallpaper's time")
        if not cfg.entries:
            ui.warn("There's nothing to change yet.")
            return
        render_schedule(cfg)
        print()
        ref = ui.ask("Which number? (Enter = cancel)")
        if not ref:
            return
    entry = manager.find(cfg, ref or "")
    minutes: Optional[int] = None
    while minutes is None:
        raw = time_text if time_text is not None else ui.ask(
            f"New start time for \"{entry.name}\" (now {format_time(entry.start)}, e.g. 7:15 AM)"
        )
        if raw.strip().lower() in ("c", "cancel", ""):
            return
        try:
            minutes = parse_time(raw)
            manager.set_time(cfg, entry, minutes)
        except UserError as err:
            minutes = None
            if not interactive or time_text is not None:
                raise
            ui.sweet_error(err)
            time_text = None
    ui.ok(f"\"{entry.name}\" now starts at {format_time(entry.start)}.")
    _apply_quietly(cfg)


def action_start(cfg: Config) -> None:
    if not cfg.entries:
        raise UserError(
            "There are no wallpapers to schedule yet.",
            hint="Please add at least one wallpaper first, then start the scheduler.",
        )
    applied = None
    try:
        applied = daemon.apply_now(cfg)  # instant feedback, before the background job is even up
    except WallpaperError as exc:
        ui.warn(f"I couldn't change the wallpaper yet: {exc}",
                "The scheduler will keep trying in the background.")
    already = lock.running_pid()
    pid = service.start()
    autostart.enable()
    cfg.enabled = True
    store.save(cfg)
    lines = []
    if applied:
        lines.append(f"Showing \"{applied.name}\" right now.")
    nxt = _next_change_text(cfg)
    if nxt:
        lines.append(f"Next change: {nxt}")
    lines.append("It will also start by itself every time you log in.")
    ui.ok("Scheduler is already running." if already else f"Scheduler started (process {pid}).", lines)


def action_stop(cfg: Config) -> None:
    was = service.stop()
    autostart.disable()
    cfg.enabled = False
    store.save(cfg)
    if was:
        ui.ok("Scheduler stopped.", ["Auto-start is off too. You can change your wallpaper by hand now."])
    else:
        ui.info("The scheduler wasn't running. Auto-start is off.")


def action_toggle_autostart(cfg: Config) -> None:
    if autostart.is_enabled():
        autostart.disable()
        cfg.enabled = False
        store.save(cfg)
        ui.ok("Auto-start is now OFF.", ["RitikTheme will no longer start when you log in."])
    else:
        autostart.enable()
        cfg.enabled = True
        store.save(cfg)
        ui.ok("Auto-start is now ON.", ["RitikTheme will start by itself when you log in."])


def action_apply(cfg: Config) -> None:
    if not cfg.entries:
        raise UserError("There are no wallpapers yet.", hint="Add one first, then I can apply it.")
    entry = daemon.apply_now(cfg)
    if entry is None:
        raise UserError(
            "None of your wallpaper files could be found any more.",
            hint="Please add some other wallpaper.",
        )
    ui.ok(f"Applied \"{entry.name}\".")


def action_status(cfg: Config) -> None:
    ui.section("Status")
    pid = lock.running_pid()
    now = _now()
    lines = [
        f"Time now     : {format_time(schedule.minute_of_day(now))}",
        f"Scheduler    : {'RUNNING (process ' + str(pid) + ')' if pid else 'STOPPED'}",
        f"Auto-start   : {'ON' if autostart.is_enabled() else 'OFF'}",
        f"Wallpapers   : {len(cfg.entries)}",
    ]
    active = schedule.active_entry(cfg.entries, schedule.minute_of_day(now))
    if active:
        lines.append(f"Showing now  : {active.name}")
    nxt = _next_change_text(cfg)
    if nxt:
        lines.append(f"Next change  : {nxt}")
    missing = [e for e in cfg.entries if not os.path.isfile(e.path)]
    for e in missing:
        lines.append(f"WARNING      : file for \"{e.name}\" is missing")
    ui.panel(f"{ui.DOT} RitikTheme", lines, ui.green if pid else ui.yellow)
    if cfg.entries:
        print()
        render_schedule(cfg)
    if cfg.enabled and not pid:
        print()
        ui.warn("Auto-start is on, but the scheduler isn't running right now.",
                "Choose \"Start scheduler\" to wake it up.")


def action_doctor() -> None:
    ui.section("Doctor")
    lines = [
        f"RitikTheme   : v{__version__}",
        f"Python       : {sys.version.split()[0]} ({sys.executable})",
        f"System       : {sys.platform}",
        f"Wallpaper via: {wallpaper.backend_name()}",
        f"Settings dir : {paths.config_dir()}",
        f"Log file     : {paths.log_file()}",
        f"Auto-start   : {'installed' if autostart.is_enabled() else 'not installed'}",
        f"Scheduler    : {'running' if lock.running_pid() else 'not running'}",
    ]
    ui.panel(f"{ui.TICK} Everything I can see", lines, ui.cyan)


# ============================================================================ interactive menu
MENU = (
    ("1", "Add a wallpaper"),
    ("2", "My schedule"),
    ("3", "Change a wallpaper's time"),
    ("4", "Remove a wallpaper"),
    ("5", "Start scheduler"),
    ("6", "Stop scheduler"),
    ("7", "Status"),
    ("8", "Apply the right wallpaper now"),
    ("9", "Turn auto-start on/off"),
    ("0", "Exit"),
)


def menu() -> int:
    while True:
        try:
            cfg = store.load()
        except StoreError as exc:
            ui.sweet_error(UserError("I couldn't read your settings just now.", str(exc)))
            return 1
        ui.clear()
        ui.banner()
        _status_bar(cfg)
        print()
        for key, label in MENU:
            print(f"   {ui.bold(ui.cyan(key))}  {label}")
        print()
        try:
            choice = ui.ask("Choose an option").lower()
        except ui.Cancelled:
            break
        if choice in ("0", "q", "quit", "exit"):
            break
        try:
            if choice == "1":
                action_add(cfg)
            elif choice == "2":
                ui.section("My schedule")
                render_schedule(cfg)
            elif choice == "3":
                action_time(cfg)
            elif choice == "4":
                action_remove(cfg)
            elif choice == "5":
                action_start(cfg)
            elif choice == "6":
                action_stop(cfg)
            elif choice == "7":
                action_status(cfg)
            elif choice == "8":
                action_apply(cfg)
            elif choice == "9":
                action_toggle_autostart(cfg)
            else:
                ui.info("Please type a number from the menu (0-9).")
                continue
        except ui.Cancelled:
            continue
        except UserError as err:
            ui.sweet_error(err)
        except WallpaperError as exc:
            ui.sweet_error(UserError(f"Your desktop didn't accept the wallpaper: {exc}"))
        ui.pause()
    print()
    ui.info("Bye! Your wallpapers will keep changing on time. " + ui.FLOWER)
    return 0


# ============================================================================ sub-commands
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ritiktheme",
        description="RitikTheme - switch your wallpaper automatically by time of day.",
        epilog="Run with no command to open the interactive menu.",
    )
    p.add_argument("--version", action="version", version=f"RitikTheme {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    sub.add_parser("menu", help="open the interactive menu (default)")

    a = sub.add_parser("add", help="add a wallpaper:  add PATH --at \"6:30 AM\"")
    a.add_argument("path", nargs="?", help="location of the picture")
    a.add_argument("--at", dest="at", help="start time, e.g. \"6:30 AM\" or \"7 PM\"")
    a.add_argument("--name", help="a friendly name")

    sub.add_parser("list", help="show your schedule")

    r = sub.add_parser("remove", help="remove a wallpaper by its number")
    r.add_argument("ref", help="number from 'list'")

    t = sub.add_parser("time", help="change a wallpaper's start time:  time 2 \"7:15 AM\"")
    t.add_argument("ref", help="number from 'list'")
    t.add_argument("at", help="new start time")

    sub.add_parser("start", help="start the background scheduler (and auto-start at login)")
    sub.add_parser("stop", help="stop the scheduler (and turn auto-start off)")
    sub.add_parser("restart", help="stop, then start again")
    sub.add_parser("status", help="show what is happening right now")
    sub.add_parser("apply", help="apply the right wallpaper once, right now")

    au = sub.add_parser("autostart", help="turn auto-start at login on or off")
    au.add_argument("state", choices=("on", "off"))

    sub.add_parser("doctor", help="print diagnostic information")

    run = sub.add_parser("run", help=argparse.SUPPRESS)
    run.add_argument("--login", action="store_true", help=argparse.SUPPRESS)
    return p


def _dispatch(args: argparse.Namespace) -> int:
    cmd = args.cmd

    if cmd == "run":  # background process entry (no printing: may run without a console)
        return daemon.run(login=args.login)

    if cmd is None or cmd == "menu":
        if not (sys.stdin and sys.stdin.isatty()):
            build_parser().print_help()
            return 0
        return menu()

    cfg = store.load()

    if cmd == "add":
        interactive = bool(args.path is None or args.at is None)
        if interactive and not (sys.stdin and sys.stdin.isatty()):
            raise UserError("I need both a location and a time.", hint='Example: ritiktheme add pic.png --at "6:30 AM"')
        action_add(cfg, args.path, args.at, args.name, interactive=interactive)
    elif cmd == "list":
        render_schedule(cfg)
    elif cmd == "remove":
        action_remove(cfg, args.ref, interactive=False)
    elif cmd == "time":
        action_time(cfg, args.ref, args.at, interactive=False)
    elif cmd == "start":
        action_start(cfg)
    elif cmd == "stop":
        action_stop(cfg)
    elif cmd == "restart":
        action_stop(cfg)
        action_start(store.load())
    elif cmd == "status":
        action_status(cfg)
    elif cmd == "apply":
        action_apply(cfg)
    elif cmd == "autostart":
        if args.state == "on":
            autostart.enable()
            cfg.enabled = True
            store.save(cfg)
            ui.ok("Auto-start is now ON.")
        else:
            autostart.disable()
            cfg.enabled = False
            store.save(cfg)
            ui.ok("Auto-start is now OFF.")
    elif cmd == "doctor":
        action_doctor()
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _dispatch(args)
    except UserError as err:
        ui.sweet_error(err)
        return 1
    except WallpaperError as exc:
        ui.sweet_error(UserError(f"Your desktop didn't accept the wallpaper: {exc}"))
        return 1
    except StoreError as exc:
        ui.sweet_error(UserError("I couldn't read or save your settings just now.", str(exc)))
        return 1
    except BrokenPipeError:  # e.g. `ritiktheme list | head` - exit quietly
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        return 0
    except (ui.Cancelled, KeyboardInterrupt):
        print()
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
