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

Le domaine comprend les identifiants et objets-valeurs partagés, la gouvernance des sources, les identités/provenances/versionnements de `SourceItem` et le cycle de vie de `CanonicalOpportunity`. Le paquet `assertions` modélise les extractions explicites ou inférées, les évaluations de champs manquants ou contradictoires et des preuves localisables liées à une version de publication. Le paquet `matching` distingue les `MatchCandidate`, qui enregistrent les paires et versions remontées par la recherche, des décisions de rapprochement fondées sur des critères et références d'assertions. Un candidat ou un score de similarité seul ne justifie jamais une fusion. Les contraintes `CANNOT_LINK` sont symétriques et versionnées ; une paire active bloque toute décision `SAME_OPPORTUNITY` tant qu'une réévaluation décisive n'a pas produit une révision libérée. Leur collection doit être passée explicitement lors de chaque création de décision.

## Couche application actuellement disponible

La première tranche applicative comprend les contrats RecordOpportunityMatchDecisionCommand et ReleaseCannotLinkConstraintCommand, les résultats associés, les ports asynchrones de repositories, ainsi qu'un MatchingUnitOfWork qui garantit l'écriture atomique des décisions et révisions. Deux cas d'usage orchestrent l'enregistrement d'une décision avec chargement explicite des contraintes actives et la libération contrôlée d'une contrainte après réévaluation humaine. Des tests utilisent des dépôts en mémoire ; ils ne valident pas encore un adaptateur ou une transaction PostgreSQL réelle.

Les ports et cas d'usage de découverte, extraction/validation, cycle de vie du catalogue, recommandations et synchronisation restent à construire. Les implémentations des repositories, l'API, les migrations, les connecteurs et les workers restent également à implémenter.

La validation du 14 décembre 2026 passe sur 152 tests, avec 96,07 % de couverture, Ruff et Pyright strict sans erreur.
