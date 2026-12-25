# esp32-to-uart

> [!CAUTION]
> **AI in use, use at own risk.**

An **ESP32-C3 SuperMini** that puts a **Raspberry Pi's serial console** on the
network. It runs Tasmota with one extra driver, and sends what the Pi prints,
from the first byte of the boot log, to:

* **conserver**, `telnet` or any other TCP client, where you can also type;
* **syslog**, one message per line, stamped with the time it was printed.

## Status

| Step | State |
|---|---|
| 1. Wiring diagrams | drawn, **not yet tested on hardware** |
| 2. Console bridge | passes its tests against real conserver, rsyslog and telnet |
| 3. Firmware for the ESP32-C3 | being built, **not yet run on hardware** |
| 4. Wiring and firmware confirmed on the bench | not started |

## Wiring

| SuperMini on its own USB supply (recommended) | SuperMini powered by the Pi |
|---|---|
| ![Wiring with its own USB supply](docs/images/wiring-usb-power.svg) | ![Wiring powered by the Pi](docs/images/wiring-pi-power.svg) |

## Regenerating the drawings

```
uv run scripts/draw_wiring.py
```

## Licence

Everything in this repository is Apache 2.0. See [LICENSE](LICENSE). Tasmota is
GPL-3.0 and is not included here: the build fetches it. Firmware built from the
two together is GPL-3.0.
