# Resetting the Pi

> [!WARNING]
> Not tested on hardware yet.

`ConReset 1` on the adapter resets a Pi that no longer answers, through the white
wire. It is the same as pressing a reset button: **nothing is shut down first, so
the SD card can lose data**. Try `sudo reboot` or
[SysRq](raspberry-pi.md#sysrq-over-the-console) before it.

| Raspberry Pi | White wire from GPIO5 to | Setting |
|---|---|---|
| 3B+ | J2, the hole printed **RUN**, under the PoE pins. Leave **PEN** empty | |
| 4 | J2, the hole printed **RUN**, between the display connector and the USB-C socket. Leave **GLOBAL_EN** empty: it carries 5 V | |
| Zero W | the **RUN** hole that isn't ground, under pins 37 and 39 | |
| Zero 2 W | the **RUN** pad on the underside, behind pin 39 | |
| 5 | J2, beside the USB-C socket: the **square** hole, **through a BSS138** | `ConResetMode 5` |

The drawings are in [wiring.md](wiring.md).

Take the white wire off whenever the adapter has no power but the Pi does. An
unpowered ESP32 can pull RUN low, and the Pi would stay in reset.

## Raspberry Pi 5

The Pi 5 has no RUN hole. J2 is a second power button, so `ConResetMode 5` does
what you would do by hand: hold it for 10 seconds, which forces the power off,
let go for 3 seconds, and press it briefly to start again. Raspberry Pi doesn't
give the time it has to be held, so 10 seconds still has to be tried out.

Check J2 with a meter before you connect it: the round hole should be joined to
ground, for example pin 6, and the square one not.

The second press needs the adapter to have power while the Pi 5 is off.
Raspberry Pi says that 5 V stays on for HATs when all the Pi's other supplies are
off, but not in so many words for a forced power-off on a Pi 5. **Try it on the
bench:** if pin 2 loses its 5 V, the Pi stays off until someone presses its
button.

With `ConResetMode 1` a Pi 5 would only see a short press, which asks it to shut
down.

J2's voltage isn't documented, and the ESP32-C3 takes 3.3 V at most. The BSS138,
an N-channel MOSFET, keeps the two apart:

| BSS138 | to |
|---|---|
| gate | the SuperMini's 3V3 pad |
| source | GPIO5 |
| drain | J2, square hole |

Pulling GPIO5 low turns it on and connects J2 to ground. With GPIO5 let go, or
the adapter off, it is open. A 2N7002 works in its place.

**TP2**, a test point on the underside near the USB-C corner, may be the Pi 5's
real RUN line. That is unconfirmed, and another source has it as a 3.3 V supply,
which must never be joined to ground. It isn't used here. Someone who wants to
find out should start with the Pi unplugged, and measure the resistance from TP2
to ground and to 3.3 V: close to zero to 3.3 V means a supply.

## Who can do it

It works without any setup, so it matters who can send the command:

| From | |
|---|---|
| USB | anyone with the cable in their hand |
| the web page and its `cm?cmnd=` address | only once `WebPassword` is set |
| MQTT, if you set up a broker | anyone who may publish to the adapter's topic |
| the console port, conserver, telnet | nobody. What is typed there goes to the Pi |

Without a `WebPassword`, someone who opens the adapter's page can still set one
and then use it, so set your own first. `ConResetMode 0` turns the command off.

## When it doesn't happen

The pin is only driven during a reset, and only ever pulled low. Otherwise it is
an input. So the Pi isn't reset when the adapter gets power, restarts, crashes,
loses its Wi-Fi or is being updated.

* Only `ConReset 1` does it. `ConReset` alone says whether it would.
* A second one is refused while the first is under way, and so is one while the
  adapter is about to restart.
* From MQTT it is refused for 10 seconds after connecting. A retained `ConReset`
  message, which the broker repeats at every connection, therefore does nothing.

## Where this comes from

| Fact | Source |
|---|---|
| Pi 4: J2's order; "RUN is 3V3, GLOBAL_EN is 5V" | Raspberry Pi's [photograph](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) and [reduced schematics](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-reduced-schematics.pdf) |
| Zero 2 W: the RUN pad and "connect to GND to reset" | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/zero.html) |
| Pi 5: J2, what a press and a long press do | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) |
| Pi 5: the round hole of J2 is ground | **read from a photograph**, [pi5-boardview](https://github.com/dpetzel/pi5-boardview): it is joined to the copper around it, and the square one has a track of its own. Not metered |
| 5 V stays on with the Pi's other supplies off | [`POWER_OFF_ON_HALT`](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#raspberry-pi-bootloader-configuration) |
| 3B+: RUN and PEN on J2 | [raspberry.tips](https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-reset-button) |
| 3B+, Zero W, Zero 2 W: RUN is 3.3 V | **inferred**: it goes to the processor's own reset pin, which is a 3.3 V part. Measure it before you connect it: at most 3.3 V to ground with the Pi on |
| Zero W: which hole is RUN | **inferred** from the Zero 2 W's pad, which is in the same place as the square hole |
