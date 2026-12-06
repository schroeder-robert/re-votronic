# Connection

## Display Link port

Votronic devices with a display connector ("Display Link", the socket for the
optional remote display) send their status on it continuously. No request is
needed: you only listen.

```
 RJ11 6P6C, view into the socket         USB serial adapter (TTL)
 1  TXD     device → display  ───────────  RX
 2  VBAT+   battery voltage, do not use
 3  DNC     must stay floating!
 4  GND
 5  RXD     display → device  (not needed for reading)
 6  GND     ───────────────────────────── GND
```

| Mark | Statement |
| --- | --- |
| ✅ | Reading the port with a USB serial adapter at 1000 baud (VCC 1212-30) |
| 🔶 | Pinout and the 50 mA limit across all pins (from esphome-votronic) |
| ❓ | Exact logic level (3.3 V or 5 V) |

- Do **not** connect pin 3. esphome-votronic explicitly warns that it must be
  floating.
- Do **not** power an adapter or microcontroller from pin 2. It is the
  battery voltage and the port allows at most 50 mA in total.
- Use TTL levels. An RS232 adapter (±12 V) is the wrong interface.

## Serial settings

| Setting | Value | Mark |
| --- | --- | --- |
| Baud rate | **1000** | ✅ |
| Data bits / parity / stop bits | 8N1 | ✅ |
| Flow control | none | ✅ |
| Direction | device sends, nobody needs to answer | ✅ |
| Interval | one burst of frames about every second | 🔶 |

1000 baud is unusual but supported by common USB adapters (FTDI, CH340,
CP210x) on Linux. Each 16 byte frame takes about 160 ms on the wire.

Quick check with pyserial:

```bash
python3 -c "import serial;s=serial.Serial('/dev/ttyUSB0',1000,timeout=3);print(s.read(64).hex(' '))"
```

You should see `aa` followed by a frame type such as `7a` repeating every 16
bytes. Then decode with `python3 tools/votronic.py decode "<bytes>"`.

## Stable port names on Linux

Use `/dev/serial/by-id/...` instead of `/dev/ttyUSB0`, which can change after
a reboot. Adapters without a serial number (many CH340) all get the same by-id
name; use `/dev/serial/by-path/...` for them, which stays the same as long as
the adapter stays in the same USB socket.

## Bluetooth

Newer devices and the Votronic Bluetooth connector speak BLE. That is a
different interface and not covered here; see
[esphome-votronic](https://github.com/syssi/esphome-votronic) for it.
