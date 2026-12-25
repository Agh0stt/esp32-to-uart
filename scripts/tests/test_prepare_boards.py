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
])
def test_site_file_refuses(tmp_path, text):
    with pytest.raises(pb.Stop):
        pb.read_site(site_file(tmp_path, text))


def test_sendable():
    assert pb.sendable("correct horse battery")
    for bad in ("", " lead", "trail ", "semi;colon", "new\nline"):
        assert not pb.sendable(bad)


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
