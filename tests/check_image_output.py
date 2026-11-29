"""Vérifie le résultat concret du job de démonstration dans le conteneur."""
import io
import json
import sys


def main():
    job_type = sys.argv[1]
    if job_type == "python":
        import pandas as pd

        stations = pd.read_parquet(io.BytesIO(sys.stdin.buffer.read()))
        assert stations["station_id"].tolist() == [1, 2, 3, 4, 5, 6, 8]
        assert stations["fill_rate"].tolist() == [0.35, 0.0, 1.0, 0.27, 0.6, 0.1, 0.55]
        print("Parquet vérifié : 7 stations et leurs taux de remplissage.")
    elif job_type == "dbt":
        results = json.load(sys.stdin)["results"]
        states = {entry["unique_id"]: entry["status"] for entry in results}
        assert states["model.kraken_demo.stations"] == "success", states
        assert states["test.kraken_demo.positive_bikes"] == "pass", states
        print("Rapport dbt vérifié : modèle construit, test SQL réussi.")
    elif job_type == "notebook":
        cell = json.load(sys.stdin)["cells"][0]
        assert cell["execution_count"] == 1
        value = cell["outputs"][0]["data"]["text/plain"]
        assert "".join(value) == "10", value
        print("Notebook exécuté vérifié : la cellule a calculé 10.")
    else:
        raise ValueError(f"Type inconnu : {job_type}")


if __name__ == "__main__":
    main()
