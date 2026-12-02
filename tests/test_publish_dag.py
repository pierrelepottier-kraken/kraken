import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from scripts.render_dag import render_dag

PUBLISH = Path(__file__).resolve().parents[1] / "scripts" / "publish_dag.sh"
SOURCE_SHA = "a" * 40
IMAGE = "ghcr.io/demo/stations:" + SOURCE_SHA
MANIFEST = {"schedule": "0 6 * * *", "retries": 2, "retry_delay_minutes": 5, "timeout_minutes": 30, "env": {}}


class PublishDagTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.remote = self.root / "deployments.git"
        self.writer = self.root / "writer"
        self.git("init", "--bare", "--initial-branch=main", self.remote)
        self.git("clone", self.remote, self.writer)
        self.git("config", "user.name", "Test", cwd=self.writer)
        self.git("config", "user.email", "test@example.invalid", cwd=self.writer)
        self.write_remote("other.py", "version = 1\n")
        self.dag = self.root / "stations.py"
        self.dag.write_text("version = 2\n")
        self.command = ["bash", str(PUBLISH), str(self.dag), str(self.remote), "a" * 40]
        self.env = os.environ.copy()
        self.env.pop("KRAKEN_DEPLOY_KEY", None)

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()

    def write_remote(self, name, content):
        (self.writer / name).write_text(content)
        self.git("add", name, cwd=self.writer)
        self.git("commit", "-m", f"Update {name}", cwd=self.writer)
        self.git("push", "origin", "main", cwd=self.writer)

    def publish_during_update(self, name, content):
        # Gèle le premier push juste avant son envoi, puis avance le dépôt distant.
        hooks = self.root / "hooks"
        hooks.mkdir()
        hook = hooks / "pre-push"
        hook.write_text(
            '#!/bin/sh\n'
            'touch "$GATE/ready"\n'
            'while [ ! -f "$GATE/continue" ]; do sleep 0.02; done\n'
        )
        hook.chmod(0o755)
        env = {**self.env, "GATE": str(self.root), "GIT_CONFIG_COUNT": "1",
               "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": str(hooks)}
        with subprocess.Popen(self.command, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True) as process:
            try:
                deadline = time.monotonic() + 15
                while not (self.root / "ready").exists():
                    if process.poll() is not None or time.monotonic() > deadline:
                        self.fail("Le premier push n’a pas atteint la barrière de test.")
                    time.sleep(0.02)
                self.write_remote(name, content)
            finally:
                (self.root / "continue").touch()
            output = process.communicate(timeout=20)[0]
        return process.returncode, output

    def stage_command(self, stage, digest="b"):
        dag = self.root / f"stations-{stage}.py"
        image = IMAGE + "@sha256:" + digest * 64
        dag.write_text(render_dag(MANIFEST, "stations", image, stage))
        return ["bash", str(PUBLISH), str(dag), str(self.remote), SOURCE_SHA, stage]

    def test_migration_keeps_legacy_until_prod_and_removes_it_atomically(self):
        old_dag = render_dag(MANIFEST, "stations", IMAGE)
        self.write_remote("stations.py", old_dag)
        prod = self.stage_command("prod")
        denied = subprocess.run(prod, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("Promotion refusée", denied.stderr)

        dev = self.stage_command("dev")
        subprocess.run(dev, env=self.env, capture_output=True, check=True)
        before = self.git("rev-parse", "main", cwd=self.remote)
        self.assertEqual(self.git("show", "main:stations.py", cwd=self.remote), old_dag.strip())
        self.assertEqual(self.git("show", "main:dags/dev/stations-dev.py", cwd=self.remote), Path(dev[2]).read_text().strip())
        for _ in range(2):
            subprocess.run(prod, env=self.env, capture_output=True, check=True)
        self.assertEqual(self.git("rev-parse", "main^", cwd=self.remote), before)
        files = self.git("ls-tree", "-r", "--name-only", "main", cwd=self.remote).splitlines()
        self.assertCountEqual(files, ["other.py", "dags/dev/stations-dev.py", "dags/prod/stations-prod.py"])

    def test_promotion_rejects_different_digest_for_same_commit(self):
        subprocess.run(self.stage_command("dev"), env=self.env, capture_output=True, check=True)
        result = subprocess.run(self.stage_command("prod", "c"), env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Promotion refusée", result.stderr)

    def test_concurrent_dev_update_cancels_pending_promotion(self):
        subprocess.run(self.stage_command("dev"), env=self.env, capture_output=True, check=True)
        self.git("pull", "--ff-only", cwd=self.writer)
        self.command = self.stage_command("prod")
        newer = Path(self.stage_command("dev", "c")[2]).read_text()
        status, output = self.publish_during_update("dags/dev/stations-dev.py", newer)
        self.assertNotEqual(status, 0, output)
        self.assertIn("Promotion refusée", output)
        self.assertNotIn("dags/prod/", self.git("ls-tree", "-r", "--name-only", "main", cwd=self.remote))

    def test_does_not_remove_unmanaged_legacy_dag(self):
        self.write_remote("stations.py", "# DAG écrit à la main\n")
        subprocess.run(self.stage_command("dev"), env=self.env, capture_output=True, check=True)
        result = subprocess.run(self.stage_command("prod"), env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Migration interrompue", result.stderr)
        self.assertEqual(self.git("show", "main:stations.py", cwd=self.remote), "# DAG écrit à la main")

    def test_repeat_publish_makes_one_commit(self):
        for _ in range(2):
            subprocess.run(self.command, env=self.env, capture_output=True, check=True)
        self.assertEqual(self.git("rev-list", "--count", "main", cwd=self.remote), "2")
        self.assertEqual(self.git("show", "main:stations.py", cwd=self.remote), "version = 2")
        self.assertIn("a" * 40, self.git("log", "-1", "--format=%s", cwd=self.remote))

    def test_concurrent_other_job_is_preserved(self):
        status, output = self.publish_during_update("other.py", "version = 3\n")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.git("show", "main:other.py", cwd=self.remote), "version = 3")
        self.assertEqual(self.git("show", "main:stations.py", cwd=self.remote), "version = 2")

    def test_concurrent_same_job_cannot_be_overwritten(self):
        status, output = self.publish_during_update("stations.py", "version = 3\n")
        self.assertNotEqual(status, 0, output)
        self.assertEqual(self.git("show", "main:stations.py", cwd=self.remote), "version = 3")

    def test_concurrent_identical_job_is_already_published(self):
        status, output = self.publish_during_update("stations.py", self.dag.read_text())
        self.assertEqual(status, 0, output)
        self.assertEqual(self.git("rev-list", "--count", "main", cwd=self.remote), "2")
