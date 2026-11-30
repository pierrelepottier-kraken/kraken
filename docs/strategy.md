# Mes choix pour Kraken

**GitHub Actions pour la CI**

- Je connais déjà GitHub et je vois les résultats des tests directement dans ma PR. Le job des stations appelle le workflow de `kraken`, donc si je change une règle, je la change à un seul endroit. [Tests des images](https://github.com/pierrelepottier-kraken/kraken/actions/runs/46280510274)
- Avec Jenkins, je pourrais aussi partager la CI entre les dépôts, mais j’aurais un serveur de plus à installer et à maintenir. [Doc Jenkins](https://www.jenkins.io/doc/book/pipeline/shared-libraries/)

**Airflow pour lancer les jobs**

- Je garde le DAG du lab comme point de départ. Il prévoit déjà de lancer les stations à 6 h et de réessayer si le job échoue. [DAG des stations](https://github.com/pierrelepottier-kraken/kraken/blob/0d1b04e1777fdb594369aea35e8c54fa0e40ead7/airflow/dags/kraken_bootstrap.py)
- Dagster, pourquoi pas si plusieurs jobs dépendent un jour de `stations.parquet`. Mais on est partis sur Airflow dès le début et je ne connais pas encore Dagster. Changer maintenant, ce serait apprendre un nouvel outil et refaire la planification du lab. [Doc Dagster](https://docs.dagster.io/guides/build/assets/defining-assets)

**En solo**

- Je travaille seul, donc j’ouvre une PR et j’utilise le bypass de revue pour la fusionner. Je relis le diff et j’attends que les tests obligatoires passent.
- J’ai quand même Codex en copilot.
