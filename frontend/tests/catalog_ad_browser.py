"""Opt-in browser acceptance test. Requires Python Playwright and Chromium.

External traffic (including any real ad request) is blocked. The AdSense script
and all product/API data are supplied by this test on a localhost Vite server.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import time
from contextlib import contextmanager
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


FRONTEND = Path(__file__).resolve().parent.parent
PRODUCTS = [
    {"id": n, "name": f"Test phone {n}", "brand": "Example", "category": "phones",
     "ram_gb": 8, "price_egp": 4000 + n, "price_status": "verified", "stock_status": "in_stock"}
    for n in range(1, 9)
]
AD_SCRIPT = "**/pagead/js/adsbygoogle.js?*"


@contextmanager
def vite(enabled):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {
        **os.environ,
        "VITE_API_URL": "",
        "ADSENSE_VERIFICATION_PUBLISHER_ID": "",
        "VITE_ADSENSE_ENABLED": "true" if enabled else "false",
        "VITE_ADSENSE_CLIENT_ID": "ca-pub-1234567890123456" if enabled else "",
        "VITE_ADSENSE_SLOT_ID": "1234567890" if enabled else "",
    }
    server = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1",
         "--port", str(port), "--strictPort"],
        cwd=FRONTEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        url = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                with urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Vite did not start")
        yield url
    finally:
        server.terminate()
        server.wait(timeout=10)


def visit(browser, url, language, theme, result, mobile=True):
    context = browser.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1350, "height": 900},
                                  is_mobile=mobile, has_touch=mobile)
    try:
        context.add_init_script(
            f"localStorage.setItem('souqsmart:language', {json.dumps(json.dumps(language))});"
            f"localStorage.setItem('souqsmart:theme', {json.dumps(json.dumps(theme))});"
        )
        context.route("https://**/*", lambda route: route.abort())
        context.route("**/api/v1/products", lambda route: route.fulfill(json=PRODUCTS))
        context.route("**/api/v1/auth/me", lambda route: route.fulfill(status=401, json={}))
        loads = []

        def ad_script(route):
            loads.append(route.request.url)
            if result == "error":
                return route.abort()
            script = f"""
                window.adsbygoogle = {{push() {{
                    const el = document.querySelector('ins.adsbygoogle');
                    if ({json.dumps(result)} === 'filled') {{
                      const creative = document.createElement('div');
                      creative.style.height = '90px';
                      creative.textContent = 'Local fixture only';
                      el.append(creative);
                    }}
                    el.setAttribute('data-ad-status', {json.dumps(result)});
                }}}};
            """
            route.fulfill(status=200, content_type="application/javascript", body=script)

        context.route(AD_SCRIPT, ad_script)
        page = context.new_page()
        page.goto(url)
        expect(page.locator(".product-card")).to_have_count(8)
        if result == "filled":
            expect(page.locator(".catalog-ad-label")).to_have_text("Advertisements" if language == "en" else "إعلان")
            assert page.locator(".catalog-ad").count() == 1 and len(loads) == 1
            assert page.locator(".catalog-ad").evaluate(
                "ad => ad.previousElementSibling.querySelectorAll('article').length === 4 && "
                "ad.nextElementSibling.querySelectorAll('article').length === 4"
            )
            expect(page.locator("html")).to_have_attribute("dir", "rtl" if language == "ar" else "ltr")
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
            # Comparison is a distinct UI region and should not contain the ad.
            compare_buttons = page.locator(".product-card button.product-action").filter(
                has_text="Compare specs" if language == "en" else "قارن المواصفات"
            )
            compare_buttons.first.click()
            compare_buttons.first.click()
            expect(page.locator(".catalog-compare-panel table")).to_be_visible()
            expect(page.locator(".catalog-compare-panel .catalog-ad")).to_have_count(0)
            assert page.locator(".catalog-ad").count() == 1
            page.goto(url + "/#/chat")
            expect(page.locator(".catalog-ad")).to_have_count(0)
        else:
            if result != "disabled":
                page.wait_for_function("!document.querySelector('.catalog-ad')")
                assert len(loads) == 1
            expect(page.locator(".catalog-ad")).to_have_count(0)
            if result == "disabled":
                assert loads == [] and page.locator("script[src*='adsbygoogle']").count() == 0
            expect(page.locator(".home-product-grid .product-card")).to_have_count(8)
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        path = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        browser = p.chromium.launch(**({"executable_path": path} if path else {}), args=["--no-sandbox"])
        with vite(False) as url:
            visit(browser, url, "ar", "light", "disabled")
        with vite(True) as url:
            for language, theme, mobile in [("ar", "dark", True), ("en", "light", True), ("en", "dark", False)]:
                visit(browser, url, language, theme, "filled", mobile)
            visit(browser, url, "ar", "light", "unfilled")
            visit(browser, url, "en", "light", "error")
        print("Catalog ad: disabled/filled/unfilled/blocked, Arabic/English, mobile/desktop and light/dark passed")
