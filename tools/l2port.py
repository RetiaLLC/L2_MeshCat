#!/usr/bin/env python3
"""Print the serial port of the Wio Tracker L2.

The L2 shows up as Espressif's "USB JTAG/serial debug unit" (303a:1001). When
several such boards are plugged in, set L2_SERIAL to the USB serial number of
the one you mean. It is the board's MAC address, as esptool prints it.

Needs pyserial.
"""
import os
import sys

from serial.tools import list_ports


def find():
    """Return the port name, or None when the board is not on USB."""
    want = os.environ.get("L2_SERIAL", "").upper()
    boards = [p for p in list_ports.comports() if p.vid == 0x303A and p.pid == 0x1001]
    if want:
        boards = [p for p in boards if (p.serial_number or "").upper() == want]
    if len(boards) > 1:
        names = ", ".join(str(p.serial_number) for p in boards)
        sys.exit("several Espressif boards are plugged in; set L2_SERIAL to one of: " + names)
    return boards[0].device if boards else None


if __name__ == "__main__":
    port = find()
    if not port:
        sys.exit("no Wio Tracker L2 found on USB")
    print(port)
