# esp32-to-uart

> [!CAUTION]
> **AI in use, use at own risk.**

An **ESP32-C3 SuperMini** that puts a **Raspberry Pi's serial console** on the
network. For the Raspberry Pi 3B+, 4, 5, Zero W and Zero 2 W. It runs Tasmota with one extra driver, and sends what the Pi prints,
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

The Pi powers the SuperMini. **Leave the SuperMini's USB socket empty while the
red wire is on**: the two supplies would feed each other.

### Raspberry Pi 3B+, 4, Zero W and Zero 2 W

![Wiring to the header of a Pi 3B+ or 4](docs/images/wiring-pi3-pi4.svg)

| SuperMini | Wire | Raspberry Pi |
|---|---|---|
| 5V | red | pin 2, 5 V |
| G | black | pin 6, ground |
| 3 (GPIO3, RX) | yellow | pin 8, GPIO 14, TXD |
| 4 (GPIO4, TX) | orange | pin 10, GPIO 15, RXD |
| 0 (GPIO0, CTS) | green | pin 11, GPIO 17, RTS |
| 1 (GPIO1, RTS) | blue | pin 36, GPIO 16, CTS |

Green and blue are [flow control](docs/flow-control.md), which also needs three
lines in the Pi's `config.txt`.

The Zero W and Zero 2 W use the same pins, on a smaller board:

![Wiring to the header of a Zero W or Zero 2 W](docs/images/wiring-zero.svg)

### Raspberry Pi 5

![Wiring to the UART connector of a Pi 5](docs/images/wiring-pi5.svg)

| SuperMini | Wire | Raspberry Pi 5 |
|---|---|---|
| 5V | red | GPIO header pin 2, 5 V |
| G | black | UART connector pin 2, ground |
| 3 (GPIO3, RX) | yellow | UART connector pin 3, TX |
| 4 (GPIO4, TX) | orange | UART connector pin 1, RX |

The UART connector sits between the HDMI ports. Raspberry Pi's debug cable, 3-pin
JST-SH to 0.1 inch, has these colours. It needs
[no line in `config.txt`](docs/raspberry-pi.md#raspberry-pi-5). It has no pins for
flow control.

[docs/wiring.md](docs/wiring.md) has the reasons.

## What it can miss

Both boards start at the same moment. The adapter listens as soon as its own
bootloader has loaded the firmware, before its settings and the Wi-Fi.

* **After power-on**, the first lines of the Pi's own bootloader can be lost, if
  you turned those on. How many isn't measured yet: `ConStatus` shows the delay
  as `PowerOnMs`.
* **The kernel's log** comes seconds later, and should be complete.
* **After a reboot or a crash** nothing should be missing: the adapter keeps
  running.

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
| [docs/wiring.md](docs/wiring.md) | how to wire each model, and why |
| [docs/flow-control.md](docs/flow-control.md) | RTS and CTS: the Pi's settings, and what they do at boot |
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
