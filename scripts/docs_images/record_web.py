"""
Record the images of the web front end and of the API documentation, using Chrome.

    python record_web.py URL OUTPUT_DIR

URL is that of a departure-web server that serves the front end, with a board server
running. Requires Playwright (and Chrome), and ffmpeg.
"""

import pathlib
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

FPS = 10

# headless browsers don't render the mouse pointer
POINTER = """
const pointer = document.createElement('div');
pointer.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M4 2v18l5-5 3 7 3-1-3-7h7z" fill="#000" stroke="#fff" stroke-width="1.5"/></svg>';
pointer.style.cssText = 'position:fixed;z-index:99999;pointer-events:none;left:600px;top:560px';
document.body.appendChild(pointer);
document.addEventListener('mousemove', e => {
  pointer.style.left = (e.clientX - 4) + 'px'; pointer.style.top = (e.clientY - 2) + 'px';
}, true);
"""


class Recorder:
    """Takes screenshots between actions."""

    def __init__(self, page):
        self.page = page
        self.frames = []  # (timestamp, PNG)
        self.position = (600, 560)

    def shoot(self):
        self.frames.append((time.monotonic(), self.page.screenshot()))

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.shoot()

    def move_to(self, locator):
        box = locator.bounding_box()
        target = (box["x"] + min(box["width"] / 2, 120), box["y"] + box["height"] / 2)
        x, y = self.position
        for i in range(1, 9):
            self.page.mouse.move(
                x + (target[0] - x) * i / 8, y + (target[1] - y) * i / 8
            )
            self.shoot()
        self.position = target

    def click(self, locator):
        self.move_to(locator)
        self.wait(0.3)
        self.page.mouse.click(*self.position)
        self.shoot()

    def type(self, text):
        for character in text:
            self.page.keyboard.type(character)
            self.wait(0.15)

    def save(self, path, width):
        with tempfile.TemporaryDirectory() as directory:
            listing = []
            for i, (timestamp, png) in enumerate(self.frames):
                frame = pathlib.Path(directory) / f"{i:05}.png"
                frame.write_bytes(png)
                if i + 1 < len(self.frames):
                    duration = self.frames[i + 1][0] - timestamp
                else:
                    duration = 1.5
                listing.append(f"file '{frame.as_posix()}'")
                listing.append(f"duration {duration:.3f}")
            list_path = pathlib.Path(directory) / "list.txt"
            list_path.write_text("\n".join(listing))
            subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(list_path), "-vf",
                    f"fps={FPS},scale={width}:-1:flags=lanczos,split[a][b];"
                    "[a]palettegen=max_colors=128:stats_mode=diff[p];"
                    "[b][p]paletteuse=dither=none:diff_mode=rectangle",
                    str(path),
                ],
                check=True,
            )


def record_front_end(browser, url, path):
    page = browser.new_page(
        viewport={"width": 1120, "height": 712}, color_scheme="light"
    )
    page.goto(url)
    page.wait_for_load_state("networkidle")
    page.evaluate(POINTER)

    recorder = Recorder(page)
    recorder.wait(1.2)
    recorder.click(page.locator(".op-card", has_text="SNCF"))
    recorder.wait(0.8)
    recorder.click(page.locator(".searchbox input"))
    recorder.type("montpar")
    page.locator(".result").first.wait_for()
    recorder.wait(1)
    recorder.click(page.locator(".result", has_text="87391003"))
    page.locator(".toast.good").wait_for()
    recorder.wait(4)
    recorder.save(path, 800)
    page.request.post(f"{url}/stop-client")
    page.close()


def record_api_doc(browser, url, path):
    page = browser.new_page(
        viewport={"width": 1920, "height": 972}, color_scheme="light"
    )
    page.goto(f"{url}/docs")
    page.locator(".opblock").first.wait_for()
    page.screenshot(path=path)
    page.close()


def main():
    url, output_dir = sys.argv[1].rstrip("/"), pathlib.Path(sys.argv[2])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        record_front_end(
            browser, url, output_dir / "departure-web-sncf-montparnasse.gif"
        )
        record_api_doc(browser, url, output_dir / "departure-web-fastapi-doc.png")
        browser.close()


if __name__ == "__main__":
    main()
