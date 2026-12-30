# Opérations contrôlées du 27 décembre 2026

## Identité Git

Le dépôt local impose `Richnel EGUE <richnelegue@gmail.com>` comme identité d'auteur
et de committer. La configuration locale utilise `user.useConfigOnly=true` et le
hook `.githooks/pre-commit` bloque une identité effective différente. Voir
[git-identity.md](git-identity.md).

## PostgreSQL

La base `eventlink` a été migrée de `0010_application_fields` à
`0020_match_resolution_acquisition_rotation`. L'archive pré-migration restaurable est
conservée hors dépôt dans `Backups/EventLink`. Son empreinte SHA-256 et les vérifications
avant/après sont consignées dans [implementation-log.md](implementation-log.md).

La migration de schéma n'a pas créé de dossiers de revue. Le traitement initial des
candidats historiques doit être conçu comme une opération de backfill distincte,
avec aperçu de portée, lots limités, métriques et contrôle des décisions proposées.
