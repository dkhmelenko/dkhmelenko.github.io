"""Exercise article archive pagination with real Jekyll builds and isolated data."""
import json
import os
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Archive(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.articles = []
        self.links = []
        self.canonicals = []
        self.current_pages = 0
        self.in_article = False
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'li' and attrs.get('class') == 'article-entry':
            self.in_article = True
        if tag == 'a':
            self.links.append(attrs.get('href'))
            if self.in_article:
                self.articles.append(attrs.get('href'))
                self.in_article = False
        if attrs.get('aria-current') == 'page':
            self.current_pages += 1
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.canonicals.append(attrs.get('href'))


class PaginationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name).resolve()
        (self.source / '_data').mkdir()
        (self.source / '_layouts').mkdir()
        shutil.copytree(ROOT / '_includes', self.source / '_includes')
        shutil.copyfile(ROOT / 'articles.html', self.source / 'articles.html')
        shutil.copyfile(ROOT / 'articles-page-one.html', self.source / 'articles-page-one.html')
        shutil.copyfile(ROOT / 'index.html', self.source / 'index.html')
        shutil.copyfile(ROOT / '_layouts/profile.html', self.source / '_layouts/profile.html')
        # A minimal layout exercises the real page metadata without theme assets.
        (self.source / '_layouts' / 'default.html').write_text(
            '<title>{{ page.title }}</title>'
            '<link rel="canonical" href="{{ page.url | absolute_url }}">{{ content }}')
        self.config = {
            'url': 'https://example.org', 'baseurl': '',
            'plugins_dir': str(ROOT / '_plugins'),
            'article_pagination': {'per_page': 10},
            'collections': {'talks': {'output': True}},
            'defaults': [{'scope': {'path': ''}, 'values': {'layout': 'default'}}],
            'exclude': ['_site'],
        }

    def build(self, count, baseurl='', same_date=False):
        self.config['baseurl'] = baseurl
        (self.source / '_config.yml').write_text(json.dumps(self.config))
        # Input order is deliberately oldest first; ties retain input order.
        records = [dict(id=str(i), title='Article {}'.format(i),
                        date='2026-01-01' if same_date else '2026-01-{:02d}'.format(i + 1),
                        url='https://medium.com/@author/article-{}'.format(i),
                        excerpt='A preview.') for i in range(count)]
        (self.source / '_data' / 'articles.json').write_text(json.dumps(records))
        result = subprocess.run(
            ['bundle', 'exec', 'jekyll', 'build', '--source', str(self.source),
             '--destination', str(self.source / '_site'), '--strict_front_matter'],
            cwd=self.source, env=dict(os.environ, BUNDLE_GEMFILE=str(ROOT / 'Gemfile')),
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return self.source / '_site', records

    def test_multiple_pages_have_every_article_once_in_descending_order(self):
        root, records = self.build(21)
        paths = [root / 'articles/index.html', root / 'articles/page/2/index.html',
                 root / 'articles/page/3/index.html']
        self.assertTrue(all(path.exists() for path in paths), 'Expected three static archive pages')
        pages = [Archive(path) for path in paths]
        self.assertEqual([len(page.articles) for page in pages], [10, 10, 1])
        self.assertEqual([url for page in pages for url in page.articles],
                         [record['url'] for record in reversed(records)])
        self.assertEqual(Archive(root / 'index.html').articles,
                         [record['url'] for record in reversed(records[-3:])])
        self.assertIn('/articles/page/2/', pages[0].links)
        self.assertNotIn('/articles/page/0/', pages[0].links)
        self.assertIn('/articles/', pages[1].links)
        self.assertIn('/articles/page/3/', pages[1].links)
        self.assertNotIn('/articles/page/4/', pages[2].links)
        self.assertTrue(all(page.current_pages == 1 for page in pages))
        first_page_alias = root / 'articles/page/1/index.html'
        self.assertTrue(first_page_alias.exists(), 'Page one alias must resolve')
        self.assertEqual(Archive(first_page_alias).canonicals, ['https://example.org/articles/'])
        self.assertIn('url=/articles/', first_page_alias.read_text())
        for path in paths:
            self.assertIn('<title>Articles</title>', path.read_text())
        self.assertEqual(pages[1].canonicals, ['https://example.org/articles/page/2/'])

    def test_exact_full_page_does_not_create_empty_next_page(self):
        root, records = self.build(10)
        page = Archive(root / 'articles/index.html')
        self.assertEqual(len(page.articles), len(records))
        self.assertFalse((root / 'articles/page/2').exists())
        self.assertNotIn('/articles/page/2/', page.links)

    def test_one_article_has_no_pagination(self):
        root, _ = self.build(1)
        page = Archive(root / 'articles/index.html')
        self.assertEqual(len(page.articles), 1)
        self.assertEqual(page.current_pages, 0)

    def test_empty_archive_renders_an_empty_state_without_pagination(self):
        root, _ = self.build(0)
        file = root / 'articles/index.html'
        page = Archive(file)
        self.assertEqual(page.articles, [])
        self.assertEqual(page.current_pages, 0)
        self.assertIn('No articles yet', file.read_text())

    def test_pagination_links_respect_baseurl(self):
        root, _ = self.build(11, baseurl='/preview')
        second = root / 'articles/page/2/index.html'
        self.assertTrue(second.exists(), 'Expected a second page')
        self.assertIn('/preview/articles/page/2/', Archive(root / 'articles/index.html').links)
        self.assertIn('/preview/articles/', Archive(second).links)
        self.assertEqual(Archive(second).canonicals, ['https://example.org/preview/articles/page/2/'])
        first_page_alias = root / 'articles/page/1/index.html'
        self.assertTrue(first_page_alias.exists(), 'Page one alias must respect baseurl')
        self.assertEqual(Archive(first_page_alias).canonicals, ['https://example.org/preview/articles/'])
        self.assertIn('url=/preview/articles/', first_page_alias.read_text())

    def test_equal_dates_keep_a_stable_order(self):
        root, records = self.build(11, same_date=True)
        second = root / 'articles/page/2/index.html'
        self.assertTrue(second.exists(), 'Expected a second page')
        urls = Archive(root / 'articles/index.html').articles + Archive(second).articles
        self.assertEqual(urls, [record['url'] for record in records])
        self.assertEqual(Archive(root / 'index.html').articles,
                         [record['url'] for record in records[:3]])

    def test_rebuilding_a_smaller_archive_removes_stale_pages(self):
        root, _ = self.build(21)
        stale = root / 'articles/page/3/index.html'
        self.assertTrue(stale.exists(), 'Expected a third page before shrinking the archive')
        self.build(1)
        self.assertFalse(stale.exists(), 'Jekyll must remove obsolete generated pages')


if __name__ == '__main__':
    unittest.main()
