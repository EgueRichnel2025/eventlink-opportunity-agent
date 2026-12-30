# EventLink / Akin — matrice de suivi de l’implémentation

**État au 28 décembre 2026.** Document de suivi dérivé de `CONCEPTION_AGENT.md`, du journal d’implémentation, du code, des tests et de l’état runtime local. Il ne remplace pas la conception et ne crée aucune nouvelle décision produit.

## 1. Synthèse

Le projet est en phase 5 (implémentation et validation), et non plus en phase de conception. L’Opportunity Agent possède déjà un socle backend significatif : gouvernance des sources, connecteurs, collecte asynchrone, Source Items versionnés, assertions/preuves, projection canonique et matching post-canonique. Le Validation Engine pré-canonique Stage A a été construit le 27 décembre, Stage B le 28 décembre, et le raccordement Stage C au worker est maintenant réalisé localement.

Les principaux écarts restants sont : profils de validation approuvés, tests PostgreSQL/RabbitMQ de bout en bout, métriques/dashboard opérationnels, moteur AI Analyzer générique, recommandations personnalisées, veilles persistantes, RAG/assistance de connaissance et synchronisation événementielle complète avec EventLink. Le gate Stage C reste désactivé par défaut.

### État technique observé

| Élément | État constaté |
|---|---|
| Opportunity Agent | `main`, arbre propre avant cette mise à jour documentaire, 218 commits devant `origin/main` |
| EventLink | `main`, 22 commits devant `origin/main`, 11 fichiers modifiés préexistants |
| PostgreSQL local | Alembic `0026_source_item_deduplication_decisions` |
| Docker Compose | API, PostgreSQL, RabbitMQ healthy ; worker et scheduler actifs |
| API | `/health/ready` retourne `ready` |
| Catalogue authentifié | HTTP 200 ; 10 fiches sur la page testée, toutes Grants.gov |
| Auth service EventLink ↔ Agent | configurée des deux côtés ; jetons localement comparés et identiques |
| Tavily | source id Akin identique au registre ; clé chargée ; statut local `APPROVED/ENABLED` |
| X direct dans Akin | désactivé ; aucun source id X configuré côté EventLink |

Les 11 fichiers modifiés d’EventLink existaient avant cet audit. Ils ne doivent pas être écrasés ni commités en bloc.

### Tests exécutés pendant cet audit

| Périmètre | Résultat |
|---|---:|
| Stage A / Source Item validation | 9 réussis |
| Stage B / décision pré-canonique (ciblé domaine, use case, persistance) | 18 réussis |
| X provider + configuration + routes Web Search (offline) | 24 réussis |
| Backend EventLink | 60 réussis, 40 avertissements de dépréciation tiers |
| Flutter EventLink | 28 réussis |
| Suite qualité complète Opportunity Agent | 1 325 réussis, 12 tests PostgreSQL dédiés ignorés ; couverture 86,73 % |

Les 24 tests X sont entièrement hors ligne et ne contactent pas X. Les 12 tests d’intégration PostgreSQL dédiés sont ignorés faute de base réservée `_test` ; le DDL et la migration 0026 ont néanmoins été validés et appliqués à la base de développement locale. Aucun appel payant X ni nouvel appel Tavily n’a été lancé pendant cet audit.

## 2. Sources et gouvernance

| Source | Gouvernance | Disponibilité | Usage actuel | Reste à faire |
|---|---|---|---|---|
| Grants.gov | `APPROVED`, v3 | `ENABLED` | source principale du catalogue Akin | élargir et mesurer couverture/fraîcheur ; évaluer les catégories pertinentes Afrique/Bénin |
| EU Funding & Tenders | `APPROVED`, v2 | `ENABLED` | collecte interne ; exclue du catalogue public | `REDISTRIBUTE_CONTENT` absent : aucune diffusion sans autorisation distincte |
| Tavily | `APPROVED`, v2 | `ENABLED`, v8 | recherche Web transitoire Akin | borner les requêtes/crédits et mesurer la couverture ; solde gratuit non vérifié |
| X API Recent Search | `APPROVED`, v2 | `UNSET` | aucun appel Akin direct | rester désactivé : pay-per-use, aucun budget autorisé |
| Brave Search | `APPROVED`, v2 | `UNSET` | aucun adaptateur/binding actif | carte bancaire et droits de rétention/affichage à résoudre ; ne pas activer |
| RSS/Atom | parsing générique présent | par flux | aucun flux tiers activé par défaut | revue des droits et scopes pour chaque flux avant activation |

Le scope Tavily et le scope X sont limités à `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`. Pour X, aucun droit de stockage, d’analyse du contenu, de récupération détaillée ou de redistribution n’a été accordé.

Points régionaux :
- Pas de connecteur direct LinkedIn ou Facebook opérationnel. Tavily peut découvrir indirectement des pages publiques indexées, sans garantie de couverture.
- DBAU nécessite une autorisation écrite ; EURAXESS ne présente pas d’API publique de lecture équivalente à son mécanisme d’import.
- Opportunity Desk et Opportunities for Africans RSS restent à examiner individuellement.
- Exa et Serper ne sont pas intégrés : les quotas sans carte ne lèvent pas les incertitudes contractuelles d’affichage/réutilisation.
- Aucun courrier, formulaire ou contact externe n’a été envoyé pendant cet audit.

## 3. Matrice des composants

| Composant | État réel | Travail restant |
|---|---|---|
| Source Manager / gouvernance | Partiellement réalisé : registre versionné, API admin, scopes et états opérationnels | politiques d’activation, budgets, revues périodiques et administration opérationnelle |
| Connecteurs / recherche multi-sources | Partiellement réalisé : Grants.gov, EU Funding & Tenders, Tavily ; adaptateur X présent mais inutilisé ; parsing RSS/Atom disponible | étendre seulement les sources gratuites/autorisées ; benchmark FR/EN Bénin/Afrique ; mesurer la couverture |
| Search Planner | Partiellement réalisé : planificateur Akin côté EventLink et recherche multi-familles | finir l’expansion déterministe FR/EN et les règles de coût ; bâtir le planner autonome prévu côté Agent |
| Ingestion Engine | Réalisé pour les connecteurs actifs | généraliser aux autres connecteurs et valider idempotence, reprise et fraîcheur |
| Extraction assertions/preuves | Partiellement réalisé : extracteurs déterministes Grants.gov/EU, assertions liées aux versions | généraliser sans inférer les faits absents |
| AI Analyzer générique de l’Agent | Non réalisé comme composant général ; les extracteurs déterministes existent | construire l’analyseur derrière des ports interchangeables, avec preuves, incertitudes, versions et budgets |
| Validation Engine Stage A | Réalisé localement et raccordé par Stage C ; assessment immuable et idempotent | aucun profil n’est approuvé ; gate désactivé par défaut |
| Validation Engine Stage B | Réalisé localement et raccordé par Stage C ; quatre décisions pré-canoniques persistées | revue des règles d’identité fiables et des cas ambigus ; migration 0026 |
| Validation Engine Stage C | RÉALISÉ LOCALEMENT, GATE DÉSACTIVÉ PAR DÉFAUT | orchestration par catégorie, CREATE_NEW, LINK_TO_EXISTING versionné, revue durable, curseur et logs structurés ; tests PostgreSQL E2E/métriques encore à faire |
| Profils de validation | API propriétaire réalisée ; proposition DRAFT `scholarship/general` préparée en fichiers, non insérée en base ; contrôle sémantique `Others`/portée candidat implémenté et testé | authentifier le propriétaire pour créer le DRAFT en registre ; revue métier et jeu de cas annotés ; décider séparément les grants d’autorité ; aucune approbation ni activation |
| Matching existant | Partiel, après projection canonique | le matching actuel ne remplace pas le Stage B pré-canonique ; vérifier sémantique et réutiliser les signaux fiables |
| Opportunity Engine / projection canonique | Partiellement réalisé depuis assertions explicites | retarder création/révision jusqu’à validation et décision de déduplication ; généraliser |
| Catalogue d’opportunités | Partiellement réalisé : GET authentifié, pagination, attribution | EU exclu faute de `REDISTRIBUTE_CONTENT` ; valider diffusion multi-source seulement après permissions |
| Recommandations personnalisées | Non réalisé comme moteur persistant | profils/préférences, matching utilisateur-opportunité, explications, recalcul, versions, diff et idempotence |
| Veilles personnalisées | Non réalisées de bout en bout | créer/modifier/suspendre/révoquer les veilles, déclencheurs, coalescence, recalcul et quotas |
| Notifications / suivi candidature | Non réalisés pour les opportunités | contrats événementiels, notifications de nouvelles offres/changements/échéances, suivi explicite |
| Knowledge Retrieval / RAG | Non réalisé | ingestion documentaire, chunking, embeddings, pgvector, FTS + vecteurs, RRF, citations vérifiées |
| Assistance de connaissance côté Agent | Non réalisée | interroger preuves/catalogue, expliquer/comparer avec citations, signaler contradictions et s’abstenir |
| Chat Akin côté EventLink | Partiellement réalisé | finaliser les parcours UX, clarification, erreurs, historique et tests E2E ; ne pas confondre avec le RAG Agent |
| Adaptateur / synchronisation EventLink | Partiellement réalisé : client sortant vers Agent, lecture catalogue et Bearer | synchronisation Agent → EventLink, outbox/inbox, webhooks signés, confirmation métier et réconciliation |
| Scheduler / worker / orchestration | Socle actif : APScheduler, Dramatiq, RabbitMQ | diagnostiquer jobs manqués/pertes RabbitMQ des logs ; tester reprises, leases et séquence post-ingestion |
| Monitoring / job history | Socle présent, validation opérationnelle incomplète | alertes, tableaux de bord, rétention, traces et procédures de diagnostic |
| Sécurité / sauvegardes / résilience | Partiellement réalisé : gouvernance, egress, secrets hors Git, migrations, auth service | tester backups/restores, reprise incident, audits complets, charge et RPO/RTO |
| Interface Flutter | Partiellement réalisée ; 28 tests passés | inspecter les 11 fichiers modifiés, vérifier rendu et interactions, tests bout en bout |

## 4. Validation Engine : ordre exact de reprise

### Stage A — réalisé et raccordé localement
- Assessment indépendant du Source Item, sans FK vers CanonicalOpportunity.
- Liens vers la version Source Item, le lot d’extraction, la révision de gouvernance et le profil exact.
- Résultat immuable, append-only et idempotent ; absence de profil explicitement non acceptée.
- Migration locale 0025 appliquée ; tests ciblés réussis.

### Stage B — réalisé et raccordé localement
- Le use case relit l’assessment Stage A exact et n'effectue aucune recherche si la validation n'est pas `ACCEPTED_FOR_DEDUPLICATION`.
- Il récupère des canoniques candidats avant projection, compare uniquement les assertions explicites déclarées fiables par le connecteur et conserve les titres/organisateurs/scores comme signaux de récupération.
- Il produit `CREATE_NEW`, `LINK_TO_EXISTING`, `AMBIGUOUS`, `REVIEW_REQUIRED` et les snapshots d'éléments/preuves associés.
- Un lien exige un identifiant fiable commun et un seul canonique courant ; une création nouvelle exige l’absence de candidat ou que chaque candidat soit distinct de façon explicite.
- La migration 0026 et la persistance idempotente sont en place. Le worker consomme maintenant le résultat Stage B avant la projection.

### Stage C — raccordé localement, non activé
- Catégorie candidate calculée par le même classifieur déterministe et le même lot d'assertions que le projecteur.
- Pour une catégorie explicitement activée : extraction → Stage A → Stage B → création, lien canonique ou mise en revue avant projection.
- `CREATE_NEW` passe au projecteur ; `LINK_TO_EXISTING` ajoute une source par révision canonique sans fusionner de champs descriptifs non validés.
- `NO_APPROVED_PROFILE`, `NEEDS_REVIEW`, `INSUFFICIENT_EVIDENCE`, `AMBIGUOUS` et `REVIEW_REQUIRED` sont persistés et n'empêchent pas la progression du curseur. Les erreurs techniques/concurrence empêchent toujours l'avancement.
- Paramètres worker/Compose : `VALIDATION_ENGINE_ENFORCED_CATEGORIES` (CSV, vide par défaut) et `VALIDATION_ENGINE_CONTEXT_KEY` (`general`). Catégories prises en charge : scholarship, fellowship, internship, training, business_support et research_funding. Les autres restent sur le chemin legacy explicite.
- Logs structurés présents ; tests ciblés de workflow présents. Restent : tests PostgreSQL/RabbitMQ de bout en bout, compteurs/métriques et dashboard. Aucun profil n'est approuvé et aucune catégorie n'est activée.

Le Stage D (assessment consolidé après projection canonique) est optionnel et distinct du résultat pré-canonique par Source Item.

## 5. Priorités

| Priorité | Livrable | Critère de sortie |
|---|---|---|
| P0 | Audit et synchronisation documentaires | TERMINÉ pour le relevé du 28 décembre : matrice créée, conception et notes de gouvernance actualisées ; continuer à mettre à jour le journal après chaque lot |
| P1 | Stage B | TERMINÉ localement : quatre décisions, identifiants explicites, candidats/preuves persistés et raccordement Stage C |
| P2 | Profil `scholarship/general` | proposition DRAFT et payload validé ; politique sémantique locale versionnée/testée ; création en registre après authentification propriétaire, revue métier/cas annotés et décision distincte sur les grants d’autorité |
| P3 | Stage C | TERMINÉ localement ; prochaine étape : tests PostgreSQL/RabbitMQ E2E, métriques et revue de rollout |
| P4 | Sources gratuites | Tavily sous plafond, requêtes FR/EN bornées, benchmark Bénin/Afrique/international |
| P5 | Catalogue multi-source | chaque source visible possède les scopes de redistribution ; attribution/pagination validées |
| P6 | AI Analyzer | extraction multi-connecteurs fondée sur des preuves et incertitudes |
| P7 | Recommandations et veilles | recommandations versionnées, explicables et recalculables ; notifications |
| P8 | RAG et assistance | recherche hybride, citations localisables, comparaison et abstention vérifiables |
| P9 | Synchronisation et industrialisation | webhooks/outbox/reconciliation, sauvegardes, observabilité, sécurité et charge |

### Dépendances non négociables
- Aucun gate de validation sans profil approuvé pour la catégorie concernée.
- Aucun résultat EU dans le catalogue public sans `REDISTRIBUTE_CONTENT` explicite.
- Aucun appel direct X payant sans accord explicite de budget ; il reste désactivé.
- Un quota gratuit annoncé ne vaut pas autorisation contractuelle de stockage ou d’affichage.
- Le choix QwenCloud mentionné dans la conception doit être réévalué face à la préférence sans budget avant activation ; comparer une option locale ou réellement gratuite.

## 6. État Git et précautions
- Opportunity Agent était propre avant cette mise à jour documentaire ; 218 commits devant `origin/main`.
- EventLink a 11 fichiers modifiés préexistants et 22 commits devant `origin/main`. Ne pas utiliser `git add .`.
- Aucun push réalisé pendant l’audit.
- Identité Git actuelle conservée : `Richnel EGUE <richnelegue@gmail.com>`. Le profil Remote Desktop `richnelegue@proton.me` est distinct.
- Secrets et `.env` restent hors Git.

## 7. Documents de référence
- `CONCEPTION_AGENT.md` — vision, architecture et scénarios cibles.
- `docs/development/implementation-log.md` — historique des réalisations.
- `docs/development/validation-engine-pipeline-integration-v1.md` — transition Stage A–D.
- `docs/development/opportunity-evidence-assessment-v1.md` — validation/proofs canonique.
- `docs/development/opportunity-validation-taxonomy-proposal-v1.md` — proposition non approuvée.
- `docs/source-governance/2026-12-27-next-source-expansion-assessment.md` — sources et droits.
- `docs/source-governance/2026-12-27-tavily-search-provider.md` — Tavily.
- `docs/source-governance/2026-12-28-x-api-recent-search-provider.md` — X.
- `docs/integration/multi-source-catalog.md` — catalogue et permissions.

**Prochain point de reprise : définir les règles des premiers profils de validation (champs requis/critiques et preuves autorisées), puis les préparer en DRAFT pour revue. Ne pas activer le gate avant une approbation explicite et les tests PostgreSQL/RabbitMQ de bout en bout. Ne pas recommencer Stage A, Stage B, Stage C, les connecteurs opérationnels ni les études de sources déjà documentées.

## Mise à jour Stage B — 28 décembre 2026

Stage B est implémenté localement et raccordé par Stage C dans Opportunity Agent. La base locale est à la révision Alembic `0026_source_item_deduplication_decisions` ; la table de décisions et la table d'assessments Source Item sont encore vides. Le worker orchestre validation puis déduplication avant projection pour les catégories explicitement activées ; l'allowlist est vide, donc le gate reste désactivé. Aucun profil de validation n'est créé ou approuvé. Pour une catégorie activée sans profil, l'item est conservé en `NO_APPROVED_PROFILE` / `REVIEW_REQUIRED` sans projection ; les erreurs techniques ne font pas avancer le curseur.


## Mise à jour Stage C — 28 décembre 2026

Le worker Opportunity Agent orchestre désormais Stage A et Stage B avant toute projection pour les catégories présentes dans `VALIDATION_ENGINE_ENFORCED_CATEGORIES`. La configuration est transmise explicitement au conteneur worker via Compose et reste vide par défaut. Aucun profil n'a été créé/approuvé et aucune catégorie n'est activée.

- `CREATE_NEW` → projecteur canonique existant. `LINK_TO_EXISTING` → append d'une révision canonique qui attache la nouvelle provenance sans remplacer les champs descriptifs.
- Décisions non acceptées/ambiguës → validation et déduplication persistées, projection ignorée, curseur autorisé à avancer. Erreur technique/concurrence → exception conservée, curseur non avancé.
- Tests ciblés Stage C : 66 réussis (configuration, classifieur de routage et orchestration worker). Contrôle qualité complet : **1 340 réussis, 12 PostgreSQL dédiés ignorés**, couverture **86,69 %**. Ruff lint/format, Pyright strict (0 diagnostic), lock et DDL Alembic offline : succès.
- `docker compose config --quiet` passe. Les conteneurs API, PostgreSQL, RabbitMQ, scheduler et worker sont restés actifs ; aucun redémarrage ni rebuild n'a été déclenché. Base locale : 0 profil, 0 profil approuvé, 0 assessment Stage A, 0 décision Stage B.
- Le chemin legacy reste explicite pour les catégories non activées. Ne jamais activer une catégorie tant que son profil exact catégorie/contexte n'est pas approuvé. Les 12 tests PostgreSQL dédiés restent à exécuter avec une URL vers une base réservée suffixée `_test`.


## Mise à jour profils de validation — 28 décembre 2026

Une proposition DRAFT `scholarship/general` est préparée dans `docs/development/validation-profiles/`. Le payload de création passe le schéma HTTP. Il comprend quatre champs requis (`opportunity.title`, `opportunity.identifier`, `eligibility.applicant_types`, `eligibility.description`) et trois champs critiques (titre, identifiant officiel et types de candidats). La base contient 3 opportunités SCHOLARSHIP distinctes (5 snapshots versionnés), avec des cas institutionnels et des valeurs génériques `Others` : cela impose un contrôle sémantique avant toute approbation.

Le DRAFT n'est pas encore inséré dans PostgreSQL : l'API propriétaire exige un Bearer JWT vérifié et aucun Bearer propriétaire n'est présent dans la session Desktop Commander. Aucun contournement SQL/acteur synthétique n'a été utilisé. Le registre reste à 0 profil. Grants.gov est approuvé pour la collecte mais son autorisation courante ne possède aucun grant d'autorité par champ ; aucun grant n'a été ajouté. Le gate Stage C reste désactivé.


## Mise à jour du contrôle sémantique scholarship — 28 décembre 2026

Le contrôle lexical déterministe des candidats bourse a été implémenté dans `ScholarshipApplicantScopePolicy` (`scholarship-applicant-scope-v2`) puis branché dans `SourceItemValidationPolicy` (`source-item-evidence-validation-v3-scholarship-scope`). Il distingue les types individuels explicitement nommés, les types institutionnels et les valeurs génériques/inconnues. Pour `Others`/`Unrestricted`, la description doit relier explicitement les personnes/étudiants au dépôt de candidature ; une simple mention d'étudiants bénéficiaires ne suffit pas. Les portées institutionnelles et les cas non résolus sont routés vers `NEEDS_REVIEW` avec des raisons stables.

Les quinze nouveaux scénarios ciblés sont intégrés au module de politique Source Item ; **31 tests** de ce module passent. Ruff lint/format et Pyright ciblé passent à zéro diagnostic. Ce contrôle reste une première barrière lexicale, à évaluer sur des cas annotés réels FR/EN ; il ne certifie pas l'éligibilité personnelle et ne remplace pas la revue métier. Le DRAFT n'est toujours pas inséré dans PostgreSQL : seule l'API officielle propriétaire pourra le créer avec son Bearer JWT. Aucun grant d'autorité n'a été accordé, aucun profil n'est approuvé, aucune catégorie n'est activée et aucun push n'est effectué.

Qualité globale après le contrôle sémantique : la suite complète donne **1 355 tests réussis et 12 tests PostgreSQL dédiés ignorés** (base `_test` non configurée). `ruff check .` passe ; Pyright global est à **0 erreur, 0 avertissement, 0 information**. `ruff format --check` passe sur les cinq fichiers Python touchés ; le contrôle global détecte une mise en forme préexistante dans `migrations/versions/0006_source_discovery_cursors.py`, laissée intacte car hors périmètre. `git diff --check` est contrôlé avant commit.


## Mise à jour corpus de portée des demandeurs — 28 décembre 2026

Deux jeux de données distincts sont maintenant versionnés : 49 scénarios synthétiques FR/EN et 3 observations dérivées des snapshots Grants.gov locaux (notices 26-503, 25-514 et DE-FOA-0002265). Les notices 26-503 et 25-514 ont un type `Others`, mais leur section `Who May Submit Proposals` désigne les institutions ; les sections `Who May Serve as PI` décrivent les personnes pouvant diriger le projet, pas les demandeurs officiels. Le troisième record identifie directement les établissements et ne possède pas de description d'éligibilité extraite.

`ScholarshipApplicantScopePolicy` parse désormais la liste explicitement introduite par `Proposals may only be submitted by the following:` et s'arrête avant les sections PI/personnel. Les trois observations source-dérivées et les 49 cas synthétiques passent dans le module ciblé, qui compte **71 tests** avec les contrôles génériques de politique et de provenance. Le corpus réel reste limité à trois fiches principalement américaines ; il ne constitue pas un échantillon représentatif Afrique/Bénin et ne doit pas être utilisé comme certification d'éligibilité individuelle.


## Mise à jour rubriques de demandeurs FR/EN — 28 décembre 2026

La politique prend désormais en charge les rubriques explicites `Eligible Applicants`, `Who Can Apply?`, `Who May Apply?`, `Candidats admissibles`, `Demandeurs admissibles` et `Qui peut déposer une demande ?`. Elle borne le bloc avant les titres liés aux rôles PI/personnel et filtre les mots d'institutions employés comme lieu d'inscription (`students enrolled at universities`) ou comme adjectif (`university students`). Le corpus synthétique est passé à **49 cas**, en plus des **3 observations Grants.gov** ; le module ciblé compte **71 tests**.


## Versionnement des politiques de portée scholarship — 28 décembre 2026

Après l'extension FR/EN et la lecture des rubriques applicant/submitter, les versions ont été incrémentées : `ScholarshipApplicantScopePolicy.VERSION = scholarship-applicant-scope-v2` et `SourceItemValidationPolicy.VERSION = source-item-evidence-validation-v3-scholarship-scope`. La version de la sous-politique scholarship est désormais incluse explicitement dans la `evaluation_key`. Une modification ultérieure de cette sous-politique rend donc l'identité de l'évaluation différente, même si la version de la politique englobante reste constante. Les anciens assessments sont conservés sans réécriture. Le module ciblé passe **71 tests** ; la suite complète backend est relancée après ce changement.


## Observations officielles Bénin/Afrique — 28 décembre 2026

Un troisième corpus, `scholarship_benin_africa_observed_cases.json`, rassemble **9 observations officielles** : bourse chinoise DBAU 2027-2028, bourse Chine/OCI, bourses BID 2027-2028, allocations UPB 2026-2027, bourse algérienne universitaire (historique), Mastercard Foundation Scholars Program, guidance Erasmus Mundus de Campus France Bénin, appel 2026-2027 de l'Université panafricaine (historique) et bourse Mandela Rhodes 2028 (ouverture programmée). Pour chaque cas, le corpus conserve source officielle, citation de portée, canal de dépôt, deadline si publiée et état temporel au 28 décembre 2026.

Ces observations couvrent trois situations distinctes : dépôt individuel réceptionné par l'administration béninoise (DBAU), candidature individuelle sur le portail du bailleur (BID/CampusChina), et candidature individuelle gérée par un partenaire ou une fondation (Mastercard, Erasmus Mundus, Mandela Rhodes, PAU). Elles testent aussi les dossiers historiques fermés et la fenêtre future Mandela Rhodes 2028. Le cas des allocations UPB confirme qu'un nom d'université peut décrire l'affiliation du candidat, pas un demandeur institutionnel. Le corpus reste un échantillon et ne certifie pas une éligibilité personnelle.

La politique courante est `scholarship-applicant-scope-v5` / `source-item-evidence-validation-v6-scholarship-scope`. Elle distingue les termes de candidat/ressortissant/boursier et ignore les noms d'universités lorsqu'ils sont une affiliation du type candidat (« étudiants allocataires des Universités publiques »). Le module ciblé compte **89 tests** : 55 synthétiques, 3 Grants.gov, 9 Bénin/Afrique et les tests transversaux de provenance, dates et versionnement.


## Extension AIMS / DAAD / AfDB — 28 décembre 2026

Le corpus source-dérivé Bénin/Afrique passe de 9 à **12 observations** avec : AIMS AI for Science 2027-2028 (ouverture annoncée le 4 janvier 2027, échéance 8 mars), DAAD In-Country/In-Region pour l'Afrique subsaharienne (échéance 21 décembre 2026, cas historique fermé), et Japan Africa Dream Scholarship de la Banque africaine de développement (le candidat sollicite individuellement une admission auprès d'une université partenaire, qui évalue et endosse les candidats vers l'AfDB ; aucun appel courant ni deadline n'est affirmé). Le corpus couvre désormais 55 scénarios synthétiques, 3 observations Grants.gov et 12 observations Bénin/Afrique. Module ciblé : **92 tests réussis**.


## Audit autonome des corpus — 28 décembre 2026

`backend/scripts/validation/audit_scholarship_corpora.py` fournit maintenant un contrôle offline des trois corpus : version de schéma/type, identifiants uniques, champs annotés, URL HTTPS, dates ISO et cohérence des échéances avec l'état temporel. L'exécution de référence depuis `backend/` donne 56 scénarios synthétiques + 3 observations Grants.gov + 12 observations Bénin/Afrique = **71 entrées**. Le validateur ne fait aucun appel réseau et ne dépend pas de PostgreSQL. Les tests unitaires du validateur couvrent les corpus courants, les doublons, les dates historiques incohérentes, les ouvertures programmées incomplètes, les échéances indues pour un programme sans appel et les références invalides.


## Durcissement temporel et provenance des corpus — 28 décembre 2026

Le validateur offline contrôle désormais aussi l'ordre entre ouverture et échéance, interdit une date d'ouverture future pour un appel déjà `open`/`closed_historical`, exige une ouverture explicite pour `scheduled_opening`, interdit une date de publication après `observed_at`, et valide les URLs de la source, du document et des références secondaires comme des URLs HTTPS pleinement qualifiées. Le module d'audit compte **11 tests unitaires** couvrant ces rejets. Le script confirme désormais **71 entrées** réparties dans les trois corpus.


## Agrégation de plusieurs sections Who May Submit — 28 décembre 2026

Le parseur ne s'arrête plus au premier bloc `Who May Submit Proposals` : il agrège tous les blocs de demandeurs et continue d'ignorer les sections PI/personnel. Un nouveau scénario synthétique couvre un avis avec une piste de candidature individuelle, une section PI intermédiaire et une seconde piste institutionnelle ; la combinaison est routée vers `NEEDS_REVIEW` pour conflit plutôt que validée sur le premier bloc uniquement. Versions courantes : `scholarship-applicant-scope-v6` / `source-item-evidence-validation-v7-scholarship-scope`. Corpus : **56 synthétiques + 3 Grants.gov + 12 Bénin/Afrique = 71 entrées**. Module ciblé : **93 tests** ; audit offline : **11 tests**.


## Extension des observations officielles en Afrique de l'Ouest — 28 décembre 2026

Le corpus `scholarship_benin_africa_observed_cases.json` passe de 12 à **18 observations source-dérivées** avec six notices supplémentaires : MEXT Japon 2027 pour les candidats togolais (date limite historique : 3 juin 2026 à 16 h), Stipendium Hungaricum relayé par le Federal Ministry of Education Nigeria (date de transmission nationale au Department of Scholarship Awards : 28 décembre 2026, sans heure précisée), bourse de premier cycle du Kwara State Scholarship Board (historique, 8 novembre 2026), Stipendium Hungaricum relayé par la Ghana Scholarships Authority (date nationale : 16 janvier 2027), bourses saoudiennes relayées par l'autorité ghanéenne (historiques, 28 octobre 2026 malgré un badge de page encore « Open ») et appel DAAD/UDS au Ghana pour le MPhil Agricultural Economics (historique, 12 novembre 2026).

Le parcours Stipendium Hungaricum distingue explicitement l'échéance de l'autorité nationale et l'échéance générale de la plateforme hongroise : la prolongation internationale au 1er février 2027 ne remplace pas la date nationale ghanéenne du 16 janvier ni la transmission au DSA nigérian datée du 28 décembre. Le nouveau statut `deadline_on_observation_date` permet de conserver une date limite égale à `observed_at` sans supposer une heure de clôture ni imposer un verdict temporel prématuré. Un contrôle dédié exige l'égalité de date et la présence d'une deadline explicite.

Les 18 observations restent des cas individuels au regard des avis et procédures cités ; les dépôts réceptionnés par une administration, une ambassade ou une université ne transforment pas ces organismes en demandeurs à la place du candidat. Le cas Ghana/Arabie saoudite conserve une annotation spécifique sur le badge d'état périmé. Les tests source Item passent **103 cas** et les tests de l'audit hors ligne **15 cas**. Le corpus totalise désormais 56 scénarios synthétiques + 3 observations Grants.gov + 18 observations officielles = **77 cas**.

Aucune version de politique métier n'a été changée par ce lot : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil général demeure DRAFT, les grants d'autorité sont vides et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git ne sont réalisés.


## Extension GETFund / PWASI au corpus scholarship — 28 décembre 2026

Le corpus source-dérivé officiel passe de 18 à **20 observations** avec deux notices de la Ghana Education Trust Fund et de la Ghana Scholarships Authority : (1) GETFund Local Scholarships 2026/2027, dont la date de clôture initiale du 27 novembre 2026 a été officiellement prolongée au 11 décembre 2026 ; (2) Presidential West African Scholarship Initiative (PWASI) 2026, qui propose des bourses aux citoyens des autres États CEDEAO, avec trois places prévues pour le Bénin, le Togo et le Nigeria. PWASI exige une candidature personnelle et une demande d'admission dans un établissement public ghanéen, suivies d'une présélection puis d'une nomination par l'agence nationale ; la date limite d'endossement national est le 30 août 2026.

Les deux cas sont historiques au 28 décembre 2026 et sont classés comme candidatures individuelles. Les tests ciblés confirment que les deux observations passent la politique de portée et la vérification de provenance. Le corpus total est maintenant de **56 scénarios synthétiques + 3 observations Grants.gov + 20 observations officielles = 79 cas**. Les tests ciblés passent **120 tests** ; l'audit offline confirme 56 + 3 + 20 = 79.

Aucune politique métier n'a été modifiée : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil général reste DRAFT, aucun grant d'autorité n'est ajouté, le gate Stage C reste désactivé. Aucun changement PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Extension Burkina Faso / Togo / Sénégal / Côte d’Ivoire — 28 décembre 2026

Le corpus `scholarship_benin_africa_observed_cases.json` passe de 20 à **31 observations officielles** avec onze cas supplémentaires : cinq parcours ouverts sur le portail SIGOBS du MESFPT au Burkina Faso (deux bourses spécifiques et trois bourses d’excellence, tous affichés avec une clôture au 15 janvier 2027) ; les bourses indiennes AYUSH/ICCR relayées aux étudiants togolais par l’Université de Kara (appel historique, échéance 15 mai 2026) ; l’appel EISMV de Dakar pour douze bourses de master en santé et productions animales, réservé aux candidats sénégalais (historique, 15 décembre 2026 à 17 h) ; deux appels burkinabè de bourses nationales de licence 2026-2027, quatre places à 2iE et cinq à l’ESMT, réservés aux bacheliers burkinabè de 2026 (historiques, clôture 1er novembre 2026 à 23 h 59) ; enfin deux observations de guidance du ministère ivoirien pour les procédures de bourse en Côte d’Ivoire et hors du pays. Ces deux dernières ne comportent pas de fenêtre d’appel actuelle et sont explicitement classées `programme_guidance_no_current_call`.

Le corpus combiné totalise désormais **56 scénarios synthétiques + 3 observations Grants.gov + 31 observations officielles = 90 cas**. Le module de portée `test_source_item_validation_policy.py` compte **116 tests** ; les 15 tests du validateur hors ligne restent inchangés, soit **131 tests ciblés** exécutés ensemble. L’audit autonome confirme 56 + 3 + 31 = 90 entrées. Les deux procédures ivoiriennes ne possèdent aucune échéance publiée ; aucune date n’a été inventée.

Aucune politique métier n’a été modifiée : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil général demeure DRAFT, aucun grant d’autorité n’est accordé et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git n’ont été réalisés.


## Extension Niger / Liberia / Sierra Leone / Guinée — 28 décembre 2026

Le corpus officiel de portée scholarship passe de 31 à **39 observations** avec huit notices supplémentaires. Au Niger, le MFPTE décrit 24 concours professionnels pour 218 bourses 2026-2027 ; la liste des candidats autorisés est publiée le 22 décembre et les épreuves sont reportées au 9 janvier 2027. Comme les candidatures sont closes mais que la sélection n’est pas terminée, le corpus ajoute l’état `application_closed_selection_pending`, qui exige un `selection_event_date` futur et n’impose aucune date limite de candidature non publiée.

Cinq observations libériennes sont ajoutées : Government of Liberia Local Scholarship 2026-2027 (prolongation jusqu’au 30 novembre), MOA-GVL Agriculture Scholarship (30 juin), University of Geneva MEIG relayé par le ministère (15 novembre), annonce de 140 bourses locales encore en préparation (guidance sans appel) et Gbowee Peace Foundation Africa Scholarship (30 novembre, bourse d’une fondation et non du gouvernement). Une policy Grant-in-Aid du ministère sierra-léonais décrit la procédure générale sans échéance active ; le MESRS guinéen décrit l’enrôlement biométrique individuel requis pour accéder à la bourse d’entretien, sans appel autonome ni deadline.

Le total des corpus est désormais **56 scénarios synthétiques + 3 observations Grants.gov + 39 observations officielles = 98 cas**. Le module `test_source_item_validation_policy.py` compte **124 tests** ; le validateur hors ligne compte **19 tests** ; les deux modules passent **143 tests**. Audit autonome : 98 entrées vérifiées.

Aucune version de politique métier n’a été modifiée : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil général demeure DRAFT, aucun grant d’autorité n’est ajouté, le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Ajout University of Tsukuba PEPP — Liberia — 28 décembre 2026

Une neuvième observation de l’extension Niger/Liberia/Sierra Leone/Guinée conserve séparément l’annonce du Ministry of Education Liberia pour le Program in Economic and Public Policy (PEPP) de l’Université de Tsukuba, au Japon, session 2027-2029. L’avis du 3 novembre 2026 s’adresse aux professionnels libériens et indique le 15 novembre 2026 comme date limite ; la candidature de bourse est à soumettre en parallèle de la demande d’admission PEPP. La page du ministère ne reproduit pas l’ensemble des critères détaillés de la fiche et le corpus n’infère pas de seuils supplémentaires.

Le corpus officiel passe de 39 à **40 observations** ; total combiné : **56 scénarios synthétiques + 3 observations Grants.gov + 40 observations officielles = 99 cas**. Le module Source Item passe à **125 tests**, l’audit offline à **19 tests**, soit **144 tests ciblés** au total. L’ajout reste une observation distincte de l’annonce de l’Université de Genève MEIG.

Aucune politique de portée n’est modifiée ; profil DRAFT, grants d’autorité et gate Stage C restent dans leur état précédent. Aucun accès PostgreSQL, aucun contact externe, aucun redémarrage et aucun push.


## Extension Gambie — Personnel Management Office et NYSS — 28 décembre 2026

Deux observations de guidance officielles gambiennes s’ajoutent au corpus : (1) le formulaire de bourse du Personnel Management Office du Gouvernement gambien, destiné aux fonctionnaires et agents du service public ; il exige les données d’identité et d’emploi, la pertinence de la formation pour le poste, une recommandation hiérarchique, une admission et une fiche de paie, ainsi qu’un cautionnement en cas d’approbation ; (2) le programme TVET du National Youth Service Scheme, destiné aux jeunes gambiens de 17 à 35 ans, recrutés individuellement et placés en formation certifiante de deux ans ; une publication officielle confirme des bourses complètes et des allocations mensuelles pour les participants.

Aucun des deux portails ne publie de fenêtre de dépôt ou d’échéance actuelle dans les pages consultées ; les deux observations sont classées `programme_guidance_no_current_call`. Le formulaire MRC-Holland Foundation 2026 est bien référencé par le ministère gambien de l’Éducation, mais le PDF n’a pas pu être inspecté visuellement et ses critères/calendrier 2026 ne sont pas vérifiables ; il n’est pas intégré comme cas observé. Les exigences d’une édition antérieure ne sont pas transposées à 2026.

Le corpus officiel passe à **42 observations** et le total des trois corpus à **56 scénarios synthétiques + 3 observations Grants.gov + 42 observations officielles = 101 cas**. Le module Source Item compte **127 tests**, l’audit hors ligne **19 tests**, soit **146 tests ciblés**. Les versions de politique restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` ; le profil est toujours DRAFT, aucun grant d’autorité n’est ajouté et le gate Stage C reste désactivé.

Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Contrôle qualité final — corpus scholarship 101 cas — 28 décembre 2026

La suite backend complète termine avec **1 470 tests réussis et 12 tests PostgreSQL ignorés**. Les 12 tests ignorés exigent `EVENTLINK_TEST_DATABASE_URL` pointant vers une base réservée dont le nom se termine par `_test` ; aucune base n’a été utilisée ni modifiée pendant cette étape. Les tests ciblés Scholarship Applicant Scope et Corpus Audit passent **146 tests** ensemble (127 + 19).

Les contrôles de code passent sur les trois fichiers Python concernés : `ruff check`, `ruff format --check`, Pyright (**0 erreur, 0 avertissement, 0 information**) ; le validateur offline confirme **56 cas synthétiques + 3 Grants.gov + 42 observations officielles = 101 cas**. L’API locale répond `{"status":"ready"}` et `git diff --check` est propre.

Le lot contient **27 commits locaux** depuis le checkpoint `af11364` au moment de ce relevé. Aucun push, aucun changement PostgreSQL, aucun contact externe, aucun redémarrage de service, aucune approbation de profil et aucune activation du gate Stage C.


## Extension Mali — bourses bilatérales et procédure CENOU — 28 décembre 2026

Sept observations officielles maliennes s’ajoutent au corpus : (1) bourses du Maroc 2026-2027, avec 155 places licence, 25 master et 10 doctorat selon le communiqué signé, soit 190 places ; l’échéance physique était le 24 juillet 2026 à 17 h ; (2) India-Africa Maitri/ICCR, 20 bourses de licence/master/doctorat pour Maliens, clôture 15 avril 2026 ; (3) Chine 2027-2028, 22 bourses master/doctorat, dépôt clos le 11 décembre 2026 à 16 h ; le Mali devait proposer 30 dossiers présélectionnés et la Chine effectuer la sélection finale ; (4) MOFCOM/CSC 2026-2027, avec dix dossiers que le Mali devait proposer, sans quota final de bourses explicitement chiffré, dépôt clos le 8 mai 2026 à 17 h 30 ; (5) Russie 2026-2027, 300 bourses licence/master/doctorat, clôture 26 décembre 2025 à 17 h 30 ; (6) procédure générale de bourse nationale CENOU/MON CENOU, sans appel courant daté dans les pages générales ; (7) campagne CENOU annoncée le 8 septembre 2026 pour les bacheliers maliens de juin 2026, sans date de clôture publiée dans l’article.

Les annotations conservent les distinctions de quota (bourses réellement annoncées contre dossiers proposés par le ministère), les différences entre le communiqué marocain signé et le résumé HTML (155 places licence, auxquelles s’ajoutent 25 master et 10 doctorat), ainsi que l’absence de deadline CENOU publiée. Aucun calendrier n’est supposé pour les procédures générales.

Le corpus officiel passe de 42 à **49 observations**. Le total des corpus est **56 scénarios synthétiques + 3 observations Grants.gov + 49 observations officielles = 108 cas**. Le module Source Item compte **140 tests** ; le validateur autonome compte **19 tests** ; les deux passent **159 tests ciblés** ensemble.

Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d’autorité n’est accordé et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucun redémarrage de service et aucun push Git.


## Validation finale — extension Mali et corpus 108 cas — 28 décembre 2026

La suite backend complète termine avec **1 483 tests réussis et 12 tests PostgreSQL ignorés**. Les 12 tests ignorés exigent une variable `EVENTLINK_TEST_DATABASE_URL` qui pointe vers une base de test dédiée dont le nom se termine par `_test` ; aucune base n’a été modifiée. Les deux modules ciblés scholarship comptent **140 tests Source Item + 19 tests d’audit = 159 tests**, tous passants.

Les fichiers Python touchés passent `ruff check` et `ruff format --check`. Pyright backend indique **0 erreur, 0 avertissement et 0 information**. L’audit autonome confirme **56 cas synthétiques + 3 Grants.gov + 49 observations officielles = 108 cas**. L’API locale renvoie `{"status":"ready"}` et `git diff --check` est propre.

Le lot comprend **14 commits locaux depuis `e53cbdc`**. Il n’y a eu aucun push, aucune écriture PostgreSQL, aucun contact externe et aucun redémarrage de service. Le profil `scholarship-general-v1` reste DRAFT ; les grants d’autorité restent vides et le gate Stage C reste désactivé.


## Actualisation du suivi — extension Ouganda / Tanzanie — 28 décembre 2026

Ce complément actualise l'état du dépôt et du corpus sans réécrire les relevés historiques des premières sections. Au début de cette tranche, le dépôt `eventlink-opportunity-agent` était propre sur `main`, à **323 commits locaux devant `origin/main`**. Le checkpoint de reprise était `5f6806d`. Aucun push n'est effectué dans cette tranche.

Cinq observations officielles sont ajoutées au corpus source-dérivé : trois avis du Ministry of Education and Sports de l'Ouganda (bourses chinoises 2027-2028, Stipendium Hungaricum 2027-2028 et Mauritius–Africa Scholarship Scheme 2027) et deux avis du Ministry of Education, Science and Technology de Tanzanie (Stipendium Hungaricum 2027-2028 et Nagoya University Global 30 2027). Elles couvrent des candidatures individuelles. Les dates de dépôt des candidats sont séparées des nominations gouvernementales, dossiers nationaux et décisions d'admission. Les échéances horodatées conservent leur fuseau.

Un avis MEIG tanzanien n'est pas intégré comme appel ouvert : le délai de demande de soutien de bourse du 20 décembre 2026 était passé à la date d'observation, même si le dépôt d'admission universitaire restait ouvert jusqu'au 15 février 2027. Le schéma à date limite unique ne permet pas de stocker ces deux fenêtres sans ambiguïté.

L'audit offline confirme désormais **56 scénarios synthétiques + 3 observations Grants.gov + 54 observations officielles = 113 cas**. Les modules ciblés passent **150 tests Source Item + 19 tests d'audit = 169 tests**. `git diff --check`, Ruff `check` et `format --check` passent sur les deux modules de test modifiés. L'API locale avait répondu `{"status":"ready"}` lors du contrôle de reprise.

Aucune règle métier n'a changé : `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT ; aucun grant d'autorité n'est ajouté et `VALIDATION_ENGINE_ENFORCED_CATEGORIES` reste vide. Aucune écriture PostgreSQL, aucun appel de source payante, aucun contact externe, aucune soumission, aucun redémarrage de service et aucun push Git.


## Validation finale de la tranche Afrique de l’Est — 28 décembre 2026

Après ajout des cinq observations Ouganda/Tanzanie et de leurs tests, la suite backend complète termine avec **1 493 tests réussis et 12 tests PostgreSQL ignorés**. Les douze tests ignorés requièrent `EVENTLINK_TEST_DATABASE_URL` vers une base dédiée suffixée `_test` ; aucune connexion ni écriture PostgreSQL n'a été effectuée pendant cette tranche.

Les deux modules ciblés passent **169 tests** (150 Source Item et 19 audit offline). Ruff `check` et `format --check` passent sur les deux fichiers de test modifiés. Pyright backend rapporte **0 erreur, 0 avertissement et 0 information**. Le script `audit_scholarship_corpora.py` confirme les 113 observations réparties en 56 synthétiques, 3 Grants.gov et 54 officielles. L'API locale répond `{"status":"ready"}` ; `git diff --check` est propre.

Les cinq commits fonctionnels/documentaires de la tranche ont porté le dépôt à **328 commits locaux devant `origin/main`** avant les commits de clôture du suivi et du journal. Aucun push n'est réalisé. L'arbre de travail était propre au terme de la suite de contrôles.

Les politiques restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` demeure DRAFT, aucun grant d'autorité n'est ajouté, le gate Stage C demeure désactivé. Aucun contact externe, aucune soumission de dossier, aucun appel payant et aucun redémarrage de service.


## Actualisation du suivi — extension Kenya / Zambie — 28 décembre 2026

Le point de reprise de cette tranche était `556d7af`, dépôt `main` propre et à 330 commits locaux devant `origin/main`. Huit observations officielles sont ajoutées au corpus scholarship : six parcours relayés par le Ministry of Education kényan et la Jomo Kenyatta Foundation (Stipendium Hungaricum, Youth of Excellence Scheme of China, bourses chinoises gouvernementales 2027-2028, Elimu voie générale, Elimu voie réfugiés, bourses de médecine à Cuba et Mauritius–Africa Scholarship Scheme) et une observation de bourses TEVET 2027 du Ministry of Skills and Higher Education / TEVETA zambien. Les deux avis Elimu sont distincts, et les appels clos le restent dans le corpus.

Les délais sont conservés séparément lorsqu'ils relèvent de deux étapes : portail Tempus et dépôt national kényan pour Stipendium Hungaricum ; pré-admission et soumission CSC pour Youth of Excellence ; admission à l'établissement mauricien et dossier national de nomination pour MASS. Les fuseaux CET, heure de Pékin et EAT sont enregistrés explicitement. Youth of Excellence est une offre globale de 200 bourses et non un quota kényan. Le dossier Cuba ne promet pas de couverture non publiée et conserve l'engagement du candidat de financer son billet retour. La bourse TEVET zambienne est enregistrée comme historique après clôture au 25 décembre.

Le corpus officiel passe de 54 à **62 observations** ; le total consolidé est **56 synthétiques + 3 Grants.gov + 62 observations officielles = 121 cas**. Le module Source Item compte **166 tests**, l'audit offline **19 tests**, soit **185 tests ciblés** passants. L'audit autonome confirme les 121 cas. Les statuts de candidature ont été vérifiés au relevé du 28 décembre 2026.

Les contrôles ciblés et l'audit offline passent. La suite backend complète et les contrôles statiques globaux seront consignés dans la validation finale, après exécution. Aucun changement des règles métier n'est associé à cette extension ; `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` restent courantes. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d'autorité n'est ajouté et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact ou dépôt externe, aucun appel payant, aucun redémarrage de service et aucun push Git.


## Validation finale — extension Kenya / Zambie — 28 décembre 2026

La suite backend complète a été exécutée après les changements de données, de tests et de documentation : **1 509 tests réussis et 12 tests PostgreSQL ignorés**. Les douze tests ignorés requièrent `EVENTLINK_TEST_DATABASE_URL` pointant vers une base de test dédiée suffixée `_test`. Aucune base de données n'a été utilisée ou modifiée pendant cette exécution.

Les deux modules ciblés passent **185 tests** (166 tests Source Item et 19 tests d'audit offline). Ruff `check` et `format --check` passent sur les deux fichiers Python modifiés. Pyright backend rapporte **0 erreur, 0 avertissement et 0 information**. `audit_scholarship_corpora.py` confirme 56 scénarios synthétiques, 3 observations Grants.gov et 62 observations officielles, soit **121 cas**. L'API locale répond `{"status":"ready"}`. Aucun diff-check n'est en échec.

La tranche comprend **8 commits locaux depuis le checkpoint `556d7af`, journal compris**. Elle laisse `main` à **338 commits locaux devant `origin/main`** ; aucun push n'est effectué. L'arbre de travail est propre après les commits de clôture.

Les versions de politique restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d'autorité n'est ajouté et le gate Stage C reste désactivé. Aucun contact ou dépôt externe, aucune soumission de candidature, aucun appel de source payant, aucune écriture PostgreSQL et aucun redémarrage de service.


## Actualisation du suivi — extension Rwanda / Afrique du Sud / E-JUST — 28 décembre 2026

Le point de reprise de cette tranche était `cf89a6d`, dépôt `main` propre et à 338 commits locaux devant `origin/main`. Six observations officielles supplémentaires ont été ajoutées au corpus : (1) bourses bilatérales Chine–Rwanda 2027/2028, HECMIS au 8 janvier ; (2) Stipendium Hungaricum Rwanda 2027/2028, double portail HECMIS et Stipendium Hungaricum, au 15 janvier ; (3) Mauritius–Africa Scholarship Scheme Rwanda 2027, au 22 février ; (4) E-JUST TICAD9 African Scholarships for STI (20 MSc, 22 PhD, 10 fellowships postdoctoraux, dépôt au 10 janvier) ; (5) Funza Lushaka Afrique du Sud pour nouveaux candidats (31 janvier, distinct des réinscriptions closes le 30 novembre) ; (6) DSAC Heritage Related Studies 2027 (31 janvier, seuil de 65 %, plafond R110 000 et dépôt en ligne individuel).

Les annonces rwandaises sont publiées par le Higher Education Council. La voie Chine conserve les seuils académiques HEC et le code CSC 6461 ; la voie Hongrie exige deux soumissions distinctes ; la voie MASS précise l'âge par cycle, la présence à temps plein dans une institution publique mauricienne et une contribution aux dépenses de vie, non une couverture intégrale. L'appel E-JUST est panafricain et relayé par le HEC : les 10 fellowships postdoctoraux sont distingués des bourses MSc/PhD. Les dispositifs sud-africains sont limités aux candidats sud-africains individuels ; le parcours Funza Lushaka conserve l'obligation de service d'enseignement et le DSAC conserve ses plafonds de dépense.

Le corpus officiel passe de 62 à **68 observations**. Les trois corpus totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 68 observations officielles = 127 cas**. Le module Source Item compte **178 tests**, le validateur offline **19 tests**, soit **197 tests ciblés**. Les tests ciblés et l'audit offline passent avant cette actualisation ; la suite backend complète et les contrôles statiques globaux sont à exécuter pour la validation finale de cette tranche.

Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` reste DRAFT, aucun grant d'autorité n'est créé et le gate Stage C reste désactivé. Aucune écriture PostgreSQL, aucun contact externe, aucune soumission de candidature, aucun appel payant et aucun push Git.


## Validation finale — extension Rwanda / Afrique du Sud / E-JUST — 28 décembre 2026

La suite backend complète a été exécutée après les changements de données, de tests et de documentation : **1 521 tests réussis et 12 tests PostgreSQL ignorés**. Les douze tests ignorés demandent `EVENTLINK_TEST_DATABASE_URL` vers une base de test dédiée suffixée `_test` ; aucune base PostgreSQL n'a été utilisée ou modifiée dans cette tranche.

Les deux modules ciblés passent **197 tests** (178 Source Item et 19 audit offline). Ruff `check` et `format --check` passent sur les deux modules Python modifiés. Pyright backend rapporte **0 erreur, 0 avertissement et 0 information**. `audit_scholarship_corpora.py` confirme 56 scénarios synthétiques, 3 observations Grants.gov et 68 observations officielles, soit **127 cas**. L'API locale répond `{"status":"ready"}` et `git diff --check` est propre.

La tranche comprend **7 commits locaux depuis le checkpoint `cf89a6d`, journal compris**. Au moment de cette clôture, `main` est à **344 commits locaux devant `origin/main`** ; aucun push n'est effectué. L'arbre de travail sera propre après le commit du journal.

Les versions de politique restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`. Le profil `scholarship-general-v1` demeure DRAFT, aucun grant d'autorité n'est ajouté et le gate Stage C reste désactivé. Aucun contact externe, aucune candidature soumise, aucun appel payant, aucune écriture PostgreSQL et aucun redémarrage de service.
