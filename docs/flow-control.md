# Flow control (RTS and CTS)

> [!WARNING]
> Not tested on hardware yet. What the Pi does is read from its kernel's source
> (raspberrypi/linux, rpi-6.12.y, 26 Dec 2026).

Optional, and off by default. **It doesn't make the boot log more complete:** the
kernel ignores CTS while it prints its messages. What it protects is what comes
after, from programs, services and the login prompt, and what you paste in.

| Raspberry Pi | |
|---|---|
| 3B+, 4, Zero W, Zero 2 W | yes, with two more wires and the PL011 UART |
| 5, on its UART connector | no, it has only TX, RX and ground |

![The two extra wires](images/wiring-flow-control.svg)

| Raspberry Pi | Wire | SuperMini | |
|---|---|---|---|
| pin 11, GPIO 17, RTS | green | 0 (GPIO0, CTS) | the Pi tells the adapter to wait |
| pin 36, GPIO 16, CTS | blue | 1 (GPIO1, RTS) | the adapter tells the Pi to wait |

## Turn it on

On the adapter, then it restarts:

```
ConFlow 1
```

On the Pi, in `config.txt`. The first line is needed because the mini UART's
driver has no flow control; `miniuart-bt` does as well:

```
dtoverlay=disable-bt
gpio=16=a3,pd
gpio=17=a3
```

Then have the login prompt use it. Run `systemctl cat serial-getty@ttyAMA0`, copy
its `ExecStart=` line, and with `sudo systemctl edit serial-getty@ttyAMA0` add it
again with `-h` after `agetty`:

```
[Service]
ExecStart=
ExecStart=-/sbin/agetty -h ...the rest of the line as it was...
```

Don't put an `r` in `console=serial0,115200`. On the mini UART the kernel then
waits up to a second for every character when CTS says no.

## Can it hold up the Pi?

* **While the Wi-Fi or conserver is away: no.** The adapter goes on taking data
  and drops the oldest when its buffer is full. It never says "wait" for that.
* **When it does say "wait":** when its UART has 100 bytes that nothing has read,
  which happens for a moment while the ESP32-C3 writes to its flash.
* **At boot: no.** The kernel's messages don't look at CTS.
* **With the adapter off or its blue wire missing: no.** `pd` holds the Pi's CTS
  low, which means "go ahead".
* **With the adapter hung while its RTS says "wait":** programs that write to the
  serial port would stop there, a login prompt for example. The rest of the Pi
  goes on.
