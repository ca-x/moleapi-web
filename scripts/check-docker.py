"""After build, keep CNB_VERIFIED_VERSION unchanged: python scripts/check-docker.py X.Y.Z"""
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

version = sys.argv[1]
verified = os.getenv("CNB_VERIFIED_VERSION") == version
image = f"ghcr.io/ca-x/moleapi:{version}"
mirror = f"docker.cnb.cool/dot-me/ca-x/moleapi:{version}"
dist = Path(__file__).resolve().parents[1] / "dist"


def serve(route):
    url = urlsplit(route.request.url)
    if url.netloc != "localhost" or not url.path.startswith("/moleapi-web/"):
        return route.abort()
    file = dist / url.path.removeprefix("/moleapi-web/")
    if file.is_dir():
        file /= "index.html"
    return route.fulfill(path=file) if file.is_file() else route.abort()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    for lang in ("", "en/"):
        for width, theme in [(320, "light"), (1024, "dark")]:
            page = browser.new_page(viewport={"width": width, "height": 720}, color_scheme=theme,
                                    reduced_motion="reduce", permissions=["clipboard-write", "clipboard-read"])
            page.route("**/*", serve)
            if width == 1024:
                page.add_init_script("delete window.CommandEvent")
            page.goto("http://localhost/moleapi-web/" + lang)
            label = "CNB (China mirror)" if lang else "国内镜像 CNB"
            assert ("docker.cnb.cool" in page.content()) == verified
            assert (label in page.content()) == verified
            row = page.locator("#docker")
            expect(row).to_have_count(int(verified))
            for registry, ref in ([("GHCR", image), ("CNB", mirror)] if verified else []):
                code = page.locator("#pull-" + registry)
                row = page.locator(".pull").filter(has=code)
                expect(code).to_have_text("docker pull " + ref)
                button = row.get_by_role("button", name="Copy" if lang else "复制")
                button.press("Enter")
                expect(row.get_by_role("status")).to_have_text("Copied" if lang else "已复制")
                assert page.evaluate("navigator.clipboard.readText()") == code.text_content()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true})")
                button.press("Space")
                expect(row.get_by_role("status")).to_have_text("Copy manually" if lang else "请手动复制")
                assert page.evaluate("getSelection().toString()") == code.text_content()
                page.evaluate("delete navigator.clipboard")
            page.close()
    browser.close()
