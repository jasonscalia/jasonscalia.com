"""Back up affected S3 objects, then publish the validated build from CI."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from validate_site import draft_files, validate

BUCKET = "jasonscalia.com"
DRAFT = "post/2023-12-12-macos-docker/index.html"
PUBLIC = Path("public")
HEADERS = {
    "ContentType", "ContentEncoding", "CacheControl", "ContentLanguage",
    "ContentDisposition", "WebsiteRedirectLocation", "Expires",
}
# Hugo must never prune the bucket. The only removal is the specific old draft below.
DEPLOY = ["hugo", "deploy", "--target=awss3", "--maxDeletes=0", "--invalidateCDN=false"]


def target_distribution():
    config = json.loads(subprocess.check_output(["hugo", "config", "--format", "json"]))
    targets = config["deployment"]["targets"]
    (target,) = (item for item in targets if item["name"] == "awss3")
    if target["url"] != f"s3://{BUCKET}?region=us-east-1" or not target.get("cloudfrontdistributionid"):
        raise SystemExit("Review the production deployment target before continuing.")
    return target["cloudfrontdistributionid"]


def read_s3(operation, *args):
    command = ["aws", "s3api", operation, "--bucket", BUCKET, "--output", "json", *args]
    return json.loads(subprocess.check_output(command))


def affected_objects():
    # Never copy unrelated bucket contents into a GitHub artifact.
    keys = {p.relative_to(PUBLIC).as_posix() for p in PUBLIC.rglob("*") if p.is_file()}
    listing = read_s3("list-objects-v2")
    existing = {item["Key"]: item["ETag"] for item in listing.get("Contents", [])}
    live_drafts = draft_files() & existing.keys()
    if live_drafts - {DRAFT}:
        raise SystemExit(f"Review previously published drafts before unpublishing: {sorted(live_drafts)}")
    return {key: existing.get(key) for key in sorted(keys | live_drafts)}


def prepare(backup):
    subprocess.run([*DEPLOY, "--dryRun"], check=True)
    etags = affected_objects()
    backup.mkdir()
    metadata = {}
    for key, etag in etags.items():
        if etag is None:
            continue
        path = backup / "objects" / key
        path.parent.mkdir(parents=True, exist_ok=True)
        result = read_s3("get-object", "--key", key, "--if-match", etag, str(path))
        # Save serving headers alongside the raw, possibly gzipped, bytes.
        metadata[key] = {h: result[h] for h in sorted(HEADERS) if h in result}
    manifest = {"etags": etags, "headers": metadata}
    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2))
    if etags.get(DRAFT) and not (PUBLIC / DRAFT).is_file():
        print(f"Planned removal of previously published draft: {DRAFT}")


def publish(backup, distribution):
    etags = json.loads((backup / "manifest.json").read_text())["etags"]
    if affected_objects() != etags:
        raise SystemExit("Deployment inputs changed since the backup. Run the workflow again.")
    subprocess.run(DEPLOY, check=True)
    if etags.get(DRAFT) and not (PUBLIC / DRAFT).is_file():
        subprocess.run([
            "aws", "s3api", "delete-object", "--bucket", BUCKET,
            "--key", DRAFT, "--if-match", etags[DRAFT],
        ], check=True)
    subprocess.run([
        "aws", "cloudfront", "create-invalidation", "--distribution-id", distribution,
        "--paths", "/*",
    ], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "publish"])
    parser.add_argument("backup", type=Path)
    args = parser.parse_args()
    if os.getenv("GITHUB_EVENT_NAME") != "push" or os.getenv("GITHUB_REF") != "refs/heads/main":
        parser.error("Only run in the main branch push workflow.")
    validate(PUBLIC)
    distribution = target_distribution()
    if args.step == "prepare":
        prepare(args.backup)
    else:
        publish(args.backup, distribution)
