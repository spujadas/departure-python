"""
Record an animated GIF of the Go board server's virtual display.

    python record_board.py BOARD_SERVER_EXE OUTPUT.gif DEPARTURE_ARGS...

e.g. python record_board.py board.exe out.gif sncf board 87391003 --limit 8

BOARD_SERVER_EXE is built with `go build` in departure-board-server-go. Run from a
virtual environment that contains departure, and Pillow.
"""

import os
import pathlib
import re
import subprocess
import sys
import threading
import time

from PIL import Image, ImageDraw

WIDTH, HEIGHT = 192, 32
CELL, DOT = 5, 4  # size in pixels of cells, and of LEDs in cells
FPS = 20
DURATION_IN_S = 20
PORT = "50078"
IDLE_COLOUR = (255, 140, 0)  # only used by idle screen, which shows local IP address

# half block: background is top pixel, foreground is bottom pixel
CHARACTER = re.compile(rb"48;2;(\d+);(\d+);(\d+)m\x1b\[38;2;(\d+);(\d+);(\d+)m")


def parse_frame(lines):
    frame = {}
    for row, line in enumerate(lines):
        for x, match in enumerate(CHARACTER.finditer(line)):
            values = tuple(int(v) for v in match.groups())
            frame[x, row * 2] = values[:3]
            frame[x, row * 2 + 1] = values[3:]
    return frame


def draw(frame):
    image = Image.new("RGB", (WIDTH * CELL, HEIGHT * CELL))
    canvas = ImageDraw.Draw(image)
    for (x, y), colour in frame.items():
        if colour != (0, 0, 0):
            left, top = x * CELL, y * CELL
            canvas.ellipse((left, top, left + DOT - 1, top + DOT - 1), fill=colour)
    return image


def main():
    server_exe, output, *arguments = sys.argv[1:]
    departure = pathlib.Path(sys.executable).parent / "departure"

    server = subprocess.Popen(
        [server_exe, "-display", "virtual", "-addr", f"127.0.0.1:{PORT}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={k: v for k, v in os.environ.items() if k != "DEPARTURE_BOARD_ADDR"},
    )
    time.sleep(1)
    client = subprocess.Popen(
        [str(departure), *arguments],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "DEPARTURE_BOARD_SERVER": "127.0.0.1",
             "DEPARTURE_BOARD_PORT": PORT},
    )
    # unblock reads if nothing is displayed
    watchdog = threading.Timer(DURATION_IN_S + 60, server.kill)
    watchdog.start()

    recorded = []  # (timestamp, lines of frame)
    try:
        lines = []
        for line in server.stdout:
            if b"\xe2\x96\x84" not in line:
                continue
            lines.append(line)
            if len(lines) < HEIGHT // 2:
                continue
            now = time.monotonic()
            if recorded:
                recorded.append((now, lines))
                if now - recorded[0][0] > DURATION_IN_S:
                    break
            else:
                colours = set(parse_frame(lines).values())
                if len(colours) > 1 and IDLE_COLOUR not in colours:
                    recorded.append((now, lines))
            lines = []
    finally:
        watchdog.cancel()
        client.kill()
        server.kill()

    if not recorded:
        sys.exit("nothing displayed")

    # resample: frame displayed at each time step
    images = []
    start, i = recorded[0][0], 0
    for step in range(DURATION_IN_S * FPS):
        while i + 1 < len(recorded) and recorded[i + 1][0] <= start + step / FPS:
            i += 1
        images.append(draw(parse_frame(recorded[i][1])))

    # same palette for all frames (few colours: text colours and black)
    palette = images[len(images) // 2].quantize(16, dither=Image.Dither.NONE)
    images = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    images[0].save(
        output,
        save_all=True,
        append_images=images[1:],
        duration=1000 // FPS,
        loop=0,
        optimize=False,
    )
    print(f"{len(recorded)} frames received, {len(images)} written")


if __name__ == "__main__":
    main()
