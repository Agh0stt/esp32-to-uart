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
| Zero W | the square hole marked **RUN**, under pin 39 | |
| Zero 2 W | the **RUN** pad on the underside, behind pin 39 | |
| 5 | J2, beside the USB-C socket: the **square** hole | `ConResetMode 5` |

The drawings are in [wiring.md](wiring.md).

## What the holes are

Only the holes in bold take a wire.

| Raspberry Pi | Hole | What it is | Joined to ground, it | Voltage |
|---|---|---|---|---|
| 3B+ | **RUN** | the processor's reset | resets the processor. The power stays on | 3.3 V, inferred |
| 3B+ | PEN | "power enable", called `GLOBAL_EN` in the schematic: the on switch of the power chip | switches the whole board off until it is let go, about 0.01 A | 5 V, inferred from the Pi 4 |
| 4 | **RUN** | the processor's reset | resets the processor. The power stays on | 3.3 V |
| 4 | the middle one, not labelled | ground | | 0 V |
| 4 | GLOBAL_EN, may be printed `EN` | the on switch of the power chip | switches the whole board off until it is let go. Also starts a Pi 4 that was halted | 5 V |
| Zero W | **RUN**, the square one | the processor's reset | resets the processor | 3.3 V |
| Zero W | the round one beside it | ground, inferred | | 0 V |
| Zero 2 W | **RUN**, a pad underneath | the processor's reset | resets the processor | 3.3 V, inferred |
| 5 | **J2, the square one** | the power button | short: starts it, or asks it to shut down. Held: forces the power off | 3.3 to 3.5 V |
| 5 | J2, the round one | ground | | 0 V |

* **PEN and GLOBAL_EN stay empty.** They carry 5 V, which is too much for the
  SuperMini. RUN does the job, and leaves the 5 V pin alone.
* **The 3B+ has no ground hole there.** Its two holes are RUN and PEN, so don't
  bridge them. Ground comes from pin 6 of the header, the black wire.
* **On the Zero W, the two holes below RUN are `TV`**, the composite video output.
  They aren't used here.
* Which Zero W hole is ground is inferred: bridging the two resets the board, and
  the square one lines up with the Zero 2 W's RUN pad. Check with a meter: the
  round one should be joined to pin 6.

**Take the white wire off together with the red one.** An ESP32 without power
pulls the wire low, which would hold the Pi in reset, or force a Pi 5 off.

## No transistor needed

GPIO5 only pulls low, so what matters is the voltage it sees when it lets go. The
ESP32-C3 takes its own supply plus 0.3 V, about 3.6 V:

| Raspberry Pi | Voltage | How sure |
|---|---|---|
| 4 | 3.3 V | Raspberry Pi's schematics say so |
| 5, J2 | about 3.3 to 3.5 V | measured by someone else, on one board, and it fits Raspberry Pi's own figures: see below |
| Zero W | 3.3 V | reported by users |
| 3B+, Zero 2 W | 3.3 V | **inferred**: RUN is the processor's own reset pin, a 3.3 V part |

Before you connect the wire, measure from its hole to ground with the Pi on. Up to
3.6 V is fine. If it is more, don't connect it.

**Pi 5:** the test point next to J2, TP42, reads 3.48 V when the 5 V supply is at
5.43 V, and 3.33 V when it is at 5.20 V. Both are 64% of the supply, so J2 looks
like a 10 kΩ pull-up to 5 V with about 18 kΩ to ground. The reading without power,
12 kΩ to ground, fits that too. The Compute Module 5,
which has the same power chip, has that 10 kΩ to 5 V on its power button. At
5.5 V, the most USB allows, it would be 3.5 V. It should be the same with the Pi 5
forced off, because the 5 V stays on, but there is no reading of that. If the 18 kΩ
were missing in that state, J2 would go to 5 V through 10 kΩ, about 0.1 mA into
GPIO5: above the datasheet's voltage limit, though far too little current to heat
anything. So measure J2 once more with the Pi 5 forced off. If it is over 3.6 V,
put an N-channel MOSFET such as a BSS138 in the white wire: source to GPIO5,
drain to J2, gate to the SuperMini's 3V3.

## Raspberry Pi 5

The Pi 5 has no RUN hole. J2 is a second power button, so `ConResetMode 5` does
what you would do by hand: hold it for 8 seconds, which forces the power off,
let go for 3 seconds, and press it briefly to start again. Raspberry Pi gives
"more than 5 seconds" for the Compute Module 5.

Check J2 with a meter before you connect it: the round hole should be joined to
ground, for example pin 6, and the square one not.

The second press needs the adapter to have power while the Pi 5 is off. Raspberry
Pi's HAT+ specification says that the 5 V on the header stays on in both of the
Pi's off states, until it is unplugged. It doesn't mention a forced power-off by
name, so that is one to check on the bench.

With `ConResetMode 1` a Pi 5 would only see a short press, which asks it to shut
down.

**TP2**, a test point on the underside near the USB-C corner, may be the Pi 5's
real RUN line. That is unconfirmed, and another source has it as a 3.3 V supply,
which must never be joined to ground. It isn't used here. Someone who wants to
find out should start with the Pi unplugged, and measure the resistance from TP2
to ground and to 3.3 V: close to zero to 3.3 V means a supply.

## Who can do it

It is on from the start, but it **refuses until `WebPassword` is set**, wherever it
is sent from. Without one, anyone on the network could send it. After that:

| From | |
|---|---|
| USB | anyone with the board in their hand |
| the web page and its `cm?cmnd=` address | whoever has the password |
| MQTT, if you set up a broker | anyone who may publish to the adapter's topic |
| the console port, conserver, telnet | nobody. What is typed there goes to the Pi |

Without a `WebPassword`, someone who opens the adapter's page can still set one
and then use it, so set your own when you set up the adapter. `WebServer 0` turns
the page off, and then no password is needed. `ConResetMode 0` turns the command off.

## When it doesn't happen

The pin is only driven during a reset, and only ever pulled low. Otherwise it is
an input. So the Pi isn't reset when the adapter gets power, restarts, crashes,
loses its Wi-Fi or is being updated.

* Only `ConReset 1` does it. `ConReset` alone says whether it would.
* A second one is refused while the first is under way, and so is one while the
  adapter is about to restart.
* It is refused for 10 seconds after connecting to MQTT. A retained `ConReset`
  message, which the broker repeats at every connection, therefore does nothing.

## Where this comes from

| Fact | Source |
|---|---|
| Pi 4: J2's order; "RUN is 3V3, GLOBAL_EN is 5V" | Raspberry Pi's [photograph](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) and [reduced schematics](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-reduced-schematics.pdf) |
| Zero 2 W: the RUN pad and "connect to GND to reset" | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/zero.html) |
| Pi 5: J2, what a press and a long press do | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html) |
| Pi 5: the round hole of J2 is ground | **read from a photograph**, [pi5-boardview](https://github.com/dpetzel/pi5-boardview): it is joined to the copper around it, and the square one has a track of its own. Not metered |
| Pi 5: TP42 and the 5 V rail | [test point readings](https://rpi.dpetzel.info/pi5/rev-1.0/test-points/), one person's, on one board. That TP42 is J2 is read from the photograph |
| Compute Module 5: 10 kΩ to 5 V, held for more than 5 seconds | [CM5 datasheet](https://pip.raspberrypi.com/documents/RP-008180-DS), `PWR_BUT` |
| Zero: RUN is pulled up to 3.3 V | [Arduino forum](https://forum.arduino.cc/t/reseting-the-rpi-zero/1009274) |
| ESP32-C3: input limit; GPIO5 has no pull-up and no pulse at power-up | [datasheet](https://documentation.espressif.com/esp32-c3_datasheet_en.html), tables 5-4 and 2-2 |
| 5 V stays on while the Pi is off | [HAT+ specification](https://pip.raspberrypi.com/documents/RP-008281-DS) |
| 3B+: J2 has two holes, RUN and PEN, and none is ground. Pi 4: the middle hole is ground | [raspberry.tips](https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-reset-button) |
| 3B+: PEN is `GLOBAL_EN`, which goes to the power chip | the same page, and Raspberry Pi's [reduced schematics](https://pip.raspberrypi.com/documents/RP-008339-DS). That it is 5 V is **inferred**: the Pi 4 has the same net at 5 V |
| 3B+: what PEN and RUN do, and the 0.01 A | [Core Electronics forum](https://forum.core-electronics.com.au/t/raspberry-pi-3b-pen-run-headers-clarification/2741), measured by their support |
| Pi 4: GLOBAL_EN starts a halted Pi | [Raspberry Pi documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html), `WAKE_ON_GPIO` |
| Compute Module 4: GLOBAL_EN has 100 kΩ to 5 V, and low switches the power off | [CM4 datasheet](https://pip.raspberrypi.com/documents/RP-008168-DS). The Pi 4's own resistor isn't in its schematics |
| Zero W: bridging the two RUN holes resets it | [DeepBlue](https://deepbluembedded.com/raspberry-pi-zero-w-pinout-datasheet-schematic/) |
| Zero W: which hole is RUN | **inferred** from the Zero 2 W's pad, which is in the same place as the square hole |
