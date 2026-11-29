"""
Record the animated GIF of Insomnia used as a client for the web API.

    python record_insomnia.py INSOMNIA_EXE OUTPUT_DIR

departure-web must be running on port 8000. Insomnia is started with an empty data
directory, so that the recording doesn't contain (or change) personal data; use a copy
of the program's directory to make sure that it isn't updated.

Written for Insomnia 2022.2.1. Requires Playwright (see record_web.py), websockets, and
ffmpeg.
"""

import base64
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from websockets.sync.client import connect

from record_web import POINTER, Recorder

DEBUG_PORT = 9333
API = "http://localhost:8000"
CREATED = 1700000000000

REQUESTS = [
    ("tfl tube stations", "GET", "/tfl-tube/stations/south"),
    ("tfl tube lines", "GET", "/tfl-tube/lines"),
    ("tfl tube next", "GET", "/tfl-tube/next/district/940GZZLUVIC/Eastbound"),
    ("tfl tube start client", "POST", "/tfl-tube/start-client"),
    ("ns next", "GET", "/ns/next/GVC"),
    ("national rail search", "GET", "/national-rail/search/victoria"),
    ("idfm stops", "GET", "/idfm/stops/nation"),
    ("sncf search", "GET", "/sncf/search/montparnasse"),
    ("sncf next", "GET", "/sncf/next/87391003"),
    ("sncf start client", "POST", "/sncf/start-client"),
    ("client status", "GET", "/client-status"),
    ("stop client", "POST", "/stop-client"),
]


def write_data(directory):
    def write(name, *documents):
        with open(directory / f"insomnia.{name}.db", "w", encoding="utf-8") as f:
            for document in documents:
                metadata = {"type": name, "created": CREATED, "modified": CREATED}
                f.write(json.dumps({**metadata, **document}) + "\n")

    write(
        "Settings",
        {
            "_id": "settings",
            "parentId": None,
            "hasPromptedOnboarding": True,
            "hasPromptedAnalytics": True,
            "hasPromptedToMigrateFromDesigner": True,
            "enableAnalytics": False,
            "updateAutomatically": False,
        },
    )
    project = "proj_default-project"
    write("Project", {"_id": project, "parentId": None, "name": "Insomnia"})
    write(
        "Workspace",
        {
            "_id": "wrk_1",
            "parentId": project,
            "name": "Departure",
            "description": "",
            "scope": "collection",
        },
    )
    write(
        "RequestGroup",
        {
            "_id": "fld_1",
            "parentId": "wrk_1",
            "name": "departure board",
            "description": "",
            "environment": {},
            "metaSortKey": 0,
        },
    )
    write(
        "RequestGroupMeta",
        {"_id": "fldm_1", "parentId": "fld_1", "collapsed": True},
    )
    write(
        "Request",
        *(
            {
                "_id": f"req_{i}",
                "parentId": "fld_1",
                "name": name,
                "method": method,
                "url": API + path,
                "body": {},
                "parameters": [],
                "headers": [],
                "authentication": {},
                "metaSortKey": i,
            }
            for i, (name, method, path) in enumerate(REQUESTS)
        ),
    )


class Element:
    def __init__(self, page, text, selector):
        self.page, self.text, self.selector = page, text, selector

    def bounding_box(self):
        # innermost visible element with this text
        expression = """
            (() => { const e = [...document.querySelectorAll(%s)].filter(e =>
                (e.innerText || '').trim() === %s && e.getClientRects().length).pop();
              if (!e) return null;
              const r = e.getBoundingClientRect();
              return {x: r.x, y: r.y, width: r.width, height: r.height}; })()
        """ % (json.dumps(self.selector), json.dumps(self.text))
        for _ in range(50):
            box = self.page.evaluate(expression)
            if box:
                return box
            time.sleep(0.2)
        raise RuntimeError(f"not found: {self.text}")


class Page:
    """Same interface as that of Playwright, which doesn't support this Electron."""

    def __init__(self, ws):
        self.ws = ws
        self.last_id = 0
        self.mouse = self

    def send(self, method, **params):
        self.last_id += 1
        self.ws.send(
            json.dumps({"id": self.last_id, "method": method, "params": params})
        )
        while True:
            message = json.loads(self.ws.recv(timeout=30))
            if message.get("id") == self.last_id:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message["result"]

    def evaluate(self, expression):
        result = self.send(
            "Runtime.evaluate", expression=expression, returnByValue=True
        )
        return result["result"].get("value")

    def screenshot(self):
        return base64.b64decode(self.send("Page.captureScreenshot")["data"])

    def move(self, x, y):
        self.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)

    def click(self, x, y):
        for event in ("mousePressed", "mouseReleased"):
            self.send(
                "Input.dispatchMouseEvent",
                type=event,
                x=x,
                y=y,
                button="left",
                clickCount=1,
            )

    def find(self, text, selector="*"):
        return Element(self, text, selector)


def open_page():
    for _ in range(60):
        time.sleep(1)
        try:
            targets = json.load(urlopen(f"http://127.0.0.1:{DEBUG_PORT}/json"))
        except OSError:
            continue
        pages = [t for t in targets if t["type"] == "page"]
        if pages:
            time.sleep(10)
            return pages[0]["webSocketDebuggerUrl"]
    raise RuntimeError("Insomnia did not start")


def record(page, path):
    # go to collection
    setup = Recorder(page)
    setup.click(page.find("Insomnia"))
    time.sleep(2)
    setup.click(page.find("Departure"))
    time.sleep(2)

    # add pointer
    page.evaluate(POINTER)
    recorder = Recorder(page)
    recorder.wait(1)
    recorder.click(page.find("departure board"))
    recorder.wait(1.2)
    for name in ("tfl tube stations", "tfl tube next"):
        recorder.click(page.find(name))
        recorder.wait(1)
        recorder.click(page.find("Send", "button"))
        recorder.wait(0.5)
        while page.evaluate("document.body.innerText.includes('Cancel Request')"):
            recorder.shoot()
        recorder.wait(2.5)
    recorder.save(path, 800)


def main():
    insomnia_exe, output_dir = sys.argv[1], pathlib.Path(sys.argv[2])

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        write_data(pathlib.Path(directory))
        process = subprocess.Popen(
            [insomnia_exe, f"--remote-debugging-port={DEBUG_PORT}"],
            env={
                **os.environ,
                "INSOMNIA_DATA_PATH": directory,
                "INSOMNIA_DISABLE_AUTOMATIC_UPDATES": "true",
                "INSOMNIA_API_URL": "http://127.0.0.1:9",  # stay offline
            },
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            with connect(open_page(), max_size=None) as ws:
                page = Page(ws)
                try:
                    record(page, output_dir / "insomnia-departure-lu.gif")
                except Exception:
                    (output_dir / "insomnia-error.png").write_bytes(page.screenshot())
                    raise
        finally:
            if os.name == "nt":  # including child processes
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                    capture_output=True,
                    check=False,
                )
            else:
                process.kill()


if __name__ == "__main__":
    main()
