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

Les ports et cas d'usage de découverte, extraction/validation, cycle de vie du catalogue, recommandations et synchronisation restent à construire. Les autres repositories et mappings métier, l'API, les connecteurs et les workers restent également à implémenter.

## Persistance PostgreSQL actuellement disponible

Le sous-domaine matching possède quatre mappings SQLAlchemy : match_candidates, opportunity_match_decisions, cannot_link_constraints et cannot_link_constraint_revisions. Les décisions et observations de candidats sont append-only. Les scores de similarité sont bornés à 18 décimales en cohérence avec NUMERIC(20, 18). L'agrégat de contrainte expose sa révision courante ; l'historique reste immuable. Les index partiels empêchent deux contraintes actives sur une même paire, et les clés étrangères composites garantissent la continuité des révisions au sein du même agrégat.

Les repositories asynchrones implémentent les ports applicatifs pour les décisions, les candidats et les contraintes. La mise à jour d'une contrainte verrouille l'agrégat avec SELECT ... FOR UPDATE et vérifie la révision attendue avant d'ajouter la suivante. Le SqlAlchemyMatchingUnitOfWork partage une seule AsyncSession, commence une transaction explicite et assure commit ou rollback avant de fermer la session.

Le moteur est limité à PostgreSQL avec Psycopg 3, un pool borné par processus, pool_pre_ping, paramètres SQL masqués dans les logs et autoflush=False. Alembic utilise une connexion de migration dédiée et exige la variable d'environnement EVENTLINK_DATABASE_URL.

Depuis backend/, après avoir configuré cette variable avec une URL de test autorisée, la migration s'exécute avec :

~~~bash
uv run alembic -c alembic.ini upgrade head
~~~

Pour examiner le DDL sans connexion réseau :

~~~bash
EVENTLINK_DATABASE_URL='postgresql+psycopg://user:password@127.0.0.1/database' uv run alembic -c alembic.ini upgrade head --sql
~~~

La génération SQL offline a été exécutée avec succès. Deux tests d'intégration PostgreSQL optionnels sont présents : ils appliquent Alembic sur une base dédiée et vérifient les révisions, l'unicité active et le verrou consultatif entre transactions concurrentes. Ils sont ignorés automatiquement tant que EVENTLINK_TEST_DATABASE_URL n'est pas défini vers une base dont le nom se termine par _test. Dans l'environnement actuel, la migration n'a pas été appliquée à une base PostgreSQL réelle : aucun compte de test autorisé n'est disponible. Les tests unitaires vérifient aussi les mappings, le DDL PostgreSQL compilé, les conversions de lignes et les frontières transactionnelles avec des doubles ; ils ne remplacent pas les tests d'intégration exécutés contre PostgreSQL.

La validation du 14 décembre 2026 passe sur 180 tests, 2 tests PostgreSQL ignorés faute de configuration, avec 94,44 % de couverture, Ruff et Pyright strict sans erreur.
