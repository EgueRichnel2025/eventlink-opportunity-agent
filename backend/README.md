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

EvaluateSourceUsage applique SourceUsagePolicy à la décision courante lue depuis SourceAuthorizationRepository et au dernier état technique lu depuis SourceOperationalStateRepository : appartenance à la source demandée, statut de gouvernance, échéance de revue, état opérationnel lorsque l'opération nécessite un accès réseau, puis tuple exact méthode/opération/type MIME/finalité. L'état opérationnel n'est plus injecté dans la commande du précontrôle : une absence d'observation persistée est traitée comme non opérationnelle. L'instant UTC d'évaluation est obtenu à l'exécution et ne peut pas être antidaté par la commande. DISCOVER, FETCH_DETAILS et TRANSFER_MEDIA exigent un statut opérationnel ENABLED ; les opérations locales comme STORE_CONTENT sont gouvernées par leur permission précise et ne sont pas bloquées par une indisponibilité réseau momentanée.

`RecordSourceAuthorizationRevision` enregistre une première décision ou ajoute une nouvelle version avec comparaison de la version attendue. Chaque snapshot conserve le statut, le nom de source, le périmètre approuvé exact, la référence/version de politique, les dates de revue, l'acteur et la justification. Les versions sont immuables ; la lecture courante et la relecture historique sont disponibles.
RecordSourceOperationalStatus enregistre le dernier état technique d'une source (ENABLED, DEGRADED, RATE_LIMITED, AUTH_REQUIRED, UNAVAILABLE, DISABLED) avec une version, l'instant d'observation, le reporter interne et une justification. Cette donnée mutable est persistée dans source_operational_states, distincte des révisions immuables de gouvernance ; les mises à jour utilisent un verrou de ligne et une comparaison de version. Le cas d'usage est interne et n'a pas de route HTTP publique : les futurs connecteurs/moniteurs devront authentifier leur reporter avant de l'appeler. Le registre conserve le dernier état et ses métadonnées, pas un historique exhaustif de chaque ping de santé.

`ManageSourceGovernance` expose les opérations administratives `register_source`, `approve_source`, `request_review`, `suspend_source` et `reject_source`. L'inscription initiale crée obligatoirement une source `REVIEW_REQUIRED`, sans périmètre autorisé. Les approbations exigent un `ApprovedScope` précis et les références de politique ; les transitions répétées ou incompatibles sont refusées. Le service génère le numéro de version, l'horodatage et l'identité d'audit ; l'appelant fournit seulement la justification et les éléments d'examen. Chaque action est autorisée avant toute lecture du registre afin d'éviter les sondages d'existence par un acteur non autorisé.

`AuthenticatedActor` est le contrat d'identité émis après authentification par un adaptateur de confiance ; il ne contient jamais le jeton Bearer. `ProjectOwnerSourceGovernanceAuthorizer` vérifie l'égalité exacte entre issuer/subject et l'identité du propriétaire configurée. Les permissions sont séparées (`REGISTER_SOURCE`, `APPROVE_SOURCE`, `REQUEST_SOURCE_REVIEW`, `SUSPEND_SOURCE`, `REJECT_SOURCE`) ; la politique actuelle réserve toutes ces actions au propriétaire du projet. `SourceGovernanceSettings` lit `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT`. Si l'un des champs est absent/vide, toutes les actions administratives échouent de manière fermée. La référence inscrite dans `decided_by` est dérivée de manière non ambiguë du couple issuer/subject ; elle ne peut pas être choisie librement par la commande.

`PersistNormalizedSourceItem` lit et verrouille l'autorisation courante dans le même `CatalogUnitOfWork` que l'écriture catalogue. Il exige un droit exact `STORE_CONTENT` pour la source, la méthode, le type MIME et la finalité ; une révocation/suspension concurrente est sérialisée par le verrou de ligne. Si le contrôle échoue, aucune publication ni observation n'est écrite. Une fois autorisé, le cas d'usage réalise les branches CREATED/UNCHANGED/REVISED et enregistre l'observation dans la même transaction.

### Contrat et workflows de connecteurs

Le port SourceConnector standardise l'identité source, l'identifiant stable du connecteur, la méthode d'accès, le type MIME annoncé, le contrôle de santé et la découverte bornée. Les contrats de requête/résultat sont indépendants de HTTPX et des formats RSS/Atom.

CheckSourceConnectorHealth exécute EvaluateSourceUsage avec l'opération CHECK_HEALTH avant le moindre appel externe. La politique exige toujours l'autorisation APPROVED, une revue non échue et l'inclusion exacte de la méthode, de l'opération, du type MIME et de la finalité ; seule la condition d'état ENABLED est omise pour permettre un premier diagnostic. Un succès enregistre ENABLED ; les échecs typés mettent à jour le statut correspondant (AUTH_REQUIRED, RATE_LIMITED, UNAVAILABLE ou DEGRADED) puis sont propagés.

DiscoverSourceItems précontrôle DISCOVER et exige donc un statut persisté ENABLED avant le réseau. Il vérifie la source du résultat, le MIME et la provenance de chaque publication. Chaque publication est ensuite transmise à PersistNormalizedSourceItem, qui relit et verrouille l'autorisation courante et exige un tuple STORE_CONTENT séparé ; l'autorisation de découverte ne donne donc pas implicitement le droit de stockage.

Le premier adaptateur concret est RssFeedConnector (integrations/rss_feed_connector.py), compatible RSS 2.0 et Atom. Il normalise les identifiants, liens HTTP(S), titres, descriptions, auteurs, dates, langues, empreintes SHA-256 et provenance. Il utilise HTTPX avec timeout/pool bornés, HTTPS par défaut, redirections et proxies d'environnement désactivés, taille de réponse plafonnée, MIME exact et rejet des déclarations DTD/ENTITY XML. L'URL du flux est une configuration opérateur, jamais une donnée issue du contenu reçu. Les URL avec littéral IP privé/réservé, localhost ou credentials intégrés sont refusées ; le déploiement doit aussi imposer une politique réseau d'egress qui bloque les résolutions DNS vers les réseaux privés et endpoints de métadonnées.

`SourceConnectorRegistry` est le port d'application de résolution par source. Les cas d'usage `CheckSourceConnectorHealth` et `DiscoverSourceItems` reçoivent ce registre et résolvent le connecteur uniquement à partir du `source_id` de la commande. `StaticSourceConnectorRegistry` fournit une allowlist immuable en mémoire : une source ne peut avoir qu'un connecteur, plusieurs sources peuvent partager le même type d'adaptateur, et une source non configurée déclenche `ApplicationResourceNotFound` avant le précontrôle de gouvernance ou tout accès réseau. Aucune requête ne peut fournir/remplacer l'endpoint.

`SourceConnectorSettings` charge `SOURCE_CONNECTOR_RSS_FEEDS` comme tableau JSON. Chaque entrée contient `source_id` (UUID de la source déjà enregistrée dans le registre PostgreSQL), `feed_url` (SecretStr), et éventuellement `content_type`, `request_timeout_seconds`, `max_feed_bytes`. Exemple de structure opérateur :

~~~json
[
  {
    "source_id": "UUID-DE-LA-SOURCE-ENREGISTREE",
    "feed_url": "https://feeds.example.org/opportunities.xml",
    "content_type": "application/rss+xml",
    "request_timeout_seconds": 8,
    "max_feed_bytes": 2097152
  }
]
~~~

Cette valeur est illustrative : aucune source ni URL n'est fournie par défaut. L'URL est masquée par `SecretStr` dans la représentation de la configuration ; HTTPS demeure obligatoire via cette configuration (l'option HTTP de développement de l'adaptateur n'est pas exposée par le réglage de déploiement). Les ID de source en double sont rejetés avant la construction des clients HTTP. Une configuration absente produit un registre vide et donc un refus fermé. `install_source_connector_registry(app, settings)` installe le registre dans `app.state` et enregistre automatiquement `registry.aclose()` au shutdown. La dépendance `get_source_connector_registry` retourne ce registre ou répond `503` si le bootstrap n'a pas été exécuté. Une seconde installation sur la même application est refusée pour éviter de remplacer un registre et de perdre ses clients HTTP.

Les tests utilisent `httpx.MockTransport` et ne contactent aucun flux public réel. Aucun flux n'est préconfiguré. Le registre est installé dans FastAPI ; les acteurs et le scheduler sont décrits dans la section suivante, mais ils doivent être lancés séparément et ne sont pas automatiquement démarrés par l'API.

### Exécution périodique via RabbitMQ, Dramatiq et APScheduler

Les traitements réseau sont exécutés par des workers Dramatiq indépendants du processus API. Les acteurs `check_source_connector_health` et `discover_source_items` consomment la queue `source-connectors`. Ils reconstruisent les dépendances applicatives avec `SourceConnectorTaskService`, appliquent les mêmes précontrôles `CHECK_HEALTH`, `DISCOVER` et `STORE_CONTENT` que les workflows synchrones, utilisent un moteur PostgreSQL par message et ferment le pool HTTP et le moteur à la fin du traitement. Les erreurs de gouvernance et les échecs de connecteur déjà persistés sont traités comme des issues attendues ; les erreurs techniques inattendues restent éligibles aux deux tentatives Dramatiq configurées. La durée maximale d'un acteur est de 180 secondes.

Le worker doit être lancé depuis `backend/` après installation des dépendances et migration de la base :

~~~bash
RABBITMQ_URL='amqps://user:password@rabbitmq.example.org:5671/eventlink' \
EVENTLINK_DATABASE_URL='postgresql+psycopg://user:password@db.example.org/eventlink' \
uv run dramatiq opportunity_agent.messaging.worker --processes 2 --threads 4
~~~

Un seul processus scheduler APScheduler doit être lancé pour l'environnement. Il publie un healthcheck immédiatement pour chaque source explicitement configurée ; la première découverte est retardée (60 secondes par défaut) pour laisser le temps au healthcheck de persister `ENABLED`. Les opérations réelles se font uniquement dans les workers RabbitMQ. Le scheduler doit rester un processus distinct de l'API et des workers :

~~~bash
RABBITMQ_URL='amqps://user:password@rabbitmq.example.org:5671/eventlink' \
SOURCE_CONNECTOR_RSS_FEEDS='[...]' \
SOURCE_CONNECTOR_RSS_FEEDS='[{"source_id":"UUID-DE-LA-SOURCE","feed_url":"https://feeds.example.org/opportunities.xml"}]' \
uv run python -m opportunity_agent.scheduling.runner
~~~

`MessagingSettings` valide et masque `RABBITMQ_URL` (schémas `amqp`/`amqps`). Le worker exige `EVENTLINK_DATABASE_URL` avec un pilote PostgreSQL (`postgresql` ou `postgresql+psycopg`) ; ses pools sont bornés par `EVENTLINK_DATABASE_POOL_SIZE` (3), `EVENTLINK_DATABASE_MAX_OVERFLOW` (2), `EVENTLINK_DATABASE_POOL_TIMEOUT_SECONDS` (15) et `EVENTLINK_DATABASE_POOL_RECYCLE_SECONDS` (1800). Aucun broker local implicite n'est choisi lorsqu'une URL manque.

Les intervalles sont configurés avec `SOURCE_AUTOMATION_HEALTH_INTERVAL_SECONDS` (3600), `SOURCE_AUTOMATION_DISCOVERY_INTERVAL_SECONDS` (1800), `SOURCE_AUTOMATION_INITIAL_DISCOVERY_DELAY_SECONDS` (60), `SOURCE_AUTOMATION_DISCOVERY_PURPOSE` (`opportunity_discovery`), `SOURCE_AUTOMATION_DISCOVERY_LIMIT` (25) et `SOURCE_AUTOMATION_MISFIRE_GRACE_SECONDS` (120). Les intervalles sont bornés, la finalité ne peut être vide ou wildcard, chaque tâche est limitée à 1–100 publications, les exécutions en retard sont coalescées et chaque job local limite ses instances simultanées à une. Les `job_id` de découverte sont générés à chaque publication du message.

Le scheduler APScheduler utilisé ici conserve son planning en mémoire ; un redémarrage réinitialise les prochains déclenchements et relance le healthcheck immédiat. Ce composant n'est pas un ordonnanceur distribué : plusieurs instances lancées en parallèle dupliqueraient les messages. RabbitMQ, son TLS/credentials/vhost, le nombre de workers, la supervision des files, les alarmes, les limites de ressources et la politique d'egress doivent être configurés dans l'environnement de déploiement. Aucun message n'a été envoyé à un broker réel et aucun endpoint RSS réel n'a été contacté lors des tests.

### Authentification JWT/JWKS et API administrative

`JwksJwtAccessTokenVerifier` implémente le port `AccessTokenVerifier` avec PyJWT et un client HTTP asynchrone. Il n'accepte que les algorithmes explicitement autorisés (`RS256` par défaut, `ES256` en option), exige un `kid`, charge la clé publique depuis l'URL JWKS configurée et vérifie cryptographiquement la signature avant les claims. Les claims `iss`, `aud`, `exp` et `sub` sont obligatoires ; `nbf` et `iat` sont vérifiés lorsqu'ils sont présents. Le claim de type d'usage (`typ=Bearer` par défaut) empêche d'accepter un jeton d'identité à la place d'un access token. Des scopes OAuth peuvent être exigés via `scope` ou `scp`.

Le cache JWKS a une durée bornée. Un `kid` inconnu déclenche un rafraîchissement contrôlé pour prendre en charge la rotation, avec un délai anti-amplification. Les redirections HTTP sont désactivées ; les clés `jku`/`jwk`/`x5u` fournies par le jeton, les en-têtes critiques non pris en charge, les documents JWKS trop volumineux, les clés dupliquées/ambiguës et les clés périmées en cas de panne réseau sont refusés. Le vérificateur ne journalise ni le token ni les claims complets.

`AccessTokenSettings` lit les paramètres `ACCESS_TOKEN_ISSUER`, `ACCESS_TOKEN_AUDIENCE`, `ACCESS_TOKEN_JWKS_URL`, `ACCESS_TOKEN_ALGORITHMS`, `ACCESS_TOKEN_CACHE_TTL_SECONDS`, `ACCESS_TOKEN_UNKNOWN_KID_REFRESH_INTERVAL_SECONDS`, `ACCESS_TOKEN_REQUEST_TIMEOUT_SECONDS`, `ACCESS_TOKEN_LEEWAY_SECONDS`, `ACCESS_TOKEN_TOKEN_TYPE_CLAIM`, `ACCESS_TOKEN_EXPECTED_TOKEN_TYPE` et `ACCESS_TOKEN_REQUIRED_SCOPES`. Les URL d'identité doivent utiliser HTTPS ; HTTP n'est accepté que pour les hôtes loopback en développement. `ACCESS_TOKEN_REQUIRED_SCOPES` est une liste JSON, par exemple `["source:governance:write"]`. Aucun issuer, audience ou endpoint réel n'est fourni dans le dépôt : les trois coordonnées principales sont obligatoires pour créer le vérificateur.

`install_access_token_verifier` installe le vérificateur dans `app.state.access_token_verifier` et ferme son pool HTTP au shutdown. Si la configuration est incomplète, aucun vérificateur permissif n'est créé et les routes protégées répondent `503`. La dépendance `get_authenticated_actor` transforme un Bearer valide en `AuthenticatedActor`, retourne `401` pour un credential absent/invalide et `503` si la vérification est indisponible.

Le routeur `source_governance_router` expose les cinq opérations administratives sous `/api/v1/admin/sources` : `POST` pour l'inscription, `/{source_id}/approve`, `/{source_id}/request-review`, `/{source_id}/suspend` et `/{source_id}/reject`. Les schémas HTTP refusent les champs inconnus et bornent les périmètres. Chaque route exige `get_authenticated_actor` puis délègue au service `ManageSourceGovernance`, qui applique le contrôle propriétaire exact `issuer`/`subject`. Les erreurs sont traduites en statuts HTTP stables (`401`, `403`, `404`, `409`, `422`, `503`) sans exposer les détails internes.

Les tests unitaires couvrent les signatures RSA/ECDSA, les claims obligatoires, issuer/audience/expiration/not-before/type de token, scopes `scope`/`scp`, mauvaise signature, algorithmes non autorisés, rotation/rafraîchissement JWKS, unknown-kid throttling, redirections, document JWKS malformé/surdimensionné, panne réseau et cache expiré. Les tests HTTP couvrent le cycle de vie des cinq routes, l'identité propriétaire/non-propriétaire et les réponses d'erreur. Les tests utilisent des clés générées et un fournisseur JWKS simulé ; aucune connexion à un IdP réel n'a été effectuée.

Limites de déploiement : aucun fournisseur d'identité réel, issuer, audience, JWKS URL ni identité propriétaire n'est choisi/configuré. Le code JWT/JWKS et les routes sont codés et testés avec des clés/doubles locaux, mais leur activation réelle attend ces paramètres et une validation contrôlée avec les access tokens du fournisseur. Les scopes exigés restent vides par défaut jusqu'à définition du contrat du fournisseur. Le contrat commun, l'adaptateur RSS/Atom, les acteurs Dramatiq et le scheduler APScheduler sont implémentés ; aucun broker RabbitMQ, flux réel, worker ou scheduler de production n'est configuré/lancé, et aucune intégration réelle EventLink n'est déclarée.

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

La génération SQL offline de montée et de descente est également vérifiée par le script qualité. Les tests PostgreSQL sont regroupés dans quatre fichiers d'intégration et couvrent les curseurs persistants avec compare-and-swap, les contraintes et décisions de matching, la sérialisation concurrente d'une paire, les versions historiques du catalogue, l'ingestion idempotente, le registre de gouvernance, le parcours RSS/Atom, les budgets d'acquisition concurrents et la sélection de file avec `FOR UPDATE SKIP LOCKED`, ainsi que les revues de pages officielles et les assertions versionnées. Les tests unitaires vérifient aussi les mappings, le DDL PostgreSQL compilé, les conversions de lignes et les frontières transactionnelles avec des doubles ; ils ne remplacent pas les tests d'intégration exécutés contre PostgreSQL.

### Persistance des publications et du catalogue canonique

Les migrations 0002_catalogue_entities et 0003_source_item_observations ajoutent six tables catalogue ; la migration 0004_source_auth_registry ajoute deux tables de gouvernance et la migration 0005_source_operational_state ajoute la table d'état technique :

- source_items conserve l'identité d'une publication dans le périmètre d'une source et un pointeur vers sa version courante. Deux index uniques partiels distinguent l'identifiant externe de l'identité URL utilisée en repli.
- source_item_versions conserve les instantanés immuables : provenance du connecteur, URL d'origine, identifiants de requête/job, empreinte SHA-256, champs normalisés, langue, complétude et dates source. Une date calendrier reste un DATE, tandis qu'un instant reste un TIMESTAMPTZ.
- source_item_observations conserve chaque acquisition, y compris lorsqu'un connecteur retrouve un contenu inchangé. Chaque observation référence la version exacte de SourceItem ; une collecte répétée n'est donc pas confondue avec une nouvelle version du contenu.
- source_authorizations conserve l'identité de registre d'une source et le pointeur vers sa décision courante.
- source_authorization_versions conserve les décisions de gouvernance immuables : statut, périmètre exact JSONB, référence/version de politique, dates de revue, acteur et justification. Les clés étrangères différées protègent le pointeur courant ; les clés uniques et contrôles SQL protègent l'historique et les preuves obligatoires d'une approbation.
- source_operational_states conserve le dernier état technique, son numéro de version, son instant d'observation, son reporter et sa justification. Il référence une source enregistrée et contraint les valeurs du statut ; il ne modifie pas l'historique juridique des autorisations.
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

Les tests d'intégration nécessitent une base PostgreSQL jetable, isolée des bases de développement et de production, dont le nom se termine par `_test` :

~~~bash
EVENTLINK_TEST_DATABASE_URL='postgresql+psycopg://user:password@127.0.0.1/eventlink_integration_test' \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest -p pytest_asyncio.plugin \
  tests/integration/persistence -q
~~~

Les suites appliquent automatiquement Alembic jusqu'à `head`. Certaines nettoient les tables métier avec `TRUNCATE ... CASCADE` ; ne configurez donc jamais cette variable vers une base active ou contenant des données à conserver. Le suffixe `_test` est contrôlé avant toute opération destructive. Sans URL de test dédiée valide, les tests PostgreSQL sont ignorés. Le 27 décembre 2026, les **12 tests d'intégration** ont réussi sur PostgreSQL 18.7 dans la base isolée `eventlink_integration_test`.

Validation du 15 décembre 2026 après ajout de l'orchestration des connecteurs : 434 tests réussis, 92,41 % de couverture, six tests PostgreSQL réels sans skip, Ruff propre (218 fichiers formatés) et Pyright strict à 0 erreur/0 avertissement/0 information. Les cinq migrations Alembic sont appliquées à PostgreSQL 18.7 sur eventlink_test (13 tables applicatives) ; les générations offline upgrade/downgrade et le build wheel/sdist passent également.

Validation du 27 décembre 2026 : **995 tests réussis**, dont les 12 tests PostgreSQL réels sans skip sur `eventlink_integration_test`. Ruff lint est propre ; les sources et tests sont formatés ; Pyright strict retourne 0 erreur, 0 avertissement et 0 information. Les 20 révisions Alembic convergent vers `0020_match_resolution_acquisition_rotation`. La migration 0016 élargit `alembic_version.version_num` à `VARCHAR(128)` avant l'enregistrement de son identifiant de révision, puis conserve cette capacité pour les révisions suivantes. Le script qualité vérifie désormais explicitement cette instruction dans le DDL offline.
Les trois tests unitaires supplémentaires couvrent la désactivation des intervalles vides/espaces et l'activation simultanée des deux jobs APScheduler à partir des variables d'environnement.
Les tests du runner autonome couvrent également le démarrage avec les deux jobs d'identité sans connecteur, le refus de démarrage lorsqu'aucune source ni planification n'est configurée, et la fermeture du registre lorsque les paramètres d'intervalle sont invalides.

## Docker Compose deployment

The repository root contains `compose.yaml`, `backend/Dockerfile`, and
`.env.example`. The Compose stack defines PostgreSQL 18.7, RabbitMQ 4.4.2, a one-shot
Alembic migration job, the FastAPI administration API, the Dramatiq worker, and an
opt-in APScheduler process. The API port is bound to loopback; database and broker
ports are not published. See [`docs/deployment-docker-compose.md`](../docs/deployment-docker-compose.md)
for first start, migrations, worker lifecycle, owner authentication, and the scheduler
profile. Keep the source allowlist empty until governance approval and outbound
egress/DNS controls are in place. For an existing database, inspect its Alembic revision
and prepare a backup/rollback plan before starting the migration job.
