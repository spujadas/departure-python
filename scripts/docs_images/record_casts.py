"""
Record the terminal screencasts used in the documentation (asciicast v2).

Commands are really run, and their standard output is recorded as is. Prompt and typing
are simulated, so that recordings don't depend on (or reveal) the local environment,
and waiting times are capped.

Run from a virtual environment that contains departure (and the back ends, for
departure-server), with provider environment variables set:

    python record_casts.py OUTPUT_DIR [NAME ...]

Convert to SVG with svg-term (see PUBLISHING.md).
"""

import json
import math
import os
import pathlib
import random
import subprocess
import sys
import time

WIDTH = 90
MAX_WAIT_IN_S = 1.5
FINAL_PAUSE_IN_S = 5
PROMPT = (
    "\x1b[01;32mseb@departure\x1b[00m:\x1b[01;34m~/departure-demo\x1b[00m$ "
)

CASTS = {
    "departure-cli": "departure",
    "departure-sncf-search-paris": "departure sncf search paris",
    "departure-ns-next-gvc": "departure ns next gvc",
    "departure-lu-next": "departure lu next ce oxc w",
    "departure-server": "departure-server",
}


def run(command):
    program, *arguments = command.split()
    scripts_dir = pathlib.Path(sys.executable).parent
    start = time.monotonic()
    result = subprocess.run(
        [str(scripts_dir / program), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    # click exits with status 2 after displaying help if no command is given
    output = result.stdout or result.stderr
    if result.returncode not in (0, 2) or "Traceback" in output + result.stderr:
        raise RuntimeError(f"{command}: {result.stderr or output}")
    if result.stdout and result.stderr:
        print(f"not recorded (stderr): {result.stderr.strip()}", file=sys.stderr)
    return output, time.monotonic() - start


def record(command, path):
    output, duration = run(command)
    lines = output.rstrip("\n").split("\n")

    rng = random.Random(command)  # same typing each time
    now = 0.02
    events = [(now, PROMPT)]
    now += 0.8
    for character in command:
        events.append((now, character))
        now += rng.uniform(0.06, 0.16)
    now += 0.3
    events.append((now, "\r\n"))
    now += min(max(duration, 0.2), MAX_WAIT_IN_S)
    events.append((now, "\r\n".join(lines) + "\r\n"))
    events.append((now + 0.04, PROMPT))
    # never displayed: keeps final screen visible for a while
    events.append((now + FINAL_PAUSE_IN_S, "exit\r\n"))

    rows = sum(max(1, math.ceil(len(line) / WIDTH)) for line in lines)
    header = {
        "version": 2,
        "width": WIDTH,
        "height": rows + 3,
        "timestamp": int(time.time()),
        "env": {"SHELL": "/bin/bash", "TERM": "xterm-256color"},
    }

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(header) + "\n")
        for timestamp, text in events:
            f.write(
                json.dumps([round(timestamp, 6), "o", text], ensure_ascii=False) + "\n"
            )


def main():
    output_dir = pathlib.Path(sys.argv[1])
    for name in sys.argv[2:] or CASTS:
        record(CASTS[name], output_dir / f"{name}.cast")
        print(name)


if __name__ == "__main__":
    main()
