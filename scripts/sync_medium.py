#!/usr/bin/env python3
"""Merge recent Medium RSS metadata into the durable article archive.

Requires Python 3.9+ and no third-party packages. Existing records win on URL
matches so editors can curate their copy; a limited RSS feed never prunes history.
"""
import argparse
from datetime import date, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.error import URLError
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

DEFAULT_FEED = 'https://medium.com/feed/@dkhmelenko'
MAX_FEED_BYTES = 5 * 1024 * 1024
TRACKING_KEYS = {'source', 'ref', 'referrer', 'gi'}
# Known Medium publication used by the site's historical archive.
PUBLICATION_HOSTS = {'levelup.gitconnected.com'}
CONTENT_NS = '{http://purl.org/rss/1.0/modules/content/}encoded'


class FeedError(Exception):
    """A remote response cannot provide usable article metadata."""


def _safe_https(value):
    if not isinstance(value, str) or not value:
        return None
    # urllib strips some controls before parsing; reject them before that happens.
    decoded = unquote(value)
    if any(c.isspace() or ord(c) < 32 or c in '<>"\\' for c in decoded):
        return None
    try:
        parts = urlsplit(value)
        if (parts.scheme.lower() != 'https' or not parts.hostname or
                parts.username is not None or parts.password is not None or
                (parts.port is not None and not 0 < parts.port < 65536)):
            return None
        host = parts.hostname.lower()
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', host):
            return None
        return parts
    except ValueError:
        return None


def _canonical_url(value):
    parts = _safe_https(value)
    if parts is None:
        return None
    host = parts.hostname.lower()
    if host != 'medium.com' and not host.endswith('.medium.com') and host not in PUBLICATION_HOSTS:
        return None
    if parts.port not in (None, 443) or not parts.path.strip('/'):
        return None
    if host == 'www.medium.com':
        host = 'medium.com'
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith('utm_') and key.lower() not in TRACKING_KEYS]
    return urlunsplit(('https', host, parts.path.rstrip('/'), urlencode(query), ''))


def _identity(url):
    canonical = _canonical_url(url)
    # Exported stories use 11- or 12-hex IDs, preserved across title/publication changes.
    # Keep the entire destination URL, including meaningful query parameters.
    match = re.search(r'(?:/|-)([0-9a-f]{11,12})$', urlsplit(canonical).path, re.IGNORECASE)
    return match.group(1).lower() if match else canonical


class _Text(HTMLParser):
    BLOCKED = {'script', 'style', 'iframe', 'object', 'template', 'noscript'}
    BREAKS = {'p', 'br', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'blockquote'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.blocked = []
        self.image = None

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCKED:
            self.blocked.append(tag)
        if self.blocked:
            return
        if tag in self.BREAKS:
            self.parts.append(' ')
        if tag == 'img' and self.image is None:
            candidate = dict(attrs).get('src')
            if _safe_https(candidate) is not None:
                self.image = candidate

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.blocked:
            del self.blocked[self.blocked.index(tag):]
        if not self.blocked and tag in self.BREAKS:
            self.parts.append(' ')

    def handle_data(self, value):
        if not self.blocked:
            self.parts.append(value)

    @property
    def text(self):
        return ' '.join(''.join(self.parts).split())


def _plain(value):
    image = None
    # Reparse decoded entities so encoded tags cannot survive as active-looking
    # markup, or make our own output invalid on the next synchronization.
    for _ in range(8):
        parser = _Text()
        try:
            parser.feed(value)
            parser.close()
        except (AssertionError, NotImplementedError) as exc:
            # HTMLParser rejects some malformed declarations even inside valid
            # RSS CDATA. Treat those as remote content errors, retaining cache.
            raise FeedError('Malformed article markup') from exc
        image = image or parser.image
        if parser.text == value:
            parser.image = image
            return parser
        value = parser.text
    raise FeedError('Excessively encoded article markup')


def _load_cache(path):
    if not path.exists():
        return []
    records = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(records, list) or not records:
        raise ValueError('Article cache must be a nonempty JSON array')
    for record in records:
        if not isinstance(record, dict):
            raise ValueError('Article cache records must be objects')
        for key in ('id', 'title', 'date', 'url', 'excerpt'):
            value = record.get(key)
            if not isinstance(value, str) or (key != 'excerpt' and not value.strip()):
                raise ValueError('Article cache requires string field: ' + key)
        try:
            parsed = date.fromisoformat(record['date'])
            if parsed.isoformat() != record['date']:
                raise ValueError('noncanonical date')
        except ValueError as exc:
            raise ValueError('Article cache dates must use YYYY-MM-DD') from exc
        if _canonical_url(record['url']) is None:
            raise ValueError('Article cache contains an unsafe Medium URL')
        for key in ('title', 'excerpt', 'publication'):
            if key in record:
                value = record[key]
                try:
                    valid = isinstance(value, str) and _plain(value).text == value
                except FeedError:
                    valid = False
                if not valid:
                    raise ValueError('Article cache text must be plain: ' + key)
        if 'image' in record and _safe_https(record['image']) is None:
            raise ValueError('Article cache contains an unsafe image URL')
    return records


def _parse_feed(body):
    # Disallow DTD/entity declarations as well as limiting the response size.
    declarations = body.replace(b'\x00', b'').upper()  # also inspect UTF-16/32 XML
    if b'<!DOCTYPE' in declarations or b'<!ENTITY' in declarations:
        raise FeedError('RSS declarations are unsupported')
    try:
        root = ET.fromstring(body)
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise FeedError('Malformed RSS response') from exc
    if root.tag != 'rss' or root.find('channel') is None:
        raise FeedError('Expected an RSS channel')
    records = []
    for entry in root.findall('./channel/item'):
        url = _canonical_url(entry.findtext('link', '').strip())
        title = _plain(entry.findtext('title', '')).text[:300].rstrip()
        try:
            published = parsedate_to_datetime(entry.findtext('pubDate', ''))
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            day = published.astimezone(timezone.utc).date().isoformat()
        except (TypeError, ValueError, OverflowError):
            continue
        if not url or not title:
            continue
        content = entry.findtext(CONTENT_NS) or entry.findtext('description', '')
        summary = _plain(content)
        preview = re.sub(r'\s*Continue reading on .+?[»›]\s*$', '', summary.text)
        record = dict(id=_identity(url), title=title, date=day, url=url, excerpt=preview[:400].rstrip())
        if urlsplit(url).hostname == 'levelup.gitconnected.com':
            record['publication'] = 'Level Up Coding'
        if summary.image is not None:
            record['image'] = summary.image
        records.append(record)
    if not records:
        raise FeedError('RSS response has no usable articles')
    return records


def _fetch(feed_url, timeout):
    request = Request(feed_url, headers={'User-Agent': 'dkhmelenko-site-rss/1.0'})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_FEED_BYTES + 1)
    except (URLError, OSError, HTTPException) as exc:
        raise FeedError('Could not fetch RSS: ' + str(exc)) from exc
    if len(body) > MAX_FEED_BYTES:
        raise FeedError('RSS response exceeds 5 MiB')
    return _parse_feed(body)


def _atomic_write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.' + path.name + '.', suffix='.tmp',
                                         delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(records, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def sync(feed_url, data_path, timeout=20, pending_path=None, pending_base_path=None):
    """Import metadata, return whether changed, and keep valid cache on RSS errors.

    Invalid existing cache raises ValueError before contacting the remote server.
    With no cache, an unavailable/unusable feed raises FeedError. Local disk and
    programming errors propagate; they must not masquerade as remote failures.
    """
    if timeout <= 0:
        raise ValueError('Timeout must be positive')
    path = Path(data_path)
    cached = _load_cache(path)
    pending = _load_cache(Path(pending_path)) if pending_path is not None else []
    if pending_base_path is not None:
        pending_base = Path(pending_base_path)
        if pending and not pending_base.is_file():
            raise ValueError('Pending article baseline is missing')
        baseline_ids = {_identity(record['url']) for record in _load_cache(pending_base)}
        # Carry forward only PR additions, not older base entries intentionally removed.
        pending = [record for record in pending if _identity(record['url']) not in baseline_ids]
    try:
        fresh = _fetch(feed_url, timeout)
    except FeedError as exc:
        if not cached and not pending:
            raise
        print('Medium sync: {}; retaining cached articles'.format(exc), file=sys.stderr)
        fresh = []
    merged = {}
    for record in cached + pending + fresh:
        identity = _identity(record['url'])
        if identity not in merged:
            merged[identity] = record
    records = sorted(merged.values(), key=lambda entry: entry['date'], reverse=True)
    if records == cached:
        return False
    _atomic_write(path, records)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--feed', default=DEFAULT_FEED)
    parser.add_argument('--data', default='_data/articles.json')
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--pending-data', type=Path,
                        help='Retain unmerged article additions from an open automation PR')
    parser.add_argument('--pending-base-data', type=Path,
                        help='Article archive at the PR merge base, to identify only new additions')
    args = parser.parse_args(argv)
    try:
        changed = sync(args.feed, args.data, timeout=args.timeout,
                       pending_path=args.pending_data, pending_base_path=args.pending_base_data)
    except (FeedError, ValueError, OSError) as exc:
        print('Medium sync failed: ' + str(exc), file=sys.stderr)
        return 1
    print('Medium articles updated' if changed else 'Medium articles unchanged')
    return 0


if __name__ == '__main__':
    sys.exit(main())
