"""Optional end-to-end Chromium test (pip install playwright; playwright install chromium)."""
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
url = (root / "index.html").as_uri()
with sync_playwright() as p:
    binary = os.environ.get("CHROMIUM_PATH")
    browser = p.chromium.launch(**({"executable_path": binary} if binary else {}))
    for width in (1440, 390, 320):
        page = browser.new_page(viewport={"width": width, "height": 960}, accept_downloads=True)
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url) if req.url.startswith(("http:", "https:")) else None)
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(url)
        expect(page.locator("#play")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.locator("#ready")).to_have_text("1")
        expect(page.locator("#total")).to_have_text("3")
        if width == 1440 and os.environ.get("CUTRELAY_SCREENSHOT"):
            page.screenshot(path=os.environ["CUTRELAY_SCREENSHOT"], type="jpeg", quality=76, full_page=True)
        page.locator(".marker").nth(1).click()
        page.wait_for_function("Math.abs(document.querySelector('video').currentTime-8.3)<0.06")
        expect(page.locator("#title")).to_have_value("前后文怎么保留")
        page.locator("#approve").click()
        expect(page.locator("#ready")).to_have_text("2")
        page.locator("#inPoint").fill("13")
        page.locator("#outPoint").fill("12")
        page.locator("#saveEdit").click()
        expect(page.locator("#status")).to_have_class("error")
        expect(page.locator("#ready")).to_have_text("2")
        page.locator("#inPoint").fill("8.5")
        page.locator("#outPoint").fill("9")
        page.locator("#saveEdit").click()
        expect(page.locator("#ready")).to_have_text("1")
        page.locator("#preview").click()
        page.wait_for_function("document.querySelector('video').paused && document.querySelector('video').currentTime >= 9")
        with page.expect_download() as rendered:
            page.locator("#writeHandoff").click()
        handoff = Path(rendered.value.path()).read_text()
        assert "opening-hook" in handoff and "context-check" not in handoff
        with page.expect_download() as saved:
            page.locator("#save").click()
        data = json.loads(Path(saved.value.path()).read_text())
        assert data["clips"][1]["inMs"] == 8500 and data["clips"][1]["status"] == "pending"
        alternate = dict(data, source={**data["source"], "sha256": "a"*64})
        page.locator("#importFile").set_input_files({"name": "mismatch.json", "mimeType": "application/json",
                                                      "buffer": json.dumps(alternate).encode()})
        expect(page.locator("#play")).to_be_disabled()
        page.locator("#importFile").set_input_files(root / "examples" / "demo-plan.json")
        expect(page.locator("#play")).to_be_disabled()
        page.locator("#videoFile").set_input_files(root / "assets" / "demo.webm")
        expect(page.locator("#status")).to_contain_text("内容与当前清单一致")
        expect(page.locator("#play")).to_be_enabled()
        page.locator("#srtFile").set_input_files(root / "examples" / "demo.srt")
        expect(page.locator("#status")).to_contain_text("待审候选")
        assert int(page.locator("#total").text_content()) > 3
        assert not errors and not requests, (errors, requests)
        page.close()
    browser.close()
