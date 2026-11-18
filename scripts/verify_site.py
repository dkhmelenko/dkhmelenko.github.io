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
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids, "Duplicate element ID: " + attrs["id"]
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.headings += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading_levels.append(int(tag[1]))
        if tag == "label":
            self.labels.add(attrs.get("for"))
        if tag in ("input", "textarea") and attrs.get("type") != "hidden":
            self.fields.add(attrs.get("id"))
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        if tag in ("img", "script") and attrs.get("src"):
            self.assets.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.assets.append(attrs.get("href", ""))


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
    article_links = pages["articles"].links
    positions = [article_links.index(item["url"]) for item in sorted(articles, key=lambda item: item["date"], reverse=True)]
    assert positions == sorted(positions), "Articles are not newest first"
    assert not any(link.startswith("/articles/") and link != "/articles/" for link in article_links), "Articles should open Medium directly"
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
    print("Verified six public pages, article order, six products, redirects, feed, and all local HTML links/assets.")


if __name__ == "__main__":
    verify(Path(sys.argv[1] if len(sys.argv) > 1 else "_site"))
