# Turning on the Raspberry Pi's serial console

From Raspberry Pi's own documentation, read on 25 Dec 2026
([UARTs](https://www.raspberrypi.com/documentation/computers/configuration.html),
[config.txt](https://www.raspberrypi.com/documentation/computers/config_txt.html),
[bootloader](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#raspberry-pi-bootloader-configuration)).
Not yet tried with this adapter.

The files are in `/boot/firmware/` on current Raspberry Pi OS. Everything runs
at 115200 baud, 8N1, which is what the adapter expects.

## Every model: the kernel's log and a login prompt

In `config.txt`:

```
enable_uart=1
```

In `cmdline.txt`, which is a single line, have `console=serial0,115200` and take
out `quiet`. `quiet` is what hides the kernel's boot messages:

```
console=serial0,115200 console=tty1 root=... rootwait
```

`sudo raspi-config` does the same under *Interface Options*, *Serial Port*: yes
to the login shell. It doesn't take out `quiet`.

## What differs between models

| Model | UART on pins 8 and 10 | What to know |
|---|---|---|
| 1, 2, Zero | PL011 | on by default |
| Zero W, Zero 2 W, 3, 4 | mini UART | off until `enable_uart=1`, which also fixes the core clock so the speed stays right |
| 5, 500 | PL011, but the console goes to the 3-pin debug connector first | with `enable_uart=1` and **nothing plugged into the debug connector**, it comes out on pins 8 and 10 |

The mini UART can't detect a serial break, so a
[SysRq key](#sysrq-over-the-console) doesn't work there. To put the full UART on
the header instead, add one of these to `config.txt`:

```
dtoverlay=miniuart-bt    # Bluetooth moves to the mini UART
dtoverlay=disable-bt     # or: no Bluetooth
```

## Before the kernel: the bootloader's log

| Model | Setting | Where |
|---|---|---|
| 4, 5 | `BOOT_UART=1` | the bootloader's own settings: `sudo rpi-eeprom-config --edit` |
| all | `uart_2ndstage=1` | `config.txt`: logs `start.elf` too |
| 5 | `enable_rp1_uart=1` | `config.txt`: later firmware messages come out on pins 8 and 10 |
| before 4 | set `BOOT_UART=1` inside `bootcode.bin` | `sed -i -e "s/BOOT_UART=0/BOOT_UART=1/" bootcode.bin` on the boot partition |

On a **Pi 5** the very first bootloader output goes to the debug connector, not
to the 40-pin header. To capture that as well, wire the adapter to the debug
connector's ground, TX and RX instead.

## If the kernel stops before its console starts

`earlycon` prints from much earlier. Add the one for your model to
`cmdline.txt`, and take it out again afterwards. Raspberry Pi warns that **the
wrong one can stop the Pi from booting**.

| Model | Mini UART | PL011 |
|---|---|---|
| 1, Zero, Zero W | `earlycon=uart8250,mmio32,0x20215040` | `earlycon=pl011,mmio32,0x20201000` |
| 2, 3, Zero 2 W | `earlycon=uart8250,mmio32,0x3f215040` | `earlycon=pl011,mmio32,0x3f201000` |
| 4 | `earlycon=uart8250,mmio32,0xfe215040` | `earlycon=pl011,mmio32,0xfe201000` |
| 5, debug connector only | | `earlycon=pl011,0x107d001000,115200n8` |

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
