"""Send fake Votronic Display Link frames, for testing without a device.

Linux, without hardware (virtual port pair):

    socat -d -d pty,raw,echo=0,link=/tmp/votronic_dev pty,raw,echo=0,link=/tmp/votronic_ha
    python3 simulate.py /tmp/votronic_dev

Then read /tmp/votronic_ha, e.g. with ``python3 ../tools/votronic.py listen
/tmp/votronic_ha`` or the Home Assistant integration. With two USB serial
adapters connected TX->RX, use the first adapter here and the second for the
reader.

Requires pyserial. Sections: vcc, charger, solar, shunt (default: vcc).
"""

import argparse
import math
import time

import serial


def frame(frame_type: int, payload: bytes) -> bytes:
    assert len(payload) == 13, len(payload)
    body = bytes((frame_type,)) + payload
    xor = 0
    for byte in body:
        xor ^= byte
    return b"\xaa" + body + bytes((xor,))


def u16(value: float) -> bytes:
    return round(value).to_bytes(2, "little", signed=value < 0)


def charger_frame(frame_type: int, t: float) -> bytes:
    current = 10 + 8 * math.sin(t / 20)
    payload = (
        u16(13.4 * 100 + 30 * math.sin(t / 30))  # house battery
        + u16(13.9 * 100)  # starter battery
        + u16(current * 10)
        + b"\x00\x00"
        + bytes((int(current * 3), 166, 86, 0x02, 0x04))  # load, temp, LiFePO4 14.6, U1
    )
    return frame(frame_type, payload)


def solar_frame(t: float) -> bytes:
    pv_current = max(0.0, 6 * math.sin(t / 25))
    payload = (
        u16(13.6 * 100)
        + u16(19.5 * 100)
        + u16(pv_current * 10)
        + b"\x00\x00\x00"
        + bytes((31, 86, 0x01, 0x08 if pv_current else 0))
    )
    return frame(0x1A, payload)


def shunt_frames(t: float) -> list[bytes]:
    current_ma = int(-2500 + 1500 * math.sin(t / 15))
    info1 = (
        u16(12.9 * 100)
        + u16(12.6 * 100)
        + u16(180)
        + b"\x20\x00"
        + bytes((78, 0))
        + current_ma.to_bytes(3, "little", signed=True)
    )
    info2 = bytes(4) + u16(2000) + bytes(5) + bytes((0x04, 0x02))
    return [frame(0xCA, info1), frame(0xDA, info2)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port")
    parser.add_argument(
        "--sections",
        nargs="+",
        default=["vcc"],
        choices=["vcc", "charger", "solar", "shunt"],
    )
    args = parser.parse_args()
    with serial.Serial(args.port, baudrate=1000) as port:
        start = time.monotonic()
        while True:
            t = time.monotonic() - start
            frames: list[bytes] = []
            if "vcc" in args.sections:
                frames.append(charger_frame(0x7A, t))
            if "charger" in args.sections:
                frames.append(charger_frame(0x3A, t))
            if "solar" in args.sections:
                frames.append(solar_frame(t))
            if "shunt" in args.sections:
                frames.extend(shunt_frames(t))
            for item in frames:
                port.write(item)
                port.flush()
                print(item.hex(" "))
                time.sleep(0.3)
            time.sleep(max(0.0, 1.0 - 0.3 * len(frames)))


if __name__ == "__main__":
    main()
