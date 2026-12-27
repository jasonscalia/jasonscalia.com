"""Build and check Cloudflare staging. Only --publish deploys it."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


STAGING = Path(__file__).resolve().parent
SITE = STAGING.parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Update the public staging Worker")
    args = parser.parse_args()
    if args.publish and not os.environ.get("CLOUDFLARE_ACCOUNT_ID"):
        parser.error("Set CLOUDFLARE_ACCOUNT_ID to the staging account ID first.")

    # Keep staging rules out of the production Hugo output and deploy job.
    with tempfile.TemporaryDirectory(prefix="jasonscalia-staging-") as directory:
        build = Path(directory)
        public = build / "public"
        subprocess.run(
            ["hugo", "--destination", str(public), "--minify", "--panicOnWarning"],
            cwd=SITE, check=True,
        )
        subprocess.run(
            [sys.executable, "scripts/validate_site.py", str(public)], cwd=SITE, check=True,
        )
        shutil.copyfile(STAGING / "wrangler.jsonc", build / "wrangler.jsonc")
        for name in ("_headers", "_redirects"):
            shutil.copyfile(STAGING / name, public / name)

        command = [
            "npm", "exec", "--yes", "--package=node@24.24.0", "--package=wrangler@4.177.0",
            "--", "wrangler", "deploy", "--config", "wrangler.jsonc",
        ]
        if not args.publish:
            command.append("--dry-run")
        subprocess.run(command, cwd=build, check=True)


if __name__ == "__main__":
    main()
