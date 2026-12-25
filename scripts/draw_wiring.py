#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Draw the wiring of an ESP32-C3 SuperMini to a Raspberry Pi's GPIO header.

SPDX-License-Identifier: Apache-2.0

    uv run scripts/draw_wiring.py

Writes these in docs/images/: wiring-pi3bplus.svg, wiring-pi4.svg,
wiring-pi5.svg and wiring-zero.svg.
The output is the same every time; CI checks that it matches what is committed.

Both boards are drawn here, to one scale, from above. The SuperMini's size and
pin order are the ones esp32-to-gps uses. On the Pi, the board outline and the
40-pin header are to scale; the other parts are
there to show which way round the board is. The right edges of the two boards line
up in every drawing. Warnings and explanations belong in the docs, not in here.

The wire colours are the ones on Raspberry Pi's own debug cable: yellow is what
the Pi sends, orange is what it receives, black is ground.
"""
from __future__ import annotations

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "images"
S = 13.0  # px per mm
PX, GAP = 110.0, 60.0  # left edge of every Pi; how far outside the boards a wire goes round
PLATE = 312.0  # width of the label on a wire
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
    "RST": ("white", "#ffffff", "#111"),
}
# signal: (SuperMini pad, Pi pin, wording on the wire)
JOIN = {
    "RX": ("3", 8, "pin 8 TXD  \u2192  GPIO3"),
    "TX": ("4", 10, "pin 10 RXD  \u2190  GPIO4"),
    "GND": ("G", 6, "pin 6 (ground)  \u2014  G"),
    "5V": ("5V", 2, "pin 2 (5 V)  \u2192  5V"),
    "CTS": ("0", 11, "pin 11 RTS  \u2192  GPIO0"),
    "RTS": ("1", 36, "pin 36 CTS  \u2190  GPIO1"),
}
# The same on a Raspberry Pi 5: pins of its UART connector, and pin 2 of the header.
JOIN5 = {
    "RX": ("3", 3, "J16 pin 3 TX  \u2192  GPIO3"),
    "TX": ("4", 1, "J16 pin 1 RX  \u2190  GPIO4"),
    "GND": ("G", 2, "J16 pin 2 (ground)  \u2014  G"),
    "5V": ("5V", 2, "header pin 2 (5 V)  \u2192  5V"),
}
# The SuperMini, USB-C to the right, chip side up: pads from left to right.
NEAR = ["0", "1", "2", "3", "4", "3V3", "G", "5V"]
FAR = ["21", "20", "10", "9", "8", "7", "6", "5"]
ESP_L, ESP_H, ESP_ROWS, ESP_FIRST = 22.52, 18.0, 15.24, 1.74
PI_SIZE = {"3B+": (85.0, 56.0), "4": (85.0, 56.0), "5": (85.0, 56.0), "Zero": (65.0, 30.0)}
PIN1 = (32.5 - 9.5 * PITCH, 3.5 + PITCH / 2)  # odd pins on the inner row
# Where the reset wire goes: pads as (name, x, y in mm, square), the one to use first.
# Pi 4 and 3B+: measured off Raspberry Pi's photographs, to about 1 mm. Zero 2 W:
# from its table of test pads, turned over, which is where the Zero W has its hole.
# Pi 5: a photograph of the underside shows the round hole joined to the ground copper.
RESET = {
    "3B+": [("RUN", 59.0, 14.2, False), ("PEN", 56.46, 14.2, False)],
    "4": [("RUN", 9.0, 34.6, False), ("GND", 11.54, 34.6, False), ("GLOBAL_EN", 14.08, 34.6, True)],
    "Zero": [("RUN", PIN1[0] + 19 * PITCH, PIN1[1] + PITCH, True), ("GND", PIN1[0] + 18 * PITCH, PIN1[1] + PITCH, False)],
    "5": [("J2", 18.66, 54.2, True), ("GND", 21.2, 54.2, False)],
}
RESET_TEXT = {
    "3B+": "J2 RUN  \u2190  GPIO5",
    "4": "J2 RUN  \u2190  GPIO5",
    "Zero": "RUN  \u2190  GPIO5",
}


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
        v.part(ox, oy, 6.5, 49.5, 9, 7.5, "#b9bdc5", "power", 18, INK)
        if model == "3B+":
            v.part(ox, oy, 24.5, 46, 15, 11, "#b9bdc5", "HDMI", 18, INK)
        else:
            v.part(ox, oy, 22.5, 50, 7, 7, "#b9bdc5", "HDMI", 18, INK)
            v.part(ox, oy, 36, 50, 7, 7, "#b9bdc5", "HDMI", 18, INK)
        ports = ((1.5, "USB"), (19.5, "USB"), (38.0, "network")) if model != "4" else ((2.5, "network"), (21.5, "USB"), (39.5, "USB"))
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
    tx, ty = (43.0, 14.5) if zero else (32.5, 39.5)
    v.text(ox + tx * S, oy + ty * S, "Zero W or Zero 2 W" if zero else f"Raspberry Pi {model}", 28 if zero else 30, 700, "#fff", "middle")
    for i, (name, x, y, square) in enumerate(RESET[model]):
        x, y = ox + x * S, oy + y * S
        if square:
            v.rect(x - 11, y - 11, 22, 22, "#e8c25a", "#0b0d12", 1.5)
        else:
            v.circle(x, y, 12, "#e8c25a", "#0b0d12", 1.5)
        v.circle(x, y, 5, "#fff", "#0b0d12", 1)
        if name == "GLOBAL_EN":
            v.text(x + 19, y + 5, name, 14, 700, "#fff")
        elif name != "J2":
            v.text(x, y - 19 if model == "5" else y + 31, name, 14, 700, "#fff", "middle")
    return pins


def plate(v: Svg, x: float, y: float, sig: str, text: str, width: float = PLATE) -> None:
    name, fill, ink = WIRES[sig]
    v.rect(x, y - 20, width, 40, "#fff", INK, 2.2, 7)
    v.rect(x + 1.5, y - 18.5, 80, 37, fill, "none", 0, 6)
    v.text(x + 41, y + 7, name, 20, 700, ink, "middle")
    v.text(x + 92, y + 7.5, text, 20, 600)


def end(v: Svg, at: tuple[float, float], sig: str, pin: int = 0) -> None:
    """The end of a wire: a dot on a pad, or a pin with its number."""
    _, fill, ink = WIRES[sig]
    v.circle(*at, 15.5 if pin else 12.5, fill, INK, 2.2)
    if pin:
        v.text(at[0], at[1] + 6.5, str(pin), 18, 700, ink, "middle")


def draw(name: str, title: str, model: str) -> None:
    v = Svg()
    v.text(PX, 66, title, 42, 700)
    # In the order of the SuperMini's pads, so that its side has no crossings and the
    # labels can stand in one column: right of the wire down to pin 11, left of the
    # one down to pin 36 and, on a Zero, of the SuperMini's pads.
    lanes = ["CTS", "RTS", "RX", "TX", "GND", "5V"]
    left = model == "4"  # its RUN hole is on the left, so that wire goes round the other side
    right = PX + PI_SIZE[model][0] * S
    ex, ey, step = right - ESP_L * S, 196.0, 52
    lane0 = ey + ESP_H * S + 58
    py = lane0 + (len(lanes) - (1 if left else 0)) * step + 66
    pads = draw_esp(v, ex, ey, {JOIN[s][0] for s in lanes} | {"5"})
    v.text(ex - 30, ey + ESP_H * S / 2 + 10, "ESP32-C3 SuperMini", 30, 700, INK, "end")
    pins = draw_pi(v, PX, py, {JOIN[s][1] for s in lanes}, model)
    column = PX + (302 if model == "Zero" else 346)
    for i, sig in enumerate(lanes):
        y = lane0 + i * step
        (x0, y0), (x1, y1) = pads[JOIN[sig][0]], pins[JOIN[sig][1]]
        if JOIN[sig][1] % 2:  # an inner pin: come down between two outer ones
            xb = x1 + PITCH / 2 * S
            v.wire([(x0, y0), (x0, y), (xb, y), (xb, y1), (x1, y1)], WIRES[sig][1])
        else:
            v.wire([(x0, y0), (x0, y), (x1, y), (x1, y1)], WIRES[sig][1])
        if sig == "RTS":  # it turns down before it gets to its label
            v.path([(column + PLATE - 5, y), (min(x0, x1), y)], INK, 12)
            v.path([(column + PLATE - 5, y), (min(x0, x1), y)], WIRES[sig][1], 8.4)
            v.path([(x0, y0), (x0, y), (x1, y), (x1, y1)], WIRES[sig][1], 8.4)
    (x0, y0), (_, rx, ry, _) = pads["5"], RESET[model][0]
    rx, ry, top = PX + rx * S, py + ry * S, ey - 44
    if left:
        pts = [(x0, y0), (x0, top), (PX - GAP, top), (PX - GAP, ry), (rx, ry)]
    else:
        ly, side, down = lane0 + len(lanes) * step, right + GAP, PX + 59.6 * S
        pts = [(x0, y0), (x0, top), (side, top), (side, ly), (down, ly), (down, ry), (rx, ry)]
    v.wire(pts, WIRES["RST"][1])
    plate(v, right - PLATE, top, "RST", RESET_TEXT[model])
    end(v, (x0, y0), "RST")
    end(v, (rx, ry), "RST")
    for i, sig in enumerate(lanes):
        plate(v, column, lane0 + i * step, sig, JOIN[sig][2])
        end(v, pads[JOIN[sig][0]], sig)
        end(v, pins[JOIN[sig][1]], sig, JOIN[sig][1])
    finish(v, name, title, py + PI_SIZE[model][1] * S + 60, right + GAP + 50,
           [f"{WIRES[s][0]} wire, {JOIN[s][2]}" for s in lanes] + [f"white wire, {RESET_TEXT[model]}"])


def draw_pi5(name: str, title: str) -> None:
    v = Svg()
    v.text(PX, 66, title, 42, 700)
    py = 160.0
    right = PX + PI_SIZE["5"][0] * S
    pins = draw_pi(v, PX, py, {2}, "5")
    # The connector is 5 mm wide, so show it again, four times the size.
    k, cx, cy = 4 * S, PX + 32.5 * S, py + PI_SIZE["5"][1] * S + 70
    for a, b in ((30.0, -2.5), (35.0, 2.5)):
        v.path([(PX + a * S, py + 54.5 * S), (cx + b * k, cy)], GREY, 2)
    v.rect(cx - 2.5 * k, cy, 5 * k, 2.4 * k, "#f3ead2", INK, 2.5, 6)
    v.rect(cx - 1.9 * k, cy + 0.35 * k, 3.8 * k, 1.7 * k, "#fffaf0", INK, 1.5, 3)
    v.text(cx + 2.5 * k + 24, cy + 1.2 * k + 9, "J16 (UART)", 26, 700)
    jack = {n: (cx + (2 - n) * k, cy + 1.2 * k) for n in (1, 2, 3)}
    lanes, step = ["TX", "GND", "RX", "5V"], 52
    lane0 = cy + 2.4 * k + 52
    ex, ey = right - ESP_L * S, lane0 + 3 * step + 62
    pads = draw_esp(v, ex, ey, {JOIN5[s][0] for s in lanes} | {"5"}, True)
    v.text(ex - 50, ey + ESP_H * S / 2 + 10, "ESP32-C3 SuperMini", 30, 700, INK, "end")
    for i, sig in enumerate(lanes):
        y = lane0 + i * step
        x1, y1 = pads[JOIN5[sig][0]]
        if sig == "5V":
            (x0, y0), side = pins[2], PX - GAP
            pts = [(x0, y0), (x0, py - 34), (side, py - 34), (side, y), (x1, y), (x1, y1)]
        else:
            x0, y0 = jack[JOIN5[sig][1]]
            pts = [(x0, y0), (x0, y), (x1, y), (x1, y1)]
        v.wire(pts, WIRES[sig][1])
    _, jx, jy, _ = RESET["5"][0]
    jx, jy, ly = PX + jx * S, py + jy * S, ey + ESP_H * S + 52
    x5, y5 = pads["5"]
    v.wire([(x5, y5), (x5, ly), (jx, ly), (jx, jy)], "#fff")
    end(v, (x5, y5), "RST")
    end(v, (jx, jy), "RST")
    plate(v, PX + 446, ly, "RST", "J2 square hole  \u2190  GPIO5", 360)
    v.text(jx - 12, py + PI_SIZE["5"][1] * S + 30, "J2", 22, 700, INK, "end")
    for i, sig in enumerate(lanes):
        plate(v, PX + 446, lane0 + i * step, sig, JOIN5[sig][2], 360)
        end(v, pads[JOIN5[sig][0]], sig)
        end(v, pins[2] if sig == "5V" else jack[JOIN5[sig][1]], sig, JOIN5[sig][1])
    finish(v, name, title, ly + 60, right + GAP + 50, [f"{WIRES[s][0]} wire, {JOIN5[s][2]}" for s in lanes] + ["white wire, J2 square hole to GPIO5"])


def finish(v: Svg, name: str, title: str, h: float, w: float, wires: list[str]) -> None:
    label = title + ": " + "; ".join(wires)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" font-family="Inter, Helvetica, Arial, sans-serif" '
           f'role="img" aria-label="{escape(label)}"><title>{escape(title)}</title><rect width="{w:.0f}" height="{h:.0f}" fill="#fff"/>\n' + "\n".join(v.o) + "\n</svg>\n")
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
    print(f"wrote docs/images/{name}.svg")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw("wiring-pi3bplus", "Raspberry Pi 3B+", "3B+")
    draw("wiring-pi4", "Raspberry Pi 4", "4")
    draw("wiring-zero", "Raspberry Pi Zero W and Zero 2 W", "Zero")
    draw_pi5("wiring-pi5", "Raspberry Pi 5")


if __name__ == "__main__":
    main()
