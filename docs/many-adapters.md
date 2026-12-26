# From a blank board to a working console, many times over

For a site with several Raspberry Pis: one machine runs conserver and rsyslog, and
[gdoc2netcfg](https://github.com/mithro/gdoc2netcfg) keeps the settings. To set up one
adapter by hand, see [setup.md](setup.md).

The addresses are examples: `192.0.2.10` is the console server as the adapters see it,
`192.0.2.50` is an adapter.

## Once per site

1. **Sheet and secrets:** gdoc2netcfg needs its *Console Of* column, `console_host`
   and `web_secret`. Its own documentation has them.
2. **conserver:** add the one `#include` line that reaches the generated file, and have
   conserver keep trying a console that is down:

   ```
   config * {
       reinitcheck 1;
   }
   ```

   This can be a block of its own beside another `config *`, and
   `sudo systemctl reload conserver-server` is enough.
   [Why this is needed](#why-reinitcheck).
3. **Dead connections:** have the console server notice them within 90 seconds.

   ```
   # /etc/sysctl.d/90-console-keepalive.conf
   net.ipv4.tcp_keepalive_time = 60
   net.ipv4.tcp_keepalive_intvl = 10
   net.ipv4.tcp_keepalive_probes = 3
   ```

   Load it with `sudo sysctl --system`, then restart conserver.
   [Why this is needed](#why-the-keepalive-setting).
4. **Firewall:** let only the console server reach TCP 4001 on the adapters. The
   adapters send syslog to UDP 514 on it.

## Per adapter

1. **Write the firmware**, with nothing but USB connected, and join the Wi-Fi:
   [firmware/README.md](../firmware/README.md#write-it-to-a-supermini).
   Until step 3 the board lets nobody in, and has no web password.
2. **Add a row to the sheet:** the adapter's name, its MAC address, an IP address, the
   site, and in *Console Of* the name of the Pi it is wired to.
3. **Deploy and configure**, on that site's gdoc2netcfg machine:

   ```
   uv run gdoc2netcfg fetch
   uv run gdoc2netcfg generate
   sudo make deploy
   uv run gdoc2netcfg tasmota scan --force
   uv run gdoc2netcfg tasmota configure --dry-run examplepi-console
   uv run gdoc2netcfg tasmota configure examplepi-console
   ```

4. **Wire it to the Pi**, with USB unplugged and the Pi off: [wiring.md](wiring.md).
   Then [turn on the Pi's serial console](raspberry-pi.md).
5. **Check it:** start the Pi, and attach with `console examplepi`. The boot log is
   there from the start, even if conserver connected later.

## What gdoc2netcfg sets

| Setting | Value |
|---|---|
| `Hostname`, `DeviceName`, `Topic`, MQTT | as for any other Tasmota device |
| `SysLog`, `LogHost`, `LogPort` | the site's syslog server |
| `ConName` | the Pi's name, on the console's syslog lines |
| `ConAllow` | the console server's address. This opens the port |
| `ConPort`, `ConProtocol`, `ConSyslog` | 4001, 1 (telnet), 1 |
| `WebPassword` | one per adapter |

`ConConfig` answers with all the console settings at once, so they can be compared.
The rest keeps its default, such as 115200 baud. Change it on the adapter if a Pi
needs something else.

**For any other tool that configures Tasmota over HTTP:**

* From 0.1.2, `/cm` needs no `Referer`. Before that, send one that names the adapter, or
  set `SetOption128 1`.
* With a web password set, every request needs it, `Status` too.
* **Up to 0.1.2, passwords end up in the log**, and in syslog. `WebPassword2` and
  `MqttPassword2` answer with asterisks, but the command itself is still kept at
  `SysLog 3` and up, or when it is typed over USB. The log is also kept while `SysLog` is 0
  and sent when it is turned on. So set passwords with `SysLog 0`, restart, and only
  then turn `SysLog` on. From 0.1.3 the firmware
  [leaves passwords out](../firmware/README.md#passwords-stay-out-of-the-log).

## Moving an adapter to another site

Change the site and the address in its row, join it to the other Wi-Fi over USB
(`Backlog SSID1 name; Password1 password`), and run step 3 there.

## Updates

`Status 2`, and so gdoc2netcfg's scan, shows which release a board runs, from 0.1.3:
`16.1.0(uart-0.1.3)`.

*Firmware Upgrade* on the adapter's web page takes `tasmota32c3-uart.bin` and keeps the
settings. The Pi's output from those seconds is lost, unless flow control is wired.

## Why reinitcheck

**Without it, conserver gives up on an adapter that is away for longer than a moment.**
Its manual says that `autoreinit`, which is on by default, retries a console every
minute. In 8.2.7 and 8.3.0 that isn't so for a console over the network:

1. The connection dies, and conserver tries again at once.
2. If that attempt fails, such as with `No route to host`, conserver logs `forcing down`
   and also forgets that it was to retry. The console stays down until it is
   brought up by hand, or by attaching where `reinitoncc` is set, or by a reload.

`reinitcheck 1` is a check of its own: once a minute, conserver tries every console that is
down. It is a setting for the whole daemon, there is none per console.

Tried with conserver 8.3.0, the first and third row also with 8.2.7, and an adapter that was gone for 80 to 100 seconds:

| | when the adapter was back |
|---|---|
| no options | still down after 90 seconds |
| `options reinitoncc, autoreinit` | the same |
| `reinitcheck 1` | connected after 15 to 45 seconds, with the adapter's boot log |
| `reinitcheck 1`, added with a reload | the same, after 22 seconds |

What else it does:

* **An adapter that stays away** holds conserver up for a tenth of a second and adds about 350 bytes of logs
  per attempt: half a megabyte a day, between the daemon's log and the console's own. The
  other consoles missed nothing meanwhile.
* **Every console is included**, not only the adapters. One that was taken down by hand,
  with `Ctrl-E c d`, comes back within the minute. To keep a console down, take it out of the
  configuration.
* **A console that runs a program**, such as `ipmitool`, is started again every minute if
  it is down. If the program ends at once, that is up to five starts in a row
  each time.

## Why the keepalive setting

An adapter that a Pi powers goes off without a word when the Pi does, and one that loses
the Wi-Fi drops its connections. conserver 8.2.7 can't tell: it has only been
reading, so to it the connection is just quiet. With Linux's own setting that takes
two hours.

Measured with that conserver and this firmware in an emulator, on a network where the
connection really breaks:

| | conserver has the console again |
|---|---|
| Wi-Fi gone for 8 seconds, Linux's own setting | not within the 47 seconds watched |
| the same, with the setting above | after 50 seconds |
| adapter's power cut for 3 seconds, with the setting above | after 56 seconds |

Nothing was missing or repeated in its log afterwards, because the adapter keeps
what has not been confirmed. Syslog has no connection to lose and carries on by itself.

The setting applies to every program on that machine that asks for keepalives. The cost
is one small packet a minute per quiet connection.
