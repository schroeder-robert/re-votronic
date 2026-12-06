# Open questions

Captures that answer any of these are very welcome. Most useful are raw bytes
together with what the device's display or app showed at that moment, and the
exact model name.

## General

- **Raw example frames.** The examples in [frames.md](frames.md) are
  constructed from the known layout. Real captures, especially from chargers,
  solar chargers and battery computers, are missing.
- **Checksum range.** XOR over bytes 1–14 matches the implementations; a
  capture with a known good checksum confirms it per frame type.
- **Logic level** of the Display Link port (3.3 V or 5 V) and whether the
  receive line (pin 5) is used by the remote display at all.
- **Models.** Which devices and generations have the Display Link port and
  which frame types each sends.

## Fields

- **`0x3A` / `0x7A` bytes 8–9.** Candidates: input current, a second
  temperature, an error code.
- **`0x3A` / `0x7A` temperature (byte 11).** Is the scale really / 10 °C? It
  limits the range to 25.5 °C, so it may be °C with an offset instead.
- **`0x1A` bytes 8–10.** Candidates: charged energy, daily yield, error code.
- **`0xCA` bytes 8–9 and 11**, **`0xDA` bytes 2–5, 8–12 and 14.** Candidates:
  time to full / empty, consumed Ah, temperature, alarms.
- **Controller status bits** not listed (bits 0–1, 6–7) and battery status
  bits 4–7. Error states would be the most useful ones.
- **Load (byte 10):** percent of what: rated current or rated power?

## Frame types

- **`0xFA`** (battery computer, part 3): content unknown.
- **`0x4A`** ("control charging converter"): sent by whom and when? Does the
  remote display send it on pin 5 to switch the charger, e.g. to reduce the
  current or turn charging off? That would be the only known way to *control*
  a device over this port.
- **Other types** that show up in a capture; `tools/votronic.py decode`
  prints unknown types with their raw payload.

## How to help

```bash
python3 tools/votronic.py listen /dev/ttyUSB0 > capture.txt
```

Let it run while you change something you can see on the display (switch on a
load, cover the solar panel, start the engine) and note the time. Then open an
issue with the file, the model and your notes.
