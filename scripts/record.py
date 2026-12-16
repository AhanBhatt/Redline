"""Native browser captures on generated inputs. The preview is a GIF of screencast frames."""

import time
from io import BytesIO

from PIL import Image
from playwright.sync_api import expect


def record(browser, url, folder):
    folder.mkdir(exist_ok=True, parents=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(url)
    expect(page.locator(".state")).to_have_text("HOLD")
    expect(page.locator(".mark").first).to_be_visible()
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(600)

    def click(selector):
        page.locator(selector).click()

    def until(seconds):
        page.wait_for_timeout(max(0, seconds * 1000 - (time.monotonic() - start) * 1000))

    def select(key, decision):
        click("#switch")
        page.wait_for_timeout(700)
        click(f'[data-sample="{key}"]')
        expect(page.locator("#rail .state")).to_have_text(decision)

    def capture(frame):
        elapsed = int((time.monotonic() - start) * 10)
        if elapsed < 100:
            frames[elapsed] = frame["data"]

    frames = {}
    start = time.monotonic()
    with page.screencast.start(size={"width": 960, "height": 600}, quality=93, on_frame=capture):
        until(1.5)
        click("#H5")
        until(3.4)
        click("#H2")
        until(5)
        click("[data-tool=section]")
        until(7.3)
        click("#draft")
        until(10)
    images = []
    durations = []
    ticks = sorted(frames)
    for i, tick in enumerate(ticks):
        images.append(Image.open(BytesIO(frames[tick])))
        durations.append(((ticks + [100])[i + 1] - (tick if i else 0)) * 100)
    images[0].save(
        folder / "demo.gif", save_all=True, append_images=images[1:], loop=0, duration=durations
    )
    click("#close")
    click("[data-tool=reset]")
    page.wait_for_timeout(800)
    start = time.monotonic()
    with page.screencast.start(
        path=folder / "walkthrough.webm", size={"width": 1440, "height": 900}, quality=95
    ):
        until(3)
        click("[data-mode=A]")
        until(5)
        click("[data-mode=B]")
        until(7)
        page.locator("#scrub").fill("50")
        until(10)
        click("[data-mode=changes]")
        until(11)
        click("#H5")
        until(14)
        click("#H2")
        until(17)
        click("[data-tool=section]")
        until(21)
        click("[data-tool=reset]")
        until(23)
        click("#draft")
        until(25)
        page.locator("[name=actor]").press_sequentially("Demo reviewer", delay=55)
        page.locator("[name=reason]").press_sequentially(
            "Restore the unrequested change at H2.", delay=45
        )
        until(29)
        click("dialog [type=submit]")
        expect(page.locator("#receipt")).to_contain_text("delivered")
        until(31)
        select("C", "PASS")
        until(36)
        click("#evidence")
        until(40)
        click("#close")
        click("#draft")
        page.fill("[name=actor]", "Demo reviewer")
        page.fill("[name=reason]", "Only the 40 mm center bore changed.")
        until(44)
        click("dialog [type=submit]")
        expect(page.locator("#receipt")).to_contain_text("approve")
        until(46)
        click("#export")
        until(48)
        click("#close")
        select("unclear", "CLARIFY")
        until(53)
        click("#history")
        page.locator("details summary").first.click()
        until(57)
        click("#close")
        until(60)
    page.close()
