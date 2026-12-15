"""The "Set up anti-cheat games" screen (brief section 10), used by Welcome and
App Library.

It only reads facts a normal user can read, explains what will change, and asks
the user to confirm they have their recovery keys. The setup itself is CachyOS's
unchanged eac-setup (package moonrise-eac-tools), opened in a terminal so the
user answers its own questions; /usr/lib/moonrise/moonrise-eac-run runs a full
system update first, so eac-setup's own package installs are never a partial
upgrade. Nothing here enrols keys or changes the boot manager by itself.

Status: unproven. It is the signed chain CachyOS uses; nothing confirms Epic
accepts it on a derivative. The page says so.
"""
import glob
import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

RUNNER = "/usr/lib/moonrise/moonrise-eac-run"
EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
LAUNCHER = "/usr/local/share/applications/cachyos-eac-boot.desktop"
STEAM_DECK = ("Jupiter", "Galileo")

CHANGES = [
    "Secure Boot keys are made for this computer and put in the firmware, together with "
    "Microsoft's keys and the CachyOS anti-cheat certificate.",
    "The boot menu (Limine) is signed with your new key, so Secure Boot can stay on.",
    "A second, signed kernel is installed for games with anti-cheat, with its own firmware boot entry "
    "named \"CachyOS EAC\". Your normal MoonriseOS boot stays the default.",
    "To play, you restart into anti-cheat mode. The next normal restart goes back to MoonriseOS.",
]


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def efi_flag(name):
    data = _read(f"/sys/firmware/efi/efivars/{name}-{EFI_GLOBAL}")
    return None if data is None or len(data) < 5 else data[4] == 1


def facts():
    """(key, ok, title, advice) for each requirement. ok None means unknown."""
    out = []
    uefi = os.path.isdir("/sys/firmware/efi")
    out.append(("uefi", uefi, "Started in UEFI mode",
                "This computer started in legacy (BIOS) mode. Anti-cheat needs UEFI; that means installing again "
                "with UEFI switched on in the firmware settings."))
    tpm = (_read("/sys/class/tpm/tpm0/tpm_version_major") or b"").strip() == b"2"
    out.append(("tpm", tpm, "TPM 2.0",
                "Switch on the TPM in the firmware settings: it is called fTPM on AMD and PTT on Intel."))
    iommu = bool(glob.glob("/sys/firmware/acpi/tables/DMAR*") or glob.glob("/sys/firmware/acpi/tables/IVRS*"))
    out.append(("iommu", iommu, "IOMMU",
                "Switch on the IOMMU in the firmware settings: VT-d on Intel, AMD-Vi or IOMMU on AMD."))
    limine = os.path.exists("/etc/default/limine")
    out.append(("limine", limine, "Limine boot menu",
                "This system does not use MoonriseOS's Limine boot menu, so the setup does not support it."))
    sb = efi_flag("SecureBoot") if uefi else False
    setup = efi_flag("SetupMode") if uefi else None
    if setup:
        sb_title, sb_ok = "Secure Boot is in Setup Mode: ready for new keys", True
    elif sb:
        sb_title, sb_ok = "Secure Boot is on", True
    else:
        sb_title, sb_ok = "Secure Boot is off and not in Setup Mode", None
    out.append(("secureboot", sb_ok, sb_title,
                "The setup needs the firmware in Setup Mode once: in the firmware settings, delete or reset the "
                "Secure Boot keys and leave Secure Boot off. After the setup, switch Secure Boot on."))
    return out


def blockers():
    """Reasons the setup must not be offered at all."""
    out = []
    name = (_read("/sys/class/dmi/id/product_name") or b"").decode(errors="replace").strip()
    if name in STEAM_DECK:
        out.append("Steam Deck is not supported by Easy Anti-Cheat on Linux.")
    cmdline = (_read("/proc/cmdline") or b"").decode(errors="replace")
    if ".snapshots" in cmdline:
        out.append("You started from a snapshot. Restart into your normal system first.")
    if not os.path.exists(RUNNER) or not os.path.exists("/usr/bin/eac-setup"):
        out.append("The setup tool (moonrise-eac-tools) is not installed.")
    return out


def is_set_up():
    return os.path.exists(LAUNCHER)


def in_eac_boot():
    return os.uname().release.endswith("-cachyos-eac")


def terminal(title, *args):
    Gio.Subprocess.new(["kgx", "--title", title, "--", RUNNER, *args], Gio.SubprocessFlags.NONE)


class AntiCheatPage(Adw.PreferencesPage):
    def __init__(self, toasts):
        super().__init__()
        self.toasts = toasts

        g = Adw.PreferencesGroup(
            title="Anti-cheat games",
            description="Some games, such as Fortnite, use Easy Anti-Cheat. On Linux it only runs on a kernel "
                        "signed by a known organisation, with Secure Boot and a TPM. MoonriseOS can set up "
                        "CachyOS's signed anti-cheat kernel for you.")
        self.add(g)
        honest = Adw.ActionRow(title="Not guaranteed",
                               subtitle="This is the same setup CachyOS uses, but nobody has confirmed that games "
                                        "accept it on MoonriseOS. Some games block Linux completely. Check a game on "
                                        "Are We Anti-Cheat Yet first.")
        honest.set_subtitle_lines(0)
        honest.add_prefix(Gtk.Image(icon_name="dialog-information-symbolic"))
        link = Gtk.LinkButton(label="Check a Game", uri="https://areweanticheatyet.com/", valign=Gtk.Align.CENTER)
        honest.add_suffix(link)
        g.add(honest)

        self.checks = Adw.PreferencesGroup(title="This computer",
                                           description="Checked now. Nothing has been changed.")
        self.add(self.checks)
        self.check_rows = []

        g = Adw.PreferencesGroup(title="What the setup changes")
        for text in CHANGES:
            r = Adw.ActionRow(title=text)
            r.set_title_lines(0)
            r.add_prefix(Gtk.Image(icon_name="emblem-system-symbolic"))
            g.add(r)
        self.add(g)

        g = Adw.PreferencesGroup(title="Before you start",
                                 description="Changing Secure Boot keys can make Windows and encrypted disks ask "
                                             "for their recovery keys.")
        self.confirms = []
        for text in ("I have my Windows BitLocker recovery key, or there is no Windows on this computer",
                     "I know the passphrases of any encrypted disks",
                     "I will answer the setup's own questions in the terminal window it opens"):
            r = Adw.SwitchRow(title=text)
            r.set_title_lines(0)
            r.connect("notify::active", lambda *_: self._sync())
            self.confirms.append(r)
            g.add(r)
        self.add(g)

        g = Adw.PreferencesGroup()
        self.blocked = Adw.ActionRow()
        self.blocked.set_title_lines(0)
        self.blocked.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic"))
        g.add(self.blocked)
        box = Gtk.Box(spacing=12, halign=Gtk.Align.END, margin_top=6)
        self.status_btn = Gtk.Button(label="Check Status")
        self.status_btn.connect("clicked", lambda *_: terminal("Anti-cheat status", "status"))
        self.boot_btn = Gtk.Button(label="Restart into Anti-Cheat Mode")
        self.boot_btn.connect("clicked", lambda *_: self._confirm_boot())
        self.setup_btn = Gtk.Button(label="Open the Setup")
        self.setup_btn.add_css_class("suggested-action")
        self.setup_btn.connect("clicked", lambda *_: self._setup())
        for w in (self.status_btn, self.boot_btn, self.setup_btn):
            box.append(w)
        g.add(box)
        self.add(g)
        self.refresh()

    def refresh(self):
        for r in self.check_rows:
            self.checks.remove(r)
        self.check_rows = []
        for _key, ok, title, advice in facts():
            r = Adw.ActionRow(title=title)
            r.set_subtitle_lines(0)
            icon = {True: "object-select-symbolic", False: "window-close-symbolic"}.get(ok, "dialog-question-symbolic")
            img = Gtk.Image(icon_name=icon)
            img.add_css_class({True: "success", False: "error"}.get(ok, "warning"))
            r.add_prefix(img)
            if ok is not True:
                r.set_subtitle(advice)
            self.checks.add(r)
            self.check_rows.append(r)
        if in_eac_boot():
            r = Adw.ActionRow(title="Running in anti-cheat mode now",
                              subtitle="Use Check Status to see every requirement.")
            self.checks.add(r)
            self.check_rows.append(r)
        self._sync()

    def _sync(self):
        reasons = blockers()
        hard = [k for k, ok, *_ in facts() if ok is False]
        if reasons:
            self.blocked.set_title(" ".join(reasons))
        elif hard:
            self.blocked.set_title("Fix the items marked with a cross first, then come back.")
        else:
            self.blocked.set_title("Ready." if all(c.get_active() for c in self.confirms)
                                   else "Turn on the three switches above to continue.")
        self.setup_btn.set_sensitive(not reasons and not hard and all(c.get_active() for c in self.confirms))
        self.setup_btn.set_label("Run the Setup Again" if is_set_up() else "Open the Setup")
        self.boot_btn.set_sensitive(not reasons and is_set_up() and not in_eac_boot())
        self.status_btn.set_sensitive(not reasons)

    def _setup(self):
        terminal("Anti-cheat setup", "setup")
        self.toasts.add_toast(Adw.Toast(title="The setup opened in a terminal window. Come back here when it is done.",
                                        timeout=8))

    def _confirm_boot(self):
        dlg = Adw.AlertDialog(heading="Restart into anti-cheat mode?",
                              body="The computer restarts straight away. Save your work first. The next normal "
                                   "restart goes back to MoonriseOS.")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("restart", "Restart")
        dlg.set_response_appearance("restart", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda d, r: r == "restart" and terminal("Restarting", "boot"))
        dlg.present(self.get_root())
