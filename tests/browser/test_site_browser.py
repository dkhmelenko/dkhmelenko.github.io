"""Render the built site at desktop/phone widths and save review screenshots."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SITE = Path(os.environ.get('SITE_OUTPUT', ROOT / '_site')).resolve()
SCREENSHOTS = Path(os.environ.get('BROWSER_RESULTS', ROOT / 'test-results/browser')).resolve()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class SiteBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (SITE / 'index.html').is_file():
            raise RuntimeError('Build Jekyll before running browser checks: ' + str(SITE))
        SCREENSHOTS.mkdir(parents=True, exist_ok=True)
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(SITE)))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.server.server_port)
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        records = json.loads((ROOT / '_data/articles.json').read_text())
        cls.articles = sorted(records, key=lambda record: record['date'], reverse=True)
        cls.last_page = max([1] + [int(path.parent.name)
                            for path in (SITE / 'articles/page').glob('*/index.html')
                            if path.parent.name.isdigit()])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def context(self, width):
        context = self.browser.new_context(viewport={'width': width, 'height': 960},
                                           reduced_motion='reduce')
        # Test our own static assets; YouTube/CDN availability is outside this check.
        context.route('**/*', lambda route: route.continue_()
                      if route.request.url.startswith(self.base + '/')
                      else route.fulfill(status=204, body=''))
        return context

    def test_public_pages_render_at_desktop_and_phone_widths(self):
        paths = ['/', '/about/', '/talks/', '/talks/pycon-italia-2026/',
                 '/articles/', '/products/', '/services/', '/contact/']
        if self.last_page > 1:
            paths += ['/articles/page/2/', '/articles/page/{}/'.format(self.last_page)]
        for width in (1440, 390):
            with self.context(width) as context:
                for path in dict.fromkeys(paths):
                    with self.subTest(width=width, path=path):
                        page = context.new_page()
                        errors = []
                        page.on('pageerror', lambda error: errors.append(str(error)))
                        page.on('response', lambda response: errors.append(
                            '{} {}'.format(response.status, response.url))
                            if response.url.startswith(self.base + '/') and response.status >= 400 else None)
                        page.on('requestfailed', lambda request: errors.append(request.url)
                                if request.url.startswith(self.base + '/') else None)
                        try:
                            response = page.goto(self.base + path, wait_until='networkidle')
                            self.assertIsNotNone(response)
                            self.assertEqual(response.status, 200)
                            self.assertEqual(page.locator('main h1').count(), 1)
                            self.assertTrue(page.locator('main h1').is_visible())
                            page.locator('img').evaluate_all("images => images.forEach(image => image.loading = 'eager')")
                            page.wait_for_function("Array.from(document.images).every(image => image.complete)")
                            broken_images = page.locator('img').evaluate_all(
                                "images => images.filter(image => !image.naturalWidth).map(image => image.src)")
                            self.assertEqual(broken_images, [])
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width + 1)
                            overflowing = page.locator('main, .article-entry, .product-card').evaluate_all(
                                "elements => elements.filter(el => el.scrollWidth > el.clientWidth + 1)"
                                ".map(el => el.className || el.tagName)")
                            self.assertEqual(overflowing, [])
                            self.assertEqual(errors, [])
                        finally:
                            name = (path.strip('/').replace('/', '-') or 'home') + '-{}.png'.format(width)
                            page.screenshot(path=str(SCREENSHOTS / name), full_page=True)
                            page.close()

    def test_article_pagination_and_page_one_alias(self):
        for width in (1440, 390):
            with self.subTest(width=width), self.context(width) as context:
                page = context.new_page()
                page.goto(self.base + '/articles/page/1/', wait_until='networkidle')
                self.assertEqual(urlsplit(page.url).path, '/articles/')
                self.assertEqual(page.locator('main h1').inner_text(), 'Articles')
                if self.articles:
                    self.assertEqual(page.locator('.article-entry h2 a').first.inner_text(), self.articles[0]['title'])
                if self.last_page > 1:
                    first_page_count = page.locator('.article-entry').count()
                    page.locator('.article-pagination a[rel="next"]').click()
                    page.wait_for_url(self.base + '/articles/page/2/')
                    self.assertEqual(page.locator('main h1').inner_text(), 'Articles')
                    self.assertEqual(page.locator('.article-entry h2 a').first.inner_text(), self.articles[first_page_count]['title'])
                    page.locator('.article-pagination a[rel="prev"]').click()
                    page.wait_for_url(self.base + '/articles/')
                page.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
