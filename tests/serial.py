#!/usr/bin/env python3
"""Talk to a test VM's serial console (tests/vm/NAME.serial).

Usage:
  tests/serial.py NAME wait PATTERN [TIMEOUT]      wait until PATTERN (regex) appears in new output
  tests/serial.py NAME login USER [PASSWORD]       log in at a getty prompt
  tests/serial.py NAME run 'COMMAND' [TIMEOUT]     run a shell command, print its output, exit with its status
  tests/serial.py NAME sudo PASSWORD               turn the logged-in session into a root shell (sudo -i)
  tests/serial.py NAME push LOCAL REMOTE           copy a small local file into the guest (base64 over the console)
  tests/serial.py NAME type TEXT                   type TEXT and Enter (answers a prompt of a program that reads the terminal)

`run` wraps the command in unique markers so its output and exit code can be
read back reliably. Output from the guest is data only; it is never executed here.
"""
import base64
import os
import re
import socket
import sys
import time
import uuid

ESC = r"(?:\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1bP[^\x1b]*\x1b\\|\x1b\(B|\s)*"
PROMPT = r"[#$%] " + ESC + "$"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Serial:
    def __init__(self, name):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(os.path.join(ROOT, "tests", "vm", name + ".serial"))
        self.s.settimeout(0.5)
        self.buf = ""

    def send(self, text):
        self.s.sendall(text.encode())

    def read_until(self, pattern, timeout):
        rx = re.compile(pattern, re.S)
        end = time.time() + timeout
        while time.time() < end:
            m = rx.search(self.buf)
            if m:
                out = self.buf[: m.end()]
                self.buf = self.buf[m.end():]
                return out, m
            try:
                chunk = self.s.recv(65536)
                if not chunk:
                    break
                self.buf += chunk.decode("utf-8", "replace")
            except socket.timeout:
                pass
        raise TimeoutError("timed out waiting for %r; last output:\n%s" % (pattern, self.buf[-2000:]))


SETUP = "stty -echo cols 250; export TERM=dumb SYSTEMD_PAGER= PAGER=cat SYSTEMD_COLORS=0; unset PROMPT_COMMAND\r"


def drain(s):
    """Drop everything the guest has sent so far (stale prompts)."""
    time.sleep(0.3)
    s.buf = ""
    try:
        while True:
            if not s.s.recv(65536):
                break
    except socket.timeout:
        pass


def run(s, command, timeout):
    tag = uuid.uuid4().hex[:10]
    s.send("\r")
    drain(s)
    s.send("echo B%s; ( %s ) 2>&1; echo E%s $?\r" % (tag, command, tag))
    _, m = s.read_until(r"(?<!echo )B%s\r?\n(.*?)\r?\n?E%s (\d+)" % (tag, tag), timeout)
    return m.group(1).replace("\r", ""), int(m.group(2))


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    name, cmd, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    s = Serial(name)
    if cmd == "wait":
        out, _ = s.read_until(args[0], float(args[1]) if len(args) > 1 else 300)
        print(out[-3000:])
    elif cmd == "login":
        s.send("\r")
        out, m = s.read_until(r"login: " + ESC + "$|" + PROMPT, 60)
        if "login:" in m.group(0):
            s.send(args[0] + "\r")
            out, m = s.read_until(r"Password: " + ESC + "$|" + PROMPT, 30)
            if "Password" in m.group(0):
                s.send((args[1] if len(args) > 1 else "") + "\r")
                s.read_until(PROMPT, 60)
        s.send(SETUP)
        time.sleep(1)
        print("logged in")
    elif cmd == "sudo":
        drain(s)
        s.send("sudo -i\r")
        _, m = s.read_until(r"password for [^:]*: " + ESC + "$|# " + ESC + "$", 30)
        if "password for" in m.group(0):
            s.send(args[0] + "\r")
        s.read_until(r"# " + ESC + "$", 30)
        s.send(SETUP)
        time.sleep(1)
        out, rc = run(s, "id -u", 30)
        if out.strip() != "0":
            raise SystemExit("sudo failed: %r" % out)
        print("root shell")
    elif cmd == "push":
        data = base64.b64encode(open(args[0], "rb").read()).decode()
        remote = args[1]
        run(s, ": > %s.b64" % remote, 30)
        for i in range(0, len(data), 800):
            _, rc = run(s, "printf %%s '%s' >> %s.b64" % (data[i:i + 800], remote), 30)
            if rc:
                raise SystemExit("push failed")
        out, rc = run(s, "base64 -d %s.b64 > %s && rm %s.b64 && sha256sum %s" % (remote, remote, remote, remote), 30)
        import hashlib
        want = hashlib.sha256(open(args[0], "rb").read()).hexdigest()
        if rc or want not in out:
            raise SystemExit("push: checksum mismatch: %s" % out)
        print("pushed %s -> %s (sha256 ok)" % (args[0], remote))
    elif cmd == "type":
        s.send(args[0] + "\r")
        time.sleep(1)
        print("typed")
    elif cmd == "run":
        body, rc = run(s, args[0], float(args[1]) if len(args) > 1 else 300)
        print(body)
        sys.exit(rc)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
