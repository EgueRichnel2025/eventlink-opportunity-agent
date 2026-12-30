# Environnement de développement

## Prérequis

- Linux, macOS ou Windows avec un shell compatible Bash pour les scripts fournis.
- Git.
- `uv` installé et disponible dans `PATH`.
- Accès Internet pour télécharger le runtime Python et les dépendances verrouillées.

Le projet sélectionne Python `3.14.11` dans `backend/.python-version`. Le Python système n'a pas besoin d'être modifié : uv gère un interpréteur isolé et crée l'environnement du projet dans `backend/.venv/`.

## Installation

Depuis la racine du dépôt :

```bash
./scripts/development/install_dev.sh
```

Le script installe Python 3.14.11 si nécessaire, synchronise `backend/uv.lock` en mode `--locked` et affiche l'interpréteur effectivement utilisé. Les groupes par défaut `dev`, `test` et `security` sont installés. Le groupe `performance` (Locust) n'est pas installé par défaut.

## Contrôles qualité

Depuis la racine du dépôt :

```bash
./scripts/quality/check_all.sh
```

Ce script vérifie le verrou uv, Ruff (lint et format), Pyright strict et pytest avec couverture. Il utilise explicitement les plugins pytest déclarés par le projet ; l'auto-découverte est désactivée pour éviter le chargement accidentel de plugins fournis par l'environnement système (par exemple des plugins ROS présents sur certaines machines de développement).

Pour exécuter les contrôles séparément, depuis `backend/` :

```bash
uv lock --check
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv run --no-sync pyright
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest -p pytest_cov -p pytest_asyncio.plugin -q --cov=opportunity_agent --cov-report=term-missing
```

`--no-sync` évite de modifier implicitement l'environnement pendant une vérification. Après toute modification des dépendances, lancer l'installation synchronisée avec `scripts/development/install_dev.sh`, relire le diff de `pyproject.toml` et `uv.lock`, puis exécuter l'ensemble des contrôles.

## Tests d'intégration PostgreSQL

Les tests PostgreSQL exigent une base jetable distincte, avec un nom terminé par _test.
Les suites montent automatiquement le schéma jusqu'à la tête Alembic ; plusieurs tests
nettoient ensuite les tables métier avec TRUNCATE ... CASCADE. Ne réutilisez jamais la
base de développement, une base partagée ou une base de production.

Depuis backend/, configurez uniquement EVENTLINK_TEST_DATABASE_URL, puis lancez :

~~~bash
export EVENTLINK_TEST_DATABASE_URL='postgresql+psycopg://user:password@127.0.0.1/eventlink_integration_test'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest -p pytest_asyncio.plugin tests/integration/persistence -q
~~~

Pour la suite complète, conservez la même variable :

~~~bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest -p pytest_cov -p pytest_asyncio.plugin -q
~~~

Sans URL de test, les tests PostgreSQL sont ignorés ; le contrôle qualité standard reste
utile pour les autres tests, mais ne remplace pas cette validation réelle. Le 27 décembre
2026, les 12 tests d'intégration et les 995 tests de la suite complète ont réussi sur
l'environnement PostgreSQL de test isolé.

## État du backend

Le backend est initialisé, le package et les groupes de dépendances sont verrouillés. Les fondations du domaine comprennent les UUIDv7, les objets-valeurs partagés, la gouvernance des sources, les publications SourceItem, le cycle de vie des opportunités canoniques, les assertions d'extraction versionnées et les décisions de matching fondées sur des critères explicites. La couche application contient les premiers contrats, ports et cas d'usage pour le matching, la libération contrôlée des contraintes, les transitions administratives de gouvernance (enregistrer, approuver, demander une revue, suspendre, rejeter) et la persistance idempotente d'un SourceItem déjà normalisé, protégée par un droit explicite STORE_CONTENT. La persistance PostgreSQL du matching, du catalogue et de la gouvernance comprend douze mappings SQLAlchemy, des repositories asynchrones pour les décisions, candidats, contraintes, autorisations, SourceItems, observations d'acquisition et opportunités canoniques, ainsi que deux Unit of Work transactionnels. L'authentification JWT/JWKS est implémentée avec PyJWT/httpx : allow-list RS256/ES256, vérification de signature, issuer/audience, expiration, not-before, type Bearer, scopes configurables, cache JWKS, rotation et échec fermé. `install_access_token_verifier` installe ce composant uniquement lorsque issuer, audience et URL JWKS sont fournis ; autrement les routes protégées répondent `503`. Le routeur FastAPI expose les cinq opérations de gouvernance, protégées par l'identité vérifiée puis par le contrôle propriétaire. Les tests cryptographiques utilisent des clés générées et un JWKS simulé ; les tests HTTP utilisent un faux vérificateur. Aucun fournisseur réel ni identifiant de déploiement n'est configuré. Les statuts opérationnels persistants, les connecteurs, l'extraction/validation et la consolidation du catalogue, les autres agrégats et les services Compose restent à construire.

Le détail des travaux et des contrôles est tenu dans [`implementation-log.md`](implementation-log.md).


Configuration du propriétaire pour les décisions de gouvernance : `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT`. Les deux doivent correspondre aux claims `iss`/`sub` d'une identité vérifiée par le futur adaptateur d'authentification. Si l'une des valeurs manque ou est vide, les actions de gouvernance sont refusées. Aucun jeton ou secret n'est stocké dans ces paramètres.


### Configuration JWT/JWKS (aucun fournisseur préconfiguré)

Avant d'activer une API protégée, définir les coordonnées réelles du fournisseur d'identité dans l'environnement du déploiement :

- `ACCESS_TOKEN_ISSUER` : valeur exacte du claim `iss` ;
- `ACCESS_TOKEN_AUDIENCE` : audience de cette API ;
- `ACCESS_TOKEN_JWKS_URL` : endpoint HTTPS qui publie les clés publiques ;
- `ACCESS_TOKEN_ALGORITHMS` : allow-list JSON, par défaut `["RS256"]` ;
- `ACCESS_TOKEN_REQUIRED_SCOPES` : liste JSON optionnelle, par exemple `["source:governance:write"]` ;
- `ACCESS_TOKEN_TOKEN_TYPE_CLAIM` et `ACCESS_TOKEN_EXPECTED_TOKEN_TYPE` : claim d'usage et valeur attendue, par défaut `typ` et `Bearer`.

La configuration propriétaire reste séparée : `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT` doivent correspondre exactement aux claims vérifiés `iss` et `sub`. Ne pas mettre de jeton, secret client ou clé privée dans ces variables. Le vérificateur JWKS n'utilise que les clés publiques du endpoint ; l'URL doit provenir d'une configuration de déploiement de confiance.
