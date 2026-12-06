# re-votronic

Reverse engineering of the **Display Link** port of Votronic camper
electronics:

- **VCC** charging converters (B2B chargers, e.g. VCC 1212-30)
- **VAC / VBCS** chargers, including the VBCS Triple
- **SR / MPP** solar chargers
- **Battery computers / Smart Shunt**

The device sends its status continuously as 16 byte frames at 1000 baud; you
only have to listen. This repository collects what is known about those frames.
It is not official and not complete. Corrections and new findings are very
welcome: open an issue or a pull request, ideally with a capture of the bytes.

## Contents

| Document | What it covers |
| --- | --- |
| [docs/connection.md](docs/connection.md) | RJ11 pinout, serial settings, first test |
| [docs/frames.md](docs/frames.md) | Frame layout, checksum, all known frame types and fields, pitfalls |
| [docs/open-questions.md](docs/open-questions.md) | What is not understood yet, and how to capture it |
| [tools/votronic.py](tools/votronic.py) | Decode frames or a whole stream, dump unknown fields, build frames, listen on a port |
| [extras/simulate.py](extras/simulate.py) | Send realistic fake frames to a serial port, for testing without a device |

## Confidence

Every field in these documents is marked:

| Mark | Meaning |
| --- | --- |
| ✅ | Used in a working implementation against a real device |
| 🔶 | From another implementation or plausible, not verified here |
| ❓ | Unknown or a guess |

Only the charging converter frame `0x7A` was verified on a real device (VCC
1212-30, several years with the vantelligence_connector). The other layouts
come from [esphome-votronic](https://github.com/syssi/esphome-votronic) and
are implemented in ha-votronic, but have not been checked against hardware
here.

## Quick reference

RJ11 pin 1 (TXD) and pin 6 (GND) to a USB TTL adapter, **pin 3 floating**.
1000 baud, 8N1.

```
offset  0   1     2 … 14                         15
        AA  type  payload, 16 bit little endian  XOR of bytes 1..14
```

| Type | Device | Offset 2 | Offset 4 | Offset 6 |
| --- | --- | --- | --- | --- |
| `7A` | Charging converter (VCC) | house battery / 100 V | starter battery / 100 V | current / 10 A |
| `3A` | Charger | battery 1 / 100 V | battery 2 / 100 V | current / 10 A |
| `1A` | Solar charger | battery / 100 V | PV / 100 V | PV current / 10 A |
| `CA` | Battery computer | battery / 100 V | battery 2 / 100 V | remaining Ah |
| `DA` | Battery computer | – | – | nominal capacity / 10 Ah |

Bytes 10–14 carry load, temperature, battery type, charging phase and status
flags; see [docs/frames.md](docs/frames.md).

```bash
python3 tools/votronic.py decode "aa 7a 3c 05 6e 05 78 00 00 00 24 a6 56 02 04 82"
python3 tools/votronic.py listen /dev/ttyUSB0     # needs pyserial
```

## Implementations

- [ha-votronic](https://github.com/schroeder-robert/ha-votronic): Home
  Assistant integration (Python), see `custom_components/votronic/protocol.py`.
- [vantelligence_connector](https://github.com/schroeder-robert/vantelligence_connector):
  the former MQTT add-on (JavaScript), `src/modules/Votronic_VCC_1212.js`.
  Reads only offsets 2, 4 and 6 of `0x7A`.
- [esphome-votronic](https://github.com/syssi/esphome-votronic) by syssi
  (Apache-2.0): ESPHome component for Display Link and Bluetooth, the source of
  most field layouts here.

## Disclaimer

Use at your own risk. Pin 2 of the port carries the battery voltage; a short
can damage the device. Votronic is a trademark of its owner; this project is
not affiliated with or endorsed by Votronic.
