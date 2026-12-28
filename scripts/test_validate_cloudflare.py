"""Exercise the Cloudflare release checks offline, including the Hugo validator."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from validate_cloudflare import LEGACY_LISTS, validate_cloudflare
from validate_site import ALIASES, ARTICLES, PAGES, SITE, filename


class CloudflareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        drafts = patch("validate_site.draft_files", return_value={"post/draft/index.html"})
        drafts.start()
        self.addCleanup(drafts.stop)

        for route in ARTICLES | PAGES | ALIASES.keys():
            target = SITE + ALIASES.get(route, route)
            page = f'<link rel="canonical" href="{target}">'
            if route in ALIASES:
                page += f'<meta http-equiv="refresh" content="0; url={target}">'
            self.write(filename(route), page)
        self.write("404.html", '<meta name="robots" content="noindex">')
        items = "".join(f"<item><link>{SITE}{url}</link></item>" for url in ARTICLES)
        self.write("index.xml", f"<rss><channel>{items}</channel></rss>")
        urls = "".join(f"<url><loc>{SITE}{url}</loc></url>" for url in ARTICLES)
        self.write("sitemap.xml", f"<urlset>{urls}</urlset>")
        self.write("robots.txt", "User-agent: *\n")
        self.write("_headers", "/*\n  Cache-Control: public, no-transform\n/index.xml\n  Content-Type: application/rss+xml; charset=utf-8\n")
        self.write("_redirects", "/docs/* /documents/:splat 301\n/page/about/ /about/ 301\n"
                   "/posts/ /post/ 301\n/page/1/ / 301\n")

        with (self.root / "_redirects").open("a") as rules:
            for name in LEGACY_LISTS:
                rules.write(f"/{name}/page/1/ /{name}/ 301\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_valid_site_with_unindexed_404(self):
        validate_cloudflare(self.root)

    def test_missing_legacy_redirect_is_rejected(self):
        rules = (self.root / "_redirects").read_text(encoding="utf-8")
        missing = "/post/page/1/ /post/ 301\n"
        self.assertIn(missing, rules)
        self.write("_redirects", rules.replace(missing, ""))
        with self.assertRaisesRegex(SystemExit, "permanent redirects"):
            validate_cloudflare(self.root)

    def test_symlink_with_allowed_extension_is_rejected(self):
        (self.root / "download.pdf").symlink_to(self.root / "index.html")
        with self.assertRaisesRegex(SystemExit, "symlink"):
            validate_cloudflare(self.root)

    def test_staging_rules_and_metadata_are_rejected(self):
        for name, text, error in (
            ("_headers", "/*\n  X-Robots-Tag: noindex, nofollow\n", "X-Robots-Tag"),
            ("_headers", "/index.xml\n  Content-Type: application/xml\n", "RSS Content-Type"),
            ("_headers", "/index.xml\n  Content-Type: application/rss+xml\n", "no-transform"),
            ("_redirects", "/posts/ /post/ 302\n", "permanent redirects"),
            ("robots.txt", "User-agent: *\nDisallow: /\n", "robots.txt"),
            ("index.html", '<link rel="canonical" href="https://staging.example/">', "canonical"),
            ("index.html", f'<link rel=canonical href="{SITE}/"><meta name=robots content=NOINDEX>', "noindex"),
        ):
            with self.subTest(name=name, error=error):
                original = (self.root / name).read_text(encoding="utf-8")
                self.write(name, text)
                with self.assertRaisesRegex(SystemExit, error):
                    validate_cloudflare(self.root)
                self.write(name, original)

    def test_draft_and_development_files_are_rejected(self):
        for name, error in (
            ("post/draft/index.html", "Draft published"),
            (".env", "Hidden file"),
            ("wrangler.jsonc", "Unexpected production asset"),
            ("private.key", "Unexpected production asset"),
            (".git/config", "Hidden file"),
        ):
            with self.subTest(name=name):
                self.write(name, "unexpected")
                with self.assertRaisesRegex(SystemExit, error):
                    validate_cloudflare(self.root)
                (self.root / name).unlink()
