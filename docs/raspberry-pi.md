# Turning on the Raspberry Pi's serial console

For the 3B+, 4, 5, Zero W and Zero 2 W. From Raspberry Pi's own documentation,
read on 25 Dec 2026
([UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html),
[config.txt](https://www.raspberrypi.com/documentation/computers/config_txt.html),
[bootloader](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#raspberry-pi-bootloader-configuration)).
Tried with this adapter on a Pi 5, on the 40-pin header. The other models haven't been yet.

The files are in `/boot/firmware/` on current Raspberry Pi OS. Everything runs
at 115200 baud, 8N1, which is what the adapter expects.

## All five: `cmdline.txt`

It is a single line. Have `console=serial0,115200` in it and take out `quiet`,
which hides the kernel's boot messages:

```
console=serial0,115200 console=tty1 root=... rootwait
```

`serial0` is the right UART on every model. It also gets you a login prompt.

**Name only one serial port.** With `ttyAMA10` and `ttyAMA0` both there, Linux
prints [only on the first](https://docs.kernel.org/admin-guide/serial-console.html).
`cat /proc/consoles` shows which one it took.

## 3B+, 4, Zero W and Zero 2 W

In `config.txt`:

```
enable_uart=1
uart_2ndstage=1
dtoverlay=disable-bt
gpio=16=a3,pd
gpio=17=a3
```

| Line | Does |
|---|---|
| `enable_uart=1` | turns on the UART on pins 8 and 10. Without it there is no console on these models |
| `uart_2ndstage=1` | optional: also logs `start.elf`, before the kernel |
| `dtoverlay=disable-bt` | puts the full PL011 UART on the header in place of the mini UART, and turns Bluetooth off. `miniuart-bt` instead keeps Bluetooth, on the mini UART |
| `gpio=16=a3,pd` and `gpio=17=a3` | make pins 36 and 11 CTS and RTS, for the blue and green wires |

`enable_uart=1` alone is enough for a boot log. The mini UART can do neither
[SysRq](#sysrq-over-the-console) nor [flow control](flow-control.md), so those
need the `dtoverlay` line too.

The bootloader before that has a log of its own:

| Model | How |
|---|---|
| 4 | `sudo rpi-eeprom-config --edit`, set `BOOT_UART=1` |
| 3B+, Zero W, Zero 2 W | `sed -i -e "s/BOOT_UART=0/BOOT_UART=1/" bootcode.bin` on the boot partition |

## Raspberry Pi 5

The adapter is on [J16, the UART connector](wiring.md#raspberry-pi-5), which is the
Pi 5's first serial port and `serial0`. Nothing is needed in `config.txt`.

* **Bootloader log:** `sudo rpi-eeprom-config --edit`, set `BOOT_UART=1`. It comes
  out on this connector.
* **Leave out `enable_uart=1`.** With it, the Pi 5 moves the kernel's log to pins 8
  and 10 when it finds nothing plugged into the UART connector. Raspberry Pi
  doesn't say how it tells, and the adapter is still starting at that moment.
* **Leave out `enable_rp1_uart=1`**, which sends the later firmware messages to
  pins 8 and 10.
* It is a full PL011, so SysRq works. Flow control doesn't: the connector has no
  pins for it.

### Or on the 40-pin header

Wired like the 3B+ and 4: black to pin 6, yellow to pin 8, orange to pin 10. In
`config.txt`:

```
dtoverlay=uart0-pi5
```

and in `cmdline.txt` have `console=ttyAMA0,115200`, with no `console=ttyAMA10` or
`console=serial0`.

* On 26 Dec 2026 a Pi 5 with Raspberry Pi OS (Debian 13, kernel 6.18) was restarted
  this way. The adapter caught it from the kernel's first line to the login prompt,
  672 lines in 19 seconds, and counted nothing lost.
* If a tool such as Ansible writes the Pi's `cmdline.txt`, change it there too, or
  the second port comes back.
* **What you lose:** the bootloader and firmware messages before the kernel, which stay
  on J16, and the kernel's log and login on J16.
* `dtoverlay=uart0-pi5,ctsrts` adds CTS and RTS on pins 36 and 11, for
  [flow control](flow-control.md). Not yet tried.
* `uart_2ndstage=1` adds nothing on the header.

## Kernel messages stop after about 5 seconds

Raspberry Pi OS sets `kernel.printk = 3 4 1 3` in `/etc/sysctl.d/98-rpi.conf`. From
then on Linux prints only errors on a console, on any port. On the Pi 5 above that
left out 85 of 562 lines, such as the display, Bluetooth and Wi-Fi drivers starting.
They are still in `dmesg`. To have them on the console too:

```
echo 'kernel.printk = 7 4 1 7' | sudo tee /etc/sysctl.d/99-console.conf
```

That also puts them on the Pi's screen. Not yet tried.

## If the kernel stops before its console starts

`earlycon` prints from much earlier. Add the one for your model to
`cmdline.txt`, and take it out again afterwards. Raspberry Pi warns that **the
wrong one can stop the Pi from booting**.

| Model | As it comes (mini UART) | With `disable-bt` or `miniuart-bt` (PL011) |
|---|---|---|
| Zero W | `earlycon=uart8250,mmio32,0x20215040` | `earlycon=pl011,mmio32,0x20201000` |
| 3B+, Zero 2 W | `earlycon=uart8250,mmio32,0x3f215040` | `earlycon=pl011,mmio32,0x3f201000` |
| 4 | `earlycon=uart8250,mmio32,0xfe215040` | `earlycon=pl011,mmio32,0xfe201000` |
| 5 | `earlycon=pl011,0x107d001000,115200n8` | |

## SysRq over the console

A serial break followed within five seconds by a key is a
[magic SysRq](https://docs.kernel.org/admin-guide/sysrq.html): `h` for help, `s`
to sync, `b` to reboot. It works on a kernel that no longer answers the
network. It needs the PL011 UART (see above) and SysRq allowed:

```
echo 'kernel.sysrq = 1' | sudo tee /etc/sysctl.d/90-sysrq.conf
sudo sysctl --system
```

Send the break from conserver with `Ctrl-E c l 0`, from telnet with `send brk`,
or with the adapter's `ConBreak` command. Anyone who can type at the console
can then reboot the Pi without logging in.
