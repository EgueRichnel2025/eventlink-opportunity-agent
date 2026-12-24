# EventLink Opportunity Agent

Agent autonome de découverte, de vérification et de recommandation d'opportunités, conçu pour fonctionner comme un service indépendant connecté à **EventLink**.

> **État du projet — 23 décembre 2026 :** l’étape 5 (implémentation et validation d’exécution) est en cours. Le backend Python, PostgreSQL/Alembic, la gouvernance des sources, l’authentification ZITADEL/JWT, le connecteur Grants.gov, l’API du catalogue et une première classification déterministe sont implémentés. La suite complète passe avec **467 tests et 90,35 % de couverture**, dont les sept tests PostgreSQL réels. La stack locale Compose (API, PostgreSQL, RabbitMQ, worker et scheduler) est démarrée. Il s’agit d’un environnement de développement ; les workflows métier centraux et les garanties de production restent incomplets.

## Pourquoi ce projet ?

Les opportunités utiles — bourses, stages, formations, hackathons, concours, événements, programmes d'incubation ou emplois — sont publiées sur de nombreuses sources et sous des formats différents. Les trouver, vérifier leurs conditions, repérer les doublons et suivre leurs changements demande un travail répétitif.

EventLink Opportunity Agent vise à automatiser ce travail tout en conservant la provenance des informations et en rendant visibles les incertitudes. Il ne doit pas simplement extraire des mots-clés ou présenter une réponse générée comme un fait vérifié.

## Ce que l'agent doit faire

- **Découvrir** des opportunités à partir de sources publiques, institutionnelles et spécialisées, uniquement selon des méthodes d'accès autorisées.
- **Collecter et normaliser** les publications, pages, flux et documents en conservant leur origine et leurs versions.
- **Analyser** les contenus pour en extraire les informations utiles, les conditions, les dates et les preuves associées.
- **Rapprocher** les publications qui décrivent la même opportunité, sans fusionner deux éditions distinctes sur la seule base d'une similarité.
- **Valider** les informations et distinguer ce qui est confirmé, incertain, manquant ou contradictoire.
- **Maintenir** un catalogue canonique versionné et actualiser les opportunités lorsque les sources changent.
- **Personnaliser** les résultats à partir des critères transmis par EventLink, pour une recherche ponctuelle ou une veille persistante.
- **Assister** les utilisateurs avec des réponses et comparaisons explicables, appuyées sur les informations et preuves disponibles.
- **Synchroniser** les opportunités et recommandations avec EventLink de façon sécurisée, idempotente et réconciliable.

## Relation avec EventLink

Opportunity Agent est un service autonome et possède son propre dépôt et sa propre base de données. Il ne contient pas l'interface utilisateur d'EventLink et n'accède pas directement à la base de données d'EventLink.

| Responsabilité | Propriétaire |
|---|---|
| Comptes, identité, profils, critères et préférences maîtres | EventLink |
| Interface, conversations, présentation et notifications | EventLink |
| Découverte, collecte et gouvernance des sources | Opportunity Agent |
| Preuves, publications sources et catalogue canonique d'opportunités | Opportunity Agent |
| Recherche, évaluation et recommandations calculées | Opportunity Agent |
| Transmission, confirmation et réconciliation des résultats | Contrat d'intégration EventLink ↔ Opportunity Agent |

Les deux systèmes communiqueront au moyen de contrats versionnés et d'échanges HTTPS sécurisés. Les endpoints et payloads réels restent à convenir avec EventLink : aucune API distante n'est supposée disponible tant que ce contrat n'a pas été confirmé.

## Architecture en bref

Le projet est conçu comme **une application Python modulaire**, et non comme un ensemble de microservices prématurément séparés. Ses modules ont des responsabilités distinctes et respectent une direction de dépendances orientée vers le domaine.

```text
EventLink
   │
   │ API HTTPS / webhooks / réconciliation
   ▼
Opportunity Agent
   ├── API et adaptateurs entrants
   ├── Application
   │   ├── cas d'utilisation
   │   ├── workflows
   │   └── Agent Orchestrator
   ├── Domaine
   │   ├── gouvernance des sources
   │   ├── publications sources
   │   ├── opportunités canoniques
   │   ├── matching et validation
   │   └── recommandations
   ├── Adaptateurs sortants
   │   ├── connecteurs de sources
   │   ├── capacités IA et RAG
   │   ├── intégration EventLink
   │   └── persistance PostgreSQL
   └── Exécution
       ├── workers Dramatiq / RabbitMQ
       └── Scheduler / APScheduler
```

La séparation effective du dépôt est actuellement :

```text
backend/
  migrations/             Migrations Alembic
  src/opportunity_agent/  Domaine, application, API, intégrations, persistance et messaging
  tests/                  Tests unitaires, architecture et intégration PostgreSQL
  Dockerfile              Image du backend
compose.yaml              API, PostgreSQL, RabbitMQ, worker et scheduler
docs/                     Conception, déploiement et journal d’implémentation
scripts/                  Installation et contrôles qualité
```

Les responsabilités détaillées sont décrites dans `docs/CONCEPTION_AGENT.md`. Les stacks racine `infrastructure/`, les workflows GitHub Actions et les suites dédiées E2E/sécurité/performance ne sont pas encore matérialisés dans ce dépôt.

## Technologies retenues en conception

Les choix ci-dessous combinent des composants déjà installés et testés (Python 3.14, uv, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Dramatiq, RabbitMQ, APScheduler) et des capacités encore prévues ou à qualifier (recherche Web, extraction documentaire avancée, RAG, synchronisation complète EventLink). La présence d’un choix dans cette table ne signifie pas que le workflow correspondant est terminé.

| Domaine | Choix de conception |
|---|---|
| Runtime | Python 3.14 ; référence initiale 3.14.11 |
| API | FastAPI et Pydantic |
| Base de données | PostgreSQL, SQLAlchemy, Alembic et Psycopg 3 |
| Recherche du catalogue | PostgreSQL Full Text Search et `pg_trgm` |
| Recherche vectorielle | pgvector, pour les fonctions RAG prévues |
| Tâches asynchrones | Dramatiq et RabbitMQ |
| Planification | APScheduler |
| HTTP sortant | HTTPX ; Playwright uniquement en repli pour les pages nécessitant le rendu JavaScript |
| Recherche Web initiale | Brave Search API, sous réserve du benchmark de couverture avant production |
| Extraction | Docling, Trafilatura et Tesseract OCR selon le type de contenu |
| IA / RAG | LiteLLM comme interface ; QwenCloud avec Qwen4-35B-A3B pour la génération et Qwen3-Embedding-0.6B pour les embeddings, sous réserve des validations prévues |
| Environnement | uv, Docker et Docker Compose |
| Qualité et tests | Ruff, Pyright, pytest et pytest-cov |
| Sécurité et CI | Gitleaks, Bandit, pip-audit, Trivy et GitHub Actions |
| Observabilité | Logs JSON, Prometheus et OpenTelemetry ; Collector et Jaeger pour les traces |

Les versions exactes, la compatibilité réelle, les paramètres et les performances seront verrouillés et vérifiés pendant l'implémentation. Les intégrations externes resteront désactivées tant que leurs conditions, permissions, quotas et capacités ne sont pas qualifiés.

## État d'avancement

| Étape | Travail | État |
|---|---|---|
| 1 | Architecture générale et revue de cohérence | **Terminée** |
| 2 | Choix technologiques — 84 décisions | **Terminée** |
| 3 | Arborescence et responsabilités — 23 décisions | **Terminée** |
| 4 | Scénarios et workflows — 15 décisions, 275 critères d'acceptation | **Terminée** |
| 5 | Implémentation, tests et validation d’exécution | **EN COURS — socle PostgreSQL/Compose, OIDC/JWT, gouvernance, connecteur Grants.gov, API du catalogue et classification déterministe validés ; pipeline vers les opportunités canoniques et les workflows personnalisés à construire** |

### Démarrage de l'environnement de développement

Depuis la racine du dépôt, avec `uv` installé :

```bash
./scripts/development/install_dev.sh
./scripts/quality/check_all.sh
```

Le premier script installe le runtime Python 3.14.11 géré par uv et synchronise les dépendances verrouillées. Le second exécute Ruff, Pyright, pytest et la mesure de couverture. Les détails et commandes individuelles sont disponibles dans [`docs/development/setup.md`](docs/development/setup.md).

### Déploiement local Docker Compose

Le socle local Compose (API, PostgreSQL 18.7, RabbitMQ 4.4.2, migration, worker et scheduler sous le profil `automation`) a été construit et démarré. Au 23 décembre 2026, les cinq conteneurs sont `running`, l’API répond HTTP 200 sur `/health/live` et `/health/ready`, et PostgreSQL est à `0006_source_discovery_cursors`. La source Grants.gov est configurée et approuvée localement. Consulter [`docs/deployment-docker-compose.md`](docs/deployment-docker-compose.md) ; ne pas réutiliser les valeurs locales ni considérer cette stack comme prête pour la production.

### Socle déjà implémenté

- Runtime Python 3.14.11 géré par uv, dépendances déclarées/verrouillées et commandes reproductibles.
- Identifiants UUIDv7, erreurs métier et objets-valeurs partagés (`DateRange`, `LanguageCode`, `Location`).
- Gouvernance des sources : séparation disponibilité/autorisation et périmètres explicites par méthode, opération, type de contenu et finalité. `EvaluateSourceUsage` applique ces règles avant les opérations réseau ; `PersistNormalizedSourceItem` exige une permission `STORE_CONTENT` actuelle avant toute écriture.
- `SourceItem` : identité propre à une source, provenance de collecte et versionnement par empreinte de contenu. `SourceItemObservation` conserve chaque acquisition et référence la version exacte, même lorsque le contenu n'a pas changé.
- `CanonicalOpportunity` : statuts métier, matrice de transitions, association aux publications sources et protection de l'activation par confirmation EventLink.
- Assertions extraites : valeurs explicites ou inférées, évaluations de champ explicites/inférées/manquantes/contradictoires, preuves localisables et liées à une version précise du `SourceItem` ; les versions de l'analyse et du schéma sont conservées.
- Matching : décisions `SAME_OPPORTUNITY`, `DISTINCT_OPPORTUNITY`, `UNCERTAIN_MATCH` et `CANNOT_LINK`, avec critères et références d'assertions audités. `EvaluateOpportunityMatchCandidate` relit les instantanés canoniques et les versions exactes de publications ; en v1 Grants.gov, seul un identifiant officiel explicitement extrait peut établir une identité ou une distinction. Les titres ne servent qu'à orienter une revue et un score de similarité ne constitue jamais une preuve d'identité. Les candidats obsolètes sont écartés.
- MatchCandidate : candidats de comparaison versionnés par version de SourceItem et d'opportunité, avec méthode de récupération et score éventuel. Le worker évalue les candidats après projection canonique et n'enregistre que les propositions décisives `SAME_OPPORTUNITY` / `DISTINCT_OPPORTUNITY` ; les cas incertains ou insuffisamment étayés restent sans décision.
- Contraintes `CANNOT_LINK` : séparation durable d'une paire seulement après une décision `DISTINCT_OPPORTUNITY` étayée ; les contraintes sont versionnées, symétriques, peuvent être levées après une réévaluation décisive et bloquent les décisions `SAME_OPPORTUNITY` tant qu'elles sont actives. L'enregistrement vérifie d'abord l'existence d'une décision équivalente, puis sérialise les écritures concurrentes sur la paire avec un verrou transactionnel ; la création d'une décision distincte et de sa contrainte est atomique. Aucune fusion automatique de fiches canoniques n'est effectuée.
- Couche application initiale : contrats et cas d'usage asynchrones pour le matching, la libération contrôlée des contraintes, la gestion administrative des sources et la persistance des publications normalisées. `ManageSourceGovernance` expose l'enregistrement, l'approbation, la demande de revue, la suspension et le rejet ; chaque action est propriétaire-only, versionnée et auditée. `EvaluateSourceUsage` lit l'autorisation courante dans PostgreSQL ; `PersistNormalizedSourceItem` verrouille cette autorisation pendant le contrôle `STORE_CONTENT`, puis écrit la publication et son observation dans la même transaction.
- Persistance PostgreSQL du matching : modèles SQLAlchemy pour les candidats, les décisions append-only, les agrégats de contraintes et leurs révisions immuables ; repositories asynchrones ; MatchingUnitOfWork avec commit/rollback ; moteur Psycopg 3 et session factory ; migration Alembic initiale.
- Persistance du catalogue : SourceItems avec identité contextualisée par source et versions de contenu immuables ; opportunités canoniques avec versions de détail/statut et rattachements datés à la version exacte de chaque SourceItem ; repositories asynchrones et CatalogUnitOfWork. Les dépôts peuvent relire un instantané canonique historique exact avec ses liens de sources ; les écritures de versions utilisent des verrous de ligne et des versions attendues.
- Schéma PostgreSQL : quatorze tables applicatives, six migrations Alembic en chaîne, pointeurs de version différés, contraintes d'unicité source-scopées et clés étrangères reliant candidats/décisions/contraintes au catalogue canonique et les autorisations à leurs versions immuables.
- Authentification HTTP : `JwksJwtAccessTokenVerifier` vérifie la signature JWKS, l’issuer, l’audience, les dates de validité, le sujet, le type JOSE `JWT` et les scopes. La représentation du scope d’audience ZITADEL est vérifiée à partir du claim signé `aud`. La configuration locale ZITADEL et les variables de l’identité propriétaire sont présentes ; le contrôle d’une opération administrative avec un jeton frais reste à revalider indépendamment.
- Contrat commun des connecteurs : `SourceConnector` déclare la méthode, le type MIME et les opérations de santé et de découverte. Chaque adaptateur déclare son droit de sonde et les permissions complémentaires nécessaires avant les appels réseau ; chaque persistance revalide `STORE_CONTENT`. Le connecteur RSS/Atom et le connecteur Grants.gov utilisent le même pipeline gouverné.
- Registre de connecteurs fermé par défaut : `SourceConnectorRegistry` résout une source vers un adaptateur uniquement à partir de son `source_id`. `StaticSourceConnectorRegistry` est immuable, refuse les doublons et ne possède aucun mécanisme de repli vers une URL fournie par une requête. `SourceConnectorSettings` lit l’allowlist RSS `SOURCE_CONNECTOR_RSS_FEEDS` et la configuration API `SOURCE_CONNECTOR_GRANTS_GOV` ; les endpoints Grants.gov sont fixes dans le code, les URL RSS restent des secrets opérateur, et les workflows n’acceptent aucune URL fournie par le client.
- Adaptateur RSS 2.0 / Atom : `RssFeedConnector` normalise les publications tout en conservant la provenance et applique des limites HTTP/XML.
- Orchestration des sources : deux acteurs Dramatiq consomment les files RabbitMQ `source-connectors` et un processus APScheduler distinct planifie les contrôles de santé et les découvertes bornées. Les deux processus sont séparés ; le scheduler doit rester unique.
- Garde-fous architecturaux : tests AST interdisant à l’application de dépendre des frameworks et adaptateurs externes.
- Adaptateur Grants.gov : `GrantsGovApiConnector` appelle les endpoints officiels `search2` et `fetchOpportunity`, collecte les métadonnées et vérifie séparément `DISCOVER`, `FETCH_DETAILS` et `STORE_CONTENT`. La source est `APPROVED`/`ENABLED` et le droit `REDISTRIBUTE_CONTENT` est validé pour l’API de catalogue. Chaque exécution traite au plus 10 fiches selon la configuration actuelle ; la pagination `startRecordNum` est reprise depuis un curseur PostgreSQL durable, propre à la source et au filtre de recherche.
- API du catalogue : `GET /api/v1/opportunities` expose uniquement les métadonnées mises en cache, après une vérification de gouvernance `REDISTRIBUTE_CONTENT`. La route a été testée sur l’instance locale ; elle renvoie 13 publications avec attribution Grants.gov et classification déterministe.
- Classification : `OpportunityRelevancePolicy` (version `1.0.0`) distingue le public demandeur, la pertinence étudiante, les signaux d’éligibilité internationale et les informations de financement sans transformer une information manquante en autorisation. Cette classification est un signal de tri, pas une décision juridique.
- Dernier smoke PostgreSQL connu avant le branchement du nouveau flux d'évaluation : 24 candidats de matching enregistrés (15 déjà connus et 9 nouveaux). Aucune décision n'avait été créée lors de ce smoke ; le worker intégrant désormais l'évaluation et l'enregistrement idempotent, une nouvelle validation sur PostgreSQL reste nécessaire.
- Contrôles du 24 décembre 2026 pour cette tranche : **520 tests réussis au total** (512 unitaires et 8 tests d’intégration PostgreSQL sur la base dédiée `eventlink_test`) ; Ruff lint sans erreur sur tout le backend ; 14 fichiers Python modifiés vérifiés formatés ; Pyright strict à 0 erreur/avertissement/information. Le contrôle global `ruff format --check` signale encore deux fichiers préexistants hors périmètre ; aucune modification n'y a été apportée. Le worker Docker a été reconstruit et redémarré. Smoke test borné sur une publication Grants.gov déjà persistée (sans nouvel appel réseau) : 25 décisions `DISTINCT_OPPORTUNITY` et 25 contraintes actives `CANNOT_LINK` créées ; 50 références de preuve sur 50 résolues vers des assertions explicites `opportunity.identifier`. Le rejeu du même lot n'a ajouté aucune décision, contrainte ou candidat. Ce test ne constitue pas encore le retraitement de l'ensemble des 929 candidats présents en base.

### Prochaines tâches

1. Mesurer la fraîcheur, la couverture et la pertinence des pages parcourues ; qualifier des sources pertinentes pour le Bénin et l’Afrique francophone avant d’activer Brave Search.
2. Rejouer le pipeline complet sur PostgreSQL après l'intégration worker : vérifier les décisions `SAME_OPPORTUNITY` / `DISTINCT_OPPORTUNITY`, l'idempotence en cas de redélivrance, les contraintes `CANNOT_LINK` et l'absence de fusion automatique.
3. Développer la recherche personnalisée, les recommandations, les veilles persistantes et l’assistance documentaire/RAG.
4. Confirmer les contrats de service EventLink puis construire la synchronisation sécurisée, l’outbox, la réconciliation et les tests E2E.
5. Diagnostiquer les erreurs RabbitMQ/APScheduler historiques ; compléter sauvegardes/restaurations, observabilité, sécurité, benchmarks et CI.

La stack locale est opérationnelle pour le développement et le test, mais elle n’est pas prête pour la production. Les contrats EventLink complets, la synchronisation sortante, les politiques réseau d’egress, les backups/restaurations, la supervision, les audits de sécurité et les tests de charge doivent encore être vérifiés. Le détail des tranches construites et de leurs contrôles est suivi dans [`docs/development/implementation-log.md`](docs/development/implementation-log.md).

## Documentation de référence

Le document de conception centralise les décisions validées, les responsabilités des modules, les scénarios, les invariants, les critères d'acceptation et les points restant à vérifier :

- [Document de conception complet](docs/CONCEPTION_AGENT.md)
- [Vision et principes directeurs](docs/CONCEPTION_AGENT.md#1-vision-du-produit)
- [Architecture interne](docs/CONCEPTION_AGENT.md#5-architecture-interne-de-lagent--structure-modulaire-validée)
- [Répartition des responsabilités EventLink / Agent](docs/CONCEPTION_AGENT.md#6-répartition-des-responsabilités-entre-les-deux-projets)
- [Choix technologiques](docs/CONCEPTION_AGENT.md#17-étape-2--évaluation-et-décisions-technologiques)
- [Arborescence et responsabilités](docs/CONCEPTION_AGENT.md#18-étape-3--arborescence-et-responsabilités-du-dépôt)
- [Scénarios et workflows](docs/CONCEPTION_AGENT.md#19-étape-4--scénarios-et-workflows-métier-complets)
- [Audit initial de l'étape 5](docs/CONCEPTION_AGENT.md#20-audit-initial-de-létape-5--14-décembre-2026)

## Principes de développement

- Garder les stacks et responsabilités clairement séparées.
- Faire du domaine métier la référence pour les règles et invariants ; les modèles IA assistent l'analyse mais ne remplacent pas les preuves ni les validations déterministes.
- Conserver la provenance des informations et rendre les incertitudes explicites.
- Respecter les permissions, conditions d'utilisation, quotas et limites des sources.
- Préférer les changements petits, atomiques, testés et réversibles.
- Ne jamais versionner de secrets, données personnelles non nécessaires ou fichiers temporaires.
- Ne déclarer un composant terminé qu'après lecture du diff, exécution des contrôles pertinents et validation du résultat.

Les messages de commit suivent une convention lisible, par exemple `docs:`, `feat:`, `fix:`, `test:`, `build:`, `ci:` et `refactor:`. Les commits sont fréquents lorsqu'une unité autonome est réellement terminée ; ils ne sont pas multipliés artificiellement.

## État actuel du dépôt

Au 23 décembre 2026, l’environnement local Compose comporte cinq conteneurs actifs : API, PostgreSQL, RabbitMQ, worker Dramatiq et scheduler APScheduler. L’API est accessible uniquement sur `127.0.0.1:8100` et ses sondes liveness/readiness renvoient HTTP 200. Grants.gov est enregistré, approuvé et opérationnel ; le catalogue API renvoie 13 publications après contrôle de `REDISTRIBUTE_CONTENT`. La migration `0006_source_discovery_cursors` est appliquée. Après un cycle de collecte réel, le curseur est persistant à l’offset 10 sur un total annoncé de 804 résultats. Les variables ZITADEL et propriétaire sont configurées localement.

Limites importantes : aucune opportunité canonique n’est encore produite ; la fraîcheur et la pertinence de l’ensemble des pages restent à évaluer ; Brave Search n’est pas approuvé ; les workflows de recherche personnalisée, de recommandation, de veille, de RAG et de synchronisation sortante ne sont pas terminés. Les journaux des dernières 24 heures contenaient des pertes de connexion RabbitMQ et des occurrences APScheduler manquées, même si les services étaient actifs lors du dernier contrôle et qu’aucune erreur n’apparaissait dans la fenêtre récente de cinq minutes. Les sauvegardes/restaurations, les tests de charge, les audits de sécurité, la CI et les contrats E2E restent à valider. Il s’agit d’un environnement local de développement, pas d’un service de production.

---

**Projet :** EventLink Opportunity Agent<br>
**Dépôt :** [`EgueRichnel2025/eventlink-opportunity-agent`](https://github.com/EgueRichnel2025/eventlink-opportunity-agent)<br>
**Document de référence :** [`docs/CONCEPTION_AGENT.md`](docs/CONCEPTION_AGENT.md)
