import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.render_dag import load_manifest, render_dag


RENDERER = Path(__file__).resolve().parents[1] / "scripts" / "render_dag.py"
IMAGE = "localhost:5000/demo/stations:" + "a" * 40


class ManifestTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "kraken.yml"

    def manifest(self, fields):
        self.path.write_text(json.dumps(fields), encoding="utf-8")
        return load_manifest(self.path)

    def test_minimum_manifest(self):
        config = self.manifest({"schedule": "0 6 * * *"})
        self.assertEqual(config, {
            "schedule": "0 6 * * *", "retries": 0, "retry_delay_minutes": 5,
            "timeout_minutes": 60, "env": {},
        })
        dag = render_dag(config, "stations", IMAGE)
        self.assertNotIn("Mount(", dag)
        self.assertIn("is_paused_upon_creation=False", dag)
        self.assertIn("max_active_runs=1", dag)

    def test_invalid_manifests(self):
        for fields in [
            {}, {"schedule": "61 25 * * *"}, {"schedule": "0 0 31 2 *"},
            {"schedule": None}, {"schedule": "@reboot"},
            {"schedule": "0 6 * * *", "retriez": 1},
            {"schedule": "0 6 * * *", "retries": -1},
            {"schedule": "0 6 * * *", "retry_delay_minutes": 0},
            {"schedule": "0 6 * * *", "timeout_minutes": 1.5},
            {"schedule": "0 6 * * *", "env": {"PORT": 5432}},
            {"schedule": "0 6 * * *", "env": {"BAD=KEY": "value"}},
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.manifest(fields)

    def test_render_preserves_schedule_image_options_and_literal_env(self):
        env = {"OUTPUT_DIR": "/job/output", "EXAMPLE": "a'b\n{{ ds }}"}
        config = self.manifest({
            "schedule": "0 8 * * 1-5", "retries": 2, "retry_delay_minutes": 7,
            "timeout_minutes": 42, "env": env,
        })
        code = render_dag(config, "stations", IMAGE)
        ast.parse(code)
        self.assertIn("schedule='0 8 * * 1-5'", code)
        self.assertIn(f"image={IMAGE!r}", code)
        self.assertIn('tags=["kraken", ' + repr("a" * 40) + "]", code)
        self.assertIn("retries=2", code)
        self.assertIn("retry_delay=timedelta(minutes=7)", code)
        self.assertIn("execution_timeout=timedelta(minutes=42)", code)
        self.assertIn(f"environment=literal({env!r})", code)
        self.assertIn("source='kraken-stations-output'", code)

    def test_cli_rejects_floating_image_without_replacing_the_dag(self):
        self.path.write_text('schedule: "0 6 * * *"\n', encoding="utf-8")
        output = self.path.with_suffix(".py")
        output.write_text("# dernière version valide\n", encoding="utf-8")
        command = [sys.executable, str(RENDERER), "render", str(self.path),
                   "--job", "stations", "--image", "ghcr.io/demo/stations:latest", "--output", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA complet", result.stderr)
        self.assertEqual(output.read_text(encoding="utf-8"), "# dernière version valide\n")


if __name__ == "__main__":
    unittest.main()
