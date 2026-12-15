"""The MoonriseOS app catalogue: which apps can be offered, and which are installed.

Read-only, runs as the normal user. The privileged helper has its own, stricter
copy of the checks (it trusts nothing the window sends).
"""
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field

CATALOGUE = os.environ.get("MOONRISE_CATALOGUE", "/usr/share/moonrise/app-catalogue.json")

# Sources shown. AUR entries only after the user opts in (brief, section 11);
# "manual" entries have no installable ID.
SHOWN_SOURCES = ("arch", "cachyos", "flathub")
PACMAN_SOURCES = ("arch", "cachyos", "aur")
SOURCE_LABEL = {"arch": "Arch", "flathub": "Flathub", "cachyos": "CachyOS", "aur": "Community (AUR)"}

CATEGORY_ICON = {
    "Browsers": "web-browser-symbolic",
    "Communication": "user-available-symbolic",
    "Mail": "mail-unread-symbolic",
    "Development": "utilities-terminal-symbolic",
    "Games": "input-gaming-symbolic",
    "Graphics and 3D": "applications-graphics-symbolic",
    "Audio": "audio-x-generic-symbolic",
    "Video and media": "camera-video-symbolic",
    "Office and documents": "x-office-document-symbolic",
    "Internet, sync and self-hosting": "folder-download-symbolic",
    "Security and privacy": "channel-secure-symbolic",
    "System and hardware": "applications-system-symbolic",
    "Virtual machines": "computer-symbolic",
}


# Catalogue notes written for us, not for users. MoonriseOS already enables multilib.
HIDDEN_NOTES = {"Needs the multilib repo enabled"}


@dataclass
class App:
    name: str
    category: str
    source: str
    id: str
    note: str = ""
    kde: bool = False
    key: str = field(init=False)

    def __post_init__(self):
        self.key = f"{self.source}:{self.id}"

    @property
    def icon(self):
        return CATEGORY_ICON.get(self.category, "application-x-executable-symbolic")

    @property
    def source_label(self):
        return SOURCE_LABEL.get(self.source, self.source)


def load(path=CATALOGUE, aur=False):
    """Apps that may be shown: verified, from a shown source, with an ID."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    shown = SHOWN_SOURCES + (("aur",) if aur else ())
    apps = []
    for a in data["apps"]:
        if not a.get("verified") or a.get("source") not in shown or not a.get("id"):
            continue
        apps.append(App(a["name"], a["category"], a["source"], a["id"],
                        note="" if a.get("note") in HIDDEN_NOTES else a.get("note", ""), kde=bool(a.get("pulls_kde_libraries"))))
    return apps


def by_key(apps):
    return {a.key: a for a in apps}


def installed_keys():
    """Keys of catalogue-style IDs that are installed now (pacman and Flatpak)."""
    keys = set()
    try:
        out = subprocess.run(["pacman", "-Qq"], capture_output=True, text=True, check=False).stdout
        for p in out.split():
            keys.update(src + ":" + p for src in PACMAN_SOURCES)
    except OSError:
        pass
    if shutil.which("flatpak"):
        try:
            out = subprocess.run(["flatpak", "list", "--app", "--columns=application"],
                                 capture_output=True, text=True, check=False).stdout
            keys.update("flathub:" + p for p in out.split())
        except OSError:
            pass
    return keys
