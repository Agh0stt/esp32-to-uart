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
| 1. Wiring diagrams | drawn. A Pi 5 has been read through the 40-pin header; **reset, flow control and the other models aren't tested yet** |
| 2. Console bridge | passes its tests on a PC against real conserver, rsyslog and telnet |
| 3. Firmware for the ESP32-C3 | runs on a SuperMini: Wi-Fi, syslog, a whole Pi 5 boot, and conserver both ways. Release 0.1.2 is tested in an emulator, with dropped networks and power cuts. **On a board, only its update over USB and its USB console have been tried** |
| 4. Wiring and firmware confirmed on the bench | started with a Pi 5 |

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

**Before you power it**, for every model:

* Wire it with the Pi off.
* **Nothing in the SuperMini's USB socket** while the red wire is on. To use USB,
  take the red and white wires off first.
* Red goes to the **5V** pad, never to 3V3 or a GPIO: 5 V destroys them.
* **Measure before you connect white**: from its hole to ground, with the Pi on. If
  it is over 3.6 V, leave the wire off.
* TX and RX cross over, and so do RTS and CTS.
* To listen only, leave out orange and white, and green too.

### Raspberry Pi 3B+

![Wiring of a Raspberry Pi 3B+](docs/images/wiring-pi3bplus.svg)

* White goes to the J2 hole **printed RUN**. Go by the print: the order of the two
  holes in the drawing isn't checked.
* Leave **PEN** empty. It switches the Pi off, and is probably at 5 V.

### Raspberry Pi 4

![Wiring of a Raspberry Pi 4](docs/images/wiring-pi4.svg)

* White goes to **RUN**, the hole furthest from GLOBAL_EN.
* Leave **GLOBAL_EN** empty. It is at 5 V and switches the Pi off. It may be printed
  `EN`.

### Raspberry Pi 5

![Wiring of a Raspberry Pi 5](docs/images/wiring-pi5.svg)

* White goes to the **square** hole of J2, beside the USB-C socket. The round one is
  ground. Set `ConResetMode 5`.
* **Measure J2's square hole twice**, with the Pi running and forced off. Over 3.6 V
  it [needs a transistor](docs/reset.md#no-transistor-needed).
* Never put 5 V on J16. It has no power pin, so red goes to pin 2 of the header.
* The colours are those of Raspberry Pi's debug cable, 3-pin JST-SH to 0.1 inch.
  Check another make by its pins.
* J16 is the UART connector between the HDMI ports, also called the debug
  connector. It has no pins for flow control, and needs
  [no line in `config.txt`](docs/raspberry-pi.md#raspberry-pi-5).

### Raspberry Pi Zero W and Zero 2 W

![Wiring of a Raspberry Pi Zero W or Zero 2 W](docs/images/wiring-zero.svg)

* **Zero W:** white goes to the square hole marked RUN.
* **Zero 2 W:** there is no hole. RUN is a pad in the same place **on the
  underside**, so white is soldered there.

## What it can miss

Both boards start at the same moment. The adapter listens as soon as its own
bootloader has loaded the firmware, before its settings and the Wi-Fi.

* **After power-on**, the first lines of the Pi's own bootloader can be lost, if
  you turned those on. How many isn't measured yet.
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
| [docs/many-adapters.md](docs/many-adapters.md) | a whole site: blank board to working console, with gdoc2netcfg |
| [firmware/](firmware/README.md) | the driver, its commands, build, flash and tests |
| [config/example.txt](config/example.txt) | adapter settings with placeholders |
| [scripts/prepare_boards.py](scripts/prepare_boards.py) | writes the firmware to one board after another and joins them to the Wi-Fi: [how](docs/many-adapters.md#step-1-with-a-script) |
| [scripts/draw_wiring.py](scripts/draw_wiring.py) | draws the diagrams: `uv run scripts/draw_wiring.py` |

## Related

[esp-to-rs232](https://github.com/mithro/esp-to-rs232) is a board that plugs
onto a PC's RS-232 port and takes its power from it. A Pi's UART is 3.3 V, so
it needs no such board, only wires.

## Licence

Everything in this repository is Apache 2.0, see [LICENSE](LICENSE), except
`firmware/patches/`, which changes Tasmota and is GPL-3.0 like Tasmota itself.

Tasmota is GPL-3.0 and is not included here: the build fetches it. **Firmware
built from the two together is GPL-3.0**, so whoever passes on a built image
has to offer its source: this repository and the Tasmota release that
[firmware/build.py](firmware/build.py) names.
