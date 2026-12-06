# Frames

## Layout

Every frame is 16 bytes:

```
offset  0     1      2 … 14            15
        AA    type   payload (13 B)    checksum
```

| Byte | Meaning | Mark |
| --- | --- | --- |
| 0 | Sync byte `0xAA` | ✅ |
| 1 | Frame type, see below | ✅ |
| 2–14 | Payload, 16 bit fields **little endian** | ✅ |
| 15 | XOR of bytes 1–14 (type and payload, without the sync byte) | 🔶 |

Offsets in this document are counted from the sync byte, so offset 2 is the
first payload byte.

```python
def checksum(frame):          # frame = 16 bytes
    x = 0
    for b in frame[1:15]:
        x ^= b
    return x                  # must equal frame[15]
```

## Frame types

| Type | Sent by | Section | Mark |
| --- | --- | --- | --- |
| `0x7A` | Charging converter (VCC 1212-30, VCC 1290 …), also VBCS Triple | Charging converter | ✅ |
| `0x3A` | Mains charger (VAC), VBCS Triple | Charger | 🔶 |
| `0x1A` | Solar charger (SR, MPP), VBCS Triple | Solar charger | 🔶 |
| `0xCA` | Battery computer / Smart Shunt, part 1 | Battery computer | 🔶 |
| `0xDA` | Battery computer / Smart Shunt, part 2 | Battery computer | 🔶 |
| `0xFA` | Battery computer, part 3 | – | ❓ content unknown |
| `0x4A` | "Control charging converter" | – | ❓ content unknown |

A combined device such as the VBCS Triple sends several types on the same
port, one after another. A device that is idle may skip a type: a solar
charger at night, for example.

## Charger and charging converter (`0x3A`, `0x7A`)

Both types have the same layout. "Battery 1" is the battery being charged
(house battery), "battery 2" the other one (starter battery on a VCC).

| Offset | Size | Field | Scale | Mark |
| ---: | --- | --- | --- | --- |
| 2 | u16 | Battery 1 voltage | / 100 V | ✅ |
| 4 | u16 | Battery 2 voltage | / 100 V | ✅ |
| 6 | s16 | Charging current | / 10 A | ✅ |
| 8 | 2 B | unknown | | ❓ |
| 10 | u8 | Load | % | 🔶 |
| 11 | u8 | Temperature | / 10 °C | 🔶 ❓ scale |
| 12 | u8 | Battery type (DIP switches) | see below | 🔶 |
| 13 | u8 | Battery status (charging phase) | bitmask, see below | 🔶 |
| 14 | u8 | Controller status | bitmask, see below | 🔶 |

Power is not transmitted; calculate it as battery 1 voltage × current.

Controller status (`0x3A`, `0x7A`):

| Bit | Mask | Meaning | Mark |
| --- | --- | --- | --- |
| 2 | `0x04` | Charging battery 1 | 🔶 |
| 3 | `0x08` | Charging battery 2 (reverse charging) | 🔶 |
| 4 | `0x10` | Current reduction (e.g. temperature) | 🔶 |
| 5 | `0x20` | Power limit | 🔶 |
| others | | unknown | ❓ |

Example (constructed, not captured: house 13.40 V, starter 13.90 V, 12.0 A,
LiFePO4 14.6 V, phase U1, charging battery 1):

```
aa 7a 3c 05 6e 05 78 00 00 00 24 a6 56 02 04 82
      └─┬─┘ └─┬─┘ └─┬─┘ └─┬─┘ │  │  │  │  │  └ checksum
      1340  1390  120   ?     │  │  │  │  └ status 0x04
                              │  │  │  └ phase 0x02 = U1
                              │  │  └ 0x56 = 86 = LiFePO4 14.6 V
                              │  └ 0xA6 = 166 → 16.6 °C
                              └ 0x24 = 36 % load
```

## Solar charger (`0x1A`)

| Offset | Size | Field | Scale | Mark |
| ---: | --- | --- | --- | --- |
| 2 | u16 | Battery voltage | / 100 V | 🔶 |
| 4 | u16 | PV voltage | / 100 V | 🔶 |
| 6 | s16 | PV current | / 10 A | 🔶 |
| 8 | 3 B | unknown | | ❓ |
| 11 | u8 | Controller temperature | °C | 🔶 |
| 12 | u8 | Battery type (DIP switches) | see below | 🔶 |
| 13 | u8 | Battery status (charging phase) | bitmask | 🔶 |
| 14 | u8 | Controller status | bitmask | 🔶 |

PV power = PV voltage × PV current (not transmitted).

Controller status (`0x1A`):

| Bit | Mask | Meaning | Mark |
| --- | --- | --- | --- |
| 3 | `0x08` | Active (charging) | 🔶 |
| 4 | `0x10` | Current reduction | 🔶 |
| 5 | `0x20` | AES active (automatic energy selector) | 🔶 |

Example (constructed: 13.60 V battery, 19.50 V / 6.0 A PV, 31 °C, LiFePO4
14.6 V, phase I, active):

```
aa 1a 50 05 9e 07 3c 00 00 00 00 1f 56 01 08 aa
```

Note the checksum `aa` at the end, see [pitfalls](#pitfalls).

## Battery computer / Smart Shunt (`0xCA`, `0xDA`)

The values are split across two frames; merge them.

`0xCA`:

| Offset | Size | Field | Scale | Mark |
| ---: | --- | --- | --- | --- |
| 2 | u16 | Battery voltage | / 100 V | 🔶 |
| 4 | u16 | Second battery voltage | / 100 V | 🔶 |
| 6 | u16 | Remaining capacity | Ah | 🔶 |
| 8 | 2 B | unknown | | ❓ |
| 10 | u8 | State of charge | % | 🔶 |
| 11 | u8 | unknown | | ❓ |
| 12 | **s24** | Current, negative = discharging | / 1000 A | 🔶 |
| 14 | – | (last byte of the current) | | |

`0xDA`:

| Offset | Size | Field | Scale | Mark |
| ---: | --- | --- | --- | --- |
| 2 | 4 B | unknown | | ❓ |
| 6 | u16 | Nominal capacity | / 10 Ah | 🔶 |
| 8 | 5 B | unknown | | ❓ |
| 13 | u8 | Battery status (charging phase) | bitmask | 🔶 |
| 14 | u8 | unknown | | ❓ |

Examples (constructed: 12.90 V, 78 %, 180 Ah left, −2.500 A; 200 Ah nominal,
phase U2):

```
aa ca 0a 05 ec 04 b4 00 20 00 4e 00 3c f6 ff c2
aa da 00 00 00 00 d0 07 00 00 00 00 00 04 02 0b
```

## Shared fields

### Battery type (DIP switch setting)

The value is the number printed next to the DIP switch position in the
manual. On 24 V systems 100 is added (186 = LiFePO4 14.6 V, 24 V).

| Value | Battery type | Mark |
| ---: | --- | --- |
| 24 | Lead acid (wet) | 🔶 |
| 53 | Gel | 🔶 |
| 34 | AGM 14.4 V | 🔶 |
| 47 | AGM 14.8 V | 🔶 |
| 89 | LiFePO4 13.9 V | 🔶 |
| 82 | LiFePO4 14.2 V | 🔶 |
| 84 | LiFePO4 14.4 V | 🔶 |
| 86 | LiFePO4 14.6 V | 🔶 |
| 88 | LiFePO4 14.8 V | 🔶 |

### Battery status (charging phase)

| Value | Phase | Mark |
| --- | --- | --- |
| `0x00` | Standby | 🔶 |
| bit 0 `0x01` | I phase (constant current) | 🔶 |
| bit 1 `0x02` | U1 phase (absorption) | 🔶 |
| bit 2 `0x04` | U2 phase | 🔶 |
| bit 3 `0x08` | U3 phase (float) | 🔶 |

If several bits are set, the highest phase wins. Bits 4–7 are unknown.

## Pitfalls

- **`0xAA` is not only the sync byte.** It can appear in the payload and as
  the checksum (see the solar example). Do not split the stream at every
  `0xAA`. Take 16 bytes from a candidate sync byte, verify the checksum, and
  if it fails move on by **one** byte, not by 16.
- **Partial frames.** The first bytes after opening the port are usually the
  tail of a frame. A gap of more than ~0.5 s between bytes means a new burst;
  drop a pending partial frame then.
- **No checksum, no sync check → plausibility filters.** The old
  vantelligence_connector read offsets 2/4/6 of whatever chunk arrived and
  discarded voltages outside 5–20 V and currents above 50 A. That hid
  misaligned reads. Checking sync byte and checksum makes those filters
  unnecessary.
- **Signed current.** Charger currents are signed 16 bit, battery computer
  currents signed **24** bit. Reading them unsigned turns a small discharge
  current into a huge positive one.
- **Device off.** A VCC that is switched off (e.g. by D+ when the engine is
  off) does not send. Treat silence as "unavailable", not as an error.
