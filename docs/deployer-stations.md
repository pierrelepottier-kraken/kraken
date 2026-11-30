# Déployer le job des stations

1. Dans `stations-python`, une PR lance la détection, la validation de `kraken.yml`, Ruff, pytest et la construction de l’image. Le rapport `junit` se télécharge depuis le run GitHub Actions.
2. Une fois la PR fusionnée, la CI refait ces contrôles et publie l’image sur GHCR avec le SHA du commit de `main`. Le job utilise le Dockerfile Python de Kraken et embarque son propre code et son CSV.
3. La CI traduit le manifeste en DAG et pousse `stations-python.py` dans `deployments/main` avec sa clé SSH. Le DAG contient le tag exact de l’image.
4. Sur le Mac, Docker Desktop doit tourner. Depuis le dépôt `kraken`, lancer `docker compose -f airflow/docker-compose.yml up -d --build`. Le service `git-sync` surveille `deployments/main` toutes les 30 secondes. Airflow charge le DAG et le planifie automatiquement. [Airflow local](http://localhost:8080)

Le manifeste des stations prévoit un run quotidien à **6 h UTC**. En cas d’échec, Airflow peut réessayer deux fois, à cinq minutes d’intervalle. Chaque tentative dispose de trente minutes.

Pour choisir où le job écrit son Parquet, modifier `env.OUTPUT_DIR` dans le `kraken.yml` des stations. Donner un dossier absolu du conteneur réservé aux résultats, par exemple `/resultats`. La recette Python de Kraken prépare ce dossier dans l’image. À chaque run, Airflow demande à Docker d’y monter le volume `kraken-stations-python-output` avant de lancer le job. Le volume garde son nom et son contenu quand le chemin change. Chaque run réussi remplace `stations.parquet`.

Si un autre job Python utilise un Dockerfile indépendant des images Kraken, sa recette reçoit le même argument de build `KRAKEN_OUTPUT_DIR`. Elle doit y préparer un dossier accessible en écriture à son utilisateur.

## Vérifier une exécution

- Dans Airflow, ouvrir `stations-python`, puis le run et les logs de la tâche `run_job`. Le tag de l’image correspond au commit du job. La ligne `Written:` indique le chemin du Parquet dans le dossier choisi.
- Pour lire le fichier sur le Mac après le run, lancer ces commandes depuis le dépôt `stations-python`. Utiliser le SHA affiché par le run si `HEAD` a avancé.

```bash
sha=$(git rev-parse HEAD)
docker run --rm --entrypoint python \
  -v kraken-stations-python-output:/resultat:ro \
  "ghcr.io/pierrelepottier-kraken/stations-python:$sha" \
  -c 'import pandas as pd; d = pd.read_parquet("/resultat/stations.parquet"); print(d[["name", "fill_rate", "status"]].to_string(index=False))'
```

Avec le CSV du lab, on retrouve sept stations. Quinconces est vide, Gare Saint-Jean est pleine et Mériadeck est écartée car sa capacité est nulle.

Le dépôt s’appelait `kraken-bootstrap` lors du premier déploiement. Le commit `7a0e95b` permet de retrouver le rapport des cinq tests et le DAG publié sous ce nom. [Run GitHub Actions](https://github.com/pierrelepottier-kraken/stations-python/actions/runs/46308496359) · [Rapport JUnit](https://github.com/pierrelepottier-kraken/stations-python/actions/runs/46308496359/artifacts/15328699052) · [DAG publié par la CI](https://github.com/pierrelepottier-kraken/deployments/blob/168820d88cbd928752345d94dd7996a6d9abf87f/kraken-bootstrap.py)

## Revenir à la version précédente

Dans `deployments`, ouvrir une PR avec un `git revert` du commit de déploiement à annuler. Après fusion, `git-sync` récupère l’ancienne définition. Si le job avait déjà été déployé, le prochain run utilise le SHA d’image précédent. Le Parquet est mis à jour lorsqu’un run aboutit.
