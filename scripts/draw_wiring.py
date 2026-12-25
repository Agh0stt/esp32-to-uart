#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Draw the wiring of an ESP32-C3 SuperMini to a Raspberry Pi's GPIO header.

SPDX-License-Identifier: Apache-2.0

    uv run scripts/draw_wiring.py

Writes these in docs/images/: wiring-pi3-pi4.svg, wiring-zero.svg,
wiring-pi5.svg, wiring-usb-power.svg and wiring-flow-control.svg.
The output is the same every time; CI checks that it matches what is committed.

Both boards are drawn here, to one scale, from above. The SuperMini's size and
pin order are the ones esp32-to-gps uses. On the Pi, the board outline and the
40-pin header are to scale; the other parts are
there to show which way round the board is.

The wire colours are the ones on Raspberry Pi's own debug cable: yellow is what
the Pi sends, orange is what it receives, black is ground.
"""
from __future__ import annotations

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "images"
S = 13.0  # px per mm
W = 1500
PITCH = 2.54
INK, GREY, OFF = "#1a1a2e", "#5a606a", "#9aa0a6"

# signal: (wire colour name, fill, text on it)
WIRES = {
    "5V": ("red", "#d6302b", "#fff"),
    "GND": ("black", "#26262e", "#fff"),
    "RX": ("yellow", "#f2d21e", "#111"),
    "TX": ("orange", "#f28c1e", "#111"),
    "CTS": ("green", "#2e9e4f", "#fff"),
    "RTS": ("blue", "#2464c8", "#fff"),
}
# signal: (SuperMini pad, Pi pin, wording on the wire)
JOIN = {
    "RX": ("3", 8, "Pi pin 8 (TXD)  \u2192  GPIO3 (RX)"),
    "TX": ("4", 10, "Pi pin 10 (RXD)  \u2190  GPIO4 (TX)"),
    "GND": ("G", 6, "Pi pin 6 (ground)  \u2014  G"),
    "5V": ("5V", 2, "Pi pin 2 (5 V)  \u2192  5V"),
    "CTS": ("0", 11, "Pi pin 11 (RTS)  \u2192  GPIO0 (CTS)"),
    "RTS": ("1", 36, "Pi pin 36 (CTS)  \u2190  GPIO1 (RTS)"),
}
# The same on a Raspberry Pi 5: pins of its UART connector, and pin 2 of the header.
JOIN5 = {
    "RX": ("3", 3, "UART pin 3 (TX)  \u2192  GPIO3 (RX)"),
    "TX": ("4", 1, "UART pin 1 (RX)  \u2190  GPIO4 (TX)"),
    "GND": ("G", 2, "UART pin 2 (ground)  \u2014  G"),
    "5V": ("5V", 2, "GPIO header pin 2 (5 V)  \u2192  5V"),
}
# The SuperMini, USB-C to the right, chip side up: pads from left to right.
NEAR = ["0", "1", "2", "3", "4", "3V3", "G", "5V"]
FAR = ["21", "20", "10", "9", "8", "7", "6", "5"]
ESP_L, ESP_H, ESP_ROWS, ESP_FIRST = 22.52, 18.0, 15.24, 1.74
PI_SIZE = {"4": (85.0, 56.0), "5": (85.0, 56.0), "Zero": (65.0, 30.0)}
PIN1 = (32.5 - 9.5 * PITCH, 3.5 + PITCH / 2)  # odd pins on the inner row


class Svg:
    def __init__(self) -> None:
        self.o: list[str] = []

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=2.0, rx=0.0, dash=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.1f}"{d}/>')

    def circle(self, x, y, r, fill="none", stroke=INK, sw=2.0):
        self.o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.1f}"/>')

    def text(self, x, y, s, size=24.0, weight=400, fill=INK, anchor="start"):
        self.o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:.0f}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')

    def path(self, pts, stroke, sw):
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        self.o.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw:.1f}" stroke-linejoin="round" stroke-linecap="round"/>')

    def wire(self, pts, fill):
        self.path(pts, "#fff", 19)
        self.path(pts, INK, 12)
        self.path(pts, fill, 8.4)

    def part(self, ox, oy, x, y, w, h, fill, label="", size=17.0, colour="#fff", rx=3.0):
        self.rect(ox + x * S, oy + y * S, w * S, h * S, fill, "#0b0d12", 1.5, rx)
        if label:
            for i, line in enumerate(label.split("\n")):
                n = label.count("\n")
                self.text(ox + (x + w / 2) * S, oy + (y + h / 2) * S + size * 0.36 + (i - n / 2) * size * 1.2, line, size, 600, colour, "middle")


def draw_esp(v: Svg, ox: float, oy: float, used: set[str], turned: bool = False) -> dict[str, tuple[float, float]]:
    """The SuperMini with its USB-C to the right, or turned half way round."""
    def at(x: float, w: float = 0.0) -> float:
        return ESP_L - x - w if turned else x

    v.rect(ox, oy, ESP_L * S, ESP_H * S, "#1f2430", "#0b0d12", 2.5, 8)
    v.part(ox, oy, at(ESP_L - 5.9, 7.4), (ESP_H - 9) / 2, 7.4, 9.0, "#b9bdc5", "USB-C", 18, INK, 10)
    v.part(ox, oy, at(7.0, 5.4), 6.0, 5.4, 6.0, "#30384a", "ESP32\nC3", 17)
    v.rect(ox + at(0.5, 2.6) * S, oy + 5.5 * S, 2.6 * S, 7.0 * S, "none", OFF, 1.5, 2, "5 4")
    v.o.append(f'<text transform="translate({ox + at(1.7) * S + 6:.1f} {oy + 9 * S:.1f}) rotate(-90)" font-size="15" fill="{OFF}" text-anchor="middle">antenna</text>')
    pads = {}
    for row, names in ((ESP_H - (ESP_H - ESP_ROWS) / 2, NEAR), ((ESP_H - ESP_ROWS) / 2, FAR)):
        for i, name in enumerate(names):
            x, y = ox + at(ESP_L - ESP_FIRST - (7 - i) * PITCH) * S, oy + (ESP_H - row if turned else row) * S
            pads[name] = (x, y)
            on = name in used
            v.circle(x, y, 11.5, "#e8c25a" if on else OFF, "#0b0d12", 1.5)
            v.circle(x, y, 5.5, "#fff", "#0b0d12", 1)
            v.text(x, y - 19 if (names is NEAR) != turned else y + 31, name, 19, 700, "#fff" if on else OFF, "middle")
    return pads


def draw_pi(v: Svg, ox: float, oy: float, used: set[int], model: str = "4") -> dict[int, tuple[float, float]]:
    zero = model == "Zero"
    w, h = PI_SIZE[model]
    v.rect(ox, oy, w * S, h * S, "#2f7d4f", "#14402a", 3, 3 * S)
    for x in (3.5, 61.5):
        for y in (3.5, h - 3.5):
            v.circle(ox + x * S, oy + y * S, 3.0 * S, "#e8c25a", "#14402a", 1.5)
            v.circle(ox + x * S, oy + y * S, 1.4 * S, "#fff", "#14402a", 1.5)
    if zero:
        v.part(ox, oy, 19.5, 9, 12, 12, "#26262e", "processor", 18)
        v.part(ox, oy, -1.0, 11, 12.0, 12, "#b9bdc5", "SD card", 18, INK)
        for x, pw, label in ((6.6, 11.6, "HDMI"), (37.4, 8, "USB"), (50, 8, "power")):
            v.part(ox, oy, x, 25.5, pw, 5.5, "#b9bdc5", label, 18, INK)
    else:
        v.part(ox, oy, 22, 17, 15, 15, "#b9bdc5", "processor", 20, INK)
        v.part(ox, oy, 41, 18, 10, 13, "#26262e", "memory", 18)
        v.part(ox, oy, -1.0, 22, 6.0, 12, "#b9bdc5", "SD\ncard", 18, INK)
        v.part(ox, oy, 7, 49.5, 9, 7.5, "#b9bdc5", "power", 18, INK)
        v.part(ox, oy, 22.5, 50, 7, 7, "#b9bdc5", "HDMI", 18, INK)
        v.part(ox, oy, 36, 50, 7, 7, "#b9bdc5", "HDMI", 18, INK)
        ports = ((1.5, "USB"), (19.5, "USB"), (38.0, "network")) if model == "5" else ((2.5, "network"), (21.5, "USB"), (39.5, "USB"))
        for y, label in ports:
            v.part(ox, oy, 68, y, 19.5, 15.5, "#c9ced6", label, 22, INK)
    if model == "5":
        v.part(ox, oy, 30.0, 51.6, 5.0, 2.9, "#f3ead2", "", 18, INK)
    hx, hy = ox + (PIN1[0] - PITCH / 2) * S, oy + (3.5 - PITCH) * S
    v.rect(hx, hy, 20 * PITCH * S, 2 * PITCH * S, "#17181d", "#0b0d12", 1.5, 3)
    pins = {}
    for n in range(1, 41):
        x = ox + (PIN1[0] + (n - 1) // 2 * PITCH) * S
        y = oy + (PIN1[1] - (0 if n % 2 else PITCH)) * S
        pins[n] = (x, y)
        if n == 1:
            v.rect(x - 9, y - 9, 18, 18, "#e8c25a" if n in used else OFF, "#0b0d12", 1.2)
        else:
            v.circle(x, y, 9, "#e8c25a" if n in used else OFF, "#0b0d12", 1.2)
    v.text(pins[1][0], hy + 2 * PITCH * S + 24, "1", 20, 700, "#fff", "middle")
    v.text(pins[39][0], hy + 2 * PITCH * S + 24, "39", 20, 700, "#fff", "middle")
    tx, ty = (48.0, 14.0) if zero else (32.5, 39.5)
    v.text(ox + tx * S, oy + ty * S, {"4": "Raspberry Pi 4", "5": "Raspberry Pi 5", "Zero": "Raspberry Pi Zero 2 W"}[model], 30, 700, "#fff", "middle")
    v.text(ox + tx * S, oy + (ty + 2.7) * S, "seen from above", 22, 400, "#fff", "middle")
    return pins


def resistor(v: Svg, x: float, y: float) -> None:
    v.rect(x - 34, y - 14, 68, 28, "#fff", INK, 2.5, 4)
    v.text(x, y + 7, "1 k\u03a9", 20, 700, INK, "middle")


def plate(v: Svg, x: float, y: float, sig: str, join: dict = JOIN, width: float = 520) -> None:
    name, fill, ink = WIRES[sig]
    v.rect(x, y - 20, width, 40, "#fff", INK, 2.2, 7)
    v.rect(x + 1.5, y - 18.5, 88, 37, fill, "none", 0, 6)
    v.text(x + 45, y + 7.5, name, 21, 700, ink, "middle")
    v.text(x + 104, y + 8, join[sig][2], 23, 600)


def note(v: Svg, y: float, title: str, lines: list[str], width: int) -> float:
    h = 62 + len(lines) * 35
    v.rect(60, y, width - 120, h, "#f6f6f4", "#c9c9c4", 2, 10)
    v.text(84, y + 42, title, 26, 700)
    for i, line in enumerate(lines):
        v.text(84, y + 79 + i * 35, line, 24)
    return y + h


def draw(name: str, title: str, sub: str, wires: list[str], lanes: list[str], esp_note: list[str], notes: tuple[str, list[str]], resistors: bool = False, flow: bool = False, model: str = "4") -> None:
    v = Svg()
    v.text(60, 66, title, 42, 700)
    v.text(60, 106, sub, 25, 400, GREY)
    width = W + 400 if flow else W
    ex, ey = width - 460.0, 150.0
    lane0 = ey + ESP_H * S + 66
    px, py = 150.0, lane0 + (len(lanes) - 1) * 56 + 74
    v_wires = Svg()
    pads = draw_esp(v, ex, ey, {JOIN[s][0] for s in wires})
    v.text(ex - 30, ey + 40, "ESP32-C3 SuperMini", 30, 700, INK, "end")
    v.text(ex - 30, ey + 74, "chip side up, USB-C to the right", 23, 400, GREY, "end")
    for i, line in enumerate(esp_note):
        v.text(ex - 30, ey + 128 + i * 33, line, 24, 600 if i == 0 else 400, "#b3261e" if i == 0 else INK, "end")
    pins = draw_pi(v, px, py, {JOIN[s][1] for s in wires}, model)
    for i, sig in enumerate(lanes):
        y = lane0 + i * 56
        (x0, y0), (x1, y1) = pads[JOIN[sig][0]], pins[JOIN[sig][1]]
        if JOIN[sig][1] % 2:  # an inner pin: come down between two outer ones
            xb = x1 + PITCH / 2 * S
            v_wires.wire([(x0, y0), (x0, y), (xb, y), (xb, y1), (x1, y1)], WIRES[sig][1])
        else:
            v_wires.wire([(x0, y0), (x0, y), (x1, y), (x1, y1)], WIRES[sig][1])
    v.o += v_wires.o
    for i, sig in enumerate(lanes):
        y = lane0 + i * 56
        plate(v, 850 if sig == "RTS" else 470 if flow else 440, y, sig)
        if resistors and sig != "GND":
            resistor(v, ex - 24, y)
        (x0, y0), (x1, y1) = pads[JOIN[sig][0]], pins[JOIN[sig][1]]
        _, fill, ink = WIRES[sig]
        v.circle(x0, y0, 12.5, fill, INK, 2.2)
        v.circle(x1, y1, 15.5, fill, INK, 2.2)
        v.text(x1, y1 + 6.5, str(JOIN[sig][1]), 18, 700, ink, "middle")
    finish(v, name, title, note(v, py + PI_SIZE[model][1] * S + 50, *notes, width), width, "; ".join(f"{WIRES[s][0]} wire, {JOIN[s][2]}" for s in wires))


def draw_pi5(name: str, title: str, sub: str, esp_note: list[str], notes: tuple[str, list[str]]) -> None:
    v = Svg()
    v.text(60, 66, title, 42, 700)
    v.text(60, 106, sub, 25, 400, GREY)
    px, py = 190.0, 200.0
    pins = draw_pi(v, px, py, {2}, "5")
    # The connector is 5 mm wide, so show it again, four times the size.
    k, cx, cy = 4 * S, px + 32.5 * S, py + PI_SIZE["5"][1] * S + 70
    for a, b in ((30.0, -2.5), (35.0, 2.5)):
        v.path([(px + a * S, py + 54.5 * S), (cx + b * k, cy)], GREY, 2)
    v.rect(cx - 2.5 * k, cy, 5 * k, 2.4 * k, "#f3ead2", INK, 2.5, 6)
    v.rect(cx - 1.9 * k, cy + 0.35 * k, 3.8 * k, 1.7 * k, "#fffaf0", INK, 1.5, 3)
    v.text(cx + 2.5 * k + 24, cy + 50, "The Pi 5\u2019s UART connector, enlarged", 25, 700)
    v.text(cx + 2.5 * k + 24, cy + 84, "JST-SH, 3 pins, 1 mm apart. The plug only goes in one way.", 22, 400, GREY)
    jack = {3: (cx - k, cy + 1.2 * k), 2: (cx, cy + 1.2 * k), 1: (cx + k, cy + 1.2 * k)}
    lanes = ["RX", "TX", "GND", "5V"]
    lane0 = cy + 2.4 * k + 60
    ex, ey = W - 368.0, lane0 + 3 * 56 + 66
    pads = draw_esp(v, ex, ey, {JOIN5[s][0] for s in lanes}, True)
    v.text(ex - 50, ey + 60, "ESP32-C3 SuperMini", 30, 700, INK, "end")
    v.text(ex - 50, ey + 94, "chip side up, USB-C to the left", 23, 400, GREY, "end")
    for i, line in enumerate(esp_note):
        v.text(ex - 50, ey + 148 + i * 33, line, 24, 600 if i == 0 else 400, "#b3261e" if i == 0 else INK, "end")
    for i, sig in enumerate(lanes):
        y = lane0 + i * 56
        x1, y1 = pads[JOIN5[sig][0]]
        if sig == "5V":
            (x0, y0), side = pins[2], px - 80
            pts = [(x0, y0), (x0, py - 34), (side, py - 34), (side, y), (x1, y), (x1, y1)]
        else:
            x0, y0 = jack[JOIN5[sig][1]]
            pts = [(x0, y0), (x0, y), (x1, y), (x1, y1)]
        v.wire(pts, WIRES[sig][1])
    for i, sig in enumerate(lanes):
        plate(v, 690, lane0 + i * 56, sig, JOIN5, 448)
        _, fill, ink = WIRES[sig]
        v.circle(*pads[JOIN5[sig][0]], 12.5, fill, INK, 2.2)
        x, y = pins[2] if sig == "5V" else jack[JOIN5[sig][1]]
        v.circle(x, y, 15.5, fill, INK, 2.2)
        v.text(x, y + 6.5, str(JOIN5[sig][1]), 18, 700, ink, "middle")
    finish(v, name, title, note(v, ey + ESP_H * S + 50, *notes, W), W, "; ".join(f"{WIRES[s][0]} wire, {JOIN5[s][2]}" for s in lanes))


def finish(v: Svg, name: str, title: str, y: float, width: int, wires: str) -> None:
    v.text(60, y + 38, "Drawn for github.com/mithro/esp32-to-uart. Not tested on hardware yet.", 22, 400, GREY)
    h = round(y + 64)
    label = title + ": " + wires
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {h}" width="{width}" height="{h}" font-family="Inter, Helvetica, Arial, sans-serif" '
           f'role="img" aria-label="{escape(label)}"><title>{escape(title)}</title><rect width="{width}" height="{h}" fill="#fff"/>\n' + "\n".join(v.o) + "\n</svg>\n")
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
    print(f"wrote docs/images/{name}.svg")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    header = ("Before you power it", [
        "TX and RX cross over: each board\u2019s TX goes to the other board\u2019s RX.",
        "Take the red wire off before you plug USB into the SuperMini. Its 5V pad can be joined",
        "straight to USB, and then the Pi and the computer would feed each other.",
        "Red goes to the 5V pad, never to 3V3 or a GPIO: 5 V destroys them.",
        "Wire it with the Pi off. For a listen-only adapter, leave out the orange wire.",
    ])
    four = ["5V", "GND", "RX", "TX"]
    powered = ["Nothing plugged into the USB-C socket.", "Power comes from the Pi\u2019s pin 2."]
    draw("wiring-pi3-pi4", "Raspberry Pi 3B+ and 4: the GPIO header",
         "Four wires. The Pi powers the SuperMini. The header is in the same place on both; a Pi 4 is drawn.",
         four, four, powered, header)
    draw("wiring-zero", "Raspberry Pi Zero W and Zero 2 W: the GPIO header",
         "Four wires, to the same pins as on a Pi 4. A board sold without a header needs one soldered on.",
         four, four, powered, header, model="Zero")
    draw_pi5("wiring-pi5", "Raspberry Pi 5: the UART connector",
             "Three wires to the connector between the HDMI ports, and 5 V from the GPIO header.",
             ["Nothing plugged into the USB-C socket.", "Power comes from pin 2 of the Pi\u2019s GPIO header."],
             ("Before you power it", [
                 "Yellow, black and orange are the colours of Raspberry Pi\u2019s own debug cable, JST-SH to 0.1 inch.",
                 "Check another make by its pins: its colours can differ.",
                 "The connector has no power pin, so 5 V comes from the GPIO header. Never put 5 V on the connector.",
                 "Take the red wire off before you plug USB into the SuperMini: the two supplies would feed each other.",
                 "Wire it with the Pi off. For a listen-only adapter, leave out the orange wire.",
             ]))
    draw("wiring-usb-power", "Alternative: SuperMini on its own USB supply",
         "Three wires. The adapter is already running when the Pi gets power, so it sees the boot from the first byte.",
         ["GND", "RX", "TX"], ["GND", "RX", "TX"],
         ["Leave the 5V and 3V3 pads empty.", "Power comes from the USB-C socket."],
         ("Before you power it", [
             "TX and RX cross over: each board\u2019s TX goes to the other board\u2019s RX.",
             "Never join the SuperMini\u2019s 5V or 3V3 pad to the Pi while it has its own USB supply.",
             "The two 1 k\u03a9 resistors limit the current into whichever board is switched off.",
             "For a listen-only adapter, leave out the orange wire.",
             "Everything here is 3.3 V, so no level shifter. Wire it with both boards off.",
         ]), True)
    draw("wiring-flow-control", "Optional: flow control, not on a Raspberry Pi 5",
         "The same four wires, and two more. The pins are the same on a 3B+, 4, Zero W and Zero 2 W. See docs/flow-control.md.",
         ["5V", "GND", "RX", "TX", "CTS", "RTS"], ["5V", "GND", "RX", "TX", "CTS", "RTS"],
         ["Nothing plugged into the USB-C socket.", "Power comes from the Pi\u2019s pin 2."],
         ("Before you power it", [
             "RTS and CTS cross over, like TX and RX: each board\u2019s RTS goes to the other board\u2019s CTS.",
             "Turn it on at both ends: ConFlow 1 on the adapter, and the settings in docs/flow-control.md on the Pi.",
             "Take the red wire off before you plug USB into the SuperMini: the two supplies would feed each other.",
             "The Raspberry Pi 5\u2019s UART connector has no pins for this.",
         ]), False, True)


if __name__ == "__main__":
    main()
