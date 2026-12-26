# Setting up the adapter, conserver and rsyslog

The addresses here are examples from the ranges reserved for documentation.
`192.0.2.10` stands for the machine running conserver and rsyslog, `192.0.2.50`
for the adapter. For a whole site, see [many-adapters.md](many-adapters.md).

## 1. The adapter

Plug the SuperMini into a computer over USB, with the red wire off, and open
its serial port with any terminal program at 115200 baud. Or join the
`uart-...` Wi-Fi network it opens when it has no settings, and use the web
page's console.

[config/example.txt](../config/example.txt) has every command. The ones it
can't do without:

```
Backlog SSID1 your-wifi-name; Password1 your-wifi-password
WebPassword a-long-password
Hostname examplepi-console
ConName examplepi
ConAllow 192.0.2.10
LogHost 192.0.2.10
```

`ConName` is the host name on the console's syslog messages. Give it the Pi's
name and its console lines sort with the Pi's own logs.

`ConAllow` needs the address that the adapter sees. A router between the two may put
its own there. A refused connection is in the adapter's log as `CON: Refused` with that
address.

`ConStatus` shows what has come in and who is connected. A rising `FrameErrors` or
`Breaks` usually means the speed is wrong; `Rx` staying at 0 with the Pi booting means
the yellow wire or the Pi's settings.

### Many adapters

[scripts/prepare_boards.py](../scripts/prepare_boards.py) does the first steps for
one board after another, on Linux:

```
cp config/site-example.txt config/mysite.txt     # then fill in the Wi-Fi name and syslog server
uv run scripts/prepare_boards.py config/mysite.txt
```

Plug in one SuperMini, with no wires on it. For each board the script:

1. lets the board run until it has been on USB for 11 seconds (see below, on
   restarts), then reads three short pieces of the flash to see what is on it. A board as sold, or
   one whose whole flash is empty, is erased and gets the full image. A board with
   an older release of this firmware gets the two images that keep its settings. A
   board that is up to date is not written. **Anything else stops the script**, with
   nothing written;
2. checks the image files against their SHA-256 before writing, and has the chip hash
   what was written;
3. restarts the board through USB, and waits until Tasmota has started before it
   sends anything;
4. joins the Wi-Fi, if the board has another name set for it or none: the password
   first and then the name, each followed by a restart. `--rejoin` sends the
   password also when the name is already right, for a changed password;
5. sets `LogHost`, `LogPort` and `SysLog 2`, if they differ. `SysLog` is 2 on every
   board the script finishes, whatever it was;
6. prints one row with the board's name, MAC and address, and adds it to
   `config/mysite.boards.tsv`, which git ignores.

Then it waits for the next board. A board in that list is not done again, unless you
name it with `--mac`. With two boards plugged in that aren't in the list, it stops
and doesn't choose. `--dry-run` says what it would do and writes nothing; the board
still restarts once.

The list is written beside the site file. Keep the site file in `config/`, or
outside this repository: the script stops if git would not ignore the list.

* **The Wi-Fi password** comes from the connection that NetworkManager has saved for
  that network, and is asked for if there is none. It is never shown, written to a
  file or passed as an argument. Tasmota logs each command it is given, so the
  script first turns off `SysLog`, `WebLog` and `MqttLog`, shows nothing the board
  prints while the password is sent, and turns them on again as they were after the
  restart that empties the log. (Step 5 then sets `SysLog 2`.) The restart matters:
  Tasmota keeps its log in memory also while the levels are 0, and sends all of it
  to the syslog server the moment `SysLog` is turned on. Seen on one board.
  * Each of `SysLog`, `WebLog`, `MqttLog` and `FileLog` has to answer first, with its
    level or with Tasmota's "unknown command". A board that gives no answer for one
    of them doesn't get the password.
  * **`FileLog` must be off already.** If it is on the script stops before it sends
    anything: it could turn it off, but setting it back to 11 to 14 deletes the
    board's log files. Send `FileLog 0` yourself, run the script, and set it again.
  * The password and the name each go in a command of their own, never through
    `Backlog`, which doesn't split its line at a `;` while a `{` before it has no
    `}`. Both must be plain ASCII without `;`. `{` and `}` are fine.
  * If something fails while the logs are off, also Ctrl-C, the script restarts the
    board through USB if the password was already sent, and turns the logs on again
    as they were. If it can't, it stops with status 2 and the command to send.
* **After a restart the script only listens** until Tasmota prints its `Info1` line.
  A byte sent sooner can leave the USB console deaf, see
  [firmware/README.md](../firmware/README.md#usb-stays-on). If the board doesn't
  answer, the script resets it through USB once. `Info1` comes when the network is
  up. A board with no Wi-Fi yet never prints it, so the script also goes on 5 seconds
  after `Project uart - ... Version ...`, the last line Tasmota logs before it starts
  to read the console. That is from Tasmota's source, and not tried on a board.
* **Restarts are kept 11 seconds apart**, the first one 11 seconds after the board
  appeared on USB. Tasmota takes restarts within 10 seconds of each other for a
  loop: after the second it logs `FRC: Some settings have been reset (2)`, and from
  the third on it does turn settings off.
* **`ConAllow` is left alone.** A new board lets nobody in. Set `ConAllow`,
  `WebPassword`, `Hostname` and `ConName` per board, as above.
* The images come from this repository's `firmware-<release>` branch, and are
  checked against the SHA-256 in the script.
* **Tested** on one SuperMini that was already set up, on 2026-12-26:
  * with release 0.1.1 on it and the script still writing 0.1.1: recognised, not
    written, no setting changed (`--dry-run`, and without);
  * the update from 0.1.1 to 0.1.2: the two images written, the chip's MD5 of each
    right, the fingerprints read back, and every setting the same before and after;
  * `--rejoin` to the network it was already on, once on 0.1.1 and once on 0.1.2:
    every log asked, logs off, password sent on its own, restart, logs on again,
    same address. The syslog server got no line with the password.
* **Not tested yet:** a board as sold or an empty one (erase, full image, first
  join), so also the name sent after the password, the syslog settings being
  written, and the wait for a board with no Wi-Fi; the update from 0.1.0; a board
  that doesn't get onto the Wi-Fi; `FileLog` or `MqttLog` being on, a name or
  password with a brace, and any failure while the logs are off (those only in the
  unit tests, against a made-up board); and a second site.

## 2. conserver

```
console examplepi {
    master localhost;
    type host;
    host 192.0.2.50;
    port 4001;
    protocol telnet;
    options reinitoncc, autoreinit;
    logfile /var/log/conserver/&.log;
    timestamp 1lab;
}
```

* **`protocol telnet`** matches the adapter's default. With `raw` on both sides
  the console works too, but conserver still sends a break as two telnet bytes,
  which reach the Pi as rubbish.
* **`autoreinit`** has conserver reconnect after the adapter restarts.
* **A connection that dies silently**, because the Wi-Fi dropped or the Pi that powers
  the adapter went off, is only noticed after two hours, unless the server
  has the [keepalive setting](many-adapters.md#why-the-keepalive-setting).
* What the Pi printed while conserver was away arrives when it reconnects, once.
  Another client that connects first takes that backlog instead. `ConReplay 2`
  sends every new connection the whole buffer.

Attach with `console examplepi`, detach with `Ctrl-E c .`.

Up to four clients can be connected. A fifth is refused, unless it comes from an
address that already has a connection: then it replaces that one, so a conserver
that restarted always gets back in.

## 3. rsyslog

The adapter sends RFC 5424 over UDP as `local0.info`, with `console` as the
program name:

```
<134>1 2026-01-31T09:30:00.250+00:00 examplepi console - - - [    0.000000] Booting Linux on physical CPU 0x0
```

To receive it into a file of its own per Pi:

```
module(load="imudp")
input(type="imudp" port="514")

template(name="console-file" type="string" string="/var/log/console/%HOSTNAME%.log")

if $programname == "console" then {
    action(type="omfile" dynaFile="console-file")
    stop
}
```

* The time on a line is when the Pi printed it, even for lines that waited for
  the Wi-Fi. That needs the adapter's clock, from NTP. If the clock isn't set
  within 30 seconds the lines go out without a time.
* Colours and cursor movement are taken out. The TCP side gets the bytes as
  they came.
* A prompt with no line end is sent after two seconds of silence.
* UDP can lose messages. conserver's log is the one to trust when it matters.
* If more than the buffer comes in while the network is away, the oldest is
  dropped, and a line says how many bytes are missing.
