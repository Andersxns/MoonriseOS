#!/usr/bin/python3 -I
"""Re-check every ID in data/app-catalogue.json (brief section 11). Run before
each release, as a normal user. Read-only: it only reports.

  tools/check-catalogue.py [--arch x86_64|aarch64] [catalogue.json]

- arch / cachyos: `pacman -Si` against this machine's sync databases (refresh
  them first with the system's normal update; this script never runs -Sy).
  The package must exist for the architecture or be "any".
- flathub: Flathub's public API (/api/v2/summary/ID) must list the architecture.
- aur: the AUR RPC must know the package.
- manual: listed, never checked (needs a person).

Exit code 1 if any entry marked verified is missing now.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "moonrise-catalogue-check"}


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read(5_000_000))
    except urllib.error.HTTPError as e:
        return e.code, None


def pacman_info(names):
    """{name: architecture} for the names pacman knows."""
    out = {}
    if not names:
        return out
    p = subprocess.run(["pacman", "-Si", "--"] + sorted(set(names)), capture_output=True, text=True,
                       env={"PATH": "/usr/bin", "LC_ALL": "C"})
    name = None
    for line in p.stdout.splitlines():
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if key == "Name":
            name = val
        elif key == "Architecture" and name:
            out[name] = val
    return out


def main(argv):
    arch = "x86_64"
    path = os.path.join(HERE, "..", "data", "app-catalogue.json")
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--arch" and args:
            arch = args.pop(0)
        else:
            path = a
    with open(path) as f:
        data = json.load(f)
    apps = data["apps"]
    print(f"Checking {len(apps)} entries for {arch} (catalogue says verified on {data.get('verified_on', '?')})\n")

    pk = pacman_info([a["id"] for a in apps if a["source"] in ("arch", "cachyos") and a.get("id")])
    aur_names = [a["id"] for a in apps if a["source"] == "aur" and a.get("id")]
    aur = set()
    for i in range(0, len(aur_names), 100):
        q = "&".join("arg[]=" + urllib.parse.quote(n) for n in aur_names[i:i + 100])
        status, res = get_json("https://aur.archlinux.org/rpc/v5/info?" + q)
        if status == 200 and res:
            aur.update(r["Name"] for r in res.get("results", []))

    bad_verified, now_ok, counts = [], [], {"ok": 0, "missing": 0, "unchecked": 0}
    for a in apps:
        src, ident, verified = a["source"], a.get("id") or "-", a.get("verified", False)
        if src in ("arch", "cachyos"):
            ok = pk.get(ident) in (arch, "any")
            why = f"pacman: {pk.get(ident, 'not found')}"
        elif src == "flathub":
            status, res = get_json("https://flathub.org/api/v2/summary/" + urllib.parse.quote(ident))
            ok = status == 200 and arch in (res or {}).get("arches", [])
            why = f"Flathub: HTTP {status}" + (f", arches {res.get('arches')}" if res else "")
            time.sleep(0.2)  # be gentle with Flathub
        elif src == "aur":
            ok = ident in aur
            why = "AUR: found" if ok else "AUR: not found"
        else:
            counts["unchecked"] += 1
            print(f"SKIP     {src:8} {ident:45} {a['name']} (needs a person)")
            continue
        counts["ok" if ok else "missing"] += 1
        if ok and not verified:
            now_ok.append(a)
        if not ok:
            flag = "MISSING" if verified else "absent "
            print(f"{flag}  {src:8} {ident:45} {a['name']} ({why})")
            if verified:
                bad_verified.append(a)

    print(f"\n{counts['ok']} found, {counts['missing']} not found, {counts['unchecked']} not checkable")
    for a in now_ok:
        print(f"now found (marked unverified): {a['source']}:{a['id']} {a['name']}")
    if bad_verified:
        print(f"RESULT: {len(bad_verified)} entr{'y' if len(bad_verified) == 1 else 'ies'} marked verified are missing now")
        return 1
    print("RESULT: every entry marked verified still exists")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
