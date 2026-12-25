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
| 3. Firmware for the ESP32-C3 | builds and starts in Espressif's emulator, **not yet run on hardware** |
| 4. Wiring and firmware confirmed on the bench | not started |

## Wiring

The Pi powers the SuperMini. **Leave the SuperMini's USB socket empty while the
red wire is on**: the two supplies would feed each other.

| Wire | SuperMini | 3B+, 4, Zero W, Zero 2 W | 5 |
|---|---|---|---|
| red | 5V | pin 2, 5 V | pin 2, 5 V |
| black | G | pin 6, ground | J16 pin 2, ground |
| yellow | 3 (GPIO3, RX) | pin 8, TXD | J16 pin 3, TX |
| orange | 4 (GPIO4, TX) | pin 10, RXD | J16 pin 1, RX |
| green | 0 (GPIO0, CTS) | pin 11, RTS | |
| blue | 1 (GPIO1, RTS) | pin 36, CTS | |
| white | 5 (GPIO5) | RUN | J2, square hole |

Green and blue are [flow control](docs/flow-control.md), which also needs three
lines in the Pi's `config.txt`. White is [reset](docs/reset.md), which also
explains the holes beside it: PEN, EN and ground.
[docs/wiring.md](docs/wiring.md) has the reasons.

### Raspberry Pi 3B+

![Wiring of a Raspberry Pi 3B+](docs/images/wiring-pi3bplus.svg)

### Raspberry Pi 4

![Wiring of a Raspberry Pi 4](docs/images/wiring-pi4.svg)

### Raspberry Pi 5

![Wiring of a Raspberry Pi 5](docs/images/wiring-pi5.svg)

J16 is the UART connector between the HDMI ports, also called the debug connector. Raspberry Pi's debug cable, 3-pin
JST-SH to 0.1 inch, has these colours. It needs
[no line in `config.txt`](docs/raspberry-pi.md#raspberry-pi-5). It has no pins for
flow control. For reset, also set `ConResetMode 5`.

### Raspberry Pi Zero W and Zero 2 W

![Wiring of a Raspberry Pi Zero W or Zero 2 W](docs/images/wiring-zero.svg)

The two differ only in RUN: a hole on the Zero W, a pad in the same place on the
underside of the Zero 2 W.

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

## Who can reset the Pi

`ConReset 1` resets the Pi over the white wire, like a reset button. It is on from
the start, but **refuses until `WebPassword` is set**, because without one anyone
on the network could send it from the adapter's web page. With it set, it works
from the page, over USB, and over MQTT if you set that up. Clients of the console
port can't send it. Nothing else pulls the wire: not power-up, a restart, a lost Wi-Fi
or an update. [docs/reset.md](docs/reset.md) has the rest.

## What is in here

| | |
|---|---|
| [docs/wiring.md](docs/wiring.md) | how to wire each model, and why |
| [docs/reset.md](docs/reset.md) | resetting the Pi: where to connect, and who can do it |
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
