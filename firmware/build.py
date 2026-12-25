#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Build the ESP32-C3 serial console firmware from a pinned Tasmota release.

SPDX-License-Identifier: Apache-2.0

    uv run firmware/build.py            # clone Tasmota (first time), add the driver, compile
    uv run firmware/build.py --clean    # wipe the .pio build directory first

This copies in one driver, its header and the build settings, and changes one
thing in Tasmota itself: see USB_FILE below. PlatformIO is pioarduino, the fork Tasmota builds with, run
as `uv tool run --from pioarduino==6.2.0 pio`. The layout follows
mithro/esp32-to-gps.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess

TASMOTA_REPO = "https://github.com/arendst/Tasmota.git"
TASMOTA_TAG = "v16.1.0"
TASMOTA_SHA = "bd5bd4dc1756d535a6bf105423d64cb9da8e1e8e"
ENV = "tasmota32c3-uart"
# Tasmota's small recovery image, which goes into the full flash image. Its
# build would download the newest one, over plain HTTP; built here instead, it
# comes from the same pinned source.
SAFEBOOT = "tasmota32c3-safeboot"
PIOARDUINO = "pioarduino==6.2.0"
# The platform makes its own venv and installs the newest Python packages into
# it. pioarduino 6.2.1 (2026-12-08) stopped bringing in colorama, which
# Tasmota's pio-tools import, so take nothing newer than the last good build
# of esp32-to-gps. uv reads this from the environment, in that venv too.
EXCLUDE_NEWER = "2026-12-02T06:30:00Z"

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.join(HERE, "build", "Tasmota")
DIST = os.path.join(HERE, "dist")
OVERLAY = {
    "overlay/platformio_override.ini": "platformio_override.ini",
    "overlay/user_config_override.h": "tasmota/user_config_override.h",
    "driver/console_core.h": "tasmota/include/console_core.h",
    "driver/xdrv_41_0_console_bridge.ino": "tasmota/tasmota_xdrv_driver/xdrv_41_0_console_bridge.ino",
}

# Tasmota looks for a USB host for 250 ms as it starts. If it sees none, it turns
# the USB pins off until the next start and moves its console to GPIO20 and 21. An
# adapter that a Pi powers would then have no USB for as long as it runs, and one
# behind a hub may be too slow to be seen. Tasmota already skips the test on the
# ESP32-S2; skip it here too, so that USB is always there.
USB_FILE = "tasmota/tasmota.ino"
USB_OLD = """#if SOC_USB_SERIAL_JTAG_SUPPORTED  // Not S2
  for (uint32_t i = 0; i < 5; i++) {"""
USB_NEW = """#if 0  // esp32-to-uart: keep USB on without a host, as on the S2
  for (uint32_t i = 0; i < 5; i++) {"""


def run(cmd: list[str], cwd: str | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=TREE, capture_output=True, text=True).stdout.strip()


def checkout() -> None:
    if not os.path.isdir(os.path.join(TREE, ".git")):
        os.makedirs(TREE, exist_ok=True)
        run(["git", "init", "-q"], cwd=TREE)
        run(["git", "remote", "add", "origin", TASMOTA_REPO], cwd=TREE)
    if git("rev-parse", "HEAD") != TASMOTA_SHA:
        run(["git", "fetch", "-q", "--depth", "1", "origin", TASMOTA_SHA], cwd=TREE)
        run(["git", "checkout", "-q", "--detach", TASMOTA_SHA], cwd=TREE)
    run(["git", "checkout", "-q", "HEAD", "--", USB_FILE], cwd=TREE)
    changed = git("status", "--porcelain", "--untracked-files=no")
    if changed:
        raise SystemExit("The Tasmota checkout has changes this build did not make:\n" + changed)
    path = os.path.join(TREE, USB_FILE)
    with open(path, encoding="utf-8") as f:
        source = f.read()
    if source.count(USB_OLD) != 1:
        raise SystemExit(f"{USB_FILE} has changed: check how it turns USB off before building")
    with open(path, "w", encoding="utf-8") as f:
        f.write(source.replace(USB_OLD, USB_NEW))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean", action="store_true")
    args = ap.parse_args()

    checkout()
    for src, dst in OVERLAY.items():
        shutil.copy2(os.path.join(HERE, src), os.path.join(TREE, dst))
    build = os.path.join(TREE, ".pio", "build")
    out = os.path.join(build, ENV)
    if args.clean:
        shutil.rmtree(build, ignore_errors=True)
    os.environ.setdefault("UV_EXCLUDE_NEWER", EXCLUDE_NEWER)
    for env in (SAFEBOOT, ENV):
        run(["uv", "tool", "run", "--from", PIOARDUINO, "pio", "run", "-e", env], cwd=TREE)

    os.makedirs(DIST, exist_ok=True)
    info = {"tasmota": f"{TASMOTA_TAG} {TASMOTA_SHA}", "env": ENV, "sha256": {}}
    # .bin is the update image; .factory.bin is the whole flash, for a new board.
    for name in ("firmware.bin", "firmware.factory.bin", "firmware.elf"):
        dst = os.path.join(DIST, name.replace("firmware", ENV))
        shutil.copy2(os.path.join(out, name), dst)
        with open(dst, "rb") as f:
            info["sha256"][os.path.basename(dst)] = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(DIST, "build-info.json"), "w") as f:
        json.dump(info, f, indent=2)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
