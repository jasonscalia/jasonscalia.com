# Jason is Web 1.1

[Jason Scalia’s personal website](https://jasonscalia.com/) is a static Hugo site. Markdown lives in `content/`, templates in `layouts/` and styles in `assets/site.css`. Artwork and self-hosted fonts live in `static/`. The font licenses are next to the WOFF2 files.

## Preview and write

Use [Hugo 0.173.1](https://github.com/gohugoio/hugo/releases/tag/v0.173.1) and Python 3.10 or newer. CI uses Hugo’s deploy edition. The site builds without downloading themes or running npm.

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

## Check a release

```sh
hugo --cleanDestinationDir --minify --panicOnWarning
python3 scripts/validate_site.py
python3 -m unittest discover -s scripts
```

The validator checks local links, section anchors, assets, aliases, RSS, sitemap and drafts. The deployment tests run against simulated AWS responses. The generated `public/` and `resources/_gen/` directories stay out of Git.

## Publish and recover

Pull requests only build and test. A push to `main` publishes the validated artifact using GitHub OIDC, Amazon S3 and CloudFront. The deploy role needs bucket listing, object reads and writes, conditional deletion of the old Docker draft, and CloudFront invalidation.

The workflow previews the upload and archives affected existing objects with their serving headers before publishing. It stops if those object versions change before upload. Hugo's deletion limit is zero. The only planned deletion is the previously exposed Docker draft while that file remains a draft. Other live posts changed to drafts stop the workflow for review. Removing a source file alone leaves its S3 object online. Review retired routes explicitly and add aliases for moved pages.

After a release, check the homepage, a deep article link, `/page/about/`, `/index.xml`, and an unknown URL through CloudFront. Verify that the old draft URL no longer serves an article.

For rollback, use the last known good source revision with the guarded workflow or restore the affected files from the GitHub Actions artifact `rollback-<attempt>`. Each run retains that backup and the built `site` for 14 days. The backup's `objects/` directory contains the original bytes, including gzip compression where used. Restore the corresponding headers in `manifest.json`, review new keys with null prior ETags, and invalidate CloudFront. Avoid restoring the exposed draft.

Infrastructure changes belong in the separate Terraform repository. Reconcile its configuration with the running resources before applying changes.
