# Cloudflare staging

[Open the public preview](https://jasonscalia-staging.jscalia.workers.dev/). The staging Worker requests that search engines skip indexing. Anyone with the URL can read it. Keep drafts and sensitive material out of the build.

Run from the root of the content repository with Hugo, Python and npm installed.

```sh
python3 staging/cloudflare/preview.py
```

This builds and validates a fresh site in a temporary directory and runs a Wrangler dry run. Production canonical URLs and RSS identifiers stay intact. Legacy page redirects stay on the preview host. The documents rule preserves the path suffix, but files stored only in S3 are absent from this preview.

To update the public preview, use a Wrangler login for the staging account, set `CLOUDFLARE_ACCOUNT_ID` in the shell and run the following command.

```sh
python3 staging/cloudflare/preview.py --publish
```

After publishing, verify the landing page, an article, RSS, a missing page, the three legacy aliases and the `/docs/` redirect. Check for `X-Robots-Tag: noindex` on staging. The separate production workflow runs independently on pushes to `main`.
