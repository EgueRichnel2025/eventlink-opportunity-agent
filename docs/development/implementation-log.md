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

## 14 décembre 2026 — assertions versionnées et rapprochement des opportunités

### Assertions et preuves

- **Preuve localisable :** chaque observation possède un identifiant interne, un identifiant de SourceItem, sa version exacte, un type de localisateur (citation textuelle, sélecteur DOM, pointeur JSON, page de document, fragment d'URL ou champ structuré), la valeur observée et son horodatage de capture.
- **Assertion extraite :** chaque valeur est liée au même SourceItem et à la même version que ses preuves. Les statuts de l'extraction sont EXPLICIT et INFERRED ; une inférence doit nommer sa règle.
- **Évaluation de champ :** EXPLICIT, INFERRED, MISSING et CONFLICTING sont séparés des assertions individuelles. Un champ manquant exige une raison ; un champ contradictoire exige au moins deux valeurs distinctes.
- Les valeurs supportées comprennent des scalaires typés (texte, entier, booléen, décimal, date/datetime) et des tuples de chaînes. Les métadonnées d'analyse (analyzer_version, prompt_version, schema_version) et la confiance déclarée sont conservées pour audit ; elles ne remplacent pas les preuves.

### Décisions de rapprochement

- SAME_OPPORTUNITY exige un identifiant d'événement fiable partagé, une URL canonique partagée, ou l'association d'une même référence d'organisateur et d'une même fenêtre d'occurrence, sans contradiction identitaire décisive.
- DISTINCT_OPPORTUNITY exige une contradiction explicite : identifiants d'événement fiables différents, identifiants d'occurrence différents ou déclaration explicite de distinction.
- UNCERTAIN_MATCH maintient l'ambiguïté sans fusion automatique. CANNOT_LINK exige une raison bloquante explicite : preuve fiable insuffisante, identité non résolue ou gouvernance de source bloquée.
- Chaque décision conserve la paire d'opportunités, son résultat, les références aux assertions justificatives, un motif, l'acteur, l'autorité de décision, l'horodatage et éventuellement un score de similarité. La politique de domaine n'utilise jamais le score pour autoriser SAME_OPPORTUNITY ou DISTINCT_OPPORTUNITY.

### Vérifications locales exécutées

- Ruff lint et format : réussis.
- Pyright strict : 0 erreur, 0 avertissement.
- Pytest : **118 tests réussis**.
- Couverture du package opportunity_agent : **95,66 %**.
- Le script scripts/quality/check_all.sh s'est terminé avec succès après ces ajouts.

### Limites conservées

Ces objets sont des modèles métier en mémoire ; aucune persistance de ces assertions ou décisions, aucun moteur de rapprochement de bout en bout, aucune revue humaine dans l'interface, aucune autorisation de publication et aucune synchronisation EventLink réelle n'ont encore été implémentés ou validés. Le score de similarité est stockable comme signal de classement, mais n'est pas une preuve d'identité.

## 14 décembre 2026 — contraintes durables CANNOT_LINK

- Une contrainte ne peut être créée qu'à partir d'une décision `DISTINCT_OPPORTUNITY` qui repose sur une preuve identitaire contradictoire. Un résultat `CANNOT_LINK` causé par un manque de preuve, une identité non résolue ou un blocage de gouvernance reste temporaire et ne devient jamais une interdiction permanente.
- Chaque contrainte conserve un identifiant stable, un identifiant de révision, une paire canonique non ordonnée, un numéro de version, le statut `ACTIVE`/`RELEASED`, la décision source, la justification, la date d'enregistrement et la révision précédente.
- `applies_to` est symétrique : l'ordre des deux identifiants n'altère pas le blocage. Une contrainte active empêche la création d'une décision `SAME_OPPORTUNITY` pour cette paire. Les autres paires ne sont pas touchées.
- Une levée exige une nouvelle décision `SAME_OPPORTUNITY` appuyée par une preuve identitaire décisive sur la paire exacte. La levée crée une nouvelle révision `RELEASED`, conserve l'ancienne révision active comme historique immuable et exige une date postérieure ou égale à la réévaluation.
- La création d'une décision exige désormais le passage explicite de la collection de contraintes actives, y compris lorsqu'elle est vide. L'application devra charger cette collection depuis la persistance avant d'appeler le domaine ; l'omission accidentelle du contrôle n'est ainsi pas silencieuse.

### Vérifications complémentaires

- Tests matching ciblés : **26 réussis**.
- Suite complète : **130 tests réussis**, couverture **95,49 %**, Ruff et Pyright strict sans erreur.
- Ces contraintes sont encore des objets immuables en mémoire : leur stockage transactionnel, leur unicité en base, le chargement systématique des paires actives et leur audit persistant seront réalisés avec les ports et repositories PostgreSQL.

## 14 décembre 2026 — première tranche de la couche application

### Contrats et ports

- Commandes : RecordOpportunityMatchDecisionCommand transporte les deux identifiants, le résultat demandé, les bases d'assertions, le motif, l'acteur, l'autorité, l'horodatage et le score facultatif. ReleaseCannotLinkConstraintCommand cible un identifiant de contrainte et porte les preuves, la justification, le relecteur et les deux horodatages.
- Résultats : les contrats renvoient la décision enregistrée et, selon le cas, la contrainte active créée/réutilisée ou la révision libérée.
- Repositories : interfaces asynchrones append-only pour les décisions et versionnées pour les contraintes. Le port de contrainte expose la recherche des paires actives, la lecture de la révision courante, l'ajout initial et l'ajout compare-and-swap d'une révision.
- MatchingUnitOfWork : frontière transactionnelle qui exige l'écriture atomique de la décision et de la contrainte/révision liée. Le contrat impose le rollback si la transaction échoue ou n'est pas commitée.

### Cas d'utilisation codés

- RecordOpportunityMatchDecision charge obligatoirement les contraintes actives de la paire dans la transaction, refuse un état de repository incohérent avec plusieurs contraintes actives, construit la décision métier et enregistre une contrainte durable uniquement lorsque DISTINCT_OPPORTUNITY est prouvé. Une contrainte existante est réutilisée plutôt que dupliquée.
- ReleaseCannotLinkConstraint charge la dernière révision, exige une contrainte active et unique pour la paire, exige un relecteur humain, produit une réévaluation SAME_OPPORTUNITY avec preuve identitaire décisive, puis enregistre simultanément la décision et la nouvelle révision RELEASED. Le repository doit vérifier que la révision précédente attendue est toujours courante.
- Les cas d'usage dépendent seulement des contrats, ports et modèles du domaine. Aucune route HTTP, dépendance ORM, requête SQL, connecteur ou service de messagerie n'est importé.

### Garde-fous et validation

- Un test d'architecture vérifie que la couche application ne dépend pas des frameworks Web, ORM, des adaptateurs, ni des composants d'infrastructure.
- Les tests applicatifs s'appuient sur des dépôts en mémoire et un faux Unit of Work vérifiant les commits, rollbacks, l'historique des révisions et la concurrence optimiste.
- Suite complète : 152 tests réussis.
- Couverture du package opportunity_agent : 96,07 %.
- Ruff lint/format et Pyright strict : réussis, 0 erreur de type.

### Limites

Les interfaces de repository et d'unité de travail sont des Protocols : aucune implémentation PostgreSQL, SQLAlchemy, Alembic, transaction réelle, API FastAPI, injection de dépendances ni outbox n'est livrée par cette tranche. Les cas d'usage de découverte, ingestion, extraction/validation, catalogue, recommandations et synchronisation EventLink restent à construire. Les tests des ports ne constituent pas une validation d'intégration avec une base ou un service externe.

## 14 décembre 2026 — candidats de rapprochement versionnés

- MatchCandidate enregistre une paire SourceItem/version et opportunité/version, les méthodes ayant permis de la retrouver, la version de l'algorithme de récupération, l'horodatage et un score optionnel borné.
- Les méthodes déclarées distinguent identifiant externe exact, URL canonique, filtre structuré, recherche plein texte et similarité trigramme.
- La clé d'identité du candidat inclut les versions des deux entités ; un changement de version produit donc un nouveau candidat logique, sans réutiliser silencieusement le résultat précédent.
- Le candidat n'expose ni outcome ni identifiant de décision. Son score sert au classement des comparaisons à examiner, jamais à certifier une identité ou autoriser une fusion.
- Tests dédiés : 8 tests collectés pour ce modèle. La suite globale validée reste à 152 tests et 96,07 % de couverture, avec Ruff et Pyright strict sans erreur.

## 14 décembre 2026 — première persistance PostgreSQL du matching

### Modèle relationnel

- match_candidates conserve chaque observation de recherche avec un identifiant d'observation, les versions exactes de SourceItem et d'opportunité, les méthodes de récupération, la version de l'algorithme, l'horodatage et un score facultatif en NUMERIC(20, 18). Le candidat n'est pas une décision d'identité.
- opportunity_match_decisions conserve l'historique append-only des décisions et leurs bases d'assertions en JSONB, le motif, l'acteur, l'autorité, l'instant et le score facultatif en NUMERIC(20, 18). Les candidats et décisions utilisent ainsi la même précision de stockage ; les scores candidats et les scores de décisions qui dépasseraient 18 décimales sont refusés au niveau du domaine plutôt que tronqués en base.
- cannot_link_constraints est le pointeur courant d'un agrégat stable par paire canonique ; cannot_link_constraint_revisions conserve l'historique immuable. Le pointeur courant utilise une clé étrangère composite différée vers (constraint_id, version, status), afin que le pointeur courant ne puisse pas diverger du statut de sa révision.
- Une contrainte unique partielle ne permet qu'une seule contrainte active par paire. Une clé étrangère composite sur (constraint_id, previous_revision_id) interdit de relier une révision à un prédécesseur appartenant à un autre agrégat. Les paires sont stockées dans un ordre canonique et les statuts autorisés sont bornés par des CHECK constraints.

### Adaptateurs et transactions

- SqlAlchemyOpportunityMatchDecisionRepository sérialise les bases d'assertions en JSONB et append les décisions sans les committer.
- SqlAlchemyMatchCandidateRepository append les observations et les relit par identifiant et version de SourceItem.
- SqlAlchemyCannotLinkConstraintRepository lit l'agrégat avec sa révision courante, crée l'agrégat et sa première révision dans la même transaction, puis utilise pg_advisory_xact_lock sur la paire canonique pour sérialiser les lectures/créations et SELECT ... FOR UPDATE avec contrôle de version/révision attendue pour ajouter les révisions suivantes. Seule la violation de l'index unique des paires actives est traduite en ActiveConstraintConflict.
- Les conflits de contrainte active, de concurrence et de reconstruction de données possèdent des erreurs de persistance distinctes.
- SqlAlchemyMatchingUnitOfWork crée une unique AsyncSession, appelle begin() explicitement, partage les trois repositories, puis commit ou rollback et ferme la session. autoflush=False impose des flush() explicites dans les repositories.
- Le moteur SQLAlchemy n'accepte que PostgreSQL avec Psycopg 3 ; le pool est borné et paramétrable par processus, le contrôle pool_pre_ping est activé et les paramètres de requêtes sont masqués dans les logs.
- SQLAlchemy utilise l'extra asyncio afin d'installer et verrouiller greenlet, requis par le module asynchrone.

### Alembic et vérifications

- backend/alembic.ini, migrations/env.py et la révision 0001_matching_persistence créent les quatre tables, leurs index, contraintes et relations. Les migrations exigent explicitement EVENTLINK_DATABASE_URL ; elles utilisent une connexion Psycopg synchrone dédiée, séparée des sessions applicatives asynchrones.
- Génération DDL PostgreSQL offline : réussie. Les quatre CREATE TABLE, l'index unique partiel et la FK différée du pointeur courant (versions et statuts cohérents) ont été vérifiés dans le SQL généré.
- Deux tests d'intégration opt-in appliquent Alembic, couvrent le cycle de vie persistant et vérifient la sérialisation des décisions concurrentes. Ils exigent EVENTLINK_TEST_DATABASE_URL pointant vers une base de test dédiée suffixée _test et ont été ignorés dans cet environnement.
- Tests ciblés de persistance : 28 réussis.
- Suite complète : 180 tests réussis et 2 tests PostgreSQL optionnels ignorés faute d'EVENTLINK_TEST_DATABASE_URL ; couverture 94,44 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Build wheel et source distribution : réussis dans un répertoire temporaire.

### Limites et validation encore requise

Le serveur local répond au contrôle de disponibilité, mais l'environnement ne fournit pas de rôle/identifiants PostgreSQL de test autorisés ; la connexion sous le compte utilisateur local échoue faute de rôle correspondant. Le daemon Docker demeure inaccessible. En conséquence, aucune migration n'a été appliquée à une base réelle et aucun test d'intégration ou de concurrence n'a été exécuté contre PostgreSQL. Les doubles de session, le DDL compilé et la génération offline ne sont pas présentés comme une validation PostgreSQL réelle. La prochaine étape est d'obtenir un accès autorisé à une base de test, d'appliquer la migration, puis de tester les transactions, index partiels, verrous et courses entre deux sessions.
