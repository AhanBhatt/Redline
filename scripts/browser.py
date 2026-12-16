"""Exercise the real browser, HTTP service and STEP subprocess in a temporary workspace."""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def exercise(browser, url, out):
    context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda msg: print(msg.type, msg.text) if msg.type in ("error", "warning") else None,
    )
    page.goto(url)

    def snap(name):
        page.wait_for_timeout(680)
        if out:
            page.screenshot(path=out / f"{name}.png", full_page=True)

    def click(selector):
        page.locator(selector).click()

    def sample(key):
        click("#part")
        click(f"[data-sample={key}]")

    expect(page.locator(".state")).to_have_text("HOLD")
    snap("overview")
    expect(page.locator("#solid")).to_be_visible()
    # Labels and the background can still render when the shader fails.
    # Read the actual preserved WebGL buffer and require shaded solid pixels.
    assert page.locator("#solid").evaluate(
        """canvas => {
          const gl = canvas.getContext('webgl2')
          if (!gl || gl.isContextLost()) return false
          const pixels = new Uint8Array(canvas.width * canvas.height * 4)
          gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels)
          const tones = new Set()
          let count = 0
          for (let i = 0; i < pixels.length; i += 4) {
            if (pixels[i + 3] < 200) continue
            count++
            tones.add(pixels[i])
          }
          return count > canvas.width * canvas.height / 20 && tones.size > 24
        }"""
    ), "WebGL did not draw a shaded part"
    page.set_viewport_size({"width": 390, "height": 844})
    snap("mobile")
    assert page.evaluate("document.body.scrollWidth") <= 390
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator("#solid").focus()
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Home")
    page.wait_for_timeout(500)
    bore_marker = page.get_by_role("button", name="Inspect H5", exact=True)
    bore_marker.focus()
    page.keyboard.press("Enter")
    expect(page.locator("mark")).to_contain_text("40 mm")
    snap("bore")
    expect(bore_marker).to_be_focused()
    click("#H2")
    click("[data-tool=section]")
    snap("section")
    click("[data-tool=reset]")
    click("[data-mode=A]")
    click("[data-mode=B]")
    page.locator("#scrub").fill("50")
    snap("wipe")
    click("[data-mode=changes]")
    click("#draft")
    expect(page.locator("[name=draft]")).to_have_value(re.compile(".*Restore H2", re.S))
    page.fill("[name=actor]", "Demo reviewer")
    page.fill("[name=reason]", "H2 must stay at 10 mm.")
    snap("draft")
    click("dialog [type=submit]")
    expect(page.locator("#receipt")).to_contain_text("delivered")
    sample("C")
    expect(page.locator(".state").first).to_have_text("PASS")
    snap("corrected")
    click("#export")
    with page.expect_download() as downloaded:
        click('[href$=".json"]')
    report = json.loads(downloaded.value.path().read_text(encoding="utf8"))
    assert report["case"]["revision"] == "C" and report["result"]["decision"] == "PASS"
    click("#close")
    click("#draft")
    page.fill("[name=actor]", "Demo reviewer")
    page.fill("[name=reason]", "All five holes verified.")
    click("dialog [type=submit]")
    expect(page.locator("#receipt")).to_contain_text("approve")
    click("#evidence")
    snap("evidence")
    click("#close")
    sample("unclear")
    expect(page.locator(".state").first).to_have_text("CLARIFY")
    snap("clarify")
    sample("flange")
    expect(page.locator(".state").first).to_have_text("PASS")
    snap("flange")
    sample("B")
    expect(page.locator(".state").first).to_have_text("HOLD")
    page.set_viewport_size({"width": 390, "height": 844})
    snap("historical")
    assert page.evaluate("document.body.scrollWidth") <= 390
    click("#new")
    snap("import")
    from api.geometry import make_step

    page.fill("[name=project]", "Custom bracket")
    page.fill("[name=note]", "Set H1 to 18 mm.")
    for key, d in [("original", 12), ("revised", 18)]:
        data = make_step(
            dict(
                width_mm=91,
                length_mm=62,
                thickness_mm=11,
                corner_radius_mm=4,
                holes=[dict(x_mm=-24, y_mm=12, diameter_mm=d)],
            )
        )
        page.locator(f"input[name={key}]").set_input_files(
            {"name": "part.step", "mimeType": "model/step", "buffer": data}
        )
    click("dialog [type=submit]")
    expect(page.locator(".state").first).to_have_text("PASS")
    expect(page.locator("#H1")).to_contain_text("Ø18")
    snap("upload")
    click("#method")
    click("summary")
    page.fill("input[name=evidence]", "H1")
    page.fill("textarea[name=manual]", "Set H1 to 19 mm.")
    click("dialog [type=submit]")
    expect(page.locator(".state").first).to_have_text("HOLD")
    click("#history")
    snap("history")
    click("#close")
    assert not errors, errors
    context.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    p.add_argument("--record", type=Path, help="Record the review workflow from a clean journal")
    args = p.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as home:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen(
            [sys.executable, "-m", "api", "serve", "--port", str(port)],
            env={
                **os.environ,
                "REDLINE_HOME": home,
                "REDLINE_MODE": "rules",
                "REDLINE_MOCK_FAILURES": "0",
            },
            stdout=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(url, timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
                if args.record:
                    from scripts.record import record

                    record(browser, url, args.record)
                else:
                    exercise(browser, url, args.out)
                browser.close()
            print("Browser journey passed.")
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
