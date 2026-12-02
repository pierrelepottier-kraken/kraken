# Mes choix pour Kraken

**GitHub Actions**

- Je connais déjà GitHub. Je vois le résultat des tests dans ma PR, et mes dépôts appellent tous le même workflow. Une règle de CI se change dans Kraken. [Workflow partagé](../.github/workflows/kraken.yml)
- Jenkins permet aussi de partager la CI, mais j’aurais un serveur de plus à installer et à maintenir. [Doc Jenkins](https://www.jenkins.io/doc/book/pipeline/shared-libraries/)

**Airflow**

- Je reprends le planning et les retries du lab. Si je veux lancer les stations plus tôt, je change l’horaire dans le manifeste. La CI génère les deux DAG. [Manifeste des stations](https://github.com/pierrelepottier-kraken/stations-python/blob/main/kraken.yml)
- Dagster, pourquoi pas si plusieurs jobs dépendent un jour du Parquet. Pour ce projet, on est partis sur Airflow dès le début. Je devrais apprendre Dagster et refaire la planification. [Doc Dagster](https://docs.dagster.io/guides/build/assets/defining-assets)

**En solo**

- Je relis ma PR, j’attends les checks obligatoires et j’utilise le bypass de revue pour fusionner. Dev part automatiquement. Je vérifie le résultat dans Airflow avant d’approuver la prod.
- J’ai quand même Codex en copilot.
