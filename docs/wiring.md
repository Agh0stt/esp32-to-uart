# Wiring an ESP32-C3 SuperMini to a Raspberry Pi

> [!WARNING]
> Not tested on hardware yet.

The Pi powers the SuperMini from its 5 V pin. Where the console wires go depends
on the model:

| Raspberry Pi | Console | Reset | Drawing |
|---|---|---|---|
| 3B+ | 40-pin header | RUN, on J2 | [wiring-pi3bplus.svg](images/wiring-pi3bplus.svg) |
| 4 | 40-pin header | RUN, on J2 | [wiring-pi4.svg](images/wiring-pi4.svg) |
| 5 | J16, the UART connector between the HDMI ports | J2, a power button | [wiring-pi5.svg](images/wiring-pi5.svg) |
| Zero W | 40-pin header | RUN hole | [wiring-zero-w.svg](images/wiring-zero-w.svg) |
| Zero 2 W | 40-pin header | RUN pad underneath | [wiring-zero-2-w.svg](images/wiring-zero-2-w.svg) |

**TX and RX cross over.** Each board's TX goes to the other board's RX. Both
sides are 3.3 V, so there is no level shifter. Neither side takes 5 V on these
pins.

The wire colours are the ones on Raspberry Pi's own debug cable, so they mean
the same in every drawing.

## 3B+, 4, Zero W and Zero 2 W

![Wiring of a Raspberry Pi 4](images/wiring-pi4.svg)

| Raspberry Pi | Wire | SuperMini | What it carries |
|---|---|---|---|
| pin 2, 5 V | red | 5V | power |
| pin 6, ground | black | G | the shared ground |
| pin 8, GPIO 14, TXD | yellow | 3 (GPIO3, RX) | what the Pi prints |
| pin 10, GPIO 15, RXD | orange | 4 (GPIO4, TX) | what you type |
| pin 11, GPIO 17, RTS | green | 0 (GPIO0, CTS) | the Pi asks the adapter to wait |
| pin 36, GPIO 16, CTS | blue | 1 (GPIO1, RTS) | the adapter asks the Pi to wait |

RTS and CTS cross over too. They do nothing until the Pi is
[set up for them](flow-control.md), and the console works without them.

The reset wire, white from GPIO5, goes to a different place on each model:
[reset.md](reset.md).

## Raspberry Pi 5

![Wiring of a Raspberry Pi 5](images/wiring-pi5.svg)

| Raspberry Pi 5 | Wire | SuperMini | What it carries |
|---|---|---|---|
| GPIO header pin 2, 5 V | red | 5V | power |
| J16 pin 2, ground | black | G | the shared ground |
| J16 pin 3, TX | yellow | 3 (GPIO3, RX) | what the Pi prints |
| J16 pin 1, RX | orange | 4 (GPIO4, TX) | what you type |

* The Pi 5's bootloader prints here first, so nothing is missing that would be
  on the 40-pin header.
* J16, printed `UART` on the board, is a 3-pin JST-SH, 1 mm pitch. Raspberry Pi's *3-pin JST-SH to
  0.1-inch header* cable fits; one comes with the Debug Probe. TX and RX are
  named from the Pi's side.
* **It has no power pin**, only ground and two signals, so 5 V comes from the
  GPIO header.
* **It has no flow control** either.
* The reset wire goes to J2 [through a BSS138](reset.md#raspberry-pi-5).
* Another make of cable can have other colours. With the Pi on and nothing else
  connected, pin 3 (TX) sits at about 3.3 V.

## Power

* **Nothing in the SuperMini's USB socket while the red wire is on.** Its 5V pad
  can be joined straight to the USB socket's supply, and then the Pi and the
  computer would feed each other. Take the red wire off to write firmware over
  USB.
* Red goes to **5V**, never to 3V3 or a GPIO.
* The adapter starts together with the Pi and restarts, with an empty buffer,
  whenever the Pi loses power. A crash, a reboot or a shutdown that leaves the
  5 V on doesn't affect it. [What it can miss](#what-the-adapter-can-miss) is below.

### Alternative: its own USB supply

![Wiring with its own USB supply](images/wiring-usb-power.svg)

Worth it when the first moments after power-on matter, or when the buffer has to
outlive the Pi's power. On a Pi 5, use the UART connector's three wires.

* **Leave 5V and 3V3 on the SuperMini empty.**
* **1 kΩ in the yellow and in the orange wire.** With two supplies, one board can
  be off while the other still drives a wire at 3.3 V, and that current goes in
  through the switched-off board's pin. The resistors keep it to about 3 mA and
  make no difference to the signal at 115200 baud.

## What the adapter can miss

Powered by the Pi, both start at the same moment. The adapter hears nothing
until its own bootloader has loaded the firmware. It then listens before
anything else: before Tasmota starts, before the settings are read and before
the Wi-Fi is up.

* **At risk:** the first lines of the Pi's own bootloader, if you turned those on
  (`BOOT_UART`, `uart_2ndstage`), and only after power-on. How much is **not
  measured yet**: `ConStatus` shows the delay as `PowerOnMs`.
* **Not at risk:** the kernel's log and everything after it. The Pi's bootloader
  takes seconds to get that far. The same goes for a reboot, because the adapter
  keeps running.
* **At another speed than 115200 8N1:** the settings are read a moment later, so
  what comes in before that is garbled.

## Listening only

Leave out the orange and white wires and nothing on the network can type at the Pi
or reset it,
whatever the adapter's settings say. `ConWrite 0` does the same in firmware: it
leaves GPIO4 unconnected. `ConResetMode 0` turns the reset off.

## Why these SuperMini pins

* **GPIO3 and GPIO4** are the pins esp32-to-gps uses for its UART, next to
  ground and 5V.
* **GPIO0 and GPIO1** are for [flow control](flow-control.md).
* **GPIO5** is the [reset](reset.md). It isn't driven while the ESP32-C3 starts.
* **GPIO6, GPIO7 and GPIO10** are left over, for a JTAG probe one day.
* **Not GPIO20 and GPIO21.** They are the ESP32's own UART0, and its ROM prints
  a boot message on GPIO21 at every reset. The Pi would take that as typing.
* **Not GPIO2, GPIO8 or GPIO9.** The ESP32-C3 reads them as it starts. A Pi
  holding one at the wrong level would keep it from booting.

## Where this comes from

| Fact | Source |
|---|---|
| Header pins and what they carry; 3.3 V only | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio) |
| The Pi 5's connector: where it is, and that it is the first UART | [Raspberry Pi 5](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html), [UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html) |
| Its pins, seen from the Pi: 1 RX, 2 ground, 3 TX | [3-pin debug connector specification](https://pip.raspberrypi.com/documents/RP-008189-DS) |
| The cable's colours | [Debug Probe](https://www.raspberrypi.com/documentation/microcontrollers/debug-probe.html) |
| Which end of it is pin 1 | **worked out here**, from Raspberry Pi's photograph of the board and the footprint of JST's BM03B-SRSS-TB. Not checked on a board; the plug fits only one way, so it matters only if you go by position |
| SuperMini pin order, boot straps, ROM output on GPIO21 | [esp32-to-gps](https://github.com/mithro/esp32-to-gps/blob/main/docs/wiring.md) |
| The resistors | worked out here: (3.3 V − 0.6 V) / 1 kΩ = 2.7 mA |

The boards in the diagrams are drawn by `scripts/draw_wiring.py`, not
photographs. Outlines, headers and the SuperMini are to scale. The other parts
only show which way round a board is.
