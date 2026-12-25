# Setting up the adapter, conserver and rsyslog

The addresses here are examples from the ranges reserved for documentation.
`192.0.2.10` stands for the machine running conserver and rsyslog, `192.0.2.50`
for the adapter.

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

1. reads three short pieces of the flash to see what is on it. A board as sold, or
   an empty one, is erased and gets the full image. A board with an older release of
   this firmware gets the two images that keep its settings. A board that is up to
   date is not written. **Anything else stops the script**, with nothing written;
2. checks what it wrote against the image's SHA-256;
3. joins the Wi-Fi and sets `LogHost`, `LogPort` and `SysLog 2`, if they differ;
4. prints one row with the board's name, MAC and address, and adds it to
   `config/mysite.boards.tsv`, which git ignores.

Then it waits for the next board. A board in that list is not done again, unless you
name it with `--mac`. With two boards plugged in that aren't in the list, it stops
and doesn't choose. `--dry-run` says what it would do and writes nothing; the board
still restarts once.

* **The Wi-Fi password** comes from the connection that NetworkManager has saved for
  that network, and is asked for if there is none. It is never shown, written to a
  file or passed as an argument. Tasmota logs each command it is given, so the
  script turns syslog off before it sends the password, and on again after.
* **`ConAllow` is left alone.** A new board lets nobody in. Set `ConAllow`,
  `WebPassword`, `Hostname` and `ConName` per board, as above.
* The images come from this repository's `firmware-<release>` branch, and are
  checked against the SHA-256 in the script.
* **Tested** on one SuperMini that was already set up: recognised, not written, no
  setting changed. **Not tested yet:** a board as sold, an older release, and the
  first join.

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
