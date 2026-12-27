"""Exercise the release guard without credentials, network, or CLI processes."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import guard_deploy as deploy


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name) / "public"
        self.backup = Path(temp.name) / "rollback"
        self.output.mkdir()
        (self.output / "index.html").write_text("new index")
        self.remote = {"index.html": '"old"', deploy.DRAFT: '"draft"', "other.txt": '"unrelated"'}
        self.drafts = {deploy.DRAFT}

        def s3(operation, *args):
            if operation == "list-objects-v2":
                return {"Contents": [{"Key": key, "ETag": tag} for key, tag in self.remote.items()]}
            self.assertEqual(operation, "get-object")
            key = args[1]
            self.assertEqual(args[2:4], ("--if-match", self.remote[key]))
            Path(args[4]).write_bytes(b"previous bytes")
            return {"ContentEncoding": "gzip", "ContentType": "text/html"}

        patches = patch.multiple(deploy, PUBLIC=self.output, read_s3=s3, draft_files=lambda: self.drafts)
        patches.start()
        self.addCleanup(patches.stop)
        commands = patch.object(deploy.subprocess, "run")
        self.run_command = commands.start()
        self.addCleanup(commands.stop)

    def test_backup_and_single_conditional_delete(self):
        deploy.prepare(self.backup)
        self.run_command.assert_called_once_with([*deploy.DEPLOY, "--dryRun"], check=True)
        self.assertIn("--maxDeletes=0", deploy.DEPLOY)
        manifest = json.loads((self.backup / "manifest.json").read_text())
        self.assertEqual(set(manifest["etags"]), {"index.html", deploy.DRAFT})
        self.assertEqual(manifest["headers"]["index.html"]["ContentEncoding"], "gzip")
        self.assertEqual((self.backup / "objects" / deploy.DRAFT).read_bytes(), b"previous bytes")
        deploy.publish(self.backup, "example")
        self.run_command.assert_any_call([
            "aws", "s3api", "delete-object", "--bucket", deploy.BUCKET,
            "--key", deploy.DRAFT, "--if-match", '"draft"',
        ], check=True)
        self.assertEqual(self.run_command.call_count, 4)

    def test_changed_remote_stops_before_upload(self):
        deploy.prepare(self.backup)
        self.remote["index.html"] = '"changed"'
        with self.assertRaises(SystemExit):
            deploy.publish(self.backup, "example")
        self.assertEqual(self.run_command.call_count, 1)

    def test_failed_upload_never_deletes(self):
        deploy.prepare(self.backup)
        self.run_command.side_effect = subprocess.CalledProcessError(1, deploy.DEPLOY)
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.publish(self.backup, "example")
        self.run_command.assert_called_with(deploy.DEPLOY, check=True)
        self.assertEqual(self.run_command.call_count, 2)

    def test_publishing_completed_docker_post_keeps_it(self):
        self.drafts.clear()
        article = self.output / deploy.DRAFT
        article.parent.mkdir(parents=True)
        article.write_text("finished article")
        deploy.prepare(self.backup)
        deploy.publish(self.backup, "example")
        self.assertFalse(any("delete-object" in call.args[0] for call in self.run_command.call_args_list))

    def test_other_live_draft_needs_review(self):
        self.drafts.add("post/old/index.html")
        self.remote["post/old/index.html"] = '"old"'
        with self.assertRaises(SystemExit):
            deploy.prepare(self.backup)
        self.assertFalse(self.backup.exists())
