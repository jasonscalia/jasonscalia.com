# Jason is Web 1.1

[Jason Scalia’s personal website](https://jasonscalia.com/) is a static Hugo site. Markdown lives in `content/`, templates in `layouts/` and styles in `assets/site.css`. Artwork and self-hosted fonts live in `static/`. The font licenses are next to the WOFF2 files.

## Preview and write

This repository and its build artifacts are public. A Hugo draft stays out of the published site, but the source is visible once pushed. Keep private documents, photos and drafts outside this checkout.

Use [Hugo 0.173.1](https://github.com/gohugoio/hugo/releases/tag/v0.173.1) and Python 3.10 or newer. The site builds without downloading themes or running npm. Publishing to Cloudflare uses Node.js 24 and Wrangler 4.177.0.

```sh
hugo server --renderToMemory
```

Open [the local site](http://localhost:1313/). To start a post and preview drafts, run these commands from the repository root.

```sh
hugo new content post/my-new-post.md
hugo server --renderToMemory --buildDrafts
```

Edit the new file under `content/post/`. Fill in the title, description and tags. Set `draft: false` when the article is ready to publish. An optional `illustration: math` selects `static/art/math.svg`. Posts without an illustration use the notebook. Add `featured: true` to mark a post with a star.

The homepage shows the four newest posts. The Writing archive groups all published posts by year. The main RSS feed at `/index.xml` includes posts only. Keep published URLs stable when editing, including the original April 2023 slug. Use Hugo aliases when moving pages.

## Build a production release

Run from the repository root. The build replaces generated files in `public/`.

```sh
python3 -m unittest discover -s scripts
python3 scripts/build_cloudflare.py
```

The build adds production headers and redirects from `deploy/cloudflare/`. It checks links, anchors, assets, canonical URLs, aliases, RSS, sitemap, draft exclusion and indexing directives. Keep generated `public/` and `resources/_gen/` out of Git. When moving a page, review its Hugo alias and Cloudflare redirect together.

For a public preview, follow the [staging instructions](staging/cloudflare/README.md). Staging uses a separate Worker and a temporary build with `X-Robots-Tag: noindex`. Anyone can read that preview. Keep drafts local and never copy staging headers into a production release.

## Production routing

The Worker serves static assets for the exact routes `jasonscalia.com/*` and `www.jasonscalia.com/*`. Both hostnames use proxied A records pointing to `192.0.2.0`, a [placeholder for sites without an origin server](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/#originless-setups). The routes must remain attached and the proxy enabled. Always Use HTTPS redirects plain HTTP. The production headers include `no-transform` to prevent injection of analytics scripts.

When moving hosting again, restore a working destination for both web records before removing routes. Keep mail records DNS-only. Cloudflare Registrar and DNS administration are independent of content publication.

## GitHub Actions

Pull requests run tests and build checks. Each push to `main` also saves the validated `public/` directory and root `wrangler.jsonc` as the `site` artifact for 14 days. Keep the configuration valid JSON so CI can verify the Worker name, asset directory and disabled preview URLs.

GitHub Actions only builds the release. It needs read access to the source and no cloud credentials. Keep production publishing credentials outside GitHub. The artifact is public, so only publishable site files and the public Worker configuration belong in it. Manage Worker routes, DNS and registrar settings separately.

## Automatic publishing

[Cloudflare Workers Builds](https://developers.cloudflare.com/workers/ci-cd/builds/) watches `main` in this repository and publishes `jasonscalia-production`. It runs independently of GitHub Actions, so check the Cloudflare build and active Worker version to confirm publication. Preview builds are disabled. Keep the separate staging Worker on its own manual workflow.

Use the repository root and set `HUGO_VERSION=0.173.1` in the Cloudflare build environment. The build checks the Hugo version, runs the unit tests, and executes `python3 scripts/build_cloudflare.py`. The deploy command is `npx --yes wrangler@4.177.0 deploy --config wrangler.jsonc`. When upgrading Hugo, update the version and checksum in GitHub Actions and the version setting and check in Cloudflare together.

Cloudflare holds the publishing credential. Keep it limited to Workers Editor. Do not add a Cloudflare API token to this repository or GitHub Actions. Review changes to build scripts with the same care as changes to the deployment commands.

## Publish manually and verify

Use a clean checkout of the intended release and a Wrangler login for the production account. Set `CLOUDFLARE_ACCOUNT_ID` in your shell. Avoid overlapping releases. Run the production tests and build above, then inspect the dry run.

```sh
npm exec --yes --package=wrangler@4.177.0 -- wrangler deploy --config wrangler.jsonc --dry-run
```

Check that the root config targets `jasonscalia-production` with `./public` as the assets directory and both `workers_dev` and `preview_urls` disabled. Record the active production version for rollback. Stop if the account, Worker or assets differ from the intended release. To publish the verified build, run the following command.

```sh
npm exec --yes --package=wrangler@4.177.0 -- wrangler deploy --config wrangler.jsonc
```

Check HTTPS on both the apex and `www`, HTTP redirection, [a deep article link](https://jasonscalia.com/post/2023-08-17-math-and-me/), the `/page/about/` redirect and the [RSS feed](https://jasonscalia.com/index.xml). Confirm normal pages allow indexing, missing URLs return HTTP 404 and draft pages are excluded from the site.

If the release fails these checks, restore the previous known-good Worker version in Cloudflare and repeat the checks. Revert the corresponding source change before the next deployment.
