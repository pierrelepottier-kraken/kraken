import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DETECTOR = Path(__file__).resolve().parents[1] / "scripts" / "detect.py"


def run_detector(*files: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        for name in files:
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        return subprocess.run(
            [sys.executable, str(DETECTOR), str(repo)], capture_output=True, text=True
        )


class DetectTests(unittest.TestCase):
    def test_python(self):
        result = run_detector("requirements.txt", "app/main.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "python")

    def test_dbt(self):
        result = run_detector("dbt_project.yml", "requirements.txt")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "dbt")

    def test_notebook(self):
        result = run_detector("main.ipynb", "requirements.txt")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "notebook")

    def test_no_matching_type(self):
        for files in [(), ("requirements.txt",), ("app/main.py",), ("examples/main.ipynb",)]:
            with self.subTest(files=files):
                result = run_detector(*files)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("aucun", result.stderr)

    def test_multiple_matching_types(self):
        result = run_detector("requirements.txt", "app/main.py", "dbt_project.yml")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("python", result.stderr)
        self.assertIn("dbt", result.stderr)
