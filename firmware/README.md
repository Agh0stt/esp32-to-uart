# Firmware

Tasmota for an ESP32-C3 SuperMini wired to a Raspberry Pi, as in
[docs/wiring.md](../docs/wiring.md).

> [!WARNING]
> Tested on one SuperMini with one Pi 5. The reset and flow control wires aren't tested yet.

## Why a driver of its own

Checked in the source of Tasmota 16.1.0:

* Its **TCP bridge** never passes serial data to syslog. It appears there only as
  hex, at the most detailed log level.
* The bridge keeps about 256 bytes, 22 ms at 115200 baud, and reads them from
  the main loop. A boot log overruns that whenever Tasmota does something else.
* It keeps nothing from before a client connects or while the Wi-Fi is down.
* Its allow list takes one address, and is forgotten at a restart.

`driver/xdrv_41_0_console_bridge.ino` takes that bridge's place. Tasmota's
own files are changed in three places: [for USB](#usb-stays-on),
[for restarts](#settings-sent-just-before-a-restart) and [for passwords](#passwords-stay-out-of-the-log).

| File | Does |
|---|---|
| `driver/console_core.h` | buffer, syslog lines, TCP and telnet. Plain C, so it is tested on a PC |
| `driver/xdrv_41_0_console_bridge.ino` | joins it to Tasmota: UART, settings, commands, web page |
| `patches/` | the changes to Tasmota itself, GPL-3.0 |
| `overlay/` | build settings, and the pins: GPIO3 *TCP Rx*, GPIO4 *TCP Tx* |

It always uses the ESP32-C3's UART1. Don't set up another serial device in Tasmota
beside it.

The driver opens the UART itself, on GPIO3 at 115200 8N1, before Tasmota starts:
Tasmota alone would first read its settings. A task of its own reads the UART into the buffer. Every client, and syslog,
reads from there at its own pace, so a stalled one can't hold up the rest.

## USB stays on

**USB must connect at any time**: at power-up, or hours later, and through a hub.

As released, Tasmota looks for a USB host for 250 ms as it starts. If it sees none,
it turns USB off until the next start. An adapter that a Pi powers has no host then,
and one that has just been plugged in is often not seen in time. It can also stall
for 2 seconds per log line when a computer is there but nothing reads the port.

[patches/usb-console.patch](patches/usb-console.patch) changes both. It comes from
[esp32-to-gps](https://github.com/mithro/esp32-to-gps), where it was tested on three
boards. Version 0.1.0 of this firmware didn't have it.

If USB doesn't come up all the same, the chip's own loader always has it: take the
other wires off, hold **BOOT** and plug USB in.

It also reads out whatever came in over USB before Tasmota started. Up to 0.1.1, one
such byte left the USB console printing but deaf to commands, until a reset through USB.
Tested on one SuperMini with 0.1.2, on 2026-12-26: three times out of three, a command
sent at the chip's first line was thrown away, and USB answered after `Info1`.

How 0.1.1 and earlier go deaf, on the same board and day: it was restarted with
`Restart 1` over the network, and one `Status 2` was sent over USB as the chip printed
its first line (`ESP-ROM:`), before Tasmota had started. From then on the board still
printed its log over USB, but answered no command there. The web page and the network
went on working. Two more `Restart 1`, with nothing sent until Tasmota had printed its
`Info1` line, did not bring it back. A reset through USB (`esptool` does one when it
finishes) did, every time. Unplugging was not tried.

[scripts/prepare_boards.py](../scripts/prepare_boards.py) also meets those releases,
so after a restart it sends nothing until Tasmota has printed `Info1` (or, for a board
with no Wi-Fi, 5 seconds after the `Project uart` line), and resets the board through
USB once if it gets no answer.

## Settings sent just before a restart

Tasmota saves its settings a second before it restarts. What is set in that second was
answered as done and then lost, such as a `WebPassword` sent over HTTP right after a
`Hostname`. [patches/save-before-restart.patch](patches/save-before-restart.patch)
saves once more at the last moment.

`/cm` also takes commands without a `Referer` here (`SetOption128 1`), as gdoc2netcfg
and similar tools send them. Set a `WebPassword`: it is what keeps others out.

## Passwords stay out of the log

As released, Tasmota logs `WebPassword secret` as it was typed, and answers it with the
password. It keeps its log in memory while `SysLog` is 0, and sends all of it when
`SysLog` is turned on. [patches/hide-passwords.patch](patches/hide-passwords.patch) puts
asterisks there instead, from 0.1.3:

* what follows `Password`, `WebPassword`, `MqttPassword` or `WifiTest` is left out of
  every log line, with the rest of that line;
* those commands always answer `****`, over HTTP and MQTT too.

A password in a command with a typing error, such as `Pasword1 secret`, is still
logged. So is one that a rule or a script keeps under another name.

## The strongest access point

As released, Tasmota goes back to the access point it used last when it starts, however
weak that is now, and looks for a better one every 44 minutes. From 0.1.4 it also looks:

* **after a start**, 10 seconds after it is on the Wi-Fi;
* **while the signal is weak**, less than -70 dBm for half a minute: at most every 5 minutes at
  first, then every 10, 20 and 40. Ten minutes of a good signal (-65 dBm or more) start that over.

It moves for a gain of more than 10 dB, and then remembers the new access point, not the
one before. The log says `CON: Wi-Fi at -83 dBm, looking for a stronger access point`.

What the Pi prints meanwhile stays in the buffer. A move does cut conserver's connection:
it notices after up to 90 seconds with the
[keepalive setting](../docs/many-adapters.md#why-the-keepalive-setting), and then gets what
it missed. The new access point is saved to flash, which can cost a few characters if the
Pi is printing at that moment ([flash writes](#test)).

An access point with the same name that lets the board on but gives it no address, or
refuses it, can still win by its signal: nothing here remembers that it was no use.

`SetOption57 0` turns off all this looking, and Tasmota's own every 44 minutes with it.
An access point chosen by hand (`BSSId`) is left alone.

**Leave `SetOption56` off.** It makes Tasmota look before it connects, but then, going by
its source, a board whose access point goes away may not change to another one in reach. It
also never finds a hidden network.

The rules for when to look are tested on a PC. The emulator has no Wi-Fi, so a move
has not been seen on a board with this release yet.

## Which release

`Status 2` and the foot of the web page show it, from 0.1.3: `16.1.0(uart-0.1.4)` is this
firmware's 0.1.4 on Tasmota 16.1.0. Before that they show only `16.1.0(uart)`.
It is set in `overlay/platformio_override.ini`.

## Commands

| Command | Default | |
|---|---|---|
| `ConAllow` | none | who may connect: `192.0.2.10, 198.51.100.0/24`, `any` or `none` |
| `ConPort` | 4001 | TCP port, 0 to close it |
| `ConProtocol` | 1 | 1 telnet, 0 raw |
| `ConWrite` | 1 | 0 leaves the TX pin unconnected. Changing it restarts the adapter |
| `ConReplay` | 1 | a new connection gets: 0 only what comes next, 1 also what nobody has had yet, 2 the whole buffer |
| `ConSyslog` | 1 | send lines to `LogHost`, `LogPort` |
| `ConName` | the adapter's host name | host name on those lines |
| `ConBaud` | 115200 | speed |
| `ConSerial` | 8N1 | data bits, parity, stop bits |
| `ConFlow` | 1 | [RTS and CTS](../docs/flow-control.md) on GPIO1 and GPIO0, 0 leaves those pins alone. Changing it restarts the adapter |
| `ConBreak` | | send a serial break |
| `ConResetMode` | 1 | what [`ConReset`](../docs/reset.md) does: 1 pulls the Pi's RUN low, 5 works a Pi 5's power button, 0 nothing |
| `ConReset 1` | | reset the Pi. Without the 1 it only says whether it would |
| `ConStatus` | | counters and clients, as JSON |
| `ConConfig` | | every setting above, as JSON |

## Build

```
uv run firmware/build.py
```

This fetches Tasmota at the release pinned in `build.py`, builds its recovery
image, copies in `driver/`
and `overlay/`, builds with pioarduino (the PlatformIO fork that Tasmota uses)
and puts the images in `firmware/dist/`.

## Write it to a SuperMini

**Take the red wire off first**: USB and the Pi would feed each other. Then, with the
board on USB, keep a copy of what is on it and write the full image:

```
uvx esptool --chip esp32c3 --port /dev/ttyACM0 read-flash 0 0x400000 backup.bin
uvx esptool --chip esp32c3 --port /dev/ttyACM0 write-flash 0 firmware/dist/tasmota32c3-uart.factory.bin
```

If the board isn't found, hold **BOOT** while you plug it in. A board with a reset
button can stay plugged in: hold **BOOT**, press **RST** and let go of BOOT.

Later versions can go on over Wi-Fi, with `tasmota32c3-uart.bin` on the web
page's *Firmware Upgrade*.

## Test

The tests run `console_core.h` on a PC, against the real conserver, rsyslog and
telnet:

```
sudo apt install conserver-server conserver-client rsyslog telnet gcc g++
uv run --no-project --with pytest --with cffi --with setuptools pytest firmware/tests
```

They check, among other things, that a boot log from before conserver connects
arrives complete, that what it missed while away arrives once, and that syslog
gets every line with the time it was printed.

What they don't cover: the UART, the Wi-Fi and the driver around the core. Two
things to look at on the bench:

* **Flash writes.** Saving a setting stops the ESP32-C3 from reading its UART for
  a moment. Output arriving just then may be lost. `ConStatus` counts it as
  `Overruns`.
* **How soon it listens.** `ConStatus` shows it as `StartMs`, counted from when the
  application started: 3 ms on a SuperMini. The time from power-on is longer,
  because the chip loads the firmware first. The chip can't measure that itself.
