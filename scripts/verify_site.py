#!/usr/bin/env python3
"""Check the built site's public migration contract, without network requests."""

import json
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.assets = []
        self.ids = set()
        self.headings = 0
        self.heading_levels = []
        self.fields = set()
        self.labels = set()
        self.article_urls = []
        self.in_article = False
        self.stylesheets = []
        self.body_classes = set()
        self.classes = set()
        self.frames = []
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set(attrs.get("class", "").split())
        self.classes.update(classes)
        if tag == "body":
            self.body_classes = classes
        if tag == "iframe":
            self.frames.append(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids, "Duplicate element ID: " + attrs["id"]
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.headings += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading_levels.append(int(tag[1]))
        if tag == "label":
            self.labels.add(attrs.get("for"))
        if tag == "li" and attrs.get("class") == "article-entry":
            self.in_article = True
        if tag in ("input", "textarea") and attrs.get("type") != "hidden":
            self.fields.add(attrs.get("id"))
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
            if self.in_article:
                self.article_urls.append(attrs["href"])
                self.in_article = False
        if tag in ("img", "script") and attrs.get("src"):
            self.assets.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.assets.append(attrs.get("href", ""))
            self.stylesheets.append(attrs.get("href", ""))


def verify_talk_styles(root):
    files = sorted((root / "talks").glob("*/index.html"))
    source = Path(__file__).resolve().parents[1]
    assert len(files) == len(list((source / "_talks").glob("*.md"))), "Missing talk detail page"
    required = {"professional-page", "page-intro", "professional-content",
                "reading-content", "action-links", "back-link", "entry-meta"}
    fingerprint = None
    for file in files:
        page = Page(file)
        assert page.headings == 1, "Talk detail pages must have one main heading: " + str(file)
        assert "layout--talk" in page.body_classes, "Talk must use the shared talk layout: " + str(file)
        assert required <= page.classes, "Missing shared talk styling: " + str(file)
        current = (page.stylesheets, sorted(page.body_classes))
        if fingerprint is None:
            fingerprint = current
        assert current == fingerprint, "Talk detail stylesheet/layout mismatch: " + str(file)
        for frame in page.frames:
            assert frame.get("class") == "talk-video-player", "Video player styling mismatch: " + str(file)
            assert frame.get("src", "").startswith("https://www.youtube-nocookie.com/embed/"), "Unexpected player source"
            assert frame.get("loading") == "lazy" and frame.get("title"), "Missing shared player behavior"
            assert "allowfullscreen" in frame and frame.get("referrerpolicy") == "strict-origin-when-cross-origin", "Player controls/referrer policy mismatch"
    print("Verified shared layout, stylesheet, content structure, and player styling on {} talk detail pages.".format(len(files)))


def verify(destination):
    root = destination.resolve()
    routes = ("", "about", "talks", "articles", "products", "services")
    pages = {}
    for route in routes:
        file = root / route / "index.html"
        assert file.is_file(), "Missing public page: /{}/".format(route)
        pages[route] = Page(file)
        assert pages[route].headings, "Page has no H1: " + route
        body = file.read_text()
        assert "Lorem ipsum" not in body and "Kay Garland" not in body
        for target in routes[1:]:
            assert "/{}/".format(target) in pages[route].links, "Navigation missing: " + target

    for file in root.rglob("*.html"):
        page = Page(file)
        assert None not in page.fields and page.fields <= page.labels, "Unlabeled form field in " + str(file)
        assert all(current <= previous + 1 for previous, current in zip(page.heading_levels, page.heading_levels[1:])), "Skipped heading level in " + str(file)
        for value in page.links + page.assets:
            url = urlsplit(value)
            if url.scheme or url.netloc or not url.path:
                continue
            target = root / unquote(url.path.lstrip("/")) if url.path.startswith("/") else file.parent / unquote(url.path)
            assert target.exists(), "Broken local URL {} in {}".format(value, file.relative_to(root))
            if url.fragment and target.is_dir() and (target / "index.html").exists():
                assert unquote(url.fragment) in Page(target / "index.html").ids, "Missing fragment: " + value

    source = Path(__file__).resolve().parents[1]
    articles = json.loads((source / "_data/articles.json").read_text())
    assert articles, "Article archive is empty"
    archive_files = [root / "articles/index.html"] + sorted(
        (root / "articles/page").glob("*/index.html"), key=lambda file: int(file.parent.name))
    article_links = [url for file in archive_files for url in Page(file).article_urls]
    expected = [item["url"] for item in sorted(articles, key=lambda item: item["date"], reverse=True)]
    assert article_links == expected, "Paginated archive must contain every article once, newest first, linking directly to Medium"
    products = json.loads((source / "_data/products.json").read_text())
    assert len(products) == 6, "Expected six retained products"
    for item in products:
        assert item["url"] in pages["products"].links, "Missing product: " + item["title"]
    for route in (
        "2020/11/01/course-1", "2021/07/01/book-1", "2021/10/01/template-1",
        "2022/08/01/book-2", "2023/01/01/template-2", "2023/03/01/template-3",
    ):
        file = root / route / "index.html"
        assert file.exists() and "/products/" in file.read_text(), "Missing product redirect: " + route
    assert (root / "CNAME").read_text().strip() == "dkhmelenko.com"
    ET.parse(root / "feed.xml")
    assert (root / "404.html").exists()
    verify_talk_styles(root)
    print("Verified six public pages, article order, six products, redirects, feed, and all local HTML links/assets.")


if __name__ == "__main__":
    verify(Path(sys.argv[1] if len(sys.argv) > 1 else "_site"))
