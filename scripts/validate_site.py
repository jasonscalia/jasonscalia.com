"""Check a production Hugo build without contacting the network."""

import csv
import io
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

SITE = "https://jasonscalia.com"
HOSTS = {"jasonscalia.com", "www.jasonscalia.com"}
ARTICLES = {
    "/post/2022-12-16-a-test/",
    "/post/2023-04-40-an-update/",
    "/post/2023-08-17-math-and-me/",
}
ALIASES = {"/page/about/": "/about/", "/posts/": "/post/", "/page/1/": "/"}
PAGES = {"/", "/about/", "/post/", "/projects/", "/tags/", "/404.html"}
FEEDS = {"index.xml": "./channel/item/link", "sitemap.xml": "./{*}url/{*}loc"}
REQUIRED = ARTICLES | PAGES | set(ALIASES) | {f"/{feed}" for feed in FEEDS}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.redirect = None
        self.canonicals = []
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonicals.append(attrs.get("href"))
        if tag == "meta" and (attrs.get("name") or "").lower() in {"robots", "googlebot", "bingbot"}:
            directives = re.split(r"[,\s]+", (attrs.get("content") or "").lower())
            if "noindex" in directives or "none" in directives:
                self.noindex = True
        for name in ("href", "src", "poster"):
            if attrs.get(name):
                self.links.append(attrs[name])
        if attrs.get("srcset") and "data:" not in attrs["srcset"]:
            for source in attrs["srcset"].split(","):
                if source.strip():
                    self.links.append(source.split()[0])
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
            match = re.search(r"url\s*=\s*(.+)", attrs["content"], re.I)
            if match:
                self.redirect = match[1].strip("'\"")
                self.links.append(self.redirect)


def filename(path):
    return path.lstrip("/") + ("index.html" if path.endswith("/") else "")


def draft_files():
    listing = subprocess.check_output(["hugo", "list", "drafts"], text=True)
    return {filename(urlsplit(row["permalink"]).path) for row in csv.DictReader(io.StringIO(listing))}


def validate(root):
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    errors = [f"Missing {url}" for url in sorted(REQUIRED) if filename(url) not in files]
    errors.extend(f"Draft published in {name}" for name in sorted(files & draft_files()))
    pages = {}
    links = []
    for name in sorted(files):
        if not name.endswith((".html", ".xml", ".css")):
            continue
        text = (root / name).read_text(encoding="utf-8")
        if "localhost:1313" in text or "/livereload.js?" in text:
            errors.append(f"Local preview output in {name}")
        if name.endswith(".html"):
            if not text.strip():
                errors.append(f"Empty page {name}")
            page = pages[name] = Page()
            page.feed(text)
            page.close()
            links.extend((name, link) for link in page.links)
        elif name.endswith(".css"):
            links.extend((name, link) for link in re.findall(r"""url\(['"]?([^'")]+)""", text))
        else:
            xml = ElementTree.fromstring(text)
            urls = {e.text for e in xml.findall(FEEDS.get(name, "./channel/item/link")) if e.text}
            links.extend((name, url) for url in urls)
            if name in FEEDS:
                for url in sorted(ARTICLES):
                    if SITE + url not in urls:
                        errors.append(f"{name} is missing {url}")

    for alias, target in ALIASES.items():
        page = pages.get(filename(alias))
        if page and urljoin(SITE + alias, page.redirect or "") != SITE + target:
            errors.append(f"{alias} must redirect to {target}")

    for source, link in links:
        url = urlsplit(urljoin(f"{SITE}/{source}", link))
        if url.scheme not in {"https", "http"} or url.hostname not in HOSTS:
            continue
        dest = filename(unquote(url.path or "/"))
        if dest not in files:
            errors.append(f"{source} links to missing file {link!r}")
        elif url.fragment and dest in pages and unquote(url.fragment) not in pages[dest].ids:
            errors.append(f"{source} links to missing anchor {link!r}")

    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Validated {len(pages)} pages and {len(links)} references in {root}.")
    return pages


if __name__ == "__main__":
    validate(Path(sys.argv[1] if len(sys.argv) > 1 else "public"))
