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

`EvaluateSourceUsage` applique `SourceUsagePolicy` à la décision courante lue depuis `SourceAuthorizationRepository` : appartenance à la source demandée, statut de gouvernance, échéance de revue, statut opérationnel lorsque l'opération nécessite un accès réseau, puis tuple exact méthode/opération/type MIME/finalité. L'instant UTC d'évaluation est obtenu à l'exécution et ne peut pas être antidaté par la commande. `DISCOVER`, `FETCH_DETAILS` et `TRANSFER_MEDIA` exigent un statut opérationnel `ENABLED` ; les opérations locales comme `STORE_CONTENT` sont gouvernées par leur permission précise et ne sont pas bloquées par une indisponibilité réseau momentanée.

`RecordSourceAuthorizationRevision` enregistre une première décision ou ajoute une nouvelle version avec comparaison de la version attendue. Chaque snapshot conserve le statut, le nom de source, le périmètre approuvé exact, la référence/version de politique, les dates de revue, l'acteur et la justification. Les versions sont immuables ; la lecture courante et la relecture historique sont disponibles.

`ManageSourceGovernance` expose les opérations administratives `register_source`, `approve_source`, `request_review`, `suspend_source` et `reject_source`. L'inscription initiale crée obligatoirement une source `REVIEW_REQUIRED`, sans périmètre autorisé. Les approbations exigent un `ApprovedScope` précis et les références de politique ; les transitions répétées ou incompatibles sont refusées. Le service génère le numéro de version, l'horodatage et l'identité d'audit ; l'appelant fournit seulement la justification et les éléments d'examen. Chaque action est autorisée avant toute lecture du registre afin d'éviter les sondages d'existence par un acteur non autorisé.

`AuthenticatedActor` est le contrat d'identité émis après authentification par un adaptateur de confiance ; il ne contient jamais le jeton Bearer. `ProjectOwnerSourceGovernanceAuthorizer` vérifie l'égalité exacte entre issuer/subject et l'identité du propriétaire configurée. Les permissions sont séparées (`REGISTER_SOURCE`, `APPROVE_SOURCE`, `REQUEST_SOURCE_REVIEW`, `SUSPEND_SOURCE`, `REJECT_SOURCE`) ; la politique actuelle réserve toutes ces actions au propriétaire du projet. `SourceGovernanceSettings` lit `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT`. Si l'un des champs est absent/vide, toutes les actions administratives échouent de manière fermée. La référence inscrite dans `decided_by` est dérivée de manière non ambiguë du couple issuer/subject ; elle ne peut pas être choisie librement par la commande.

`PersistNormalizedSourceItem` lit et verrouille l'autorisation courante dans le même `CatalogUnitOfWork` que l'écriture catalogue. Il exige un droit exact `STORE_CONTENT` pour la source, la méthode, le type MIME et la finalité ; une révocation/suspension concurrente est sérialisée par le verrou de ligne. Si le contrôle échoue, aucune publication ni observation n'est écrite. Une fois autorisé, le cas d'usage réalise les branches CREATED/UNCHANGED/REVISED et enregistre l'observation dans la même transaction.

### Frontière HTTP d’authentification

Le port asynchrone `AccessTokenVerifier` reçoit un jeton Bearer et doit retourner un `AuthenticatedActor` uniquement après validation par un adaptateur de confiance. Pour un JWT signé, l’adaptateur devra notamment appliquer une liste d’algorithmes autorisés, vérifier la signature et les clés, l’issuer et l’audience exacts, `exp`, `nbf`, le type d’usage du jeton et les claims requis. Pour un jeton opaque, il devra utiliser le mécanisme d’introspection authentifié du fournisseur et vérifier au minimum son état actif, son issuer, son audience et son expiration. La découverte/rotation des clés et les pannes de vérification doivent échouer de manière fermée.

La dépendance FastAPI `get_authenticated_actor` extrait uniquement le schéma Bearer, délègue la validation au vérificateur injecté dans `app.state.access_token_verifier`, puis retourne l’acteur vérifié. Aucun jeton brut n’est exposé au code métier. Un en-tête absent ou un jeton invalide produit `401` avec `WWW-Authenticate: Bearer` ; un vérificateur absent ou temporairement indisponible produit `503`. Les six nouveaux tests HTTP vérifient ces comportements avec un double déterministe. Ce double ne constitue pas une preuve de validation cryptographique.

Limites actuelles : aucun fournisseur d’identité réel ni adaptateur JWT/OIDC/introspection n’est choisi ou configuré ; la validation cryptographique réelle du Bearer n’est donc pas implémentée. Le bootstrap ne renseigne pas encore `app.state.access_token_verifier`. Les cinq routes administratives FastAPI restent à construire et à protéger par `get_authenticated_actor`, puis par `ProjectOwnerSourceGovernanceAuthorizer`. Les identifiants du propriétaire doivent être configurés au déploiement. Le registre ne conserve pas encore le statut opérationnel des connecteurs. Les contrats communs des connecteurs, l’orchestration, l’extraction/validation, le cycle de vie du catalogue, les recommandations, la synchronisation, les autres routes API et les workers restent à construire.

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

La génération SQL offline de montée et de descente a été exécutée avec succès. Cinq tests d'intégration PostgreSQL sont présents : ils appliquent Alembic sur une base dédiée, vérifient les révisions/contraintes de matching, provoquent une course entre deux transactions, valident la relecture historique du catalogue, testent l'ingestion idempotente à partir du registre d'autorisations et exécutent le parcours administratif propriétaire (enregistrement, approbation, suspension et refus après suspension). Le 15 décembre 2026, les cinq tests ont réussi sur PostgreSQL 18.7 dans la base isolée `eventlink_test`. Les tests unitaires vérifient aussi les mappings, le DDL PostgreSQL compilé, les conversions de lignes et les frontières transactionnelles avec des doubles ; ils ne remplacent pas les tests d'intégration exécutés contre PostgreSQL.

### Persistance des publications et du catalogue canonique

Les migrations 0002_catalogue_entities et 0003_source_item_observations ajoutent six tables catalogue ; la migration 0004_source_auth_registry ajoute deux tables de gouvernance :

- source_items conserve l'identité d'une publication dans le périmètre d'une source et un pointeur vers sa version courante. Deux index uniques partiels distinguent l'identifiant externe de l'identité URL utilisée en repli.
- source_item_versions conserve les instantanés immuables : provenance du connecteur, URL d'origine, identifiants de requête/job, empreinte SHA-256, champs normalisés, langue, complétude et dates source. Une date calendrier reste un DATE, tandis qu'un instant reste un TIMESTAMPTZ.
- source_item_observations conserve chaque acquisition, y compris lorsqu'un connecteur retrouve un contenu inchangé. Chaque observation référence la version exacte de SourceItem ; une collecte répétée n'est donc pas confondue avec une nouvelle version du contenu.
- source_authorizations conserve l'identité de registre d'une source et le pointeur vers sa décision courante.
- source_authorization_versions conserve les décisions de gouvernance immuables : statut, périmètre exact JSONB, référence/version de politique, dates de revue, acteur et justification. Les clés étrangères différées protègent le pointeur courant ; les clés uniques et contrôles SQL protègent l'historique et les preuves obligatoires d'une approbation.
- canonical_opportunities conserve l'identité stable et le pointeur de version/statut courant.
- canonical_opportunity_versions conserve chaque instantané des champs descriptifs, statut et référence de preuve du statut.
- canonical_opportunity_source_links conserve les associations avec la version exacte du SourceItem et la version de l'opportunité où le lien apparaît. Une version historique du catalogue ne récupère donc pas silencieusement la version courante d'une publication.

SqlAlchemySourceItemRepository verrouille les clés d'identité source-scopées dans un ordre déterministe avant la recherche/création, rejette les identités ambiguës, et ajoute une version seulement si la version attendue est courante et que l'empreinte du contenu a changé. SqlAlchemyCanonicalOpportunityRepository conserve les versions descriptives/statut et les liens sources versionnés ; les liens historiques ne peuvent pas être supprimés par une révision ordinaire. Les mises à jour verrouillent l'agrégat avec SELECT ... FOR UPDATE et utilisent une version attendue.

SqlAlchemyCatalogUnitOfWork partage une unique AsyncSession entre les quatre repositories (autorisations, publications, observations d'acquisition et opportunités canoniques) et garantit commit ou rollback commun. Une ingestion peut ainsi lire/verrouiller l'autorisation courante et enregistrer publication, acquisition et rattachement canonique dans une seule transaction courte.

La migration 0002_catalogue_entities ajoute également les clés étrangères manquantes de match_candidates vers les versions exactes des deux entités, ainsi que celles des décisions et contraintes CANNOT_LINK vers les opportunités canoniques. La migration 0004_source_auth_registry protège le pointeur courant du registre d'autorisations par une clé étrangère composite différée. PostgreSQL empêche donc les références à des publications, opportunités ou décisions de gouvernance inexistantes.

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

Les cinq tests couvrent le cycle matching/contraintes/candidats, la sérialisation concurrente d'une paire, le versionnement SourceItem/opportunité, l'ingestion idempotente protégée par le registre et l'historique de gouvernance (enregistrement, approbation, suspension, lecture historique et refus d'une révision périmée). Ils sont ignorés automatiquement lorsque EVENTLINK_TEST_DATABASE_URL n'est pas configuré vers une base suffixée _test. Le nettoyage utilise TRUNCATE ... CASCADE uniquement après validation stricte du suffixe _test.

Validation du 15 décembre 2026 : 310 tests réussis, 94,84 % de couverture, cinq tests PostgreSQL réels sans skip, Ruff et Pyright strict sans erreur. Les quatre migrations Alembic ont été appliquées à PostgreSQL 18.7 sur `eventlink_test` (12 tables applicatives) ; les générations offline upgrade/downgrade et le build wheel/sdist passent également.
