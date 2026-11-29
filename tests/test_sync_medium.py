"""Behavioral tests for the dependency-free, durable Medium metadata importer."""
import contextlib
import io
from http.client import IncompleteRead
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'sync_medium.py'
spec = importlib.util.spec_from_file_location('sync_medium', SCRIPT)
medium = importlib.util.module_from_spec(spec)
spec.loader.exec_module(medium)


def item(url='https://medium.com/@author/new-story-abc123?source=rss&utm_source=feed#top',
         title='New &amp; useful', description='<p>Useful <strong>engineering</strong>.</p>',
         date='Wed, 18 Nov 2026 10:00:00 GMT'):
    return '''<item><title>{}</title><link>{}</link><guid isPermaLink="false">story-abc123</guid>
    <pubDate>{}</pubDate><content:encoded><![CDATA[{}]]></content:encoded></item>'''.format(
        title, url.replace('&', '&amp;'), date, description)


def feed(*items):
    return ('<?xml version="1.0"?><rss version="2.0" '
            'xmlns:content="http://purl.org/rss/1.0/modules/content/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<channel><title>Author</title>{}</channel></rss>'.format(''.join(items))).encode()


@contextlib.contextmanager
def server(body, status=200):
    # Stub only the external byte transport; parsing, merge, validation and disk
    # replacement remain real. Socket binding is unavailable in the sandbox.
    error = HTTPError('https://medium.com/feed/@author', status, 'unavailable', {}, None)
    with patch.object(medium, 'urlopen', create=True,
                      side_effect=error if status != 200 else lambda *args, **kwargs: io.BytesIO(body)):
        yield 'https://medium.com/feed/@author'


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        quiet = contextlib.redirect_stderr(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.data = Path(self.temp.name) / 'nested' / 'articles.json'

    def cache(self, **overrides):
        record = dict(id='curated-old', title='Curated title', date='2020-01-02',
                      url='https://medium.com/@author/older-def456', excerpt='Curated excerpt',
                      publication='A publication')
        record.update(overrides)
        self.data.parent.mkdir(parents=True, exist_ok=True)
        self.data.write_text(json.dumps([record]), encoding='utf-8')
        return record

    def read(self):
        return json.loads(self.data.read_text(encoding='utf-8'))

    def test_imports_namespaced_rss_as_plain_metadata_and_is_idempotent(self):
        with server(feed(item(description='<p>Useful <strong>engineering</strong>.</p>'
                              '<img src="https://cdn.example.org/image.jpg">'))) as url:
            self.assertTrue(medium.sync(url, self.data))
            records = self.read()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]['title'], 'New & useful')
            self.assertEqual(records[0]['date'], '2026-11-18')
            self.assertEqual(records[0]['url'], 'https://medium.com/@author/new-story-abc123')
            self.assertEqual(records[0]['excerpt'], 'Useful engineering.')
            self.assertEqual(records[0]['image'], 'https://cdn.example.org/image.jpg')
            self.assertTrue(records[0]['id'])
            original = self.data.read_bytes()
            self.assertFalse(medium.sync(url, self.data))
            self.assertEqual(self.data.read_bytes(), original)

    def test_limited_feed_preserves_archive_and_curated_values(self):
        old = self.cache()
        old_feed = item(url=old['url'] + '?source=rss', title='RSS title', date='Thu, 02 Jan 2020 00:00:00 GMT')
        with server(feed(item(), old_feed)) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual(self.read()[1], old)
        with server(feed(item())) as url:
            self.assertFalse(medium.sync(url, self.data))
        self.assertEqual(self.read()[1], old)

    def test_pending_pr_articles_survive_leaving_rss_and_base_edits_win(self):
        old = self.cache()
        pending_article = dict(id='123456abcdef', title='Pending article', date='2026-11-20',
                               url='https://medium.com/@author/pending-123456abcdef',
                               excerpt='Pending preview', subtitle='Original subtitle')
        pending = self.data.parent / 'pending.json'
        pending.write_text(json.dumps([dict(old, title='Outdated title'), pending_article]))
        with server(feed(item())) as url:
            self.assertTrue(medium.sync(url, self.data, pending_path=pending))
            self.assertEqual(len(self.read()), 3)
            self.assertEqual(self.read()[0], pending_article)
            self.assertEqual(self.read()[-1], old)
            before = self.data.read_bytes()
            self.assertFalse(medium.sync(url, self.data, pending_path=pending))
            self.assertEqual(self.data.read_bytes(), before)

    def test_pending_pr_is_retained_when_rss_is_unavailable(self):
        old = self.cache()
        pending_article = dict(id='123456abcdef', title='Pending article', date='2026-11-20',
                               url='https://medium.com/@author/pending-123456abcdef',
                               excerpt='Pending preview')
        pending = self.data.parent / 'pending.json'
        pending.write_text(json.dumps([pending_article]))
        with patch.object(medium, '_fetch', side_effect=medium.FeedError('unavailable')):
            self.assertTrue(medium.sync('https://medium.com/feed/@author', self.data,
                                        pending_path=pending))
        self.assertEqual(self.read(), [pending_article, old])

    def test_pending_pr_does_not_restore_articles_removed_from_the_base_branch(self):
        kept = self.cache()
        removed = dict(kept, id='removed', title='Removed article',
                       url='https://medium.com/@author/removed-abcdef123456')
        added = dict(kept, id='added', title='Pending article', date='2026-11-20',
                     url='https://medium.com/@author/pending-123456abcdef')
        pending = self.data.parent / 'pending.json'
        baseline = self.data.parent / 'baseline.json'
        pending.write_text(json.dumps([kept, removed, added]))
        baseline.write_text(json.dumps([kept, removed]))
        with patch.object(medium, '_fetch', return_value=[kept]):
            self.assertTrue(medium.sync('https://medium.com/feed/@author', self.data,
                                        pending_path=pending, pending_base_path=baseline))
        self.assertEqual(self.read(), [added, kept])

    def test_invalid_pending_pr_data_fails_before_network_or_mutation(self):
        self.cache()
        before = self.data.read_bytes()
        pending = self.data.parent / 'pending.json'
        pending.write_text('{invalid JSON')
        with patch.object(medium, '_fetch') as fetch:
            with self.assertRaises(ValueError):
                medium.sync('https://medium.com/feed/@author', self.data, pending_path=pending)
        fetch.assert_not_called()
        self.assertEqual(self.data.read_bytes(), before)

    def test_deduplicates_tracking_variants_but_preserves_meaningful_query_ids(self):
        with server(feed(item(), item(url='https://www.medium.com/@author/new-story-abc123?ref=home'),
                         item(url='https://medium.com/p/abc123?p=meaningful&utm_medium=rss'))) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual([r['url'] for r in self.read()], [
            'https://medium.com/@author/new-story-abc123', 'https://medium.com/p/abc123?p=meaningful'])

    def test_matches_medium_story_ids_across_known_publication_domains(self):
        old = self.cache(url='https://levelup.gitconnected.com/curated-story-012345abcdef')
        with server(feed(item(url='https://medium.com/@author/new-slug-012345abcdef?source=rss'),
                         item(url='https://levelup.gitconnected.com/different-story-123456abcdef'))) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual(len(self.read()), 2)
        self.assertEqual(self.read()[1], old)
        self.assertEqual(self.read()[0]['url'],
                         'https://levelup.gitconnected.com/different-story-123456abcdef')

    def test_older_eleven_character_story_ids_preserve_saved_subtitles(self):
        old = self.cache(url='https://medium.com/@author/original-title-c1569fbd7e6',
                         subtitle='The original Medium subtitle')
        with server(feed(item(url='https://levelup.gitconnected.com/new-title-c1569fbd7e6'),
                         item(url='https://medium.com/@author/new-story-123456abcdef'))) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual(len(self.read()), 2)
        self.assertEqual(self.read()[1], old)
        self.assertEqual(medium._identity(old['url']), 'c1569fbd7e6')

    def test_failed_atomic_replace_preserves_existing_file_and_cleans_temporary(self):
        self.cache()
        original = self.data.read_bytes()
        with server(feed(item())) as url, patch.object(medium.os, 'replace', side_effect=OSError('disk failed')):
            with self.assertRaises(OSError):
                medium.sync(url, self.data)
        self.assertEqual(self.data.read_bytes(), original)
        self.assertEqual(list(self.data.parent.iterdir()), [self.data])

    def test_oversized_and_entity_feeds_are_rejected_without_cache(self):
        for body in (b'x' * (5 * 1024 * 1024 + 1),
                     b'<!DOCTYPE rss [<!ENTITY bomb "expanded">]><rss><channel/></rss>',
                     feed(item(title='&bomb;')).replace(b'<rss ', b'<!DOCTYPE rss [<!ENTITY bomb "expanded">]><rss ', 1).decode().encode('utf-16')):
            with self.subTest(size=len(body)), server(body) as url:
                with self.assertRaises(medium.FeedError):
                    medium.sync(url, self.data)
        self.assertFalse(self.data.exists())

    def test_sanitizes_active_markup_and_ignores_unsafe_links_and_images(self):
        content = '<script>alert(1)</script><style>hidden</style><p>Hello <a href="javascript:x">world</a>.</p><img src="javascript:alert(1)">'
        with server(feed(item(title='&lt;b&gt;Title&lt;/b&gt;', description=content),
                         item(url='javascript:alert(1)'), item(url='https://medium.com.evil.test/story'),
                         item(url='https://user:pass@medium.com/story'), item(url='http://medium.com/story'))) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual(len(self.read()), 1)
        self.assertEqual(self.read()[0]['title'], 'Title')
        self.assertEqual(self.read()[0]['excerpt'], 'Hello world.')
        self.assertNotIn('image', self.read()[0])

    def test_malformed_empty_and_invalid_item_feeds_keep_valid_cache(self):
        self.cache()
        before = self.data.read_bytes()
        for body in (b'not xml', feed(), b'<html><body>Blocked</body></html>',
                     b'<?xml version="1.0" encoding="unknown-charset"?><rss/>',
                     feed(item(date='bad date')), feed(item(url='javascript:x'))):
            with self.subTest(body=body), server(body) as url:
                self.assertFalse(medium.sync(url, self.data))
                self.assertEqual(self.data.read_bytes(), before)

    def test_html_parser_errors_keep_valid_cache(self):
        self.cache()
        original = self.data.read_bytes()
        malformed = '<![foo]>Readable'
        original_feed = medium._Text.feed
        # Newer Python versions accept this as a bogus comment. Inject each
        # supported parser error to test our fallback, not stdlib strictness.
        for error in (AssertionError, NotImplementedError):
            def reject_malformed(parser, value):
                if value == malformed:
                    raise error('Malformed declaration')
                return original_feed(parser, value)

            with self.subTest(error=error.__name__), \
                    patch.object(medium._Text, 'feed', reject_malformed), \
                    server(feed(item(description=malformed))) as url:
                self.assertFalse(medium.sync(url, self.data))
                self.assertEqual(self.data.read_bytes(), original)

    def test_preview_omits_medium_rss_call_to_action(self):
        description = ('<p>A useful introduction.</p><p><a href="https://medium.com/">'
                       'Continue reading on Level Up Coding »</a></p>')
        with server(feed(item(url='https://levelup.gitconnected.com/story-012345abcdef',
                              description=description))) as url:
            self.assertTrue(medium.sync(url, self.data))
        self.assertEqual(self.read()[0]['excerpt'], 'A useful introduction.')
        self.assertEqual(self.read()[0]['publication'], 'Level Up Coding')

    def test_failed_fetch_keeps_valid_cache(self):
        self.cache()
        before = self.data.read_bytes()
        with server(b'unavailable', status=503) as url:
            self.assertFalse(medium.sync(url, self.data))
        self.assertEqual(self.data.read_bytes(), before)

    def test_truncated_http_response_keeps_valid_cache(self):
        self.cache()
        original = self.data.read_bytes()
        with patch.object(medium, 'urlopen', side_effect=IncompleteRead(b'partial', 100)):
            self.assertFalse(medium.sync('https://medium.com/feed/@author', self.data))
        self.assertEqual(self.data.read_bytes(), original)

    def test_remote_failure_without_valid_cache_raises(self):
        for body in (b'not xml', feed()):
            with self.subTest(body=body), server(body) as url:
                with self.assertRaises(medium.FeedError):
                    medium.sync(url, self.data)
        self.assertFalse(self.data.exists())

    def test_long_previews_remain_valid_for_repeated_imports(self):
        with server(feed(item(title='T' * 299 + ' long title',
                              description='E' * 399 + ' long excerpt'))) as url:
            self.assertTrue(medium.sync(url, self.data))
            self.assertLessEqual(len(self.read()[0]['title']), 300)
            self.assertLessEqual(len(self.read()[0]['excerpt']), 400)
            self.assertFalse(medium.sync(url, self.data))

    def test_entity_encoded_html_is_plain_and_remains_a_valid_cache(self):
        title = '&amp;lt;script&amp;gt;alert(1)&amp;lt;/script&amp;gt;Safe'
        content = '&lt;script&gt;alert(2)&lt;/script&gt;&lt;p&gt;Readable&lt;/p&gt;'
        with server(feed(item(title=title, description=content))) as url:
            self.assertTrue(medium.sync(url, self.data))
            self.assertEqual(self.read()[0]['title'], 'Safe')
            self.assertEqual(self.read()[0]['excerpt'], 'Readable')
            self.assertFalse(medium.sync(url, self.data))

    def test_invalid_json_and_unsafe_cache_fields_fail_fast(self):
        self.data.parent.mkdir(parents=True, exist_ok=True)
        self.data.write_text('{', encoding='utf-8')
        with self.assertRaises(ValueError):
            medium.sync('https://medium.com/feed/@author', self.data)
        for overrides in (dict(title='<script>x</script>'), dict(image='data:image/svg+xml,x'),
                          dict(url='https://evil.test/story'), dict(date='2026-02-30')):
            self.cache(**overrides)
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                medium.sync('https://medium.com/feed/@author', self.data)

    def test_invalid_cache_fails_before_network_or_mutation(self):
        for value in ({}, [], [{'title': 'Incomplete'}], [dict(id='x', title='x', date='bad', url='javascript:x', excerpt='x')]):
            self.data.parent.mkdir(parents=True, exist_ok=True)
            self.data.write_text(json.dumps(value), encoding='utf-8')
            before = self.data.read_bytes()
            with self.subTest(value=value), patch.object(medium, 'urlopen', create=True, side_effect=AssertionError('network touched')):
                with self.assertRaises(ValueError):
                    medium.sync('https://medium.com/feed/@author', self.data)
                self.assertEqual(self.data.read_bytes(), before)

    def test_requested_timeout_is_applied_and_timeout_keeps_cache(self):
        self.cache()
        original = self.data.read_bytes()
        def timeout_transport(request, *, timeout):
            self.assertEqual(timeout, 0.25)
            raise TimeoutError('timed out')
        with patch.object(medium, 'urlopen', side_effect=timeout_transport):
            self.assertFalse(medium.sync('https://medium.com/feed/@author', self.data, timeout=0.25))
        self.assertEqual(self.data.read_bytes(), original)

    def test_programmer_errors_are_not_swallowed(self):
        self.cache()
        with patch.object(medium, 'urlopen', create=True, side_effect=RuntimeError('bug')):
            with self.assertRaises(RuntimeError):
                medium.sync('https://medium.com/feed/@author', self.data)

    def test_cli_failure_is_nonzero_without_cache_and_successful_with_cache(self):
        args = [sys.executable, str(SCRIPT), '--feed', 'http://127.0.0.1:1/feed',
                '--data', str(self.data), '--timeout', '0.1']
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.cache()
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
