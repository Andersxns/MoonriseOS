"""Community (AUR) apps: opt-in, warned, built by the user, never by root.

The AUR holds build scripts written by anyone, and it has had malicious
uploads. So the App Library only shows AUR entries after the user opts in,
downloads the build script into ~/.cache/moonrise/aur/, shows it in full, and
then runs makepkg in a terminal as the user (/usr/lib/moonrise/moonrise-aur-build).
makepkg asks for the user's own password through sudo when it installs
build dependencies and the finished package. Nothing here runs as root.
"""
import io
import json
import os
import re
import shutil
import tarfile
import threading
import urllib.parse
import urllib.request

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

RPC = "https://aur.archlinux.org/rpc/v5/info?arg[]="
SNAPSHOT = "https://aur.archlinux.org/cgit/aur.git/snapshot/{}.tar.gz"
PAGE = "https://aur.archlinux.org/packages/{}"
BUILDER = "/usr/lib/moonrise/moonrise-aur-build"
NAME_RE = re.compile(r"^[a-z0-9@_+][a-z0-9@._+-]{0,127}$")
CONFIG = os.path.join(GLib.get_user_config_dir(), "moonrise", "app-library.json")
CACHE = os.path.join(GLib.get_user_cache_dir(), "moonrise", "aur")
MAX_SNAPSHOT = 20 * 1024 * 1024
UA = {"User-Agent": "moonrise-app-library/0.1"}

WARNING = ("Community apps come from the Arch User Repository (AUR). Anyone can upload "
           "to it, nobody checks the uploads, and it has had harmful packages. Each app "
           "is built on this computer from a build script. Before building, App Library "
           "shows you that script. Only build apps you trust.")


def enabled():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f).get("show_aur") is True
    except (OSError, ValueError, AttributeError):
        return False


def set_enabled(on):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    try:
        with open(CONFIG, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["show_aur"] = bool(on)
    tmp = CONFIG + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, CONFIG)


def _get(url, limit):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("download too large")
    return data


def fetch(name):
    """Package facts and its build files. Returns (info, folder). Raises on error."""
    if not NAME_RE.match(name):
        raise ValueError("bad package name")
    res = json.loads(_get(RPC + urllib.parse.quote(name), 1_000_000))
    hits = [r for r in res.get("results", []) if r.get("Name") == name]
    if not hits:
        raise LookupError(f"{name} is no longer in the AUR")
    info = hits[0]
    base = info.get("PackageBase") or name
    if not NAME_RE.match(base):
        raise ValueError("bad package base")
    blob = _get(SNAPSHOT.format(urllib.parse.quote(base)), MAX_SNAPSHOT)
    os.makedirs(CACHE, exist_ok=True)
    folder = os.path.join(CACHE, base)
    if os.path.lexists(folder):
        shutil.rmtree(folder)
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        # "data" filter: no absolute paths, no links out, no devices, no setuid.
        for m in tar.getmembers():
            if m.name != base and not m.name.startswith(base + "/"):
                raise ValueError("unexpected file in the download: " + m.name[:80])
        tar.extractall(CACHE, filter="data")
    if not os.path.isfile(os.path.join(folder, "PKGBUILD")):
        raise ValueError("the download has no PKGBUILD")
    return info, folder


def _facts(info):
    import datetime
    out = []
    m = info.get("Maintainer")
    out.append(("Maintainer", m if m else "none (orphaned)"))
    out.append(("Votes", str(info.get("NumVotes", 0))))
    if info.get("LastModified"):
        out.append(("Last changed", datetime.date.fromtimestamp(info["LastModified"]).isoformat()))
    if info.get("OutOfDate"):
        out.append(("Flagged", "out of date"))
    return out


class BuildDialog(Adw.Dialog):
    """Download, show the build script, and build in a terminal on request."""

    def __init__(self, app, on_done):
        super().__init__(title=f"Build {app.name}", content_width=760, content_height=640)
        self.app = app
        self.on_done = on_done
        self.folder = None
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        self.stack = Gtk.Stack()
        spin = Adw.StatusPage(title="Downloading the build script…")
        spin.set_child(Gtk.Spinner(spinning=True, width_request=32, height_request=32))
        self.stack.add_named(spin, "wait")
        self.error = Adw.StatusPage(icon_name="dialog-warning-symbolic", title="Could not download it")
        self.stack.add_named(self.error, "error")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=12, margin_bottom=12,
                      margin_start=18, margin_end=18)
        warn = Gtk.Label(label=WARNING, wrap=True, xalign=0)
        box.append(warn)
        self.facts = Gtk.Label(xalign=0, wrap=True, selectable=True, can_focus=False)
        self.facts.add_css_class("dim-label")
        box.append(self.facts)
        self.text = Gtk.TextView(editable=False, monospace=True, cursor_visible=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=8, bottom_margin=8,
                                 left_margin=8, right_margin=8)
        sc = Gtk.ScrolledWindow(vexpand=True, child=self.text)
        sc.add_css_class("card")
        box.append(sc)
        self.trust = Gtk.CheckButton(label="I have read this build script and I trust it")
        box.append(self.trust)
        row = Gtk.Box(spacing=12, halign=Gtk.Align.END)
        page = Gtk.LinkButton(label="Open its AUR page", uri=PAGE.format(app.id))
        row.append(page)
        self.build = Gtk.Button(label="Build and Install", sensitive=False)
        self.build.add_css_class("suggested-action")
        self.trust.connect("toggled", lambda c: self.build.set_sensitive(c.get_active()))
        self.build.connect("clicked", lambda *_: self._build())
        row.append(self.build)
        box.append(row)
        self.stack.add_named(box, "show")
        tv.set_content(self.stack)
        self.set_child(tv)
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            info, folder = fetch(self.app.id)
            with open(os.path.join(folder, "PKGBUILD"), encoding="utf-8", errors="replace") as f:
                text = f.read(500_000)
            extra = sorted(n for n in os.listdir(folder) if n not in ("PKGBUILD", ".SRCINFO", ".gitignore"))
            GLib.idle_add(self._show, info, folder, text, extra)
        except Exception as e:  # network, JSON, tar: all reported the same way
            GLib.idle_add(self._fail, str(e))

    def _fail(self, msg):
        self.error.set_description(msg)
        self.stack.set_visible_child_name("error")

    def _show(self, info, folder, text, extra):
        self.folder = folder
        facts = "   ".join(f"{k}: {v}" for k, v in _facts(info))
        if extra:
            facts += "\nOther files the build uses (in " + folder + "): " + ", ".join(extra)
        self.facts.set_label(facts)
        self.text.get_buffer().set_text(text)
        self.stack.set_visible_child_name("show")

    def _build(self):
        if os.geteuid() == 0 or not self.folder:
            return
        try:
            Gio.Subprocess.new(["kgx", "--title", f"Building {self.app.name}", "--", BUILDER, self.folder],
                               Gio.SubprocessFlags.NONE)
        except GLib.Error as e:
            self._fail(e.message)
            return
        self.close()
        self.on_done(self.app)
