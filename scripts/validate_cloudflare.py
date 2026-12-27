"""Validate a production Cloudflare static assets directory without deploying."""

import re
import sys
from pathlib import Path
from urllib.parse import unquote

from validate_site import ALIASES, SITE, validate

LEGACY_LISTS = ("page", "post", "tags/education", "tags/intro", "tags/progress", "tags/update")
RULES = {"_headers", "_redirects", "robots.txt"}
ASSETS = {
    ".html", ".css", ".xml", ".woff2", ".pdf",
    ".ico", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif",
}


def check_files(root):
    # Check paths before opening files, including links to files outside the build.
    if root.is_symlink() or not root.is_dir():
        raise SystemExit(f"Expected a public directory at {root}")
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or path.name.startswith("."):
            raise SystemExit(f"Hidden file or symlink in production output: {name}")
        if path.is_dir() or name in RULES or path.match("fonts/*-LICENSE.txt"):
            continue
        if path.suffix.lower() not in ASSETS:
            raise SystemExit(f"Unexpected production asset: {name}")
    for name in RULES:
        if not (root / name).is_file():
            raise SystemExit(f"Missing production {name}")


def check_rules(root):
    redirects = (root / "_redirects").read_text(encoding="utf-8").splitlines()
    rules = [line.split() for line in redirects if line.strip() and not line.lstrip().startswith("#")]
    expected = [[source, target, "301"] for source, target in ALIASES.items()]
    expected.append(["/docs/*", "/documents/:splat", "301"])
    expected.extend([f"/{name}/page/1/", f"/{name}/", "301"] for name in LEGACY_LISTS)
    if sorted(rules) != sorted(expected):
        raise SystemExit("Expected permanent redirects for the Hugo aliases and /docs/*")

    path = None
    feeds = set()
    preserve_content = False
    for line in (root / "_headers").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            if not line.startswith("/"):
                raise SystemExit(f"Expected a path in _headers, got {line!r}")
            path = line.strip()
            continue
        key, separator, value = line.strip().partition(":")
        if not path or not separator:
            raise SystemExit("Expected an indented header below a path in _headers")
        if key.strip().lower() == "cache-control" and path == "/*":
            preserve_content = "no-transform" in {v.strip().lower() for v in value.split(",")}
        if key.strip().lower() == "x-robots-tag":
            raise SystemExit("Remove staging X-Robots-Tag from production _headers")
        if key.strip().lower() == "content-type" and path in {"/index.xml", "/*/index.xml"}:
            if value.split(";")[0].strip().lower() != "application/rss+xml":
                raise SystemExit(f"Incorrect RSS Content-Type for {path}")
            feeds.add(path)
    if "/index.xml" not in feeds:
        raise SystemExit("Missing RSS Content-Type for /index.xml")
    if not preserve_content:
        raise SystemExit("Missing no-transform for production assets")
    robots = (root / "robots.txt").read_text(encoding="utf-8")
    if re.search(r"(?im)^\s*disallow:\s*/\s*(?:#.*)?$", robots):
        raise SystemExit("Production robots.txt blocks the entire site")


def validate_cloudflare(root):
    check_files(root)
    check_rules(root)
    pages = validate(root)
    for name, page in pages.items():
        if name == "404.html":  # Hugo intentionally excludes the error page from indexing.
            continue
        path = "/" + name
        if path.endswith("/index.html"):
            path = path.removesuffix("index.html")
        expected = SITE + ALIASES.get(path, path)
        if len(page.canonicals) != 1 or unquote(page.canonicals[0] or "") != expected:
            raise SystemExit(f"{name} must have one canonical link to {expected}")
        if page.noindex:
            raise SystemExit(f"Unexpected noindex in {name}")
    print(f"Validated production Cloudflare rules and canonical links in {root}.")


if __name__ == "__main__":
    validate_cloudflare(Path(sys.argv[1] if len(sys.argv) > 1 else "public"))
