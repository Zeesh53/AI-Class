"""Playwright test of the app on iPhone and Android screen sizes. Run: python tests/test_app.py"""
import functools, http.server, json, shutil, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
site = Path(tempfile.mkdtemp())
shutil.copytree(ROOT / "web", site, dirs_exist_ok=True)
(site / "videos").mkdir()
(site / "videos" / "t1.mp4").write_bytes(b"demo")
(site / "videos.json").write_text(json.dumps([{"id": "t1", "title": "<img src=x onerror=alert(1)>", "description": "d",
    "sources": ["https://example.com/a", "javascript:alert(1)"], "script": ["line"], "kind": "weekly", "pinned": "my comment", "seconds": 240}]))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
threading.Thread(target=server.serve_forever, daemon=True).start()

with sync_playwright() as p:
    browser = p.chromium.launch()
    for device in ("iPhone 13", "Pixel 7"):
        options = {k: v for k, v in p.devices[device].items() if k != "default_browser_type"}
        context = browser.new_context(**options, accept_downloads=True)
        page = context.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        expect(page.locator("article")).to_have_count(1)
        assert page.locator("article img").count() == 0, "titles must be shown as plain text"
        assert page.locator("article a[href^='javascript']").count() == 0
        expect(page.locator("article small")).to_contain_text("Weekly")
        expect(page.locator("article textarea")).to_have_value("my comment")
        button = page.get_by_role("button", name="Download video")
        expect(button).to_be_disabled()
        page.get_by_role("checkbox").check()
        expect(button).to_be_enabled()
        if device == "Pixel 7":
            with page.expect_download() as download:
                button.click()
            assert download.value.suggested_filename == "futurebyte-t1.mp4"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "sideways scroll"
        print("PASS", device)
        context.close()
    browser.close()
server.shutdown()
