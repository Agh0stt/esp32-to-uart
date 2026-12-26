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

[many-adapters.md](many-adapters.md) is the guide for a whole site. For its first
step, writing the firmware and joining the Wi-Fi, there is a script that takes one
board after another:
[scripts/prepare_boards.py](many-adapters.md#step-1-with-a-script).

## 2. conserver

```
config * {
    reinitcheck 1;
}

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
* **`reinitcheck 1`** has conserver try again every minute while the adapter is away.
  `autoreinit` alone tries once and then [gives up](many-adapters.md#why-reinitcheck).
* **`reinitoncc`** also has it try when you attach.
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
