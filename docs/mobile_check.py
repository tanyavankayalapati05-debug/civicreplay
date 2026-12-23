"""Check the restored dashboard in Chrome, including offline navigation."""
from playwright.sync_api import sync_playwright

ROOT = 'http://127.0.0.1:8001/dashboard/'


def check(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 844}, has_touch=True)
    page.set_default_timeout(12000)
    page.goto(ROOT, wait_until='domcontentloaded')
    page.wait_for_selector('#status-chart > *')
    assert page.locator('.cr-symbol').first.evaluate('e=>e.naturalWidth') == 180
    page.wait_for_function('navigator.serviceWorker.controller !== null')
    tabs = page.locator('#cr-tabs')
    if width > 760:
        assert not tabs.is_visible()
        page.close()
        return
    for name in ['Home', 'Requests', 'Changes', 'History', 'Insights', 'Map']:
        print(width, name)
        tabs.get_by_text(name, exact=True).tap()
        page.wait_for_selector('#cr-tabs [aria-current=page]:text-is("' + name + '")')
        if name == 'Requests':
            page.locator('#request-rows .history-link').first.tap()
            page.wait_for_selector('#history-dialog[open]')
            page.locator('#close-history').tap()
        if name == 'Insights':
            page.locator('#chicago').tap()
            page.wait_for_selector('#ledger:not([hidden])')
        page.wait_for_timeout(350)
        extent = page.evaluate('document.documentElement.scrollWidth')
        assert extent <= width + 1, (name, width, extent)
    page.context.set_offline(True)
    page.goto(ROOT)
    page.wait_for_selector('text=Try again')
    page.context.set_offline(False)
    page.get_by_role('button', name='Try again').tap()
    page.wait_for_selector('#status-chart > *')
    page.close()


with sync_playwright() as engine:
    chrome = engine.chromium.launch(channel='chrome', args=['--enable-unsafe-swiftshader'])
    for size in (360, 390, 1440):
        check(chrome, size)
    chrome.close()
