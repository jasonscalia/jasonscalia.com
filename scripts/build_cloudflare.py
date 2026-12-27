"""Create the validated production assets used by Wrangler and GitHub Actions."""

from pathlib import Path
import shutil
import subprocess

from validate_cloudflare import validate_cloudflare


SITE = Path(__file__).resolve().parents[1]


def main():
    public = SITE / "public"
    if public.is_symlink():
        raise SystemExit("Refusing to build into a symlink")
    subprocess.run(
        ["hugo", "--cleanDestinationDir", "--minify", "--panicOnWarning"],
        check=True, cwd=SITE,
    )
    for name in ("_headers", "_redirects"):
        shutil.copyfile(SITE / "deploy" / "cloudflare" / name, public / name)
    validate_cloudflare(public)


if __name__ == "__main__":
    main()
