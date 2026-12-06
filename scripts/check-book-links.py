#!/usr/bin/env python3
"""Check the links in rendered book pages against the published files and IDs."""
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonical = None
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")


def check(public):
    read_page = lru_cache(maxsize=None)(Page)
    files = sorted((public / "books").rglob("index.html"))
    if not files:
        raise ValueError(f"{public}: no book pages found")
    checked = 0
    for path in files:
        page = read_page(path)
        if not page.canonical:
            raise ValueError(f"{path}: missing canonical URL")
        origin = urlsplit(page.canonical)
        for href in page.links:
            url = urlsplit(urljoin(page.canonical, href))
            if url.scheme == "mailto" and url.path:
                continue
            if url.scheme not in ("http", "https") or not url.hostname or not href:
                raise ValueError(f"{path}: invalid link {href!r}")
            if url.netloc != origin.netloc:
                continue
            target = (public / unquote(url.path).lstrip("/")).resolve()
            if target.is_dir():
                target /= "index.html"
            if not target.is_relative_to(public) or not target.is_file():
                raise ValueError(f"{path}: missing destination for {href!r}")
            if (url.fragment and target.suffix == ".html"
                    and unquote(url.fragment) not in read_page(target).ids):
                raise ValueError(f"{path}: missing heading for {href!r}")
            checked += 1
    print(f"Checked {checked} internal links on {len(files)} book pages.")


if __name__ == "__main__":
    check(Path(sys.argv[1] if len(sys.argv) > 1 else "public").resolve())
