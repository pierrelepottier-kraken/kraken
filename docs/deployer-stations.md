# Déployer un job avec Kraken

## Brancher un dépôt

1. Reprends `.github/workflows/ci.yml` des stations. Il appelle Kraken sur les push et les PR et transmet les deux secrets de déploiement par leur nom. [Workflow des stations](https://github.com/pierrelepottier-kraken/stations-python/blob/main/.github/workflows/ci.yml)
2. Protège `main` avec une PR et les contrôles obligatoires `kraken / lint-test` et `kraken / build-push`.
3. Pour planifier le job dans Airflow, ajoute `kraken.yml` à sa racine. Sans manifeste, une fusion sur `main` publie simplement l’image.

Pour contrôler les données d’un job Python, ajoute les tests dans `tests/test_quality.py`. Kraken les lance après les tests unitaires. Si un contrôle échoue, `kraken / lint-test` bloque la fusion. Le rapport `junit-quality.xml` reste disponible dans **Actions → run → Artifacts → junit**.

Voici le manifeste de `stations-python`.

```yaml
schedule: '0 6 * * *'     # tous les jours à 6 h UTC
retries: 2                # nouvelles tentatives, défaut 0
retry_delay_minutes: 5    # attente entre deux tentatives, défaut 5
timeout_minutes: 30       # limite par tentative, défaut 60
env:
  OUTPUT_DIR: /job/output
```

Seul `schedule` est obligatoire. `env` contient des valeurs non secrètes et vaut `{}` par défaut. Quand `OUTPUT_DIR` est renseigné, Kraken y monte le volume de l’environnement. Un Dockerfile Python personnalisé doit préparer ce dossier en écriture pour son utilisateur avec l’argument de build `KRAKEN_OUTPUT_DIR`.

## Configurer les deux clés

Dans `deployments → Settings → Deploy keys`, autorise les deux clés publiques en écriture. Dans chaque dépôt de job à déployer, place chaque clé privée au bon endroit.

| Cible Airflow | Secret GitHub | Qui déclenche le déploiement ? |
|---|---|---|
| Dev | `KRAKEN_DEPLOY_KEY` dans **Settings → Secrets and variables → Actions** | La CI, automatiquement sur `main`. |
| Prod | `KRAKEN_PROD_DEPLOY_KEY` dans **Settings → Environments → prod → Environment secrets** | Le reviewer approuve la promotion dans Actions. |

Seule la prod utilise un environnement GitHub protégé. Limite-le à `main`, active **Required reviewers** et désactive le contournement administrateur. En solo, sélectionne ton compte et laisse **Prevent self-review** décoché.

Après la fusion, tu peux ouvrir le Parquet de dev. Pendant ce contrôle, le déploiement prod attend et Airflow continue à utiliser la version déjà en prod. Ton approbation autorise le job de promotion à démarrer et à recevoir sa clé. Les deux clés SSH peuvent écrire dans tout le dépôt `deployments`. C’est le workflow qui dirige chaque publication vers son dossier. [Règles des environnements GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

## Vérifier dev, puis promouvoir

1. Démarre Docker Desktop. Depuis `kraken`, lance `docker compose -f airflow/docker-compose.yml up -d --build`.
2. Fusionne une PR verte du job. Sur `main`, Kraken publie l’image, puis écrit le DAG dans `deployments/dags/dev/`. Dans Airflow, ouvre `stations-python-dev`, puis le run et les logs de `run_job`. Le tag `commit:<sha>` permet de retrouver la version. [Airflow local](http://localhost:8080)
3. Contrôle le Parquet de dev. Dans le run GitHub Actions, choisis **Review deployments → prod → Approve and deploy**. Kraken vérifie que le commit est encore en tête de `main` et que dev utilise le même digest. La CI publie alors `dags/prod/stations-python-prod.py`. Airflow le récupère au prochain passage de `git-sync`.

Dans **Docker Desktop → Volumes**, ouvre le volume voulu, puis **Data → stations.parquet**.

| DAG Airflow | Volume Docker |
|---|---|
| `stations-python-dev` | `kraken-stations-python-dev-output` |
| `stations-python-prod` | `kraken-stations-python-output-prod` |

Les anciens volumes `kraken-stations-<type>-output` conservent une copie des résultats au moment de la migration. Les nouveaux runs de prod écrivent dans les volumes suffixés `-prod`. Le CSV Python du lab donne sept stations. Les templates du prof sans `OUTPUT_DIR` gardent leurs artefacts de CI dans Actions. Leurs fichiers produits dans Airflow disparaissent avec le conteneur après un run réussi.

Pour lire le fichier sur le Mac, copie la référence complète de la ligne `image=` du DAG choisi.

```sh
image='COLLER_LA_REFERENCE_DU_DAG'
volume=kraken-stations-python-dev-output
docker run --rm --entrypoint python -v "$volume:/resultat:ro" "$image" \
  -c 'import pandas as pd; print(pd.read_parquet("/resultat/stations.parquet")[["name", "fill_rate", "status"]])'
```

## Rollback

Dans le **dépôt source du job**, crée une branche depuis `main` à jour et lance `git revert <sha-du-changement>`. Fusionne la PR verte. La CI rétablit le code ou l’horaire avec **le nouveau SHA du revert**. Vérifie dev et approuve prod. Une modification faite uniquement dans `deployments` serait écrasée au prochain déploiement du job.
