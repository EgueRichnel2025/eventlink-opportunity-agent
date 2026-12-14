# Journal d'implémentation

Journal des tranches effectivement construites et vérifiées. Les décisions de conception restent centralisées dans [`../CONCEPTION_AGENT.md`](../CONCEPTION_AGENT.md) ; ce journal ne remplace pas leur registre.

## 14 décembre 2026 — socle Python et premiers agrégats du domaine

### Environnement reproductible

- `uv` mis à jour vers `0.13.15`, version minimale vérifiée par `scripts/development/install_dev.sh`.
- Python `3.14.11` installé dans l'environnement géré par uv ; le Python système n'a pas été remplacé.
- `backend/pyproject.toml`, `backend/.python-version` et `backend/uv.lock` sont créés et synchronisés avec les dépendances déclarées et leurs groupes (`dev`, `test`, `security`, `performance`).
- Les scripts `install_dev.sh` et `check_all.sh` rendent l'installation et les validations répétables. Pytest désactive l'auto-découverte des plugins globaux et charge explicitement les plugins du projet, car l'environnement système possède un plugin ROS incompatible.

### Domaine implémenté

- **Identifiants partagés :** générateur d'UUIDv7 fondé sur `uuid.uuid7()` de Python 3.14 ; identifiants distincts des secrets et des clés d'idempotence.
- **Valeurs partagées :** `DateRange` avec bornes inclusives/exclusives explicites, `LanguageCode` avec normalisation syntaxique BCP 47, `Location` avec validation des coordonnées et des codes pays au format alpha-2 ; les composants n'infèrent ni fuseau horaire, ni géocodage, ni appartenance à un registre externe.
- **Gouvernance des sources :** séparation des états opérationnels et des statuts d'autorisation ; autorisation explicite par méthode, opération, type de contenu et finalité ; vérification de l'échéance de réexamen avant utilisation.
- **Source Items :** identité contextualisée par source, provenance de collecte, validation de l'URL HTTP(S), référence de contenu et version ; une empreinte SHA-256 identique ne produit pas une nouvelle version ; une nouvelle version exige une continuité d'identité et une provenance concordante.
- **Opportunités canoniques :** statuts métier distincts des livraisons, matrice explicite de transitions, version monotone et association à au moins un Source Item ; passage à `ACTIVE` protégé par une référence de confirmation EventLink.
- **Frontière architecturale :** un test AST vérifie que le domaine n'importe pas les frameworks, connecteurs, adaptateurs ni modules d'infrastructure.

### Vérifications locales exécutées

- `uv lock --check` : réussi.
- Ruff lint et format : réussis.
- Pyright strict : 0 erreur, 0 avertissement.
- Pytest : **87 tests réussis**.
- Couverture du package `opportunity_agent` : **95,75 %** des lignes (mesure au 14 décembre 2026).
- Le script de contrôle complet a été exécuté depuis la racine du dépôt et s'est terminé avec succès.

### Non implémenté à cette date

L'API FastAPI, les cas d'utilisation et ports applicatifs complets, les repositories PostgreSQL, les modèles ORM, Alembic, l'outbox/inbox, Dramatiq/RabbitMQ, APScheduler, les connecteurs externes, l'analyse IA/RAG, la synchronisation EventLink réelle, Docker Compose et les workflows GitHub Actions restent à construire et à tester. Aucun test réussi du domaine ne vaut validation de ces intégrations externes.
