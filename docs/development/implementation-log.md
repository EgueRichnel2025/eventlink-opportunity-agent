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

## 14 décembre 2026 — persistance des SourceItems et du catalogue canonique

### Modèle relationnel et invariants

- source_items stocke une identité de publication stable, contextualisée par source_id, et un pointeur vers sa version courante. Les index uniques partiels protègent séparément l'identifiant externe source-scopé et l'URL utilisée en repli lorsqu'un identifiant externe manque.
- source_item_versions conserve des instantanés immuables : connecteur, URL d'origine, références de requête/job, instant de collecte, empreinte SHA-256, titre/extrait/texte normalisés, auteur, référence de contenu, type MIME, langue, complétude et dates source. Les dates calendrier et instants sont stockés séparément afin de ne pas inventer d'heure ou de fuseau.
- canonical_opportunities conserve l'identifiant canonique stable et un pointeur courant (opportunity_id, current_version, current_status) vers canonical_opportunity_versions. La clé étrangère composite est différée, ce qui autorise l'insertion atomique de l'agrégat et de sa première version dans une transaction.
- canonical_opportunity_versions conserve les champs descriptifs, statut, référence de preuve de statut et date de mise à jour. Les modifications produisent des versions successives ; les lectures historiques reconstruisent l'état correspondant.
- canonical_opportunity_source_links versionne le rattachement à chaque publication : identifiant SourceItem, version exacte utilisée, version d'opportunité où le lien est présent et horodatage. Les liens précédents restent présents ; une révision normale ne supprime pas silencieusement la provenance et un instantané historique ne pointe pas vers la version courante par accident.
- Les candidats de matching référencent par clés étrangères composites les versions exactes du SourceItem et de l'opportunité. Les décisions et les contraintes CANNOT_LINK ne peuvent référencer que des opportunités canoniques existantes.
- Les contraintes d'intégrité couvrent les versions positives, les statuts autorisés, les empreintes SHA-256, la complétude JSONB, les précisions date/datetime et les paires source-scopées.

### Repositories et transaction catalogue

- SqlAlchemySourceItemRepository verrouille les clés d'identité source-scopées dans un ordre lexical stable avec pg_advisory_xact_lock. La résolution respecte les règles du domaine : identifiant externe prioritaire quand il est disponible, URL comme repli si l'identifiant manque, ambiguïté explicite en cas de plusieurs correspondances. Une création refuse une identité déjà présente.
- L'ajout de version verrouille l'agrégat et compare la version attendue. La version précédente immuable est relue ; une empreinte manquante ou inchangée interdit de créer une nouvelle version. Le pointeur n'avance que lorsque la nouvelle version est prête à être insérée dans la même transaction.
- SqlAlchemyCanonicalOpportunityRepository restitue les snapshots courants et historiques avec les liens SourceItem attachés à la version considérée. À la création ou révision, il verrouille les publications requises, vérifie qu'elles existent et capture leurs versions courantes. Une version d'opportunité ne peut pas effacer l'historique des associations sources.
- SqlAlchemyCatalogUnitOfWork partage une seule AsyncSession entre les deux repositories ; le commit valide toutes les mutations ensemble, tandis qu'une exception ou un commit omis entraîne un rollback. Aucun appel réseau, fournisseur IA ou appel EventLink n'est effectué dans cette courte transaction.

### Migration et tests

- La révision Alembic 0002_catalogue_entities, rattachée à 0001_matching_persistence, ajoute les cinq tables catalogue, les index source-scopés, les pointeurs de versions différés et les six clés étrangères reliant les candidats/décisions/contraintes aux versions ou identités canoniques.
- Une seule tête Alembic est conservée. La génération SQL offline de upgrade head et downgrade head:base s'exécute avec succès et couvre les neuf tables.
- Suite complète : 211 tests réussis, 3 tests d'intégration PostgreSQL ignorés faute de EVENTLINK_TEST_DATABASE_URL pointant vers une base dédiée suffixée _test.
- Couverture du package opportunity_agent : 93,86 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Build wheel et source distribution : réussis ; smoke test des exports publics et des neuf tables SQLAlchemy : réussi.
- Trois tests PostgreSQL opt-in sont disponibles : cycle matching/contraintes/candidats, verrouillage concurrent d'une paire et versionnement SourceItem/opportunité avec lecture historique.

### Limites et validation encore requise

La migration n'a pas été appliquée à un PostgreSQL réel et les trois tests d'intégration n'ont pas été exécutés contre une instance réelle, faute d'identifiants de test autorisés. Les tests unitaires, le DDL compilé et les migrations offline ne prouvent pas le comportement réel de PostgreSQL pour les clés étrangères différées, les index partiels, les verrous consultatifs, les verrous de lignes et les courses. La prochaine validation requiert une base dédiée autorisée, par exemple eventlink_test, exposée via EVENTLINK_TEST_DATABASE_URL. Les connecteurs d'ingestion, les workflows d'extraction/validation, l'API, les autres agrégats et la synchronisation EventLink restent à implémenter.


## 14 décembre 2026 — validation PostgreSQL réelle et correction du flush catalogue

### Environnement réel

- Création explicite du rôle PostgreSQL `richnel` et de la base dédiée `eventlink_test` par l'administrateur local ; aucune permission Docker ou système n'a été modifiée.
- Connexion confirmée à PostgreSQL 18.7 en tant que `richnel`, avec `EVENTLINK_DATABASE_URL` et `EVENTLINK_TEST_DATABASE_URL` limitées à `postgresql+psycopg:///eventlink_test`.
- Application réelle des migrations `0001_matching_persistence` puis `0002_catalogue_entities` ; `alembic current` retourne `0002_catalogue_entities (head)`.

### Défaut découvert et correction

- Le test de persistance du catalogue a révélé que `canonical_opportunity_source_links` pouvait être inséré avant la ligne correspondante de `canonical_opportunity_versions`, alors que la clé étrangère vers la version exacte est immédiate.
- `SqlAlchemyCanonicalOpportunityRepository.add_initial` et `add_revision` flushent désormais explicitement la ligne de version avant d'ajouter les liens sources. L'ordre des écritures est explicite, y compris avec `autoflush=False`.
- Deux assertions unitaires ont été ajustées pour vérifier le troisième flush explicite ; les tests d'intégration vérifient séparément le comportement SQL réel.

### Résultats observés

- Tests d'intégration PostgreSQL : 3 réussis, 0 ignoré (cycle matching/contraintes/candidats, course concurrente sur verrou consultatif, versionnement SourceItem/opportunité et lecture historique).
- La première suite complète a révélé deux attentes de mocks obsolètes sur le nombre de flush ; après correction, la suite complète passe avec 214 tests réussis et aucun test ignoré.
- Couverture du package opportunity_agent : 93,90 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Génération Alembic offline upgrade/downgrade : réussie. Le build wheel/sdist est relancé après ce correctif.

### Périmètre et limites

Cette validation couvre les migrations, les contraintes relationnelles, les transactions, les lectures historiques et le verrouillage concurrent testé. Elle ne valide pas encore l'API, les connecteurs, les workers, les workflows complets d'ingestion/découverte/extraction, les intégrations IA/RAG, Docker Compose ou la synchronisation vers EventLink.


## 14 décembre 2026 — observations immuables des acquisitions de publications

### Modèle et comportement

- `SourceItemObservation` représente une acquisition particulière et conserve son identifiant, le `SourceItem` concerné, sa version de contenu exacte et la provenance de récupération (connecteur, URL d'origine, requête/job et instant de collecte).
- Une récupération identique du même contenu ajoute une observation liée à la version existante ; elle ne crée pas artificiellement une nouvelle version de contenu. Un changement réel du contenu produit une version `SourceItem` supplémentaire, puis une observation référence cette nouvelle version.
- Le port `SourceItemObservationRepository` est exposé dans `CatalogUnitOfWork`. Son adaptateur SQLAlchemy partage la même `AsyncSession` que les repositories de publications et d'opportunités, ce qui permet d'enregistrer acquisition, version de contenu et mutation du catalogue dans une transaction commune.
- La table `source_item_observations` impose une clé étrangère composite vers `(source_item_id, source_item_version)`, une version positive et un index de consultation par publication/horodatage.

### Migration et tests

- La migration `0003_source_item_observations`, enfant de `0002_catalogue_entities`, ajoute la table d'observations et son index ; le downgrade supprime d'abord l'index puis la table. La chaîne Alembic compte maintenant trois migrations et dix tables au total (six catalogue, quatre matching).
- Tests unitaires ajoutés pour la création, les versions invalides, le mapping repository et l'exposition du repository au sein du `CatalogUnitOfWork`.
- Le test PostgreSQL catalogue vérifie trois acquisitions de la même publication : deux observations liées à la version 1 lorsque le contenu reste inchangé, puis une observation liée à la version 2 après modification du contenu.
- Suite qualité complète : 220 tests réussis, dont les trois tests PostgreSQL réels (aucun ignoré), couverture 94,04 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Génération Alembic offline `upgrade head` et `downgrade head:base` : réussie.
- Build wheel et source distribution : réussis avec `uv build --no-sources`.
- Contrôle de la base réelle : PostgreSQL 18.7, migration courante `0003_source_item_observations`, dix tables applicatives présentes.

### Limites

Cette tranche persiste les faits d'acquisition mais ne déclenche pas encore les connecteurs ni les workflows d'ingestion. Les politiques de fréquence, la déduplication en amont et la planification des collectes restent à implémenter dans les cas d'usage et workers.


## 14 décembre 2026 — premier cas d'usage applicatif d'ingestion normalisée

### Contrat et comportement

- `PersistNormalizedSourceItemCommand` reçoit un `SourceItem` candidat de version 1, déjà normalisé par un composant amont. Le cas d'usage ne réalise aucune récupération réseau, extraction, inférence IA ou validation de gouvernance.
- `PersistNormalizedSourceItem` résout l'identité contextualisée par source dans le `CatalogUnitOfWork`. Une nouvelle identité crée un SourceItem et sa première version ; une identité connue avec la même empreinte réutilise la version existante ; une empreinte différente ajoute une nouvelle version par compare-and-swap.
- Chaque acquisition acceptée ajoute une `SourceItemObservation` liée à la version exacte, y compris lorsque le contenu n'a pas changé. La mutation de publication et l'observation sont commitées ensemble.
- Une empreinte absente pour une publication déjà connue est refusée : sans empreinte fiable, le cas d'usage ne prétend ni que le contenu est inchangé ni qu'il justifie une nouvelle version. Un candidat qui n'est pas en version 1 est également rejeté.
- Le résultat distingue explicitement `CREATED`, `UNCHANGED` et `REVISED`, et retourne la publication persistée ainsi que l'observation d'acquisition. La fabrique de `SourceItemObservation` reçoit le `SourceItem` lui-même et refuse une provenance issue d'une autre source.

### Tests et validation

- Sept tests unitaires couvrent création, répétition inchangée, nouvelle version, rollback si l'observation échoue, candidat de version invalide, empreinte absente sur une publication connue et provenance d'observation issue d'une autre source.
- Un quatrième test d'intégration PostgreSQL exécute réellement le cas d'usage : trois acquisitions de même identité aboutissent à un seul SourceItem, deux versions de contenu et trois observations référencées `[1, 1, 2]`.
- Suite qualité complète : 228 tests réussis, dont quatre tests d'intégration PostgreSQL réels (aucun ignoré), couverture 94,21 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Migrations Alembic offline en montée/descente et build wheel/source distribution : réussis.

### Frontières restantes

Le cas d'usage suppose que l'URL, l'identité, le contenu, les métadonnées et l'empreinte ont déjà été contrôlés/normalisés. Le contrôle d'autorisation de la source, le contrat commun des résultats de connecteurs, les limites de taille/type/URL, le nettoyage/extraction, le calcul fiable d'empreinte, les erreurs d'ingestion et les statuts techniques restent à implémenter. La prochaine tranche est le précontrôle de gouvernance et le contrat d'entrée du pipeline, sans intégrer prématurément de connecteur externe.


## 14 décembre 2026 — précontrôle de gouvernance et garde de stockage

### Décision de conception

- `EvaluateSourceUsageCommand` décrit une opération exacte : `source_id`, snapshot d'autorisation, statut opérationnel, méthode d'accès, opération, type MIME, finalité. Le cas d'usage évalue à l'heure UTC d'exécution ; l'appelant ne peut pas fournir un instant passé pour contourner l'échéance d'une revue.
- `EvaluateSourceUsage` expose la politique déterministe sous forme de cas d'usage application et retourne un résultat explicite autorisé/refusé, sans I/O externe.
- `SourceUsagePolicy` refuse une autorisation absente, rattachée à une autre source, non approuvée, arrivée à échéance, un périmètre manquant, un type MIME absent ou mal formé, ou un tuple exact non approuvé. Les méthodes/opérations ne sont pas croisées artificiellement : méthode, opération, type et finalité doivent exister dans une même entrée `ApprovedUse`.
- Les opérations réseau `DISCOVER`, `FETCH_DETAILS` et `TRANSFER_MEDIA` exigent un statut opérationnel `ENABLED`. Les opérations locales comme `STORE_CONTENT`, `ANALYZE_CONTENT` et `INDEX_CONTENT` dépendent de leur permission, mais ne sont pas bloquées par la seule indisponibilité temporaire du connecteur.
- `PersistNormalizedSourceItemCommand` requiert le snapshot de `SourceAuthorization`, la méthode d'accès, la finalité et le SourceItem normalisé. `PersistNormalizedSourceItem` exécute la politique pour `STORE_CONTENT` et le type MIME exact avant d'ouvrir `CatalogUnitOfWork`. Un refus ne commence aucune transaction et ne crée ni SourceItem ni observation.
- `SourceUsageDenied` expose un code stable associé au motif de refus pour permettre aux orchestrateurs futurs d'exclure la source ou de remonter la cause sans interprétation de chaîne libre.

### Tests et validation

- Tests domaine ajoutés pour autorisation absente, source mismatch, type MIME absent, absence de statut opérationnel pour la découverte, et indépendance du stockage local vis-à-vis de la disponibilité réseau.
- Tests applicatifs ajoutés pour autorisation de découverte acceptée/refusée, source mismatch, statut réseau indisponible, permission STORE_CONTENT indépendante du statut réseau, échéance de revue et refus de persistance avant transaction lorsque la permission de stockage est absente, trop large, rattachée à une autre source ou sans type MIME.
- Suite qualité complète : 244 tests réussis, dont quatre tests d'intégration PostgreSQL réels (aucun ignoré), couverture 94,28 %.
- Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement ; migrations Alembic offline en montée/descente et build wheel/source distribution : réussis.

### Limites et prochaine étape

Le registre des sources, de leurs statuts opérationnels et des autorisations n'est pas encore persisté. Les cas d'usage reçoivent un snapshot `SourceAuthorization` fourni par un appelant interne de confiance ; aucune API publique ne peut construire ce snapshot à ce stade, mais le repository de référence et l'historique de révocation restent à créer. La prochaine tranche doit introduire le port `SourceAuthorizationRepository`, les mappings/migrations de registre et la lecture du dernier état approuvé avant tout précontrôle. Ensuite seulement, le contrat commun des connecteurs pourra être branché sur le même gate avant chaque appel externe.


## 14 décembre 2026 — registre PostgreSQL des autorisations de source

### Modèle et port applicatif

- `SourceAuthorizationRevision` enveloppe un snapshot de `SourceAuthorization` avec sa version, l'instant d'enregistrement, l'acteur et la justification. Les révisions sont immuables ; la version doit être positive, l'horodatage doit être timezone-aware et les deux champs d'audit ne peuvent pas être vides.
- Le port `SourceAuthorizationRepository` expose lecture courante, lecture historique, enregistrement initial et ajout d'une révision sur version attendue. `CatalogUnitOfWork` expose ce repository sur la même `AsyncSession` que les publications, observations et opportunités.
- `RecordSourceAuthorizationRevision` écrit la première décision ou ajoute une révision après contrôle optimiste de la version précédente. Il s'agit d'une entrée applicative interne : l'authentification et le droit de l'acteur à prendre une décision restent la responsabilité d'un service administratif appelant, pas encore implémenté.
- `EvaluateSourceUsage` lit l'autorisation courante depuis le repository persistant ; la commande ne peut plus injecter un snapshot d'autorisation arbitraire. Le temps d'évaluation UTC est obtenu dans le cas d'usage.
- `PersistNormalizedSourceItem` charge et verrouille (`SELECT ... FOR UPDATE`) l'autorisation courante dans le même `CatalogUnitOfWork` que l'écriture de la publication. La décision `STORE_CONTENT` et les écritures SourceItem/observation sont ainsi sérialisées par rapport à une suspension ou une révocation concurrente.

### Modèle relationnel et migration

- `source_authorizations` conserve l'identité stable de la source, le pointeur de version et le statut courants, ainsi que l'instant de création.
- `source_authorization_versions` conserve l'historique immuable du statut de gouvernance, nom source, périmètre exact JSONB (méthode/opération/type MIME/finalité), référence/version de politique, revue effectuée/échéance, instant d'enregistrement, acteur et justification.
- Les contraintes SQL protègent les statuts, les versions positives, la forme JSONB, les preuves obligatoires pour une approbation et les champs d'audit non vides. Une clé étrangère composite différée relie le pointeur courant à la version et au statut correspondants. `JSONB(none_as_null=True)` préserve la distinction SQL NULL/JSON null pour les sources non encore approuvées.
- La migration `0004_source_auth_registry` (25 caractères, pour respecter le `VARCHAR(32)` d'Alembic) est enfant de `0003_source_item_observations`. Elle crée les deux tables, index, contraintes et clés étrangères, et possède un downgrade réversible. Une seule tête Alembic est conservée.

### Défauts révélés par PostgreSQL réel et corrections

- Une première tentative d'application a révélé la limite `VARCHAR(32)` sur `alembic_version.version_num` ; la migration s'est annulée transactionnellement et la base est restée à `0003`. Le revision ID a été raccourci avant une nouvelle tentative.
- Le premier test réel du registre a révélé que `None` était converti par SQLAlchemy en JSON `null`, alors que la contrainte autorisait uniquement un vrai SQL NULL pour un périmètre absent. Le mapping a été corrigé avec `JSONB(none_as_null=True)`.
- La migration `0004_source_auth_registry` est désormais réellement appliquée à PostgreSQL 18.7 dans `eventlink_test`. La base contient douze tables applicatives et `alembic_version` confirme la tête `0004_source_auth_registry`.

### Tests et validation

- Tests unitaires du domaine : révision immuable, acteur/justification normalisés, version invalide, horodatage naïf et champs d'audit vides.
- Tests repository : sérialisation/désérialisation JSONB, données persistées mal formées, mapping historique, corruption de pointeur, DDL PostgreSQL, insertion initiale, duplicate, révision optimiste, stale version, aggregate absent, verrouillage et lecture historique.
- Tests applicatifs : enregistrement initial, ajout de révision, refus d'une révision périmée, évaluation depuis le registre courant, refus d'autorisation absente ou d'une source différente, indisponibilité réseau, permission de stockage indépendante de la disponibilité et expiration de revue.
- Le test PostgreSQL d'historique exécute les transitions `REVIEW_REQUIRED → APPROVED → SUSPENDED`, vérifie les trois snapshots historiques, observe un accès autorisé après approbation puis un refus après suspension et rejette une révision construite sur une version obsolète. Le test d'ingestion PostgreSQL enregistre l'autorisation dans le registre avant d'exécuter `PersistNormalizedSourceItem`, sans snapshot dans la commande.
- Suite qualité complète : 277 tests réussis, cinq tests PostgreSQL réels (aucun ignoré), couverture 94,38 %. Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Migrations Alembic offline upgrade/downgrade, migration réelle PostgreSQL et build wheel/source distribution : réussis.

### Limites restantes

Le registre d'autorisation est maintenant persistant, mais la couche administrative authentifiée qui autorise un acteur à créer une source, approuver, suspendre ou révoquer reste à développer. Le statut opérationnel `ENABLED/UNAVAILABLE` n'est pas encore un registre persistant : il reste fourni à l'évaluation par l'appelant interne. Il n'y a pas encore de connecteur, d'API publique, de worker ni d'intégration externe EventLink ; le pipeline d'extraction/validation et la consolidation canonique restent à construire.


## 15 décembre 2026 — façade administrative propriétaire pour la gouvernance des sources

### Frontière d'identité et permissions

- `AuthenticatedActor` porte uniquement l'issuer, le subject, l'instant d'authentification et la méthode annoncée par l'adaptateur. Il ne contient aucun jeton, cookie ou secret. Sa référence d'audit est une sérialisation JSON non ambiguë du couple issuer/subject ; l'acteur d'une révision doit correspondre exactement à cette référence.
- `ProjectOwnerSourceGovernanceAuthorizer` compare issuer et subject à la configuration du propriétaire. Une configuration incomplète/vide ou un timestamp d'authentification futur entraîne un refus. La politique actuelle réserve toutes les décisions sensibles au propriétaire du projet.
- Les permissions distinctes sont `REGISTER_SOURCE`, `APPROVE_SOURCE`, `REQUEST_SOURCE_REVIEW`, `SUSPEND_SOURCE` et `REJECT_SOURCE`. Le contrôle est exécuté avant toute lecture du registre pour empêcher un utilisateur non autorisé de sonder l'existence d'une source. Le cas bas niveau `RecordSourceAuthorizationRevision` répète le contrôle avant l'écriture.
- `SourceGovernanceSettings` charge `SOURCE_GOVERNANCE_OWNER_ISSUER` et `SOURCE_GOVERNANCE_OWNER_SUBJECT`. L'absence de l'une des valeurs maintient le refus par défaut. Les identifiants devront correspondre aux claims vérifiés du fournisseur d'identité choisi au raccordement de l'API.

### Service d'administration et transitions

- `ManageSourceGovernance` propose cinq opérations dédiées : `register_source`, `approve_source`, `request_review`, `suspend_source`, `reject_source`. Le service construit lui-même les versions, horodatages et références d'audit ; l'appelant fournit une identité authentifiée, le périmètre et la justification.
- L'inscription crée obligatoirement une source `REVIEW_REQUIRED` sans périmètre. L'approbation exige une méthode/opération/type/finalité explicitement enregistrée, une référence/version de politique et une date de revue calculée par le service.
- Une demande de revue repasse en `REVIEW_REQUIRED` et bloque les nouveaux usages ; une suspension conserve l'ancien périmètre à titre historique mais ne l'autorise plus ; un rejet est terminal dans ce workflow. Les demandes répétées ou transitions interdites sont refusées. Une source rejetée ne peut pas être réapprouvée dans le flux courant.
- Les mises à jour lisent la version courante, construisent la suivante et s'appuient sur le contrôle optimiste du repository. Une modification concurrente rend la révision périmée et empêche son commit.

### Tests et validation

- Tests du propriétaire : correspondance exacte issuer/subject, refus de toute identité différente, configuration absente/partielle/vide, timestamp futur, permissions distinctes et référence d'audit sans secret.
- Tests du service : parcours complet REVIEW_REQUIRED → APPROVED → SUSPENDED → REVIEW_REQUIRED → REJECTED, refus d'accès avant toute lecture, source absente, transitions répétées et interdiction de réapprouver une source rejetée.
- Le cinquième test PostgreSQL utilise désormais `ManageSourceGovernance` directement pour enregistrer, approuver et suspendre une source ; `EvaluateSourceUsage` autorise la découverte après approbation puis refuse après suspension, et les trois révisions restent relisibles dans l'historique.
- Suite qualité complète : 304 tests réussis, cinq tests PostgreSQL réels (aucun ignoré), couverture 94,78 %. Ruff lint/format : réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Migrations Alembic offline upgrade/downgrade et build wheel/source distribution : réussis. La base `eventlink_test` reste à `0004_source_auth_registry` et comporte douze tables applicatives.

### Limites et branchement restant

La sécurité de cette tranche repose sur un contrat `AuthenticatedActor` fourni par un adaptateur de confiance ; aucune validation cryptographique de jeton n'est déclarée implémentée. Le futur adaptateur HTTP devra vérifier signature, issuer, audience, expiration et not-before avant de construire cet objet. Les routes FastAPI d'administration, la configuration du fournisseur d'identité au bootstrap et les tests HTTP d'autorisation restent à faire. Les variables de propriétaire sont prêtes, mais ne sont pas configurées ici car aucun issuer/subject réel n'a été fourni. Les statuts opérationnels persistants et les connecteurs restent également à implémenter.


## 15 décembre 2026 — frontière HTTP Bearer et port de vérification

### Contrat de vérification

- Le port asynchrone `AccessTokenVerifier` reçoit le credential Bearer brut uniquement à la frontière de sécurité et doit retourner un `AuthenticatedActor` dérivé de claims vérifiés. Aucun secret n'est ajouté au contrat de l'acteur ni aux données d'audit.
- La documentation du port exige une validation adaptée au fournisseur : pour JWT signé, allow-list stricte des algorithmes, signature/clés, issuer, audience, expiration, not-before, type d'usage et claims requis ; pour jeton opaque, introspection authentifiée et validation de l'état actif, issuer, audience et expiration. Les erreurs de découverte/rotation des clés et les pannes du vérificateur doivent échouer en mode fermé.
- Deux erreurs d'application stables séparent un jeton invalide (`InvalidAccessToken`) d'une indisponibilité de vérification (`AccessTokenVerificationUnavailable`) sans exposer les détails internes du fournisseur.

### Dépendance HTTP

- `get_authenticated_actor` extrait un Bearer avec `HTTPBearer(auto_error=False)`, résout le port injecté dans `app.state.access_token_verifier`, puis attend `verify`. Seul l'acteur vérifié est renvoyé au code de route.
- Un credential absent ou un autre schéma renvoie `401` avec `WWW-Authenticate: Bearer`. Un jeton invalide renvoie `401` générique. Un vérificateur absent ou indisponible renvoie `503` ; aucune identité de secours n'est acceptée.
- La dépendance n'ajoute pas de journalisation du jeton, et le test confirme que le token ne figure pas dans la réponse HTTP.

### Tests et limites

- Six tests HTTP couvrent l'absence de credential, le schéma Basic, le Bearer transmis au vérificateur, l'absence de divulgation du token, le rejet générique et les deux voies d'indisponibilité. Ils utilisent un double déterministe : ils valident la frontière HTTP, pas la cryptographie d'un fournisseur réel.
- Les modules d'application passent Pyright strict (0 erreur, 0 avertissement) ; les nouveaux modules API ont aussi été vérifiés directement par Pyright. Ruff lint/format et les tests ciblés passent.
- Aucun issuer, audience, client ID, secret ou fournisseur d'identité n'a été inventé. Aucun adaptateur cryptographique JWT/OIDC/introspection n'est encore implémenté, et le bootstrap ne configure pas `app.state.access_token_verifier`. Les cinq routes administratives restent à créer et devront utiliser cette dépendance avant les contrôles de propriétaire.
- Suite qualité complète après cette tranche : 310 tests réussis, couverture 94,84 %, dont les tests d’intégration PostgreSQL exécutés avec `eventlink_test`. Ruff lint/format et Pyright strict passent ; les générations SQL Alembic upgrade/downgrade et le build wheel/sdist passent également.


## 15 décembre 2026 — vérificateur JWT/JWKS concret et API de gouvernance HTTP

### Adaptateur cryptographique

- Ajout de `PyJWT[crypto]` et d'un `JwksJwtAccessTokenVerifier` asynchrone qui implémente le port `AccessTokenVerifier`. La bibliothèque vérifie la signature avec une clé publique issue du JWKS de confiance ; les algorithmes sont limités à `RS256` par défaut et `ES256` si explicitement activé. Aucun algorithme `none` ni algorithme symétrique n'est accepté.
- Les claims `iss`, `aud`, `exp` et `sub` sont obligatoires. `nbf` et `iat` sont vérifiés lorsqu'ils sont présents ; une tolérance d'horloge bornée est configurable. Le type d'usage `typ=Bearer` est exigé par défaut pour éviter d'accepter un ID token à la place d'un access token.
- Les scopes sont facultatifs tant que le fournisseur réel n'a pas fixé son contrat, mais peuvent être exigés avec `ACCESS_TOKEN_REQUIRED_SCOPES`. Les claims standard `scope` (chaîne séparée par espaces) et `scp` (liste) sont pris en charge ; si un scope requis manque, le token est rejeté.
- Le `kid` doit être présent. Les clés sont mises en cache avec TTL borné ; un `kid` inconnu déclenche un rafraîchissement anti-rotation soumis à un délai anti-amplification. Un verrou asynchrone sérialise les rafraîchissements. Les clés périmées ne sont pas utilisées en cas d'indisponibilité JWKS.
- Les redirections sont désactivées ; les URLs distantes doivent utiliser HTTPS (HTTP uniquement sur loopback en développement). Les en-têtes `jku`, `jwk`, `x5u`, `crit` et `b64` sont refusés, les documents JWKS sont plafonnés à 1 Mio et 100 clés, les `kid` dupliqués/ambigus sont exclus, et les réponses invalides/indisponibles échouent en mode fermé. La taille du token et les timeouts HTTP sont bornés. Aucun token ni claim complet n'est journalisé.
- `AccessTokenSettings` expose les coordonnées `ACCESS_TOKEN_ISSUER`, `ACCESS_TOKEN_AUDIENCE`, `ACCESS_TOKEN_JWKS_URL`, l'allow-list, le TTL/cache, le timeout, la tolérance d'horloge, le claim de type d'usage et les scopes. `install_access_token_verifier` n'installe rien si les trois coordonnées principales sont incomplètes ; la dépendance HTTP retourne alors `503`. Le pool HTTP interne est fermé au shutdown.

### API administrative

- Cinq routes FastAPI versionnées sont ajoutées sous `/api/v1/admin/sources` : inscription, approbation, demande de revue, suspension et rejet. Toutes exigent `get_authenticated_actor`, puis délèguent à `ManageSourceGovernance`, qui continue à appliquer la politique propriétaire issuer/subject avant toute lecture du registre.
- Les schémas Pydantic refusent les champs inattendus, bornent les chaînes et les tailles de listes et obligent l'approbation à énumérer chaque tuple méthode/opération/type MIME/finalité ainsi que les références de politique. Les réponses exposent la révision persistée et son audit, sans retourner de credential.
- Les erreurs attendues sont traduites en statuts stables : `401` pour credential invalide/absent, `403` pour identité non propriétaire ou acteur d'audit incohérent, `404` pour source absente, `409` pour transition interdite, `422` pour périmètre invalide et `503` si vérificateur/service non configuré ou JWKS indisponible.
- `install_source_governance_api` installe le service PostgreSQL et le routeur ; `install_access_token_verifier` installe séparément le vérificateur. Les deux doivent être appelés au bootstrap de l'application avec leurs paramètres de déploiement.

### Tests et validation

- Tests cryptographiques avec clés générées localement et transport HTTP simulé : signature RSA et ECDSA, issuer/audience, claims obligatoires, expiration, `nbf`, mauvais type de token, scopes `scope`/`scp`, mauvaise signature, allow-list, rotation de clé, unknown-kid throttling, redirection, JWKS dupliqué/malformé/surdimensionné, panne du fournisseur, cache expiré et token trop volumineux.
- Tests de configuration : absence des coordonnées, URLs HTTPS/loopback, algorithmes non permis, bornes de cache/timeout/leeway et normalisation des scopes. Tests de bootstrap : absence de configuration en mode fermé et fermeture du pool au shutdown.
- Tests HTTP : cycle de vie des cinq opérations, contrôle propriétaire/non-propriétaire, token invalide, service/vérificateur absent, source inconnue, périmètre malformé et transition terminale refusée. Les tests HTTP utilisent un vérificateur simulé ; la suite cryptographique valide séparément l'adaptateur concret.
- Suite qualité complète : **357 tests réussis**, dont cinq tests PostgreSQL réels sans skip ; couverture **93,70 %**. Ruff lint/format : réussis ; Pyright strict : **0 erreur, 0 avertissement**. Alembic offline upgrade/downgrade : réussis ; build wheel et sdist : réussis.
- Un avertissement de dépréciation Starlette/httpx initialement émis par l'utilisation de `TestClient` a été supprimé dans le test de bootstrap en exécutant directement le hook shutdown ASGI.

### Configuration réelle encore requise

Aucun fournisseur d'identité réel n'est choisi ou configuré. Aucun issuer, audience, endpoint JWKS, client ID/secret ni subject propriétaire n'a été inventé. Pour activer les routes en déploiement, fournir `ACCESS_TOKEN_ISSUER`, `ACCESS_TOKEN_AUDIENCE`, `ACCESS_TOKEN_JWKS_URL` et `SOURCE_GOVERNANCE_OWNER_ISSUER`/`SOURCE_GOVERNANCE_OWNER_SUBJECT`, puis tester avec les vrais access tokens et les clés de l'IdP. Les scopes requis restent vides par défaut tant que leur contrat n'est pas confirmé. Le statut opérationnel des sources, les connecteurs, l'orchestration et l'intégration réelle EventLink restent à construire.


## 15 décembre 2026 — persistance des statuts opérationnels des sources

### Séparation des états

- Le statut opérationnel est désormais un snapshot distinct (SourceOperationalState) et ne se confond pas avec GovernanceStatus. Une source peut rester autorisée mais devenir UNAVAILABLE, RATE_LIMITED ou AUTH_REQUIRED ; inversement, un statut ENABLED ne crée aucune permission de collecte.
- La table source_operational_states conserve une ligne par source : statut courant, version positive, instant timezone-aware de la dernière observation, reporter interne et justification. Une clé étrangère exige une source déjà inscrite ; des contraintes SQL ferment les valeurs de statut et imposent les champs d'audit.
- Il s'agit du dernier état observé, non d'un journal exhaustif de tous les contrôles de santé. La version est utilisée pour le contrôle optimiste des mises à jour ; l'observation précédente est remplacée.

### Écriture et lecture applicatives

- Le port SourceOperationalStateRepository propose lecture courante, insertion initiale et mise à jour sous SELECT FOR UPDATE avec comparaison de version. Une première observation commence à la version 1 ; chaque observation suivante incrémente la version d'une unité.
- RecordSourceOperationalStatus génère l'instant UTC, persiste statut/reporter/justification et commit la transaction. Il s'agit d'un cas d'usage interne, non exposé par l'API HTTP. Les futurs connecteurs/moniteurs devront authentifier leur reporter avant de l'appeler.
- EvaluateSourceUsageCommand n'accepte plus de statut opérationnel choisi par son appelant. EvaluateSourceUsage lit maintenant le statut depuis le repository dans le même CatalogUnitOfWork que l'autorisation de gouvernance. L'absence d'observation est traitée comme un état non opérationnel ; DISCOVER, FETCH_DETAILS et TRANSFER_MEDIA échouent donc en mode fermé.
- Les opérations locales STORE_CONTENT, ANALYZE_CONTENT et INDEX_CONTENT restent indépendantes de l'état réseau ; leurs permissions exactes restent contrôlées par le périmètre approuvé.
- La migration 0005_source_operational_state ajoute la table et son index. Elle est réversible et prolonge la tête unique 0004_source_auth_registry.

### Vérifications

- Tests du domaine : version positive, instant timezone-aware, statut enum, reporter et justification non vides.
- Tests application : première observation, mise à jour versionnée, timestamp UTC, rollback si l'écriture échoue, précontrôle autorisé à ENABLED, refus SOURCE_NOT_OPERATIONAL lorsque l'état est absent ou UNAVAILABLE, et permission locale de stockage indépendante du réseau.
- Tests repository : mapping, valeur de statut persistée invalide, DDL PostgreSQL, refus d'une source non enregistrée, refus des doublons, mise à jour sous verrou, versions périmées et source/état absent.
- Le test PostgreSQL réel enchaîne désormais inscription, approbation, observation ENABLED (accès accordé), UNAVAILABLE (accès refusé), retour ENABLED, puis suspension de gouvernance (accès refusé pour une raison distincte). Il relit le dernier état opérationnel séparément de l'historique d'autorisation.
- Tests unitaires ciblés : 35 réussis. Test d'intégration PostgreSQL ciblé : 1 réussi. La suite qualité globale et le build complet restent à exécuter.

### Limites restantes

Le registre stocke maintenant un état technique, mais aucun connecteur ni moniteur de santé ne l'alimente automatiquement. Le reporter est une identité de confiance interne ; aucune route HTTP publique ne permet de changer le statut, et l'authentification d'un futur reporter reste à concevoir. L'historique des observations de santé n'est pas conservé au-delà de la dernière observation. Le fournisseur OIDC réel, les connecteurs, le pipeline d'extraction/normalisation, l'orchestration et l'intégration EventLink réelle ne sont pas encore raccordés.


## 15 décembre 2026 — contrat commun des connecteurs et adaptateur RSS/Atom

### Contrat applicatif et frontières

- Le port SourceConnector standardise l'identité source, l'identifiant stable du connecteur, la méthode d'accès, le type MIME annoncé, le contrôle de santé et la découverte bornée. Les objets de requête/résultat sont indépendants de HTTPX et des formats RSS/Atom.
- CheckSourceConnectorHealth précontrôle CHECK_HEALTH dans EvaluateSourceUsage avant tout appel externe. L'opération doit figurer explicitement dans ApprovedScope avec la méthode PUBLIC_FEED, le type MIME exact et la finalité source_health_monitoring. Elle ne requiert pas d'état ENABLED préalable, mais ne contourne ni APPROVED, ni la date de revue, ni le périmètre exact.
- Un contrôle réussi enregistre ENABLED. Les erreurs transport/HTTP/XML sont converties en SourceConnectorFailure générique, sans corps distant ni données sensibles dans son message ; le workflow enregistre le statut technique associé puis propage l'erreur.
- DiscoverSourceItems précontrôle DISCOVER, opération qui exige un état persisté ENABLED. Après récupération, il valide la source du résultat, le MIME et la source/identité/provenance de chaque publication. Chaque publication est ensuite transmise à PersistNormalizedSourceItem, qui revalide le tuple distinct STORE_CONTENT avant l'écriture.
- Cette séparation empêche de confondre permission de vérification de santé, permission de découverte et permission de conservation du contenu. Le connecteur n'effectue aucune décision de gouvernance.

### Adaptateur RSS/Atom

- RssFeedConnector implémente RSS 2.0 et Atom avec HTTPX et l'analyse XML de la bibliothèque standard. Il extrait identifiant, URL canonique, titre, description, auteur, dates, langue, texte visible et empreinte SHA-256, et enregistre la provenance du flux ainsi que query_id/job_id.
- Les requêtes ont un timeout et un pool bornés ; HTTPS est obligatoire par défaut. Les proxies hérités de l'environnement et les redirections HTTP sont désactivés. Les MIME doivent correspondre exactement au type configuré ; les corps santé sont plafonnés à 256 KiB et les flux de découverte à la limite configurée (2 MiB par défaut, entre 1 KiB et 10 MiB).
- Le parsing refuse les déclarations DTD/ENTITY, les documents XML mal formés et les racines qui ne correspondent pas au type RSS/Atom déclaré. L'extraction HTML des descriptions supprime les contenus script/style.
- L'URL du flux est une configuration opérateur, jamais un champ découvert dans le flux. Les URLs sont HTTPS par défaut, sans credentials intégrés, fragments, localhost ni littéraux IP privés/réservés ; HTTP n'est toléré que par opt-in explicite de développement. Cette validation n'est pas une défense DNS-rebinding complète : le déploiement doit aussi restreindre les sorties réseau et empêcher l'accès aux réseaux privés et endpoints de métadonnées.
- Aucun flux réel n'a été contacté et aucune source n'a été approuvée/configurée par défaut. Le connecteur est testé via httpx.MockTransport. Aucun worker, scheduler, catalogue de connecteurs ou bootstrap de production n'est encore activé.

### Tests ciblés

- Tests du domaine : CHECK_HEALTH est une opération distincte ; une source approuvée avec ce tuple exact peut être vérifiée sans statut opérationnel antérieur, alors qu'un tuple absent est refusé.
- Tests RSS/Atom : parsing des flux RSS et Atom, héritage de langue au niveau du flux Atom, provenance, empreinte et texte nettoyé ; healthcheck ; MIME incorrect ; DTD/ENTITY interdit ; Content-Length au-delà de la limite ; mappings 401/403/429/5xx ; redirection non suivie ; URL HTTP refusée par défaut et HTTP de développement en opt-in.
- Tests applicatifs : absence de réseau si le précontrôle échoue ; healthcheck initial sans statut précédent ; persistance du statut de réussite/échec ; découverte seulement après précontrôle ; limite de publications transmise ; revalidation par publication dans le cas d'usage de stockage ; rejet de provenance/source étrangère avant persistence.
- Validation ciblée après corrections : 44 tests réussis. La suite complète a ensuite passé 400 tests, puis 401 après ajout du sixième scénario PostgreSQL end-to-end ; résultat final : 92,78 % de couverture et six tests PostgreSQL réels sans skip. Ruff lint/format passent ; Pyright strict donne 0 erreur et 0 avertissement. Alembic offline upgrade/downgrade, migration PostgreSQL 18.7 jusqu'à 0005 (13 tables applicatives) et build wheel/sdist passent également.

### Prochaines étapes et limites

Aucune configuration de feed, source_id, autorisation, reporter d'audit ou identité OIDC réelle n'est inventée. Pour utiliser ce connecteur, l'opérateur doit enregistrer la source, approuver séparément CHECK_HEALTH, DISCOVER et STORE_CONTENT (même méthode/MIME/finalité), fournir l'URL du flux par configuration sécurisée et établir une politique réseau d'egress. Un prochain travail devra fournir un registre/configuration contrôlé des connecteurs, des moniteurs périodiques et un pipeline d'extraction/validation plus riche que les champs disponibles dans RSS/Atom.


### Validation finale de la tranche connecteurs et de son intégration PostgreSQL — 15 décembre 2026

- Commande de qualité complète finale : 401 tests réussis ; couverture globale 92,78 % (seuil 85 %). Les six tests PostgreSQL s'exécutent sur eventlink_test sans skip.
- Ruff lint et format : réussis sur 197 fichiers.
- Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Alembic offline : chaîne 0001 à 0005 montée et redescendue intégralement. Base PostgreSQL 18.7 eventlink_test : revision 0005_source_operational_state, 13 tables applicatives.
- Packaging : wheel et sdist construits avec uv build --no-sources.
- Les 44 tests ciblés pour le contrat, les workflows, les règles CHECK_HEALTH et l'adaptateur RSS/Atom réussissent.
- Le sixième test PostgreSQL exécute le workflow complet sur une source enregistrée/approuvée : CHECK_HEALTH sans état opérationnel initial, persistance ENABLED, DISCOVER via RSS simulé, contrôle STORE_CONTENT et vérification en base de source_items et source_item_observations.
- Aucun flux externe réel n'a été contacté. L'URL et l'identité de la source, le périmètre approuvé, les clés OIDC et la politique réseau d'egress restent à fournir avant toute utilisation sur une source en production.


## 15 décembre 2026 — registre applicatif et configuration opérateur des connecteurs

### Résolution contrôlée des sources

- Ajout du port applicatif `SourceConnectorRegistry`, qui résout un adaptateur à partir d'un `source_id` stable. Les workflows `CheckSourceConnectorHealth` et `DiscoverSourceItems` dépendent désormais de ce port et non plus d'un connecteur injecté directement ; la commande ne transporte aucun endpoint.
- Ajout de `StaticSourceConnectorRegistry`, registre en mémoire immuable construit depuis une liste explicite d'adaptateurs. Un seul adaptateur peut être lié à une source donnée ; des sources distinctes peuvent réutiliser le même type d'adaptateur. Une source absente déclenche `ApplicationResourceNotFound` avant l'évaluation de gouvernance, le réseau ou toute persistance.
- Le registre expose `source_ids` pour l'observabilité de configuration et `aclose()` pour fermer les ressources détenues par chaque adaptateur. Le propriétaire du cycle de vie de l'application doit appeler cette méthode au shutdown.

### Configuration RSS/Atom opérateur

- `SourceConnectorSettings` charge l'allowlist `SOURCE_CONNECTOR_RSS_FEEDS` sous forme de tableau JSON. Chaque entrée lie un UUID de source déjà enregistré à un endpoint, un type MIME, un timeout et une limite de réponse.
- `RssFeedSourceSettings.feed_url` est un `SecretStr` afin de ne pas afficher l'endpoint dans la représentation de l'objet de configuration. L'option HTTP de développement n'est pas exposée par cette configuration : la configuration de déploiement impose HTTPS.
- Une configuration vide construit un registre vide (fail-closed). Les identifiants de source dupliqués ou les paramètres inconnus d'une entrée sont refusés avant de construire les clients HTTP. L'URL reste une valeur d'opérateur et n'est jamais extraite d'une publication, d'une commande ou d'une réponse distante.
- Exemple de format et obligation d'appeler `registry.aclose()` documentés dans `backend/README.md`. Aucun UUID de source ni flux public réel n'a été inventé ou ajouté dans l'environnement.

### Tests et vérifications

- Tests du registre : résolution exacte, source inconnue, double binding refusé et réutilisation du même type d'adaptateur pour plusieurs sources.
- Tests de configuration : absence de configuration, JSON opérateur, binding exact URL/source et doublons rejetés.
- Tests de workflow : une source non configurée est rejetée avant l'évaluation de gouvernance, sans appel réseau ni écriture de statut.
- Le scénario PostgreSQL RSS/Atom end-to-end passe toujours sur `eventlink_test` avec le registre injecté.
- Suite qualité complète : **414 tests réussis**, couverture **92,93 %** ; six tests PostgreSQL réels sans skip. Ruff lint et format passent (205 fichiers), Pyright strict : **0 erreur, 0 avertissement, 0 information**. Alembic offline upgrade/downgrade réussit.

### Limites et suite

Le registre et les réglages de déploiement sont désormais installés au bootstrap FastAPI : `install_source_connector_registry` place l'allowlist dans `app.state`, ajoute `registry.aclose()` au shutdown et refuse une seconde installation. La dépendance `get_source_connector_registry` expose le port aux futures routes/workers et renvoie `503` si le bootstrap manque. Aucun flux RSS réel n'est configuré ou contacté. L'activation requiert toujours une source enregistrée, les tuples CHECK_HEALTH/DISCOVER/STORE_CONTENT approuvés, une URL HTTPS dans `SOURCE_CONNECTOR_RSS_FEEDS`, une politique d'egress DNS/réseau et une configuration OIDC réelle. La prochaine étape consiste à construire le moniteur de santé et le job de découverte via les workers/scheduler.


### Bootstrap FastAPI du registre

- Ajout de `install_source_connector_registry(app, settings)`. La fonction installe même une configuration vide (comportement fail-closed), stocke l'instance dans `app.state.source_connector_registry` et ajoute sa fermeture asynchrone au hook `on_shutdown`.
- Une réinstallation est refusée explicitement : remplacer un registre actif risquerait de perdre les références aux clients HTTP précédents.
- Ajout de la dépendance `get_source_connector_registry`, qui retourne le port applicatif et répond `503 Service Unavailable` lorsque le bootstrap n'a pas été exécuté.
- Quatre tests valident l'installation vide, l'injection d'une configuration RSS, la fermeture réelle du client HTTP au shutdown, le refus de double installation et l'échec fermé de la dépendance sans bootstrap.
- Suite qualité complète après ce branchement : **414 tests réussis**, couverture **92,93 %**, six tests PostgreSQL réels sans skip ; Ruff lint et format (205 fichiers) réussis ; Pyright strict **0 erreur / 0 avertissement / 0 information** ; migrations Alembic offline réussies.


## 15 décembre 2026 — tâches Dramatiq et planification APScheduler des connecteurs

### Composition des tâches worker

- Ajout de `SourceConnectorTaskService`, qui compose les use cases de santé et de découverte avec `EvaluateSourceUsage`, `RecordSourceOperationalStatus` et `PersistNormalizedSourceItem` sur des unités de travail PostgreSQL courtes.
- Les acteurs `check_source_connector_health` et `discover_source_items` sont déclarés sur la queue `source-connectors`. Ils vérifient les UUID et les paramètres bornés avant d'ouvrir les ressources, reconstruisent le registre depuis `SOURCE_CONNECTOR_RSS_FEEDS`, puis construisent un moteur/session PostgreSQL pour le message. Le pool HTTP du registre et le moteur SQLAlchemy sont fermés dans un bloc `finally`, y compris si le traitement échoue.
- Les acteurs utilisent deux retries Dramatiq au maximum et une limite de temps de 180 secondes. Les sources non configurées, refusées par la gouvernance et échecs du connecteur (dont le statut technique vient d'être enregistré par le workflow) produisent un résultat de tâche classifié, sans répétition immédiate de la même collecte. Les erreurs techniques inattendues sont laissées au mécanisme de retry.
- Le module `messaging.worker` configure `RabbitmqBroker` avec confirmation de livraison avant d'importer les acteurs. Il n'existe aucun broker par défaut ; `RABBITMQ_URL` est obligatoire et masquée par SecretStr.

### Scheduler indépendant

- `build_source_connector_scheduler` construit deux jobs APScheduler par source configurée : healthcheck immédiat et découverte après un délai initial. Les deux tâches deviennent ensuite périodiques avec intervalles configurables.
- Le scheduler ne contacte ni PostgreSQL ni les endpoints des sources : il publie uniquement dans RabbitMQ. Toutes les validations de gouvernance et les opérations réseau restent exécutées par les acteurs.
- Les jobs ont des identifiants stables source-scopés, `max_instances=1`, `coalesce=True` et une fenêtre de rattrapage bornée. Chaque publication de découverte reçoit un nouveau UUIDv7 `job_id`.
- `python -m opportunity_agent.scheduling.runner` est le point d'entrée du processus ordonnanceur. Il exige RabbitMQ et au moins une source configurée, puis ferme immédiatement les clients HTTP temporaires après lecture de l'allowlist. Le déploiement doit lancer une seule instance du scheduler ; le stockage APScheduler est en mémoire et un redémarrage réinitialise les horaires.

### Configuration et exploitation

- `MessagingSettings` charge `RABBITMQ_URL` et n'accepte que les URL absolues `amqp://` ou `amqps://` sans fragment ; sa représentation masque les credentials.
- `WorkerRuntimeSettings` charge `EVENTLINK_DATABASE_URL`, exige PostgreSQL/Psycopg 3 et définit des pools bornés (3 connexions, 2 overflow par défaut) pour les processus workers indépendants.
- `SourceAutomationSettings` charge les intervalles de santé/découverte, le délai avant première découverte, la finalité explicite, la limite 1–100 et la tolérance aux retards. Les intervalles et les finalités invalides sont rejetés avant démarrage.
- Les commandes de lancement distinctes du worker Dramatiq et du scheduler APScheduler, les variables d'environnement, le choix d'une seule instance scheduler et les limites de la planification en mémoire sont détaillés dans `backend/README.md`.

### Tests

- Scheduler : création de deux jobs par source, healthcheck immédiat, découverte retardée, intervalles et options de coalescence/concurrence, ID d'exécution neuf par découverte, refus d'une allowlist vide et refus d'une heure naive.
- Configuration : URL RabbitMQ absente/invalide/masquée, URL DB absente/non PostgreSQL/masquée, pool bounded, valeurs de planification par défaut, bornes et finalité wildcard refusée.
- Acteurs : import après installation du broker, queue commune, retries/durée bornés, UUID invalides, limites/finalité rejetées et classification des refus de gouvernance/erreurs de connecteur sans retry immédiat.
- Service de tâches : les deux chemins composent les workflows application existants ; le stockage par publication reste assuré par `PersistNormalizedSourceItem` et ne contourne donc pas les permissions `STORE_CONTENT`.
- Le worker a été importé avec une URL RabbitMQ de test non contactée ; les acteurs et la queue ont été vérifiés. Les tests du scheduler invoquent les callbacks sur des doubles et n'envoient aucun message réel.

### Limites et prochaines étapes

Aucun RabbitMQ réel n'a été configuré/contacté, aucun worker/scheduler de production n'a été lancé et aucun flux RSS réel n'est configuré. Le scheduler est mono-instance et volatil ; la prochaine tranche devra ajouter supervision/healthcheck de processus, métriques de queue et de tâches, stratégie de déploiement (par exemple Compose) ainsi que tests d'intégration de bout en bout avec un broker de test. Il reste également à configurer une véritable source approuvée, l'egress DNS/réseau et un IdP OIDC pour les opérations administratives.


### Validation finale de l'orchestration — 15 décembre 2026

- Suite qualité complète : **434 tests réussis**, couverture **92,41 %**, six tests PostgreSQL réels sans skip.
- Ruff lint et format : réussis, **218 fichiers** déjà formatés.
- Pyright strict étendu à `configuration`, `messaging` et `scheduling` en plus de `domain`, `application` et `persistence` : **0 erreur, 0 avertissement, 0 information**.
- Alembic offline upgrade/downgrade : réussis ; la base `eventlink_test` conserve la revision 0005 et treize tables applicatives.
- Le module worker a été importé avec une URL RabbitMQ synthétique : le broker et les deux acteurs sont déclarés sur la queue `source-connectors`. Aucune connexion broker ni livraison de message réelle n'a été tentée.
- Aucun worker/scheduler de production, RabbitMQ réel ou endpoint RSS public n'a été configuré/lancé/contacté.


### Ajustement final du périmètre des ressources worker

`SourceConnectorSettings.create_registry(source_id=...)` peut maintenant matérialiser uniquement l'adaptateur de la source traitée. Les acteurs worker utilisent cette sélection pour ne pas créer les clients HTTP de toutes les autres sources à chaque message. Le filtrage reste effectué exclusivement sur les IDs de l'allowlist opérateur ; aucun endpoint ne provient du message. Tests associés : sélection d'une source et retour d'un registre vide pour un ID absent. La validation globale finale après cet ajustement compte **434 tests réussis** et **92,41 % de couverture**.


## 16 décembre 2026 — socle de déploiement Docker Compose

### Artefacts créés

- `backend/Dockerfile` construit une image Python 3.14 slim à partir du lockfile uv, installe uniquement les dépendances runtime, copie le code et les migrations, puis exécute l'application avec un utilisateur non-root. Le cache uv est monté pendant le build et les variables Python évitent les bytecodes et sorties bufferisées.
- `compose.yaml` définit PostgreSQL 18, RabbitMQ 4.2, un job Alembic ponctuel, les workers Dramatiq et un scheduler APScheduler opt-in via le profil `automation`. Les dépendances de disponibilité empêchent la migration avant PostgreSQL healthy et le worker avant migration réussie/RabbitMQ healthy.
- Les données PostgreSQL et RabbitMQ utilisent des volumes nommés. Les ports ne sont pas publiés sur l'hôte par défaut. Les services utilisent un réseau Compose privé, `no-new-privileges`, redémarrage contrôlé et délais d'arrêt explicites.
- `.env.example` documente les variables et URLs internes. Les secrets réels sont ignorés par Git et exclus du contexte Docker. L'allowlist RSS est vide par défaut ; aucune URL, source ou credential réel n'est inventé.
- `docs/deployment-docker-compose.md` décrit le premier démarrage, les migrations, l'activation conditionnelle du scheduler, les opérations de sauvegarde et les limites de sécurité. `backend/README.md` référence ce guide.

### Vérifications

- `docker compose --env-file .env.example config --quiet` : réussi.
- `docker compose --env-file .env.example --profile automation config --quiet` : réussi ; les cinq services attendus sont présents lorsque le profil automation est activé.
- Assertions sur le JSON Compose : aucun port hôte publié ; scheduler isolé derrière le profil automation ; PostgreSQL healthy requis avant migration ; migration terminée avec succès requise avant worker.
- Ruff lint : réussi (218 fichiers) ; Ruff format check : 218 fichiers déjà formatés.
- Pyright strict : 0 erreur, 0 avertissement, 0 information.
- `git diff --check` : réussi.

### Limites vérifiées

- Le build Docker n'a pas pu être exécuté : le compte Linux courant n'a pas l'autorisation d'accéder à `/var/run/docker.sock` (`permission denied`). Aucun changement de groupe/sudo n'a été tenté.
- La suite pytest n'a pas fourni de résultat exploitable dans cet environnement : le chargement automatique des plugins échoue d'abord sur un plugin ROS externe (`osrf_pycommon` absent). Après désactivation de l'autoload et activation explicite de pytest-asyncio, l'exécution est restée bloquée sans sortie ; elle a été interrompue. Les validations précédemment obtenues pour les 434 tests du code applicatif restent historiques et ne constituent pas un test du packaging Docker.
- Aucun conteneur n'a été démarré, aucune migration n'a été exécutée dans Compose et aucun service externe n'a été contacté. Le build image et le smoke test de stack restent à faire depuis un compte autorisé au daemon Docker.
- Le Compose ne publie pas d'API HTTP : le dépôt ne possède pas encore de point d'entrée ASGI applicatif global. L'accès admin actuel ne constitue pas encore un service HTTP autonome déployable.

### Étapes suivantes

Autoriser l'accès Docker de manière contrôlée ou utiliser un runner CI, construire l'image, démarrer PostgreSQL/RabbitMQ, appliquer Alembic, puis vérifier le worker et le scheduler en profil automation avec une configuration de test dédiée. Avant toute source réelle, il faut toujours une source enregistrée/approuvée, un URL HTTPS opérateur et une politique DNS/egress qui interdit les destinations privées et métadonnées.


### Vérifications complémentaires et alignement des images — 16 décembre 2026

- La suite complète a été rejouée avec chargement automatique des plugins pytest désactivé (un plugin ROS système cassait l'autoload global) et activation explicite de pytest-asyncio : **434 tests réussis en 6,26 s**. Avec pytest-cov explicitement activé : **434 tests réussis en 7,45 s, couverture 92,41 %**. Les six tests PostgreSQL ont été exécutés sans skip sur `eventlink_test`.
- Le moteur PostgreSQL local accepte les connexions ; `alembic current` retourne `0005_source_operational_state (head)`. La base contient 13 tables applicatives plus `alembic_version`.
- `uv lock --check` réussit avec uv 0.13.15 / Python 3.14.4. `uv build --no-sources` reconstruit le sdist et la wheel.
- Génération SQL Alembic offline : upgrade `base -> head` et downgrade `0005 -> base` réussissent.
- Compose standard et profil automation restent valides (`docker compose config --quiet`). Les images sont alignées sur les versions vérifiées dans les registres officiels : `postgres:18.7-alpine3.25`, `rabbitmq:4.4.2-management-alpine` et `ghcr.io/astral-sh/uv:0.13.15`. PostgreSQL 18.7 correspond à la version du service local déjà couvert par les tests. (Références de vérification : tags officiels PostgreSQL/RabbitMQ et guide Docker uv.)
- Le Dockerfile sépare désormais la couche de dépendances tierces de la copie du code, puis installe le projet en non-editable. `--no-default-groups` exclut les groupes `dev` et `test` car les deux sont déclarés comme groupes par défaut du projet ; les dry-runs uv confirment que les outils de développement ne sont pas retenus dans l'environnement runtime.
- L'accès au daemon est toujours refusé sur `/var/run/docker.sock`. L'utilisateur `richnel` n'appartient pas au groupe `docker` (groupe présent mais sans membres) ; le contexte utilise `unix:///var/run/docker.sock`. Aucun socket rootless n'est présent sous `$XDG_RUNTIME_DIR`, et aucun binaire Podman, Buildah ou nerdctl n'est installé. Aucun `sudo`, changement de groupe ou changement de permission n'a été exécuté. La construction et l'exécution des conteneurs restent donc non validées sur cette machine.
- La suite pytest a d'abord rencontré un plugin ROS externe via l'autoload global (`osrf_pycommon` manquant). Le mode explicite documenté ci-dessus contourne ce plugin sans modifier l'environnement système.

### Préflight Docker rootless — 16 décembre 2026

- Le binaire rootless Docker et RootlessKit sont installés (`dockerd-rootless.sh`, `dockerd-rootless-setuptool.sh`, `rootlesskit`). Les plages subuid/subgid de `richnel` existent et contiennent chacune 65 536 identifiants.
- `dockerd-rootless-setuptool.sh check` échoue uniquement sur l'exigence système `uidmap` : `newuidmap` et `newgidmap` sont absents. Le programme indique l'installation du paquet système `uidmap` comme prérequis. Aucun socket `/run/user/1000/docker.sock` n'existe actuellement.
- Le groupe `docker` existe mais ne comporte aucun membre ; `richnel` n'appartient pas à ce groupe. La documentation Docker précise que ce groupe accorde des privilèges équivalents à root. Aucun ajout au groupe ni installation système n'a été effectué.
- Une voie de reprise moins privilégiée est donc possible après installation administrateur du paquet `uidmap`, puis recontrôle et installation du daemon rootless. L'exécution du projet reste bloquée jusqu'à cette étape ; aucun conteneur n'a été démarré.


## 16 décembre 2026 — activation Docker rootless et tentative de démarrage

### Daemon Docker rootless

- Après installation manuelle du paquet système `uidmap` par l'utilisateur, `dockerd-rootless-setuptool.sh check` confirme que les prérequis sont satisfaits.
- `dockerd-rootless-setuptool.sh install` a créé et démarré le service systemd utilisateur `docker.service`. Le contexte Docker CLI `rootless` a été créé et sélectionné.
- Contrôle réussi : Docker Engine 29.10.0, API 1.57, `DockerRootDir=/home/richnel/.local/share/docker`, socket `/run/user/1000/docker.sock`, options de sécurité `rootless`, `seccomp` et `cgroupns`. Le compte n'a pas été ajouté au groupe `docker`; aucune permission globale de socket n'a été modifiée.
- Linger systemd n'a pas été activé ; le démarrage automatique du daemon à l'ouverture de session fonctionne, mais sa persistance après déconnexion complète/redémarrage doit être décidée par l'opérateur.

### Configuration locale

- Le fichier `.env` a été créé localement à partir de `.env.example` avec deux secrets hexadécimaux indépendants de 256 bits : un mot de passe PostgreSQL et un mot de passe RabbitMQ. Les URL internes correspondantes sont cohérentes avec ces mots de passe.
- Le fichier possède les permissions `0600`, reste ignoré par Git et n'a pas été affiché dans les sorties terminal. L'allowlist des sources reste vide (`[]`) ; aucun flux réel n'est autorisé.
- `docker compose config --quiet` et le même contrôle avec le profil `automation` réussissent avec ce `.env`.

### Tentatives de build et limites réseau

- Le premier build avec `python:3.14-slim` a démarré et a résolu les métadonnées des images. Le téléchargement du frontend BuildKit de 11,98 MiB a pris environ 114 secondes ; les couches Python slim et uv ont progressé très lentement. Le build a été interrompu avant toute étape d'installation applicative.
- Une variante temporaire Python Alpine a été testée pour réduire les transferts, mais interrompue avant validation de la compatibilité musl de l'ensemble des dépendances. Le Dockerfile du dépôt a été restauré à la variante Debian/glibc portable et validée statiquement ; aucune modification non testée Alpine n'est conservée.
- Le compte utilisateur a aussi tenté un téléchargement direct du binaire uv musl pour accélérer le build, mais le débit de téléchargement de l'archive était très bas ; aucune archive/binaire n'a été installé dans le dépôt et aucune empreinte non vérifiée n'a été utilisée.
- Diagnostic réseau : un HEAD sur `registry-1.docker.io` répond, mais les téléchargements de contenu d'image sont lents. Ce point explique le blocage actuel ; aucun échec de syntaxe Dockerfile ni erreur applicative n'a été observé.
- État après interruption : Docker rootless fonctionne, mais le daemon n'a encore aucune image ni conteneur. Aucun `docker compose up`, aucune migration en conteneur et aucun worker/scheduler n'ont été lancés. Aucun RabbitMQ serveur natif n'est installé sur l'hôte. PostgreSQL natif local reste disponible sur `127.0.0.1:5432`.

### Revalidation non-Docker

- Suite complète relancée le 16 décembre avec autoload pytest désactivé et plugins pytest-asyncio/pytest-cov activés explicitement : **434 tests réussis**, **92,41 % de couverture**, six tests PostgreSQL sans skip.
- `uv lock --check` : réussi avec uv 0.13.15. `uv build --no-sources` : wheel et sdist construits. Alembic offline upgrade `base -> head` et downgrade `0005 -> base` générés avec succès.
- Base locale `eventlink_test` : PostgreSQL 18.7, head `0005_source_operational_state`, treize tables applicatives plus `alembic_version`.

### Suite

Le démarrage Compose pourra reprendre lorsque le téléchargement des couches Docker sera suffisamment stable. Après build, démarrer les services PostgreSQL/RabbitMQ, appliquer la migration dans le conteneur, vérifier le worker, puis démarrer un unique scheduler seulement après l'enregistrement et l'approbation d'une vraie source sous egress contrôlé. Le fichier `.env` doit rester privé ; ne jamais le copier dans les messages ou dans Git.
## 17 December 2026 — first rootless Compose deployment

### Verified infrastructure and application image

- Rootless Docker Engine 29.10.0 was activated for the current user; the account was not added to the privileged docker group.
- The local .env is stored outside the external NTFS project drive in a home-directory configuration folder, with directory mode 0700 and file mode 0600. The repository .env is a symlink and remains ignored by Git. The actual secrets were not printed or committed.
- PostgreSQL 18.7 and RabbitMQ 4.4.2 images were downloaded and started through Compose. Both containers reported healthy; the PostgreSQL and RabbitMQ named volumes and private Compose network were created.
- The backend image eventlink-opportunity-agent:local built successfully from Python 3.14 slim and uv 0.13.15. Runtime dependencies installed and the image runs as the dedicated non-root eventlink account.
- The Compose migration job completed with exit code 0. Alembic applied the full chain from base through 0005_source_operational_state; a direct query of the Compose PostgreSQL database confirmed that revision as the current head.

### Runtime configuration corrections

- The first worker startup exposed an AMQP URI issue: the example ...:5672// was parsed by Pika as an empty virtual-host name, while RabbitMQ provides the default / vhost. The local private .env and .env.example now use the URL-encoded vhost path /%2F. A Pika parse check confirms virtual_host == '/'.
- After recreating the worker, its container remained running with zero restarts. RabbitMQ reported the source-connectors, source-connectors.DQ, and source-connectors.XQ queues, with two consumers on the main and delayed queues and zero pending messages. The subsequent short log window contained no connection errors.
- The scheduler correctly refused to start because SOURCE_CONNECTOR_RSS_FEEDS is still empty. No sample source, UUID, authorization or feed URL was fabricated. The scheduler remains stopped until an operator registers and approves a real source with the required scopes and configures its HTTPS feed endpoint.
- The scheduler restart policy is now bounded to five failures so an invalid empty allowlist cannot produce an endless restart loop. Compose configuration checks pass both with and without the automation profile.

### Current deployment boundary

- PostgreSQL and RabbitMQ are healthy; the Dramatiq worker is running and connected; Alembic is at 0005_source_operational_state.
- The scheduler is intentionally not running until a governed RSS/Atom source is configured. The repository still has no global ASGI entry point, so this Compose deployment does not expose an HTTP API container.
- This is a verified local development deployment, not a production-ready release. OIDC administration, a real approved source, outbound DNS/egress policy, operational monitoring and production secret management remain separate tasks.
## 17 December 2026 — deployable owner-governance API and source screening

### Administration API

- Added a FastAPI application factory that wires the PostgreSQL-backed source-governance service, the JWT/JWKS verifier and owner-only routes.
- Added /health/live and /health/ready. Readiness verifies PostgreSQL connectivity; health routes do not expose governance data.
- Added a Compose api service. Its host binding is loopback-only (127.0.0.1). The local private .env sets EVENTLINK_API_PORT=8100 because an unrelated host Uvicorn process already occupied port 8000; that process was left untouched.
- The API container is healthy; both health endpoints return HTTP 200. A request with a dummy bearer token receives HTTP 503 while OIDC/JWKS is unconfigured, proving that the API fails closed rather than accepting an unverified identity.
- The exact ACCESS_TOKEN_ISSUER, ACCESS_TOKEN_AUDIENCE, ACCESS_TOKEN_JWKS_URL, SOURCE_GOVERNANCE_OWNER_ISSUER and stable SOURCE_GOVERNANCE_OWNER_SUBJECT are intentionally unset. The owner subject must come from the real identity provider; no identity was fabricated.

### Candidate source screening

- Opportunity Desk RSS (https://opportunitydesk.org/feed/) was not approved for automatic storage: its published terms prohibit republishing, reproduction and redistribution of its material, notwithstanding the public RSS endpoint.
- The European Commission Funding & Tenders RSS endpoint responded HTTP 200 with text/xml and 47 items, but its newest publication date was 29 July 2024 and its oldest was 9 June 2024. The feed is stale as of this deployment review and was rejected as the first active source.
- No RSS endpoint, source UUID or approval was added to the live deployment. SOURCE_CONNECTOR_RSS_FEEDS remains empty and the scheduler stays stopped. A future source must have a current feed, compatible reuse terms, a registered source record, exact CHECK_HEALTH/DISCOVER/STORE_CONTENT approval tuples and an operator-configured HTTPS endpoint.

### Validation and runtime

- Full backend suite: 435 tests passed with 92.52% coverage.
- Ruff: all checks passed; 227 files formatted. The existing migration 0005 was formatting-only adjusted to satisfy the full-repository lint check; its schema behavior is unchanged.
- Strict Pyright: 0 errors, 0 warnings, 0 informations; the API application factory was checked explicitly.
- uv lock --check and uv build --no-sources passed.
- Compose standard and automation-profile configuration both validate. PostgreSQL and RabbitMQ are healthy; Alembic remains at 0005_source_operational_state; Dramatiq worker is running with no recent error logs; API is healthy; scheduler remains intentionally stopped.
## 17 December 2026 — ZITADEL OIDC / Swagger PKCE preparation

### Authentication integration

- Replaced the manual HTTP Bearer OpenAPI scheme with OAuth2 Authorization Code. Swagger UI can use Authorization Code with PKCE when the real OIDC provider, public client ID, authorization URL and token URL are configured.
- Added optional ACCESS_TOKEN_AUTHORIZATION_URL, ACCESS_TOKEN_TOKEN_URL, ACCESS_TOKEN_CLIENT_ID and ACCESS_TOKEN_REQUIRED_SCOPES settings and Compose forwarding. Empty placeholders normalize to an unconfigured state and do not crash the API.
- create_app configures Swagger UI with usePkceWithAuthorizationCodeGrant only when the full verifier and public-client settings are present. JWT signature/JWKS verification, issuer, audience, token time/type and owner-subject checks remain in the backend.
- Added a ZITADEL Cloud Free setup guide: create a Project, an API resource-server application and a User Agent application using Authorization Code + PKCE; configure JWT access tokens, the exact Swagger callback http://127.0.0.1:8100/docs/oauth2-redirect, and the API project-audience scope. The instance discovery document supplies the exact issuer, authorization endpoint, token endpoint and JWKS URI.
- No ZITADEL account, owner identity, access token or client configuration was created on behalf of the operator. The real iss and sub must come from the owner’s own verified login. Protected routes remain fail-closed until then.

### Source feed screening

- The European Commission Newsroom funding-opportunities RSS endpoint returned HTTP 200, but contained 15 entries with the newest publication timestamp 20 October 2026. It was rejected as stale at the 17 December 2026 deployment review.
- The CINEA funding feed returned HTTP 200 but its newest dated item was 15 September 2025; it was also rejected.
- The Grants.gov feed URL returned an HTML response instead of valid RSS in the local network check. It was not added.
- No endpoint, UUID or source approval was added to the live allowlist. The scheduler remains stopped and SOURCE_CONNECTOR_RSS_FEEDS=[].

### Validation and deployment

- Full backend suite: 438 tests passed, 92.51% coverage.
- Ruff lint/format: all checks passed; 227 files already formatted.
- Strict Pyright: 0 errors, 0 warnings, 0 informations, including an explicit API entrypoint check.
- uv lock --check and uv build --no-sources passed.
- Standard and automation-profile Compose configs validate.
- API rebuilt and redeployed successfully; container healthy, /health/live and /health/ready return HTTP 200, OpenAPI exposes OAuth2 authorizationCode, and a dummy Bearer token receives HTTP 503 while OIDC is unset. PostgreSQL and RabbitMQ remain healthy; Dramatiq worker remains running; Alembic remains at 0005_source_operational_state.

## 23 décembre 2026 — validation consolidée du connecteur, du catalogue et de l’environnement local

### Source Grants.gov et catalogue

- `Grants.gov Public Opportunities API` est au statut `APPROVED` version 3 et à l’état opérationnel `ENABLED`. Le périmètre comprend `DISCOVER`, `FETCH_DETAILS`, `ANALYZE_CONTENT`, `STORE_CONTENT` et `REDISTRIBUTE_CONTENT` pour `OFFICIAL_API` / `application/json` / `opportunity_discovery`.
- Le connecteur `grants-gov-api-v1` est câblé dans `SOURCE_CONNECTOR_GRANTS_GOV`. Il interroge les endpoints fixes `search2` et `fetchOpportunity`, sans URL fournie par les messages de tâches. La découverte accepte un mot-clé borné ; le lot actuel est limité à 10 résultats.
- PostgreSQL contient 13 publications sources, 684 observations, aucune opportunité canonique et aucune décision de matching. Les 13 publications sont lisibles par `GET /api/v1/opportunities` (HTTP 200) après validation de `REDISTRIBUTE_CONTENT`.
- Les publications actuellement observées sont principalement datées de 2019 à 2025, avec une publication de février 2026. Le connecteur demande actuellement `startRecordNum=0` à chaque exécution : pagination et élargissement de couverture restent prioritaires.
- Les synopsis complets et pièces jointes ne sont ni persistés ni exposés. L’attribution HHS exigée par Grants.gov est incluse dans chaque réponse.

### Classification déterministe

- `OpportunityRelevancePolicy` version `1.0.0` classe le type de programme, le public demandeur, les segments d’audience, la pertinence étudiante, les signaux d’éligibilité internationale des personnes et des organisations et les informations de financement.
- Les signaux sont calculés à la lecture depuis les métadonnées structurées ; aucune décision d’éligibilité ou de financement n’est prise. Les données inconnues restent explicitement inconnues.

### Authentification et déploiement local

- La configuration locale ZITADEL contient l’issuer, l’audience, le JWKS, le client Swagger et les paramètres d’identité propriétaire. L’issuer du propriétaire correspond à celui du vérificateur ; le sujet est renseigné. Aucune valeur de secret ou de sujet n’est consignée dans ce journal. La validation d’une opération administrative avec un jeton frais reste un contrôle distinct.
- Les cinq services Compose observés sont actifs : `api`, `postgres`, `rabbitmq`, `worker` et `scheduler`. Les cinq affichent zéro redémarrage à l’inspection ; API, PostgreSQL et RabbitMQ sont healthy. `/health/live` et `/health/ready` répondent HTTP 200. Alembic est à `0005_source_operational_state` ; la base contient 13 tables applicatives et `alembic_version`.
- RabbitMQ expose `source-connectors`, `.DQ` et `.XQ` ; les files principale et différée avaient deux consommateurs chacune et aucune tâche prête ou non acquittée lors du relevé.
- Les journaux des dernières 24 heures contenaient des déconnexions/réinitialisations RabbitMQ et des occurrences APScheduler manquées. Aucune erreur correspondante n’apparaissait dans la fenêtre récente de dix minutes. Leur cause doit être identifiée avant production.

### Validation qualité

- La base d’intégration `eventlink_test` est dédiée (suffixe `_test`), possédée par `richnel`, à la migration `0005_source_operational_state` et vide sur les tables métier avant le lancement. Les six tests PostgreSQL réels y ont été exécutés sans toucher à la base Compose.
- Suite complète : **460 tests réussis, aucun skip**. Couverture : **90,43 %** (seuil configuré : 85 %).
- Ruff lint : succès ; Ruff format : 234 fichiers déjà formatés. Pyright strict : 0 erreur, 0 avertissement, 0 information. `uv lock --check` et `uv build --no-sources` réussissent. Compose standard et profil `automation` sont valides.

### Suite prioritaire

1. Ajouter la pagination Grants.gov et des critères de fraîcheur/déduplication, puis mesurer la couverture réelle.
2. Qualifier des sources pertinentes pour le Bénin et l’Afrique francophone ; Brave reste `REVIEW_REQUIRED`.
3. Construire l’extraction d’assertions/preuves, le matching et la création contrôlée des opportunités canoniques.
4. Construire les workflows personnalisés, les recommandations, la veille et le RAG, puis les contrats sortants EventLink.
5. Diagnostiquer les interruptions RabbitMQ/occurrences manquées ; valider sauvegardes, restaurations, sécurité, charge, observabilité et CI.

## 23 décembre 2026 — pagination Grants.gov durable

### Contrat fournisseur vérifié

- L’API officielle `search2` a été interrogée directement le 23 décembre 2026 avec `oppStatuses=posted`. La réponse indique `hitCount=804`, et le champ `startRecord` confirme l’offset demandé. Les requêtes commençant aux offsets 0 et 3 ont renvoyé des identifiants distincts.
- Le connecteur envoie maintenant `startRecordNum` pour parcourir le jeu de résultats et valide les champs `hitCount`/`startRecord` avant d’accepter une page.

### Pagination et persistance

- Nouveau contrat `ConnectorPagination` : empreinte de requête, offset attendu, offset effectivement servi, prochain offset, total fournisseur, taille de page et empreinte des identifiants reçus.
- Nouveau modèle PostgreSQL `source_discovery_cursors`, migration Alembic `0006_source_discovery_cursors`, port de repository et implémentation SQLAlchemy. La clé composite est `(source_id, query_fingerprint)` ; les offsets avancent par compare-and-swap, pour éviter qu’une livraison concurrente remplace silencieusement un curseur plus récent.
- Le worker lit le curseur avant la découverte et ne l’avance qu’après la persistance réussie des publications. Une panne avant l’écriture du curseur provoque une reprise de la même page. Les flux RSS/Atom déclarent qu’ils n’ont pas besoin de curseur.
- Le connecteur détecte une page immédiatement répétée, redémarre à zéro si un offset sauvegardé se trouve après la fin d’un jeu de résultats qui a diminué, puis revient à zéro après le dernier résultat afin de démarrer le balayage suivant. La pagination par offset ne fournit pas un snapshot cohérent si les résultats changent pendant un balayage ; l’identité source et les sweeps suivants restent nécessaires.

### Validation réelle du premier cycle paginé

- Configuration actuelle : maximum Grants.gov 10 fiches par exécution ; intervalle APScheduler de découverte 30 minutes. Le scheduler a lancé le premier cycle et le worker a obtenu HTTP 200 de `search2` puis des dix appels `fetchOpportunity`.
- Après persistance : 13 publications uniques en base ; observations passées de 704 à 714 ; un curseur créé avec `next_start_record_num=10`, `total_results=804`, `last_page_start_record_num=0`, `last_page_size=10`. Les dix publications traitées étaient déjà connues ; elles ont ajouté des observations, sans créer de nouvelles identités.
- À 10 fiches par exécution et 804 résultats stables, un balayage complet demande environ 81 cycles, soit environ 40 heures à l’intervalle actuel. Cette estimation n’est ni un engagement de fraîcheur ni une garantie de quota fournisseur.
- Alembic `0006_source_discovery_cursors` a été appliquée à la base Compose. Les services API, worker et scheduler ont été reconstruits/recréés ; PostgreSQL et RabbitMQ n’ont pas été redémarrés. L’API renvoie encore HTTP 200 sur `/health/live` et `/health/ready`. Le journal du worker confirme l’avancement du curseur.

### Contrôles qualité

- Suite complète avec les tests PostgreSQL activés : **467 réussis, aucun ignoré** ; couverture **90,35 %**.
- Ruff lint : succès ; Ruff format : 239 fichiers déjà formatés. Pyright strict : 0 erreur, 0 avertissement, 0 information.
- `uv lock --check`, `uv build --no-sources`, Alembic offline upgrade jusqu’à head et downgrade `0006 -> 0005`, Compose standard et profil `automation` : succès.

### Suite

1. Laisser les balayages parcourir les pages restantes et mesurer la fraîcheur/couverture à travers plusieurs cycles.
2. Qualifier d’autres sources qui couvrent le Bénin et l’Afrique francophone ; Brave Search reste non approuvé.
3. Construire le pipeline d’extraction d’assertions, de preuves, de matching et de création des opportunités canoniques.


## 23 décembre 2026 — Extraction déterministe des métadonnées Grants.gov

- Ajout de `GrantsGovMetadataExtractor`, un extracteur pur pour les publications du connecteur `grants-gov-api-v1`.
- L'extracteur lit uniquement le titre normalisé et la liste blanche de métadonnées JSON déjà stockée dans `SourceItem.snippet`. Il ne télécharge pas, ne reconstitue pas et ne persiste pas la synopsis intégrale Grants.gov.
- Champs traités explicitement : titre, numéro de publication, agence, statut, dates d'ouverture et de clôture, types de candidats, description d'éligibilité, instruments et catégories de financement, plancher/plafond de subvention et cost sharing.
- Chaque assertion référence le `source_item_id` et la version exacte de la publication, avec une preuve localisée (`STRUCTURED_FIELD` ou `JSON_POINTER`). Les valeurs date sont typées ; les montants restent des chaînes fournisseur afin de ne pas inventer de devise ou de précision.
- Aucune inférence n'est produite. Les champs absents, les dates illisibles, les tableaux mal formés et les métadonnées invalides sont représentés par des évaluations `MISSING` expliquées. Le booléen `false` reste une valeur explicite.
- Versions actuelles : analyzer `grants-gov-structured-metadata-v1`, schema `grants-gov-assertions-v1`; aucun prompt ou modèle génératif n'est utilisé.
- Validation ciblée : 7 tests réussis ; Ruff et formatage réussis ; Pyright strict : 0 erreur, 0 avertissement.
- Limite de cette tranche : le mapping est implémenté et testé, mais les assertions ne sont pas encore persistées et le worker ne déclenche pas encore ce composant. La prochaine tranche doit ajouter la permission de gouvernance `ANALYZE_CONTENT`, la persistance versionnée des assertions/preuves et l'orchestration après ingestion, sans élargir automatiquement le scope d'autorisation d'une source.


## 23 décembre 2026 — Schéma de persistance des assertions et preuves

- Migration `0007_assertion_evidence_persistence` : création de `source_field_assessments`, `extracted_assertions`, `source_evidence` et `extracted_assertion_evidence`.
- Les évaluations incluent explicitement les statuts `EXPLICIT`, `INFERRED`, `MISSING` et `CONFLICTING`, avec raison obligatoire pour un champ manquant.
- Les assertions stockent la valeur typée séparément de son payload JSONB afin de préserver les différences entre chaîne, entier, Decimal, booléen, date, datetime et tuple de chaînes.
- Les FK composites interdisent de relier une assertion ou une preuve à une autre version de publication. La jointure preuve/assertion impose le même `source_item_id` et le même `source_item_version`.
- Validations : 49 tests de persistance (catalogue et matching), Ruff, formatage, Pyright strict et SQL Alembic offline upgrade/downgrade réussis.


## 23 décembre 2026 — Extraction gouvernée branchée au worker Grants.gov

- Nouveau use case applicatif `ExtractSourceItemAssertions` : évalue d'abord `ANALYZE_CONTENT` avec la méthode d'accès, le type MIME et le purpose exacts ; le refus de gouvernance intervient avant l'appel de l'extracteur et avant toute écriture.
- Le worker `SourceConnectorTaskService` appelle cette étape après l'ingestion de chaque publication `grants-gov-api-v1`, y compris les versions inchangées afin de permettre un backfill idempotent. Les autres connecteurs, dont RSS, ne sont pas envoyés à cet extracteur spécifique.
- La persistance des assertions s'effectue dans une UOW distincte, après l'ingestion et hors transaction de catalogue. Les valeurs absentes et conflictuelles sont enregistrées comme évaluations de champ.
- Le curseur de découverte n'est avancé qu'après la réussite de toute l'extraction du lot. Une erreur d'analyse laisse le curseur à la page précédente afin que le job puisse reprendre ; l'ingestion et les assertions déjà persistées restent idempotentes.
- Scope réel vérifié en base pour Grants.gov : `OFFICIAL_API + ANALYZE_CONTENT + application/json + opportunity_discovery` est déjà explicitement approuvé. Aucun élargissement de gouvernance n'a été effectué.
- Validation de cette tranche : 4 tests unitaires du use case, 5 tests du service worker, 7 tests de l'extracteur et 49 tests de persistance, soit 65 tests ciblés réussis ; Pyright strict sur le worker : 0 erreur ; Ruff : OK.

## 23 décembre 2026 — Validation end-to-end RabbitMQ / Dramatiq / Grants.gov

- Base applicative migrée en `0007_assertion_evidence` ; API ready HTTP 200 ; PostgreSQL, RabbitMQ, scheduler et worker actifs.
- Un appel direct du chemin métier `_run_task(operation="discover")` a traité 10 publications et fait avancer le curseur de 40 à 50. Compteurs après cette page : 53 publications, 754 observations, 260 évaluations de champs, 256 assertions et 256 preuves.
- Validation du véritable transport asynchrone : publication d'un message avec l'acteur Dramatiq `discover_source_items` dans RabbitMQ, puis consommation par le worker. Logs observés : `search2` HTTP 200, dix appels `fetchOpportunity` HTTP 200, dix lignes `Completed source item assertion extraction.` et `Advanced source discovery cursor.`.
- Le curseur a progressé de 50 à 60 pour un total annoncé de 804 résultats. Compteurs après le message Dramatiq : 63 publications, 764 observations, 390 évaluations de champs, 386 assertions et 386 preuves.
- Ces deux pages prouvent le trajet complet transport → ingestion → contrôle `ANALYZE_CONTENT` → extraction → persistance versionnée → avancement du curseur. Les permissions des autres sources n'ont pas été modifiées.

## 23 décembre 2026 — Audit de la passerelle assertions → opportunités canoniques

- L'agrégat `CanonicalOpportunity` existe déjà (titre, catégorie, organisateur, description, liens de source, statut et version). Le repository sait créer et réviser un agrégat, mais n'expose pas encore de recherche des opportunités courantes par `source_item_id`.
- La politique `OpportunityRelevancePolicy` produit une classification déterministe à partir des seuls champs source explicites : type d'opportunité, audience, segments, pertinence étudiante, éligibilités internationales, composantes étrangères, couverture financière, niveau de confiance et preuves de classification.
- Les snapshots SQL canoniques ne conservent actuellement que le titre, la catégorie, l'organisateur, la description et le statut. Il faut persister la classification structurée dans chaque version canonique avant de la projeter depuis les assertions.
- La table `canonical_opportunity_source_links` conserve les liens par version et leur `source_item_version`. À chaque révision canonique, le repository résout les versions courantes de toutes les publications liées et écrit les nouveaux liens dans le snapshot ; la passerelle devra déclencher une révision même lorsque les champs descriptifs sont inchangés mais que la version source a évolué.
- `MatchCandidate` est déjà versionné des deux côtés et documente explicitement que le score de récupération n'est pas une décision d'identité. La politique n'autorise `SAME_OPPORTUNITY` qu'avec un identifiant d'événement fiable, une URL canonique commune, ou la combinaison organisateur + fenêtre d'occurrence ; les contraintes `cannot-link` restent prioritaires.
- Découpage retenu pour la suite : (1) persister la classification dans les snapshots canoniques, (2) retrouver de manière non ambiguë un agrégat par publication source et actualiser les liens de version, (3) projeter les assertions explicites en candidat canonique, (4) générer des candidats de matching sans fusion automatique sur score seul.

## 23 décembre 2026 — projection explicite des assertions vers le catalogue canonique

### Classification et provenance versionnées

- `CanonicalOpportunity` conserve désormais une `OpportunityClassification` structurée dans chaque snapshot. Une différence réelle de classification incrémente la version canonique ; une révision descriptive sans nouvelle classification conserve la classification précédente.
- Migration Alembic `0008_canonical_classification` : colonne JSONB nullable `canonical_opportunity_versions.classification`. Le mapping valide strictement les clés et types du payload, et continue de lire les anciens snapshots dont les justifications ne contiennent que `field` et `explanation`.
- `ClassificationEvidence` peut référencer le `source_item_id`, la version source, les identifiants d'assertion et les identifiants de preuve. La validation refuse une provenance partielle ou des identifiants répétés. Le mapping JSONB écrit et relit ces identifiants exactement.
- Le repository canonique expose `list_current_for_source_item` (tous les agrégats courants liés à une publication, associations complètes en une requête) et `get_linked_source_item_version` (version exacte capturée dans le snapshot courant).
- L'agrégat expose `refresh_source_item_revision` : une nouvelle version de publication déjà liée peut produire une nouvelle version canonique même si les champs visibles n'ont pas changé.

### Cas d'usage de projection

- Nouveau cas d'usage `ProjectSourceItemOpportunity`. Il lit exclusivement le lot d'assertions correspondant à la version exacte du SourceItem et aux versions exactes analyzer/prompt/schema.
- Seules les évaluations `EXPLICIT` contenant une assertion individuelle `EXPLICIT` alimentent la projection. Les états `MISSING`, `INFERRED` et `CONFLICTING` ne sont pas convertis en faits canoniques. Un titre explicite est obligatoire ; un lot absent ou un titre manquant ne crée rien.
- Les chemins Grants.gov sont traduits vers les champs consommés par `OpportunityRelevancePolicy` : `eligibility.applicant_types`, `eligibility.description`, `funding.instruments`, `funding.categories`, `funding.cost_sharing`, `funding.award_floor` et `funding.award_ceiling`. Le titre vient de `opportunity.title`; l'organisateur explicite vient de `opportunity.organizer`.
- Chaque justification de classification est reliée aux assertions et preuves exactes de la version source. Les entrées utilisées par le classifieur mais non restituées comme justification narrative par la politique reçoivent également une référence de preuve. Les données absentes restent inconnues ; aucune éligibilité finale n'est décidée.
- Le cas d'usage crée un candidat `CANDIDATE`, met à jour l'unique opportunité courante trouvée, renvoie `AMBIGUOUS` sans choisir lorsqu'une publication est liée à plusieurs opportunités, et renvoie `STALE_SOURCE_VERSION` pour une version source périmée. Une répétition de la même projection est `UNCHANGED` et ne crée pas de version inutile.
- Le texte d'éligibilité est utilisé comme entrée de classification, pas comme description générale affichée. Les synopsis complètes ne sont toujours ni récupérées ni persistées par cette passerelle.

### Worker Grants.gov et curseur

- `SourceConnectorTaskService` enchaîne maintenant ingestion → extraction gouvernée → projection canonique pour `grants-gov-api-v1` uniquement. Aucun autre connecteur, notamment RSS, n'est envoyé à ce projecteur spécifique.
- La projection s'exécute après la validation et la persistance du lot d'assertions, et avant l'avancement du curseur. Une exception pendant l'extraction ou la projection empêche donc l'avancement et laisse la page réessayable.
- La migration `0008_canonical_classification` est appliquée à la base Compose locale ; la colonne JSONB a été vérifiée dans PostgreSQL. Lors de cette application, API, worker et scheduler ont été recréés sans redémarrer PostgreSQL ni RabbitMQ. L'API a ensuite répondu `live` et `ready`.
- Le dernier code de projection worker (`d1cdef6`) est testé en unité, mais n'a pas encore été reconstruit/déployé dans l'image Compose ni validé par un nouveau message RabbitMQ/Dramatiq. Ne pas confondre les anciens essais runtime de l'extraction avec une preuve runtime de la projection canonique.

### Validation de cette tranche

- Suite ciblée combinée : **91 tests réussis** couvrant projection, extraction gouvernée, politique de pertinence, agrégat canonique, repository et worker.
- Ruff : succès. Pyright strict sur les composants de production touchés (use case projection, worker service et repository) : **0 erreur, 0 avertissement, 0 information**.
- Commits de cette séquence : `b41c1d3`, `f3fed28`, `35385d6`, `f1eb3bb`, `a3b1f39`, `86f3dd3`, `7001486`, `d1cdef6`. Le dépôt est propre après le commit worker ; aucun push n'a été effectué.

### Suite nécessaire

1. Reconstruire l'image applicative puis exécuter un essai contrôlé RabbitMQ/Dramatiq d'une page Grants.gov pour vérifier les compteurs canoniques, les liens vers preuves, le résultat de projection et l'avancement du curseur.
2. Générer des `MatchCandidate` versionnés à partir des publications/opportunités candidates sans fusion automatique ; appliquer ensuite `MatchDecisionPolicy`, les preuves d'identité et les contraintes `cannot-link`.
3. Ajouter une voie de revue pour les publications ambiguës et les opportunités qui manquent de titre explicite ou de preuves suffisantes.

## 23 décembre 2026 — validation runtime réelle de la projection canonique

- Le premier essai contrôlé a révélé un défaut SQL dans `list_current_for_source_item` : SQLAlchemy auto-corrélait la sous-requête `EXISTS` et supprimait sa clause `FROM`. Le worker a bien persisté les assertions, mais la projection échouait avant toute création canonique ; le curseur n'a pas avancé sur cette exécution.
- Correctif `da6936e` : la sous-requête déclare explicitement `.correlate(CanonicalOpportunityModel)`. Un test compile maintenant la requête avec le dialecte PostgreSQL pour détecter ce type de régression. Suite du repository : 29 tests réussis ; Ruff et Pyright strict : aucune erreur.
- Après reconstruction de l'image et redémarrage du seul worker, un message Dramatiq contrôlé a parcouru la page Grants.gov dont l'offset attendu était 90. Observations worker : `search2` HTTP 200, dix appels `fetchOpportunity` HTTP 200, dix extractions terminées, dix projections canoniques terminées, puis `Advanced source discovery cursor.`
- Résultat PostgreSQL après le message : 10 `canonical_opportunities`, 10 `canonical_opportunity_versions`, 10 snapshots avec classification JSONB, 932 assertions, 932 preuves ; curseur `100/804`. Le contrôle SQL complémentaire vérifie les références de classification vers les assertions/preuves et la cohérence des liens de version source.
- État Compose après l'essai : API, PostgreSQL, RabbitMQ, scheduler et worker actifs ; PostgreSQL et RabbitMQ n'ont pas été redémarrés pendant cette séquence. API `/health/live` et `/health/ready` répondent toujours correctement.
- Observation à traiter séparément : la file RabbitMQ `source-connectors.XQ` affichait un message prêt et aucun message non acquitté. Il n'a pas été consommé ni purgé pendant cette validation ; son origine doit être examinée avant de considérer la file de quarantaine comme vide.

### 2026-12-23 — Retrieval-only match candidate generation

- Added an application workflow that retrieves possible counterparts for a successfully projected source item and appends version-scoped `MatchCandidate` observations. Repeated retrievals with the same source version, canonical version, and retrieval version are deduplicated.
- PostgreSQL retrieval v1 uses `pg_trgm` on lower-cased canonical titles (minimum similarity 0.35) and exact organizer equality as an alternate retrieval signal. A matching category is retained as structured retrieval metadata. Search considers current canonical snapshots and excludes the source opportunity itself and any canonical opportunity already linked to the source item.
- Candidate rows preserve the source item ID/version and canonical opportunity ID/version. Retrieval version: `canonical-title-trigram-v1`. The similarity score is ordering metadata only.
- The Grants.gov worker invokes retrieval after a projection is created, updated, or confirmed unchanged, and before discovery cursor advancement. Retrieval failures therefore keep the page retryable.
- No match decision or cannot-link constraint is created by this workflow. `MatchDecisionPolicy` remains the separate authority for identity decisions; title similarity and organizer agreement are not proof of identity.
- Validation: 40 targeted unit tests passed; Ruff passed; Pyright reported 0 errors; migration `0009_match_candidate_retrieval` applied; `pg_trgm` and its GIN index were confirmed in PostgreSQL; API live/ready checks passed. A live smoke created 15 candidates, and the following pass recognized those 15 and appended 9 additional eligible pairs. The match-decision row count remained unchanged at 0.

### 2026-12-23 — Evidence-backed identity evaluation v1

- Added a read-only evaluator for retrieval candidates. It reloads the exact source-item and canonical-opportunity versions captured by the candidate, including the source versions linked in a historical canonical snapshot.
- For the Grants.gov adapter, it inspects only explicit `opportunity.identifier` assertions from the current structured assertion schema. Equal single identifiers suggest `SAME_OPPORTUNITY`; different single identifiers suggest `DISTINCT_OPPORTUNITY`; missing, conflicting, inferred, or multi-valued identifiers remain uncertain.
- Explicit title assertions are included only as a review basis for `UNCERTAIN_MATCH`; title similarity is never used to establish identity. Grants.gov application open/close dates are not treated as occurrence windows.
- The evaluator returns `STALE_CANDIDATE`, `INSUFFICIENT_EVIDENCE`, `UNCERTAIN`, `DECISIVE_SAME`, or `DECISIVE_DISTINCT`, with assertion IDs in every non-empty basis. It does not persist decisions, create cannot-link constraints, or merge canonical aggregates.
- Validation: Ruff passed; Pyright 0 errors; targeted application, matching-decision, and catalog persistence tests passed (including historical snapshot source-version lookup).


## 24 décembre 2026 — matching multi-sources fondé sur les extracteurs

### Changement réalisé

- Le contrat `SourceItemAssertionExtractor` expose désormais `trusted_identity_field_paths`, qui déclare explicitement les champs autorisés à servir d'ancres d'identité pour le connecteur concerné.
- `GrantsGovMetadataExtractor` déclare `opportunity.identifier` comme ancre fiable. `RssOpportunityMetadataExtractor` déclare un ensemble vide : un identifiant fourni par un flux RSS ne devient donc pas une preuve officielle par simple présence.
- `EvaluateOpportunityMatchCandidate` sélectionne maintenant l'extracteur par `connector_id` et recharge les évaluations avec les versions exactes de cet extracteur (analyzer, prompt et schéma). Il peut ainsi lire les assertions de titre RSS pour produire une base de revue `UNCERTAIN_MATCH`, sans autoriser titre, similarité ou identifiant RSS à établir `SAME_OPPORTUNITY`.
- Le worker fournit les extracteurs Grants.gov et RSS à l'évaluateur. La génération de candidats, leur évaluation et l'enregistrement séparé des décisions décisives restent inchangés.
- Tests ajoutés pour les cas RSS/RSS, Grants.gov/RSS et pour le rejet d'un identifiant RSS même lorsqu'il est explicitement présent dans les assertions.

### Validation de cette tranche

- Ruff lint : succès.
- Ruff format check : 271 fichiers déjà formatés.
- Tests ciblés avant le dernier garde-fou : 18 réussis sur le use case d'évaluation et le worker.
- Tests du use case d'évaluation après ajout du garde-fou RSS : 10 réussis. Les deux exécutions se recouvrent ; cela représente 19 tests distincts vérifiés sur les deux fichiers concernés.
- Pyright strict après les derniers changements : succès, 0 erreur, 0 avertissement, 0 information.
- Le script global `scripts/quality/check_all.sh` a passé la vérification de lock, Ruff lint, Ruff format et Pyright (0 erreur, 0 avertissement, 0 information) lors de son exécution. Sa génération SQL Alembic hors ligne n'a pas été menée à son terme dans cette session ; la suite complète des tests backend n'est donc pas déclarée validée par ce script.

### État d'exécution

- Les modifications sont locales ; aucun push n'a été effectué.
- Aucun service Compose n'a été reconstruit ou redéployé pour cette tranche.
- La vérification de pages officielles introduite séparément n'est pas encore branchée au worker ; son intégration reste une prochaine tâche distincte.


## 24 décembre 2026 — liste d'hôtes exacte pour l'inspection des pages

### Changement réalisé

- `OfficialOpportunityPageFetcher` exige désormais une liste non vide d'hôtes DNS explicitement autorisés à sa construction.
- Les hôtes sont normalisés (casse, point terminal et IDNA) et validés comme noms DNS ; les URL, ports, IP littérales, noms locaux et valeurs malformées sont rejetés dans la configuration.
- Avant tout GET, l'hôte demandé doit correspondre exactement à un hôte de la liste. Les sous-domaines et domaines ressemblants ne bénéficient d'aucune correspondance implicite.
- L'absence de liste ou un hôte hors liste fait échouer l'appel avant l'accès réseau.
- Les tests couvrent le refus avant réseau et l'obligation de fournir au moins un hôte autorisé.

### Validation

- Ruff lint : succès.
- Ruff format check : 271 fichiers déjà formatés.
- Tests du fetcher : 26 réussis.
- Pyright ciblé sur `official_opportunity_page_fetcher.py` : 0 erreur, 0 avertissement, 0 information.
- `git diff --check` : succès.

### Limites maintenues

Cette allow-list est un garde-fou du composant HTTP, pas à elle seule une autorisation de collecte. Le commit ultérieur sur les hôtes approuvés au Source Registry (documenté ci-dessous) apporte maintenant la permission persistée et versionnée. Aucun workflow métier ni worker n'appelle encore ce fetcher. La protection contre la résolution DNS vers des adresses privées/réservées doit aussi être appliquée au niveau réseau (egress) en environnement de production.


## 24 décembre 2026 — hôtes exacts intégrés aux autorisations du Source Registry

### Changement réalisé

- L'agrégat SourceAuthorization porte désormais approved_hosts. Le normaliseur partagé accepte uniquement des noms DNS exacts, normalisés en IDNA, et refuse les URL, ports, IP littérales, noms locaux, labels invalides et doublons après normalisation.
- Chaque révision de gouvernance conserve sa propre liste d'hôtes ; la migration 0011_source_authorization_hosts ajoute le champ JSONB non nul avec une liste vide par défaut aux anciennes révisions.
- L'API d'administration accepte approved_hosts lors de l'approbation, les normalise dans le domaine, et les restitue dans la réponse de la révision. L'approbation d'un usage PUBLIC_WEB_PAGE / FETCH_DETAILS est refusée en HTTP 422 si la liste est vide.
- EvaluateSourceUsageCommand accepte destination_host. SourceUsagePolicy exige un hôte valide pour PUBLIC_WEB_PAGE / FETCH_DETAILS et vérifie son égalité exacte avec la liste de la révision courante. Aucun élargissement implicite aux sous-domaines ou domaines suffixes ; les autres connecteurs et opérations gardent leur politique existante.
- Le dépôt JSONB vérifie strictement le type et la validité de chaque entrée ; des valeurs persistées malformées ou des doublons normalisés provoquent une erreur de mapping.

### Validation

- Suite ciblée transversale (domaine, politique, application, persistance, API et fetcher) : 117 tests réussis.
- Ruff lint et format : succès.
- Pyright strict : 0 erreur, 0 avertissement, 0 information.
- alembic upgrade head --sql : génération SQL hors ligne réussie jusqu'à 0011_source_authorization_hosts. Cette commande n'a ni ouvert de connexion PostgreSQL ni modifié une base.
- git diff --check : à vérifier au moment du commit.

### Limites restantes

- Le cas d'usage applicatif et le worker de revue des pages officielles ne sont pas encore branchés. Le prochain développement doit charger l'autorisation persistée du propriétaire/opérateur réel du site cible, évaluer PUBLIC_WEB_PAGE / FETCH_DETAILS avec l'hôte candidat, puis appeler le fetcher uniquement avec les hôtes autorisés par cette révision.
- Une source agrégatrice (par exemple un flux RSS) ne peut pas conférer d'autorisation sur le domaine tiers vers lequel pointe une opportunité.
- La politique applicative et l'allow-list ne remplacent pas la protection DNS/egress contre les résolutions vers des adresses privées/réservées.
- La migration a été validée en génération SQL hors ligne uniquement ; aucune base locale ou de test n'a été migrée, et aucun service Compose n'a été redéployé.

## 24 décembre 2026 — orchestration applicative de l'inspection des pages

- Ajout du cas d'utilisation `InspectOfficialOpportunityPage` : il reçoit explicitement l'identifiant de la source opératrice du domaine, charge sa révision d'autorisation courante et son état opérationnel, puis applique `PUBLIC_WEB_PAGE / FETCH_DETAILS` avec le nom d'hôte exact avant toute requête réseau.
- Le domaine du flux RSS découvreur n'est jamais utilisé comme autorisation implicite pour le domaine externe de candidature.
- Après récupération, la page est convertie en publication d'observation versionnée avec provenance `official_opportunity_page_fetcher`, empreinte SHA-256 couvrant titre, description, texte visible et liens. La persistance passe par `PersistNormalizedSourceItem`, qui revérifie séparément le droit `STORE_CONTENT`.
- La limitation de confiance est inscrite dans l'évaluation de complétude : une observation HTML ne certifie ni la propriété du domaine ni l'authenticité du formulaire.
- Validation : 129 tests ciblés réussis, Ruff OK, Pyright ciblé à 0 erreur.
- Limites restantes : le cas d'utilisation n'est pas encore exposé par une route/API ou un worker; les états explicites `CONFIRMED / UNCONFIRMED / INACCESSIBLE / AMBIGUOUS` et la décision humaine ne sont pas encore persistés comme workflow distinct; la protection DNS/egress contre les résolutions privées et le DNS rebinding reste à implémenter avant activation réseau en production.


## 24 décembre 2026 — déclenchement de l'inspection depuis le worker de découverte

- Ajout de `SourceAuthorizationRepository.find_current_approved_by_host` : la recherche s'effectue uniquement sur les révisions courantes dont le statut courant est `APPROVED` et dont le tableau JSONB `approved_hosts` contient exactement le nom normalisé. Les résultats multiples sont conservés pour interdire toute sélection implicite.
- `SourceConnectorTaskService` tente désormais l'inspection après la projection canonique, uniquement lorsqu'une `application_url` existe.
- Le worker exclut explicitement l'identifiant de la source ayant découvert la publication. Il ne passe au fetcher que si une seule autre source du registre déclare l'hôte ; zéro ou plusieurs entrées entraînent un skip journalisé.
- Le cas d'utilisation recontrôle ensuite le statut de gouvernance, l'échéance, le scope `FETCH_DETAILS` et l'état opérationnel. La persistance recontrôle séparément `STORE_CONTENT`. Les erreurs de politique, redirections, pages indisponibles ou contenus non HTML ne font pas échouer l'ingestion de la publication d'origine.
- La correspondance est une déclaration de gouvernance explicite, pas une preuve indépendante de propriété du domaine ni d'authenticité.
- Tests : 152 réussis sur les modules de gouvernance, ingestion, fetcher, worker et persistance. Ruff : OK. Pyright complet : 0 erreur, 0 avertissement, 0 information.
- Limites restantes : états `CONFIRMED / UNCONFIRMED / INACCESSIBLE / AMBIGUOUS` et décision humaine encore non persistés ; garde DNS/egress contre résolution privée et DNS rebinding encore à implémenter avant production.


## 24 décembre 2026 — protection DNS contre les destinations privées du fetcher

- Ajout d'une dépendance directe `httpcore` afin d'injecter un `AsyncNetworkBackend` contrôlé dans le transport HTTPX du fetcher de pages.
- `PublicOnlyAsyncNetworkBackend` résout le nom une seule fois, vérifie chaque réponse A/AAAA et refuse l'ensemble si une seule adresse est privée, locale, link-local, réservée ou autrement non globale.
- La connexion TCP est ouverte vers l'adresse IP littérale validée, pas vers le nom original ; une deuxième résolution DNS ne peut donc pas rediriger la connexion vers une adresse interne. httpcore conserve l'origine HTTP d'origine pour l'en-tête Host et le nom de serveur TLS/SNI.
- Les proxys d'environnement restent désactivés, les sockets Unix sont refusés et les redirections HTTP ne sont toujours pas suivies.
- Tests simulés : IP publique épinglée, mélange public/privé bloqué avant socket, plages privées/link-local/documentation/loopback bloquées, résolution vide bloquée et chemin HTTPX réellement relié au garde-fou.
- Validation : 160 tests ciblés réussis ; Ruff lint complet OK ; formatage ciblé des fichiers modifiés OK ; Pyright complet à 0 erreur. `ruff format --check` global signale encore une mise en forme préexistante dans `migrations/versions/0006_source_discovery_cursors.py`, laissée intacte car hors périmètre.
- Limites : ce transport protège le fetcher de pages, pas tous les connecteurs HTTP ; la politique egress au niveau infrastructure reste une défense complémentaire. Les états de vérification et décisions humaines restent à persister.


## 24 décembre 2026 — résultats d'inspection persistés et revue humaine propriétaire

### Modèle et persistance

- Ajout des entités immuables `OpportunityPageVerification` et `OpportunityPageReviewDecision`. Le statut machine est séparé de la décision humaine : `UNCONFIRMED`, `INACCESSIBLE`, `AMBIGUOUS`, `BLOCKED` d'un côté ; `CONFIRMED`, `REJECTED`, `NEEDS_MORE_EVIDENCE` de l'autre.
- Une inspection réussie exige un opérateur sélectionné et une publication de page persistée. Un statut ambigu ne peut pas sélectionner un opérateur. Les décisions humaines référencent l'observation exacte, un acteur, une justification et une date ; elles sont ajoutées sans écraser l'historique précédent.
- Ajout des tables `opportunity_page_verifications` et `opportunity_page_review_decisions`, avec contraintes de cohérence, références vers la version canonique de l'opportunité et vers la version de la publication de page, et index de consultation. Migration `0012_page_verification` (fichier `0012_opportunity_page_verification.py`).
- Le repository et le `CatalogUnitOfWork` prennent en charge l'écriture append-only, la consultation, la décision la plus récente et une pagination bornée.

### Worker et API

- Après la projection canonique d'une opportunité disposant d'une `application_url`, le worker consigne désormais chaque issue : succès archivé `UNCONFIRMED`, échec de récupération `INACCESSIBLE`, absence ou pluralité d'opérateurs `AMBIGUOUS`, refus d'hôte ou de politique `BLOCKED`.
- L'inspection des pages utilise maintenant le but distinct `opportunity_verification`, sans hériter du but du flux découvrant `opportunity_discovery`. L'autorisation du domaine cible reste liée à une révision approuvée explicitement inscrite dans le Source Registry ; un lien RSS ne confère aucun droit sur un domaine tiers.
- Le port et le DTO `OfficialPageSnapshot` sont définis par la couche application. Le worker injecte l'adaptateur HTTP ; aucun cas d'usage applicatif n'importe directement `opportunity_agent.integrations`.
- Routes d'administration propriétaires : `GET /api/v1/admin/opportunities/{opportunity_id}/page-verifications` et `POST /api/v1/admin/page-verifications/{verification_id}/review`. La permission de lecture et celle de revue sont vérifiées par l'auteurisateur du propriétaire. L'identité de revue vient de l'acteur authentifié, jamais d'un identifiant soumis par le client.
- Seules les observations `UNCONFIRMED` peuvent faire l'objet d'une décision humaine. Même une décision `CONFIRMED` ne transforme pas rétroactivement l'observation machine en preuve d'authenticité du site ; elle reste une décision humaine auditée, distincte.

### Validation

- Suite complète : 630 tests réussis, 8 tests d'intégration PostgreSQL ignorés parce qu'aucune base de test dédiée (`EVENTLINK_TEST_DATABASE_URL` se terminant par `_test`) n'était configurée.
- Ruff lint : succès. Ruff format check : 305 fichiers déjà formatés. Pyright complet : 0 erreur, 0 avertissement, 0 information.
- `alembic upgrade head --sql` : génération SQL hors ligne jusqu'à `0012_page_verification` réussie. La migration n'a pas été appliquée à une base de données.
- `git diff --check` : vérifié avant commit. Aucun service Compose n'a été reconstruit ou redéployé ; aucun push n'a été effectué.

### Limites restantes

- Le workflow est relié au worker et la revue est exposée par l'API, mais il reste à effectuer un essai runtime contrôlé avec PostgreSQL/RabbitMQ/Dramatiq après application de la migration sur une base de test dédiée.
- La protection DNS épinglée au transport couvre le fetcher de pages ; une politique egress au niveau infrastructure et l'extension de ces protections aux autres clients HTTP restent nécessaires.
- Une entrée `approved_hosts` est une déclaration de gouvernance du projet, pas une preuve indépendante de propriété du domaine. L'inspection automatique ne certifie ni l'identité de l'organisateur ni l'authenticité d'un formulaire.


## 24 décembre 2026 — transport DNS public-only partagé par les clients HTTP sortants

- Le transport `PublicNetworkAsyncHTTPTransport` est maintenant utilisé par les clients HTTP par défaut de quatre adaptateurs sortants : fetcher de pages de candidature, RSS/Atom, Grants.gov et JWKS/OIDC.
- Toute réponse DNS est vérifiée avant connexion ; une seule adresse privée, loopback, link-local, réservée ou non globale entraîne le refus de l'ensemble des résultats. Le socket est ensuite ouvert directement vers une adresse publique validée, sans deuxième résolution de nom ; le nom d'origine reste employé pour Host/TLS/SNI.
- Les clients par défaut conservent `follow_redirects=False` et `trust_env=False`. Les limites de connexions restent spécifiques à chaque adaptateur.
- Les clients explicitement injectés remplacent volontairement le transport par défaut et doivent être considérés comme des overrides de confiance ; les suites unitaires utilisent `httpx.MockTransport` à cette fin. Une politique réseau egress au niveau infrastructure reste nécessaire en défense en profondeur.
- Test dédié : vérifie que les quatre clients par défaut sont tous construits avec `PublicNetworkAsyncHTTPTransport`. Tests combinés des connecteurs RSS/Atom, Grants.gov, JWKS/OIDC et du fetcher : 87 réussis ; test spécifique des clients par défaut : 1 réussi.
- Validation globale finale : 631 tests réussis, 8 tests PostgreSQL ignorés faute de base dédiée ; Ruff lint OK ; contrôle de formatage de 306 fichiers OK ; Pyright complet à 0 erreur, 0 avertissement et 0 information.


## 24 décembre 2026 — validation PostgreSQL réelle de la migration 0012

- Le premier essai en base a révélé que l'identifiant Alembic `0012_opportunity_page_verification` dépassait la limite historique de 32 caractères de `alembic_version`. La transaction de migration a été annulée. L'identifiant est maintenant `0012_page_verification` (22 caractères) ; le nom de fichier descriptif reste `0012_opportunity_page_verification.py`.
- Le SQL de la migration a été régénéré hors ligne, puis `alembic upgrade head` a été exécuté avec succès sur la base dédiée `eventlink_page_verification_test`, qui atteint `0012_page_verification (head)`. Les bases préexistantes `eventlink_test` et `eventlink_agent_test` ont été inspectées mais laissées intactes car elles portent des révisions Alembic différentes.
- La base de développement `eventlink` n'a pas été migrée. Aucun service Compose (API, worker, scheduler) n'a été reconstruit ni redémarré. Pour permettre au runner de tests de l'hôte d'accéder à PostgreSQL sans publier le port du service, un conteneur proxy TCP temporaire a exposé PostgreSQL uniquement sur `127.0.0.1:55432`; il a été supprimé après validation. Aucune image applicative temporaire n'a été construite ou déployée.
- Ajout de `tests/integration/persistence/test_official_page_reviews_postgres.py` : création des agrégats parents et de leurs versions, recherche en base de l'opérateur par hôte exact (normalisation casse/point final, sous-domaine refusé), insertion/relecture d'une observation `UNCONFIRMED`, liaison de la décision humaine, lecture de l'historique et vérification que PostgreSQL refuse un statut machine `CONFIRMED`.
- Le test PostgreSQL `test_official_page_reviews_postgres.py` valide aussi la recherche du propriétaire par hostname exact : l'hôte normalisé est retrouvé et un sous-domaine non inscrit ne correspond pas. Il vérifie l'aller-retour des observations/revues et le rejet SQL d'un statut machine `CONFIRMED`.
- Tests PostgreSQL de persistance : 9 réussis (8 existants + le test de vérification/revue).
- Suite complète avec PostgreSQL dédié et environnement isolé (`env -i`) : **640 tests réussis, 0 ignoré, 0 échec** en 12,95 s. Ruff lint OK ; 307 fichiers formatés ; Pyright complet à 0 erreur, 0 avertissement, 0 information.
- La base `eventlink_page_verification_test` est à jour jusqu'à `0012_page_verification`. Le test nettoie le graphe de catalogue qu'il crée pour permettre les relances. Il reste à faire un essai runtime du worker/RabbitMQ avec une source de test autorisée ; aucun service n'a été relancé ni aucune collecte activée.


## 24 décembre 2026 — index GIN et exercice PostgreSQL du worker de vérification

- Ajout de la migration `0013_source_hosts_gin`, qui crée `ix_source_authorization_versions_approved_hosts_gin` avec `USING gin (approved_hosts jsonb_path_ops)`. Elle accélère le prédicat JSONB `approved_hosts @> [...]` utilisé pour résoudre le propriétaire déclaré d'un domaine.
- Le mapping SQLAlchemy et les tests de persistance déclarent le même index et son opérateur `jsonb_path_ops`.
- Le test d'intégration PostgreSQL vérifie la définition réelle de l'index dans `pg_indexes`, la normalisation casse/point terminal du hostname et l'absence de correspondance implicite pour un sous-domaine.
- Ajout d'un test d'intégration du worker qui utilise une autorisation et un état opérationnel réellement persistés dans PostgreSQL, injecte un fetcher HTML simulé, appelle `SourceConnectorTaskService.inspect_application_page`, puis vérifie la publication de page enregistrée et l'état `UNCONFIRMED`. Aucune requête à un domaine externe n'est effectuée.
- Les deux tests d'intégration page-review nettoient le graphe de catalogue de leur base `*_test` avant/après exécution ; après test, les tables de vérification, de revue, source et de gouvernance concernées sont vides.
- La migration `0013_source_hosts_gin` a été appliquée sur `eventlink_page_verification_test`; PostgreSQL confirme l'index GIN `jsonb_path_ops` et la version `0013_source_hosts_gin`.
- Validation ciblée avant la suite complète : 63 tests unitaires de persistance/gouvernance réussis ; 2 tests d'intégration PostgreSQL réussis. Le test du worker valide l'orchestration applicative avec PostgreSQL, mais pas encore le processus Dramatiq/RabbitMQ démarré comme service.


## 24 décembre 2026 — smoke test runtime du worker Dramatiq/RabbitMQ

- Construction locale d'une image éphémère `eventlink-opportunity-agent:worker-smoke` depuis la branche courante ; aucune reconstruction de l'image Compose `:local` et aucun redémarrage du worker applicatif.
- Création d'un vhost RabbitMQ temporaire `eventlink_worker_smoke`, avec permissions limitées au compte applicatif. Un processus Dramatiq éphémère (1 processus, 1 thread) a démarré avec ce vhost.
- Publication d'un message réel `check_source_connector_health` avec un UUID volontairement absent de `SOURCE_CONNECTOR_*`. Le consumer a reçu le message et le log applicatif a enregistré `Source connector task skipped because the source is not configured.`
- Le chemin de refus vérifie la configuration du connecteur avant de construire le moteur SQL ou d'ouvrir une session ; ce smoke test n'a donc déclenché ni requête PostgreSQL, ni HTTP, ni collecte. Les trois queues Dramatiq (`source-connectors`, `source-connectors.DQ`, `source-connectors.XQ`) ont été observées à 0 message prêt et 0 non acquitté après traitement.
- Le premier consumer a rencontré un 404 transitoire sur la queue de délai au démarrage du vhost neuf ; Dramatiq a réessayé, les queues ont été déclarées et la tâche a ensuite été consommée correctement. Aucun message n'est resté en attente.
- Nettoyage effectué : conteneur worker éphémère, image locale `worker-smoke` et vhost RabbitMQ supprimés. Les services Compose normaux sont restés actifs sans redémarrage. La base de test dédiée reste à `0013_source_hosts_gin`; les tables de test de page et de source sont vides après nettoyage.
- Portée du test : validation du démarrage worker, connexion RabbitMQ, consommation d'un message et chemin de source absente. Le flux métier complet de vérification est validé séparément par son test d'intégration PostgreSQL (fetcher simulé, autorisation actuelle, persistance `UNCONFIRMED`) ; aucune collecte Internet réelle n'a été effectuée.


## 24 décembre 2026 — passerelle Egress optionnelle et isolation réseau Compose

- Ajout de `backend/src/opportunity_agent/egress/proxy.py`, une passerelle TCP HTTP `CONNECT` bornée : seul le port 443 est permis ; les méthodes HTTP ordinaires sont refusées ; les connexions privées, réservées, loopback, link-local, multicast, unspecified et non globales sont refusées.
- La résolution du nom est effectuée une fois. Tous les enregistrements A/AAAA sont examinés avant connexion ; un seul résultat non sûr fait refuser toute la destination. Le socket est ouvert directement vers l'adresse IP validée, sans seconde résolution DNS. TLS/SNI reste géré par le client HTTPS dans le tunnel.
- Le proxy limite les tunnels concurrents à 64, les en-têtes à 8 KiB, le délai de lecture initial à 10 secondes et l'inactivité du tunnel à 120 secondes. L'écouteur n'est pas publié sur l'hôte.
- `PublicNetworkAsyncHTTPTransport` accepte désormais `EVENTLINK_EGRESS_PROXY_URL` après validation stricte de l'URL interne. Les clients par défaut RSS/Atom, Grants.gov, fetcher officiel et JWKS/OIDC empruntent tous la passerelle lorsqu'elle est configurée ; sinon ils conservent leur transport direct avec DNS pinning. Les proxys d'environnement restent ignorés.
- Ajout de `compose.egress.yaml` (opt-in) : le réseau `backend` devient `internal`, le service `egress` rejoint en plus `egress_outbound`, et API/worker attendent que le proxy soit sain avant démarrage. Le conteneur est non-root, read-only, sans capacités Linux, avec limites mémoire/PID et sans port hôte publié.
- Ajout de `docs/development/egress-proxy.md` avec les commandes de validation et d'activation explicite. `docker compose -f compose.yaml -f compose.egress.yaml config --quiet` réussit ; l'overlay n'a pas été appliqué et aucun service actif n'a été redémarré.
- Tests ciblés : **39 réussis**, incluant règles IP IPv4/IPv6, DNS mixte public/privé, pinning de la connexion, autorités CONNECT, tunnel bidirectionnel, refus des méthodes ordinaires, refus d'une destination privée et routage HTTPS du client HTTPX par le proxy. Ruff et Pyright ciblés passent.
- Build Docker `eventlink-egress-smoke:local` réussi avec le Dockerfile applicatif. Le conteneur a démarré sur `--network none`, filesystem read-only, `cap_drop ALL`, `no-new-privileges`, plafond PID et mémoire. Le listener a répondu sur loopback et une demande CONNECT vers `127.0.0.1:443` a reçu le `403` attendu. Le conteneur et l’image smoke ont été supprimés après le test.
- L’overlay Compose a été contrôlé avec `docker compose -f compose.yaml -f compose.egress.yaml config --quiet` ; il n’a pas été appliqué. Aucun service Compose normal n’a été redémarré ou modifié.
- Smoke test supplémentaire dans une topologie Docker temporaire équivalente : un conteneur applicatif attaché seulement au réseau `backend` interne ne peut pas ouvrir TCP vers `1.1.1.1:443` (`OSError`) ; le même conteneur, avec `EVENTLINK_EGRESS_PROXY_URL=http://egress:3128`, obtient HTTP 200 sur `https://example.com/`. Le proxy était attaché au réseau interne et au réseau sortant ; DNS, connexion IP, CONNECT et TLS de bout en bout ont fonctionné. Tous les conteneurs, réseaux et l’image de smoke ont été supprimés.
- Suite ciblée après les derniers tests de câblage : 39 tests proxy/transport + 2 tests de configuration des clients, Ruff et Pyright ciblés passent. Restant : suite complète puis essai d’un worker avec source de test autorisée ; appliquer l’overlay uniquement en préproduction avant toute activation réelle.


## 24 décembre 2026 — audit en lecture seule des sources configurées

- La configuration Compose réelle du worker a été inspectée en masquant les URL complètes et secrets : un connecteur Grants.gov est configuré (`01a29239-ab13-711b-80ca-3e70db600b5a`, 25 résultats maximum) ; zéro flux RSS.
- Dans la base de développement `eventlink`, le même identifiant Grants.gov est `APPROVED` / `ENABLED`. Son `approved_scope` est exclusivement `opportunity_discovery` avec `OFFICIAL_API` et `application/json` (DISCOVER, FETCH_DETAILS, ANALYZE_CONTENT, STORE_CONTENT, REDISTRIBUTE_CONTENT). Cela n'autorise pas la collecte de pages officielles d'organisateurs via `PUBLIC_WEB_PAGE` / `opportunity_verification`.
- Brave Search API et `zitadel-auth-check` sont encore `REVIEW_REQUIRED`, sans état opérationnel.
- La base de développement est à `0010_application_fields`; elle n'a pas les migrations `0011_source_authorization_hosts`, `0012_page_verification` ou `0013_source_hosts_gin` et n'a pas encore `approved_hosts`.
- Conclusion : aucun opérateur de domaine tiers n'est actuellement prêt pour le workflow de page verification. Aucun droit n'a été ajouté et aucune migration n'a été exécutée. Le refus fail-closed est conservé ; revue des opérateurs/domaines exacts et préproduction sont requis avant activation.


## 25 décembre 2026 — consultation paginée du registre de gouvernance

### Fonctionnalité ajoutée

- Ajout du contrat ListSourceGovernanceQuery avec limit borné de 1 à 100, offset borné de 0 à 10 000 et filtre facultatif GovernanceStatus.
- Ajout de ListSourceGovernanceResult pour retourner les snapshots courants, le nombre total filtré et les métadonnées de pagination.
- Ajout de list_current_page au port et au repository SQLAlchemy. Le résultat ne sélectionne que la version correspondant exactement aux pointeurs current_version/current_status des agrégats ; le tri est stable (created_at DESC, source_id ASC). Le compteur et la page utilisent le même filtre de statut.
- Ajout du cas d'usage ListSourceGovernance, protégé par la permission VIEW_SOURCE_REGISTRY. L'autorisation propriétaire est vérifiée avant l'ouverture de l'unité de travail.
- Ajout de GET /api/v1/admin/sources, avec filtres status, limit et offset. La réponse contient items, total_count, limit et offset. Le endpoint existant POST sur la même route conserve l'inscription d'une source.
- Le bootstrap installe le service de lecture et le test OpenAPI confirme la présence du endpoint. Les réponses ne contiennent que l'état courant, pas l'historique immuable complet.

### Validation

- Tests ciblés API, use cases, contrats, repository et bootstrap : 87 réussis.
- Ruff lint : succès ; Ruff format check : succès.
- Pyright sur les modules de production concernés : 0 erreur, 0 avertissement, 0 information.
- Aucun changement de schéma et aucune migration Alembic nécessaires.
- Aucun endpoint n'a été appelé contre l'instance active ; aucun service Compose n'a été reconstruit ou redémarré ; aucune source n'a été enregistrée, approuvée ou activée.
- Aucun push n'a été effectué.

### Suite

- Valider le contrat de lecture contre une base PostgreSQL dédiée (pagination, filtre de statut, cohérence du pointeur courant) dans un test d'intégration.
- Utiliser ce registre pour préparer la revue humaine des sources candidates, sans les approuver automatiquement.
- Ajouter séparément la lecture de l'état opérationnel si l'interface d'administration doit présenter gouvernance et disponibilité technique dans une vue consolidée.

### Test PostgreSQL dédié ajouté — exécution différée

- Le test test_postgres_page_observation_and_human_decision_are_version_linked_and_append_only contient maintenant des assertions sur list_current_page : deux sources avec des statuts différents, page 1/page 2 sans répétition, comptage total stable et filtres APPROVED / REVIEW_REQUIRED.
- L'exécution réelle est différée : l'environnement de test de l'hôte ne fournit pas EVENTLINK_TEST_DATABASE_URL, et le réseau bridge privé du conteneur PostgreSQL n'est pas routable depuis l'hôte (No route to host). Les bases dédiées *_test ont été identifiées, mais aucune connexion externe n'a été ouverte et aucune base n'a été modifiée pour contourner cette limite.
- Le contrôle global scripts/quality/check_all.sh est réussi : 691 tests réussis, 10 tests PostgreSQL ignorés faute de EVENTLINK_TEST_DATABASE_URL, couverture 87,21 % ; Ruff lint et format OK ; Pyright strict à 0 erreur ; génération Alembic upgrade/downgrade hors ligne OK.
- Pour lever la limite, exécuter les tests d'intégration depuis un runner connecté au réseau Docker interne ou fournir un EVENTLINK_TEST_DATABASE_URL vers une base PostgreSQL de test dédiée. Ne pas utiliser la base de développement eventlink.


## 25 décembre 2026 — état opérationnel séparé dans la liste des sources

### Fonctionnalité ajoutée

- Ajout de get_current_many au repository des états opérationnels. La lecture groupée est bornée aux identifiants présents dans la page courante, élimine les identifiants répétés, renvoie les observations existantes dans un ordre stable et évite une requête par source.
- Le cas d'usage ListSourceGovernance récupère dans la même unité de travail les décisions de gouvernance courantes et les états opérationnels disponibles.
- Le résultat représente chaque source par deux objets distincts : authorization et operational_state.
- Le endpoint GET /api/v1/admin/sources expose un bloc operational_state facultatif avec statut, version, date, auteur de l'observation et justification.
- L'absence d'état technique est représentée par null ; elle n'est jamais transformée en ENABLED. L'approbation de gouvernance ne dépend pas de la disponibilité technique et inversement.

### Validation

- Tests ciblés API, cas d'usage et repository des états opérationnels : 100 réussis.
- Ruff lint et format : succès.
- Pyright ciblé : 0 erreur, 0 avertissement, 0 information.
- Le contrôle global précédent reste valide pour la tranche précédente : 691 tests réussis, 10 tests PostgreSQL ignorés, couverture 87,21 %. Il doit être relancé après cette extension avant de considérer la tranche globale terminée.
- Aucun schéma ni migration modifiés ; aucune source n'a été enregistrée, approuvée ou activée ; aucun service Compose n'a été redémarré ; aucun push n'a été effectué.

### Validation globale après projection de l'état opérationnel — 25 décembre 2026

- Exécution de scripts/quality/check_all.sh après l'intégration de la santé dans la liste du registre : **694 tests réussis, 10 ignorés**, couverture **87,24 %**.
- Ruff lint : succès ; Ruff format : 314 fichiers déjà formatés ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Contrôle de verrou des dépendances et génération Alembic offline upgrade/downgrade : succès.
- Les 10 tests ignorés sont les tests PostgreSQL d'intégration, car EVENTLINK_TEST_DATABASE_URL n'est pas configuré dans l'environnement d'exécution. Le test d'intégration qui couvre la pagination et les filtres du registre est présent mais n'a pas été exécuté contre PostgreSQL dans cette session.


## 25 décembre 2026 — recherche de sources et filtre d'échéance de revue

### Fonctionnalité ajoutée

- ListSourceGovernanceQuery accepte maintenant search et review_due_before, en plus du statut et de la pagination. Le texte est normalisé, vide traité comme absence de filtre et limité à 120 caractères. Les dates doivent inclure un fuseau horaire.
- Le repository applique la recherche ILIKE sur le nom de la révision courante. Les caractères %, _ et antislash sont échappés afin que la recherche utilisateur reste littérale.
- Le filtre review_due_before retient les révisions courantes avec review_due_at <= cutoff. Les sources sans échéance renseignée sont exclues uniquement lorsque ce filtre est demandé.
- La requête de comptage et la requête de page joignent toutes deux le snapshot courant et appliquent les mêmes filtres, afin d'éviter les écarts entre total_count et items.
- Le endpoint propriétaire GET /api/v1/admin/sources expose les paramètres q et review_due_before. Pydantic AwareDatetime rejette les dates sans fuseau à la frontière HTTP.
- Les filtres peuvent être combinés avec status, limit et offset. La lecture reste non destructive : aucune échéance ne déclenche automatiquement une suspension ni une approbation.

### Validation

- Tests ciblés des contrats, cas d'usage, repository et API : 77 réussis.
- Ruff lint et format sur les fichiers modifiés : succès.
- Pyright ciblé sur le port et le repository SQLAlchemy : 0 erreur, 0 avertissement, 0 information.
- Le test PostgreSQL dédié a été étendu pour couvrir recherche insensible à la casse et filtre de date. Son exécution réelle reste différée tant que le runner ne dispose pas de EVENTLINK_TEST_DATABASE_URL et d'un accès au réseau PostgreSQL Docker.
- Aucun changement de schéma, aucune migration nécessaire, aucune source enregistrée ou activée, aucun service Compose redémarré et aucun push effectué.


## 25 décembre 2026 — historique immuable des décisions de gouvernance

### Fonctionnalité ajoutée

- Ajout de list_versions au port et au repository SQLAlchemy. Les versions sont lues par source, dans l'ordre décroissant, avec une pagination bornée et le nombre total de décisions.
- Ajout de ListSourceGovernanceHistoryQuery, ListSourceGovernanceHistoryResult et du cas d'usage ListSourceGovernanceHistory.
- La permission VIEW_SOURCE_REGISTRY_HISTORY est dédiée et vérifiée avant l'ouverture de l'unité de travail. Le cas d'usage vérifie ensuite que la source existe avant de lire son historique.
- Le bootstrap installe le service de lecture. L'API expose GET /api/v1/admin/sources/{source_id}/history.
- Les réponses réutilisent le schéma d'une révision existante : statut, usage autorisé, hôtes, référence/version de politique, dates, acteur et justification.
- La route est read-only ; les décisions précédentes ne sont ni modifiées ni remplacées et restent auditées.

### Validation

- Tests ciblés du repository, contrat, cas d'usage, route API et bootstrap : 43 tests repository, 12 tests application et 33 tests API/bootstrap réussis pendant la validation de cette tranche.
- Ruff lint et format : succès ; Pyright ciblé : 0 erreur, 0 avertissement, 0 information.
- Le test PostgreSQL dédié vérifie maintenant aussi qu'après une transition de REVIEW_REQUIRED vers SUSPENDED, les deux décisions restent présentes et sont renvoyées dans l'ordre version 2 puis version 1. Son exécution réelle nécessite encore EVENTLINK_TEST_DATABASE_URL et un runner connecté au réseau PostgreSQL Docker.
- Aucun schéma ni migration ne sont modifiés. Aucun service Compose redémarré, aucune source activée et aucun push effectué.

## 25 décembre 2026 — contrôle global après extensions du registre

- Vérification globale après ajout de la recherche par nom, du filtre d'échéance et de l'API d'historique immuable : **725 tests réussis, 10 ignorés**, couverture **87,35 %**.
- Ruff lint : succès ; Ruff format : 319 fichiers déjà formatés ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Contrôle de verrou des dépendances et génération Alembic offline (upgrade et downgrade) : succès.
- Les 10 tests ignorés nécessitent EVENTLINK_TEST_DATABASE_URL. Le test PostgreSQL dédié couvre maintenant le filtre de registre et l'historique de décisions, mais doit être exécuté depuis un runner connecté au réseau PostgreSQL Docker.
- Aucune migration nécessaire pour ces capacités de lecture ; aucun service Compose redémarré, aucune source approuvée/activée, aucune base active modifiée et aucun push effectué.


## 25 décembre 2026 — filtre d'état opérationnel dans le registre

### Fonctionnalité ajoutée

- Ajout de `operational_status` au contrat applicatif, au port du repository et au
  cas d'usage de lecture du registre.
- Le repository SQL filtre sur la table des observations techniques courantes au
  moyen d'une sous-requête d'identifiants ; il n'effectue pas de jointure qui
  multiplierait les lignes et applique la même condition au compteur et à la page.
- L'API `GET /api/v1/admin/sources` accepte les six valeurs de
  `OperationalStatus`. Les valeurs inconnues sont rejetées en HTTP 422.
- Le filtre peut se combiner au statut de gouvernance. Une source APPROVED/DEGRADED
  reste trouvable ; l'absence d'observation n'est jamais assimilée à ENABLED et
  exclut la source d'une recherche filtrée par état technique.

### Validation

- Tests ciblés contrat, cas d'usage, SQL et API : 91 réussis.
- Le test PostgreSQL dédié est étendu pour distinguer une source APPROVED/DEGRADED
  d'une source REVIEW_REQUIRED sans observation. Son exécution nécessite encore
  `EVENTLINK_TEST_DATABASE_URL` sur un runner connecté au réseau PostgreSQL de test.
- Aucun schéma ni migration modifiés ; aucune base active modifiée, aucun service
  Compose redémarré, aucune source enregistrée ou activée et aucun push effectué.


## 25 décembre 2026 — détection des observations opérationnelles anciennes

### Fonctionnalité ajoutée

- Ajout de `operational_observed_before` au contrat de consultation, au repository
  et à `GET /api/v1/admin/sources`. La date doit être timezone-aware.
- Les filtres d'état et de fraîcheur sont combinés dans la même sous-requête SQL sur
  `source_operational_states`, puis appliqués de façon identique au compteur et à la page.
- Le cutoff est inclusif : seules les observations courantes avec
  `observed_at <= operational_observed_before` sont retenues. Les sources sans état
  technique sont exclues ; aucune observation vieillissante n'est automatiquement
  convertie en panne ou en désactivation.
- Des tests couvrent une observation ancienne, une observation récente, une source
  sans observation, les dates sans fuseau rejetées par l'API et la combinaison des
  critères dans les deux requêtes SQL.

### Validation

- Tests ciblés contrat, cas d'usage, repository, API et test d'intégration (sauté faute
  d'URL de base) : 98 réussis, 2 ignorés.
- Le test PostgreSQL dédié est étendu pour tester les observations avant et après
  la borne temporelle. Son exécution réelle reste conditionnée à
  `EVENTLINK_TEST_DATABASE_URL` sur un runner relié au PostgreSQL dédié.
- Contrôle global `scripts/quality/check_all.sh` : **739 réussis, 10 ignorés**,
  couverture **87,39 %** ; Ruff lint/format OK ; Pyright strict : 0 erreur,
  0 avertissement, 0 information ; génération Alembic offline upgrade/downgrade OK.
- Aucun schéma ni migration modifiés ; aucune base active modifiée, aucun service
  Compose redémarré, aucune source enregistrée ou activée et aucun push effectué.


## 25 décembre 2026 — détection des contradictions internes d'identité

### Fonctionnalité ajoutée

- L'évaluation du matching conserve les identifiants explicites fiables par valeur et par snapshot canonique.
- Lorsque le même snapshot contient au moins deux valeurs distinctes pour un champ d'identité fiable, y compris dans une évaluation de champ déjà marquée CONFLICTING, le résultat est INTERNAL_CONFLICT, avec les identifiants exacts des assertions concernées.
- Le résultat conserve l'issue UNCERTAIN_MATCH : il n'enregistre ni décision DISTINCT_OPPORTUNITY, ni contrainte durable CANNOT_LINK, ni fusion.
- Les identifiants explicitement vides après strip() sont ignorés ; ils ne deviennent pas une valeur d'identité.
- Le worker compte séparément les évaluations internal_conflict dans ses métriques structurées.

### Vérification

- Tests ciblés de l'évaluateur : 12 réussis.
- La détection ne remplace pas le workflow autonome de résolution prévu en section 19.8. Le dossier persistant, l'acquisition de preuves complémentaires, les reprises bornées et la réévaluation demeurent à construire.


### Validation globale après détection des contradictions internes — 25 décembre 2026

- Contrôle complet scripts/quality/check_all.sh : **742 tests réussis, 10 ignorés**, couverture **87,39 %**.
- Ruff lint : succès ; Ruff format : 319 fichiers déjà formatés ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Verrou des dépendances et génération Alembic hors ligne upgrade/downgrade : succès.
- Les 10 tests ignorés sont les tests d'intégration PostgreSQL exigeant EVENTLINK_TEST_DATABASE_URL vers une base dédiée terminant par _test. Ils ne sont pas comptés comme exécutés.


## 25 décembre 2026 — historique immuable des évaluations de rapprochement

### Fonctionnalité ajoutée

- Ajout de l'entité de domaine OpportunityMatchEvaluation et de statuts placés dans la couche domaine. Les invariants distinguent suggestion décisive, ambiguïté, contradiction interne, manque de preuve et candidat périmé.
- Ajout d'une empreinte SHA-256 idempotente fondée sur les versions du candidat, les preuves, le résultat et la version de l'évaluateur ; l'identifiant d'audit et l'heure de retry sont exclus.
- Ajout de la table append-only opportunity_match_evaluations par la migration 0014_match_evaluation_history. Elle référence les versions exactes du Source Item et de l'opportunité canonique, valide les combinaisons statut/résultat, borne les scores et compteurs, et impose une empreinte unique.
- Le repository SQL utilise INSERT ... ON CONFLICT DO NOTHING pour garantir l'insertion unique sous retries concurrents. La lecture reconstruit l'objet candidat et repasse par les validations métier.
- Ajout du cas d'utilisation RecordOpportunityMatchEvaluation et de son contrat de résultat. Une même empreinte retourne l'évaluation existante ; une version de politique différente crée un nouvel enregistrement.
- Le worker persiste désormais toutes les évaluations immédiatement après leur calcul et avant l'éventuelle écriture d'une décision SAME_OPPORTUNITY ou DISTINCT_OPPORTUNITY. Les métriques distinguent les évaluations créées et réutilisées.
- Le test PostgreSQL de cycle de vie matching couvre l'enregistrement, le duplicate no-op et une nouvelle version de politique. Il est conditionné à EVENTLINK_TEST_DATABASE_URL et n'a pas été exécuté sur PostgreSQL dans cette session.

### Vérifications ciblées

- Matching, use case d'enregistrement, repository SQL et worker : 129 tests ciblés réussis avant la dernière validation globale ; les tests d'intégration PostgreSQL restent ignorés faute d'URL disponible.
- Ruff lint/format et Pyright strict : succès ; 326 fichiers déjà formatés, 0 erreur, 0 avertissement, 0 information.
- Contrôle global scripts/quality/check_all.sh : **762 tests réussis, 10 ignorés**, couverture **87,41 %** ; verrou des dépendances et génération Alembic offline upgrade/downgrade réussis.
- Les 10 tests ignorés exigent EVENTLINK_TEST_DATABASE_URL vers une base dédiée _test ; les tests d'intégration PostgreSQL, notamment l'idempotence réelle de la nouvelle table, restent à exécuter depuis un runner connecté.
- La migration 0014 n'est pas appliquée à la base active. Aucun service n'a été redémarré et aucun push n'a été effectué.


## 25 décembre 2026 — dossiers autonomes de résolution des identités

### Fonctionnalité ajoutée

- Ajout de l'agrégat OpportunityMatchResolutionCase avec trois états implémentés : WAITING_FOR_EVIDENCE, RESOLVED et SUPERSEDED. Les raisons d'ouverture distinguent contradiction interne, identité non résolue et absence de preuve explicite.
- Un dossier correspond à un couple exact Source Item/version et opportunité canonique/version. Sa clé stable ignore les redélivraisons de récupération, ce qui coalesce les mêmes snapshots.
- Ajout des tables opportunity_match_resolution_cases et opportunity_match_resolution_case_revisions via Alembic 0015_match_resolution_cases. Le pointeur courant conserve l'évaluation active ; les événements ouverts/actualisés/réouverts/résolus/obsolètes restent append-only.
- Le repository synchronise le dossier avec verrou de ligne, contrôle de révision UPDATE RETURNING et INSERT ON CONFLICT DO NOTHING. La liste des dossiers en attente est bornée à 100 résultats et ordonnée de la plus ancienne mise à jour.
- Le cas d'utilisation SynchronizeOpportunityMatchResolutionCase applique les transitions. Le worker ouvre/actualise les cas non décisifs ; il ne résout un dossier qu'après persistance de la décision correspondante. Une décision SAME_OPPORTUNITY bloquée par CANNOT_LINK laisse le dossier ouvert.
- Le test PostgreSQL matching est étendu pour couvrir l'ouverture, la réutilisation idempotente, l'actualisation avec une nouvelle version d'évaluateur, la résolution et l'historique des trois transitions.
- Aucun collecteur de preuves externes, compteur de tentatives, budget chiffré, planificateur de relance ou endpoint public de dossier n'est ajouté dans cette tranche. Le workflow attend un événement de changement de preuve et ne réinterroge pas automatiquement une source inchangée. Les budgets et reprises seront ajoutés avec le moteur de collecte et une politique explicitement configurée.

### Vérifications ciblées

- Domaine, cas d'utilisation, worker, repositories, métadonnées SQL et intégration PostgreSQL conditionnelle : **188 réussis, 6 ignorés**.
- Les 6 tests ignorés, incluant le cycle PostgreSQL enrichi, exigent EVENTLINK_TEST_DATABASE_URL vers une base dédiée se terminant par _test.
- Ruff lint/format : succès ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- La migration 0015 est contrôlée par le script qualité en upgrade/downgrade hors ligne ; elle n'est pas appliquée à la base active. Aucun service n'a été redémarré, aucune source n'a été activée et aucun push n'a été effectué.


### Validation globale de la tranche des dossiers de résolution — 25 décembre 2026

- scripts/quality/check_all.sh : **792 tests réussis, 10 ignorés**, couverture **87,23 %**.
- Dépendances verrouillées ; Ruff lint OK ; Ruff format : 334 fichiers déjà formatés ; Pyright strict : **0 erreur, 0 avertissement, 0 information**.
- Alembic génère hors ligne l'upgrade complet de la base vierge jusqu'à 0015_match_resolution_cases, puis le downgrade jusqu'à la base vierge.
- Les 10 tests ignorés requièrent EVENTLINK_TEST_DATABASE_URL vers une base PostgreSQL dédiée dont le nom se termine par _test. Le test matching PostgreSQL enrichi (ouverture, coalescence, actualisation, décision, historique) est présent mais n'a pas été exécuté sur un serveur PostgreSQL dans cette session.
- Migration 0015 non appliquée à la base active ; aucun conteneur/service redémarré ; aucune source activée ; aucun push ni PR.
- Des tests couvrent également la protection contre les réévaluations retardées : une ancienne évaluation déjà consommée ne rouvre pas un dossier résolu et une évaluation plus ancienne ne peut pas remplacer une preuve plus récente.


## 25 décembre 2026 — consultation propriétaire des dossiers de résolution

### Fonctionnalité ajoutée

- Ajout d'une permission de lecture dédiée `VIEW_MATCH_RESOLUTION_CASES` et d'un cas d'utilisation qui vérifie l'identité propriétaire avant d'ouvrir la transaction de lecture.
- Ajout de `GET /api/v1/admin/match-resolution-cases/waiting`, réservé à l'identité configurée dans `SourceGovernanceSettings`. Le service est installé par le bootstrap administratif existant et échoue fermé lorsqu'il n'est pas configuré.
- La réponse est paginée (1 à 100 éléments, offset borné), comprend le total, l'identité exacte des deux snapshots, le dossier courant, le statut/motif de l'évaluation, le détail de provenance de récupération et les références d'assertions utilisées dans la base d'évidence.
- Le repository SQL applique un ordre stable (`updated_at`, puis `case_id`), prend en charge l'offset et expose un comptage distinct des seuls dossiers WAITING_FOR_EVIDENCE.
- L'endpoint est strictement read-only. Il ne lance pas de collecte, ne réévalue aucun candidat, ne réveille pas les dossiers et ne modifie aucune décision. Aucune migration n'est nécessaire.

### Vérifications ciblées

- Tests ciblés de persistance, cas d'utilisation, routes HTTP, permissions et bootstrap : **19 réussis**.
- Contrôle global `scripts/quality/check_all.sh` : **801 réussis, 10 ignorés**, couverture **87,32 %**. Ruff lint : succès ; Ruff format : 342 fichiers déjà formatés ; Pyright strict : **0 erreur, 0 avertissement, 0 information**.
- Alembic génère hors ligne l'upgrade jusqu'à 0015 puis le downgrade jusqu'à la base vierge. Les 10 tests ignorés exigent `EVENTLINK_TEST_DATABASE_URL` vers une base PostgreSQL dédiée se terminant par `_test` ; aucun cycle d'intégration PostgreSQL n'a été exécuté sur un serveur durant cette tranche.
- Aucune base active modifiée, aucun service redémarré, aucune source activée, aucun push ni PR.


## 25 décembre 2026 — réveil événementiel des dossiers de résolution

### Fonctionnalité ajoutée

- Une nouvelle extraction d'assertions crée maintenant un événement `MatchResolutionEvidenceChange` dans la même transaction que les évaluations de champs, assertions et observations. Une contrainte d'unicité cible exactement `(source_item_id, source_item_version, analyzer_version, prompt_version, schema_version)` ; les retries d'un lot inchangé n'ajoutent pas un second événement.
- La migration Alembic 0016 ajoute `match_resolution_evidence_changes`, sa FK vers la version exacte du Source Item, son index partiel des événements en attente, ainsi que le statut `ready_for_reevaluation` et le type de révision `evidence_changed`.
- Le processeur lit les événements dans un lot borné avec `FOR UPDATE SKIP LOCKED`, puis cherche les dossiers WAITING/READY/RESOLVED dont la publication source/version est identique ou dont le snapshot cible contient exactement cette publication/version. Un timestamp qui n'est pas postérieur à l'évaluation courante ne réveille rien. Les dossiers SUPERSEDED restent fermés.
- Les dossiers concernés passent à `READY_FOR_REEVALUATION` avec un événement de révision immuable, y compris lorsqu'une preuve nouvelle impose de rouvrir un rapprochement précédemment résolu. Les événements supplémentaires reçus pendant READY incrémentent la révision. Les transitions de dossiers utilisent un verrou de ligne bloquant pour ne pas acquitter un événement pendant qu'une réévaluation concurrente clôt/park le dossier. L'accusé outbox et toutes les transitions de dossier sont persistés dans une seule transaction. Les notifications non pertinentes ou anciennes sont tout de même accusées afin d'éviter leur retraitement sans fin.
- Le traitement outbox est branché après le pipeline d'extraction/projection du worker de connecteurs. Il traite les événements laissés en attente par un arrêt précédent dès qu'un prochain élément source passe dans ce workflow. Il ne s'agit pas encore d'un planificateur indépendant qui consommerait l'outbox en l'absence de tâches de connecteur.
- Limite de périmètre : ce processeur ne réalise pas encore la réévaluation du couple candidat. Les dossiers `READY_FOR_REEVALUATION` sont durables et traçables, mais leur dépilage et réévaluation effective constituent la tranche suivante. Aucun collecteur externe, budget d'acquisition ou délai numérique n'est introduit.

### Validation

- Tests ciblés domaine, repository, application, persistance des assertions et worker : **122 réussis**.
- Contrôle global `scripts/quality/check_all.sh` : **825 réussis, 10 ignorés**, couverture **87,83 %**. Ruff lint : succès ; Ruff format : 350 fichiers déjà formatés ; Pyright strict : **0 erreur, 0 avertissement, 0 information**.
- Alembic génère hors ligne l'upgrade complet jusqu'à `0016_match_resolution_evidence_wakeups` et le downgrade jusqu'à la base vierge. Le downgrade adapte les révisions READY vers WAITING avant de retirer l'outbox.
- Les 10 tests ignorés exigent `EVENTLINK_TEST_DATABASE_URL` vers une base PostgreSQL dédiée se terminant par `_test`. Le test PostgreSQL d'assertion, désormais étendu à l'outbox atomique et à son idempotence, est présent mais n'a pas été exécuté sur un serveur dans cette session.
- La migration 0016 n'est pas appliquée à une base active. Aucun service n'est redémarré, aucune source n'est activée et aucun push/PR n'est effectué.


## 26 décembre 2026 — réévaluation des dossiers prêts

### Fonctionnalité ajoutée

- Ajout de list_ready_for_reevaluation, un accès repository borné (1 à 100) et trié par ancienneté de mise à jour puis identifiant, qui relit le dossier avec son évaluation courante.
- Ajout du cas d'utilisation ReevaluateReadyMatchResolutionCases, avec une limite par défaut de 50 dossiers et des compteurs dédiés aux évaluations, résolutions, candidats obsolètes, dossiers remis en attente, décisions bloquées et rattachements ambigus.
- Le cas d'utilisation retrouve le rattachement canonique courant du Source Item. Il ne choisit jamais entre plusieurs opportunités source possibles ; ces dossiers demeurent READY. Si le rattachement a disparu ou si la source est désormais la cible elle-même, le candidat historique est explicitement superseded.
- L'évaluateur existant est relancé sur le MatchCandidate sauvegardé, avec son source_item_version et son opportunity_version exacts. Il relit les assertions versionnées existantes et vérifie que les snapshots sont encore courants ; aucun contenu externe n'est acquis.
- Les évaluations sont enregistrées dans l'historique append-only. Une preuve toujours insuffisante replace le dossier en WAITING_FOR_EVIDENCE ; une preuve décisive passe par la politique de décision et ne résout le dossier qu'après écriture de la décision. Une décision bloquée par CANNOT_LINK laisse le dossier READY et n'est jamais présentée comme une résolution.
- Le worker déclenche une page de réévaluation après le traitement outbox, uniquement à la suite d'une projection canonique réussie. L'orchestration n'est pas un scheduler autonome ; les dossiers READY ne sont drainés qu'à l'occasion d'un futur traitement de connecteur avec projection canonique valide.
- Aucune collecte complémentaire externe, activation de source, politique de budget, temporisation de retry ou migration de schéma n'est introduite.

### Vérifications ciblées

- Les tests du cas d'utilisation couvrent une nouvelle évaluation incertaine, une décision SAME décisive, la disparition du rattachement source, plusieurs rattachements ambigus, un blocage CANNOT_LINK et les bornes de lot.
- Les tests de persistance vérifient le filtre READY, le tri stable et la limite SQL. Le test du worker vérifie l'appel du cas d'utilisation après le réveil outbox, uniquement pour une projection canonique valide.
- Tests ciblés sur le cas d'utilisation, le worker de connecteurs et le repository : 65 réussis.
- Ruff lint et format : succès. Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Le contrôle qualité global sera relancé après cette tranche. Les tests exigeant une base PostgreSQL dédiée restent soumis à EVENTLINK_TEST_DATABASE_URL ; aucune base active n'est utilisée.


## 26 décembre 2026 — déclenchement indépendant des dossiers prêts

### Fonctionnalité ajoutée

- Ajout d'un acteur Dramatiq nommé reevaluate_ready_match_resolution_cases sur la queue source-connectors. Il ouvre uniquement les ressources PostgreSQL nécessaires au cas d'utilisation, utilise les assertions persistées et les versions de politique des extracteurs déjà supportées, et ferme toujours le moteur. Il ne construit pas de registre de sources, ne contacte aucun endpoint HTTP et propage les erreurs techniques pour permettre les retries bornés du broker.
- Le runner APScheduler peut maintenant envoyer périodiquement l'acteur. L'intervalle SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS reste optionnel (60 à 86 400 secondes) et désactivé par défaut ; la taille du lot SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT est bornée à 1–100 et vaut 50 par défaut.
- L'intervalle de réévaluation peut être activé même sans source connector configurée : le scheduler crée alors uniquement le job d'identité. Les jobs health/discovery existants restent inchangés pour les sources explicitement configurées.
- Le scheduler n'exécute aucun SQL : il publie un message. Le travail de base de données est exécuté dans le processus Dramatiq, avec isolation de boucle asyncio et fermeture du moteur à chaque livraison. Le déclenchement après projection canonique réussie reste également en place.
- Aucun intervalle n'est activé implicitement, aucune source n'est activée et aucune collecte externe n'est introduite.

### Vérifications ciblées

- Tests de configuration, scheduler et acteur : 24 réussis.
- Ruff lint/format : succès ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Le contrôle global sera relancé après l'intégration de cette tranche.


### Équité du dépilage READY et historique des reports

- Les dossiers qui ne peuvent pas être traités de façon décisive parce que le rattachement canonique est ambigu ou parce qu'une contrainte CANNOT_LINK bloque la décision restent READY, mais ne peuvent plus monopoliser la première page.
- Le domaine expose defer_reevaluation : il conserve le statut, le snapshot d'évaluation, la condition de reprise et les métadonnées d'ouverture/clôture ; seule la révision et updated_at avancent.
- Le repository relit le dossier sous verrou FOR UPDATE puis applique le compare-and-swap de révision et ajoute l'événement append-only reevaluation_deferred. Le tri par updated_at fait alors passer les dossiers reportés derrière les autres dossiers READY.
- La migration 0018_match_resolution_deferred_attempts étend uniquement la contrainte des types d'événements. Son downgrade remappe reevaluation_deferred en evidence_changed avant de restaurer la contrainte précédente.
- Les tests domaine, application et repository vérifient le statut/évaluation invariants, la révision de report et le verrou de ligne.
