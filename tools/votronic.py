#!/usr/bin/env python3
"""Decode and build Votronic Display Link frames (no dependencies).

Examples:
    votronic.py decode "AA 7A ..."           # one frame or a whole captured stream
    votronic.py dump "AA 7A ..."             # every byte and 16 bit word, to look for fields
    votronic.py build 7A "<13 payload bytes>"  # adds sync byte and checksum
    votronic.py listen /dev/ttyUSB0          # read a port and decode live (needs pyserial)
    votronic.py selftest

Capturing raw bytes with pyserial:
    python3 -c "import serial;s=serial.Serial('/dev/ttyUSB0',1000,timeout=3);print(s.read(64).hex(' '))"
"""

from __future__ import annotations

import argparse
import sys

SYNC = 0xAA
LENGTH = 16
BAUDRATE = 1000

FRAME_TYPES = {
    0x1A: "solar charger",
    0x3A: "charger",
    0x7A: "charging converter",
    0xCA: "battery computer info 1",
    0xDA: "battery computer info 2",
    0xFA: "battery computer info 3 (unknown content)",
    0x4A: "control charging converter (unknown content)",
}

BATTERY_TYPES = {
    24: "lead acid",
    53: "gel",
    34: "AGM 14.4 V",
    47: "AGM 14.8 V",
    89: "LiFePO4 13.9 V",
    82: "LiFePO4 14.2 V",
    84: "LiFePO4 14.4 V",
    86: "LiFePO4 14.6 V",
    88: "LiFePO4 14.8 V",
}

PHASES = ((3, "U3"), (2, "U2"), (1, "U1"), (0, "I"))

SOLAR_FLAGS = {0x08: "active", 0x10: "current reduction", 0x20: "AES active"}
CHARGER_FLAGS = {
    0x04: "charging battery 1",
    0x08: "charging battery 2",
    0x10: "current reduction",
    0x20: "power limit",
}


def parse_hex(text: str) -> bytes:
    return bytes.fromhex(text.replace(",", " ").replace("0x", " ").replace(":", " "))


def checksum(body: bytes) -> int:
    """XOR of the frame type and the 13 payload bytes."""
    result = 0
    for byte in body:
        result ^= byte
    return result


def build(frame_type: int, payload: bytes) -> bytes:
    if len(payload) != LENGTH - 3:
        raise ValueError(f"payload must be 13 bytes, got {len(payload)}")
    body = bytes((frame_type,)) + payload
    return bytes((SYNC,)) + body + bytes((checksum(body),))


def valid(frame: bytes) -> bool:
    return len(frame) == LENGTH and frame[0] == SYNC and checksum(frame[1:-1]) == frame[-1]


def split(stream: bytes) -> tuple[list[bytes], int]:
    """Find valid frames in a stream; returns (frames, skipped bytes)."""
    frames: list[bytes] = []
    skipped = 0
    i = 0
    while i <= len(stream) - LENGTH:
        if stream[i] == SYNC and valid(stream[i : i + LENGTH]):
            frames.append(stream[i : i + LENGTH])
            i += LENGTH
        else:
            skipped += 1
            i += 1
    return frames, skipped + (len(stream) - i)


def u16(f: bytes, o: int) -> int:
    return int.from_bytes(f[o : o + 2], "little")


def s16(f: bytes, o: int) -> int:
    return int.from_bytes(f[o : o + 2], "little", signed=True)


def phase(mask: int) -> str:
    if mask == 0:
        return "standby"
    for bit, name in PHASES:
        if mask & (1 << bit):
            return name
    return f"unknown (0x{mask:02X})"


def battery(setting: int) -> str:
    volts = 24 if setting >= 100 else 12
    name = BATTERY_TYPES.get(setting % 100, "unknown")
    return f"{setting} = {name}, {volts} V system"


def flags(value: int, names: dict[int, str]) -> str:
    active = [name for bit, name in names.items() if value & bit]
    rest = value & ~sum(names)
    if rest:
        active.append(f"unknown bits 0x{rest:02X}")
    return f"0x{value:02X} ({', '.join(active) or 'none'})"


def decode(f: bytes) -> list[str]:
    t = f[1]
    lines = [f"type 0x{t:02X}  {FRAME_TYPES.get(t, 'unknown frame type')}"]
    if t == 0x1A:
        pv_v, pv_a = u16(f, 4) / 100, s16(f, 6) / 10
        lines += [
            f"battery voltage      {u16(f, 2) / 100:.2f} V",
            f"PV voltage           {pv_v:.2f} V",
            f"PV current           {pv_a:.1f} A",
            f"PV power             {pv_v * pv_a:.1f} W (calculated)",
            f"controller temp.     {f[11]} °C",
            f"battery type         {battery(f[12])}",
            f"charging phase       {phase(f[13])} (0x{f[13]:02X})",
            f"controller status    {flags(f[14], SOLAR_FLAGS)}",
            f"unknown bytes 8-10   {f[8:11].hex(' ')}",
        ]
    elif t in (0x3A, 0x7A):
        bat, cur = u16(f, 2) / 100, s16(f, 6) / 10
        lines += [
            f"battery voltage      {bat:.2f} V  (battery being charged)",
            f"second battery       {u16(f, 4) / 100:.2f} V  (starter battery)",
            f"charging current     {cur:.1f} A",
            f"charging power       {bat * cur:.1f} W (calculated)",
            f"load                 {f[10]} %",
            f"temperature          {f[11] / 10:.1f} °C",
            f"battery type         {battery(f[12])}",
            f"charging phase       {phase(f[13])} (0x{f[13]:02X})",
            f"controller status    {flags(f[14], CHARGER_FLAGS)}",
            f"unknown bytes 8-9    {f[8:10].hex(' ')}",
        ]
    elif t == 0xCA:
        volt = u16(f, 2) / 100
        cur = int.from_bytes(f[12:15], "little", signed=True) / 1000
        lines += [
            f"battery voltage      {volt:.2f} V",
            f"second battery       {u16(f, 4) / 100:.2f} V",
            f"remaining capacity   {u16(f, 6)} Ah",
            f"state of charge      {f[10]} %",
            f"current              {cur:.3f} A (negative = discharging)",
            f"power                {volt * cur:.1f} W (calculated)",
            f"unknown bytes 8-9,11 {f[8:10].hex(' ')} {f[11]:02x}",
        ]
    elif t == 0xDA:
        lines += [
            f"nominal capacity     {u16(f, 6) / 10:.1f} Ah",
            f"charging phase       {phase(f[13])} (0x{f[13]:02X})",
            f"unknown bytes        2-5: {f[2:6].hex(' ')}  8-12: {f[8:13].hex(' ')}  14: {f[14]:02x}",
        ]
    else:
        lines.append(f"payload              {f[2:15].hex(' ')}")
    return lines


def dump(f: bytes) -> list[str]:
    lines = ["off  byte  dec   u16le   s16le"]
    for o in range(len(f)):
        word = f"{u16(f, o):6d}  {s16(f, o):6d}" if o + 1 < len(f) else ""
        lines.append(f"{o:3d}   {f[o]:02X}  {f[o]:4d}  {word}")
    return lines


def print_stream(data: bytes, use_dump: bool = False) -> None:
    frames, skipped = split(data)
    if not frames:
        print(f"no valid frame in {len(data)} bytes")
        return
    for f in frames:
        print(f.hex(" "))
        for line in (dump(f) if use_dump else decode(f)):
            print("  " + line)
        print()
    if skipped:
        print(f"{skipped} bytes outside valid frames (partial frames or checksum errors)")


def listen(port: str) -> None:
    try:
        import serial  # type: ignore[import-not-found]
    except ImportError:
        sys.exit("listen needs pyserial: pip install pyserial")
    buffer = b""
    with serial.Serial(port, BAUDRATE, timeout=1) as s:
        while True:
            buffer += s.read(64)
            frames, _ = split(buffer)
            for f in frames:
                print(f.hex(" "))
                for line in decode(f):
                    print("  " + line)
                print()
            if frames:
                buffer = buffer[buffer.rfind(frames[-1]) + LENGTH :]
            buffer = buffer[-2 * LENGTH :]


def selftest() -> None:
    # Charging converter (VCC 1212): house 13.40 V, starter 13.90 V, 12.0 A,
    # load 36 %, 16.6 °C, LiFePO4 14.6 V, U1 phase, charging battery 1.
    vcc = build(0x7A, bytes.fromhex("3c05 6e05 7800 0000 24 a6 56 02 04"))
    assert vcc.hex(" ") == "aa 7a 3c 05 6e 05 78 00 00 00 24 a6 56 02 04 82", vcc.hex(" ")
    assert u16(vcc, 2) == 1340 and u16(vcc, 4) == 1390 and s16(vcc, 6) == 120
    assert phase(vcc[13]) == "U1" and battery(vcc[12]).startswith("86 = LiFePO4 14.6 V")

    solar = build(0x1A, bytes.fromhex("5005 9e07 3c00 000000 1f 56 01 08"))
    assert u16(solar, 4) == 1950 and s16(solar, 6) == 60 and solar[11] == 31

    # Battery computer: current is 24 bit signed little endian in mA.
    shunt = build(0xCA, bytes.fromhex("0a05 ec04 b400 2000 4e 00 3cf6ff"))
    assert int.from_bytes(shunt[12:15], "little", signed=True) == -2500
    assert shunt[10] == 78

    info2 = build(0xDA, bytes.fromhex("00000000 d007 0000000000 04 02"))
    assert u16(info2, 6) == 2000 and phase(info2[13]) == "U2"

    # 24 V system: DIP setting + 100.
    assert battery(186).endswith("24 V system")

    # Framer: garbage, a corrupt frame and two good ones.
    broken = bytearray(vcc)
    broken[5] ^= 0xFF
    frames, skipped = split(b"\x00\xaa\x12" + bytes(broken) + vcc + solar)
    assert frames == [vcc, solar], frames
    assert skipped == 3 + LENGTH

    print("selftest ok")


def main() -> None:
    p = argparse.ArgumentParser(description="Votronic Display Link frames")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("decode", help="decode one frame or a captured stream")
    d.add_argument("hex")
    u = sub.add_parser("dump", help="show every byte and 16 bit word")
    u.add_argument("hex")
    b = sub.add_parser("build", help="build a frame from type and 13 payload bytes")
    b.add_argument("type", help="frame type in hex, e.g. 7A")
    b.add_argument("payload", help="13 bytes in hex")
    lp = sub.add_parser("listen", help="read a serial port and decode (pyserial)")
    lp.add_argument("port")
    sub.add_parser("selftest")
    a = p.parse_args()

    if a.cmd == "decode":
        print_stream(parse_hex(a.hex))
    elif a.cmd == "dump":
        print_stream(parse_hex(a.hex), use_dump=True)
    elif a.cmd == "build":
        print(build(int(a.type, 16), parse_hex(a.payload)).hex(" "))
    elif a.cmd == "listen":
        listen(a.port)
    else:
        selftest()


if __name__ == "__main__":
    main()
