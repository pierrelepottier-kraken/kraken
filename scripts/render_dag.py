"""Valide le manifeste d'un dépôt de job et génère son DAG Airflow."""
import argparse
import json
from pathlib import Path
import re
import sys

from croniter import croniter
from jsonschema import Draft202012Validator, FormatChecker
import yaml


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "kraken.schema.json"
FORMATS = FormatChecker()


@FORMATS.checks("cron")
def is_cron(value) -> bool:
    return not isinstance(value, str) or croniter.is_valid(value, strict=True)


def load_manifest(path: Path) -> dict:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    for error in Draft202012Validator(schema, format_checker=FORMATS).iter_errors(manifest):
        raise ValueError(f"{error.json_path} : {error.message}")

    defaults = {key: prop["default"] for key, prop in schema["properties"].items() if "default" in prop}
    return defaults | manifest


def render_dag(manifest: dict, job: str, image: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", job):
        raise ValueError("nom de dépôt invalide")
    if not re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*:[a-f0-9]{40}", image):
        raise ValueError("l'image doit être taguée avec le SHA complet du commit")

    sha = image.rsplit(":", 1)[1]
    imports = ""
    mount = ""
    if manifest["env"].get("OUTPUT_DIR") == "/job/output":
        imports = "from docker.types import Mount\n"
        volume = f"kraken-{job}-output"
        mount = f'        mounts=[Mount(target="/job/output", source={volume!r}, type="volume")],\n'

    return f'''# Généré par Kraken à partir du manifeste du dépôt {job}.
from datetime import datetime, timedelta, timezone

from airflow.providers.docker.operators.docker import DockerOperator
from airflow.sdk import DAG, literal
{imports}
with DAG(
    dag_id={job!r},
    schedule={manifest["schedule"]!r},
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    tags=["kraken", {sha!r}],
) as dag:
    DockerOperator(
        task_id="run_job",
        image={image!r},
        environment=literal({manifest["env"]!r}),
{mount}        retries={int(manifest["retries"])},
        retry_delay=timedelta(minutes={int(manifest["retry_delay_minutes"])}),
        execution_timeout=timedelta(minutes={int(manifest["timeout_minutes"])}),
        force_pull=True,
        mount_tmp_dir=False,
        auto_remove="success",
    )
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    validate = modes.add_parser("validate", help="vérifier un manifeste avant la fusion")
    validate.add_argument("manifest", type=Path)
    render = modes.add_parser("render", help="générer le DAG d'un job")
    render.add_argument("manifest", type=Path)
    render.add_argument("--job", required=True)
    render.add_argument("--image", required=True)
    render.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        manifest = load_manifest(args.manifest)
        if args.mode == "render":
            code = render_dag(manifest, args.job, args.image)
            args.output.write_text(code, encoding="utf-8")
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"kraken: {args.manifest}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
