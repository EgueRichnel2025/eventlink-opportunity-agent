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
- Suite complète : **471 tests réussis, aucun skip**. Couverture : **90,43 %** (seuil configuré : 85 %).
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
- Validation : 171 tests ciblés réussis ; Ruff lint complet OK ; formatage ciblé des fichiers modifiés OK ; Pyright complet à 0 erreur. `ruff format --check` global signale encore une mise en forme préexistante dans `migrations/versions/0006_source_discovery_cursors.py`, laissée intacte car hors périmètre.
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

## 27 décembre 2026 — validation PostgreSQL réelle et migration Alembic

### Défaut détecté et corrigé

- L'exécution réelle des migrations sur une base PostgreSQL neuve a révélé que alembic_version.version_num était créée en VARCHAR(32), alors que la révision 0016_match_resolution_evidence_wakeups contient 38 caractères. L'upgrade échouait avant que les tests d'intégration puissent commencer.
- La migration 0016 élargit maintenant la colonne à VARCHAR(128) avant qu'Alembic n'y inscrive cet identifiant. La largeur est conservée pour les révisions ultérieures 0017 à 0020. Un test PostgreSQL vérifie explicitement la largeur après upgrade head.
- Le script qualité vérifie aussi que le DDL offline contient cet ALTER COLUMN, afin que la régression soit détectée avant exécution sur serveur.

### Validation réalisée

- Base jetable eventlink_integration_test créée dans le conteneur PostgreSQL dédié aux tests ; elle est distincte de la base active eventlink et des bases de test préexistantes.
- Les 12 tests de tests/integration/persistence passent sur PostgreSQL 18.7, sans skip. Ils comprennent les tests de compare-and-swap des curseurs, de verrouillage concurrent des décisions, de budget d'acquisition partagé entre dossiers et de réservation de file avec SKIP LOCKED.
- La suite complète passe avec 987 tests réussis et aucun skip dans un environnement d'exécution isolé des variables propres au conteneur.
- Ruff lint : succès sur src, tests et migrations. Ruff format : src et tests sont déjà formatés (388 fichiers). Pyright strict : 0 erreur, 0 avertissement, 0 information. git diff --check : succès.
- Les services Compose n'ont pas été redémarrés. Les dépendances pytest temporaires installées dans le conteneur API pour exécuter les tests ont été retirées ensuite.

### État et limites

- La base active eventlink est restée intacte et se trouve toujours à 0010_application_fields. La base eventlink_integration_test est à 0020_match_resolution_acquisition_rotation après les tests.
- Une copie temporaire eventlink_upgrade_test de la base active (au départ à 0010_application_fields) a été restaurée depuis pg_dump puis migrée jusqu'à 0020. Les comptes avant/après sont identiques : 803 SourceItems, 803 opportunités canoniques, 36 117 candidats, 32 854 décisions et 3 autorisations. La colonne Alembic vaut bien 128 caractères et les quatre tables du nouveau workflow sont présentes. La base active est restée à 0010 ; la copie upgrade_test est conservée pour les vérifications runtime isolées ultérieures.
- Un smoke réel Grants.gov a été exécuté directement via le service worker sur eventlink_upgrade_test, en utilisant seulement la finalité déjà approuvée opportunity_discovery et une limite d'une fiche. Résultat : une publication existante actualisée ; sa version courante possède 12 assertions, un lien canonique et un événement de preuve traité (aucun événement en attente). La génération de candidats a renvoyé zéro candidat pour cette fiche : aucune nouvelle décision de matching n'est revendiquée. L'appel a contourné le broker et ne valide donc pas encore la livraison RabbitMQ/Dramatiq.
- Le registre copié montre que Grants.gov est APPROVED uniquement pour opportunity_discovery ; la finalité identity_resolution_evidence_acquisition n'est pas dans le périmètre approuvé. Brave Search demeure REVIEW_REQUIRED. Aucun de ces statuts ou scopes n'a été modifié.
- Les 12 tests PostgreSQL valident la persistance et la concurrence, mais ne constituent pas encore un smoke test métier complet des services API, RabbitMQ et Dramatiq sur l'ensemble du pipeline d'acquisition.
- La migration contrôlée de la base de développement, le smoke test runtime complet, l'évaluation de la qualité/couverture des sources, l'intégration EventLink et la préparation production restent à effectuer.
- Commit : 4542ef4 fix(migrations): widen Alembic revision column. Aucun push ni PR.


## 27 décembre 2026 — planifications d'identité exposées dans Docker Compose

### Défaut détecté et corrigé

- Les jobs de réévaluation READY et d'acquisition complémentaire existaient dans APScheduler, mais le service scheduler de Compose ne transmettait pas leurs variables SOURCE_AUTOMATION_MATCH_RESOLUTION_*. Les valeurs présentes dans .env n'avaient donc aucun effet dans ce déploiement.
- Compose transmet maintenant les deux intervalles optionnels, leurs limites de lot, ainsi que DISCOVERY_PURPOSE et MISFIRE_GRACE_SECONDS pour exposer l'ensemble des paramètres du scheduler.
- Les intervalles optionnels laissés vides par l'interpolation Compose sont désormais normalisés en None par SourceAutomationSettings au lieu de provoquer une erreur de validation Pydantic. Ils restent ainsi réellement désactivés par défaut.

### Tests et validation

- Deux tests couvrent les intervalles vides et l'activation simultanée des deux jobs depuis les variables d'environnement, avec les limites de lot attendues.
- Les 12 tests de test_source_connector_scheduler.py passent ; Ruff et Pyright passent sur les fichiers modifiés.
- docker compose --profile automation config --quiet réussit. L'inspection JSON de la configuration effective confirme la transmission des dix paramètres automation, les intervalles d'identité vides par défaut et les limites par défaut 50/10.
- Le script qualité vérifie la présence des variables d'identité et des paramètres scheduler dans compose.yaml.
- Aucun conteneur n'a été recréé/redémarré et aucune planification d'acquisition n'a été activée.

### Commits

- 6280829 fix(scheduler): accept blank optional intervals
- f1631b6 fix(compose): expose identity resolution schedules

Aucun push ni PR.


### Mise à jour de validation — configuration scheduler Docker Compose

- Le service scheduler Compose transmet désormais les dix paramètres de SourceAutomationSettings, y compris les intervalles optionnels de réévaluation READY et d'acquisition complémentaire.
- Les intervalles optionnels vides ou constitués d'espaces sont normalisés en valeur désactivée. Les intervalles explicitement configurés continuent d'être validés dans la plage 60–86 400 secondes.
- Les tests ciblés de configuration et de scheduler passent (22 tests après paramétrage des valeurs vides).
- La validation qualité globale passe : **978 tests réussis, 12 tests PostgreSQL ignorés**, couverture **87,73 %**, Ruff propre, Pyright strict à zéro erreur et migrations offline upgrade/downgrade générées.
- La suite complète a ensuite été exécutée avec la base PostgreSQL isolée : **990 tests réussis, aucun skip**. Les 12 tests d'intégration PostgreSQL et les 978 tests hors intégration sont ainsi tous validés ensemble.
- Commits supplémentaires : 6280829, f1631b6, 1c74ba8 et 548f051. Aucun push ni PR.


### Mise à jour de validation — garde-fous du runner autonome

- Trois tests couvrent le point d'entrée APScheduler : démarrage avec les deux jobs d'identité sans source, refus lorsque le registre est vide et qu'aucun job d'identité n'est activé, et fermeture du registre si les intervalles sont invalides.
- Le contrôle qualité global passe désormais avec **981 tests réussis, 12 tests PostgreSQL ignorés**, couverture **87,93 %**, Ruff propre (389 fichiers formatés) et Pyright strict à zéro erreur.
- La suite complète, exécutée ensuite sur PostgreSQL via le conteneur API et la base dédiée, passe avec **993 tests réussis, aucun skip**. Les 12 intégrations PostgreSQL sont donc incluses dans ce total.
- Les bases eventlink_integration_test et eventlink_upgrade_test restent à 0020 ; la base active eventlink reste à 0010. Les services Compose sont restés démarrés ; les outils et sources de test temporaires ont été retirés.
- Commit : 0740c64 test(scheduler): cover runner startup guards. Aucun push ni PR.


### Mise à jour de validation — arrêt gracieux du scheduler

- Deux tests paramétrés supplémentaires vérifient que le runner appelle scheduler.shutdown(wait=True) quand APScheduler est interrompu par KeyboardInterrupt ou SystemExit.
- Le contrôle qualité complet passe avec **983 tests réussis, 12 tests PostgreSQL ignorés**, couverture **87,96 %**, 389 fichiers formatés, Ruff propre et Pyright strict à zéro erreur.
- La suite complète avec PostgreSQL réel passe avec **995 tests réussis, aucun skip**.
- Commit : 20c5e88 test(scheduler): cover graceful runner shutdown. Aucun push ni PR.


## 27 décembre 2026 — enregistrement des acteurs et smoke RabbitMQ/Dramatiq réel

### Défauts détectés et corrigés

- L'acteur `acquire_waiting_match_resolution_evidence` était bien déclaré dans `actors.py` et envoyé par le scheduler, mais absent des imports du point d'entrée `messaging.worker`. Un worker neuf n'aurait donc pas enregistré cet acteur et n'aurait pas consommé les messages de collecte complémentaire. Le point d'entrée exporte maintenant les quatre acteurs déclarés.
- Le premier smoke RabbitMQ a révélé une course au démarrage entre les consommateurs Dramatiq et la création des files auxiliaires. Le consommateur `.DQ` pouvait recevoir `NOT_FOUND` avant que la file soit créée. Le worker déclare désormais explicitement `source-connectors` avec `ensure=True` avant le démarrage des threads ; RabbitMQ déclare alors la file principale, la file différée `.DQ` et la dead-letter `.XQ` en amont.
- Un test unitaire compare maintenant les acteurs exportés aux acteurs déclarés et vérifie la pré-déclaration de la queue avant que Dramatiq démarre ses consommateurs.

### Validation RabbitMQ réelle

- Construction d'une image Docker temporaire `eventlink-opportunity-agent:smoke` depuis le code local. L'image des services Compose n'a pas été remplacée.
- Création d'un vhost RabbitMQ dédié, d'un utilisateur AMQP temporaire et d'un compte PostgreSQL limité à la base clonée `eventlink_upgrade_test`. Les trois ressources temporaires sont supprimées par le script de smoke test.
- Un client distinct a publié `reevaluate_ready_match_resolution_cases(1)`. Un worker Dramatiq isolé (1 processus, 1 thread) a consommé la tâche et journalisé `Completed scheduled evidence-ready identity case re-evaluation`.
- Avant publication, les trois files `source-connectors`, `source-connectors.DQ` et `source-connectors.XQ` étaient déjà présentes. Après traitement : zéro message prêt et zéro message non acquitté. Aucun `CRITICAL`, `ERROR` ou traceback n'a été émis au démarrage ou pendant l'exécution.
- La tâche s'est connectée exclusivement à `eventlink_upgrade_test`, révision `0020_match_resolution_acquisition_rotation`. Ni la base active `eventlink` ni le worker Compose existant n'ont participé à ce test.

### Contrôles qualité

- `scripts/quality/check_all.sh` : 984 tests réussis, 12 tests PostgreSQL ignorés faute de `EVENTLINK_TEST_DATABASE_URL`, couverture 88,00 %.
- Ruff : aucun problème ; 390 fichiers déjà formatés. Pyright strict : 0 erreur, 0 avertissement, 0 information. Génération Alembic offline upgrade/downgrade réussie.
- Le smoke RabbitMQ réel complète ces tests par une validation de publication, consommation, exécution et acquittement via le vrai broker.

### État du déploiement et suites

- L'inspection a confirmé que les conteneurs Compose toujours actifs utilisent une image plus ancienne : leur `worker.py` ne connaît que les acteurs health/discovery. Ils ne chargent donc pas encore les acteurs d'identité développés dans le dépôt local.
- La base active `eventlink` reste à `0010_application_fields`, tandis que la copie de test `eventlink_upgrade_test` est à 0020. Aucun conteneur actif n'a été reconstruit ou recréé et aucune migration n'a été appliquée à la base active.
- Ne pas déployer le worker local actuel avant d'avoir organisé une sauvegarde vérifiée, la migration contrôlée de la base active jusqu'au schéma requis et le remplacement coordonné de l'image applicative. Les intervalles d'acquisition restent désactivés et la finalité d'acquisition complémentaire n'est toujours pas approuvée pour Grants.gov.

### Commits

- `0657459` fix(worker): register evidence acquisition actor
- `991a798` test(worker): guard scheduled actor registration
- `2447be2` fix(worker): predeclare auxiliary RabbitMQ queues
- `5e1089c` style(worker): sort worker test imports
- `1918522` fix(worker): annotate Dramatiq queue declaration
- `88e8df4` docs(deployment): describe worker queue startup

Aucun push ni PR.


### Smoke RabbitMQ reproductible et état des dossiers de résolution

- Le scénario validé a été encapsulé dans `scripts/development/smoke_rabbitmq_worker.sh`. Il reconstruit une image `:smoke` séparée, impose une cible PostgreSQL suffixée `_test`, refuse la base active et une copie contenant déjà des dossiers d'identité, puis génère un vhost et des comptes temporaires limités à la copie.
- Le script a été exécuté avec succès après son ajout : démarrage sans erreur, pré-déclaration des trois files, publication du message, exécution confirmée par le log métier et acquittement complet. Le worker, le vhost RabbitMQ, l'utilisateur AMQP et le rôle PostgreSQL sont ensuite supprimés.
- Vérification en lecture seule de `eventlink_upgrade_test` : 803 opportunités canoniques, 36 117 lignes dans `match_candidates`, 32 854 décisions historiques et 0 dossier dans `opportunity_match_resolution_cases` (donc 0 révision de cas et 0 tentative d'acquisition). Le smoke exécute donc bien le chemin broker/worker/DB, mais ne doit pas être présenté comme une décision réelle de fusion : aucun dossier n'était disponible à traiter.
- Le script refuse également de remplacer un conteneur préexistant portant son nom fixe. Il n'applique aucune migration et n'active aucune finalité source.

Commits complémentaires : `6061bc7`, `e2da9db` et `621ee47`. Aucun push ni PR.


## 27 décembre 2026 — smoke métier synthétique du cycle de rapprochement

### Parcours exercé sur PostgreSQL neuf

- Ajout de `scripts/development/smoke_matching_pipeline.py` et de son enveloppe shell `scripts/development/smoke_matching_pipeline.sh`. Le script crée une base neuve suffixée `_test`, applique toutes les migrations jusqu'à 0020, utilise un rôle PostgreSQL temporaire et supprime la base, le rôle et l'image de smoke à la sortie.
- Deux publications synthétiques avec le même titre, la même agence et deux identifiants Grants.gov officiels distincts sont créées par les repositories de production. Aucun appel réseau, aucune vraie source externe et aucune donnée historique clonée ne sont utilisés.
- Le vrai moteur de récupération génère un candidat.
- Sans assertions persistées, le premier évaluateur retourne `INSUFFICIENT_EVIDENCE`. L'évaluation est enregistrée et la synchronisation ouvre un dossier `WAITING_FOR_EVIDENCE`.
- L'extracteur déterministe Grants.gov produit les assertions de deux publications. Après persistance versionnée des preuves, le même candidat est évalué `DECISIVE_DISTINCT` sur les deux identifiants officiels différents.
- La décision DISTINCT, la contrainte durable `cannot-link` et la transition du dossier en `RESOLVED` sont enregistrées via les cas d'utilisation et repositories applicatifs.
- Contrôle SQL final : un candidat, deux évaluations, une décision, une contrainte et un dossier résolu. L'historique append-only contient exactement `opened / waiting_for_evidence`, puis `resolved / resolved`.

### Exécution et nettoyage

- `./scripts/development/smoke_matching_pipeline.sh` a réussi sur `eventlink_matching_smoke_test`, créé à neuf et migré à 0020.
- Résultat : candidat récupéré ; `INSUFFICIENT_EVIDENCE` ; dossier WAITING ; deux assertions persistées ; `DECISIVE_DISTINCT` ; décision `distinct_opportunity` ; contrainte `cannot-link` ; dossier `resolved`.
- Le script a supprimé la base temporaire, son rôle et l'image Docker. Vérification post-test : aucune base `eventlink_matching_smoke_test`, aucun rôle `eventlink_matching_smoke_*`, aucune image ou conteneur de smoke résiduel.
- Les services Compose sont restés actifs. La base active `eventlink` demeure à `0010_application_fields` et la copie `eventlink_upgrade_test` reste à `0020_match_resolution_acquisition_rotation`.

### Limites

- Ce smoke couvre le vrai moteur de récupération, l'évaluation par assertions, la persistance d'évaluations/décisions, le cycle de vie du dossier et l'audit. Il utilise des publications synthétiques et ne démontre pas encore que le pipeline de découverte Grants.gov autorisé produira assez de paires de qualité dans le contexte réel.
- La finalité `identity_resolution_evidence_acquisition` reste non approuvée pour Grants.gov ; aucune collecte complémentaire externe n'est activée.
- La base active et les services Compose ne doivent pas être migrés/recréés avant sauvegarde vérifiée, plan de reprise, et coordination du déploiement applicatif.

Commits : `8cc0892` (smoke métier), `59dc64a` (base synthétique isolée), `d375649` (documentation). Aucun push ni PR.


### Extension du smoke métier — outbox de preuves et worker READY

- Le smoke synthétique utilise maintenant les cas d'utilisation `ProcessMatchResolutionEvidenceChanges` et `ReevaluateReadyMatchResolutionCases` plutôt qu'une deuxième évaluation directe.
- Les deux publications synthétiques produisent deux événements d'outbox. Leur traitement réveille le même dossier pour chacune des deux observations ; le dossier apparaît une seule fois dans la sélection READY, avec deux révisions `evidence_changed` append-only.
- Le vrai worker applicatif READY relit les snapshots canoniques courants, reconstruit l'évaluateur à partir des assertions persistées, crée l'évaluation `DECISIVE_DISTINCT`, enregistre la décision et la contrainte `cannot-link`, puis clôt le dossier.
- La vérification finale contrôle sept éléments de persistance : le candidat, les deux évaluations, l'évaluation décisive, la décision DISTINCT, la contrainte active, le dossier résolu et les deux événements d'outbox traités. L'historique du dossier est exactement `opened`, `evidence_changed`, `evidence_changed`, `resolved`.
- Exécution réussie : 2 événements traités, 2 réveils pour le même dossier, 1 dossier READY traité, 1 dossier résolu, aucun blocage ni report. La base fraîche, le rôle PostgreSQL et l'image de smoke ont été supprimés ensuite.

Commits : `cc785e4` (outbox + worker READY) et `d7779ff` (documentation). Aucun push ni PR.


### Extension du smoke métier — conflits d'identité multi-publications

- Le second scénario synthétique crée une publication source et une opportunité canonique cible liée à deux publications distinctes. Chaque publication cible porte un identifiant officiel Grants.gov explicite différent ; le conflit apparaît donc entre sources liées au même snapshot canonique, et non dans un seul document.
- Le moteur de récupération trouve le candidat. Sans assertions, l'évaluation initiale est `INSUFFICIENT_EVIDENCE` et ouvre un dossier `WAITING_FOR_EVIDENCE`.
- Les trois lots d'assertions produisent trois événements d'outbox. Leur traitement ajoute trois révisions `evidence_changed` et rend le dossier disponible pour le worker READY.
- Le worker relit les deux publications du snapshot cible et retourne `INTERNAL_CONFLICT`. Le dossier revient à `WAITING_FOR_EVIDENCE` avec une révision `evidence_refreshed`.
- Contrôles PostgreSQL : une évaluation `internal_conflict`, zéro décision sur la paire, zéro contrainte `cannot-link` active, un dossier en attente et trois événements d'outbox traités. Historique exact : `opened`, trois `evidence_changed`, `evidence_refreshed`.
- Le scénario positif précédent continue de démontrer `DECISIVE_DISTINCT`, une décision persistée, une contrainte `cannot-link` et le statut `RESOLVED`. Les deux cas sont exécutés dans la même base éphémère neuve.
- Exécution réussie de `./scripts/development/smoke_matching_pipeline.sh` après extension. Le garde-fou temporel a aussi été vérifié : les événements synthétiques sont ordonnés dans le passé par rapport à l'horloge réelle du worker, sans artificiellement dater les écritures futures.
- La base, le rôle temporaire et l'image ont été supprimés ; aucune ressource temporaire ne reste. Les bases actives et clone de test, ainsi que les cinq services Compose, sont inchangés.

Commits : `9bae2e2` (scénario contradictoire) et `f186615` (documentation). Aucun push ni PR.


## 27 décembre 2026 — file de supervision des cas de rapprochement ouverts

- Ajout d'un contrat de requête et de résultat paginé pour la file ouverte. Le service vérifie `VIEW_MATCH_RESOLUTION_CASES` avant d'ouvrir l'unité de travail.
- Le repository PostgreSQL lit les seuls états `WAITING_FOR_EVIDENCE` et `READY_FOR_REEVALUATION`, ordonnés par `updated_at` puis `case_id`. La requête ne prend aucun verrou et ne déclenche aucune acquisition, réévaluation ni mutation. Le comptage couvre exactement les deux états.
- Ajout de `GET /api/v1/admin/match-resolution-cases/open`, avec authentification propriétaire, pagination bornée et réponse explicite contenant le cas, le candidat, l'évaluation et ses références de preuve. `GET .../waiting` conserve son périmètre historique WAITING uniquement.
- Le champ `resume_condition` est nullable dans le modèle de réponse commun : un cas READY n'attend plus de changement de preuve et peut donc ne plus porter cette condition.
- Le bootstrap installe un service de lecture dédié. En son absence, la dépendance échoue fermé en `503`; un acteur non propriétaire reçoit `403` et les paramètres hors limites sont rejetés en `422`.
- Vérifications ciblées : 3 tests du cas d'usage, 18 tests application/persistence combinés, 8 tests de routes API, puis 9 tests API + bootstrap. Le contrôle global `./scripts/quality/check_all.sh` réussit : lock de dépendances, Ruff, formatage (394 fichiers), Pyright (`0 errors, 0 warnings, 0 informations`), migrations Alembic upgrade/downgrade hors ligne jusqu'à 0020 et suite complète (`993 passed`, `12 skipped`, couverture `88.03%`). Les 12 tests ignorés nécessitent une base PostgreSQL de test dédiée via `EVENTLINK_TEST_DATABASE_URL`.

Commits : `cf9b1d0` (contrats), `7492435` (service et tests), `e6fb217` (repository PostgreSQL et tests), `1ef17c7` (route et schémas HTTP), `76dbd07` (bootstrap). Aucun push ni PR.


### Vérification PostgreSQL réelle de la file ouverte

- Extension du smoke isolé `smoke_matching_pipeline.sh` pour interroger `list_open_for_review` et `count_open_for_review` sur PostgreSQL neuf, au fil du vrai cycle métier.
- Vérification du cas initial `WAITING_FOR_EVIDENCE`, de son passage à `READY_FOR_REEVALUATION` après consommation de l'outbox, puis de sa disparition de la file après résolution DISTINCT.
- Le scénario multi-publications vérifie également la visibilité en READY avant le worker, puis en WAITING après le résultat `INTERNAL_CONFLICT`. Les compteurs doivent correspondre exactement à chaque étape.
- Résultat : smoke PostgreSQL réussi (code 0), base `eventlink_matching_smoke_test` migrée de zéro jusqu'à 0020, puis nettoyage automatique de la base, du rôle temporaire et de l'image.


## 27 décembre 2026 — consultation détaillée et audit d'un dossier de rapprochement

- Ajout d'un objet domaine immuable `OpportunityMatchResolutionCaseRevision` et d'un type d'événement explicite. Le modèle valide la cohérence événement/statut, l'état de reprise, les informations de clôture et le caractère timezone-aware de l'horodatage.
- Le repository ajoute la lecture par identifiant du dossier et de son évaluation courante, la lecture paginée oldest-first des révisions append-only et le comptage exact des événements.
- Le cas d'usage `GetMatchResolutionCaseDetail` vérifie `VIEW_MATCH_RESOLUTION_CASES` avant tout accès aux données. Il lit aussi les tentatives d'acquisition sans déclencher d'acquisition ni modifier le dossier. Le budget par cas a une valeur par défaut de 12 tentatives, configurable via la policy ; la réponse HTTP pagine indépendamment ces entrées par `attempt_limit` / `attempt_offset`.
- Ajout de `GET /api/v1/admin/match-resolution-cases/{case_id}`. La réponse comprend l'état courant, les références de preuve de l'évaluation, l'historique paginé et les métadonnées des tentatives ; elle n'expose ni les requêtes brutes ni le contenu récupéré. Un identifiant inconnu retourne `404`; limites HTTP hors bornes `422`; accès non propriétaire `403`; service absent `503`.
- Le contrat de résultat vérifie que le nombre de révisions persistées est exactement égal à la révision courante du cas. La pagination historique ne réduit pas le compteur total.
- Tests ciblés après intégration : 20 tests persistence, 3 tests service, 14 tests API/bootstrap puis 19 tests service/API incluant UUID invalide et page historique vide. Pyright strict et Ruff passent.
- Le smoke PostgreSQL éphémère vérifie la lecture du détail et des révisions en état initial, READY, résolu et conflit interne : séquences exactes de 1, 4 et 5 événements. Résultat réussi ; base, rôle et image temporaires supprimés.

Commits : `95de034` (entité domaine d'audit), `d3a330a` (contrats de détail), `10e693c` (port), `7455f2c` (repository), `6437c16` (cas d'usage), `c51ecdf` (schémas HTTP), `a219768` (dépendance API), `e2d5152` (intégrité du total de révisions), `a1072be` (route de détail), `5166cab` (bootstrap), `2cf9acf` (tests HTTP et pagination). Aucun push ni PR.

### Smoke de lecture d'audit

- Extension de `smoke_matching_pipeline.sh` : lecture PostgreSQL réelle de `get_by_id`, `list_revisions`, `count_revisions` et `list_for_case` sur les deux scénarios synthétiques.
- Les invariants contrôlent `opened`, deux `evidence_changed`, `resolved` pour le cas DISTINCT et `opened`, trois `evidence_changed`, `evidence_refreshed` pour le conflit multi-publications.
- Exécution réussie sur une base fraîche migrée à 0020. Aucune mutation de la base active ni collecte HTTP externe.

### Pagination indépendante des tentatives d'acquisition dans le détail

- Le repository `MatchResolutionAcquisitionAttemptRepository` expose désormais `list_for_case(case_id, limit, offset)` et `count_for_case(case_id)`. Le tri reste chronologique (`started_at`, `attempt_id`) et la requête est bornée à 100 éléments par page.
- `GetMatchResolutionCaseDetailQuery` accepte `attempt_limit` (1–100, défaut 100) et `attempt_offset` (0–10000, défaut 0), indépendamment des paramètres de pagination de l'historique.
- Le résultat applicatif valide le nombre total, la taille de page et l'appartenance de chaque tentative au dossier demandé. Le cas d'usage charge la page puis le total dans la même unité de travail en lecture seule.
- La réponse HTTP ajoute `acquisition_attempt_total_count`, `attempt_limit` et `attempt_offset`. Les tests valident les pages vides avec total non nul, les paramètres hors limites, le total inférieur à la page et les tentatives appartenant à un autre dossier.
- Le budget d'acquisition par dossier vaut 12 par défaut mais reste configurable via `MatchResolutionAcquisitionBudget`; le plafond HTTP de 100 ne dépend pas de ce budget.
- Tests ciblés de la dernière tranche : 48 réussis. Vérification globale `./scripts/quality/check_all.sh` : 1032 passed, 12 skipped, couverture 88.00 %, Ruff propre, Pyright strict (`0 errors, 0 warnings, 0 informations`) et migrations Alembic upgrade/downgrade hors ligne validées.
- Smoke PostgreSQL final réussi sur une base fraîche migrée jusqu'à 0020 : cycle DISTINCT résolu et conflit interne non résolu avec historiques exacts ; suppression automatique de la base, du rôle et de l'image temporaires.
- Commits de la dernière extension : `2edcb97` (contrats paginés), `5a5d5be` (service), `583435e` (API), `cdd13da` (documentation). Commits précédents de la persistance paginée : `b8907b7` et `4b01ed2`.


## 27 décembre 2026 — snapshots d'évaluation complets dans la timeline de rapprochement

- Le port `OpportunityMatchEvaluationRepository` expose `get_many_by_ids`. L'adaptateur PostgreSQL charge les évaluations en une requête `IN`, puis restaure strictement l'ordre des identifiants demandé et préserve les occurrences répétées. Une référence manquante produit une `PersistenceMappingError` explicite ; une liste vide ne déclenche aucune requête.
- Le cas d'usage détail charge les évaluations historiques dans la même unité de travail que les révisions, sans recalcul, mise à jour ou modification de l'évaluation courante.
- Le résultat applicatif associe chaque révision à exactement une évaluation, vérifie la correspondance d'identifiants, l'ordre croissant des révisions et l'identité de la paire de snapshots source/canonique. Un historique incomplet ou croisé est rejeté.
- L'API renvoie désormais chaque `history[].evaluation` avec le snapshot candidat, versions, méthodes et score de récupération, statut, résultat proposé, version de la politique, date, justification, nombre de publications comparées et références de preuve.
- Tests ciblés : 83 réussis, Ruff propre et Pyright strict à zéro erreur. Le smoke PostgreSQL éphémère vérifie les identifiants et contenus d'évaluation pour les parcours initial, READY, résolu et conflit interne.

Commits de cette tranche : `3017a15` (port d'accès par IDs), `520bdd7` (adaptateur batch), `87bc6c8` (tests persistence), `cd3afcc` (contrat de détail), `0c3ad21` (cas d'usage), `b76a686` (schémas API), `6d88566` (mapping route et tests API).

### Validation globale après ajout des snapshots historiques

- `./scripts/quality/check_all.sh` : 1039 tests passés, 12 tests PostgreSQL dédiés ignorés faute de `EVENTLINK_TEST_DATABASE_URL`, couverture 88.02 %.
- Ruff lint : propre ; Ruff format : 403 fichiers déjà formatés ; Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Alembic : génération SQL complète upgrade/downgrade validée jusqu'à 0020.
- `scripts/development/smoke_matching_pipeline.sh` : succès (code 0), historique détaillé des évaluations vérifié sur PostgreSQL temporaire ; base, rôle et image temporaires nettoyés.


## 27 décembre 2026 — traçabilité source des évaluations de rapprochement

- Le repository d'assertions expose list_assertions_by_ids : chargement groupé des identifiants exacts référencés dans la base d'une évaluation, rattachement des observations source_evidence, ordre d'identifiants conservé, doublons éliminés et références absentes rejetées explicitement.
- Le repository catalogue expose get_versions : lecture groupée des couples (source_item_id, version) et restitution dans l'ordre demandé. Le détail ne consulte jamais le pointeur de version courante pour reconstruire une preuve historique.
- L'unité de travail de rapprochement partage désormais la même session SQLAlchemy avec les repositories d'assertions et de publications. Le cas d'usage assemble l'évaluation courante et chaque évaluation historique avec ses assertions et leurs publications sources dans la même transaction en lecture seule.
- Le contrat applicatif MatchResolutionCaseAssertionDetail vérifie l'égalité exacte entre les identifiants/version de l'assertion et ceux de la publication. Le résultat vérifie également que les traces correspondent exactement aux IDs des bases courante et historiques.
- GET /api/v1/admin/match-resolution-cases/{case_id} renvoie current_assertions et history[].evaluation.assertions. Chaque assertion comprend la valeur, le champ, le statut explicite/inféré, le score de confiance, les versions d'extraction, la source exacte (titre, URL, connecteur, dates et fingerprint) et les observations (locator, valeur observée, citation et date de capture).
- Le contenu intégral normalisé, les payloads bruts du fournisseur et les références internes de stockage brut ne sont pas exposés. Une assertion ou une version source manquante déclenche une erreur d'intégrité au lieu de fournir une trace partielle.
- Tests ciblés ajoutés pour l'ordre de lecture, les références répétées, les observations exactes, les références manquantes, le rattachement à la source et le schéma HTTP. Validation globale finale après les garde-fous de traçabilité : 1048 tests réussis, 12 tests PostgreSQL dédiés ignorés, couverture 88,07 %, Ruff propre, Pyright strict sans erreur, DDL Alembic upgrade/downgrade validé.
- Le smoke PostgreSQL éphémère a ensuite été étendu pour appeler le cas d'usage complet de détail dans les deux scénarios réels du pipeline. Il vérifie l'alignement exact des IDs d'assertion avec chaque base d'évaluation, la récupération de la publication immuable attendue et le rattachement des observations à la bonne version : 2 traces courantes et 4 historiques pour le dossier résolu, puis 2 traces courantes et 4 historiques pour le dossier en conflit interne. Base, rôle et image temporaires supprimés automatiquement.
- Les tests PostgreSQL d'intégration autonomes restent conditionnés à EVENTLINK_TEST_DATABASE_URL pointant vers une base dédiée suffixée _test.



## 27 décembre 2026 — évaluations complètes des champs dans la trace de rapprochement

- Ajout du type domaine immuable SourceFieldAssessment, qui lie chaque outcome (EXPLICIT, INFERRED, MISSING, CONFLICTING) à son source_item_id, sa version de publication, ses versions analyzer/prompt/schema et son horodatage assessed_at. Les assertions contenues doivent appartenir exactement à ce lot.
- Le repository SqlAlchemySourceAssertionRepository.list_field_assessments_by_assertion_ids déduit les lots depuis les IDs de preuve, charge toutes leurs évaluations et toutes leurs assertions/evidence avec un nombre fixe de requêtes (quatre au maximum, hors liste vide). L'ordre des lots suit les références demandées ; les champs restent ordonnés par chemin. Les références d'assertion absentes échouent fermé.
- Le cas d'usage associe les évaluations de champs au snapshot courant et à chaque évaluation historique par la clé exacte du lot d'extraction. Les versions et résultats historiques ne sont pas remplacés par les valeurs d'une extraction plus récente.
- GET /api/v1/admin/match-resolution-cases/{case_id} expose current_field_assessments et history[].evaluation.field_assessments, avec chemin, statut, raison, IDs d'assertion, versions d'extraction, date d'évaluation et provenance de la publication immuable. Les champs MISSING restent visibles avec leur raison ; les conflits restent identifiables par les assertions divergentes.
- Aucun schéma SQL ni migration n'est nécessaire : les évaluations de champ étaient déjà persistées dans source_field_assessments. Aucun contenu brut du fournisseur ou document normalisé complet n'est ajouté à la réponse.
- Tests ajoutés pour l'intégrité du lot domaine, lecture groupée PostgreSQL, ordre, doublons, champs manquants, conflits, références absentes, contrat applicatif et réponse HTTP. Le smoke PostgreSQL éphémère contrôle désormais l'alignement des lots et les invariants MISSING/CONFLICTING sur les flux résolu et conflit interne.


## 27 décembre 2026 — console web de supervision des rapprochements

- Ajout d'une console statique sans framework ni dépendance externe, servie par FastAPI à /admin/match-resolution-cases/. Les ressources sont embarquées dans le package Python et donc incluses dans l'image API construite depuis backend/src.
- La file utilise GET /api/v1/admin/match-resolution-cases/open avec recherche locale, filtre par état, sélection d'un dossier, pagination et actualisation manuelle. Le détail consomme l'endpoint propriétaire existant en lecture seule.
- L'écran affiche les états de dossier et d'évaluation, la justification, les évaluations de champs et leur statut explicite/inféré/absent/contradictoire. Les assertions de chaque champ sont intégrées à la réponse, même lorsqu'elles ne sont pas citées dans la base de preuve de rapprochement ; leurs valeurs, confiances, règles d'inférence, observations et citations restent consultables. L'historique conserve les mêmes informations pour chaque snapshot.
- Le jeton Bearer est saisi dans un champ de type password, conservé uniquement dans l'état JavaScript de l'onglet et supprimé à la déconnexion. Aucun localStorage, cookie applicatif, paramètre d'URL ou appel de mutation n'est utilisé. Les erreurs d'autorisation réinitialisent la session.
- Les contenus dynamiques sont insérés via textContent et les liens de publication n'acceptent que HTTP/HTTPS, avec noopener noreferrer. La mise en page est responsive et distingue visuellement les champs manquants et contradictoires.
- Tests ajoutés pour le service statique page/JS/CSS et pour la réponse API qui inclut assertions et observations imbriquées au niveau de chaque champ. Le test de persistance exerce explicitement les deux valeurs d'un champ contradictoire.


## 27 décembre 2026 — connexion OIDC PKCE de la console propriétaire

- L'API expose `GET /api/v1/auth/owner-console-config` avec les seules coordonnées publiques du client (authorization URL, token URL, client ID et scopes). La réponse est `no-store` et ne révèle ni issuer, audience, JWKS ni secret client. Si OIDC n'est pas configuré, la route indique explicitement que le mode manuel reste disponible.
- La console démarre Authorization Code + PKCE S256, génère un `state` cryptographiquement aléatoire, conserve uniquement le `code_verifier` et le `state` transitoires dans `sessionStorage`, puis les supprime dès le retour. Le code de callback est retiré de l'URL avant tout appel réseau et la politique Referrer est `no-referrer`.
- L'échange utilise `application/x-www-form-urlencoded`, sans cookies ni secret client. Le jeton d'accès est gardé uniquement en mémoire JavaScript ; les appels à l'API restent Bearer et sont soumis à la validation JWT/JWKS et à l'identité propriétaire déjà en place. La déconnexion vide la session et les données affichées.
- Le mode de saisie manuelle du Bearer reste accessible uniquement si la configuration OAuth complète est absente. Aucun contrôle de mutation, renouvellement de jeton ou stockage durable n'est ajouté.
- Configuration ZITADEL requise : enregistrer l'URI exacte `http://127.0.0.1:8100/admin/match-resolution-cases/` comme redirect URI additionnelle et l'origine exacte `http://127.0.0.1:8100` dans Additional Origins (CORS). Les URLs de production doivent être ajoutées explicitement ; aucun wildcard n'est requis.
- Les tests vérifient l'état OIDC désactivé, l'exposition exclusive des paramètres publics, les en-têtes anti-cache, les éléments PKCE, l'absence de `localStorage` et la politique Referrer. Le flux OAuth réel reste à valider après enregistrement de l'URI et de l'origine dans la console ZITADEL.


## 27 décembre 2026 — refonte de la console et diagnostic de la file de rapprochement

- Refonte visuelle de la console de supervision : navigation latérale compacte, en-tête de supervision, indicateurs de file, panneau d'accès propriétaire discret, file de travail plus lisible, panneau d'analyse hiérarchisé et adaptation mobile. Aucun framework ni dépendance externe ajouté.
- Les indicateurs distinguent le total serveur (dossiers ouverts) des répartitions calculées parmi les résultats chargés ; l'interface ne présente pas ces répartitions comme des totaux globaux.
- Correction du retour de lecture : une erreur HTTP lors du chargement de la file ne peut plus être remplacée par un message vert de connexion réussie. Les compteurs affichent tiret tant que la lecture API n'a pas réussi ; un panneau d'erreur distinct conserve la session propriétaire si la seule lecture métier échoue.
- Diagnostic en lecture seule de la base active le 27 décembre : alembic_version = 0010_application_fields. Les tables opportunity_match_resolution_cases et opportunity_match_resolution_case_revisions ne sont pas présentes, alors que la branche de migrations de supervision commence à 0015 et converge jusqu'à 0020. La base contient 38 690 candidats, 35 322 décisions et 803 opportunités canoniques, mais les tables de file de revue ne sont pas encore installées.
- Aucune migration, écriture SQL ni modification de données n'a été exécutée sur la base active. La mise à niveau du schéma doit être décidée et planifiée séparément.


## 27 décembre 2026 — migration contrôlée de la base active vers Alembic 0020

- La base PostgreSQL `eventlink` a été vérifiée à `0010_application_fields`, puis mise à niveau avec le service ponctuel `docker compose run --rm --no-deps migrate`. Alembic a appliqué les deux branches issues des révisions `0011`, leur fusion `0017`, puis les révisions `0018`, `0019` et `0020` jusqu'à `0020_match_resolution_acquisition_rotation (head)`.
- Avant migration, une archive custom a été créée hors du dépôt : `/media/richnel/Richnel_disque/Backups/EventLink/eventlink-pre-0020-2026-12-27.dump` (7,9 Mo). SHA-256 : `633f11c4bfb5e333eb3a3d3fa593398bad51428004a66acc6883ca6a2314259f`.
- L'archive a été restaurée intégralement dans un conteneur PostgreSQL 18.7 isolé. La restauration a confirmé `0010_application_fields`, 38 690 candidats, 35 322 décisions et 803 opportunités canoniques, puis le conteneur temporaire a été supprimé.
- Après migration, `alembic_version` vaut `0020_match_resolution_acquisition_rotation`, `version_num` est `VARCHAR(128)` et les huit tables de revue/évaluation/acquisition attendues existent. Les volumes historiques restent 38 690 candidats, 35 322 décisions et 803 opportunités canoniques.
- Les tables `opportunity_match_evaluations`, `opportunity_match_resolution_cases` et `match_resolution_acquisition_attempts` sont encore vides. C'est cohérent avec le pipeline : les évaluations et dossiers sont créés lors du traitement d'une publication source et de ses candidats, pas par la migration. Aucun backfill des 38 690 candidats ni aucune acquisition externe n'a été lancé.
- Contrôles post-migration : migration `head` confirmée, API `/health/ready` répond `{"status":"ready"}`, PostgreSQL, RabbitMQ, API, worker et scheduler restent `running`. Aucun processus applicatif n'a été redémarré.
- Le nouvel artefact `eventlink-opportunity-agent:local` a été construit pour exécuter le service de migration. Le conteneur API déjà en cours conserve encore son image précédente ; le déploiement de la nouvelle interface/code API reste une opération séparée.


## 27 décembre 2026 — typographie de la console et préparation du backfill historique

- La console de rapprochement a été agrandie de manière cohérente : 72 déclarations de taille de texte relevées, plus aucune taille inférieure à 11 px, textes courants et preuves entre 12 et 15 px, boutons et champs portés à 42 px de hauteur, focus clavier visible et respect de `prefers-reduced-motion`.
- Le repository des candidats expose désormais une pagination keyset stable par UUID, bornée à 100 éléments, pour les travaux de maintenance. La pagination restitue le curseur `candidate_id` avec le candidat reconstruit et évite les offsets instables.
- Ajout du CLI `python -m opportunity_agent.maintenance.backfill_match_evaluations`. Le mode par défaut est en lecture seule ; `--apply` est nécessaire pour écrire. Les passes sont bornées (5 000 maximum par invocation, 100 maximum par page), reprenables via `--after-candidate-id`, fingerprint-idempotentes et utilisent les cas d'usage de matching existants.
- Le backfill ne contacte aucun connecteur et n'écrit aucune décision de rapprochement. Il persiste seulement les évaluations et synchronise les dossiers dont le statut est conflit, incertain ou preuve insuffisante. Les références source absentes ou multiples sont comptées comme ignorées.
- Tests ciblés : 51 réussis (maintenance CLI, repository matching et persistance). Le premier aperçu réel reste à faire avant toute écriture historique.


### Ajustement du parcours du backfill après le premier aperçu réel

- Le premier dry-run sur les 25 plus anciens UUID de candidat a produit 25 `stale_candidate`. Les tables sont restées inchangées : 0 évaluation, 0 dossier, et aucun changement du nombre de décisions pendant le test.
- Le CLI parcourt désormais les UUID les plus récents en premier par défaut, avec pagination descendante et curseur reprenable. `--oldest-first` permet de revenir explicitement au parcours chronologique initial.
- Aucun backfill en écriture n'a été lancé.

### Deuxième aperçu historique et déploiement typographique

- Aperçu en lecture seule des 250 candidats suivants, parcourus en UUID décroissant après le premier lot récent : 250 évalués, dont 246 `decisive_distinct` et 4 `stale_candidate`. Aucun conflit interne, aucune incertitude et aucune preuve insuffisante ; 0 dossier de revue ne serait ouvert par ce lot.
- Avant/après l'aperçu : `opportunity_match_evaluations` = 0, `opportunity_match_resolution_cases` = 0 et `opportunity_match_decisions` = 35 580 aux deux mesures. 0 écriture de décision et 0 requête vers des sources externes.
- L'API a été reconstruite puis seul le conteneur `api` a été recréé. Le nouveau CSS lisible est servi en HTTP 200 (22 336 octets) ; HTML et JS HTTP 200 ; OIDC activé, route propriétaire protégée (401 sans jeton). PostgreSQL, RabbitMQ, worker et scheduler sont restés en fonctionnement.


## 27 décembre 2026 — validation du pipeline réel et couverture historique complète

- Diagnostic du backfill en lecture seule sur 40 135 candidats, y compris 911 candidats apparus après la première frontière et 301 candidats générés plus tard. Résultat calculé : 10 640 `decisive_distinct` et 29 495 `stale_candidate`. Le dernier curseur ne laissait aucun candidat supplémentaire dans la plage observée. Aucun `--apply`, aucune évaluation insérée/réutilisée par le backfill, aucune décision écrite et aucun appel de source externe.
- Instantané actif : 803 publications source, 2 750 versions, 3 618 observations, 26 650 évaluations de champs, 26 385 assertions et preuves, 803 opportunités canoniques, 2 014 liens source-canoniques, 40 135 candidats, 1 355 évaluations persistées, 36 756 décisions persistées et aucun dossier de supervision ouvert.
- Le connecteur actif observé est `grants-gov-api-v1`. L'autorisation Grants.gov est APPROVED/ENABLED (version 3). Brave Search API et `zitadel-auth-check` restent REVIEW_REQUIRED.
- Trace métier vérifiée en PostgreSQL : Grants.gov « NEA Research Grants in the Arts, FY 2028 », identifiant externe 364364, version source 4. La version contient 12 assertions explicites, 12 preuves, 13 évaluations de champs, un lien canonique et six candidats sur des versions canoniques courantes. Les six candidats ont une évaluation `decisive_distinct` et des décisions `distinct_opportunity` persistées.
- Les 46 événements de changement de preuve avaient tous un `processed_at` renseigné (zéro en attente). L'événement de la version 4 de la publication NEA sélectionnée est lui aussi traité.
- `smoke_matching_pipeline.sh` réussit sur PostgreSQL éphémère : scénario DISTINCT résolu et scénario INTERNAL_CONFLICT maintenu en attente sans décision contradictoire. `smoke_rabbitmq_worker.sh` réussit sur le clone isolé `eventlink_upgrade_test` (révision 0020, zéro dossier préexistant) : worker Dramatiq prêt, message publié puis confirmé traité, queues principale/différée/dead-letter présentes. Le clone a conservé ses compteurs.
- `check_all.sh` : 1 064 tests réussis, 12 tests PostgreSQL dédiés ignorés faute d'URL. Les 12 tests PostgreSQL ont ensuite été exécutés séparément sur une nouvelle base `*_test` : 12 réussis. Total de ces deux exécutions : 1 076 tests réussis, aucun échec. Couverture du run global 87,61 %, Ruff propre, 408 fichiers formatés, Pyright strict sans erreur/avertissement/information et DDL Alembic upgrade/downgrade validé jusqu'à 0020.
- Toutes les ressources jetables des tests ont été supprimées. Le smoke RabbitMQ a révélé que son image `eventlink-opportunity-agent:smoke` n'était pas retirée par le trap ; l'image a été supprimée manuellement après le run et le trap a été corrigé pour les exécutions futures. L'API active restait `ready`.
- Les services applicatifs sont restés actifs pendant les diagnostics. Les compteurs persistés ont pu évoluer indépendamment du backfill ; les compteurs calculés par le dry-run ne doivent pas être confondus avec les évaluations écrites par les workers.

Rapport détaillé : `docs/development/live-pipeline-validation-2026-12-27.md`.

Commits : `30e5ad7` (nettoyage de l'image RabbitMQ smoke), `a19fd7a` (rapport de validation). Aucun push ni PR.


## 27 décembre 2026 — frontière stricte du contrat public du catalogue EventLink

- Les quatre schémas de réponse du catalogue Agent (preuve de classification, classification, fiche et page) refusent désormais les propriétés inconnues avec `extra="forbid"`, en cohérence avec les modèles publics stricts du consommateur EventLink.
- La route ne sérialise plus directement l'objet métier `OpportunityClassification`. Le mapper explicite `_classification_response` expose seulement les champs de classification prévus et réduit chaque preuve publique à `field` et `explanation`. Les références internes de provenance (publication, version, assertions et preuves) restent internes au domaine.
- La documentation `docs/integration/eventlink-current-contract.md` décrit désormais la forme observée du catalogue, les responsabilités de chaque dépôt, les limites de sécurité et les décisions à prendre avant la synchronisation asynchrone.
- Tests ciblés : 3 réussis sur les schémas catalogue ; la suite API complète compte 67 tests réussis. Elle vérifie le rejet des propriétés inattendues à chaque niveau, l'absence de fuite des références de provenance et la fermeture du schéma JSON/OpenAPI. Ruff lint et format : succès. Pyright strict : 0 erreur, 0 avertissement, 0 information.
- Limite runtime : cette tranche n'a pas reconstruit ni recréé le conteneur API actif. Le conteneur local peut donc encore servir l'image antérieure ; la nouvelle frontière doit être validée après une reconstruction/déploiement contrôlé et un appel HTTP réel au catalogue. Aucun service n'a été redémarré pendant ce travail.

- Garde-fou OpenAPI ajouté : le JSON Schema de `OpportunityCatalogPageResponse` et chacun de ses modèles imbriqués doivent déclarer `additionalProperties: false`, avec les quatre champs de page obligatoires attendus.

- Recontrôle global après ces changements : `scripts/quality/check_all.sh` termine avec **1 066 tests réussis et 12 tests PostgreSQL ignorés** faute d'URL dédiée ; couverture 87,61 %. Lock, Ruff, formatage (408 fichiers), Pyright strict (0 diagnostic) et génération DDL Alembic upgrade/downgrade jusqu'à 0020 passent.


## 27 décembre 2026 — déploiement API-only et vérification HTTP du catalogue

- Reconstruction de `eventlink-opportunity-agent:local` avec le code strict du catalogue, puis recréation du seul conteneur `api` via `docker compose up -d --no-deps --force-recreate api`. Aucun job `migrate` n'a été lancé.
- Le conteneur API est redevenu `healthy`. `GET /health/ready` répond HTTP 200.
- Requête réelle `GET /api/v1/opportunities?limit=2&offset=0` : HTTP 200, deux fiches. La page contient exactement `items`, `limit`, `offset`, `has_more` ; chaque fiche respecte les douze champs publics ; chaque preuve de classification ne contient que `field` et `explanation`.
- Les IDs et heures de démarrage Docker confirment que les conteneurs PostgreSQL, RabbitMQ, worker et scheduler n'ont pas été recréés. Ils continuent à tourner sur leur image précédente ; seul le conteneur API utilise la nouvelle image.
- Ajout de quatre tests HTTP isolés : accès avec droit de redistribution, refus sans permission, service non configuré et validation des limites de pagination. Tous réussissent ; la suite API complète compte maintenant 71 tests réussis.
- Pyright strict : 0 erreur, 0 avertissement, 0 information. Ruff et formatage du nouveau test : succès.
- Le déploiement n'est pas un test complet du proxy EventLink : l'authentification technique entre backends n'est toujours pas présente et le proxy EventLink exige encore un test avec un JWT utilisateur valide.

- Recontrôle global après ajout des tests HTTP catalogue : `scripts/quality/check_all.sh` termine avec **1 071 tests réussis et 12 tests PostgreSQL ignorés** faute d'URL dédiée ; couverture 87,82 %. Lock, Ruff, formatage (409 fichiers), Pyright strict (0 diagnostic) et génération DDL Alembic upgrade/downgrade jusqu'à 0020 passent. Les 12 tests PostgreSQL dédiés avaient réussi séparément sur une base jetable dans le contrôle du 27 décembre.


## 27 décembre 2026 — protection Bearer optionnelle du catalogue Agent

- Ajout de `OpportunityCatalogServiceAuthSettings`, qui lit `OPPORTUNITY_CATALOG_SERVICE_TOKEN` en `SecretStr`. Les valeurs vides désactivent le contrôle ; les valeurs non vides doivent compter 32–512 caractères ASCII sans espace.
- La route `GET /api/v1/opportunities` applique désormais `require_opportunity_catalog_service_token`. Lorsque le secret est configuré, un Bearer manquant ou incorrect reçoit HTTP 401 avant le cas d'usage et toute lecture du dépôt source. La comparaison utilise `secrets.compare_digest` sur les octets ASCII ; les entrées non ASCII sont rejetées proprement.
- Compose transmet cette variable au seul conteneur `api` ; `.env.example` la laisse vide. Le secret n'a pas été renseigné dans l'environnement actif et le conteneur API n'a pas été recréé pour cette tranche.
- Tests ajoutés pour le réglage désactivé, la valeur valide, les longueurs/valeurs invalides, la lecture de la variable d'environnement, la désactivation par valeur vide, le Bearer valide/manquant/incorrect, le rejet non ASCII et le refus fail-closed si le bootstrap d'authentification est absent.
- Vérification ciblée avant le dernier cas fail-closed : **118 tests** dans les suites API et configuration ; après ajout du cas, la suite de routes catalogue compte 8 tests réussis. Ruff propre ; Pyright strict sur les modules de production touchés : 0 erreur, 0 avertissement, 0 information.
- Limite d'intégration volontaire : les deux appels EventLink — proxy `GET /opportunities` et outil Akin `opportunity_catalog.list` — n'envoient pas encore de Bearer. Ne pas configurer `OPPORTUNITY_CATALOG_SERVICE_TOKEN` avant d'avoir implémenté et testé ces deux clients avec la même valeur secrète. Le dépôt EventLink est resté en lecture seule pendant cette tranche.

- Dernier contrôle qualité global après l'ajout de l'authentification de service optionnelle : `scripts/quality/check_all.sh` a terminé avec **1 081 tests réussis, 12 tests PostgreSQL ignorés** faute d'URL dédiée, couverture **87,88 %**, Ruff propre, 412 fichiers formatés, Pyright strict à 0 diagnostic et DDL Alembic upgrade/downgrade jusqu'à 0020.


### Déploiement du garde-fou Bearer en mode désactivé — 27 décembre 2026

- Vérification de la configuration Compose effective sans divulguer le secret : `OPPORTUNITY_CATALOG_SERVICE_TOKEN` est absent/vide (longueur 0).
- Reconstruction de l'image `eventlink-opportunity-agent:local`, puis `docker compose up -d --no-deps --force-recreate api`. Aucun job Alembic n'a été exécuté.
- Le conteneur API est redevenu `healthy`; `GET /health/ready` retourne HTTP 200 et `GET /api/v1/opportunities?limit=1&offset=0` retourne HTTP 200 sans Bearer. Le schéma OpenAPI déclare le mécanisme `OpportunityCatalogServiceBearer`.
- La configuration chargée dans le conteneur confirme `service_token_configured=false`, longueur 0. Le garde-fou est donc déployé mais volontairement inactif ; les consommateurs EventLink actuels restent compatibles.
- PostgreSQL, RabbitMQ, worker et scheduler n'ont pas été recréés. Ils continuent à utiliser leur image antérieure ; seule l'API a reçu cette nouvelle version.

- Durcissement supplémentaire : l'absence de la variable d'état `opportunity_catalog_service_token` (bootstrap non exécuté) ne désactive plus silencieusement l'authentification ; la route renvoie HTTP 503 avant tout accès au catalogue. Seul l'état explicitement initialisé à `None` signifie que le mode compatibilité est volontairement désactivé.
- Test dédié : un bootstrap de sécurité absent retourne 503 sans lecture de publications ; les 8 tests de routes catalogue passent après ce changement.

- Validation finale après ce durcissement : `./scripts/quality/check_all.sh` a réussi avec **1 082 tests**, 12 tests PostgreSQL dédiés ignorés faute d'URL, couverture **87,87 %**, Ruff propre, 412 fichiers formatés, Pyright strict à 0 diagnostic et DDL Alembic upgrade/downgrade jusqu'à 0020. La suite ciblée API/configuration compte 119 tests réussis ; la suite de routes catalogue compte 8 tests réussis.


### Redéploiement final après le garde-fou fail-closed — 27 décembre 2026

- Nouvelle reconstruction `docker compose build api`, puis recréation de `api` uniquement avec `docker compose up -d --no-deps --force-recreate api`. Aucun job de migration.
- Vérification effective dans Compose et dans le conteneur : le jeton est toujours vide (non configuré, longueur 0).
- Après redémarrage : `/health/ready` HTTP 200, catalogue sans Bearer HTTP 200 avec une fiche, schéma OpenAPI `OpportunityCatalogServiceBearer` présent ; le conteneur API est `healthy`.
- Identifiants et heures de démarrage : PostgreSQL, RabbitMQ, worker et scheduler ont conservé leurs conteneurs et leurs dates de démarrage du contrôle précédent. Seul le conteneur API a changé.
- Le fail-closed du bootstrap absent est couvert par les tests unitaires HTTP ; en production locale, le bootstrap est bien initialisé et le mode de compatibilité reste volontairement désactivé faute de secret partagé.


## 27 décembre 2026 — propagation du Bearer dans les deux consommateurs EventLink

- Le backend EventLink lit maintenant `OPPORTUNITY_AGENT_SERVICE_TOKEN` et centralise les en-têtes du client interne dans `app/services/opportunity_agent_client.py`.
- Le proxy `GET /opportunities` et l'outil Akin `opportunity_catalog.list` appellent le même helper. Lorsqu'un secret est fourni, les deux envoient `Authorization: Bearer <secret>` ; lorsqu'il est vide, ils préservent le mode de compatibilité sans Bearer.
- Tests ajoutés pour le helper et la propagation dans les deux consommateurs. Validation ciblée EventLink : 21 tests réussis, un avertissement tiers Starlette/AnyIO ; Ruff ciblé, formatage des nouveaux fichiers, compilation et `git diff --check` réussis.
- La collecte complète des tests EventLink n'a pas pu être terminée dans l'environnement Python temporaire hors ligne, car `edge_tts` était absent du cache de dépendances. Ce blocage ne touche pas les suites ciblées exécutées.
- Les deux paramètres de service ont été vérifiés sans divulguer leur contenu : ils restent vides dans les environnements actifs. Aucun secret réel n'a été généré ou écrit ; aucune API n'a été redémarrée pour l'activation.
- Documentation mise à jour : contrat d'intégration, guide Docker Compose, README backend EventLink et guide d'exécution Akin.
- Commits EventLink : `4df9707`, `67ffa86`, `ccdf91b`. Aucun push ni PR.


### Vérification complète du backend EventLink après réutilisation de son environnement Linux

- L'environnement normal `~/.venvs/eventlink-backend` contient `edge_tts`, contrairement à l'environnement temporaire hors ligne employé pour la première validation.
- Exécution de l'ensemble `backend/tests` avec autoload des plugins pytest désactivé et plugin asyncio activé : **30 tests réussis, 40 avertissements, aucun échec**, en 12,62 secondes.
- Les avertissements restants sont des dépréciations (Starlette/AnyIO, `datetime.utcnow()` dans python-jose et configuration de portée de boucle pytest-asyncio). Aucun de ces avertissements ne correspond à un échec de test.


## 27 décembre 2026 — connecteur officiel EU Funding & Tenders

- Reprise de la documentation des sources avant implementation. Le flux RSS européen ancien reste écarté ; le connecteur utilise désormais le Search API REST officiel de la Commission (`api.tech.ec.europa.eu/search-api/prod/rest/search?apiKey=SEDIA`). Un nouveau test réel borné depuis le PC a répondu HTTP 200 en moins de deux secondes après l'ancien constat de timeout du 24 décembre.
- La requête cible les types portail `1` (direct grant topics) et `8` (cascade funding), les états non clos `31094501` / `31094502`, la source `DATASOURCE=SEDIA`, et une seule langue d'index (`en` ou `fr`) afin d'éviter les doublons de traduction. Les types de marchés/external-action hors périmètre ne sont pas ajoutés à ce flux Akin.
- Le connecteur impose un endpoint HTTPS fixe, POST multipart avec chaque partie JSON typée, aucune redirection (y compris refus explicite des 3xx), 30 secondes maximum, réponse limitée à 5 Mio, pagination bornée, vérification du domaine officiel/identifiant du topic et détection de pagination bloquée. Le libellé de l'organisateur est conservé en assertion uniquement lorsque `caName` est présent. Les états 429, 401/403 et erreurs upstream sont transmis à la gouvernance opérationnelle.
- L'extracteur déterministe ne demande/persiste qu'une liste blanche de métadonnées courtes et crée des preuves JSON-pointer liées à la version exacte du SourceItem. Les conditions d'éligibilité, les bénéficiaires étudiants, les montants, le cofinancement et l'URL de candidature restent inconnus si l'API ne les fournit pas ; les pages officielles nécessitent la procédure séparée de revue et l'allowlist `ec.europa.eu`.
- Branchement effectué dans la configuration, le worker de projection/identité, les acteurs de réévaluation et le backfill. La variable Compose est facultative et `.env.example` laisse la source non configurée. Aucun identifiant de source ni autorisation n'a été créé ; l'API, le worker et le scheduler ne l'utilisent donc pas.
- Gouvernance prévue avant activation : `OFFICIAL_API / DISCOVER`, `STORE_CONTENT` et `ANALYZE_CONTENT` pour `application/json` et le but `opportunity_discovery`; `CHECK_HEALTH` seulement si les contrôles périodiques sont souhaités. La politique de réutilisation de la Commission est CC BY 4.0 pour les contenus détenus par l'UE sauf mention contraire ; droits tiers à vérifier séparément et attribution conservée.
- Tests créés pour le contrat multipart, langue FR/EN, filtres, pagination, endpoints non officiels, statuts de transport, assertions versionnées, absence d'inférences d'éligibilité, configuration fail-closed, projection canonique et branchement des workers. Les 18 premiers tests focaux ont passé ; une suite étendue de 121 tests a révélé des attentes obsolètes des mocks et la liste de types incorrecte dans un test, corrigées ensuite. Résultats finaux à inscrire après validation étendue et Pyright.
- Aucun appel de source n'a été lancé via le scheduler, aucune donnée n'a été écrite en base, aucun secret/API token payant, aucune migration ni redémarrage de service. Aucun push ni PR.


### Résultat final de validation EU Funding & Tenders — 27 décembre 2026

- Suite ciblée du connecteur, de l'extracteur, de la gouvernance, de la projection, des workers et du scheduler : **126 tests réussis**.
- `scripts/quality/check_all.sh` complet : **1 123 tests réussis, 12 tests PostgreSQL ignorés** faute de `EVENTLINK_TEST_DATABASE_URL` dédiée ; couverture globale **87,65 %**. Le seuil requis de 85 % est respecté.
- Dépendances verrouillées ; Ruff lint : succès ; formatage : 434 fichiers déjà conformes ; Pyright strict : **0 erreur, 0 avertissement, 0 information** ; génération DDL Alembic upgrade/downgrade jusqu'à la tête : succès.
- `docker compose config --quiet` et `git diff --check` : succès.
- Aucun test n'a écrit dans une base PostgreSQL active. Pas de migration, création de source, authorization approval, ingestion réelle, lancement de scheduler, redémarrage de service, push ou PR.


## 27 décembre 2026 — activation opérationnelle EU Funding & Tenders

- Le propriétaire a enregistré puis approuvé la source `01a2b801-67ad-7476-8a49-deb5da6da4ac` (révision de gouvernance 2) avec trois scopes exacts : `OFFICIAL_API / DISCOVER`, `STORE_CONTENT` et `ANALYZE_CONTENT`, tous pour `application/json` et `opportunity_discovery`. Aucun scope de diffusion (`REDISTRIBUTE_CONTENT`) ni de récupération de page officielle n'a été accordé.
- Le `.env` local ignoré référence la source avec 25 résultats maximum par découverte et 15 secondes de timeout. `docker compose config --quiet` réussit. L'image a été reconstruite, puis seuls `api`, `worker` et `scheduler` ont été recréés ; PostgreSQL, RabbitMQ et le service de migration n'ont pas été redémarrés.
- Le worker charge maintenant EU Funding & Tenders et Grants.gov ; le scheduler a créé les tâches health/discovery pour les deux sources. L'API EU répond HTTP 200 et l'état opérationnel persistant de la source est `ENABLED` (`eu-funding-tenders-api-v1`, version 2).
- Première page collectée : 25 source items et 25 versions ; 425 évaluations de champs (250 explicites, 175 manquantes, aucune conflictuelle) ; 250 assertions explicites avec 250 preuves liées ; 25 opportunités canoniques reliées, toutes en statut `CANDIDATE`. Le curseur a été avancé après le pipeline d'extraction et de récupération des candidats de rapprochement. Aucune assertion d'éligibilité, d'éligibilité étudiante, de montant ou de financement n'a été créée.
- Limite de diffusion identifiée : `bootstrap/opportunity_catalog.py` ne câble actuellement le catalogue `GET /api/v1/opportunities` que sur `settings.grants_gov`; le cas d'usage de lecture exige en outre `REDISTRIBUTE_CONTENT`. L'approbation EU actuelle ne comprend pas ce scope. Une intégration catalogue multi-source et une décision explicite du propriétaire seront nécessaires avant toute exposition à Akin/EventLink. Le contrôle de ce endpoint sans Bearer n'est pas un test de diffusion : l'authentification de service est configurée et protège la route.
- `ec.europa.eu` n'a pas été ajouté à une allowlist de revue officielle ; aucun GET de page Topic n'a été lancé et aucun jugement d'éligibilité ou de financement n'est inféré. Voir `docs/source-governance/2026-12-27-eu-funding-tenders-activation.md` pour le relevé opérationnel détaillé.


## 27 décembre 2026 — catalogue multi-source (implémenté et validé localement)

- Extension du contrat de lecture interne à un tuple d'identifiants de sources configurées. La configuration du catalogue inclut uniquement les connecteurs API officiels JSON Grants.gov et EU Funding & Tenders ; les flux RSS sont exclus, car leur méthode et leur MIME ne correspondent pas à la politique de lecture `OFFICIAL_API / application/json`.
- Le cas d'usage vérifie `REDISTRIBUTE_CONTENT / application/json / opportunity_discovery` indépendamment pour chaque source. Les sources non autorisées sont exclues de la requête SQL ; une source interdite ne bloque pas les autres. Si aucune source ne possède ce droit, le comportement HTTP 403 existant est préservé et aucune ligne de publication n'est lue.
- Le dépôt ajoute une requête multi-source avec tri global stable et pagination globale. Le contrat HTTP, les champs EventLink/Akin et la pagination publique restent inchangés.
- L'attribution publique provient désormais de `required_attribution` dans les métadonnées propres à chaque fiche. Un avis manquant provoque un refus fermé plutôt que l'utilisation accidentelle du texte Grants.gov pour une autre source.
- Tests ajoutés pour l'exclusion des sources sans droit de diffusion, le refus si toutes les sources sont interdites, les identifiants uniques/non vides, la provenance d'attribution et la liste des seuls connecteurs API éligibles.
- L'EU Funding & Tenders n'a toujours pas `REDISTRIBUTE_CONTENT` ; aucune modification de gouvernance n'a été faite. Cette tranche n'active donc pas sa diffusion. L'API active n'a volontairement pas été redéployée ; la nouvelle lecture multi-source reste dans les commits locaux.
- Validation finale : 62 tests ciblés passés ; Ruff lint/format réussis sur les fichiers modifiés ; Pyright strict backend à 0 erreur, 0 avertissement et 0 information ; `git diff --check` réussi. Aucun rebuild ni redémarrage de l'API n'a été effectué.
- Détail de conception : `docs/integration/multi-source-catalog.md`.


## 27 décembre 2026 — noyau du Validation Engine (assessment de preuves v1)

- Ajout d'un statut de validation distinct du cycle de vie canonique et d'un résultat immuable versionné par opportunité, avec résultats par champ et références exactes aux Source Items, assertions et preuves.
- Première politique déterministe : `UNVERIFIED` sans preuve requise, `PARTIALLY_VERIFIED` si la couverture reste incomplète, `REVIEW_REQUIRED` si un champ critique est absent/inféré/non officiel ou si un conflit non critique subsiste, `CONFLICTING` en cas de conflit critique, `VERIFIED` uniquement si chaque champ requis dispose d'une assertion explicite soutenue par un Source Item explicitement désigné comme autoritaire par l'appelant.
- Les champs requis/critiques et les IDs de sources autoritaires restent des entrées explicites : aucune autorité n'est déduite d'un hostname ou d'un statut de gouvernance APPROVED. Le moteur ne classe pas la fraîcheur et n'arbitre pas les versions historiques.
- Tranche limitée au domaine et aux tests unitaires ; aucune persistance, intégration worker/API, transition canonique, diffusion, migration ou redémarrage de service. L'EU reste CANDIDATE sans droit de récupération de page officielle ni de diffusion.
- Détails et limites : `docs/development/opportunity-evidence-assessment-v1.md`.


## 27 décembre 2026 — persistance du Validation Engine et autorité par champ

- Ajout du rule set immuable OpportunityValidationRuleSet : catégorie, version, champs requis et champs critiques. Aucune liste de champs par catégorie n'est activée sans décision explicite ; les profils de production restent à approuver.
- Correction de la notion d'autorité : elle est maintenant fournie par champ (authoritative_source_item_ids_by_field), jamais globalement. Une source désignée pour le titre n'est pas automatiquement autoritaire pour la date limite, l'éligibilité ou le financement.
- L'assessment enregistre désormais la catégorie/version du rule set et la version de la politique. Le dépôt SQLAlchemy persiste un snapshot JSONB append-only, rattaché par clé étrangère à la version canonique exacte, avec index d'historique et de statut.
- Ajout du port/repository, de son branchement dans le Catalog Unit of Work et du cas d'utilisation PersistOpportunityValidationAssessment. Avant écriture, celui-ci vérifie le statut de la catégorie, les liens canonique-source de la version évaluée, les versions de publications, les assertions et les preuves persistées, ainsi que la cohérence de l'autorité déclarée pour chaque champ.
- Migration Alembic 0021_opportunity_validation_assessments ajoutée et rendue en SQL hors ligne ; elle était la tête après ce jalon. La migration n'a pas été appliquée à la base active. Aucun service n'a été redémarré.
- Validation ciblée : 66 tests réussis dans les domaines validation, application, persistance et repository catalogue ; Ruff/formatage réussis sur les fichiers touchés. Le contrôle Pyright strict complet est à confirmer avant clôture.
- Aucune intégration au worker/API, aucun changement de statut canonique, aucune publication ni évolution des permissions des sources. Les opportunités EU Funding & Tenders restent CANDIDATE.
- Détail : docs/development/opportunity-evidence-assessment-v1.md.


## 27 décembre 2026 — autorité de source déclarée par champ dans le registre

- Le registre de gouvernance peut désormais stocker des grants d'autorité facultatifs et versionnés, séparés des permissions techniques d'accès et des hôtes autorisés. Chaque déclaration porte une catégorie, un chemin de champ, une base d'autorité directe (OFFICIAL_ORGANIZER_OR_PROGRAM ou RESPONSIBLE_INSTITUTION) et une référence documentaire HTTPS.
- Les déclarations sont persistées dans source_authorization_versions.authoritative_fields, tableau JSONB vide par défaut pour toutes les anciennes révisions. Migration Alembic 0022_source_field_authority_grants, en aval de 0021 ; aucune modification rétroactive des autorisations existantes.
- L'API admin réservée au propriétaire accepte authoritative_fields lors d'une nouvelle approbation et renvoie ces déclarations dans les réponses de registre et d'historique. La suspension/revue conserve la déclaration dans l'historique, mais la politique ne l'utilise que lorsque l'état courant est APPROVED.
- SourceFieldAuthorityPolicy exige le statut courant APPROVED, une revue déjà effective à la date de l'assessment, une échéance de revue non dépassée et une égalité exacte catégorie/champ. L'évaluation ne transfère jamais l'autorité d'une assertion inférée vers l'assertion explicite d'une autre source.
- PersistOpportunityValidationAssessment déduit l'autorité du registre courant et relit les révisions sous verrou au cours de la transaction d'écriture. Le flag has_authoritative_explicit_evidence doit correspondre à une déclaration valide sur un fournisseur qui a réellement apporté une assertion explicite du champ.
- Tests ajoutés pour les grants manquants, mauvais champ/catégorie, source suspendue, revue échue ou future, sérialisation JSONB stricte, route HTTP, historique, et séparation assertion explicite/inférée. Suite consolidée de gouvernance/validation : 291 tests réussis sans avertissement.
- Aucun grant n'a été ajouté aux sources réelles Grants.gov ou EU Funding & Tenders. Aucune permission d'accès, allowlist, REDISTRIBUTE_CONTENT, ou PUBLIC_WEB_PAGE n'a été modifiée. EU demeure CANDIDATE. Aucun worker/API branché, aucune migration active appliquée, aucun service redémarré.
- Détail : docs/development/opportunity-evidence-assessment-v1.md.


## 27 décembre 2026 — proposition de taxonomie pour les profils de validation

- Inspection de `docs/CONCEPTION_AGENT.md` §5.11 et du flux de projection réel : `OpportunityRelevancePolicy.classify()` produit actuellement huit types ; `ProjectSourceItemOpportunity` transmet directement `opportunity_type` à `CanonicalOpportunity.category`, qui reste une chaîne libre.
- Distinction documentée entre type détecté, catégorie canonique, facettes transversales (audience/pertinence/éligibilité/financement) et profil de validation versionné.
- Inventaire des types actuellement émis, des catégories prévues par la conception mais non émises par le classifieur, et des chemins de faits déjà rencontrés dans le code/tests. Les exemples `grant` présents dans certaines fixtures ne sont pas présentés comme une sortie effective du classifieur.
- Création de `docs/development/opportunity-validation-taxonomy-proposal-v1.md`, explicitement `PROPOSITION / NON APPROUVÉE / NON ACTIVÉE`. Les profils candidats, champs requis/critiques, cycle de vie de registre et critères d'approbation restent à décider. `other_funding` et `unclassified` ne reçoivent pas de profil automatique dans cette proposition.
- `docs/development/opportunity-evidence-assessment-v1.md` renvoie maintenant vers cette proposition et précise le vocabulaire effectivement émis.
- Tranche documentaire uniquement : aucune taxonomie imposée au domaine, aucun profil créé ou approuvé, aucun changement de données, migration, permission de source, worker, API, scheduler ou statut de publication. Pas de test applicatif requis pour ces seules modifications Markdown ; `git diff --check` est exécuté avant commit.
- Commit de la proposition : `ede52cc`. Aucun push ni PR.


### Cycle de vie de domaine des profils de validation — 27 décembre 2026

- Ajout de `OpportunityValidationProfileRevision` et `OpportunityValidationProfileStatus` avec les états `DRAFT`, `IN_REVIEW`, `APPROVED` et `RETIRED`. La création produit uniquement un brouillon ; les transitions de soumission, approbation et retrait appendent une révision immuable. L'approbation exige un état `IN_REVIEW` et un horodatage avec fuseau ; le retrait conserve l'horodatage de l'approbation initiale.
- Les identités de profil et les rule sets restent immuables dans cette première tranche : changer les règles nécessite une nouvelle identité/version. Les transitions interdites, les dates hors ordre, les contextes mal formés et les états d'approbation incohérents sont rejetés.
- Tests du domaine validation : **29 réussis**. Ruff lint/format : succès. Pyright strict sur le domaine validation : **0 erreur, 0 avertissement, 0 information**.
- Périmètre limité au domaine : aucune table/repository, migration, route API, configuration propriétaire, intégration assessment/worker ou sélection opérationnelle n'a été ajoutée. Le registre demeure inexistant et aucun profil n'est approuvé/activé.


## 27 décembre 2026 — persistance du registre versionné des profils de validation

- Ajout des modèles SQLAlchemy `OpportunityValidationProfileModel` et `OpportunityValidationProfileRevisionModel` : identité catégorie/contexte/version stable, pointeur de révision courante, historique append-only, champs requis/critiques JSONB et preuves de revue/audit.
- Ajout de la migration `0023_opportunity_validation_profiles`, après 0022. Elle crée les deux tables sans semer de profils, ajoute une FK différée vers la révision courante, et interdit deux profils actuellement `APPROVED` pour la même catégorie/contexte via index unique partiel. Le schéma impose aussi les catégories/contextes normalisés, les tableaux de chemins et le sous-ensemble critical ⊆ required.
- Ajout du port `OpportunityValidationProfileRepository`, du repository SQLAlchemy et de son exposition dans `CatalogUnitOfWork`. Les lectures distinguent courant/historique et ne sélectionnent que le profil courant `APPROVED` dont l'horodatage d'approbation est antérieur ou égal à l'évaluation. Les écritures initiales acceptent seulement revision 1 `DRAFT` ; les changements verrouillent l'agrégat, vérifient la révision attendue, le statut de transition et l'immuabilité des règles/contexte. Les conflits d'intégrité sont traduits en conflit de profil.
- Tests ciblés du domaine validation, repository de profil, UOW, assessments et gouvernance source : **114 réussis**. Ruff lint/format sur les chemins modifiés : succès. Pyright strict avec la configuration du projet (`cd backend && .venv/bin/pyright`) : **0 erreur, 0 avertissement, 0 information**.
- Génération Alembic hors ligne réussie ; `0023_opportunity_validation_profiles` est la tête unique. SQL généré inspecté dans `/tmp/eventlink-validation-profiles-0023-final.sql`. Aucune migration appliquée à la base active.
- Aucun profil n'a été inséré ou approuvé. À la clôture du seul lot persistence, pas encore de route d'administration ni de liaison au use case d'assessment. Aucun worker, scheduler, transition canonique ou publication n'est connecté. Aucun service redémarré, aucune donnée active modifiée.


## 27 décembre 2026 — workflows applicatifs et API propriétaire des profils

- Ajout des commandes/results et du service `ManageOpportunityValidationProfiles` : création DRAFT, soumission IN_REVIEW, approbation après revue, remplacement atomique d'un ancien profil approuvé de même catégorie/contexte, et retrait. Les décisions sont auditées par l'acteur authentifié ; les droits MANAGE, APPROVE et VIEW sont séparés.
- Ajout des cas d'utilisation de lecture du registre courant et de l'historique append-only. Ils exigent le propriétaire avant d'ouvrir la transaction.
- Ajout des schémas HTTP stricts, dépendances fail-closed, routes admin et intégration au bootstrap source-governance : GET paginé, GET historique, POST DRAFT, POST submit-for-review, POST approve et POST retire. Les réponses contiennent la règle immuable et ses métadonnées d'audit. L'endpoint crée uniquement des brouillons ; rien n'est préchargé.
- L'approbation remplace un éventuel profil actif dans la même transaction du Catalog Unit of Work ; l'index SQL unique partiel protège aussi contre les approbations concurrentes. Les routes traduisent les refus propriétaires en 403, les absences en 404, les conflits de versions en 409 et les invariants en 422.
- Tests additionnels application/API/bootstrap : 18 tests au total sur les workflows et les contrats HTTP ; consolidation domaine + application + persistance + API + bootstrap : **132 tests réussis**. Ruff lint backend global : succès ; les 23 fichiers changés sont formatés. Pyright strict du backend : **0 erreur, 0 avertissement, 0 information**.
- Migration 0023 reste la tête Alembic et n'a été générée qu'en SQL hors ligne. Aucun profil créé dans la base active. Le use case d'assessment n'est pas encore contraint à résoudre la révision approuvée du registre ; pas de worker, scheduler, endpoint de statut d'assessment, statut canonique ou publication relié. Aucune migration active, aucun service redémarré, aucune donnée active modifiée. Aucun push ni PR.


## 27 décembre 2026 — liaison des assessments à la révision exacte d'un profil approuvé

- OpportunityValidationAssessment porte désormais un lien atomique (ID, numéro de révision, contexte) vers le profil exact. Le domaine rejette les liaisons partielles, les identifiants/révisions invalides et les clés de contexte non normalisées. Les anciens snapshots sans lien restent valides à la lecture.
- OpportunityValidationPolicy.evaluate() accepte une révision de profil approuvée, vérifie le statut, la date d'approbation et l'égalité exacte du OpportunityValidationRuleSet, puis copie le lien dans le snapshot évalué.
- OpportunityValidationProfileRepository.get_approved_version() résout l'intervalle d'effet d'une révision historique : APPROVED, revue et enregistrement antérieurs ou égaux à l'évaluation, et aucune révision ultérieure déjà entrée en vigueur. La lecture verrouillable de l'agrégat sérialise cette vérification avec une transition concurrente de retrait.
- PersistOpportunityValidationAssessment refuse désormais toute nouvelle persistance sans profil. Il charge l'ID/révision/contexte exacts dans la transaction finale, vérifie catégorie/version/contexte, couverture de tous les champs requis et indicateurs required/critical de chaque champ, puis continue les contrôles existants de provenance canonique, source-item, assertion, evidence et autorité par champ.
- Les modèles SQL ajoutent les colonnes de liaison nullable pour compatibilité historique, une FK composite vers la révision exacte et une contrainte qui n'autorise que les trois colonnes toutes nulles (legacy) ou toutes renseignées avec révision positive. Le repository refuse tout nouvel append non lié. Migration 0024_bind_validation_assessments_to_profiles, après 0023.
- Tests combinés domaine, use cases, profil, persistance, API/bootstrap et gouvernance : **154 réussis**. Ruff lint global backend : succès ; 12 fichiers Python concernés passés au format check ; Pyright strict : **0 erreur, 0 avertissement, 0 information**.
- Génération Alembic hors ligne : 0024_bind_validation_assessments_to_profiles est la tête unique ; le DDL vérifié porte la FK composite et la contrainte legacy-compatible. La migration n'a pas été appliquée à la base active.
- Aucun profil initial créé ou approuvé, aucun grant d'autorité ajouté aux sources, aucun worker/scheduler/endpoint de statut d'assessment/publication relié. Aucun service redémarré, aucun déploiement, aucune donnée live modifiée. Aucun push ni PR.


## 27 décembre 2026 — analyse de la frontière d'intégration au pipeline de collecte

- Vérification du flux actif dans SourceConnectorTaskService._extract_source_item_assertions(): extraction et persistance du lot d'assertions, projection canonique immédiate, puis traitement des événements ProcessMatchResolutionEvidenceChanges. Le curseur de découverte avance seulement après l'ensemble de ce post-traitement.
- ProjectSourceItemOpportunity charge les assertions exactes de la version Source Item, classe le titre/métadonnées, puis crée ou révise CanonicalOpportunity dans une transaction. En cas de nouvelle Source Item, list_current_for_source_item() n'est pas une déduplication cross-Source-Item ; le traitement des événements de rapprochement intervient après la projection.
- Écart avec CONCEPTION_AGENT.md §5.11 : le moteur cible doit évaluer chaque Source Item et produire une décision de validation/déduplication avant que l'Opportunity Engine crée ou révise un objet canonique. OpportunityValidationAssessment, qui porte une FK CanonicalOpportunity/version, ne peut pas être l'agrégat de validation pré-canonique ; il reste un snapshot/audit post-projection.
- Création de docs/development/validation-engine-pipeline-integration-v1.md : séquence cible, identité proposée de SourceItemValidationAssessment, règles no-profile/retry/cursor/idempotency, transition par étapes et limites explicites.
- Aucun code worker/projection modifié. Aucun profil seedé ou approuvé. Migrations 0023/0024 offline-only, aucune donnée live ni service touché. Le prochain lot recommandé est Stage A : agrégat de validation Source Item indépendant de CanonicalOpportunity.


## 27 décembre 2026 — Stage A : assessment de validation indépendant par Source Item

- Ajout de SourceItemValidationAssessment, un snapshot immuable pré-canonique indépendant de CanonicalOpportunity. Il référence la version Source Item exacte, son source_id, la catégorie candidate/le contexte, les versions analyzer/prompt/schema, la version de gouvernance source, le profil approuvé exact (ID/révision/version), les sorties par champ, les références d'assertions/preuves, les motifs stables, l'horodatage et une clé SHA-256 déterministe.
- Ajout des résultats ACCEPTED_FOR_DEDUPLICATION, NEEDS_REVIEW, INSUFFICIENT_EVIDENCE et NO_APPROVED_PROFILE. Aucun état REJECTED n'est inventé tant que les rule sets ne portent pas de règles de disqualification explicites. L'acceptation exige une preuve explicite et autorisée pour chaque champ requis et l'absence de conflit ; un champ critique incomplet/non explicite/non autorisé et tout conflit déclenchent la revue.
- Ajout de SourceItemValidationPolicy, qui réutilise publiquement l'agrégation de preuves par champ partagée avec OpportunityValidationPolicy. La clé d'évaluation inclut la source, la version de contenu, le lot d'extraction, la gouvernance, le profil et les chemins de champs effectivement autorisés ; une expiration d'autorité change donc l'identité du résultat même si le numéro de révision de gouvernance n'a pas changé.
- Ajout de EvaluateSourceItemValidation et de sa commande/résultat. Le use case exécute dans un même Catalog Unit of Work : lecture verrouillée de la version courante du Source Item, récupération du lot d'extraction exact, lecture sous verrou de l'autorisation source et du profil approuvé effectif, calcul de l'autorité explicite par champ, puis append-or-get du résultat idempotent.
- En l'absence de profil approuvé, le use case persiste NO_APPROVED_PROFILE comme état durable non accepté ; il ne fabrique ni résultats par champ ni autorité. Un lot d'extraction absent reste une erreur d'ordre/persistance et n'est pas transformé en décision artificielle. La même clé de retry renvoie le résultat existant ; une différence de payload sous la même clé provoque un conflit.
- Ajout du repository SQLAlchemy append-only et du port : verrou advisory PostgreSQL par clé, index unique, historique par Source Item/version et mapping JSONB strict. Ajout de la lecture list_source_field_assessments() dans le repository d'assertions, qui restitue les statuts et leurs horodatages pour le triplet exact analyzer/prompt/schema.
- Ajout des repositories source assertions et Source Item assessments à la même Catalog Unit of Work. Les écritures d'évaluation partagent donc la transaction avec la lecture des assertions, de la gouvernance et du profil.
- La table source_item_validation_assessments référence l'exact (source_item_id, source_item_version), le source_id + révision d'autorisation exacts, et le profil ID/révision exacts ; elle n'a aucune FK vers CanonicalOpportunity. Migration 0025_source_item_validation_assessments, après 0024, générée en SQL hors ligne uniquement.
- Tests ciblés combinés : **218 réussis**. La suite unitaire complète du backend : **1 290 réussis**. Elle couvre le domaine, le use case, la persistance Source Item, la lecture des assertions, le repository catalogue, le profil approuvé, les assessments canoniques et la gouvernance source.
- Ruff global backend : succès ; 35 fichiers Python touchés passés au format check ; Pyright strict : **0 erreur, 0 avertissement, 0 information**. Alembic hors ligne : 0025_source_item_validation_assessments est la tête unique et le DDL confirme les clés étrangères source/version/autorisation/profil sans lien canonique.
- Aucun worker ou projection modifié. Le flux reste extraction → projection canonique → traitement des événements de rapprochement ; le use case Stage A n'est pas encore invoqué automatiquement. Aucun profil approuvé, aucune migration appliquée à la base active, aucune source modifiée, aucun service redémarré, aucun déploiement, aucun push ni PR.
- Prochaine tranche : Stage B, décision de déduplication pré-canonique CREATE_NEW / LINK_TO_EXISTING / AMBIGUOUS / REVIEW_REQUIRED ; Stage C seulement ensuite pour l'intégration du worker, la gestion du curseur et les retries de bout en bout.


## 27 décembre 2026 — reprise de l'élargissement des sources de recherche

- Reprise du chantier sources après vérification de l'historique : aucune nouvelle brique de Validation Engine n'a été commencée. Les sources actives restent Grants.gov, EU Funding & Tenders et le fournisseur Web Tavily ; le connecteur RSS générique existant reste disponible sans activer de flux tiers non autorisé.
- Vérification PostgreSQL : Tavily est déjà enregistré et `APPROVED` (révision 2) pour le seul scope `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`. Le conteneur API charge sa configuration keyless et le source id ; le premier smoke live renvoie cinq pistes avec HTTP 200, `persisted=false` et `results_are_verified_opportunities=false`.
- Raccordement local EventLink/Akin : le `.env` privé d'EventLink contient désormais le base URL Agent, le Bearer de service partagé, l'identifiant de source Tavily et le timeout de 20 s. Le `.env` dans le dépôt EventLink est un symlink ignoré vers `/home/richnel/.config/eventlink/eventlink-backend.env` (fichier `0600`, répertoire `0700`) car le disque externe `fuseblk` ne respecte pas le mode `0600`. Aucun secret n'a été imprimé ou commité.
- L'appel HTTP réel depuis `_fetch_web_search_leads()` d'Akin a atteint l'API Agent, mais Tavily keyless a ensuite renvoyé HTTP 429. L'état opérationnel courant est donc `RATE_LIMITED` version 7 ; la gouvernance reste `APPROVED`. La politique de gouvernance permet une nouvelle sonde de récupération sur une source `RATE_LIMITED` avec le scope `DISCOVER` approuvé.
- Orchestration Akin avec simulation contrôlée d'une réponse 429 et appel réel du catalogue : **803** publications Grants.gov chargées, **7** résultats classés, avertissement Tavily conservé et réponse Akin produite. La recherche complémentaire indisponible ne bloque donc pas le catalogue.
- Correction Akin : `result_summary.source` n'annonce plus la recherche Web comme source de résultats lorsqu'elle a été tentée mais a renvoyé zéro piste. Une fixture isole les tests du binding local de développeur, et un test vérifie le comportement 429.
- Vérification backend EventLink : **55 tests réussis**, 40 avertissements de dépréciation tiers existants. Commit EventLink `84e30ad fix(akin): report only sources that returned results`.
- Études de sources : DBAU RSS/WordPress est techniquement accessible mais ses mentions légales interdisent toute reproduction/réutilisation sans accord écrit ; EURAXESS documente un XML d'import vers son propre portail, pas une API publique de lecture ; l'Union africaine et UNESCO demandent une revue spécifique des droits ; NSF possède un RSS officiel mais à portée majoritairement institutionnelle ; NIH NOFO est couvert par Grants.gov à partir de FY2026.
- Exa offre un palier Starter annoncé à 10 USD de crédits mensuels sans carte, mais ses Conditions (section 4.2(a)) limitent la copie, l'affichage et la redistribution des informations obtenues via ses services sans permission écrite ; non intégré. Serper offre 2 500 requêtes sans carte, mais décrit un usage B2B, des contenus tiers et ne clarifie pas suffisamment le droit d'afficher les résultats dans l'application Akin ; non intégré en attendant une réponse écrite.
- Dossier de suivi détaillé : `docs/source-governance/2026-12-27-next-source-expansion-assessment.md`. Actualisation de `docs/source-governance/2026-12-27-tavily-search-provider.md`.
- Commits Opportunity Agent de cette reprise : `b28c3df`, `1e85a93`, `051c73c`, `126ceec`, `74adadf`. Dépôt propre, 208 commits locaux en avance sur `origin/main`. Aucun push/PR, aucune source nouvelle enregistrée ou approuvée, aucune migration, aucun redémarrage ou déploiement.


## 28 décembre 2026 — audit consolidé de l’état d’implémentation

- Création de `docs/development/implementation-status-matrix-2026-12-28.md`, matrice de suivi reliant les exigences de `CONCEPTION_AGENT.md` aux modules, tests, états runtime et tâches restantes. Les anciennes étapes de conception restent historiques ; l’étape 5 est bien en cours.
- Opportunity Agent : arbre de travail propre avant cette tranche documentaire ; 216 commits locaux en avance sur `origin/main`. EventLink : branche `main` à 22 commits locaux en avance, avec 11 fichiers modifiés préexistants ; aucun de ces changements applicatifs n’a été commité dans cette tranche.
- Vérification runtime locale : PostgreSQL au niveau Alembic `0025_source_item_validation_assessments` ; API, PostgreSQL et RabbitMQ healthy ; worker et scheduler en exécution ; `/health/ready` retourne `ready`.
- Les statuts courants du registre sont : Grants.gov `APPROVED/ENABLED` ; EU Funding & Tenders `APPROVED/ENABLED` ; Tavily `APPROVED/ENABLED` ; X Recent Search `APPROVED/UNSET` ; Brave `APPROVED/UNSET`. L’approbation ne confère pas automatiquement un droit de redistribution.
- Tavily : clé API présente dans l’environnement privé et le conteneur API ; l’identifiant de source Akin correspond à celui du registre. Le jeton de service EventLink correspond au jeton catalogue Agent. L’état opérationnel Tavily actuel est `ENABLED` (version 8) ; le `RATE_LIMITED` version 7 est une observation historique. Aucun nouvel appel de recherche Tavily n’a été effectué durant cet audit.
- EU Funding & Tenders reste exclu du catalogue public faute de `REDISTRIBUTE_CONTENT`. Une lecture catalogue authentifiée locale HTTP 200 a renvoyé 10 fiches sur la page interrogée, toutes issues de Grants.gov.
- X : le propriétaire a approuvé la source en révision 2 pour le seul scope `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`. L’état opérationnel reste `UNSET`. EventLink ne configure pas de source X directe et son toggle demeure `false` par défaut. Aucun appel X payant n’a été envoyé.
- Validation : tests Stage A 9 réussis ; tests offline X provider/configuration/routes 24 réussis ; backend EventLink 60 réussis (40 avertissements tiers) ; Flutter 28 réussis. Le journal précédent mentionne 1 290 tests unitaires Opportunity Agent réussis le 27 décembre ; la suite complète n’a pas été relancée pendant cet audit.
- L’inventaire confirme que le Stage A est une capacité locale testée mais pas encore appelée automatiquement par le worker. Stage B reste la prochaine tranche ; Stage C raccordera les décisions au pipeline avant projection canonique. Aucun profil de validation catégorie/contexte n’est actuellement approuvé.
- Le package AI général de l’Opportunity Agent, le moteur de recommandations personnalisées, le RAG et les workflows complets de knowledge assistance ne sont pas encore implémentés. Le chat Akin et son planner côté EventLink sont des composants distincts.
- Actualisation de `CONCEPTION_AGENT.md`, du plan d’intégration Validation Engine, de la note de statut X et de la note Tavily afin de corriger les états devenus obsolètes.
- Tranche documentaire uniquement : aucun code applicatif modifié, aucun profil créé/approuvé, aucune autorisation de source étendue, aucun service redémarré, aucun appel X/Tavily lancé durant l’audit, aucun push ni PR.


## 28 décembre 2026 — Stage B : décision de déduplication pré-canonique

- Ajout de `SourceItemDeduplicationDecision` et de `SourceItemDeduplicationCandidateEvaluation`, snapshots immuables indépendants de `CanonicalOpportunity`, liés à la version exacte du Source Item et à l'assessment Stage A exact.
- Ajout des outcomes `CREATE_NEW`, `LINK_TO_EXISTING`, `AMBIGUOUS` et `REVIEW_REQUIRED`, avec raisons stables, version de stratégie et clé d'évaluation SHA-256 déterministe.
- Le nouveau use case refuse toute recherche de candidats si Stage A n'a pas retourné `ACCEPTED_FOR_DEDUPLICATION`. Les états `NO_APPROVED_PROFILE`, `NEEDS_REVIEW` et `INSUFFICIENT_EVIDENCE` deviennent des décisions durables `REVIEW_REQUIRED`.
- Recherche pré-canonique de candidats ajoutée au repository de matching. Elle combine les identifiants explicites déclarés fiables par le connecteur avec les signaux de titre/organisateur pour récupérer des candidats. Les signaux de similarité restent non décisionnels : un lien exige un identifiant fiable explicite commun à un seul canonique courant ; un candidat incertain entraîne `AMBIGUOUS` ; une création nouvelle exige l'absence de candidat ou la preuve décisive que chaque candidat est distinct.
- Lecture des snapshots sources liés au canonique et verrouillage `FOR UPDATE` des opportunités candidates dans un ordre stable. Le use case n'effectue aucune mutation canonique et ne modifie pas le résultat Stage A.
- Ajout du repository append-only, des snapshots JSONB candidats/preuves, d'un verrou advisory PostgreSQL et de l'idempotence par clé déterministe. Migration `0026_source_item_deduplication_decisions` appliquée à la base Docker Compose locale ; Alembic local à `0026_source_item_deduplication_decisions`. La nouvelle table reste vide à ce stade.
- La capacité Stage B est implémentée et testée au niveau domaine/application/persistance, mais elle n'est pas encore appelée par `SourceConnectorTaskService`. Aucun profil de validation n'est approuvé dans la base locale (registre des profils vide) ; les évaluations sans profil restent donc non acceptées. L'intégration worker, les règles de curseur/reprise et l'activation par catégorie sont réservées au Stage C.
- Tests ciblés Stage A/Stage B/matching/domaine/persistance/migrations : **240 réussis** lors du premier regroupement ; après ajout de deux tests directs sur le retry et le conflit d’idempotence du repository Stage B, le sous-ensemble Stage B domaine/use case/persistance compte **18 tests réussis**. Contrôle qualité backend complet `scripts/quality/check_all.sh` : **1 325 tests réussis, 12 tests PostgreSQL dédiés ignorés** faute de `EVENTLINK_TEST_DATABASE_URL` vers une base réservée `_test` ; couverture **86,73 %** (seuil 85 %). `uv lock --check`, Ruff lint, formatage (504 fichiers), Pyright strict (0 erreur/avertissement/information), génération DDL Alembic upgrade/downgrade jusqu'à 0026 : succès.
- Correction d'un export `XRecentSearchProviderSettings` manquant détecté par Pyright global ; aucun appel au fournisseur X n'a été envoyé. Aucun appel Tavily n'a été déclenché.
- API, PostgreSQL, RabbitMQ, worker et scheduler sont restés en exécution ; seule la migration one-shot locale a été exécutée. Aucun worker/API/scheduler n'a été redéployé. Aucun profil créé/approuvé, aucune permission source étendue, aucune donnée d'opportunité modifiée, aucun push/PR.
- Prochaine tranche : Stage C, intégration ordonnée Stage A → Stage B avant `ProjectSourceItemOpportunity`, avec états durables no-profile/review, retries/idempotence, contrôle des curseurs et observabilité. Garder le gate désactivé par défaut et l'activer seulement pour une catégorie possédant un profil approuvé.


## 28 décembre 2026 — Stage C : orchestration pré-canonique dans le worker

- Raccordement de `SourceConnectorTaskService` : après l'extraction du lot d'assertions exact, le worker calcule la catégorie candidate avec la même politique et le même lot que le projecteur, puis appelle Stage A et Stage B avant toute projection pour les catégories explicitement activées.
- Ajout de `ValidationEngineRolloutSettings`. L'allowlist `VALIDATION_ENGINE_ENFORCED_CATEGORIES` est une liste CSV à six catégories (`scholarship`, `fellowship`, `internship`, `training`, `business_support`, `research_funding`) ; vide par défaut. `VALIDATION_ENGINE_CONTEXT_KEY` vaut `general` par défaut. Les wildcards et catégories inconnues sont refusées. Compose transmet les deux paramètres au worker et `.env.example` documente la configuration.
- Une catégorie non activée conserve le chemin historique de projection avec un log `DISABLED_FOR_CATEGORY` ; ce n'est pas présenté comme une validation réussie. Une catégorie activée sans profil approuvé produit `NO_APPROVED_PROFILE`, puis `REVIEW_REQUIRED`, et aucune projection canonique. Les cas `NEEDS_REVIEW`, `INSUFFICIENT_EVIDENCE`, `AMBIGUOUS` et `REVIEW_REQUIRED` sont durables et n'immobilisent pas le curseur de la page.
- `CREATE_NEW` utilise le projecteur existant. `LINK_TO_EXISTING` ajoute le Source Item comme provenance via une nouvelle révision canonique, sans écraser les attributs descriptifs du canonique ; le chemin vérifie les versions du Source Item et de la cible sous verrou, et un retry d'un lien déjà commité n'ajoute pas une deuxième révision. Les erreurs techniques et conflits de concurrence continuent d'empêcher l'avancement du curseur.
- Logs structurés ajoutés pour la catégorie, le résultat et les motifs Stage A/B, les identifiants de décisions, la cible sélectionnée, la création/réutilisation et l'issue de projection. Métriques opérationnelles et dashboard restent à compléter.
- Tests ciblés : **66 réussis** sur les paramètres de configuration, le classifieur de routage et le worker, dont no-profile/review sans projection, `CREATE_NEW` après validation acceptée, liaison canonique et retry idempotent. Ruff lint/format et Pyright strict : succès, Pyright **0 erreur, 0 avertissement, 0 information**.
- Contrôle qualité backend final : **1 340 tests réussis, 12 tests PostgreSQL dédiés ignorés** faute de base réservée `_test`, couverture **86,69 %** (seuil 85 %). `uv lock --check`, Ruff lint, formatage (506 fichiers), Pyright strict (0 erreur/avertissement/information), Alembic offline upgrade/downgrade et `docker compose config --quiet` : succès. Les 12 tests PostgreSQL d'intégration restent non exécutés faute de `EVENTLINK_TEST_DATABASE_URL` dédié.


## 28 décembre 2026 — Premier profil de validation : scholarship/general (préparation DRAFT)

- Lecture de la taxonomie existante, de `OpportunityValidationRuleSet`, de l'extracteur Grants.gov et de la politique d'autorité par champ. `SCHOLARSHIP` est une catégorie émise par le classifieur. La base locale montre 3 opportunités distinctes représentées par 5 snapshots `SCHOLARSHIP` (sur 1 277 opportunités et 3 006 snapshots toutes catégories confondues).
- Les exemples réels confirment que le titre `Scholarship` ne suffit pas à établir une candidature individuelle : certaines fiches visent des établissements, d'autres utilisent `Others` et renvoient au texte d'éligibilité. Le profil ne peut pas certifier seul l'éligibilité d'un étudiant.
- Préparation de `docs/development/validation-profiles/scholarship-general-v1-draft.md` et du payload API `scholarship-general-v1-draft-request.json`. Champs requis : `opportunity.title`, `opportunity.identifier`, `eligibility.applicant_types`, `eligibility.description`. Champs critiques : titre, identifiant officiel et types de candidats. Les dates, montants, modalités, organisateur et URL de candidature ne sont pas obligatoires universellement. Le payload est validé par le schéma Pydantic HTTP.
- Blocage avant soumission/approbation : le rule set actuel ne vérifie que présence, statut explicite et autorité ; il ne sait pas interpréter sémantiquement `Others`/`Unrestricted`, ni distinguer une mention d'étudiants bénéficiaires d'un droit de candidature individuel. Un contrôle sémantique déterministe versionné et testé est requis.
- Contrôle distinct des sources : l'autorisation Grants.gov courante (v3) est APPROVED mais possède 0 `authoritative_fields`; toutes les autres sources courantes examinées ont également 0 grant. Aucun grant n'a été ajouté. Le profil ne donnera aucun droit d'autorité.
- Le profil n'a pas pu être inséré dans le registre PostgreSQL : la route `/api/v1/admin/opportunity-validation-profiles` exige un Bearer JWT vérifié et l'identité propriétaire configurée ; aucun Bearer propriétaire n'est disponible dans la session locale. Aucun contournement par écriture SQL ou création d'un acteur synthétique n'a été utilisé. Le registre demeure à 0 profil. L'URL Swagger locale est `http://127.0.0.1:8100/docs`; une authentification OAuth PKCE par le propriétaire est nécessaire pour envoyer le POST de création DRAFT préparé.
- Aucun profil soumis/approuvé, aucun gate activé, aucune donnée de source ou d'opportunité modifiée.


## 28 décembre 2026 — contrôle sémantique scholarship / scope demandeur

- Ajout de `ScholarshipApplicantScopePolicy` (`scholarship-applicant-scope-v2`) pour distinguer portées individuelles, institutionnelles et génériques/inconnues. Les types `Others`/`Unrestricted` exigent une formulation explicite reliant les individus/étudiants à l'acte de candidature ; les mentions de bénéficiaires seules sont insuffisantes.
- Intégration à `SourceItemValidationPolicy`, version `source-item-evidence-validation-v3-scholarship-scope`. Les portées institutionnelles et non résolues imposent `NEEDS_REVIEW` avec raisons stables.
- Ajout de quinze scénarios unitaires (anglais/français, bénéficiaires seuls, candidatures institutionnelles, négations, types ambigus) ; module ciblé : 31 tests passés. Ruff lint/format et Pyright ciblé : succès.
- Suite complète backend : **1 355 tests réussis, 12 tests PostgreSQL dédiés ignorés** faute de base `_test`. `ruff check .` passe, Pyright global : 0 erreur/avertissement/information, format des cinq fichiers Python touchés et `git diff --check` : succès. Le formatage global détecte une seule migration historique hors périmètre (`0006_source_discovery_cursors.py`), laissée intacte.
- Profil DRAFT non inséré, aucune approbation/activation, aucun grant d'autorité, aucun redémarrage de service et aucun push.


## 28 décembre 2026 — corpus FR/EN et observations Grants.gov de portée des demandeurs

- Le corpus de tests synthétiques est versionné séparément : 49 cas bilingues FR/EN, chacun avec ID, entrée, statut/raison attendus et annotation. Un second corpus distingue trois observations réelles de la base locale issues de Grants.gov (26-503 CyberAI SFS, 25-514 NSF S-STEM, DE-FOA-0002265 UNLP), avec les numéros de notices, URL officielles, champs extraits et extraits d'éligibilité.
- Les deux premières notices utilisent `Others` mais leur bloc `Who May Submit Proposals` réserve la soumission aux institutions d'enseignement supérieur ; les PI/facultés sont décrits dans une section distincte et ne sont pas les demandeurs officiels. La troisième notice identifie directement les institutions ; son eligibility_text est manquant.
- `ScholarshipApplicantScopePolicy` reconnaît `Proposals may only be submitted by the following:` dans la section `Who May Submit` et arrête l'analyse avant les sections PI/personnel. Le module ciblé passe 71 tests, incluant les assertions d'unicité des IDs, de version de corpus et de références source.
- Les trois observations source-dérivées restent un échantillon réduit, principalement américain ; elles ne permettent pas de généraliser aux programmes africains ni de certifier l'éligibilité d'un utilisateur. Aucun DRAFT n'a été créé en base, aucune autorité ajoutée, aucune catégorie activée et aucun push réalisé.


## 28 décembre 2026 — rubriques structurées de demandeurs FR/EN

- Ajout de la lecture des sections `Eligible Applicants`, `Who Can Apply?`, `Who May Apply?`, `Candidats admissibles`, `Demandeurs admissibles` et `Qui peut déposer une demande ?`.
- Filtrage des termes institutionnels employés comme lieu (`enrolled at universities`) ou adjectif (`university students`) pour éviter de classer le lieu d'étude comme demandeur.
- Extension du corpus synthétique de 39 à 49 cas ; les trois observations Grants.gov restent séparées. Module ciblé : 71 tests réussis.


## 28 décembre 2026 — versionnement explicite de la politique scholarship

- Passage de `scholarship-applicant-scope-v1` à `scholarship-applicant-scope-v2` et de `source-item-evidence-validation-v2-scholarship-scope` à `source-item-evidence-validation-v3-scholarship-scope` après les extensions de langage/sections.
- Ajout de `scholarship_applicant_scope_policy_version` dans la charge de la `evaluation_key` pour que toute évolution de la sous-politique produise une identité d'évaluation distincte. Les assessments existants restent immuables.
- Test de non-régression vérifiant que la clé change lorsque la version de la sous-politique change. Module ciblé : 71 tests passés.


## 28 décembre 2026 — corpus officiel Bénin/Afrique et versionnement scope v5

- Ajout de neuf observations officielles Bénin/Afrique séparées des corpus synthétique et Grants.gov : avis DBAU de bourse chinoise 2027-2028, bourse Chine/OCI, bourses BID 2027-2028, allocations UPB 2026-2027, bourse algérienne 2026-2027 historique, Mastercard Foundation Scholars Program, Erasmus Mundus via Campus France Bénin, Université panafricaine 2026-2027 historique, Mandela Rhodes 2028.
- Les observations conservent URL/source, date de publication lorsqu'elle est explicite, deadline lorsqu'elle est publiée, disponibilité au 28 décembre 2026, preuve du demandeur et canal réel. Les appels passés sont historiques, les délais non publiés restent nuls, la fenêtre Mandela Rhodes 2028 est planifiée du 9 mars au 14 avril 2027.
- Extension du vocabulaire aux `applicants`, `ressortissants`, `candidats`, `boursiers` et dépôt de candidature individuel. Correction d'un faux conflit lorsque l'université est seulement l'affiliation de l'étudiant (« étudiants allocataires des Universités publiques »).
- Versionnement : `scholarship-applicant-scope-v5` / `source-item-evidence-validation-v6-scholarship-scope`. Le module ciblé passe **89 tests** : 55 synthétiques, 3 Grants.gov, 9 Bénin/Afrique et contrôles de provenance, deadline et versionnement.
- Aucun email, aucune demande ni candidature n'a été envoyé ; aucune modification en base, aucune approbation de profil et aucune activation du gate.


## 28 décembre 2026 — extension des observations AIMS, DAAD et AfDB

- Ajout de trois observations au corpus officiel Bénin/Afrique : AIMS AI for Science 2027-2028 (ouverture annoncée 4 janvier 2027, échéance 8 mars), DAAD In-Country/In-Region pour l'Afrique subsaharienne (deadline 21 décembre 2026, historique fermé) et JADS / AfDB (le candidat demande personnellement son admission à l'université partenaire, qui l'évalue et endosse vers l'AfDB ; pas de candidature séparée à la Banque ni d'échéance de programme courant affirmée).
- Le corpus Bénin/Afrique compte désormais **12 observations** ; les corpus combinés contiennent 55 scénarios synthétiques + 3 observations Grants.gov + 12 observations Bénin/Afrique. Le module ciblé passe **92 tests**.
- Les références et limites sont documentées dans `scholarship-benin-africa-observations-v1.md`. Aucun profil DRAFT n'est approuvé, aucune échéance n'est inventée, aucune candidature ni demande de bourse n'est envoyée.


## 28 décembre 2026 — outil d'audit offline des corpus scholarship

- Ajout de `backend/scripts/validation/audit_scholarship_corpora.py` : vérification des versions, types, IDs uniques, statuts, formes natives applicant_types, URL source/document HTTPS, dates ISO et cohérence calendrier/availability, sans réseau ni base de données.
- Exécution de référence : 55 scénarios synthétiques + 3 observations Grants.gov + 12 observations Bénin/Afrique, total 70 entrées.
- Ajout de sept tests pour l'audit positif et les rejets de doublons, dates incohérentes, ouverture programmée sans date, échéance inventée, URL non qualifiée et date de publication invalide.

## 28 décembre 2026 — cohérence ouverture/échéance et dates des sources

- Extension de l'audit offline : ordre date d'ouverture ≤ date limite, date d'ouverture non future pour un appel déjà ouvert ou fermé, date d'ouverture obligatoire pour `scheduled_opening`, `source_date` non postérieure à `observed_at`, URLs de source/document/références secondaires HTTPS pleinement qualifiées.
- Le module `test_scholarship_corpus_audit.py` passe **11 tests**, dont les cas négatifs sur l'ordre des échéances, la publication future et les URL secondaires mal formées.
- L'audit des fixtures réelles passe : 55 synthétiques + 3 Grants.gov + 12 Bénin/Afrique = 70 enregistrements.

## 28 décembre 2026 — audit mis à jour après ajout d'un cas multi-sections

- Le corpus synthétique comprend désormais **56 scénarios** ; les corpus Grants.gov et Bénin/Afrique restent à 3 et 12 observations. Le validateur autonome affiche **71 enregistrements**.
- La politique multi-blocs `Who May Submit` est en v6 / v7 ; module de politique ciblé : **93 tests**. Le module d'audit autonome : **11 tests**.
- Dernier audit offline : `Scholarship corpus audit passed`, 56 synthetic, 3 grantsgov, 12 benin_africa.


## Extension corpus scholarship à l'Afrique de l'Ouest — 28 décembre 2026

Six observations officielles sont ajoutées au corpus Bénin/Afrique : MEXT Japon 2027 pour le Togo, Stipendium Hungaricum relayé par le Federal Ministry of Education Nigeria, bourse Kwara State, Stipendium Hungaricum relayé par la Ghana Scholarships Authority, bourses saoudiennes relayées par le Ghana et appel DAAD/UDS pour le MPhil Agricultural Economics. Les sources, extraits, règles d'éligibilité, canaux de candidature et états temporels sont détaillés dans `docs/development/validation-profiles/scholarship-benin-africa-observations-v1.md`.

Le cas nigérian a conduit à distinguer une date limite qui tombe le jour de l'observation de l'état `open` ou `closed_historical`. Le nouvel état d'audit `deadline_on_observation_date` impose une date limite égale à `observed_at`, avec une échéance explicite ; l'outil ne déduit aucune heure de clôture. Les notices Stipendium Hungaricum gardent distinctes les dates limites des autorités nationales et celles du portail hongrois. La notice Ghana/Arabie saoudite conserve l'indication que le badge de page reste « Open » après la date limite explicite.

Le corpus source-dérivé passe à 18 cas ; le total des trois corpus est 56 synthétiques + 3 Grants.gov + 18 observations officielles = 77. Le module `test_source_item_validation_policy.py` compte 103 tests et `test_scholarship_corpus_audit.py` 15 tests. Quatre commits locaux forment la première partie du lot : `9dc933f` (état d'échéance le jour de l'observation), `5526d56` (six observations source-dérivées), `a1e31bc` (tests de régression), `f8db319` (documentation des sources et dates). Aucun push n'a été effectué.

Les politiques restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d'autorité n'est ajouté, aucun profil n'est approuvé, aucun gate Stage C n'est activé, et aucune modification PostgreSQL ni démarche externe n'est exécutée.


## Renforcement des assertions source scholarship — 28 décembre 2026

Quatre tests supplémentaires verrouillent les détails de preuve qui ne doivent pas être aplatis par une mise à jour de corpus : priorité à la date limite explicite lorsque le badge d'une page est périmé (Ghana/Arabie saoudite), séparation entre la date nationale et la date générale Stipendium Hungaricum (Nigeria/Ghana), préservation des catégories et de l'heure MEXT Togo, et double démarche individuelle DAAD + admission UDS. Le module `test_source_item_validation_policy.py` passe désormais **103 tests** ; l'audit des corpus en passe **15**. Les deux modules ciblés réunis donnent **118 tests réussis**.


## Extension du corpus officiel GETFund / PWASI — 28 décembre 2026

Deux observations officielles supplémentaires ont été ajoutées au corpus scholarship. GETFund Ghana 2026/2027 documente les bourses locales undergraduate et postgraduate : l'avis du 27 novembre 2026 prolonge explicitement la date limite initiale du 27 novembre au 11 décembre 2026. Le Presidential West African Scholarship Initiative (PWASI) 2026 de la Ghana Scholarships Authority couvre les citoyens des autres États CEDEAO, dont le Bénin, le Togo et le Nigeria (trois places chacun dans l'avis). Le parcours PWASI est multi-étapes : candidature individuelle et demande d'admission au Ghana, présélection par l'autorité ghanéenne, puis nomination/endossement par l'agence nationale ; le délai national indiqué est le 30 août 2026.

Les deux cas sont historiques à l'observation du 28 décembre 2026. Le corpus source-dérivé officiel compte 20 observations ; le total est de 56 cas synthétiques + 3 notices Grants.gov + 20 observations officielles = 79 cas. Le module Source Item ciblé et le validateur offline passent ensemble 120 tests ; l'audit confirme les 79 entrées. Deux commits locaux séparent les données source-dérivées et leurs tests : `5e9bc4f` et `4b9b944`. Les mises à jour documentaires sont ensuite séparées en commits dédiés. Aucun push, aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucune activation du profil DRAFT/gate Stage C.


## Extension du corpus de bourses multi-pays — 28 décembre 2026

Onze observations officielles ou institutionnelles supplémentaires ont été ajoutées au corpus source-dérivé. Le portail SIGOBS du MESFPT du Burkina Faso affiche cinq voies de candidature individuelles ouvertes pour la session 2026, chacune avec une clôture au 15 janvier 2027 : deux bourses spécifiques (post-primaire et secondaire) et trois bourses d’excellence (formation professionnelle, secondaire et post-primaire). Les formulaires correspondants sont nominatifs et recueillent les données d’identité et de scolarité de l’apprenant.

Deux avis burkinabè supplémentaires du MESRI/DGCOB portent sur les bourses nationales de licence pour les bacheliers burkinabè de la session 2026 : quatre bourses à 2iE et cinq à l’ESMT de Ouagadougou. Le communiqué signé du 26 octobre 2026 fixe le dépôt individuel sur CampusFaso du 27 octobre au 1er novembre 2026 à 23 h 59. Les conditions individuelles (nationalité, premier tour, moyenne minimale, âge, non-salariat et inscription en première année) sont conservées dans les deux observations.

L’avis de l’Université de Kara du 29 avril 2026 relaie les bourses indiennes AYUSH/ICCR pour les étudiants togolais en licence, master ou doctorat, avec candidature personnelle sur le portail A2A et échéance historique au 15 mai 2026. L’appel EISMV signé du 1er décembre 2026 propose douze bourses de master en santé et productions animales ; il réserve explicitement l’éligibilité aux candidats sénégalais et prévoit un dépôt individuel par courriel avant le 15 décembre 2026 à 17 h. Enfin, la page du ministère ivoirien documente deux parcours (bourses en Côte d’Ivoire et hors du pays) avec dossiers individualisés, mais sans appel 2026-2027 daté ni échéance courante ; ces deux cas sont enregistrés comme `programme_guidance_no_current_call`.

Le corpus officiel passe de 20 à **31 observations**. Le total des trois corpus est maintenant **56 scénarios synthétiques + 3 observations Grants.gov + 31 observations officielles = 90 cas**. Le module `test_source_item_validation_policy.py` passe **116 tests** ; `test_scholarship_corpus_audit.py` passe **15 tests** ; les deux modules passent **131 tests** réunis. L’audit autonome confirme les 90 enregistrements et `git diff --check` est propre.

Douze commits locaux ont séparé les ajouts de données, les tests, les fiches sources, les synthèses du corpus, la matrice de statut et le journal d’architecture : `f565203`, `f0dab72`, `b5d0b75`, `ac0f2e9`, `89b0327`, `5a760d3`, `6444640`, `b397bc7`, `c019c6c`, `3ad16a2`, `7af6cfb`, `f4509a2`, puis le présent enregistrement d’architecture `d0d81ee`.

Aucune version de politique métier n’a été changée. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d’autorité n’est attribué et le gate Stage C demeure désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git n’ont été effectués.


## Extension Niger / Liberia / Sierra Leone / Guinée — 28 décembre 2026

Huit nouvelles observations source-dérivées portent le corpus officiel scholarship de 31 à **39 cas**. Le Niger est représenté par les 24 concours professionnels du MFPTE pour l’année 2026-2027 : la rectification ministérielle porte le total à 218 places ; la liste des candidats autorisés a été publiée le 22 décembre 2026 ; les épreuves sont reportées au 9 janvier 2027. Le délai de candidature n’étant pas présent dans les pages officielles consultées, il reste nul. Un nouvel état de corpus `application_closed_selection_pending` distingue les candidatures closes et les épreuves/sélections à venir. Son audit exige `selection_event_date` au format ISO et strictement après `observed_at` ; quatre tests vérifient l’état valide, l’absence de date et les dates égales ou passées.

Les cinq autres observations libériennes concernent : Government of Liberia Local Scholarship 2026-2027 avec prolongation du 10 au 30 novembre ; MOA-GVL Agriculture Scholarship, échéance 30 juin ; University of Geneva MEIG 2027-2028 relayé par le ministère de l’Éducation, échéance 15 novembre ; l’annonce de 140 bourses locales pour les classes 2025 et 2026, dont les modalités doivent encore être préparées et qui est donc classée en guidance sans appel ; et la Gbowee Peace Foundation Africa Scholarship, initiative de fondation répertoriée par le portail Youth Employability Zone, avec échéance du 30 novembre. La bourse de la fondation reste explicitement distinguée des programmes gouvernementaux.

La Sierra Leone est couverte par la policy Grant-in-Aid du Ministry of Technical and Higher Education : elle nomme les étudiants sierra-léonais comme demandeurs individuels et décrit un formulaire en ligne et des entretiens, mais ne constitue pas un appel courant daté. La Guinée est couverte par un communiqué du MESRS du 16 novembre 2026 relatif à l’enrôlement biométrique des nouveaux étudiants ; le ministère relie cette formalité individuelle à l’accès à la bourse d’entretien, sans publier d’échéance de candidature autonome.

Les corpus réunis totalisent maintenant **56 scénarios synthétiques + 3 observations Grants.gov + 39 observations officielles = 98 cas**. Le module Source Item compte **124 tests**, le module d’audit offline **19 tests**, et les deux modules passent **143 tests** combinés. L’audit autonome confirme les 98 entrées.

Les commits de cette extension séparent le modèle de statut et ses tests (`47f49ae`, `d45f4de`), les données et les tests de portée (`2972dce`, `551d1ab`), la documentation des sources (`e346d97`), les synthèses de corpus et du profil DRAFT (`cc1fe55`, `a722cc7`), la matrice de statut (`8519523`) et la documentation d’architecture (`cd73fb5`). Le présent commit ajoute le journal d’exécution.

Aucune politique métier de portée n’a changé : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d’autorité n’est ajouté ; le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Ajout de l’observation University of Tsukuba PEPP — 28 décembre 2026

Une neuvième observation complète l’extension Niger/Liberia/Sierra Leone/Guinée : l’annonce du Ministry of Education Liberia du 3 novembre 2026 relative au Program in Economic and Public Policy (PEPP) de l’Université de Tsukuba, au Japon, pour la période 2027-2029. L’avis s’adresse aux professionnels libériens et fixe le 15 novembre 2026 comme échéance. La procédure demande à chaque candidat de soumettre personnellement sa demande de bourse en parallèle de sa candidature d’admission PEPP. La page officielle ministérielle ne reproduit pas la fiche détaillée ; aucune condition académique, linguistique ou d’expérience non publiée n’est ajoutée. Cette annonce reste distincte du programme MEIG de l’Université de Genève, lui aussi relayé par le ministère.

Le corpus officiel passe à **40 observations** et le total des trois corpus à **56 cas synthétiques + 3 Grants.gov + 40 observations officielles = 99 cas**. Le module `test_source_item_validation_policy.py` compte **125 tests** ; le module d’audit offline compte **19 tests** ; l’exécution combinée passe **144 tests**. L’audit autonome confirme 56 + 3 + 40 = 99 entrées.

Erratum sur le comptage de cette étape : à la date de rédaction de cette section, le lot comptait **18 commits locaux depuis le checkpoint réel `af11364`**. Le checkpoint `d8d5ad1` appartient à une extension antérieure et ne doit pas servir de point de départ pour ce décompte. Les ajouts de procédure, d’audit et de données sont séparés des tests de régression et des documents de source, de profil, de statut, d’architecture et du journal. Aucun push n’a été effectué.

Aucune politique métier de portée n’a changé : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d’autorité n’est attribué et le gate Stage C demeure désactivé. Aucune écriture PostgreSQL, aucun contact externe et aucun redémarrage de service.


## Extension Gambie — PMO et National Youth Service Scheme — 28 décembre 2026

Deux observations de programme gambiennes sont ajoutées au corpus. La page Scholarships du Personnel Management Office du Gouvernement gambien donne accès au Government Scholarship Application Form, destiné aux agents publics. Le formulaire L1 recueille les renseignements personnels et de service du candidat (identité, nationalité, ministère/département, poste, numéro de paie, grade, nominations/confirmation et durée avant retraite), les renseignements du programme/université et la justification du lien avec l’emploi. La liste de pièces inclut une recommandation du Head of Department, une admission, une fiche de paie récente et le diplôme le plus élevé. Le formulaire prévoit un engagement de cautionnement gouvernemental et un titre foncier selon ses conditions. Aucune date limite ou fenêtre d’application actuelle n’est publiée sur la page ; l’observation est donc guidance sans appel courant, et vise les fonctionnaires/agents individuellement.

Le National Youth Service Scheme gambien décrit un parcours TVET destiné aux jeunes de 17 à 35 ans : recrutement et sélection, orientation de trois à six semaines, puis formation certifiante de deux ans dans un établissement TVET. Une publication officielle du NYSS indique que 245 jeunes Gambiens (140 femmes et 105 hommes) sont déployés dans les établissements TVET et bénéficient de bourses complètes et d’allocations mensuelles financées par le Gouvernement via le Ministry of Youth and Sports. Les pages institutionnelles décrivent le programme mais ne publient pas de campagne de recrutement ou de deadline actuelle ; l’observation est classée `programme_guidance_no_current_call`.

Le site du Ministry of Basic and Secondary Education référence un formulaire MRC-Holland Foundation Scholarship 2026. Le PDF n’a pas pu être rendu visuellement et les critères/calendrier de l’édition 2026 ne sont pas vérifiables dans les informations accessibles ; la source est explicitement exclue du corpus observé. Les conditions d’une édition antérieure ne sont pas extrapolées.

Le corpus source-dérivé officiel compte désormais **42 observations**. Le total combiné est **56 synthétiques + 3 Grants.gov + 42 officielles = 101 cas**. Le module `test_source_item_validation_policy.py` passe **127 tests** ; `test_scholarship_corpus_audit.py` passe **19 tests** ; les deux ensemble passent **146 tests ciblés**. L’audit autonome confirme les 101 enregistrements.

Les commits du lot depuis le checkpoint réel `af11364` comprennent maintenant **26 commits locaux**, dont le présent commit : neuf observations Niger/Liberia/Sierra Leone/Guinée, l’ajout distinct de Tsukuba, deux observations gambiennes, l’état de workflow sélection-en-attente, leurs tests et les mises à jour séparées des documents de sources, du corpus, du DRAFT, de la matrice, de l’architecture et du journal.

Aucune politique métier n’a changé : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d’autorité n’est ajouté ; le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Vérification finale — corpus scholarship 101 cas — 28 décembre 2026

La suite backend complète passe **1 470 tests** ; **12 tests PostgreSQL** sont ignorés parce que `EVENTLINK_TEST_DATABASE_URL` n’est pas configurée vers une base dédiée suffixée `_test`. Aucun test ignoré n’a été contourné par une connexion à la base locale. Les deux modules ciblés de validation scholarship passent **146 tests** ensemble : 127 tests Source Item et 19 tests de l’audit des corpus.

Les contrôles statiques passent sur les fichiers Python touchés : `ruff check` et `ruff format --check` sur `audit_scholarship_corpora.py`, `test_source_item_validation_policy.py` et `test_scholarship_corpus_audit.py`. Pyright global backend rapporte **0 erreur, 0 avertissement et 0 information**. Le contrôle offline du corpus passe et confirme 56 cas synthétiques, 3 observations Grants.gov et **42 observations officielles**, soit **101 cas**. L’API locale répond `{"status":"ready"}` ; `git diff --check` ne détecte aucun problème.

Le lot est constitué de **29 commits locaux depuis le checkpoint `af11364`**, en incluant le présent commit de journal. Les commits séparent le nouvel état de sélection en attente, les règles et tests d’audit, les observations Niger/Liberia/Sierra Leone/Guinée, l’observation Tsukuba, les deux observations gambiennes, les tests de régression et les documents de source, de corpus, de profil DRAFT, de statut, d’architecture et d’exécution.

Le profil `scholarship-general-v1` reste DRAFT ; `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent les versions métier courantes. Aucun grant d’autorité n’a été ajouté, le gate Stage C reste désactivé, aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git n’ont été réalisés.


## Extension Mali — 7 observations officielles et campagne CENOU — 28 décembre 2026

Sept observations source-dérivées officielles portent le corpus malien/africain de 42 à **49 enregistrements**. Le communiqué signé de la DGESRS du 14 juillet 2026 pour le Maroc ventile 155 places de licence, 25 de master et 10 de doctorat, soit 190 places ; la date limite était le 24 juillet à 17 h. Le résumé HTML DGESRS n’affiche que 155 bourses, ce qui ne reflète pas toute la répartition du communiqué PDF ; l’annotation du cas conserve explicitement cette divergence. L’appel India-Africa Maitri/ICCR annonce 20 bourses aux ressortissants maliens et une candidature individuelle sur A2A du 27 février au 15 avril 2026. Le communiqué chinois 2027-2028 annonce 22 bourses de master/doctorat ; le Mali propose les 30 meilleurs dossiers au partenaire chinois, qui effectue la sélection définitive ; l’échéance DGESRS est le 11 décembre 2026 à 16 h. Les 30 dossiers proposés ne sont pas comptés comme 30 bourses.

Le programme MOFCOM/CSC 2026-2027 demandait au Mali de soumettre dix dossiers de candidats master/doctorat avec une moyenne générale d’au moins 13,5/20 ; le communiqué ne confirme pas un quota final de dix bourses. Le dépôt à la DGESRS était clos le 8 mai 2026 à 17 h 30. Le communiqué russe de 2025 annonce 300 bourses licence/master/doctorat pour 2026-2027, avec échéance du 26 décembre 2025 à 17 h 30. Il couvre les frais de formation, mais laisse notamment visa, logement, nourriture, traductions/légalisations et assurance médicale à la charge du boursier.

Deux observations CENOU distinguent le programme national général et la campagne des néobacheliers de juin 2026. La guidance générale précise les conditions de la bourse nationale (étudiant malien régulièrement inscrit, moins de 25 ans, matricule national) et le dépôt individuel CENOU/MON CENOU. L’avis officiel du 8 septembre 2026 ouvre les comptes SAMA Money et le dépôt en ligne des demandes de bourse des bacheliers de juin 2026 via MON CENOU. Cet avis ne publie aucune date de clôture ; son état reste `published_deadline_not_stated_on_article`, sans supposer que la campagne soit encore ouverte le 28 décembre.

Le total des trois corpus est **56 scénarios synthétiques + 3 observations Grants.gov + 49 observations officielles = 108 cas**. Le module `test_source_item_validation_policy.py` comprend **140 tests** ; le module d’audit offline **19 tests** ; les deux passent **159 tests ciblés** réunis. Les tests spécifiques protègent la répartition marocaine 155/25/10, la distinction Chine 22 bourses contre 30 dossiers proposés, la distinction MOFCOM dix dossiers contre quota d’attribution non publié, les critères India ICCR, les coûts Russie non couverts et l’absence de deadline CENOU non publiée.

Les commits locaux depuis le checkpoint `e53cbdc` séparent les données, tests, fiches de source, en-tête du corpus, documentation globale, profil DRAFT, matrice, architecture et journal : `9036cca`, `77fe4b4`, `d6e05cc`, `7e30240`, `4006e5e`, `bddcaa3`, `39b0902`, `0890878`, puis le présent enregistrement du journal.

Aucune politique métier n’est modifiée : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d’autorité n’est ajouté ; le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Extension Mali — contrôle final et coûts de dossier — 28 décembre 2026

La suite backend complète a été relancée après les derniers changements de données et d’annotations. Résultat : **1 483 tests réussis, 12 tests PostgreSQL ignorés** faute de variable `EVENTLINK_TEST_DATABASE_URL` pointant vers une base dédiée suffixée `_test`. Les tests ciblés de la portée scholarship et de l’audit passent **159 tests** : 140 dans `test_source_item_validation_policy.py` et 19 dans `test_scholarship_corpus_audit.py`.

Les trois fichiers Python touchés passent Ruff et `ruff format --check` ; Pyright backend rapporte **0 erreur, 0 avertissement, 0 information**. Le validateur offline passe et confirme 56 cas synthétiques, 3 observations Grants.gov et 49 observations officielles, soit **108 cas**. L’API locale répond `{"status":"ready"}` et `git diff --check` ne signale aucun problème.

Une relecture des communiqués marocain et MOFCOM a également permis de conserver explicitement les frais de traitement non remboursables de **5 000 FCFA** dans chaque appel, en plus du timbre de 200 FCFA indiqué pour la demande manuscrite dans le communiqué marocain. Des assertions dédiées protègent ces informations, sans les confondre avec les frais d’études couverts par les bourses.

Le lot depuis le checkpoint `e53cbdc` comprend **16 commits locaux, journal compris** : données officielles du Mali, tests de portée et de provenance, fiches source, correction de l’en-tête du corpus, documentation du corpus à 108 cas, mise à jour du profil DRAFT, matrice de suivi, architecture, journal d’exécution, rectification des compteurs de tests et consignation des frais de dossier. Aucun push n’a été effectué.

Le total des corpus reste **56 synthétiques + 3 Grants.gov + 49 observations officielles = 108 cas**. Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d’autorité n’est ajouté et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe et aucun redémarrage de service.


## Extension Afrique de l’Est — Ouganda et Tanzanie — 28 décembre 2026

Cinq observations officielles supplémentaires sont intégrées au corpus scholarship source-dérivé. Trois sont relayées par le Ministry of Education and Sports de l’Ouganda : Chinese Government Scholarship 2027-2028 (huit places, huit candidats prioritaires au plus dont un seul au premier cycle, cinq dossiers de réserve postgradués ; le candidat soumet sur CampusChina avant le 29 janvier 2027 tandis que la nomination gouvernementale doit parvenir à l’ambassade au 22 janvier), Stipendium Hungaricum 2027-2028 (candidature universitaire et dossier complémentaire au ministère, échéance nationale du 15 janvier 2027) et Mauritius–Africa Scholarship Scheme 2027 (dossier individuel au Consulat mauricien de Kampala avant le 28 février 2027 ; l’avis ne détaille pas la couverture financière, qui n’est pas inventée). Deux observations proviennent du Ministry of Education, Science and Technology de Tanzanie : Stipendium Hungaricum 2027-2028 (portail en ligne exclusivement, 15 janvier 2027 à 14 h CET) et Nagoya University Global 30 2027 (second tour au 21 janvier à 6 h, heure tanzanienne, limité à certains programmes ; la sélection de bourse est distincte de l’admission).

Un avis tanzanien MEIG n’est pas intégré comme appel ouvert. Sa deadline spécifique de demande de soutien financier était le 20 décembre 2026, alors que la demande académique restait ouverte jusqu’au 15 février 2027. Le modèle actuel n’ayant qu’un champ de date limite, ces deux calendriers ne sont pas fusionnés et le cas est exclu de ce lot. Les observations distinguent également les dates de candidature individuelle, les nominations nationales, les shortlists et les décisions d’admission ; les fuseaux horaires sont conservés dans les dates ISO.

Le fichier `backend/tests/fixtures/validation/scholarship_benin_africa_observed_cases.json` passe de 49 à **54 observations officielles**. Les trois corpus comptent désormais **56 scénarios synthétiques + 3 observations Grants.gov + 54 observations officielles = 113 cas**. Cinq cas paramétrés supplémentaires et cinq tests de régression dédiés protègent les parcours et leurs contraintes. Les deux modules de validation passent **150 tests Source Item + 19 tests d’audit = 169 tests ciblés**.

La suite backend complète a été exécutée après toutes les modifications : **1 493 tests réussis, 12 tests PostgreSQL ignorés** faute de `EVENTLINK_TEST_DATABASE_URL` pointant vers une base dédiée suffixée `_test`. Ruff `check` et `format --check` passent sur les deux modules Python modifiés ; Pyright backend indique **0 erreur, 0 avertissement et 0 information**. L’audit offline confirme 113 entrées ; l’API locale répond `{"status":"ready"}` ; `git diff --check` ne signale aucun problème.

La tranche comprend **7 commits locaux depuis le checkpoint `5f6806d`, journal compris** :
- `0972d5d` — données Ouganda/Tanzanie ;
- `906542e` — tests des parcours de candidature ;
- `7c5d129` — fiches de sources, corpus et profil DRAFT ;
- `88d1872` — documentation d’architecture ;
- `53a7be5` — matrice de statut et état courant ;
- le commit de validation complète de la matrice ;
- le présent commit du journal.

Le profil `scholarship-general-v1` reste DRAFT et non approuvé. Les versions `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` ne changent pas ; aucun grant d’autorité n’est créé et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucune candidature soumise, aucun appel de source payant, aucun redémarrage de service et aucun push Git. Le dépôt demeure localement en avance sur `origin/main`.


## Extension Kenya / Zambie — huit parcours officiels de bourses — 28 décembre 2026

Huit observations source-dérivées officielles supplémentaires sont intégrées au corpus de portée des demandeurs. Le Kenya est couvert par six parcours : Stipendium Hungaricum 2027-2028 (date limite Tempus au 1er février 2027 à 14 h CET et dépôt distinct au ministère kényan à 17 h EAT), Youth of Excellence Scheme of China 2027-2028 (programme mondial de 200 bourses complètes de master, échéance au 29 mars 2027 à 23 h 59 heure de Pékin, Type A/agence 1563 et pré-admission parmi 92 sous-programmes), bourses gouvernementales chinoises 2027-2028 (15 places, appel historique clos le 18 novembre 2026), Elimu 2027 voie générale (45 points KJSEA en principe et critères de vulnérabilité, clôture du 24 décembre), Elimu 2027 voie réfugiés et communautés d'accueil (Kakuma, Kalobeyei et Dadaab ; seuils propres de 45 points pour les garçons et 36 pour les filles ; même clôture), quatre bourses de médecine à Cuba (KCSE B, âge maximal de 25 ans, passeport de six ans et billet d'avion à financer par le candidat ; clôture du 26 février 2027) et Mauritius–Africa Scholarship Scheme 2027 (15 bourses, service préalable pour postgraduate et dépôt national avant le 23 février 2027 à 17 h EAT). La Zambie est couverte par les bourses TEVET 2027, destinées aux candidats individuellement vulnérables et fermées le 25 décembre 2026.

Les cas distinguent les appels actifs des appels historiques et gardent séparés les parcours généraux et réfugiés d'Elimu. La procédure kényane Stipendium Hungaricum distingue l'échéance du portail international de celle du dossier ministériel. Youth of Excellence reste une offre mondiale, non un quota réservé au Kenya. Les coûts non pris en charge ne sont pas supposés couverts : la notice Cuba demande explicitement au candidat de financer son voyage ; les aides Stipendium Hungaricum ne couvrent pas tous les coûts de vie ; TEVET documente les frais de scolarité et d'examen sans extrapolation à l'ensemble des dépenses.

Le corpus officiel passe de 54 à **62 observations**. Les trois corpus totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 62 observations officielles = 121 cas**. Les tests Source Item passent à **166** ; l'audit offline compte **19 tests** ; ensemble, **185 tests ciblés** passent. Huit régressions dédiées protègent les quotas, les délais, les fuseaux horaires, les conditions académique/sociales et les canaux de candidature.

La suite backend complète termine avec **1 509 tests réussis et 12 tests PostgreSQL ignorés** faute de `EVENTLINK_TEST_DATABASE_URL` vers une base dédiée suffixée `_test`. Ruff `check` et `format --check` passent sur les deux modules Python modifiés. Pyright backend rapporte **0 erreur, 0 avertissement et 0 information**. L'audit offline confirme 121 cas ; l'API locale répond `{"status":"ready"}` et `git diff --check` est propre.

La tranche comprend **8 commits locaux depuis le checkpoint `556d7af`, journal compris** :
- `d0571c9` — données officielles Kenya et Zambie ;
- `d9f5a52` — tests de portée et régressions propres aux huit cas ;
- `82211e4` — fiches de sources, corpus et métriques du profil DRAFT ;
- `d2882ed` — documentation d'architecture ;
- `2b8344e` — conservation des compteurs historiques de l'extension Afrique de l'Est ;
- `17be379` — matrice de statut de l'extension ;
- `1a838bb` — validation finale dans la matrice ;
- le présent commit — journal d'implémentation append-only.

Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` demeure DRAFT, non soumis et non approuvé ; aucun grant d'autorité n'est ajouté et le gate Stage C reste désactivé. Aucun appel de source payant, aucune écriture PostgreSQL, aucun contact externe, aucune demande ou candidature soumise, aucun redémarrage de service et aucun push Git. Le dépôt reste localement en avance sur `origin/main`.


## Extension Rwanda / Afrique du Sud / E-JUST — six parcours officiels — 28 décembre 2026

Six nouvelles observations officielles sont intégrées au corpus scholarship. Le Rwanda est couvert par trois appels du Higher Education Council : bourses bilatérales Chine 2027/2028 (dépôt HECMIS au 8 janvier 2027 ; filières scientifiques ; 80 % au Senior Six 2025 pour la licence, Second Class Upper pour le master, bonne mention au master pour le PhD ; les instructions jointes CSC indiquent Type A, code d'agence 6461 et pré-admission universitaire), Stipendium Hungaricum 2027/2028 (licence, master et PhD ; soumission obligatoire sur les deux portails HECMIS et Stipendium Hungaricum avant le 15 janvier ; IELTS 6,5 et recommandation d'employeur sont des avantages, non des exigences minimales), et Mauritius–Africa Scholarship Scheme 2027 (diplôme/licence, MPhil, MPhil/PhD et PhD ; seuils d'âge différenciés ; études à temps plein dans une institution publique mauricienne ; HECMIS au 22 février ; frais de scolarité, contribution aux frais de vie et billet retour économique).

Le programme panafricain E-JUST TICAD9/JICA, relayé par le HEC rwandais, accueille des chercheurs/enseignants ou des personnes susceptibles de le devenir. Il annonce 20 places MSc, 22 PhD et 10 fellowships postdoctoraux distincts, avec scolarité, billet d'avion, logement, assurance médicale et allocation mensuelle ; les candidatures individuelles avec proposition de recherche se ferment le 10 janvier 2027. L'Afrique du Sud est couverte par Funza Lushaka 2027 pour les nouveaux candidats à la formation initiale d'enseignants (citoyens sud-africains de moins de 30 ans, formation et spécialités prioritaires, nouvelle candidature au 31 janvier ; les réinscriptions closes le 30 novembre ne sont pas confondues) et le DSAC Heritage Bursary 2027 (étudiants sud-africains en études patrimoniales, 65 % de résultats minimum, revenu du ménage ≤ R350 000, âge ≤ 40 ans, maximum R110 000 par étudiant, dépôt individuel en ligne avant le 31 janvier).

Les annotations distinguent les dates nationales et internationales, les cursus et fellowships, les seuils par cycle, les dépenses couvertes et les contributions seulement partielles. L'appel Funza conserve séparément le calendrier des nouveaux candidats et des boursiers revenants. L'appel DSAC conserve les plafonds d'hébergement, repas, transport et appareil électronique, sans les convertir en un montant fixe versé en espèces.

Le corpus source-dérivé officiel passe de 62 à **68 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 68 observations officielles = 127 cas**. Les tests Source Item passent à **178**, le validateur offline reste à **19**, pour **197 tests ciblés**.

La suite backend complète passe avec **1 521 tests réussis et 12 tests PostgreSQL ignorés** faute de `EVENTLINK_TEST_DATABASE_URL` vers une base dédiée suffixée `_test`. Ruff `check` et `format --check` passent sur les deux fichiers de test Python modifiés. Pyright backend rapporte **0 erreur, 0 avertissement et 0 information**. L'audit offline confirme 127 cas et l'API locale répond `{"status":"ready"}`. `git diff --check` est propre.

La tranche comprend **7 commits locaux depuis le checkpoint `cf89a6d`, journal compris** :
- `ee2bbd5` — données Rwanda, Afrique du Sud et E-JUST ;
- `506fe07` — tests dédiés aux six nouveaux parcours ;
- `e219ceb` — fiches de sources, corpus et profil DRAFT ;
- `97c6ed0` — documentation d'architecture ;
- `134870d` — matrice de suivi de l'extension ;
- `38f1ec6` — validation finale ajoutée à la matrice ;
- le présent commit — journal d'implémentation append-only.

Les versions métier demeurent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d'autorité n'est ajouté et le gate Stage C demeure désactivé. Aucune écriture PostgreSQL, aucune candidature soumise, aucun contact externe, aucun appel de source payant, aucun redémarrage de service et aucun push Git.


## 30 décembre 2026 — Première tranche Monitoring & Job History : métriques HTTP Prometheus

Le backend expose maintenant les métriques HTTP de l'API via `/metrics`, sans exposer cette route dans l'OpenAPI public. L'instrumentation suit le nombre de requêtes, leur durée et le nombre de requêtes en cours. Les labels sont bornés : méthode HTTP normalisée, modèle de route FastAPI et classe de statut. Les URL brutes, paramètres de requête, jetons et identifiants individuels ne sont jamais utilisés comme labels. Chaque instance d'application possède son propre `CollectorRegistry`, ce qui isole les métriques entre les applications de test. La réponse est marquée `Cache-Control: no-store`.

Un profil Compose optionnel `observability` ajoute Prometheus `prom/prometheus:v3.17.0`, configuré pour collecter l'API toutes les 15 secondes. Le port Prometheus est lié à `127.0.0.1`, la configuration est montée en lecture seule et les données TSDB utilisent un volume dédié. Le service n'a pas été démarré et aucun conteneur existant n'a été redémarré.

Validation : **10 tests ciblés réussis** (`test_api_metrics.py` et `test_app.py`) ; suite complète des tests unitaires et d'architecture : **1 534 réussis en 10,59 s** ; Ruff `check` et `format --check` réussis ; Pyright ciblé **0 erreur, 0 avertissement, 0 information** ; `docker compose --profile observability config --quiet` et `git diff --check` réussis. La tentative de collecte globale `pytest -q` n'a pas collecté quatre modules d'intégration qui importent `tests.integration...` (`ModuleNotFoundError: tests`) ; ils ne sont donc pas revendiqués comme retestés dans cette tranche. Les tests réussis ont été exécutés dans un environnement temporaire sous `/tmp`, car le `.venv` du dépôt résout encore vers l'ancien chemin du disque externe.

Périmètre encore ouvert : métriques des workers et du Scheduler, mesures RabbitMQ/PostgreSQL, instrumentation OpenTelemetry/OTLP, historique durable PostgreSQL des jobs et transitions, routes de consultation protégées, alertes/tableaux de bord, politique de rétention et tests de charge/perte/reprise. Cette tranche n'achève donc pas le chantier Monitoring & Job History.


## 30 décembre 2026 — Job History durable, instrumentation worker/Scheduler et alertes de base

Le socle Job History est maintenant intégré au cycle des tâches : `job_runs` conserve le résumé opérationnel et `job_execution_events` conserve les transitions append-only, avec séquence par job, idempotence et verrouillage concurrent. Les migrations `0027` à `0029` ajoutent les tables, le contexte de corrélation/source et le trigger anti-mutation. Les tentatives Dramatiq écrivent STARTED puis un événement terminal avec durée, code d'erreur et compteurs explicitement autorisés. Les reprises utilisent le même job ID ; le déclencheur initial est préservé lors des événements worker ultérieurs.

Le Scheduler écrit QUEUED avant le send RabbitMQ, enregistre RABBITMQ_PUBLISH_FAILED si la remise échoue, et consigne comme EXPIRED les occurrences APScheduler manquées ou ignorées à cause de `max_instances`. L'observation reste best-effort : une panne du stockage d'observabilité ne bloque pas l'envoi métier. Compose fournit désormais au Scheduler ses paramètres PostgreSQL et attend PostgreSQL/migrations avant son démarrage.

Une API administrative propriétaire permet de lister les jobs et de consulter leur historique paginé. Les métriques Prometheus agrègent les jobs par type et statut, les tentatives, durées, événements, âge du backlog et disponibilité de PostgreSQL sans labels identifiants. Quatre alertes de base sont ajoutées : cible API indisponible, Job History PostgreSQL indisponible, backlog âgé de plus de 15 minutes et taux 5xx supérieur à 5 % avec volume minimum. Ces seuils sont provisoires ; aucun Alertmanager, notification ou tableau Grafana n'est configuré. Le profil Compose `observability` n'a pas été activé.

Validation réalisée : **22 tests unitaires Scheduler/observateur réussis** ; **1 test de persistance PostgreSQL** réussi ; **2 tests PostgreSQL worker/Scheduler** réussis ; Ruff et Pyright ciblés sans erreur ; parsing YAML des deux fichiers Prometheus, `docker compose --profile observability config --quiet` et `git diff --check` réussis. La base de test `eventlink_stage_c_test` a été utilisée depuis le runner isolé attaché au réseau Compose. Les services API, worker, scheduler, PostgreSQL et RabbitMQ existants n'ont pas été redémarrés ; les événements de test ont été écrits uniquement dans la base suffixée `_test`.

Le périmètre 5.18 n'est pas achevé : il reste les health probes/heartbeats worker et Scheduler, les métriques RabbitMQ/PostgreSQL, les spans OpenTelemetry, propagation W3C et pipeline Collector/Jaeger, les seuils/alertes définitifs, la rétention/purge, et les tests de charge, perte et restauration.


## 30 décembre 2026 — Traçage distribué W3C, Collector et Jaeger

OpenTelemetry est maintenant configuré pour les processus API, worker et Scheduler : resource attributes service/environment, SDK avec `AlwaysOn`, BatchSpanProcessor borné et exporteur OTLP/HTTP activé uniquement lorsque `OBSERVABILITY_OTLP_ENDPOINT` est renseigné. FastAPI, HTTPX et SQLAlchemy sont instrumentés ; les sondes de santé et `/metrics` ne créent pas de spans serveur. Les hooks HTTP masquent les query strings, userinfo et IP distantes, y compris dans les attributs historiques `http.url` et `http.target`. L'arrêt ordonné vide la file d'export avant le shutdown.

Le broker Dramatiq/RabbitMQ personnalisé passe `traceparent` et `tracestate` dans les propriétés AMQP uniquement. Il filtre tous les autres headers, ne laisse pas l'option interne dans le corps du message, et le consommateur n'accepte jamais un contexte fourni dans le payload. Chaque tentative démarre une trace racine worker liée par span link à l'origine Scheduler ; les redélivraisons conservent la même origine. Les états success/error/cancelled sont consignés sans les messages d'erreur. Un test d'intégration réel a publié/consommé sur `stage_c_test`, ACK le message et vérifié le round-trip des en-têtes ; il supprime aussi la queue principale, la delayed queue et la dead-letter queue.

Le profil Compose facultatif `observability` comprend Prometheus v3.17.0, Collector Contrib 0.167.0 et Jaeger 2.23.0. Le Collector applique tail-sampling après 10 s (erreurs, latence ≥ 3 s, échantillon de base 10 %). Jaeger/Badger utilise un volume persistant et TTL 168 h ; le service démarre en UID 10001 après un init chown ponctuel. Le port Jaeger et le port Prometheus sont liés uniquement à loopback. Prometheus retient 15 jours/2 Go et scrape les trois composants. Les paramètres sont présents dans `.env.example` et `infrastructure/observability/README.md`; le profil reste désactivé. Aucun conteneur de production n'a été redémarré.

Validation du code et de l'infrastructure : **1 607 tests unitaires/architecture** réussis ; **21 tests d'intégration** réussis (PostgreSQL/RabbitMQ Stage C et nouveau round-trip de trace AMQP) ; Ruff check/format conformes ; Pyright **0 erreur, 0 avertissement, 0 information** ; `uv lock --check` conforme ; Compose, `promtool`, `otelcol-contrib validate` et `jaeger validate` réussis. Le test runner a dû recevoir explicitement `EVENTLINK_TEST_DATABASE_URL` visant `eventlink_stage_c_test` et `RABBITMQ_URL` visant `stage_c_test`, car ses valeurs par défaut ne ciblaient pas la base exigée par les tests destructifs ; leurs assertions de sécurité sont restées actives. Trois avertissements Pika concernent le futur retrait de `BlockingConnection` et ne sont pas des échecs de test.

Restent pour achever entièrement 5.18 : heartbeats/sondes de processus worker et Scheduler, métriques directes de profondeur/consommateurs RabbitMQ et du pool PostgreSQL, calibration des alertes, politique de purge Job History, tests de charge, panne de collecteur/broker/base, relecture du backlog et restauration. Le profil `observability` n'est pas activé et aucune PR/push n'est réalisée par cette tranche.


## 30 décembre 2026 — Heartbeats de processus, healthchecks et métriques infra

La migration `0030_process_heartbeats` ajoute `process_heartbeats`. Chaque processus Dramatiq worker enregistre son propre heartbeat via middleware après `worker_boot` et marque son arrêt après `worker_shutdown`. Le Scheduler possède son reporter autonome, lancé avant le loop APScheduler et arrêté dans `finally`. Les reporters ont un petit pool PostgreSQL sync dédié (1 connexion, pas d'overflow), un intervalle de 15 s, des timeouts bornés et une politique best-effort : une erreur d'observabilité ne bloque pas la file métier. Les lignes stale au-delà de 30 jours sont purgées au plus une fois par jour. Le couple rôle/service est validé et les labels exposés sont limités à `worker` et `scheduler`.

L'API `/metrics` expose le nombre de processus vivants par rôle, l'âge du heartbeat actif le plus ancien et la disponibilité de la lecture ; les PID et UUID ne sont jamais exportés. Le pool SQLAlchemy API exporte capacité configurée/maximale, checked-in, checked-out et overflow. Une commande de healthcheck vérifie les heartbeats en base : deux workers minimum et un Scheduler minimum. Compose applique ces checks avec une grâce de 45 s et fait dépendre le Scheduler d'un worker sain.

Le plugin intégré `rabbitmq_prometheus` est maintenant explicitement versionné dans `infrastructure/rabbitmq/enabled_plugins` et monté en lecture seule. Le scrape Prometheus interroge `rabbitmq:15692/metrics` sans publication de port externe. Le plugin est déjà activé dans le conteneur courant, et le contenu du fichier versionné correspond exactement au fichier chargé ; aucune commande d'activation et aucun restart n'ont été exécutés. Quatre cibles sont scrutées : API, RabbitMQ, Collector et Jaeger. Trois alertes de base supplémentaires couvrent heartbeat worker absent, backlog RabbitMQ supérieur à 1 000 messages et saturation du pool API au-delà de 90 % ; le groupe compte sept alertes provisoires.

Validation : **1 618 tests unitaires/architecture** et **22 tests d'intégration** réussis ; Ruff, formatage, Pyright (0 erreur) et `uv lock --check` réussis ; `docker compose --profile observability --profile automation config --quiet`, `promtool check config` (7 règles), `otelcol-contrib validate` et `jaeger validate` réussis. La migration 0030 et le test heartbeat ont utilisé uniquement `eventlink_stage_c_test`; le transport RabbitMQ utilise uniquement `stage_c_test`. Les trois avertissements Pika restent les dépréciations connues de `BlockingConnection`. Aucun service applicatif ou profil observability n'a été redémarré ou activé.

Restent à terminer pour fermer 5.18 : archiver/purger l'historique de jobs en préservant l'immutabilité et une piste d'audit ; livrer les dashboards Grafana et notifications Alertmanager ; calibrer les seuils avec trafic réel ; exécuter des tests de charge et de panne prolongée (DB, RabbitMQ, Collector), vérifier reprise du backlog et restauration.


## 30 décembre 2026 — Dashboard Grafana provisionné

Grafana OSS `13.4.1` entre dans le profil Compose opt-in `observability`. Les fichiers de provisioning configurent automatiquement Prometheus et Jaeger et chargent `opportunity-agent-overview` dans le dossier `Opportunity Agent`. Le dashboard rassemble 13 panneaux sur l'API (req/s, p95, 5xx), les workers/Scheduler (processus actifs et heartbeats), Job History (backlog, runs par statut), RabbitMQ (ready/unacked/consommateurs), PostgreSQL (pool et disponibilité). Rafraîchissement toutes les 30 secondes, fenêtre par défaut six heures.

La UI ne publie que sur `127.0.0.1:3000`, rôle anonyme `Viewer`, login form/Basic Auth/inscriptions/embedding désactivés. Les trois arborescences de provisioning sont read-only, les données Grafana sont dans un volume séparé. Le dashboard utilise uniquement la datasource Prometheus pour les séries ; Jaeger est provisionné pour l'exploration des traces.

Validation : JSON du dashboard, YAML provisioning, Compose, trois tests structurels ; runtime d'image réelle dans un conteneur éphémère isolé sans réseau : `/api/health` indique `database=ok`, version `13.4.1`, et `/api/search` retourne `opportunity-agent-overview`. Le conteneur temporaire a été supprimé. Aucun service Grafana du profil Compose n'a été démarré et aucun service existant n'a été redémarré.

Restent : rétention/archivage/purge Job History, notification Alertmanager, calibration des alertes, tests de charge et de panne/reprise/restauration.


## 30 décembre 2026 — Résilience en cas d'indisponibilité PostgreSQL et écritures concurrentes de heartbeats

Le reporter `ProcessHeartbeatReporter` est couvert dans le cas d'une panne PostgreSQL : l'upsert initial échoue, le reporter reste non bloquant, la tentative d'arrêt journalise l'état sans propager l'erreur, et le moteur est disposé proprement. Une panne du stockage de monitoring ne doit donc pas empêcher un worker ou Scheduler de commencer sa fonction ; sa readiness Docker reste toutefois non saine tant qu'un accès PostgreSQL vérifié n'est pas possible.

Le test PostgreSQL d'intégration démarre six reporters worker en parallèle avec des UUID indépendants, confirme les six lignes actives et l'augmentation équivalente de la métrique de liveness, puis arrête proprement les reporters. La suite complète passe avec **1 622 tests unitaires/architecture** et **23 tests d'intégration**. Les seuls avertissements sont les dépréciations Pika `BlockingConnection` déjà identifiées.

Aucune purge Job History n'est créée : la rétention, l'archivage et les conditions de purge des événements append-only doivent être définis avec les exigences d'audit et de sauvegarde avant toute suppression. Les reporters de heartbeat gardent leur cycle technique distinct de 30 jours.

### 2026-12-30 — Stress concurrentiel Job History renforcé

- Le test PostgreSQL réel `test_job_history_is_durable_idempotent_ordered_and_concurrency_safe` exerce maintenant 48 écritures concurrentes supplémentaires sur une même tâche, en plus du scénario initial à deux écrivains.
- Le test vérifie la conservation des 49 événements (événement initial inclus), l'absence de trous/duplicats dans les séquences 1–49 et la cohérence du compteur `last_event_sequence`.
- Exécution validée sur la base dédiée `eventlink_stage_c_test` : 1 test réussi. Aucun service applicatif n'a été redémarré.


### 2026-12-30 — Validation intégrale Monitoring & Job History

- Le runner d'intégration utilisait par défaut `eventlink_agent_test` et ne disposait pas du répertoire `infrastructure` du dépôt. Les tests Stage C étaient donc exécutés avec une configuration qui ne correspondait pas à leurs garde-fous. La validation a été relancée explicitement sur `eventlink_stage_c_test` et le vhost RabbitMQ `stage_c_test`, avec le dashboard Grafana présent dans l'espace de travail isolé du runner.
- Les tests ont été rendus importables de façon déterministe via le package `backend/tests`. Le test de panne du reporter heartbeat capture désormais directement les avertissements du logger concerné et restaure l'état global de logging, afin de ne pas dépendre d'une configuration résiduelle provenant d'autres tests.
- Validation complète : **1 645 tests réussis, 0 échec**, en 50,69 s. Trois avertissements Pika/Dramatiq signalent l'API dépréciée `BlockingConnection` ; ils n'affectent pas le résultat.
- Le test Job History inclut désormais 48 écritures concurrentes supplémentaires sur une seule projection, et confirme 49 événements ordonnés sans perte ni doublon.
- Contrôles complémentaires : Ruff `check` et `format --check` sur les 601 fichiers ; Pyright sur les six domaines configurés (0 erreur, 0 avertissement, 0 information) ; `uv lock --check` ; configuration Docker Compose validée ; Prometheus `promtool` valide la configuration et les sept règles ; validation OpenTelemetry Collector réussie.

### 2026-12-30 — Politique initiale de conservation Job History

- Formalisation d'une base technique différenciée : 90 jours en ligne puis archive externe jusqu'à 365 jours au total, avec horloge démarrant à `finished_at` pour les seuls jobs terminaux.
- Le lot doit préserver la projection et toute la timeline, inclure manifeste versionné et SHA-256, être stocké hors Git et être restauré avec vérification dans une base isolée avant toute purge.
- La purge reste explicitement désactivée : le trigger append-only demeure actif pour les rôles applicatifs ; toute opération future devra être administrative, traçable et bloquée si l'archive ou l'exercice de restauration échoue. Les lignes sont conservées en base à ce stade.


### 2026-12-30 — Export copy-only et vérificateur offline Job History

- Ajout de `archive_job_history.py` : export borné des jobs terminaux à partir d'un cutoff UTC, snapshot PostgreSQL `REPEATABLE READ READ ONLY`, sélection conservatrice des tâches sans parent/enfant actif, contrôle strict des séquences, export gzip JSONL versionné avec manifeste, SHA-256, permissions restrictives et curseur de reprise. Aucun `UPDATE`/`DELETE` en base.
- Ajout de `verify_job_history_archive.py` : vérification offline du format, checksum, comptes, identifiants, records et timelines complètes. Les lots identiques sont réutilisés uniquement après vérification d'intégrité.
- Tests unitaires de cutoff et répertoire privé : 3 réussis ; test PostgreSQL d'export, pagination, idempotence, corruption et non-destruction : 1 réussi ; Pyright sur le nouvel outil : 0 diagnostic.
- La restauration dans une base isolée et la purge contrôlée restent à implémenter ; l'export ne suffit pas à autoriser la suppression.


### 2026-12-30 — Restauration additive Job History

- Ajout de `restore_job_history_archive.py` : vérification par défaut, écriture uniquement avec `--apply` et variable `EVENTLINK_RESTORE_DATABASE_URL` ciblant un nom de base réservé `*_restore` / `*_restore_test`.
- L'import respecte les relations parent → enfant, réinsère les événements après les projections, n'effectue aucun UPDATE/DELETE et accepte uniquement les doublons strictement identiques. Toute collision de contenu, de séquence ou référence parent absente annule la transaction.
- Exercice PostgreSQL réel sur la base isolée `eventlink_job_history_restore_test` : un job et trois événements restaurés ; seconde exécution idempotente (zéro insertion supplémentaire). La base source demeure inchangée.
- La purge des lignes sources reste désactivée ; aucune donnée n'est supprimée.



### 2026-12-30 — Alertmanager et routage des alertes Prometheus

- Ajout du service Alertmanager `quay.io/prometheus/alertmanager:v0.35.1` dans le profil optionnel `observability`, volume dédié, interface loopback et healthcheck `/-/ready`. La version 0.35.1 est la dernière release disponible à la date de cette validation.
- Prometheus transmet les alertes à `alertmanager:9093`. La configuration par défaut accepte les alertes sans intégration de sortie ; aucune notification externe n'est annoncée ni envoyée sans destination privée approuvée. Un exemple webhook `.invalid` est fourni séparément.
- Un service ponctuel initialise le volume avec UID/GID 65534 afin que le processus `nobody` d'Alertmanager puisse écrire sans exécuter le serveur en root. Validation amtool des deux configurations, Compose, promtool et smoke runtime isolé : conteneur `healthy`, routes `/-/healthy`, `/-/ready` et `/api/v2/status` en HTTP 200.
- Aucun endpoint webhook réel, aucune adresse e-mail et aucun secret n'ont été inventés ou ajoutés. Le profil observability n'a pas été activé dans l'environnement Compose principal.
