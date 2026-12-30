# EventLink / Akin — chantiers restant à terminer

**Date du relevé initial : 28 décembre 2026**
**Dernière mise à jour : 30 décembre 2026 (première tranche du chantier 3)**
**Périmètre :** Opportunity Agent Akin et son intégration à EventLink.
**Référence :** `CONCEPTION_AGENT.md`, `docs/development/implementation-status-matrix-2026-12-28.md` et `docs/development/implementation-log.md`.

Ce document centralise les 14 chantiers restant à terminer. Le tableau conserve le relevé initial du 28 décembre 2026 et a été actualisé avec les exécutions vérifiées dans cette session. Les tests sur source simulée ne valent pas autorisation d'utiliser une source réelle.

## Liste des 14 chantiers

| N° | Chantier | État au relevé | Travaux restant à accomplir |
|---:|---|---|---|
| 1 | Profils de validation | Terminé pour `scholarship-general-v1` | DRAFT créé via l'API propriétaire (révision 1), soumis à la revue (`IN_REVIEW`, révision 2), puis explicitement approuvé (`APPROVED`, révision 3) le 28 décembre 2026. Titre seul requis/critique. Les grants d'autorité par source et champ restent une gouvernance distincte : le test Stage C utilise des autorisations fictives et ne les approuve pas pour un fournisseur réel. |
| 2 | Tests PostgreSQL / RabbitMQ de bout en bout du Stage C | Terminé pour le pipeline synthétique ; activation réelle toujours bloquée par les autorisations fournisseur | Base dédiée `eventlink_stage_c_test` migrée jusqu'à `0026_source_item_deduplication_decisions`. Parcours applicatif contrôlé : 3 publications découvertes, 39 champs extraits, 2 validations acceptées, 1 `NEEDS_REVIEW`, décisions `CREATE_NEW` / `LINK_TO_EXISTING` / `REVIEW_REQUIRED`, une bourse canonique liée à deux publications. Worker Dramatiq réel et vhost isolé `stage_c_test` : retry automatique après incohérence de pagination ; redelivery RabbitMQ après `SIGKILL` entre les commits du pipeline et l'écriture du curseur ; second test `SIGKILL` pendant une transaction PostgreSQL ouverte après `INSERT`/`flush` de la projection canonique, vérification `idle in transaction`, invisibilité depuis une autre connexion et rollback après perte du backend ; deux livraisons strictement identiques traitées simultanément sur deux threads, une seule publication et une seule opportunité, deux observations, un `advanced` et un `conflict` au compare-and-swap du curseur. Vérification finale concurrente : 1 Source Item, 2 observations, 13 champs extraits, 1 validation, 1 décision, 1 opportunité canonique, 1 curseur. Régression ciblée combinée : 296 tests réussis, 1 avertissement Pika (`BlockingConnection`). Pas d'autre test de résilience restant pour ce pipeline synthétique. L'activation en production reste interdite tant que les autorisations réelles par fournisseur, opération et champ n'ont pas été vérifiées et explicitement accordées.
| 3 | Métriques, dashboard et diagnostic des workers | 99 % — Job History durable, métriques HTTP/jobs, heartbeats, santé des processus, traçage distribué et tableau Grafana provisionné | `/metrics` expose HTTP, agrégats PostgreSQL des jobs, heartbeats worker/Scheduler et compteurs du pool PostgreSQL ; `job_runs`/`job_execution_events` restent ordonnés et append-only ; chaque processus Dramatiq et Scheduler écrit son heartbeat ; Docker healthchecks exigent deux processus worker et un Scheduler (profil automation facultatif) ; RabbitMQ `rabbitmq_prometheus` expose messages prêts/non acquittés et consommateurs ; Prometheus collecte API/RabbitMQ/Collector/Jaeger avec sept alertes de base ; OpenTelemetry instrumente FastAPI, HTTPX, SQLAlchemy et Scheduler → en-têtes W3C AMQP → trace worker liée par span link ; Collector tail-sampling et Jaeger/Badger sont configurés ; Grafana OSS 13.4.1 provisionne un dashboard 13 panneaux en lecture seule, UI loopback et stockage indépendant. Validations : 1 645 tests au total (unitaires, architecture et intégration PostgreSQL/RabbitMQ), tous réussis ; le scénario Job History inclut 48 écritures concurrentes sur un même job ; Ruff check/format sur 601 fichiers ; Pyright (0 diagnostic) ; `uv lock --check` ; Compose ; promtool (configuration + 7 règles) ; Collector ; Jaeger et runtime Grafana éphémère validés. La politique Job History est formalisée (90 jours en ligne, 365 jours au total) dans `job-history-retention-policy-2026-12-30.md` ; restent l’outil d’archive/restauration et la purge contrôlée, les notifications Alertmanager, la calibration des seuils et les tests prolongés de charge/panne/reprise/restauration. Aucun profil observability n’a été activé et aucun service applicatif n’a été redémarré. |
| 4 | Recherche multi-sources et couverture Afrique / Bénin | Partiel | Étendre les requêtes FR/EN et les sources autorisées ; inclure les opportunités et ressources d'apprentissage ; borner les coûts et mesurer la couverture et la fraîcheur. Le parcours Web Search existant renvoie déjà des résultats transitoires non persistés lorsque `DISCOVER` est autorisé. Smoke HTTP réel Agent→Tavily du 28 décembre : HTTP 200, 5 résultats FR, `persisted=false`, `results_are_verified_opportunities=false`; 34 tests EventLink `agent_service.py` réussis. Le test live depuis l’API EventLink reste à effectuer lorsque son service sera lancé. Audit PostgreSQL du registre courant effectué le 28 décembre : Grants.gov v3 APPROVED/ENABLED avec redistribution explicitement scoped ; EU Funding & Tenders v2 APPROVED/ENABLED mais sans `REDISTRIBUTE_CONTENT` ; Tavily v2 APPROVED/ENABLED avec `DISCOVER` seulement ; Brave v2 APPROVED mais sans état opérationnel ; X v2 APPROVED mais sans état opérationnel et `DISCOVER` seulement. Voir `docs/source-governance/2026-12-28-live-authorization-audit.md`. |
| 5 | AI Analyzer générique | À faire | Construire l'analyseur multi-connecteurs derrière des ports interchangeables ; produire assertions et preuves traçables, conserver les incertitudes et versions, respecter les budgets et ne jamais inférer les faits absents. |
| 6 | Catalogue multi-sources | Partiel | Séparer le catalogue persistant des résultats transitoires ; ne jamais persister le contenu d'une source qui interdit le stockage ; vérifier les scopes de redistribution, l'attribution et la pagination. Ne pas publier les données EU sans `REDISTRIBUTE_CONTENT` explicite. |
| 7 | Recommandations personnalisées | À faire | Mettre en place les profils et préférences, le matching utilisateur-opportunité, les explications, les versions, le recalcul, les différences et l'idempotence. |
| 8 | Veilles personnalisées persistantes | À faire | Implémenter la création, modification, suspension et révocation des veilles, leurs déclencheurs, la coalescence, le recalcul et les quotas. |
| 9 | Notifications et suivi des candidatures | À faire | Définir les contrats événementiels et les notifications de nouvelles opportunités, changements et échéances ; ajouter le suivi explicite des candidatures. |
| 10 | Knowledge Retrieval / RAG | À faire | Construire l'ingestion documentaire, le chunking, les embeddings, le stockage pgvector, la recherche hybride FTS + vecteurs, le RRF et les citations vérifiables. |
| 11 | Expérience conversationnelle Akin dans EventLink | Partiel | Finaliser les parcours UX, les clarifications, les erreurs, l'historique et les tests E2E du chat ; distinguer clairement le chat Akin du RAG côté Agent. |
| 12 | Synchronisation Agent ↔ EventLink | Partiel | Compléter la synchronisation Agent vers EventLink, l'outbox/inbox, les webhooks signés, les confirmations métier et la réconciliation. |
| 13 | Sauvegardes, sécurité et résilience | Partiel | Tester les sauvegardes et restaurations, la reprise après incident, les audits, les tests de charge et les objectifs RPO/RTO ; documenter les procédures opérationnelles. |
| 14 | Interface Flutter et tests E2E | Partiel | Examiner les modifications Flutter préexistantes sans les écraser, vérifier le rendu et les interactions, puis compléter les tests de bout en bout. |

## Décisions métier intégrées le 28 décembre 2026

- Une échéance absente ne supprime pas une opportunité ; « candidature continue » n'est affiché que si la source le confirme.
- Un montant absent ne supprime pas une opportunité et n'est jamais inventé.
- Un financement réservé aux établissements / organisations est classé `INSTITUTIONAL_FUNDING`, pas comme bourse individuelle.
- Une éligibilité inconnue reste visible avec l'avertissement français validé dans le profil DRAFT et le contrat API.
- Les restrictions explicites de nationalité / pays doivent être comparées au profil de recherche utilisateur.
- Akin distingue `LEARNING_RESOURCE` (MOOCs, cours, certifications, parcours) des `TRAINING` (ateliers, bootcamps, formations événementielles) et des opportunités de candidature.
- Pour une source qui interdit la conservation, aucun contenu, résumé persistant, embedding, extrait ou fiche canonique dérivée n'est stocké. Si la découverte et l'affichage ponctuel sont autorisés, Akin transmet un résumé transitoire et le lien officiel ; sinon, la source est ignorée.
- Les durées 24 h / 7 jours restent des propositions non approuvées et ne s'appliquent jamais à une source interdisant le stockage.

## Garde-fous à préserver

- Le gate Stage C reste désactivé sur le worker opérationnel ; `VALIDATION_ENGINE_ENFORCED_CATEGORIES` y est toujours vide. Le profil `scholarship/general` est approuvé, mais cela n'active pas le worker.
- Tout autre profil ou grant d'autorité doit faire l'objet de sa propre décision explicite et revue métier. Les grants fictifs du test ne valent aucune autorisation fournisseur réelle.
- EU Funding & Tenders reste exclu du catalogue public tant que le droit `REDISTRIBUTE_CONTENT` n'est pas accordé.
- X API reste désactivée ; aucun appel payant sans autorisation budgétaire explicite.
- Ne pas activer Brave Search ni des flux RSS tiers sans revue des droits, coûts et conditions de réutilisation.
- Aucun courrier, formulaire, contact externe ou dépôt de candidature sans instruction explicite.
- Préserver les modifications préexistantes du dépôt EventLink ; ne pas utiliser `git add .` sans inspection préalable.
- Aucun push Git sans demande explicite.

## Point de reprise documentaire

Le profil général des bourses est approuvé. Le pipeline Stage C synthétique a passé les tests de chemin normal, retry, redelivery après crash, rollback d'une transaction PostgreSQL ouverte, livraisons concurrentes et compare-and-swap du curseur (296 tests ciblés réussis). Le chantier de tests de résilience est terminé pour ce périmètre isolé. Avant toute activation réelle d'une source additionnelle ou extension de scope, il reste à établir et vérifier les droits fournisseur réels pour chaque opération, champ, stockage, analyse, conservation et redistribution. Le registre actuel a été audité directement dans PostgreSQL et son relevé est dans `docs/source-governance/2026-12-28-live-authorization-audit.md`. Aucun grant synthétique ne vaut autorisation réelle. Le worker opérationnel garde `VALIDATION_ENGINE_ENFORCED_CATEGORIES` non configuré.

## Suivi d'avancement

Mettre à jour ce document au fur et à mesure, en conservant l'historique des décisions et en distinguant clairement : `À faire`, `En cours`, `Bloqué`, `Terminé`. Ne marquer un chantier `Terminé` qu'après vérification du code, des tests et des preuves d'exécution correspondantes.
