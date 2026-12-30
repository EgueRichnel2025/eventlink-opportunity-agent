# Politique initiale de conservation du Job History

**Date :** 30 décembre 2026  
**Périmètre :** `job_runs` et `job_execution_events`  
**Statut :** politique technique initiale pour l'implémentation ; aucune purge automatique n'est activée.

## 1. Finalité et périmètre des données

Le Job History est un journal opérationnel et une preuve de cycle de vie des tâches. Il ne constitue ni le catalogue d'opportunités ni l'historique personnel d'un utilisateur. Les événements doivent rester minimisés : identifiants opaques, transitions, composants, codes d'erreur normalisés, durées et compteurs scalaires autorisés. Les prompts, contenus de pages, URLs, requêtes, profils, emails, secrets et messages d'exception ne sont pas des données archivables du Job History.

Cette règle est distincte des politiques déjà configurées pour les autres signaux : heartbeats (nettoyage à 30 jours), traces Jaeger (7 jours) et métriques Prometheus (15 jours / 2 Go). Ces durées ne sont pas transposées au journal d'événements.

## 2. Durées techniques initiales

La base de travail retenue pour l'étape 5 est :

- **90 jours en ligne** dans PostgreSQL après la fin d'une tâche terminale ;
- **365 jours au total** à partir de `finished_at`, avec archivage externe après les 90 jours en ligne et conservation de l'archive jusqu'à la fin de cette période ;
- à l'échéance des 365 jours, purge de l'archive et de ses copies opérationnelles, après vérification de la politique de sauvegarde et des éventuelles obligations de conservation plus longues.

Le point de départ est `job_runs.finished_at`, pas `created_at`. Les états terminaux admissibles sont `succeeded`, `partially_succeeded`, `failed`, `cancelled` et `expired`. Les tâches `queued`, `running`, `waiting` ou `unknown` ne sont jamais éligibles. Toute nouvelle tentative qui rouvre un job réinitialise `finished_at` et donc son horloge de rétention.

Ces durées sont des valeurs techniques initiales, pas une affirmation de conformité juridique. Avant la mise en production, elles doivent être comparées aux obligations applicables, aux engagements contractuels, aux besoins d'audit et au volume mesuré. Une exigence plus longue doit être appliquée par catégorie ; elle ne doit pas être contournée par une suppression automatique.

## 3. Conditions d'archivage

Une archive doit contenir, pour chaque job retenu, la projection complète `job_runs` et l'ensemble ordonné de ses `job_execution_events`. Elle conserve les identifiants originaux, les séquences, la version de schéma et les horodatages. Elle ne doit pas transformer ou tronquer les événements.

Chaque lot d'archive doit fournir :

- un format versionné et documenté ;
- un manifeste avec l'identifiant du lot, la date UTC, la période couverte, le nombre de jobs et d'événements, et les versions de schéma ;
- une empreinte SHA-256 calculée après écriture ;
- une écriture atomique (fichier temporaire puis renommage), sans écrasement d'un lot existant ;
- un stockage externe au dépôt Git, chiffré au repos, à accès restreint et couvert par une sauvegarde indépendante.

Un lot n'est complet que si tous les événements des jobs concernés sont présents et si leurs séquences sont continues de 1 à `last_event_sequence`. Les jobs ayant des enfants non terminés ne doivent pas être archivés seuls. Une archive doit être idempotente : réexécuter le même lot doit vérifier l'archive existante, pas produire silencieusement une variante.

## 4. Restauration et purge

Avant toute purge de la base principale, le lot doit être restauré dans une base PostgreSQL isolée, puis contrôlé : comptes de lignes, identifiants, séquences, références, sommes de contrôle et capacité à relire les timelines complètes. La restauration est additive et refuse toute collision où un identifiant existant porterait des données différentes.

Le trigger append-only de `job_execution_events` reste actif pour les rôles applicatifs. La purge devra passer par une opération administrative dédiée et contrôlée, après archivage et restauration vérifiés ; elle ne pourra pas désactiver globalement le trigger ni autoriser des `DELETE` ordinaires. La preuve minimale de purge conserve l'identifiant de lot, son empreinte, les comptes, l'opérateur, l'horodatage et le résultat, sans recopier les détails des événements.

La purge automatique est **désactivée** tant que l'outil d'archive/restauration, l'opération administrative et un exercice de restauration reproductible ne sont pas livrés. En l'absence de destination d'archive disponible ou en cas de vérification échouée, le système doit conserver les lignes en base et signaler l'incident ; il ne doit jamais purger par défaut.

## 5. Export et vérification disponibles

L'export copy-only est livré dans `backend/src/opportunity_agent/maintenance/job_history_archive.py`, avec les points d'entrée `backend/scripts/archive_job_history.py` et `backend/scripts/verify_job_history_archive.py`. Il utilise une transaction PostgreSQL `REPEATABLE READ READ ONLY`, sélectionne des jobs terminaux par lots bornés, conserve leurs timelines complètes, refuse les séquences manquantes, écrit un bundle gzip JSONL versionné avec manifeste et SHA-256, et expose un curseur de reprise. Les réexécutions vérifient l'intégrité et réutilisent un bundle identique. Le vérificateur offline valide les checksums, les comptes, les identifiants, les statuts et les séquences.

Exemple d'export vers un volume externe chiffré (la variable `EVENTLINK_DATABASE_URL` doit être fournie par l'environnement du backend) :

```bash
cd backend
uv run python scripts/archive_job_history.py \
  --before 2026-10-01T00:00:00Z \
  --output-dir /path/to/encrypted/off-repository/backups \
  --limit 500
```

Après chaque lot, utiliser `next_cursor.finished_at` et `next_cursor.job_id` pour reprendre avec `--after-finished-at` et `--after-job-id`. Le vérificateur s'exécute avec `uv run python scripts/verify_job_history_archive.py <répertoire-du-lot>`.

La restauration additive est livrée dans `backend/src/opportunity_agent/maintenance/job_history_restore.py`, avec le point d'entrée `backend/scripts/restore_job_history_archive.py`. Sans `--apply`, la commande vérifie uniquement l'archive. Avec `--apply`, elle exige `EVENTLINK_RESTORE_DATABASE_URL` et un nom de base réservé finissant par `_restore` ou `_restore_test`, puis insère les jobs dans l'ordre parent → enfant et les événements après les projections. Les lignes déjà présentes sont acceptées uniquement si leur contenu est identique ; tout conflit d'identifiant/séquence ou parent manquant fait échouer la transaction. Le test de restauration sur `eventlink_job_history_restore_test` contrôle l'import de trois événements et la réexécution sans insertion supplémentaire.

**Limite actuelle :** aucun mécanisme de purge n'est livré ou activé. Les lignes originales restent en PostgreSQL ; la restauration additive n'autorise pas à elle seule la suppression. La purge nécessite encore un exercice de sauvegarde/restauration indépendant et une opération administrative distincte, auditée et contrôlée.

## 6. Conditions de mise en production

Avant activation, il faut :

1. confirmer les durées avec le responsable fonctionnel et les exigences applicables ;
2. mesurer le volume et la croissance réels du Job History ;
3. livrer l'archivage versionné, le manifeste et la vérification SHA-256 ;
4. livrer et tester la restauration dans une base isolée ;
5. livrer une purge administrative traçable, protégée par privilèges distincts ;
6. démontrer qu'un échec d'archive, de sauvegarde ou de restauration bloque la purge ;
7. ajouter des métriques et alertes sur l'âge des archives, les échecs et le volume restant.

**Décision opérationnelle actuelle :** conserver toutes les lignes dans PostgreSQL. Les durées ci-dessus guident le futur mécanisme, mais ne déclenchent aucune suppression tant que les conditions de cette politique ne sont pas satisfaites.

## Controlled purge implementation

A manual purge path is implemented by migration `0031_job_history_controlled_purge` and
`backend/scripts/purge_job_history_archive.py`.

- Preview is the default; it verifies the archive manifest and SHA-256 without changing a
  database.
- Execution requires both `--apply` and `--confirm-purge`, a non-empty `--operator`, and
  separate `EVENTLINK_PURGE_DATABASE_URL` and `EVENTLINK_RESTORE_DATABASE_URL` values.
- The restore target must be a separately named PostgreSQL database ending in `_restore` or
  `_restore_test`; it may not be the source database.
- Before requesting a purge, the command compares every archived JobRun and every event for
  those jobs exactly against both the source and the restored database. It also checks the
  90-day age, terminal status, complete event sequence, and parent/child closure.
- PostgreSQL rechecks those invariants under row locks in one transaction, writes an immutable
  purge ledger entry, deletes events before job summaries, and rolls everything back if row
  counts differ. Direct deletes from either Job History table are rejected by database triggers.
- The ledger stores the archive SHA-256, restore database name and verification time, operator,
  database principal, purged row counts, and timestamp. Ledger rows cannot be updated or deleted.
- The implementation is exercised only against dedicated integration-test databases. No
  production Job History rows have been purged. Production use remains a separately approved
  operational action; retention durations remain subject to legal/business owner review.

Preview command:

    uv run python scripts/purge_job_history_archive.py /path/to/job-history-archives/<bundle>

Explicit execution (only after independent restore verification and operational approval):

    export EVENTLINK_PURGE_DATABASE_URL='postgresql+psycopg://.../source_database'
    export EVENTLINK_RESTORE_DATABASE_URL='postgresql+psycopg://.../source_restore'
    uv run python scripts/purge_job_history_archive.py /path/to/job-history-archives/<bundle> --operator approved-operator --apply --confirm-purge

Database credentials must be supplied through a protected secret mechanism, not committed.
