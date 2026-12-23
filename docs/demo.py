"""Exercise the deployed dashboard in clean Chrome sessions and save README images."""
from pathlib import Path
from time import monotonic
from playwright.sync_api import sync_playwright

ROOT = "https://civicreplay.onrender.com/dashboard/"
OUT = Path(__file__).parent / "screens"
OUT.mkdir(exist_ok=True)


def capture(page, name):
    width = page.evaluate('document.documentElement.scrollWidth')
    print(name, width, page.viewport_size, flush=True)
    page.screenshot(path=OUT / (name + '.jpg'), type='jpeg', quality=90)
    if width > page.viewport_size['width'] + 1:
        print('::warning::Horizontal overflow on ' + name)


def visit(page, url, ready):
    started = monotonic()
    page.goto(ROOT + url, wait_until="domcontentloaded", timeout=130000)
    page.locator(ready).first.wait_for(timeout=60000)
    page.evaluate("document.fonts.ready")
    print(url, 'ready after', round(monotonic() - started, 2), 'seconds')


def run(browser, width, height):
    page = browser.new_page(viewport=dict(width=width, height=height), timezone_id='America/Chicago')
    tag = 'phone' if width < 500 else 'desktop'
    visit(page, '', '#overview-view:not([hidden]) #status-chart > *')
    page.wait_for_timeout(1600)
    capture(page, tag + '-overview')
    page.click('a[data-view="requests"]')
    page.locator('#request-rows .history-link').first.wait_for()
    capture(page, tag + '-requests')
    visit(page, 'insights.html', '#ledger:not([hidden])')
    page.click('#chicago')
    page.locator('#ledger:not([hidden])').wait_for()
    page.select_option('#span', '1')
    page.wait_for_timeout(1400)
    capture(page, tag + '-insights')
    page.locator('#ledger').evaluate("el=>el.scrollIntoView({block:'center'})")
    page.wait_for_timeout(650)
    capture(page, tag + '-range')
    print(page.locator('#totals').inner_text())
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader'])
        run(browser, 1440, 1000)
        run(browser, 390, 844)
        browser.close()
