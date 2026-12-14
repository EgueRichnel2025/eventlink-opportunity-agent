# Backend Python

Projet Python unique d'EventLink Opportunity Agent. Le code est organisé sous `src/opportunity_agent/` avec des frontières explicites entre API, application, domaine, connecteurs, IA, intégrations, persistance, messagerie, planification, configuration, observabilité et bootstrap.

## Environnement

- Python de référence : `3.14.11`, géré par uv et sélectionné par `.python-version`.
- Plage déclarée : `>=3.14,<3.15`.
- `pyproject.toml` est la source unique des dépendances et outils ; `uv.lock` verrouille leur résolution.
- `.venv/` est local et ne doit jamais être versionné.

## Commandes

Depuis la racine du dépôt :

```bash
./scripts/development/install_dev.sh
./scripts/quality/check_all.sh
```

Les commandes individuelles sont décrites dans [`docs/development/setup.md`](../docs/development/setup.md). Les groupes `performance` et les dépendances spécialisées lourdes (extraction documentaire, navigateur et fournisseurs IA) sont installés séparément lorsqu'un composant les nécessite. Les services PostgreSQL et RabbitMQ ne sont pas démarrés par les commandes de qualité ; leur environnement Compose sera défini et validé dans `infrastructure/`.

## Domaine actuellement disponible

Le package comprend les identifiants partagés et objets-valeurs, la gouvernance des sources, les identités/provenances/versionnements de `SourceItem` et le cycle de vie de `CanonicalOpportunity`. Ces modules sont couverts par les tests unitaires et d'architecture. Les ports applicatifs, API, repositories, migrations, connecteurs et workers restent à implémenter.
