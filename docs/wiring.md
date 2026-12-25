# Wiring an ESP32-C3 SuperMini to a Raspberry Pi

> [!WARNING]
> Not tested on hardware yet.

The same three pins carry the console on every Raspberry Pi with a 40-pin
header. Ground, TXD and RXD sit side by side, so a 3-way connector fits.

| Raspberry Pi | Wire | SuperMini | What it carries |
|---|---|---|---|
| pin 6, ground | black | G | the shared ground: without it neither side can read the other |
| pin 8, GPIO 14, TXD | blue | 3 (GPIO3, RX) | what the Pi prints |
| pin 10, GPIO 15, RXD | yellow | 4 (GPIO4, TX) | what you type |

**TX and RX cross over.** Each board's TX goes to the other board's RX.

Both sides are 3.3 V, so there is no level shifter. Neither side takes 5 V on
these pins.

## Power: pick one

### Its own USB supply (recommended)

![Wiring with its own USB supply](images/wiring-usb-power.svg)

* The adapter is already running when the Pi starts, so it gets the first byte,
  and it keeps its buffer when the Pi loses power.
* **Leave 5V and 3V3 on the SuperMini empty.** Its 5V pad can be joined straight
  to the USB socket's supply. Wired to the Pi's 5 V as well, the two supplies
  would feed each other.
* **1 kΩ in the blue and in the yellow wire.** With two supplies, one board can
  be off while the other still drives a wire at 3.3 V, and that current goes in
  through the switched-off board's pin. The resistors keep it to about 3 mA.
  They make no difference to the signal at 115200 baud.

### The Pi's 5 V

![Wiring powered by the Pi](images/wiring-pi-power.svg)

* One more wire, orange, from the Pi's pin 2 to the SuperMini's **5V** pad.
  Never to 3V3 or a GPIO.
* **Nothing in the SuperMini's USB socket** while that wire is on. Take it off
  before you write firmware over USB.
* The adapter starts together with the Pi. How much of the earliest bootloader
  output it misses hasn't been measured yet.
* It restarts, and loses its buffer, whenever the Pi loses power. A crash or a
  reboot doesn't cut the 5 V.

## Listening only

Leave out the yellow wire and nothing on the network can type at the Pi,
whatever the adapter's settings say. `ConWrite 0` does the same in firmware: it
leaves GPIO4 unconnected.

## Why these SuperMini pins

* **GPIO3 and GPIO4** are the pins esp32-to-gps uses for its UART, next to
  ground and 5V.
* **Not GPIO20 and GPIO21.** They are the ESP32's own UART0, and its ROM prints
  a boot message on GPIO21 at every reset. The Pi would take that as typing.
* **Not GPIO2, GPIO8 or GPIO9.** The ESP32-C3 reads them as it starts. A Pi
  holding one at the wrong level would keep it from booting.

## Where this comes from

| Fact | Source |
|---|---|
| Pi pins 6, 8 and 10 and what they carry; 3.3 V only | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio) |
| SuperMini pin order, boot straps, ROM output on GPIO21 | [esp32-to-gps](https://github.com/mithro/esp32-to-gps/blob/main/docs/wiring.md) |
| The resistors | worked out here: (3.3 V − 0.6 V) / 1 kΩ = 2.7 mA |

The boards in the diagrams are drawn by `scripts/draw_wiring.py`, not
photographs. The header and the SuperMini are to scale. The other parts on the
Pi only show which way round it is.
