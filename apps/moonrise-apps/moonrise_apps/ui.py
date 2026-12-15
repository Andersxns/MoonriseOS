"""Shared widgets for MoonriseOS Welcome and App Library (GTK 4 + libadwaita)."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

HELPER = "/usr/lib/moonrise/moonrise-app-helper"

CSS = """
.choice-card {
  padding: 18px 12px;
  border-radius: 12px;
  min-width: 150px;
}
.choice-card image { color: alpha(currentColor, 0.8); }
.choice-card:checked {
  background-color: alpha(var(--accent-bg-color), 0.14);
  box-shadow: inset 0 0 0 2px var(--accent-bg-color);
}
.choice-card:checked image { color: var(--accent-color); }
.source-badge {
  font-size: 0.8em;
  font-weight: bold;
  padding: 1px 8px;
  border-radius: 99px;
  background-color: alpha(currentColor, 0.1);
}
.source-badge.flathub { color: var(--accent-color); background-color: alpha(var(--accent-bg-color), 0.15); }
.layout-screen { background-color: alpha(currentColor, 0.08); border-radius: 8px; }
.layout-topbar { background-color: alpha(currentColor, 0.35); border-radius: 8px 8px 0 0; }
.layout-dock { background-color: alpha(currentColor, 0.35); border-radius: 4px; }
.layout-taskbar { background-color: alpha(currentColor, 0.35); border-radius: 0 0 8px 8px; }
.preview-light { background-color: #fafafb; border-radius: 10px; }
.preview-dark { background-color: #222226; border-radius: 10px; }
.preview-bar-light { background-color: #ebebed; border-radius: 10px 10px 0 0; }
.preview-bar-dark { background-color: #2e2e32; border-radius: 10px 10px 0 0; }
.preview-line-light { background-color: #d8d8dc; border-radius: 4px; }
.preview-line-dark { background-color: #47474d; border-radius: 4px; }
.bottom-bar { padding: 12px 18px; }
.hero-title { font-size: 2em; font-weight: 800; }
"""


def load_css():
    provider = Gtk.CssProvider()
    provider.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def reduced_motion():
    return not Gtk.Settings.get_default().get_property("gtk-enable-animations")


class FadePushStack(Gtk.Stack):
    """A stack whose pages fade in while sliding a short way in the direction of
    travel ("fade push"). Honours the system's reduced-motion setting."""

    OFFSET = 56

    def __init__(self):
        super().__init__(transition_type=Gtk.StackTransitionType.CROSSFADE,
                         transition_duration=260, hexpand=True, vexpand=True)
        self._anim = None
        self._history = []

    def push(self, name):
        cur = self.get_visible_child_name()
        if cur and cur != name:
            self._history.append(cur)
        self._go(name, +1)

    def back(self):
        if self._history:
            self._go(self._history.pop(), -1)

    def reset_history(self):
        self._history.clear()

    def can_go_back(self):
        return bool(self._history)

    def _go(self, name, direction):
        child = self.get_child_by_name(name)
        if self._anim:
            self._anim.skip()
        self.set_visible_child_name(name)
        if reduced_motion():
            return

        def step(value):
            off = int(self.OFFSET * (1 - value))
            child.set_margin_start(max(0, off * direction))
            child.set_margin_end(max(0, -off * direction))

        self._anim = Adw.TimedAnimation(widget=child, value_from=0, value_to=1, duration=380,
                                        easing=Adw.Easing.EASE_OUT_CUBIC,
                                        target=Adw.CallbackAnimationTarget.new(step))
        self._anim.play()


def stagger_in(widgets, delay=45, duration=320):
    """Fade widgets in one after another (used for lists and cards)."""
    if reduced_motion():
        return
    for i, w in enumerate(widgets):
        w.set_opacity(0)

        def start(w=w):
            Adw.TimedAnimation(widget=w, value_from=0, value_to=1, duration=duration,
                               easing=Adw.Easing.EASE_OUT_CUBIC,
                               target=Adw.PropertyAnimationTarget.new(w, "opacity")).play()
            return GLib.SOURCE_REMOVE

        GLib.timeout_add(40 + i * delay, start)


def source_badge(app):
    lab = Gtk.Label(label=app.source_label, valign=Gtk.Align.CENTER)
    lab.add_css_class("source-badge")
    lab.add_css_class(app.source)
    return lab


class AppRow(Adw.ActionRow):
    """One app with a tick box, its category icon, source badge and notes."""

    def __init__(self, app, installed, ticked, on_toggle, subtitle=None, on_build=None):
        super().__init__(title=GLib.markup_escape_text(app.name))
        self.app = app
        notes = []
        if subtitle:
            notes.append(subtitle)
        if app.note and app.note not in notes:
            notes.append(app.note)
        if app.kde:
            notes.append("Uses KDE libraries")
        if notes:
            self.set_subtitle(GLib.markup_escape_text(" · ".join(notes)))
        self.add_prefix(Gtk.Image(icon_name=app.icon, pixel_size=24))
        self.add_suffix(source_badge(app))
        if app.source == "aur" and not installed and on_build:
            # Community apps are built one at a time by the user, after reading the script.
            btn = Gtk.Button(label="Build…", valign=Gtk.Align.CENTER,
                             tooltip_text="See the build script, then build it as you, not as root")
            btn.connect("clicked", lambda *_: on_build(app))
            self.add_suffix(btn)
            self.set_activatable_widget(btn)
            self.check = None
            return
        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        self.check.add_css_class("selection-mode")
        if installed:
            tag = Gtk.Label(label="Installed", valign=Gtk.Align.CENTER)
            tag.add_css_class("dim-label")
            tag.add_css_class("caption")
            self.add_suffix(tag)
        self.check.set_active(ticked)
        self.check.connect("toggled", lambda c: on_toggle(app, c.get_active()))
        self.add_suffix(self.check)
        self.set_activatable_widget(self.check)


class InstallView(Gtk.Box):
    """Runs the helper through pkexec and shows progress per app."""

    def __init__(self, on_finished):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                         margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
        self.on_finished = on_finished
        self.title = Gtk.Label(label="Installing", xalign=0)
        self.title.add_css_class("title-1")
        self.phase = Gtk.Label(label="Waiting for your password…", xalign=0, wrap=True)
        self.phase.add_css_class("dim-label")
        self.bar = Gtk.ProgressBar()
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("boxed-list")
        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(self.list)
        self.log = Gtk.TextView(editable=False, monospace=True, cursor_visible=False,
                                wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8, left_margin=8)
        logscroll = Gtk.ScrolledWindow(min_content_height=140, max_content_height=140)
        logscroll.set_child(self.log)
        self.logscroll = logscroll
        exp = Gtk.Expander(label="Details")
        exp.set_child(logscroll)
        for w in (self.title, self.phase, self.bar, scroller, exp):
            self.append(w)
        self.rows = {}
        self.pulse = 0
        self.on_message = None  # called with (kind, text) for other @@ lines

    def start(self, action, apps, title, helper=HELPER, args=None):
        self.title.set_label(title)
        self.rows.clear()
        while (r := self.list.get_row_at_index(0)) is not None:
            self.list.remove(r)
        for app in apps:
            row = Adw.ActionRow(title=GLib.markup_escape_text(app.name))
            row.add_prefix(Gtk.Image(icon_name=app.icon, pixel_size=24))
            status = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=200)
            status.add_named(Gtk.Label(label="Waiting", css_classes=["dim-label", "caption"]), "waiting")
            status.add_named(Adw.Spinner(), "working")
            status.add_named(Gtk.Image(icon_name="object-select-symbolic", css_classes=["success"]), "done")
            status.add_named(Gtk.Image(icon_name="dialog-error-symbolic", css_classes=["error"]), "failed")
            row.add_suffix(status)
            self.list.append(row)
            self.rows[app.key] = status
        stagger_in([self.list.get_row_at_index(i) for i in range(len(apps))])
        self.total = max(len(apps), 1)
        self.finished_items = 0
        self.bar.set_fraction(0)
        self.result = None
        self.phase.set_label("Waiting for your password…")
        argv = ["pkexec", helper, action] + ([a.key for a in apps] if args is None else list(args))
        proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE)
        self.proc = proc
        self.stream = Gio.DataInputStream.new(proc.get_stdout_pipe())
        self.pulse = GLib.timeout_add(120, self._pulse)
        self._read()
        proc.wait_async(None, self._exited)

    def _pulse(self):
        if self.finished_items == 0:
            self.bar.pulse()
        return GLib.SOURCE_CONTINUE

    def _read(self):
        self.stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self._got_line)

    def _got_line(self, stream, res):
        try:
            line, _ = stream.read_line_finish_utf8(res)
        except GLib.Error:
            line = None
        if line is None:
            return
        self._handle(line)
        self._read()

    def _handle(self, line):
        if line.startswith("@@"):
            parts = line[2:].split(" ", 2)
            kind = parts[0]
            if kind == "phase" and len(parts) > 1:
                self.phase.set_label(" ".join(parts[1:]) + "…")
            elif kind == "item" and len(parts) == 3:
                status, key = parts[1], parts[2]
                if key in self.rows:
                    self.rows[key].set_visible_child_name(status)
                    if status in ("done", "failed"):
                        self.finished_items += 1
                        self.bar.set_fraction(self.finished_items / self.total)
            elif kind == "result" and len(parts) > 1:
                self.result = parts[1]
            elif self.on_message:
                self.on_message(kind, line[2 + len(kind):].strip())
            return
        buf = self.log.get_buffer()
        buf.insert(buf.get_end_iter(), line + "\n")
        adj = self.logscroll.get_vadjustment()
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()) or False)

    def _exited(self, proc, res):
        try:
            proc.wait_finish(res)
        except GLib.Error:
            pass
        if self.pulse:
            GLib.source_remove(self.pulse)
            self.pulse = 0
        code = proc.get_exit_status() if proc.get_if_exited() else -1
        if code in (126, 127) and self.result is None:
            outcome = "cancelled"
        elif code == 0:
            outcome = "ok"
        else:
            outcome = "failed"
        self.bar.set_fraction(1 if outcome == "ok" else self.bar.get_fraction())
        self.on_finished(outcome)
