# Backfill contrôlé des évaluations de rapprochement historiques

La migration du schéma vers Alembic `0020` crée la persistance des évaluations et des
cas de revue, mais elle ne calcule pas les évaluations pour les candidats déjà stockés.
Le module `opportunity_agent.maintenance.backfill_match_evaluations` permet de traiter
ces candidats existants sans les régénérer.

## Principes de sécurité

- L'exécution est un **aperçu en lecture seule par défaut**. Les écritures nécessitent
  explicitement `--apply`.
- Le traitement est borné à 100 candidats par page et 5 000 candidats par invocation.
  La reprise utilise un curseur UUID stable (`candidate_id`), sans offset qui se décale.
- Les preuves d'extraction déjà persistées sont réutilisées. Le programme ne contacte
  aucun connecteur, ne relance aucune acquisition HTTP et ne récupère pas de nouvelle
  publication.
- En mode `--apply`, le programme enregistre les évaluations idempotentes et ouvre ou
  actualise les dossiers correspondant aux conflits, incertitudes ou preuves
  insuffisantes. Il n'importe ni n'appelle le cas d'usage de décision : aucune décision
  `same_opportunity`, `distinct_opportunity` ou fusion n'est écrite.
- Les candidats sans opportunité canonique source unique sont comptés comme ignorés.
  Les candidats obsolètes sont évalués comme `stale_candidate` par le cas d'usage
  existant et ne sont pas recalculés sur une version différente.

## Aperçu d'un premier lot

Depuis la racine du dépôt, avec les variables `EVENTLINK_DATABASE_URL` chargées dans
l'environnement du conteneur Compose :

```bash
docker compose run --build --rm --no-deps api \
  python -m opportunity_agent.maintenance.backfill_match_evaluations \
  --limit 25 --batch-size 10
```

Cette commande ne réalise aucune écriture. Examiner les compteurs par statut, les
éléments ignorés et `last_candidate_id` avant de décider d'appliquer le traitement.

## Application et reprise

Après validation explicite des résultats de l'aperçu :

```bash
docker compose run --rm --no-deps api \
  python -m opportunity_agent.maintenance.backfill_match_evaluations \
  --apply --limit 100 --batch-size 25
```

Par défaut, le parcours commence par les UUID de candidats les plus récents : les
versions ont davantage de chances d'être encore courantes. La sortie JSON fournit
`last_candidate_id`. Pour poursuivre au lot suivant, copier sa valeur et la passer à
`--after-candidate-id` en gardant le même ordre de parcours. `--oldest-first` permet
d'examiner les UUID plus anciens ; ne pas changer l'ordre lors d'une reprise. Les
évaluations sont dédupliquées par fingerprint, de sorte qu'une reprise après interruption
ne duplique pas les observations.

Ne pas passer directement à un traitement de l'ensemble des candidats. Examiner
plusieurs aperçus et leurs dossiers de revue, puis augmenter progressivement le volume.
