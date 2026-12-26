"""The parts of prepare_boards.py that need no board.

SPDX-License-Identifier: Apache-2.0

    uv run --no-project --with pytest pytest scripts/tests
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import prepare_boards as pb  # noqa: E402

MAC_A, MAC_B = "02:00:00:00:00:0A", "02:00:00:00:00:0B"


def site_file(tmp_path, text):
    path = tmp_path / "site.txt"
    path.write_text(text)
    return path


def test_site_file_defaults(tmp_path):
    site = pb.read_site(site_file(tmp_path, "# a comment\nssid = example-net\nloghost = 192.0.2.10\n"))
    assert site == {"ssid": "example-net", "loghost": "192.0.2.10", "logport": "514", "nm-connection": "example-net"}


@pytest.mark.parametrize("text", [
    "ssid = example-net\n",                                   # no loghost
    "ssid = a;b\nloghost = 192.0.2.10\n",                     # would split the Backlog line
    "ssid = example-net\nloghost = 192.0.2.10; Reset 1\n",    # a command smuggled in
    "ssid = example-net\nloghost = 192.0.2.10\nlogport = 0\n",
    "ssid = example-net\nloghost = 192.0.2.10\npassword = x\n",  # passwords don't go in files
    'ssid = say "hi"\nloghost = 192.0.2.10\n',               # would break the board's JSON answer
    "ssid = " + "x" * 33 + "\nloghost = 192.0.2.10\n",
])
def test_site_file_refuses(tmp_path, text):
    with pytest.raises(pb.Stop):
        pb.read_site(site_file(tmp_path, text))


def test_sendable():
    assert pb.sendable("correct horse battery")
    for bad in ("", " lead", "trail ", "semi;colon", "new\nline", "caf\u00e9-net"):
        assert not pb.sendable(bad)


def test_quiet_console_shows_nothing_the_board_prints(tmp_path):
    import os
    fifo = tmp_path / "port"
    os.mkfifo(fifo)
    seen = []
    con = pb.Console(str(fifo), seen.append, "correct horse battery")
    con._open = lambda: True
    con.fd = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
    write_end = os.open(fifo, os.O_WRONLY)
    con.quiet = True
    # one character of the password was lost on the way: an exact match would miss it
    os.write(write_end, b"CMD: Backlog0 SSID1 example-net; Password3 correct hrse battery\r\n"
                        b'RSL: INFO1 = {"Info1":{"Module":"x"}}\r\n'
                        b"ESP-ROM:esp32c3-api1-20210207\r\n")
    got = list(con.lines(0.5))
    os.close(write_end)
    con.close()
    assert got == seen == [pb.WITHHELD, pb.WITHHELD, pb.RESTARTED]


def test_choose_takes_the_only_new_board():
    boards = {MAC_A: "/dev/a", MAC_B: "/dev/b"}
    assert pb.choose(boards, {MAC_A}, None) == MAC_B
    assert pb.choose(boards, {MAC_A, MAC_B}, None) is None
    assert pb.choose({}, set(), None) is None


def test_choose_never_guesses_between_two_new_boards():
    with pytest.raises(pb.Stop):
        pb.choose({MAC_A: "/dev/a", MAC_B: "/dev/b"}, set(), None)


def test_choose_by_mac():
    boards = {MAC_A: "/dev/a", MAC_B: "/dev/b"}
    assert pb.choose(boards, {MAC_A}, MAC_A) == MAC_A
    with pytest.raises(pb.Stop):
        pb.choose({MAC_A: "/dev/a"}, set(), MAC_B)


def test_done_list_reads_macs_in_either_form(tmp_path):
    listing = tmp_path / "site.boards.tsv"
    assert pb.done_macs(listing) == set()
    listing.write_text("2026-01-31T09:30:00+00:00\tname\t02:00:00:00:00:0a\t192.0.2.50\n")
    assert pb.done_macs(listing) == {MAC_A}


def test_classify_empty_and_unknown():
    blank = (b"\xff" * pb.TABLE_LEN, b"\xff" * pb.HEAD_LEN, b"\xff" * pb.HEAD_LEN)
    assert pb.classify(*blank) == "empty"
    assert pb.classify(b"\x00" * pb.TABLE_LEN, blank[1], blank[2]) == "unknown"
    assert pb.classify(b"other" * 10, b"firmware", b"here") == "unknown"


def test_classify_by_fingerprint(monkeypatch):
    table, old_boot, old_app, new_boot, new_app, sketch = b"table", b"boot0", b"app0", b"boot1", b"app1", b"sketch"
    monkeypatch.setattr(pb, "OUR_TABLE", pb.sha256(table))
    monkeypatch.setattr(pb, "OURS", {"0.1.0": (pb.sha256(old_boot), pb.sha256(old_app)),
                                     "0.1.1": (pb.sha256(new_boot), pb.sha256(new_app))})
    monkeypatch.setattr(pb, "AS_SOLD", {(pb.sha256(b"their table"), pb.sha256(sketch))})
    assert pb.classify(table, old_boot, old_app) == "0.1.0"
    assert pb.classify(table, new_boot, new_app) == "0.1.1"
    # the firmware was updated over Wi-Fi, which leaves the older recovery image
    assert pb.classify(table, old_boot, new_app) == "0.1.1"
    assert pb.classify(b"their table", sketch, b"anything") == "as-sold"
    assert pb.classify(table, b"someone else's", new_app) == "unknown"
    assert pb.classify(b"another table", new_boot, new_app) == "unknown"

    assert pb.plan("empty", b"") == [pb.FACTORY]
    assert pb.plan("as-sold", sketch) == [pb.FACTORY]
    assert pb.plan("0.1.0", old_boot) == [pb.SAFEBOOT, pb.APP]
    assert pb.plan("0.1.1", old_boot) == [pb.SAFEBOOT, pb.APP]
    assert pb.plan("0.1.1", new_boot) == []
    with pytest.raises(pb.Stop):
        pb.plan("unknown", b"")


def test_release_written_is_one_it_recognises():
    assert pb.RELEASE in pb.OURS
    assert {pb.IMAGES[pb.FACTORY][0], pb.IMAGES[pb.SAFEBOOT][0], pb.IMAGES[pb.APP][0]} == {0, 0x10000, 0xE0000}


def test_reply():
    line = '09:22:02.383 23:52:01.254 RSL: RESULT = {"Timezone":"+00:00"}'
    assert pb.reply(line, "timezone") == "+00:00"
    assert pb.reply(line, "LogHost") is None
    assert pb.reply("09:22:02.381 CMD: Timezone 0", "Timezone") is None
    assert pb.reply('RSL: STATUS5 = {"StatusNET":{"Hostname":"x"', "StatusNET") is None  # cut short


def test_console_leaves_out_lines_with_the_password(tmp_path):
    import os
    secret = "correct horse battery"
    fifo = tmp_path / "port"
    os.mkfifo(fifo)
    seen = []
    con = pb.Console(str(fifo), seen.append, secret)
    con._open = lambda: True  # a pipe is not a terminal
    read_end = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
    write_end = os.open(fifo, os.O_WRONLY)
    con.fd = read_end
    os.write(write_end, f"CMD: Backlog0 SSID1 example-net; Password3 {secret}; SysLog 2\r\n"
                        'RSL: RESULT = {"Password1":"****"}\r\n'.encode())
    got = list(con.lines(0.5))
    os.close(write_end)
    con.close()
    assert got == seen == [pb.WITHHELD, 'RSL: RESULT = {"Password1":"****"}']
    assert secret not in "".join(got)


SECRET = "correct horse battery"


class FakeBoard(pb.Console):
    """A Console with a board behind it that answers as Tasmota does, and no port."""

    settings = {}      # shared by every console in a test, as the board outlives them
    sent = []          # every command, in order
    restarts = True    # whether the board restarts when it is given Wi-Fi settings
    deaf = False       # prints, but takes no command, until it is restarted through USB

    def __init__(self, port, log, secret=None):
        super().__init__(port, log, secret)
        self.queue = []

    def _open(self):
        return True

    def close(self):
        pass

    def lines(self, seconds):
        while self.queue:
            line = self.shown(self.queue.pop(0))
            self.log(line)
            yield line

    def send(self, command):
        cls = type(self)
        cls.sent.append(command)
        if cls.deaf:
            return
        self.queue.append(f"CMD: {command}")
        if command.startswith("Backlog0 SSID1 "):
            cls.settings["SSId1"] = command.split()[2].rstrip(";")
            if cls.restarts:
                self.queue += ["ESP-ROM:esp32c3-api1-20210207", 'RSL: INFO1 = {"Info1":{}}']
            return
        for part in command.removeprefix("Backlog0 ").split(";"):
            name, _, value = part.strip().partition(" ")
            if name == "Status":
                key = {"2": "StatusFWR", "5": "StatusNET"}[value]
                self.queue.append("RSL: STATUS = " + pb.json.dumps({key: cls.settings[key]}))
            elif name in cls.settings:
                if value:
                    cls.settings[name] = value
                self.queue.append("RSL: RESULT = " + pb.json.dumps({name: cls.settings[name]}))


@pytest.fixture
def board(monkeypatch):
    FakeBoard.settings = {
        "StatusFWR": {"Version": "16.1.0(uart)"},
        "StatusNET": {"Hostname": "uart-00000A-0010", "IPAddress": "192.0.2.50", "Mac": MAC_A},
        "SSId1": "old-net", "LogHost": "", "LogPort": "514", "ConAllow": "none",
        "SysLog": "0", "WebLog": "2", "MqttLog": "3",   # and no FileLog, as on a build without it
    }
    FakeBoard.sent, FakeBoard.restarts, FakeBoard.deaf = [], True, False
    usb_restarts = []

    def usb_restart(port):
        usb_restarts.append(len(FakeBoard.sent))
        FakeBoard.deaf = False

    monkeypatch.setattr(pb, "Console", FakeBoard)
    monkeypatch.setattr(pb, "wifi_password", lambda connection: SECRET)
    monkeypatch.setattr(pb, "usb_restart", usb_restart)
    monkeypatch.setattr(pb, "wait_for", lambda port, seconds: None)
    return usb_restarts


SITE = {"ssid": "example-net", "loghost": "192.0.2.10", "logport": "514", "nm-connection": "example-net"}


def test_configure_turns_logs_off_for_the_password_and_on_after_the_restart(board, capsys):
    shown = []
    have = pb.configure("/dev/a", SITE, False, False, shown.append)
    assert (have["ssid"], have["loghost"], have["syslog"]) == ("example-net", "192.0.2.10", "2")
    sent = FakeBoard.sent
    password_at = next(i for i, command in enumerate(sent) if SECRET in command)
    assert sent[password_at] == f"Backlog0 SSID1 example-net; Password3 {SECRET}"
    assert {"WebLog 0", "MqttLog 0"} <= set(sent[:password_at])
    assert not any(command.startswith(("WebLog ", "MqttLog ", "SysLog ")) and command[-1] != "0"
                   for command in sent[:password_at])
    assert sent[password_at + 1] == "Status 2"  # nothing but a question until it answers again
    assert "Backlog0 WebLog 2; MqttLog 3; LogHost 192.0.2.10; LogPort 514; SysLog 2" in sent[password_at:]
    assert (FakeBoard.settings["WebLog"], FakeBoard.settings["MqttLog"]) == ("2", "3")
    assert board == []
    assert SECRET not in "".join(shown) + "".join(capsys.readouterr())


def test_configure_puts_the_logs_back_when_the_board_does_not_restart(board, capsys):
    FakeBoard.restarts = False
    shown = []
    with pytest.raises(pb.Stop, match="didn't restart.*turned on again, as they were"):
        pb.configure("/dev/a", SITE, False, False, shown.append)
    password_at = next(i for i, command in enumerate(FakeBoard.sent) if SECRET in command)
    # restarted through USB, which empties the log, before any log is turned on again
    assert board == [password_at + 1]
    assert (FakeBoard.settings["WebLog"], FakeBoard.settings["MqttLog"], FakeBoard.settings["SysLog"]) == ("2", "3", "0")
    assert SECRET not in "".join(shown) + "".join(capsys.readouterr())


def test_configure_says_what_to_send_when_it_cannot_put_the_logs_back(board, monkeypatch):
    FakeBoard.restarts = False

    def broken(port):
        raise OSError("no such port")

    monkeypatch.setattr(pb, "usb_restart", broken)
    with pytest.raises(pb.Stop, match="still turned off.*Backlog0 WebLog 2; MqttLog 3") as stopped:
        pb.configure("/dev/a", SITE, False, False, lambda line: None)
    assert SECRET not in str(stopped.value)


def test_a_deaf_board_is_restarted_through_usb(board):
    FakeBoard.deaf = True
    have = pb.configure("/dev/a", dict(SITE, ssid="old-net"), False, True, lambda line: None)
    assert board == [3] and have["ssid"] == "old-net"


def test_the_list_of_boards_must_be_ignored_by_git(tmp_path):
    pb.check_ignored(tmp_path / "site.boards.tsv")               # outside the repository
    pb.check_ignored(pb.REPO / "config" / "site.boards.tsv")     # config/* is ignored
    with pytest.raises(pb.Stop):
        pb.check_ignored(pb.REPO / "docs" / "site.boards.tsv")
