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

Le domaine comprend les identifiants et objets-valeurs partagés, la gouvernance des sources, les identités/provenances/versionnements de `SourceItem`, les observations de chaque acquisition via `SourceItemObservation` et le cycle de vie de `CanonicalOpportunity`. Le paquet `assertions` modélise les extractions explicites ou inférées, les évaluations de champs manquants ou contradictoires et des preuves localisables liées à une version de publication. Le paquet `matching` distingue les `MatchCandidate`, qui enregistrent les paires et versions remontées par la recherche, des décisions de rapprochement fondées sur des critères et références d'assertions. Un candidat ou un score de similarité seul ne justifie jamais une fusion. Les contraintes `CANNOT_LINK` sont symétriques et versionnées ; une paire active bloque toute décision `SAME_OPPORTUNITY` tant qu'une réévaluation décisive n'a pas produit une révision libérée. Leur collection doit être passée explicitement lors de chaque création de décision.

## Couche application actuellement disponible

La couche applicative comprend les contrats RecordOpportunityMatchDecisionCommand et ReleaseCannotLinkConstraintCommand, les résultats associés, les ports asynchrones de repositories et un MatchingUnitOfWork transactionnel. Deux cas d'usage orchestrent l'enregistrement d'une décision avec chargement explicite des contraintes actives et la libération contrôlée d'une contrainte après réévaluation humaine.

`EvaluateSourceUsage` applique `SourceUsagePolicy` avant une opération : il vérifie l'existence de l'autorisation, son appartenance à la source demandée, son statut, son échéance, le statut opérationnel lorsque l'opération nécessite un accès réseau, puis le tuple exact méthode/opération/type MIME/finalité. L'instant d'évaluation est obtenu à l'exécution et ne peut pas être antidaté par le contenu d'une commande. Une absence d'autorisation ou de type MIME est refusée explicitement. `DISCOVER`, `FETCH_DETAILS` et `TRANSFER_MEDIA` exigent un connecteur `ENABLED` ; les opérations locales comme `STORE_CONTENT` sont gouvernées par leur permission précise sans être bloquées par une indisponibilité réseau momentanée.

`PersistNormalizedSourceItem` exige une autorisation `STORE_CONTENT` pour la source et le type MIME exacts avant d'ouvrir son `CatalogUnitOfWork`. Il refuse les acquisitions sans cette permission, puis réalise les branches CREATED/UNCHANGED/REVISED et enregistre l'observation dans la même transaction. Les refus de gouvernance ne créent ni publication ni observation.

Limite actuelle : `SourceAuthorization` et `ApprovedScope` sont des objets du domaine, mais le registre et son repository ne sont pas encore persistés. Les cas d'usage reçoivent un snapshot fourni par un appelant interne de confiance ; il faudra le remplacer par une lecture du dernier état depuis un `SourceAuthorizationRepository` avant de brancher des connecteurs. Les contrats communs des connecteurs, l'orchestration, l'extraction/validation, le cycle de vie du catalogue, les recommandations, la synchronisation, l'API et les workers restent à construire.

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

La génération SQL offline de montée et de descente a été exécutée avec succès. Quatre tests d'intégration PostgreSQL sont présents : ils appliquent Alembic sur une base dédiée, vérifient les révisions/contraintes de matching, provoquent une course entre deux transactions, valident la relecture historique des SourceItems/opportunités et testent le cas d'usage applicatif d'ingestion normalisée et idempotente. Le 14 décembre 2026, les quatre tests ont réussi sur PostgreSQL 18.7 dans la base isolée `eventlink_test`. Les tests unitaires vérifient aussi les mappings, le DDL PostgreSQL compilé, les conversions de lignes et les frontières transactionnelles avec des doubles ; ils ne remplacent pas les tests d'intégration exécutés contre PostgreSQL.

### Persistance des publications et du catalogue canonique

Les migrations 0002_catalogue_entities et 0003_source_item_observations ajoutent six tables catalogue au total :

- source_items conserve l'identité d'une publication dans le périmètre d'une source et un pointeur vers sa version courante. Deux index uniques partiels distinguent l'identifiant externe de l'identité URL utilisée en repli.
- source_item_versions conserve les instantanés immuables : provenance du connecteur, URL d'origine, identifiants de requête/job, empreinte SHA-256, champs normalisés, langue, complétude et dates source. Une date calendrier reste un DATE, tandis qu'un instant reste un TIMESTAMPTZ.
- source_item_observations conserve chaque acquisition, y compris lorsqu'un connecteur retrouve un contenu inchangé. Chaque observation référence la version exacte de SourceItem ; une collecte répétée n'est donc pas confondue avec une nouvelle version du contenu.
- canonical_opportunities conserve l'identité stable et le pointeur de version/statut courant.
- canonical_opportunity_versions conserve chaque instantané des champs descriptifs, statut et référence de preuve du statut.
- canonical_opportunity_source_links conserve les associations avec la version exacte du SourceItem et la version de l'opportunité où le lien apparaît. Une version historique du catalogue ne récupère donc pas silencieusement la version courante d'une publication.

SqlAlchemySourceItemRepository verrouille les clés d'identité source-scopées dans un ordre déterministe avant la recherche/création, rejette les identités ambiguës, et ajoute une version seulement si la version attendue est courante et que l'empreinte du contenu a changé. SqlAlchemyCanonicalOpportunityRepository conserve les versions descriptives/statut et les liens sources versionnés ; les liens historiques ne peuvent pas être supprimés par une révision ordinaire. Les mises à jour verrouillent l'agrégat avec SELECT ... FOR UPDATE et utilisent une version attendue.

SqlAlchemyCatalogUnitOfWork partage une unique AsyncSession entre les trois repositories (publications, observations d'acquisition et opportunités canoniques) et garantit commit ou rollback commun. Une ingestion peut ainsi enregistrer publication, acquisition et rattachement canonique dans la même courte transaction.

La migration 0002_catalogue_entities ajoute également les clés étrangères manquantes de match_candidates vers les versions exactes des deux entités, ainsi que celles des décisions et contraintes CANNOT_LINK vers les opportunités canoniques. PostgreSQL empêche donc les références à des publications ou opportunités inexistantes.

### Commandes de migration et tests PostgreSQL

Depuis backend/, après configuration d'une URL de migration autorisée dans EVENTLINK_DATABASE_URL :

~~~bash
uv run alembic -c alembic.ini upgrade head
~~~

Les tests d'intégration nécessitent une base de test dédiée dont le nom se termine par _test :

~~~bash
EVENTLINK_TEST_DATABASE_URL='postgresql+psycopg://user:password@127.0.0.1/eventlink_test' \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run pytest -p pytest_asyncio.plugin \
  tests/integration/persistence
~~~

Les quatre tests couvrent le cycle matching/contraintes/candidats, la sérialisation concurrente d'une paire, le versionnement SourceItem/opportunité et le cas d'usage applicatif d'ingestion idempotente (création, contenu inchangé, contenu modifié). Ils sont ignorés automatiquement lorsque EVENTLINK_TEST_DATABASE_URL n'est pas configuré vers une base suffixée _test. Le nettoyage utilise TRUNCATE ... CASCADE uniquement après validation stricte du suffixe _test.

La validation du 14 décembre 2026 est suivie dans le journal d'implémentation ; elle inclut les tests PostgreSQL exécutés réellement, Ruff, Pyright strict, les migrations et la construction du paquet.
