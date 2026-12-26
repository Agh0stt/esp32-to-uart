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

   This can be a block of its own beside another `config *`. conserver reads it on
   a hangup signal, no restart needed:
   `sudo systemctl kill -s HUP --kill-who=main conserver-server`.
   (`systemctl reload` is refused with Ubuntu's own service file, which has no `ExecReload`.)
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

1. **Write the firmware**, with nothing but USB connected, and join the Wi-Fi: by hand,
   as in [firmware/README.md](../firmware/README.md#write-it-to-a-supermini), or with
   [the script below](#step-1-with-a-script), which takes one board after another.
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

## Step 1 with a script

[scripts/prepare_boards.py](../scripts/prepare_boards.py) does step 1 for one board
after another, on Linux:

```
cp config/site-example.txt config/mysite.txt     # then fill in the Wi-Fi name and syslog server
uv run scripts/prepare_boards.py config/mysite.txt
```

Plug in one SuperMini, with no wires on it. For each board the script:

1. lets the board run until it has been on USB for 11 seconds (see below, on
   restarts), then reads three short pieces of the flash to see what is on it. A board
   as sold, or one whose whole flash is empty, is erased and gets the full image. A
   board with an older release of this firmware gets the two images that keep its
   settings. **Anything else stops the script**, with nothing written;
2. on a board that those three pieces say is up to date, has the chip hash (MD5) the
   whole of both images. One that differs, as after a write that was cut short, is
   written again. If both are right, nothing is written;
3. checks the image files against their SHA-256 before writing, and has the chip hash
   what was written;
4. restarts the board through USB, and waits until Tasmota has started before it
   sends anything. The board then has to answer `Status 2` as the release that is on
   its flash, `16.1.0(uart-0.1.3)` after a write, or the script stops;
5. joins the Wi-Fi, if the board has another name set for it or none: the password
   first and then the name, each followed by a restart. `--rejoin` sends the
   password also when the name is already right, for a changed password;
6. sets `LogHost`, `LogPort` and `SysLog 2`, if they differ. `SysLog` is 2 on every
   board the script finishes, whatever it was. gdoc2netcfg sets the same three again
   in step 3 of [Per adapter](#per-adapter);
7. prints one row with the board's name, MAC and address, and adds it to
   `config/mysite.boards.tsv`, which git ignores. The MAC is what the sheet's row
   needs.

Then it waits for the next board. A board in that list is not done again, unless you
name it with `--mac`. With two boards plugged in that aren't in the list, it stops
and doesn't choose. `--dry-run` says what it would do and writes nothing; the board
still restarts once.

Ctrl-C while it waits for a board ends it. Ctrl-C in the middle of a board ends it with
status 2, and that board has to be done again. If that was during a write, the board
may not start until it has been.

Run again, the script may refuse that board: a write that stopped before an image's
first bytes were in place leaves a flash it doesn't recognise, and it writes nothing
to one. Then write it by hand with esptool, with the images of the same release:

* a board that was being updated and has settings to keep: the two images that leave
  the settings where they are, the recovery image and the firmware.

  ```
  uvx esptool --chip esp32c3 --port /dev/ttyACM0 write-flash 0x10000 tasmota32c3-safeboot.bin 0xe0000 tasmota32c3-uart.bin
  ```

* a new or empty board: the full image, `tasmota32c3-uart.factory.bin` at 0, as in
  [firmware/README.md](../firmware/README.md#write-it-to-a-supermini). It **may
  clear the settings**.

An interrupted write has only been tried in the unit tests, against a made-up chip,
and the by-hand repair after one has not been tried on a board.

The list is written beside the site file. Keep the site file in `config/`, or
outside this repository: the script stops if git would not ignore the list.

* **The site file** has the Wi-Fi name and the syslog server, and never the password.
  * The name: 1 to 32 printable ASCII characters, with no `;`, `"` or `\`, no space
    at either end, and not just `0`, `1` or `?`, which Tasmota takes as shortcuts.
    Nor with the word `password` or `wifitest` in it, at the end or before a space, `=`, `'` or
    `/`: the firmware hides what follows, so the script couldn't check the name.
  * The syslog server: a name or an address of 2 to 64 letters, digits, `.`, `:` and
    `-`, and a port from 2 to 65535. Tasmota takes a host or a port of `1` as "the
    default".
* **The Wi-Fi password** comes from the connection that NetworkManager has saved for
  that network, and is asked for if there is none. It must be 8 to 64 printable ASCII
  characters, with no `;` and no space at either end. It is never shown, written to a
  file or passed as an argument. Tasmota logs each command it is given, so the
  script first turns off `SysLog`, `WebLog` and `MqttLog`, shows nothing the board
  prints while the password is sent, and turns them on again as they were after the
  restart that empties the log. (Step 6 then sets `SysLog 2`.) The restart matters:
  Tasmota keeps its log in memory also while the levels are 0, and sends all of it
  to the syslog server the moment `SysLog` is turned on. Seen on one board.
  * Each of `SysLog`, `WebLog`, `MqttLog` and `FileLog` has to answer first, with its
    level or with Tasmota's "unknown command". A board that gives no answer for one
    of them doesn't get the password. They are asked once more right before the
    password goes, after any wait.
  * **`FileLog` must be off already.** If it is on the script stops before it sends
    anything: it could turn it off, but setting it back to 11 to 14 deletes the
    board's log files. Send `FileLog 0` yourself, run the script, and set it again.
  * The password and the name each go in a command of their own, never through
    `Backlog`, which doesn't split its line at a `;` while a `{` before it has no
    `}`. So `{` and `}` are fine in both.
  * If something fails once the password may have been sent, also Ctrl-C, the script
    restarts the board through USB, which empties the log in its memory, whether a
    log was on or not. Then it turns the logs on again as they were. If it can't do
    either, it stops with status 2 and says what to do by hand.
* **Answers are read from the board's log over USB.** An answer left over from an
  earlier question is dropped before the next one is asked. While MQTT is connected
  Tasmota logs an answer as `MQT: stat/<topic>/RESULT = ...`; the script reads that
  form too. That is from Tasmota's source: no board with MQTT has been tried.
* **After a restart the script only listens** until Tasmota prints its `Info1` line.
  On releases up to 0.1.1 a byte sent sooner leaves the USB console deaf, see
  [firmware/README.md](../firmware/README.md#usb-stays-on). If the board doesn't
  answer, the script resets it through USB once. `Info1` comes when the network is
  up. A board with no Wi-Fi yet never prints it, so the script also goes on 5 seconds
  after `Project uart - ... Version ...`, the last line Tasmota logs before it starts
  to read the console. That is from Tasmota's source, and not tried on a board.
* **Restarts are kept 11 seconds apart**, the first one 11 seconds after the board
  appeared on USB. Tasmota takes restarts within 10 seconds of each other for a
  loop: after the second it logs `FRC: Some settings have been reset (2)`, and from
  the third on it does turn settings off.
* **`ConAllow` is left alone.** A new board lets nobody in. Step 3 of
  [Per adapter](#per-adapter) sets `ConAllow`, `WebPassword`, `Hostname` and
  `ConName`; to set them by hand, see [setup.md](setup.md#1-the-adapter).
* The images come from this repository's `firmware-<release>` branch, and are
  checked against the SHA-256 in the script. **It writes release 0.1.3**, and knows
  0.1.0 to 0.1.3. A board with a later release on it is one it doesn't recognise: it
  stops, with nothing written.
* **Which release answers.** Up to 0.1.2 the firmware answers `Status 2` with
  `16.1.0(uart)`, from 0.1.3 with its release, `16.1.0(uart-0.1.3)`. The script takes
  the first from a board whose flash holds 0.1.0 to 0.1.2, which only a `--dry-run`
  leaves that way, and after a write only `(uart-0.1.3)`.
* **Tested** on one SuperMini that was already set up, on 2026-12-26. The first four
  were with the script as it was for the release it wrote then:
  * with release 0.1.1 on it and the script still writing 0.1.1: recognised, not
    written, no setting changed (`--dry-run`, and without);
  * the update from 0.1.1 to 0.1.2: the two images written, the chip's MD5 of each
    right, the fingerprints read back, and every setting the same before and after;
  * `--rejoin` to the network it was already on, once on 0.1.1 and once on 0.1.2:
    every log asked, logs off, password sent on its own, restart, logs on again,
    same address. The syslog server got no line with the password. That was before
    the last look at the logs was moved to after the wait;
  * with release 0.1.2 on it: recognised, the chip's MD5 of both images right,
    nothing written, no setting changed;
  * the update from 0.1.2 to 0.1.3, with the script as it is now: 0.1.2 recognised,
    the two images written, the chip's MD5 of each right, the fingerprints read
    back, `16.1.0(uart-0.1.3)` answered over USB, and every setting the same before
    and after. The board was back on the Wi-Fi at the same address, and its console
    port took a connection from the console server's address.
* **Not tested yet:** a board as sold or an empty one (erase, full image, first
  join), so also the name sent after the password, the syslog settings being
  written, and the wait for a board with no Wi-Fi; the update from 0.1.0 or 0.1.1
  straight to 0.1.3; a board with 0.1.3 already on it (recognised, hashed, not
  written); `--dry-run` and `--rejoin` since the script writes 0.1.3; a board
  that doesn't get onto the Wi-Fi; a second site. Only in the unit tests, against a
  made-up board: an image that was cut short being written again, Ctrl-C during a
  write, `FileLog` or `MqttLog` being on, answers in the MQTT form, a name or
  password with a brace, the last look at the logs coming after the wait, the
  restart through USB when no log was on, and any other failure while the logs are
  off, and a board that answers as another release than its flash holds.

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

* From 0.1.2, `/cm` needs no `Referer` on a board that got the full image. Before
  that, send one that names the adapter, or set `SetOption128 1`. A board that was
  updated from an older release keeps its settings, this one too: seen on one
  SuperMini, which on 0.1.3 still had `SetOption128` off and gave an empty answer
  without a `Referer`.
* With a web password set, every request needs it, `Status` too.
* **Up to 0.1.2, passwords end up in the log**, and in syslog. `WebPassword2` and
  `MqttPassword2` answer with asterisks, but the command itself is still kept at
  `SysLog 3` and up, or when it is typed over USB. The log is also kept while `SysLog` is 0
  and sent when it is turned on. So set passwords with `SysLog 0`, restart, and only
  then turn `SysLog` on. From 0.1.3 the firmware
  [leaves passwords out](../firmware/README.md#passwords-stay-out-of-the-log). Tested
  on one SuperMini with 0.1.3, on 2026-12-26, with `WebPassword` typed over USB while
  `SysLog` was 0: the USB log and the web page's console showed `WebPassword ****`
  and the answer `****`, and nothing reached the syslog server when `SysLog` was
  turned on after a restart. The other password commands, and one sent over HTTP
  or MQTT, were not tried on a board.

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
minute. In 8.2.7 and 8.3.0 that isn't so when a connection attempt starts and then fails,
which is what happens when an adapter is away:

1. The connection dies, and conserver tries again at once.
2. If that attempt fails, such as with `No route to host`, conserver logs `forcing down`
   and also forgets that it was to retry. The console stays down until it is
   brought up by hand, or by attaching where `reinitoncc` is set, or by a reload.

`reinitcheck 1` is a check of its own: once a minute, conserver tries every console that is
down, except those with the `ondemand` option. It is one setting for the whole daemon, not
per console.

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
* **Every console without `ondemand` is included**, not only the adapters. One that was taken down by hand,
  with `Ctrl-E c d`, comes back within the minute. To keep a console down, take it out of the
  configuration.
* **A console that runs a program**, such as `ipmitool`, hardly changes: `autoreinit`
  already starts it again at once, and if it keeps ending at once, up to five times in a row
  each minute. One with `!autoreinit` is now started again too.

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
