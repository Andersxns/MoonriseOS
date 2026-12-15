"""Tweaks page for App Library: a few reversible switches, each saying what it
changes. System switches go through the app helper (pkexec)."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import tweaks  # noqa: E402
from .ui import HELPER  # noqa: E402


def layout_preview(name):
    """A small drawing of the layout: screen, top bar, dock or taskbar."""
    frame = Gtk.Overlay(width_request=120, height_request=72)
    screen = Gtk.Box(css_classes=["layout-screen"])
    frame.set_child(screen)
    if name != "taskbar":
        top = Gtk.Box(height_request=6, valign=Gtk.Align.START, css_classes=["layout-topbar"])
        frame.add_overlay(top)
    if name == "dock":
        dock = Gtk.Box(height_request=10, width_request=56, halign=Gtk.Align.CENTER, valign=Gtk.Align.END,
                       margin_bottom=5, css_classes=["layout-dock"])
        frame.add_overlay(dock)
    elif name == "taskbar":
        bar = Gtk.Box(height_request=10, valign=Gtk.Align.END, css_classes=["layout-taskbar"])
        frame.add_overlay(bar)
    return frame


class TweaksPage(Adw.PreferencesPage):
    def __init__(self, toasts):
        super().__init__()
        self.toasts = toasts
        self.busy = False

        # Desktop layout
        g = Adw.PreferencesGroup(title="Desktop layout",
                                 description="Changes straight away. Change it back here at any time.")
        self.layout_checks = {}
        first = None
        for key in tweaks.available_layouts():
            title, desc, _ = tweaks.LAYOUTS[key]
            row = Adw.ActionRow(title=title, subtitle=desc)
            row.set_subtitle_lines(2)
            row.add_prefix(layout_preview(key))
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            if first:
                check.set_group(first)
            first = first or check
            check.connect("toggled", self.on_layout, key)
            row.add_suffix(check)
            row.set_activatable_widget(check)
            self.layout_checks[key] = check
            g.add(row)
        self.add(g)

        # Look
        g = Adw.PreferencesGroup(title="Look")
        self.clean = Adw.SwitchRow(title="Clean GNOME look",
                                   subtitle="Uses GNOME's own wallpaper, blue accent and the Clean layout. "
                                            "Turning it off puts back exactly what you had.")
        self.clean.connect("notify::active", self.on_clean)
        g.add(self.clean)
        self.add(g)

        # System (needs the administrator password)
        g = Adw.PreferencesGroup(title="System", description="These ask for your password.")
        self.snap = Adw.SwitchRow(title="Automatic snapshots",
                                  subtitle="Saves a copy of the system before and after every update or install, "
                                           "so you can go back from the boot menu. Recommended.")
        self.snap.set_sensitive(tweaks.snapshots_supported())
        if not tweaks.snapshots_supported():
            self.snap.set_subtitle("Needs the Btrfs file system (the installer's default).")
        self.snap.connect("notify::active", self.on_system, "auto-snapshots")
        self.weekly = Adw.SwitchRow(title="Weekly cleanup",
                                    subtitle="Once a week, deletes old downloaded package files, keeping the newest three "
                                             "of each so you can still go back a version.")
        self.weekly.connect("notify::active", self.on_system, "weekly-cleanup")
        self.game = Adw.SwitchRow(title="Game mode",
                                  subtitle="Installs GameMode. A game started with it gets the processor's full "
                                           "speed while it runs. In Steam, set a game's launch options to "
                                           "gamemoderun %command%. Turning it off removes GameMode again.")
        self.game.set_subtitle_lines(4)
        self.game.connect("notify::active", self.on_system, "game-mode")
        g.add(self.snap)
        g.add(self.weekly)
        g.add(self.game)
        self.add(g)
        self.refresh()

    def refresh(self):
        self.loading = True
        cur = tweaks.current_layout()
        if cur in self.layout_checks:
            self.layout_checks[cur].set_active(True)
        self.clean.set_active(tweaks.clean_look_active())
        self.snap.set_active(tweaks.auto_snapshots_on() and tweaks.snapshots_supported())
        self.weekly.set_active(tweaks.weekly_cleanup_on())
        self.game.set_active(tweaks.game_mode_on())
        self.loading = False

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=4))

    def on_layout(self, check, key):
        if self.loading or not check.get_active():
            return
        tweaks.set_layout(key)
        self.toast(f"Layout: {tweaks.LAYOUTS[key][0]}")

    def on_clean(self, row, _pspec):
        if self.loading:
            return
        tweaks.set_clean_look(row.get_active())
        self.toast("Clean GNOME look on" if row.get_active() else "Moonrise look back")
        self.refresh()

    def on_system(self, row, _pspec, name):
        if self.loading or self.busy:
            return
        on = row.get_active()
        self.busy = True
        row.set_sensitive(False)
        self.toast("Working… this can take a few minutes" if name == "game-mode" else "Working…")
        proc = Gio.Subprocess.new(["pkexec", HELPER, "tweak", name, "on" if on else "off"],
                                  Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        proc.communicate_utf8_async(None, None, self.on_system_done, row, name, on)

    def on_system_done(self, proc, res, row, name, on):
        try:
            _, out, _ = proc.communicate_utf8_finish(res)
        except GLib.Error:
            out = ""
        code = proc.get_exit_status() if proc.get_if_exited() else -1
        self.busy = False
        row.set_sensitive(True)
        label = row.get_title()
        if code == 0:
            self.toast(f"{label}: {'on' if on else 'off'}")
        elif code in (126, 127):
            self.toast("Cancelled. Nothing was changed.")
        else:
            lines = [x for x in (out or "").splitlines() if x.strip() and not x.startswith("@@")]
            reason = lines[-1].replace("moonrise-app-helper: ", "") if lines else "see moonrise changes"
            self.toast(f"Could not change {label.lower()}: {reason}")
        self.refresh()
