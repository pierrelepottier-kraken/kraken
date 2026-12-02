# Architecture de Kraken

![Du dépôt de job jusqu’aux volumes Docker du Mac, en passant par les contrôles de Kraken, GHCR et les DAG dev puis prod.](architecture.svg)

Sur une **PR**, Kraken valide le manifeste s’il existe, teste le job et construit son image. Sur **main**, la CI publie l’image sur GHCR. Un dépôt qui contient `kraken.yml` obtient aussi ses DAG Airflow. Le tag de l’image identifie le commit et son digest `sha256` fixe le contenu exact exécuté en dev puis en prod.

## Ce que la CI vérifie

| Type détecté à la racine | Contrôles sur le runner GitHub | Artefact d’un run des stations |
|---|---|---|
| Python · `requirements.txt` et `app/main.py` | Ruff vérifie le code. Pytest lance les tests du dépôt. | [Rapport JUnit](https://github.com/pierrelepottier-kraken/stations-python/actions/runs/46850822530/artifacts/15590034705) |
| dbt · `dbt_project.yml` | SQLFluff vérifie le SQL. `dbt build` charge les seeds du projet, construit ses modèles dans DuckDB et joue ses tests de données. | [Résultats et manifeste dbt](https://github.com/pierrelepottier-kraken/stations-dbt/actions/runs/46850799235/artifacts/15590585762) |
| Notebook · `main.ipynb` | nbQA lance Ruff sur le code des cellules. Papermill exécute le notebook de bout en bout. Une cellule en erreur fait échouer la CI. | [Notebook avec ses résultats](https://github.com/pierrelepottier-kraken/stations-notebook/actions/runs/46850887573/artifacts/15589093884) |

Si zéro ou plusieurs types correspondent, la CI s’arrête. Le runner récupère le dépôt du job par checkout. Les actions de Kraken fournissent les scripts et Dockerfiles à la révision du workflow appelé. Si le job fournit son propre Dockerfile, Kraken le construit. Sinon, Kraken utilise la recette `standalone` du type détecté.

## Où retrouver une image ou un résultat

| Ce que tu cherches | Où l’ouvrir | Exemple |
|---|---|---|
| Le **package** que Docker télécharge pour lancer le job | Organisation → **Packages** | L’image GHCR `stations-python` et ses versions. [Packages de l’organisation](https://github.com/orgs/pierrelepottier-kraken/packages) |
| L’**artefact** produit pendant un test | Dépôt du job → **Actions** → un run → **Artifacts** | Le fichier `junit.xml` indique quels tests Python ont réussi. [Run des stations](https://github.com/pierrelepottier-kraken/stations-python/actions/runs/46850822530) |
| La **sortie** du job Python exécuté en prod | Docker Desktop sur le Mac → **Volumes** → `kraken-stations-python-output-prod` → **Data** | `stations.parquet`, écrit par le conteneur lancé par Airflow. |

[Brancher un dépôt, déployer et lire ses résultats](deployer-stations.md)
