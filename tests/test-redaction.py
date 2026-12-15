#!/usr/bin/python3 -I
"""Redaction test for the Doctor (brief section 13): plants fake secrets in
text, runs moonrise's redact(), and fails if any of them survives or if
harmless facts (PCI IDs, times, versions) are destroyed. Runs as a normal user.

  tests/test-redaction.py [path/to/moonrise]
"""
import importlib.machinery
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "apps", "moonrise-doctor", "moonrise")
loader = importlib.machinery.SourceFileLoader("moonrise_doctor", path)
spec = importlib.util.spec_from_loader("moonrise_doctor", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

# Fake machine-specific words, as personal_words() would find them.
words = {
    "plantedhost": "[hostname]",
    "zoeplanted": "[user]",
    "Zoe Planted": "[user]",
    "Planted Home WiFi 5G": "[wifi-name]",
    "PF2X9QK7": "[serial]",
    "0123456789abcdef0123456789abcdef": "[machine-id]",
}
words = dict(sorted(words.items(), key=lambda kv: -len(kv[0])))

planted = {
    "user name": "zoeplanted",
    "full name": "Zoe Planted",
    "host name": "plantedhost",
    "Wi-Fi name": "Planted Home WiFi 5G",
    "DMI serial": "PF2X9QK7",
    "machine id": "0123456789abcdef0123456789abcdef",
    "home path user": "/home/otherperson/",
    "user name in a path": "psd/zoeplanted-firefox",
    "MAC": "a4:5e:60:12:34:56",
    "MAC dashes": "A4-5E-60-12-34-57",
    "IPv4": "192.168.1.238",
    "IPv6 full": "2001:db8:85a3:0:0:8a2e:370:7334",
    "IPv6 short": "fe80::1c2b:3aff:fe4d:5e6f",
    "GitHub token": "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "API key": "sk-ant-api03-abcdefghijklmnopqrstuvwxyz012345",
    "AWS key": "AKIAIOSFODNN7EXAMPLE",
    "JWT": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N",
    "password value": "hunter2planted",
    "Wi-Fi psk": "correcthorsebattery",
    "email": "zoe.planted@example.org",
    "USB serial": "AA00BB11CC22",
    "Slack token": "xoxb-1234567890-abcdefghij",
}

text = f"""
Dec 14 16:46:52 plantedhost NetworkManager[812]: <info> device (wlan0): Activation: (wifi) connection 'Planted Home WiFi 5G' complete
Dec 14 16:46:53 plantedhost kernel: wlan0: authenticated with a4:5e:60:12:34:56, also A4-5E-60-12-34-57
inet 192.168.1.238/24 brd 192.168.1.255 and inet6 fe80::1c2b:3aff:fe4d:5e6f/64 and 2001:db8:85a3:0:0:8a2e:370:7334
tmpfs /run/user/1000/psd/zoeplanted-firefox-abc.default
Welcome Zoe Planted (zoeplanted) on /home/zoeplanted/Documents and /home/otherperson/notes.txt
machine-id 0123456789abcdef0123456789abcdef serial PF2X9QK7
export GITHUB_TOKEN=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789
SERVICE_API_KEY="sk-ant-api03-abcdefghijklmnopqrstuvwxyz012345" AWS AKIAIOSFODNN7EXAMPLE
Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N
password=hunter2planted
psk=correcthorsebattery
mail zoe.planted@example.org
  iSerial                 3 AA00BB11CC22
slack xoxb-1234567890-abcdefghij
"""

keep = {
    "PCI ID": "[8086:4e61]",
    "time": "16:46:52",
    "kernel version": "7.3.7-2-cachyos",
    "localhost": "127.0.0.1",
    "driver name": "iwlwifi",
    "placeholder count": "inet",
}
text += "00:02.0 VGA compatible controller [0300]: Intel Corporation JasperLake [UHD Graphics] [8086:4e61] (rev 01)\n"
text += "Kernel: 7.3.7-2-cachyos  dns 127.0.0.1  Kernel driver in use: iwlwifi\n"

out = m.redact(text, words)
fails = 0
for label, secret in planted.items():
    if secret in out:
        print(f"FAIL  {label} survived: {secret}")
        fails += 1
    else:
        print(f"PASS  {label} redacted")
for label, fact in keep.items():
    if fact in out:
        print(f"PASS  {label} kept")
    else:
        print(f"FAIL  {label} destroyed: {fact}")
        fails += 1
if os.environ.get("SHOW"):
    print(out)
print()
print("RESULT: all checks passed" if not fails else f"RESULT: {fails} check(s) FAILED")
sys.exit(1 if fails else 0)
