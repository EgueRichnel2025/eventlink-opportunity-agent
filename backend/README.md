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

Le domaine comprend les identifiants et objets-valeurs partagés, la gouvernance des sources, les identités/provenances/versionnements de `SourceItem` et le cycle de vie de `CanonicalOpportunity`. Le paquet `assertions` modélise les extractions explicites ou inférées, les évaluations de champs manquants ou contradictoires et des preuves localisables liées à une version de publication. Le paquet `matching` enregistre les décisions de rapprochement avec leurs critères et références d'assertions ; un score de similarité seul ne peut jamais justifier une fusion. Les contraintes `CANNOT_LINK` sont symétriques et versionnées ; une paire active bloque toute décision `SAME_OPPORTUNITY` tant qu'une réévaluation décisive n'a pas produit une révision libérée. Leur collection doit être passée explicitement lors de chaque création de décision.

La validation du 14 décembre 2026 passe sur 130 tests, avec 95,49 % de couverture, Ruff et Pyright strict sans erreur. Les ports applicatifs, API, repositories, migrations, connecteurs et workers restent à implémenter.
