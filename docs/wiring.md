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
| Zero W, Zero 2 W | 40-pin header | RUN, a hole or a pad underneath | [wiring-zero.svg](images/wiring-zero.svg) |

**TX and RX cross over.** Each board's TX goes to the other board's RX. Both
sides are 3.3 V, so there is no level shifter. Neither side takes 5 V on these
pins.

The wire colours are the ones on Raspberry Pi's own debug cable, so they mean
the same in every drawing.

**Before you power it**, for every model:

* Wire it with the Pi off.
* **Nothing in the SuperMini's USB socket** while the red wire is on. To use USB,
  take the red and white wires off first.
* Red goes to the **5V** pad, never to 3V3 or a GPIO: 5 V destroys them.
* **Measure before you connect white**: from its hole to ground, with the Pi on. If
  it is over 3.6 V, leave the wire off.
* TX and RX cross over, and so do RTS and CTS.
* To listen only, leave out orange and white, and green too.

## 3B+ and 4

![Wiring of a Raspberry Pi 3B+](images/wiring-pi3bplus.svg)

* White goes to the J2 hole **printed RUN**. Go by the print: the order of the two
  holes in the drawing isn't checked.
* Leave **PEN** empty. It switches the Pi off, and is probably at 5 V.

![Wiring of a Raspberry Pi 4](images/wiring-pi4.svg)

* White goes to **RUN**, the hole furthest from GLOBAL_EN.
* Leave **GLOBAL_EN** empty. It is at 5 V and switches the Pi off. It may be printed
  `EN`.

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

The two differ only in where the reset wire, white from GPIO5, goes:
[reset.md](reset.md). The holes beside RUN are explained in
[what the holes are](reset.md#what-the-holes-are).

## Zero W and Zero 2 W

![Wiring of a Raspberry Pi Zero W or Zero 2 W](images/wiring-zero.svg)

* **Zero W:** white goes to the square hole marked RUN.
* **Zero 2 W:** there is no hole. RUN is a pad in the same place **on the
  underside**, so white is soldered there.
* The header pins are the same as in the table above.

## Raspberry Pi 5

![Wiring of a Raspberry Pi 5](images/wiring-pi5.svg)

* White goes to the **square** hole of J2, beside the USB-C socket. The round one is
  ground. Set `ConResetMode 5`.
* **Measure J2's square hole twice**, with the Pi running and forced off. Over 3.6 V
  it [needs a transistor](reset.md#no-transistor-needed).
* Never put 5 V on J16. It has no power pin, so red goes to pin 2 of the header.
* The colours are those of Raspberry Pi's debug cable, 3-pin JST-SH to 0.1 inch.
  Check another make by its pins.

| Raspberry Pi 5 | Wire | SuperMini | What it carries |
|---|---|---|---|
| GPIO header pin 2, 5 V | red | 5V | power |
| J16 pin 2, ground | black | G | the shared ground |
| J16 pin 3, TX | yellow | 3 (GPIO3, RX) | what the Pi prints |
| J16 pin 1, RX | orange | 4 (GPIO4, TX) | what you type |

* The Pi 5's bootloader prints here first, so nothing is missing that would be
  on the 40-pin header. The header works too, wired like the 3B+ and 4, but
  [without those first messages](raspberry-pi.md#or-on-the-40-pin-header).
* J16, printed `UART` on the board, is a 3-pin JST-SH, 1 mm pitch. Raspberry Pi's *3-pin JST-SH to
  0.1-inch header* cable fits; one comes with the Debug Probe. TX and RX are
  named from the Pi's side.
* **It has no power pin**, only ground and two signals, so 5 V comes from the
  GPIO header.
* **It has no flow control** either.
* With the Pi on and nothing else connected, pin 3 (TX) sits at about 3.3 V.

## Power

* **Nothing in the SuperMini's USB socket while the red wire is on.** Its 5V pad
  can be joined straight to the USB socket's supply, and then the Pi and the
  computer would feed each other. Take the red wire off to write firmware over
  USB.
* Red goes to **5V**, never to 3V3 or a GPIO.
* **The Pi's supply has to carry both.** While it sends over Wi-Fi the ESP32-C3 takes up to
  335 mA for moments ([datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-c3_datasheet_en.pdf),
  Wi-Fi current consumption). A Pi 5 is made for a 5 V, 5 A supply, such as Raspberry Pi's
  27 W one; use that when an adapter hangs on it, above all with other things on its USB ports.
* **To see if it is enough:** `vcgencmd get_throttled` should say `0x0` after some hours, and
  `dmesg | grep -i undervoltage` nothing. How much an adapter adds isn't measured yet.
* The adapter starts together with the Pi and restarts, with an empty buffer,
  whenever the Pi loses power. A crash, a reboot or a shutdown that leaves the
  5 V on doesn't affect it. [What it can miss](#what-the-adapter-can-miss) is below.

## What the adapter can miss

Powered by the Pi, both start at the same moment. The adapter hears nothing
until its own bootloader has loaded the firmware. It then listens before
anything else: before Tasmota starts, before the settings are read and before
the Wi-Fi is up.

* **At risk:** the first lines of the Pi's own bootloader, if you turned those on
  (`BOOT_UART`, `uart_2ndstage`), and only after power-on. How much is **not
  measured yet**.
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

The boards in the diagrams are drawn by `scripts/draw_wiring.py`, not
photographs. Outlines, headers and the SuperMini are to scale. The other parts
only show which way round a board is.
