# EventLink Opportunity Agent

Agent autonome de découverte, de vérification et de recommandation d'opportunités, conçu pour fonctionner comme un service indépendant connecté à **EventLink**.

> **État du projet — 27 décembre 2026 :** l’étape 5 (implémentation et validation d’exécution) reste en cours. Le pipeline Grants.gov → publications versionnées → assertions/preuves → opportunités canoniques → candidats/évaluations/décisions fonctionne sur les données observées. La base active est à `0020_match_resolution_acquisition_rotation` ; la sauvegarde et sa restauration sur copie ont été vérifiées. Les smoke tests matching et RabbitMQ/Dramatiq passent. Le dernier `check_all.sh` a validé **1 082 tests** avec 87,87 % de couverture ; les 12 tests PostgreSQL dédiés ont été exécutés séparément sur une base jetable lors du contrôle précédent du 27 décembre. Ruff, le formatage, Pyright strict et la génération DDL Alembic passent. EventLink consomme déjà le catalogue en lecture dans l’environnement local, mais l’échange reste unidirectionnel. L’Agent possède maintenant un contrôle Bearer service-à-service optionnel ; il reste désactivé tant que le proxy EventLink et Akin n’envoient pas le même jeton. Les fonctionnalités personnalisées, la synchronisation asynchrone complète et la préparation production restent à réaliser. Voir le [rapport de validation](docs/development/live-pipeline-validation-2026-12-27.md) et le [contrat d’intégration observé](docs/integration/eventlink-current-contract.md).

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

Un premier flux local de lecture existe déjà : EventLink expose `GET /opportunities` derrière son JWT utilisateur et son backend appelle `GET /api/v1/opportunities` sur l'Agent. Akin utilise également ce catalogue. Cette intégration reste une lecture synchrone unidirectionnelle. L'Agent dispose maintenant d'un garde-fou Bearer optionnel, configuré par `OPPORTUNITY_CATALOG_SERVICE_TOKEN`, mais il n'est pas activé : le proxy EventLink et Akin doivent d'abord envoyer ce même jeton. Les flux asynchrones (outbox, accusés, reprises, réconciliation) restent à définir avec les deux dépôts. Le producteur Agent possède désormais des schémas stricts et un mapping public explicite, couverts par une suite de tests du schéma et des routes ; la nouvelle image a été déployée dans le seul conteneur API local et la réponse HTTP réelle du catalogue a été contrôlée. Le détail exact observé est consigné dans [`docs/integration/eventlink-current-contract.md`](docs/integration/eventlink-current-contract.md).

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
| Recherche Web externe | Adaptateur de recherche interchangeable ; Tavily (adaptateur implémenté, activation gouvernée en attente) et Brave Search (APPROVED pour DISCOVER temporaire, connecteur non implémenté) |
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
| 5 | Implémentation, tests et validation d’exécution | **EN COURS — pipeline de collecte, extraction, canonicalisation, matching et workers validé ; lecture locale du catalogue depuis EventLink en place ; sécurité inter-services, flux asynchrones, personnalisation, veille et préparation production encore à terminer** |

### Démarrage de l'environnement de développement

Depuis la racine du dépôt, avec `uv` installé :

```bash
./scripts/development/install_dev.sh
./scripts/quality/check_all.sh
```

Le premier script installe le runtime Python 3.14.11 géré par uv et synchronise les dépendances verrouillées. Le second exécute Ruff, Pyright, pytest et la mesure de couverture. Les détails et commandes individuelles sont disponibles dans [`docs/development/setup.md`](docs/development/setup.md).

### Déploiement local Docker Compose

Le socle local Compose définit l'API, PostgreSQL 18.7, RabbitMQ 4.4.2, le job de migration, le worker et le scheduler optionnel sous le profil `automation`. Le contrôle du 27 décembre 2026 a confirmé la base active `eventlink` à `0020_match_resolution_acquisition_rotation`, avec une sauvegarde restaurée sur une base jetable et des tests d'intégration PostgreSQL exécutés séparément sur une base neuve. L'API répondait `ready` après les tests. Consulter [`docs/deployment-docker-compose.md`](docs/deployment-docker-compose.md) ; les contrôles locaux ne rendent pas cette stack prête pour la production.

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
- Schéma PostgreSQL : migrations Alembic jusqu'à la révision `0020_match_resolution_acquisition_rotation`, pointeurs de version différés, contraintes d'unicité source-scopées et clés étrangères reliant candidats, décisions, contraintes, acquisitions et preuves aux versions exactes du catalogue et des autorisations.
- Authentification HTTP : `JwksJwtAccessTokenVerifier` vérifie la signature JWKS, l’issuer, l’audience, les dates de validité, le sujet, le type JOSE `JWT` et les scopes. La représentation du scope d’audience ZITADEL est vérifiée à partir du claim signé `aud`. La configuration locale ZITADEL et les variables de l’identité propriétaire sont présentes ; le contrôle d’une opération administrative avec un jeton frais reste à revalider indépendamment.
- Contrat commun des connecteurs : `SourceConnector` déclare la méthode, le type MIME et les opérations de santé et de découverte. Chaque adaptateur déclare son droit de sonde et les permissions complémentaires nécessaires avant les appels réseau ; chaque persistance revalide `STORE_CONTENT`. Le connecteur RSS/Atom et le connecteur Grants.gov utilisent le même pipeline gouverné.
- Registre de connecteurs fermé par défaut : `SourceConnectorRegistry` résout une source vers un adaptateur uniquement à partir de son `source_id`. `StaticSourceConnectorRegistry` est immuable, refuse les doublons et ne possède aucun mécanisme de repli vers une URL fournie par une requête. `SourceConnectorSettings` lit l’allowlist RSS `SOURCE_CONNECTOR_RSS_FEEDS` et la configuration API `SOURCE_CONNECTOR_GRANTS_GOV` ; les endpoints Grants.gov sont fixes dans le code, les URL RSS restent des secrets opérateur, et les workflows n’acceptent aucune URL fournie par le client.
- Adaptateur RSS 2.0 / Atom : `RssFeedConnector` normalise les publications tout en conservant la provenance et applique des limites HTTP/XML.
- Orchestration des sources : deux acteurs Dramatiq consomment les files RabbitMQ `source-connectors` et un processus APScheduler distinct planifie les contrôles de santé et les découvertes bornées. Les deux processus sont séparés ; le scheduler doit rester unique.
- Garde-fous architecturaux : tests AST interdisant à l’application de dépendre des frameworks et adaptateurs externes.
- Adaptateur Grants.gov : `GrantsGovApiConnector` appelle les endpoints officiels `search2` et `fetchOpportunity`, collecte les métadonnées et vérifie séparément `DISCOVER`, `FETCH_DETAILS` et `STORE_CONTENT`. La source est `APPROVED`/`ENABLED` et le droit `REDISTRIBUTE_CONTENT` est validé pour l’API de catalogue. Chaque exécution traite au plus 10 fiches selon la configuration actuelle ; la pagination `startRecordNum` est reprise depuis un curseur PostgreSQL durable, propre à la source et au filtre de recherche.
- API du catalogue : `GET /api/v1/opportunities` expose uniquement les métadonnées mises en cache, après une vérification de gouvernance `REDISTRIBUTE_CONTENT`. La route est consommée par le proxy authentifié EventLink `GET /opportunities` et par les outils Akin dans l'environnement local. Elle renvoie provenance, dates, métadonnées, classification déterministe versionnée et attribution Grants.gov. Un contrôle Bearer optionnel à jeton partagé est disponible pour les appels de service ; il reste désactivé tant que les deux consommateurs EventLink n'envoient pas le secret. Le contrat courant est détaillé dans [`docs/integration/eventlink-current-contract.md`](docs/integration/eventlink-current-contract.md).
- Classification : `OpportunityRelevancePolicy` (version `1.0.0`) distingue le public demandeur, la pertinence étudiante, les signaux d’éligibilité internationale et les informations de financement sans transformer une information manquante en autorisation. Cette classification est un signal de tri, pas une décision juridique.
- Résolution autonome des identités : dossiers versionnés et append-only, réveil sur nouvelles preuves, réévaluation indépendante, collecte complémentaire via connecteurs explicitement autorisés, curseurs distincts par dossier, budgets par dossier/source/fenêtre de 24 heures, reprise bornée et rotation équitable de la file. Les résultats de recherche ne deviennent jamais seuls une décision d'identité.
- Validation globale du 27 décembre 2026 : Le dernier `scripts/quality/check_all.sh` a réussi avec **1 082 tests**, 87,87 % de couverture, Ruff lint, formatage sur 412 fichiers, Pyright strict sans diagnostic et génération DDL Alembic jusqu'à la révision 0020. Les **12 tests PostgreSQL dédiés** sont ignorés dans ce run faute d'URL de test ; ils avaient réussi séparément sur une base jetable le 27 décembre. Il faut donc distinguer le dernier run global (1 082 réussis, 12 ignorés) du run PostgreSQL dédié précédent (12 réussis). Les smoke tests matching et RabbitMQ/Dramatiq ont également réussi. Le rapport distingue les instantanés de la base active, les diagnostics dry-run et les tests synthétiques : [validation du pipeline réel — 27 décembre 2026](docs/development/live-pipeline-validation-2026-12-27.md).

### Prochaines tâches

1. **Activer l'authentification service-à-service :** le garde-fou Bearer est implémenté côté Agent mais désactivé. Modifier le proxy `GET /opportunities` et l'appel du catalogue dans Akin pour envoyer le même secret depuis une variable protégée, ajouter les tests EventLink, puis activer `OPPORTUNITY_CATALOG_SERVICE_TOKEN` côté Agent et valider les deux parcours HTTP.
2. **Compléter la synchronisation inter-systèmes :** définir avec le backend EventLink les événements, les demandes de recherche, les statuts de tâches, l'outbox de livraison, les accusés, les reprises et la réconciliation. Ne pas réutiliser l'outbox interne de matching.
3. **Fonctionnalités utilisateur :** construire la recherche personnalisée, les recommandations, les veilles persistantes et l'assistance documentaire/RAG en gardant les réponses reliées aux preuves et les préférences sous la responsabilité d'EventLink.
4. **Qualité des données et couverture des sources :** mesurer fraîcheur, complétude des dates/éligibilités/financements et pertinence ; qualifier des sources institutionnelles adaptées au Bénin et à l'Afrique francophone. Brave Search est toujours `REVIEW_REQUIRED` et ne doit pas être activé avant revue et approbation.
5. **Préparation production :** DNS/egress contrôlé, observabilité, audit sécurité, tests de charge, CI et procédures de déploiement/rollback. La sauvegarde et sa restauration sur base jetable ont été vérifiées ; ces contrôles doivent être intégrés à une procédure opérationnelle régulière.
6. **Validation d'identité propriétaire :** terminer la vérification du parcours OIDC de la console propriétaire avec les URI autorisées dans ZITADEL et un jeton frais.

La stack locale est opérationnelle pour le développement et le test, mais elle n’est pas prête pour la production. Les contrats EventLink complets, la synchronisation sortante, les politiques réseau d’egress, la répétabilité des sauvegardes/restaurations en exploitation, la supervision, les audits de sécurité et les tests de charge doivent encore être vérifiés. Le détail des tranches construites et de leurs contrôles est suivi dans [`docs/development/implementation-log.md`](docs/development/implementation-log.md).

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

## État actuel du dépôt — 27 décembre 2026

Le relevé d'exécution du 27 décembre confirme la migration active `0020_match_resolution_acquisition_rotation`, la sauvegarde PostgreSQL restaurée sur une base jetable et la disponibilité de l'API après les validations. À l'instantané documenté, le catalogue comptait **803 publications sources et 803 opportunités canoniques**, avec 2 750 versions de publications, 2 014 liens source-canonique, 40 135 candidats de rapprochement, 1 355 évaluations persistées et 36 756 décisions persistées. Les 46 événements de changement de preuve observés étaient tous traités. Ces volumes sont un instantané de base active : les workers peuvent les faire évoluer.

Le parcours réel **NEA Research Grants in the Arts, FY 2028** (Grants.gov `364364`) a été suivi jusqu'à la projection canonique, aux six candidats évalués et aux six décisions `DISTINCT` persistées. Le diagnostic historique des 40 135 candidats a été exécuté en dry-run sans écriture. Les tests de matching, de worker RabbitMQ/Dramatiq et les validations qualité sont documentés dans [le rapport du 27 décembre](docs/development/live-pipeline-validation-2026-12-27.md).

EventLink et Akin consomment déjà le catalogue par une lecture synchrone locale. Cette liaison n'est toutefois pas une intégration complète : l'appel interne ne possède pas encore d'authentification service-à-service, et la synchronisation asynchrone, la personnalisation, les recommandations, les veilles, le RAG et la réconciliation restent à construire. Brave Search reste `REVIEW_REQUIRED`. L'environnement est validé pour le développement et les tests observés, pas pour la production. Voir aussi le [contrat EventLink actuellement observé](docs/integration/eventlink-current-contract.md).

---

**Projet :** EventLink Opportunity Agent<br>
**Dépôt :** [`EgueRichnel2025/eventlink-opportunity-agent`](https://github.com/EgueRichnel2025/eventlink-opportunity-agent)<br>
**Document de référence :** [`docs/CONCEPTION_AGENT.md`](docs/CONCEPTION_AGENT.md)
