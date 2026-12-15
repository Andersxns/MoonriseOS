"""Reversible tweaks (brief sections 8 and 11): desktop layout, Clean GNOME
look, automatic snapshots and weekly cleanup.

Layout and Clean GNOME look change only the user's own settings. The two
system switches go through the app helper (`tweak NAME on|off`)."""
import json
import os
import subprocess

from gi.repository import Gio, GLib

DOCK = "dash-to-dock@micxgx.gmail.com"
PANEL = "dash-to-panel@jderose9.github.com"
TRAY = "appindicatorsupport@rgcjonas.gmail.com"
EXT_DIR = "/usr/share/gnome-shell/extensions"

# name: (title, description, extensions turned on)
LAYOUTS = {
    "dock": ("Dock", "Apps along the bottom of the screen, always one click away.", [DOCK]),
    "clean": ("Clean", "Plain GNOME: open Activities to see your apps.", []),
    "taskbar": ("Taskbar", "One bar with apps, open windows, clock and tray, like Windows.", [PANEL]),
}
STATE = os.path.join(GLib.get_user_config_dir(), "moonrise", "tweaks.json")
SNAP_PAC_INI = "/etc/snap-pac.ini"
SNAP_MARK = "# moonrise-tweak: automatic snapshots off"
GNOME_WALLPAPER = "/usr/share/backgrounds/gnome/adwaita-l.jxl"
GNOME_WALLPAPER_DARK = "/usr/share/backgrounds/gnome/adwaita-d.jxl"


def _shell():
    return Gio.Settings.new("org.gnome.shell")


def available_layouts():
    """Layouts whose extension is installed (Clean is always there)."""
    return [k for k, (_, _, ext) in LAYOUTS.items() if all(os.path.isdir(os.path.join(EXT_DIR, e)) for e in ext)]


def current_layout():
    enabled = _shell().get_strv("enabled-extensions")
    if PANEL in enabled:
        return "taskbar"
    if DOCK in enabled:
        return "dock"
    return "clean"


def set_layout(name):
    if name not in LAYOUTS:
        raise ValueError(name)
    s = _shell()
    enabled = [e for e in s.get_strv("enabled-extensions") if e not in (DOCK, PANEL)]
    enabled += LAYOUTS[name][2]
    if PANEL in LAYOUTS[name][2]:
        _quiet_panel_notice()
    s.set_strv("enabled-extensions", enabled)
    if s.get_boolean("disable-user-extensions"):
        s.set_boolean("disable-user-extensions", False)


def _quiet_panel_notice():
    """Dash to Panel announces "has been updated!" whenever its stored version
    differs from the installed one, which on a new system is every first start.
    Record the installed version first, so only real updates are announced."""
    try:
        with open(os.path.join(EXT_DIR, PANEL, "metadata.json"), encoding="utf-8") as f:
            version = int(json.load(f)["version"])
        src = Gio.SettingsSchemaSource.get_default()
        schema = src.lookup("org.gnome.shell.extensions.dash-to-panel", True) if src else None
        if schema and schema.has_key("extension-version"):
            Gio.Settings.new("org.gnome.shell.extensions.dash-to-panel").set_int("extension-version", version)
    except (OSError, ValueError, KeyError, TypeError, GLib.Error):
        pass


def _load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(data, f, indent=1)


CLEAN_KEYS = [("org.gnome.desktop.background", "picture-uri"), ("org.gnome.desktop.background", "picture-uri-dark"),
              ("org.gnome.desktop.background", "picture-options"), ("org.gnome.desktop.background", "primary-color"),
              ("org.gnome.desktop.screensaver", "picture-uri"), ("org.gnome.desktop.screensaver", "picture-options"),
              ("org.gnome.desktop.screensaver", "primary-color"), ("org.gnome.desktop.interface", "accent-color")]


def clean_look_active():
    return "clean_look" in _load()


def set_clean_look(on):
    """On: GNOME's own wallpaper (or a plain colour), blue accent, Clean layout.
    Off: puts back exactly what was there before."""
    data = _load()
    if on:
        if "clean_look" in data:
            return
        saved = {f"{schema} {key}": Gio.Settings.new(schema).get_value(key).print_(False) for schema, key in CLEAN_KEYS}
        saved["layout"] = current_layout()
        data["clean_look"] = saved
        _save(data)
        bg = Gio.Settings.new("org.gnome.desktop.background")
        ss = Gio.Settings.new("org.gnome.desktop.screensaver")
        if os.path.exists(GNOME_WALLPAPER):
            light = "file://" + GNOME_WALLPAPER
            dark = "file://" + (GNOME_WALLPAPER_DARK if os.path.exists(GNOME_WALLPAPER_DARK) else GNOME_WALLPAPER)
            for s in (bg, ss):
                s.set_string("picture-options", "zoom")
            bg.set_string("picture-uri", light)
            bg.set_string("picture-uri-dark", dark)
            ss.set_string("picture-uri", dark)
        else:
            for s in (bg, ss):
                s.set_string("picture-options", "none")
                s.set_string("primary-color", "#241f31")
        Gio.Settings.new("org.gnome.desktop.interface").set_string("accent-color", "blue")
        set_layout("clean")
    else:
        saved = data.pop("clean_look", None)
        if not saved:
            return
        for schema, key in CLEAN_KEYS:
            text = saved.get(f"{schema} {key}")
            if text is not None:
                s = Gio.Settings.new(schema)
                s.set_value(key, GLib.Variant.parse(s.get_value(key).get_type(), text, None, None))
        if saved.get("layout") in LAYOUTS:
            set_layout(saved["layout"])
        _save(data)


def auto_snapshots_on():
    try:
        with open(SNAP_PAC_INI) as f:
            return SNAP_MARK not in f.read()
    except OSError:
        return os.path.exists("/usr/share/libalpm/hooks/05-snap-pac-pre.hook")


def snapshots_supported():
    return os.path.exists("/etc/snapper/configs/root") and os.path.exists("/usr/share/libalpm/hooks/05-snap-pac-pre.hook")


def weekly_cleanup_on():
    p = subprocess.run(["systemctl", "is-enabled", "paccache.timer"], capture_output=True, text=True,
                       env={"PATH": "/usr/bin", "LC_ALL": "C.UTF-8"})
    return p.stdout.strip() == "enabled"


def game_mode_on():
    """GameMode is installed (Feral's daemon that games ask for full speed)."""
    try:
        return subprocess.run(["pacman", "-Qq", "gamemode"], capture_output=True).returncode == 0
    except OSError:
        return False
