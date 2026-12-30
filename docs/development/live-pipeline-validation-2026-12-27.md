# Validation du pipeline réel — 27 décembre 2026

## Périmètre

Ce relevé distingue trois vérifications : le diagnostic historique des candidats, les tests synthétiques sur ressources jetables et l'observation d'un parcours réel Grants.gov dans la base active. Les commandes de backfill ont été lancées sans `--apply`. Elles n'ont persisté ni évaluation ni décision et n'ont contacté aucun connecteur.

Les services applicatifs sont restés actifs pendant les contrôles. Les compteurs de la base peuvent donc évoluer indépendamment des commandes de diagnostic ; les résultats ci-dessous sont des instantanés horodatés, pas une promesse d'immuabilité.

## Couverture du diagnostic historique

Au dernier point de contrôle du 27 décembre, à 09:24:30 UTC :

| Statut calculé par le dry-run | Candidats |
| --- | ---: |
| `decisive_distinct` | 10 640 |
| `stale_candidate` | 29 495 |
| Total parcouru | **40 135** |

Le parcours comprend les 39 834 candidats de la première couverture, les 911 insertions apparues après cette première frontière, puis 301 candidats plus récents. Le curseur final ne laissait aucun candidat supplémentaire dans la plage observée.

Ces catégories sont le résultat de l'évaluateur en mode diagnostic. Elles ne correspondent pas au nombre d'évaluations persistées : le backfill n'a effectué aucune insertion, aucune réutilisation persistée, aucune synchronisation de dossier et aucune écriture de décision.

## Instantané du catalogue actif

| Entité | Nombre observé |
| --- | ---: |
| Publications sources | 803 |
| Versions de publications | 2 750 |
| Observations de publications | 3 618 |
| Évaluations de champs | 26 650 |
| Assertions extraites | 26 385 |
| Preuves source | 26 385 |
| Opportunités canoniques | 803 |
| Liens source ↔ canonique | 2 014 |
| Candidats de rapprochement | 40 135 |
| Évaluations de rapprochement persistées | 1 355 |
| Décisions de rapprochement persistées | 36 756 |
| Dossiers de supervision ouverts | 0 |
| Événements de changement de preuve | 46 |

Les 46 événements de changement de preuve avaient tous un `processed_at` renseigné au moment du contrôle ; aucun n'était en attente. Le dernier événement observé datait de 09:24:30 UTC.

Les publications présentes dans cet instantané provenaient du connecteur `grants-gov-api-v1`. L'autorisation Grants.gov était `APPROVED`, son état opérationnel `ENABLED` et sa révision d'autorisation 3. Brave Search API et `zitadel-auth-check` restaient `REVIEW_REQUIRED` ; aucune acquisition via ces sources n'a été déclenchée.

## Trace d'une publication Grants.gov réelle

Publication observée : **NEA Research Grants in the Arts, FY 2028** (identifiant externe Grants.gov `364364`).

Pour sa version courante 4, l'instantané PostgreSQL montrait :

- 12 assertions explicites, couvrant l'identifiant, l'organisateur, le statut, le titre, les dates d'ouverture et de clôture, les types de demandeurs admissibles et les principaux champs de financement ;
- 12 preuves source associées à ces assertions ;
- 13 évaluations de champs ;
- un lien vers l'opportunité canonique correspondante ;
- 6 candidats de rapprochement, tous sur des versions canoniques courantes ;
- 6 évaluations `decisive_distinct`, avec des décisions `DISTINCT` persistées ;
- un événement de changement de preuve pour la version 4, marqué comme traité.

Cette trace confirme, pour cet échantillon réel, la continuité publication → extraction structurée → preuves → projection canonique → récupération des candidats → évaluation et décision. Elle ne remplace pas un test d'acceptation de l'interface EventLink ni une vérification de synchronisation avec un consommateur externe.

## Tests exécutés

| Vérification | Résultat |
| --- | --- |
| `scripts/development/smoke_matching_pipeline.sh` | Réussi sur une base PostgreSQL neuve ; scénario DISTINCT résolu et scénario de conflit interne maintenu en attente, sans décision contradictoire |
| `scripts/development/smoke_rabbitmq_worker.sh` | Réussi sur le clone isolé `eventlink_upgrade_test` à la révision 0020 ; tâche consommée par le worker via un vhost temporaire |
| `scripts/quality/check_all.sh` (dernier run après le garde-fou fail-closed) | 1 082 tests réussis, 12 tests PostgreSQL dédiés ignorés faute d'URL de test, couverture 87,87 % |
| Tests PostgreSQL dédiés | 12 réussis sur une base neuve `eventlink_pg_quality_20261227_test` |

Les bases et rôles jetables des smoke tests et des tests PostgreSQL ont été supprimés. Après le premier smoke RabbitMQ, l'image `eventlink-opportunity-agent:smoke` a dû être supprimée manuellement : le trap du script ne la retirait pas. Le trap a été corrigé pour supprimer ce tag automatiquement lors des prochains runs. Le clone `eventlink_upgrade_test` a conservé ses compteurs avant/après. L'API active répondait `/health/ready` après les tests.

Les contrôles qualité globaux ont aussi confirmé Ruff, le formatage (412 fichiers), Pyright strict (0 erreur, 0 avertissement, 0 information) et la génération DDL Alembic upgrade/downgrade jusqu'à 0020.

## Ce qui reste à valider

1. Parcours d'intégration EventLink : contrats API/événements, synchronisation sécurisée, outbox, accusés de réception et réconciliation avec le consommateur réel.
2. Parcours utilisateur : recherche personnalisée, recommandations, suivis/alertes persistants et assistance documentaire.
3. Couverture des sources au Bénin et en Afrique francophone. Brave Search ne doit pas être activé avant sa décision de gouvernance.
4. Préparation de production : DNS et egress contrôlé, sauvegardes/restauration, observabilité, audit de sécurité, tests de charge et procédure de déploiement/rollback.
5. Validation du flux OIDC réel de la console propriétaire après confirmation des URI autorisées dans ZITADEL.

Ce relevé clôt les contrôles de matching historiques et les smoke tests décrits ci-dessus ; il ne déclare pas le produit complet ni prêt pour une mise en production.


## Déploiement API-only et contrat catalogue

Le 27 décembre 2026, l'image applicative a été reconstruite puis seul le conteneur `api` a été recréé avec `--no-deps`. Aucun job de migration n'a été exécuté. PostgreSQL, RabbitMQ, worker et scheduler sont restés sur leurs IDs de conteneur et heures de démarrage précédents.

Vérifications HTTP après le redémarrage :

- `GET /health/ready` : HTTP 200, `{"status":"ready"}`.
- `GET /api/v1/opportunities?limit=2&offset=0` : HTTP 200, deux fiches.
- Clés page : `items`, `limit`, `offset`, `has_more`.
- Clés de fiche : les douze champs prévus dans la section 2 du contrat EventLink.
- Chaque entrée `classification.evidence` ne contient que `field` et `explanation`.

La suite API compte 71 tests réussis après l'ajout des quatre tests HTTP isolés. Le contrôle qualité global complet est relancé séparément après ces changements ; ses résultats seront consignés à part.
