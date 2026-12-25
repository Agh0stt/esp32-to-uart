# esp32-to-uart

An ESP32-C3 SuperMini running Tasmota with one extra driver, which puts a
Raspberry Pi's serial console on the network (conserver, telnet) and in syslog.
A sibling of [mithro/esp32-to-gps](https://github.com/mithro/esp32-to-gps);
follow its layout and conventions unless there is a reason not to.

## Rules

- **This repository is public.** No Wi-Fi names, passwords, host names, addresses,
  MAC addresses, serial numbers or photo location data, in files or in history.
  Examples use the documentation ranges (192.0.2.0/24, 198.51.100.0/24).
  Your own settings go in `config/<name>.txt`, which git ignores.
- **Tasmota is not modified.** The build copies files into a pinned release.
- **Nobody may connect by default.** `ConAllow` starts empty.
- `console_core.h` stays free of Tasmota and Arduino, so the tests can run it.
- Say what has been tested on hardware and what hasn't.
- Own files are Apache 2.0. Don't copy Tasmota code (GPL-3.0) into them.
- No product photos of boards: `scripts/` draws them. Drawings must regenerate
  byte-identically; CI checks.

## Git

- Small, logical commits, with messages in the "Area: what changed" style.

## Tooling

- Python via `uv` only. Scratch files go in `tmp/` (ignored).
- Dates in file names are ISO 8601 (YYYY-MM-DD).
