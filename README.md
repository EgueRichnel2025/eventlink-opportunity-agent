# EventLink Opportunity Agent

Agent autonome de découverte, de vérification et de recommandation d'opportunités, conçu pour fonctionner comme un service indépendant connecté à **EventLink**.

> **État du projet — 15 décembre 2026 :** l'étape 5 (implémentation et validation d'exécution) est en cours. Le backend Python, les migrations PostgreSQL, la gouvernance versionnée des sources, les API administratives JWT/JWKS, les workflows de connecteurs et un premier adaptateur RSS/Atom sont implémentés et testés. Aucun fournisseur OIDC, flux public, endpoint EventLink ou worker de production n'est configuré ; cette base ne doit donc pas encore être considérée comme un service opérationnel déployé.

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

La structure cible du dépôt sépare explicitement les stacks :

```text
backend/          Application Python et tests du backend
infrastructure/   Docker, Compose, PostgreSQL, RabbitMQ et observabilité
docs/             Conception et documentation du projet
scripts/          Commandes de qualité et opérations explicites
.github/          Workflows GitHub Actions
```

Cette arborescence est en cours de matérialisation : le backend, les tests, les migrations et les scripts de qualité existent déjà. Les modules d'infrastructure, workers, observabilité et les workflows de déploiement restent à compléter. Les responsabilités détaillées et les règles d'import figurent dans le document de conception.

## Technologies retenues en conception

Les choix ci-dessous constituent la cible technologique initiale. Ils ne signifient pas que les dépendances sont déjà installées, que leurs versions sont verrouillées ou que les services ont été testés dans ce dépôt.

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
| 5 | Implémentation, tests et validation d'exécution | **EN COURS — domaine, catalogue/matching, gouvernance PostgreSQL, auth JWT/JWKS, API admin, contrat connecteur, adaptateur RSS/Atom, registre opérateur et orchestration Dramatiq/APScheduler codés et testés** |

### Démarrage de l'environnement de développement

Depuis la racine du dépôt, avec `uv` installé :

```bash
./scripts/development/install_dev.sh
./scripts/quality/check_all.sh
```

Le premier script installe le runtime Python 3.14.11 géré par uv et synchronise les dépendances verrouillées. Le second exécute Ruff, Pyright, pytest et la mesure de couverture. Les détails et commandes individuelles sont disponibles dans [`docs/development/setup.md`](docs/development/setup.md).

### Déploiement local Docker Compose

Le socle de déploiement (PostgreSQL 18.7, RabbitMQ 4.4.2, migrations et worker) est défini dans [`compose.yaml`](compose.yaml). Le scheduler est opt-in via le profil `automation`. Suivre [`docs/deployment-docker-compose.md`](docs/deployment-docker-compose.md) et utiliser `.env.example` comme modèle ; aucune source n’est activée par défaut. Le build et l’exécution de la stack restent à valider sur un daemon Docker accessible.

### Socle déjà implémenté

- Runtime Python 3.14.11 géré par uv, dépendances déclarées/verrouillées et commandes reproductibles.
- Identifiants UUIDv7, erreurs métier et objets-valeurs partagés (`DateRange`, `LanguageCode`, `Location`).
- Gouvernance des sources : séparation disponibilité/autorisation et périmètres explicites par méthode, opération, type de contenu et finalité. `EvaluateSourceUsage` applique ces règles avant les opérations réseau ; `PersistNormalizedSourceItem` exige une permission `STORE_CONTENT` actuelle avant toute écriture.
- `SourceItem` : identité propre à une source, provenance de collecte et versionnement par empreinte de contenu. `SourceItemObservation` conserve chaque acquisition et référence la version exacte, même lorsque le contenu n'a pas changé.
- `CanonicalOpportunity` : statuts métier, matrice de transitions, association aux publications sources et protection de l'activation par confirmation EventLink.
- Assertions extraites : valeurs explicites ou inférées, évaluations de champ explicites/inférées/manquantes/contradictoires, preuves localisables et liées à une version précise du `SourceItem` ; les versions de l'analyse et du schéma sont conservées.
- Matching : décisions `SAME_OPPORTUNITY`, `DISTINCT_OPPORTUNITY`, `UNCERTAIN_MATCH` et `CANNOT_LINK`, avec critères et références d'assertions audités. Un score de similarité seul ne peut pas autoriser une fusion.
- MatchCandidate : candidats de comparaison versionnés par version de SourceItem et d'opportunité, avec méthode de récupération et score éventuel. Un candidat sert à organiser les comparaisons, sans établir une identité.
- Contraintes `CANNOT_LINK` : séparation durable d'une paire seulement après une décision `DISTINCT_OPPORTUNITY` étayée ; les contraintes sont versionnées, symétriques, peuvent être levées après une réévaluation décisive et bloquent les décisions `SAME_OPPORTUNITY` tant qu'elles sont actives. La liste des contraintes doit être fournie explicitement à chaque création de décision.
- Couche application initiale : contrats et cas d'usage asynchrones pour le matching, la libération contrôlée des contraintes, la gestion administrative des sources et la persistance des publications normalisées. `ManageSourceGovernance` expose l'enregistrement, l'approbation, la demande de revue, la suspension et le rejet ; chaque action est propriétaire-only, versionnée et auditée. `EvaluateSourceUsage` lit l'autorisation courante dans PostgreSQL ; `PersistNormalizedSourceItem` verrouille cette autorisation pendant le contrôle `STORE_CONTENT`, puis écrit la publication et son observation dans la même transaction.
- Persistance PostgreSQL du matching : modèles SQLAlchemy pour les candidats, les décisions append-only, les agrégats de contraintes et leurs révisions immuables ; repositories asynchrones ; MatchingUnitOfWork avec commit/rollback ; moteur Psycopg 3 et session factory ; migration Alembic initiale.
- Persistance du catalogue : SourceItems avec identité contextualisée par source et versions de contenu immuables ; opportunités canoniques avec versions de détail/statut et rattachements datés à la version exacte de chaque SourceItem ; repositories asynchrones et CatalogUnitOfWork. Les écritures de versions utilisent des verrous de ligne et des versions attendues.
- Schéma PostgreSQL : treize tables applicatives, cinq migrations Alembic en chaîne, pointeurs de version différés, contraintes d'unicité source-scopées et clés étrangères reliant candidats/décisions/contraintes au catalogue canonique et les autorisations à leurs versions immuables.
- Authentification HTTP : JwksJwtAccessTokenVerifier vérifie les JWT via un JWKS configuré (RS256 par défaut, ES256 en option) et les claims requis avant de construire un AuthenticatedActor. Un vérificateur absent ou indisponible échoue en 503 ; un jeton invalide est rejeté en 401. Aucun fournisseur, issuer, audience, endpoint JWKS ni identité propriétaire réelle n'est encore configuré.
- Contrat commun des connecteurs : SourceConnector déclare l'identité de la source, la méthode d'accès, le type MIME attendu et les opérations de santé/découverte. CheckSourceConnectorHealth précontrôle un droit exact CHECK_HEALTH avant le réseau, puis persiste le résultat technique ; cette opération n'exige pas que la source soit déjà ENABLED, mais elle doit être explicitement approuvée. DiscoverSourceItems exige DISCOVER approuvé et un état technique ENABLED, vérifie la provenance des publications, puis délègue chaque stockage à PersistNormalizedSourceItem, qui revalide séparément STORE_CONTENT.
- Registre de connecteurs fermé par défaut : `SourceConnectorRegistry` résout une source vers un adaptateur uniquement à partir de son `source_id`. `StaticSourceConnectorRegistry` est immuable, refuse les doublons et ne possède aucun mécanisme de repli vers une URL fournie par une requête. `SourceConnectorSettings` lit l'allowlist opérateur `SOURCE_CONNECTOR_RSS_FEEDS` (JSON), associe les identifiants UUID existants à des endpoints RSS/Atom fixes et masque les URL comme secrets dans la configuration ; aucun flux n'est préconfiguré. Les workflows résolvent désormais l'adaptateur par la source demandée et renvoient une ressource non trouvée si elle n'est pas configurée. Le registre expose `aclose()` pour fermer les transports au shutdown ; `install_source_connector_registry` l’installe dans `app.state`, l’enregistre au shutdown et `get_source_connector_registry` échoue en 503 si le bootstrap est absent.
- Premier adaptateur RSS 2.0 / Atom : RssFeedConnector normalise les titres, descriptions, liens, auteurs, dates, langues et empreintes de contenu tout en conservant la provenance. Les requêtes sont bornées en temps et en taille, HTTPS est obligatoire dans la configuration opérateur, les redirections et proxies hérités sont désactivés, les réponses MIME sont vérifiées et les DTD/entités XML sont refusées. Aucun flux public réel n'est choisi ou contacté dans les tests.
- Orchestration des sources : deux acteurs Dramatiq (healthcheck et découverte bornée) consomment la queue RabbitMQ `source-connectors`. Un processus APScheduler indépendant envoie un healthcheck immédiat et programme la découverte après un délai, puis selon des intervalles configurables. Les acteurs utilisent les workflows gouvernés existants, des pools PostgreSQL par worker et des ressources asynchrones créées/fermées par message. Le scheduler et les workers sont des processus séparés ; le scheduler doit être lancé en un seul exemplaire.
- Garde-fous architecturaux : tests AST interdisant à l'application de dépendre des frameworks et adaptateurs externes.
- Contrôles exécutés le 15 décembre 2026 après l'orchestration des connecteurs : 434 tests réussis, dont les six tests d'intégration sur PostgreSQL 18.7 réel, couverture 92,41 %, Ruff propre (218 fichiers formatés) et Pyright strict à 0 erreur/0 avertissement/0 information. Les cinq migrations Alembic offline upgrade/downgrade passent ; les migrations 0001 à 0005 sont appliquées à eventlink_test (13 tables applicatives). Le build wheel/sdist passe également.

### Prochaines tâches

1. Choisir/configurer le fournisseur OIDC et l'identité propriétaire, renseigner les variables JWT/JWKS, puis valider les vrais access tokens, claims et scopes en environnement contrôlé.
2. Enregistrer une première source RSS/Atom, faire approuver séparément CHECK_HEALTH, DISCOVER et STORE_CONTENT, fournir son URL par configuration sécurisée et exécuter un healthcheck réel sous une politique réseau d'egress.
3. Exécuter et valider le socle Docker Compose (PostgreSQL, RabbitMQ, migration et worker), puis activer exactement un scheduler après configuration d'une source approuvée ; ajouter ensuite supervision des processus, files et tâches échouées.
4. Construire l'extraction documentaire, la validation des assertions et la consolidation canonique au-delà des champs disponibles dans RSS/Atom.
5. Finaliser le contrat d'intégration EventLink et la synchronisation/réconciliation, puis CI/CD, sécurité, performance et résilience.

Le dépôt ne doit pas être présenté comme opérationnel tant que le fournisseur OIDC, des sources et périmètres approuvés, les workers, les politiques réseau de sortie et les intégrations EventLink n'ont pas été configurés et testés en environnement contrôlé. Le socle Compose est défini, mais son image n'a pas encore été construite ni démarrée sur cette machine. Le détail des tranches construites et de leurs contrôles est suivi dans [`docs/development/implementation-log.md`](docs/development/implementation-log.md).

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

Le registre d'autorisations et le dernier statut opérationnel des sources sont persistés dans PostgreSQL. La façade administrative JWT/JWKS, les workflows RSS/Atom et un registre applicatif d'adaptateurs configurés existent ; aucun fournisseur d'identité, source ou flux réel n'est configuré. Une utilisation réelle nécessite une source enregistrée, une approbation exacte de CHECK_HEALTH, DISCOVER et STORE_CONTENT, une entrée dans SOURCE_CONNECTOR_RSS_FEEDS et une politique réseau d'egress. Les workers et le scheduler sont implémentés, mais aucun RabbitMQ réel ni worker/scheduler de production n'est configuré ou lancé. Un Dockerfile et un Compose de déploiement local sont désormais présents ; leur configuration statique est valide, mais le build d'image et l'exécution réelle restent à valider (l'accès au socket Docker est refusé pour l'utilisateur courant). La supervision, la CI de déploiement et l'intégration EventLink réelle restent à construire et valider ; aucun service de production n'est déclaré opérationnel.

---

**Projet :** EventLink Opportunity Agent<br>
**Dépôt :** [`EgueRichnel2025/eventlink-opportunity-agent`](https://github.com/EgueRichnel2025/eventlink-opportunity-agent)<br>
**Document de référence :** [`docs/CONCEPTION_AGENT.md`](docs/CONCEPTION_AGENT.md)
