#!/usr/bin/env python3
"""Drive the launcher on a Wio Tracker L2 over USB and print its log.

usage: l2nav.py SECONDS [KEYS] [--noreset] [--timeout-boot]

Resets the board, opens the launcher menu, sends KEYS, then prints the serial
log for SECONDS. KEYS is a comma-separated list:

  n  next      p  previous      s  select      e  escape
  w2           wait 2 seconds
  !partitions  send a console command as it is (see `!help`)

  --noreset       do not reset first; talk to whatever is running
  --timeout-boot  reset, but let the boot screen time out into the last app

Menu order in Launcher 3.1.0 with this layout: SD, OTA, WUI, USB, PMan, CFG,
Meshtastic, MeshCore, Ratspeak, OFF. So `l2nav.py 12 n,n,n,n,n,n,n,w1,s,w1,s`
starts MeshCore: seven times next, select the app, select "Launch".

Needs pyserial, and esptool for the reset (on PATH, or set ESPTOOL).
"""
import os
import shutil
import subprocess
import sys
import time

import serial

from l2port import find

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = [a for a in sys.argv[1:] if a.startswith("--")]
if not args:
    sys.exit(__doc__)
seconds = float(args[0])
keys = args[1].split(",") if len(args) > 1 and args[1] else []
KEYS = {"n": "nav NextPress", "p": "nav PrevPress", "s": "nav SelPress", "e": "nav EscPress"}


def port():
    for _ in range(150):
        p = find()
        if p:
            return p
        time.sleep(0.1)
    sys.exit("no Wio Tracker L2 found on USB")


def open_port():
    # DTR and RTS stay asserted: dropping one of them can restart the board.
    for _ in range(100):
        try:
            s = serial.Serial()
            s.port, s.baudrate, s.timeout, s.dtr, s.rts = port(), 115200, 0.05, True, True
            s.open()
            return s
        except Exception:
            time.sleep(0.1)
    sys.exit("cannot open the port")


if "--noreset" not in flags:
    esptool = os.environ.get("ESPTOOL") or shutil.which("esptool") or shutil.which("esptool.py")
    if not esptool:
        sys.exit("esptool not found; put it on PATH or set ESPTOOL")
    r = subprocess.run([esptool, "--chip", "esp32s3", "--port", port(), "--after", "watchdog-reset", "chip-id"],
                       capture_output=True, text=True)
    print("reset:", r.stdout.strip().splitlines()[-1] if r.returncode == 0 else r.stdout[-300:])

s = open_port()
t0 = time.time()
buf = b""
last = None


def stamp():
    return "[%5.1f]" % (time.time() - t0)


def pump(sec, stop=None):
    """Print the log for sec seconds; return True early when a line contains stop."""
    global s, buf, last
    end = time.time() + sec
    while time.time() < end:
        try:
            buf += s.read(8192)
        except Exception:
            print(stamp(), "-- port dropped", flush=True)
            try:
                s.close()
            except Exception:
                pass
            time.sleep(0.2)
            s = open_port()
            continue
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            line = line.decode(errors="replace").strip()
            if line and line != last:
                print(stamp(), line[:200], flush=True)
            last = line or last
            if stop and stop in line:
                return True
    return False


def send(command):
    s.write(command.encode() + b"\n")
    print(stamp(), ">>", command, flush=True)


if "--noreset" not in flags and "--timeout-boot" not in flags:
    # The boot screen lasts a few seconds; keep pressing select until the menu answers.
    for _ in range(25):
        s.write(b"nav SelPress\n")
        if pump(0.15, "Type 'help'"):
            break
    else:
        pump(3, "Type 'help'")
    pump(1.2)
for k in keys:
    if k.startswith("w"):
        pump(float(k[1:]))
    elif k.startswith("!"):
        send(k[1:])
        pump(1.5)
    else:
        send(KEYS[k])
        pump(0.7)
pump(seconds)
