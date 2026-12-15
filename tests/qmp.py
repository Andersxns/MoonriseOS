#!/usr/bin/env python3
"""Drive a Moonrise test VM through its QMP socket.

Usage: tests/qmp.py NAME COMMAND [args]
  shot FILE.png          screenshot
  key KEY [KEY...]       press keys together (QEMU qcodes, e.g. ctrl alt t, ret, tab)
  type TEXT              type text (US layout)
  click X Y [right]      click at screen pixel X,Y (needs --res to match, default 1366x768)
  dclick X Y             double click
  move X Y               move pointer
  scroll N               scroll wheel (negative = up)
  quit                   power off at once
  powerdown              ACPI power button
  status                 VM run state
"""
import json
import os
import socket
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = (int(v) for v in os.environ.get("VM_RES", "1366x768").split("x"))

KEYMAP = {
    " ": "spc", "\n": "ret", "\t": "tab", "-": "minus", "=": "equal", "[": "bracket_left",
    "]": "bracket_right", ";": "semicolon", "'": "apostrophe", "`": "grave_accent",
    "\\": "backslash", ",": "comma", ".": "dot", "/": "slash",
}
SHIFTED = {
    "!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8",
    "(": "9", ")": "0", "_": "minus", "+": "equal", "{": "bracket_left", "}": "bracket_right",
    ":": "semicolon", '"': "apostrophe", "~": "grave_accent", "|": "backslash", "<": "comma",
    ">": "dot", "?": "slash",
}


class QMP:
    def __init__(self, name):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(os.path.join(ROOT, "tests", "vm", name + ".qmp"))
        self.f = self.s.makefile("rw")
        json.loads(self.f.readline())
        self.cmd("qmp_capabilities")

    def cmd(self, execute, **arguments):
        msg = {"execute": execute}
        if arguments:
            msg["arguments"] = arguments
        self.f.write(json.dumps(msg) + "\n")
        self.f.flush()
        while True:
            reply = json.loads(self.f.readline())
            if "return" in reply or "error" in reply:
                if "error" in reply:
                    raise SystemExit("QMP error: %s" % reply["error"])
                return reply["return"]

    def keys(self, names, hold=50):
        # send-key returns before the key is released; wait it out so keys
        # never queue behind later clicks.
        self.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in names], **{"hold-time": hold})
        time.sleep(hold / 1000 + 0.05)

    def type(self, text):
        for ch in text:
            if ch.isalpha() and ch.isupper():
                self.keys(["shift", ch.lower()])
            elif ch.isalnum():
                self.keys([ch])
            elif ch in KEYMAP:
                self.keys([KEYMAP[ch]])
            elif ch in SHIFTED:
                self.keys(["shift", SHIFTED[ch]])
            else:
                raise SystemExit("cannot type %r" % ch)

    def move(self, x, y):
        ax, ay = int(x * 32767 / (W - 1)), int(y * 32767 / (H - 1))
        self.cmd("input-send-event", events=[
            {"type": "abs", "data": {"axis": "x", "value": ax}},
            {"type": "abs", "data": {"axis": "y", "value": ay}}])

    def button(self, btn, down):
        self.cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": btn}}])

    def click(self, x, y, btn="left", times=1):
        self.move(x, y)
        time.sleep(0.15)
        for _ in range(times):
            self.button(btn, True)
            time.sleep(0.06)
            self.button(btn, False)
            time.sleep(0.08)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    q = QMP(sys.argv[1])
    c, a = sys.argv[2], sys.argv[3:]
    if c == "shot":
        out = os.path.abspath(a[0])
        tmp = out + ".ppm"
        q.cmd("screendump", filename=tmp, format="png")
        os.replace(tmp, out)
    elif c == "key":
        q.keys(a)
    elif c == "type":
        q.type(" ".join(a))
    elif c == "click":
        q.click(int(a[0]), int(a[1]), "right" if len(a) > 2 and a[2] == "right" else "left")
    elif c == "dclick":
        q.click(int(a[0]), int(a[1]), times=2)
    elif c == "move":
        q.move(int(a[0]), int(a[1]))
    elif c == "scroll":
        n = int(a[0])
        btn = "wheel-down" if n > 0 else "wheel-up"
        for _ in range(abs(n)):
            q.button(btn, True)
            q.button(btn, False)
    elif c == "quit":
        q.cmd("quit")
    elif c == "powerdown":
        q.cmd("system_powerdown")
    elif c == "status":
        print(q.cmd("query-status")["status"])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
