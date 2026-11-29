import argparse
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Détecte le type d’un dépôt de job Kraken.")
    parser.add_argument(
        "depot", type=Path, nargs="?", default=Path("."),
        help="racine du dépôt de job (par défaut, le dossier courant)",
    )
    repo = parser.parse_args().depot
    if not repo.is_dir():
        parser.error(f"dossier de job introuvable : {repo}")

    detected = []
    if (repo / "requirements.txt").is_file() and (repo / "app/main.py").is_file():
        detected.append("python")
    if (repo / "dbt_project.yml").is_file():
        detected.append("dbt")
    if (repo / "main.ipynb").is_file():
        detected.append("notebook")

    if len(detected) != 1:
        names = ", ".join(detected) or "aucun"
        print(
            f"kraken: le dépôt doit correspondre à exactement un type. Types détectés : {names}.",
            file=sys.stderr,
        )
        return 1

    print(detected[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
