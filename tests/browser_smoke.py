"""Optional Chromium smoke test; run explicitly with Playwright installed.

CHROMIUM_PATH=/usr/bin/chromium python -m tests.browser_smoke
Only synthetic media and a disposable project directory are used.
"""
import os
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import app as cr
from tests.test_core import make_fixture, fake_model


def main():
    key = "c" * 32
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / key
        folder.mkdir()
        make_fixture(folder / "input.mp4")
        project = dict(id=key, title="Browser fixture", created=time.time(), stage="Queued",
                       clips=[], exports=[], done=False, width=1080, style="pop")
        with patch.object(cr, "root", root), patch.object(cr, "jobs", {key: project}), \
             patch.object(cr, "WhisperModel", return_value=fake_model()), patch.object(cr, "model", None):
            cr.process(key, "input.mp4", "", 15, 1, "center", "FFFFFF", 1080)
            assert project.get("error") is None, project.get("error")
            server = make_server("127.0.0.1", 0, cr.app, threaded=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with sync_playwright() as playwright:
                    options = {"headless": True}
                    if os.getenv("CHROMIUM_PATH"):
                        options["executable_path"] = os.environ["CHROMIUM_PATH"]
                    browser = playwright.chromium.launch(**options)
                    page = browser.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    page.get_by_role("button", name="Projects", exact=True).click()
                    page.locator("#library [data-open]").click()
                    page.locator("#screen video").wait_for()
                    page.wait_for_function("document.querySelector('#screen video').readyState >= 1")
                    first_word = page.get_by_role("textbox", name="Word 1", exact=True)
                    first_word.fill("Updated")
                    first_word.focus()
                    page.wait_for_function("document.querySelector('#screen .caption').textContent.includes('UPDATED')")
                    page.get_by_role("button", name="Save", exact=True).click()
                    page.wait_for_function("document.querySelector('#saved').textContent === 'Saved'")
                    page.get_by_role("button", name="Projects", exact=True).click()
                    # Cancel first, then confirm deletion using UI.
                    page.once("dialog", lambda dialog: dialog.dismiss())
                    page.locator("#library [data-delete]").click()
                    assert page.locator("#library [data-delete]").count() == 1
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.locator("#library [data-delete]").click()
                    page.locator("#library [data-delete]").wait_for(state="detached")
                    assert not folder.exists()
                    assert not errors, errors
                    browser.close()
            finally:
                server.shutdown()
                thread.join(5)
                server.server_close()
    print("PASS: browser unsaved caption refresh, save, delete cancel and confirm.")


if __name__ == "__main__":
    main()
