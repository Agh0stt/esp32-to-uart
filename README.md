# esp32-to-uart

> [!CAUTION]
> **AI in use, use at own risk.**

An **ESP32-C3 SuperMini** that puts a **Raspberry Pi's serial console** on the
network. It runs Tasmota with one extra driver, and sends what the Pi prints,
boot log included, to:

* **conserver**, `telnet` or any other TCP client, where you can also type;
* **syslog**, one message per line, stamped with the time it was printed.

What the Pi prints is kept in a 64 kB buffer. Output from before the Wi-Fi is
up, or while conserver is away, is sent once the connection is there.

This is a sibling of [esp32-to-gps](https://github.com/mithro/esp32-to-gps) and
[esp32-to-433mhz](https://github.com/mithro/esp32-to-433mhz) and follows their
layout.

## Status

| Step | State |
|---|---|
| 1. Wiring diagrams | drawn, **not yet tested on hardware** |
| 2. Console bridge | passes its tests on a PC against real conserver, rsyslog and telnet |
| 3. Firmware for the ESP32-C3 | being built, **not yet run on hardware** |
| 4. Wiring and firmware confirmed on the bench | not started |

## Wiring

| SuperMini on its own USB supply (recommended) | SuperMini powered by the Pi |
|---|---|
| ![Wiring with its own USB supply](docs/images/wiring-usb-power.svg) | ![Wiring powered by the Pi](docs/images/wiring-pi-power.svg) |

| SuperMini | Wire | Raspberry Pi |
|---|---|---|
| G | black | pin 6, ground |
| 3 (GPIO3, RX) | blue | pin 8, GPIO 14, TXD |
| 4 (GPIO4, TX) | yellow | pin 10, GPIO 15, RXD |
| 5V | orange | pin 2, 5 V. **Only with nothing in the SuperMini's USB socket** |

[docs/wiring.md](docs/wiring.md) has the reasons and the resistors.

## Getting started

1. Wire it, with both boards off.
2. [Build the firmware and write it to the SuperMini](firmware/README.md).
3. [Set up the adapter](docs/setup.md#1-the-adapter): Wi-Fi, who may connect,
   and the syslog server. [config/example.txt](config/example.txt) has the
   commands with placeholders.
4. [Turn on the Pi's serial console](docs/raspberry-pi.md). What it takes
   depends on the model.
5. [Add it to conserver and rsyslog](docs/setup.md#2-conserver).

## Who can reach the console

A serial console gives a login prompt to anyone who can connect to it, so the
adapter lets **nobody** in until you list the addresses that may:

```
ConAllow 192.0.2.10
```

The connection is not encrypted, and neither is syslog. Keep the adapter on a
network you trust, and set `WebPassword`: without it, anyone who can open the
adapter's web page can change the list.

## What is in here

| | |
|---|---|
| [docs/wiring.md](docs/wiring.md) | the two ways to wire it, and why |
| [docs/raspberry-pi.md](docs/raspberry-pi.md) | `config.txt`, `cmdline.txt` and bootloader settings per model |
| [docs/setup.md](docs/setup.md) | setting up the adapter, conserver and rsyslog |
| [firmware/](firmware/README.md) | the driver, its commands, build, flash and tests |
| [config/example.txt](config/example.txt) | adapter settings with placeholders |
| [scripts/draw_wiring.py](scripts/draw_wiring.py) | draws the diagrams: `uv run scripts/draw_wiring.py` |

## Related

[esp-to-rs232](https://github.com/mithro/esp-to-rs232) is a board that plugs
onto a PC's RS-232 port and takes its power from it. A Pi's UART is 3.3 V, so
it needs no such board, only wires.

## Licence

Everything in this repository is Apache 2.0. See [LICENSE](LICENSE).

Tasmota is GPL-3.0 and is not included here: the build fetches it. **Firmware
built from the two together is GPL-3.0**, so whoever passes on a built image
has to offer its source: this repository and the Tasmota release that
[firmware/build.py](firmware/build.py) names.
