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

## État du backend

Le backend est initialisé, le package et les groupes de dépendances sont verrouillés. Les fondations du domaine comprennent les UUIDv7, les objets-valeurs partagés, la gouvernance des sources, les publications SourceItem, le cycle de vie des opportunités canoniques, les assertions d'extraction versionnées et les décisions de matching fondées sur des critères explicites. La couche application contient les premiers contrats, ports et cas d'usage pour le matching, la libération contrôlée des contraintes, les transitions administratives de gouvernance (enregistrer, approuver, demander une revue, suspendre, rejeter) et la persistance idempotente d'un SourceItem déjà normalisé, protégée par un droit explicite STORE_CONTENT. La persistance PostgreSQL du matching, du catalogue et de la gouvernance comprend douze mappings SQLAlchemy, des repositories asynchrones pour les décisions, candidats, contraintes, autorisations, SourceItems, observations d'acquisition et opportunités canoniques, ainsi que deux Unit of Work transactionnels. La frontière HTTP Bearer est maintenant préparée : `AccessTokenVerifier` définit le port de vérification et `get_authenticated_actor` convertit un Bearer en `AuthenticatedActor` seulement via un vérificateur injecté ; les cas absents/invalide donnent `401`, tandis qu'un vérificateur absent ou indisponible donne `503`. Cette frontière est testée avec un faux vérificateur, sans prétendre remplacer la validation réelle. Le registre et la façade administrative propriétaire sont implémentés. Le fournisseur d'identité, l'adaptateur cryptographique réel, son injection au bootstrap, les routes administratives HTTP, les statuts opérationnels persistants, les connecteurs, l'extraction/validation et la consolidation du catalogue, les autres agrégats et les services Compose restent à construire.

Le détail des travaux et des contrôles est tenu dans [`implementation-log.md`](implementation-log.md).


Configuration du propriétaire pour les décisions de gouvernance : `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT`. Les deux doivent correspondre aux claims `iss`/`sub` d'une identité vérifiée par le futur adaptateur d'authentification. Si l'une des valeurs manque ou est vide, les actions de gouvernance sont refusées. Aucun jeton ou secret n'est stocké dans ces paramètres.
