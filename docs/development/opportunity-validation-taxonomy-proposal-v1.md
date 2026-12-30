# Proposition de taxonomie pour la validation des opportunités — v1

**État : PROPOSITION DE TRAVAIL — NON APPROUVÉE — NON ACTIVÉE**
**Date : 27 décembre 2026**
**Périmètre :** préparation des profils de validation prévus par `docs/CONCEPTION_AGENT.md`, section 5.11. Aucun profil décrit ici ne doit être fourni au worker, utilisé pour produire `VERIFIED` ou servir à autoriser une publication.

## 1. Objectif et séparation des notions

Le code actuel fait intervenir trois notions qui doivent rester distinctes :

1. **Type détecté (`OpportunityClassification.opportunity_type`)** : résultat du classifieur de pertinence. Il représente ce que le système pense avoir détecté dans une publication.
2. **Catégorie canonique (`CanonicalOpportunity.category`)** : clé inscrite dans le catalogue. Aujourd'hui, la projection copie directement le type détecté dans ce champ. Le domaine accepte une chaîne non vide, sans registre de catégories fermé.
3. **Profil de validation (`OpportunityValidationRuleSet`)** : version de règles indiquant les champs requis et critiques pour une catégorie et un contexte d'usage. Il s'agit d'une politique de contrôle des preuves, pas d'une nouvelle classification.

Une catégorie reconnue ne signifie donc ni que les informations sont vérifiées, ni que l'opportunité est publiable. La classification, l'assessment de preuves et le cycle de vie restent des décisions séparées.

## 2. Vocabulaire effectivement émis par le classifieur

Le flux `ProjectSourceItemOpportunity` appelle `OpportunityRelevancePolicy.classify()`, puis passe `classification.opportunity_type` directement à `CanonicalOpportunity.create()` ou `revise_details()`. Les clés suivantes sont les valeurs effectivement produites aujourd'hui par la politique :

| Valeur du classifieur | Clé canonique normalisée | Sens actuel observé | Décision proposée pour la taxonomie |
|---|---|---|---|
| `SCHOLARSHIP` | `scholarship` | Bourse (détection par le titre) | Catégorie candidate pour un profil dédié |
| `FELLOWSHIP` | `fellowship` | Fellowship (détection par le titre) | Catégorie candidate pour un profil dédié |
| `INTERNSHIP` | `internship` | Stage (détection par le titre) | Catégorie candidate pour un profil dédié |
| `TRAINING` | `training` | Formation, cours, atelier ou bootcamp (détection par le titre) | Catégorie candidate ; sous-types à étudier avant de spécialiser les règles |
| `BUSINESS_SUPPORT` | `business_support` | Soutien aux entreprises/startups/entrepreneurs | Catégorie candidate pour un profil dédié |
| `RESEARCH_FUNDING` | `research_funding` | Financement associé à la recherche/science | Catégorie candidate pour un profil dédié |
| `OTHER_FUNDING` | `other_funding` | Financement détecté sans sous-type plus précis | Catégorie transitoire ; pas de profil dédié tant qu'elle reste hétérogène |
| `UNCLASSIFIED` | `unclassified` | Type non reconnu | Pas de profil de validation ; revue/classification complémentaire nécessaire |

La normalisation ci-dessus correspond au `casefold()` appliqué par le rule set et le registre d'autorité. Le classifieur continue à émettre les valeurs en majuscules ; la projection canonique conserve actuellement cette forme. Aucun changement de stockage ou de migration n'est proposé dans ce document.

**Limite de preuve :** cette liste décrit le code du classifieur et son chemin de projection, pas un inventaire exhaustif des valeurs historiques en base. Les chaînes `grant` et `research_funding` présentes dans des tests de validation sont des valeurs de fixtures ; elles ne démontrent pas que le classifieur produit aujourd'hui `grant`.

## 3. Types envisagés dans la conception mais non émis par ce classifieur

La conception générale cite également les hackathons, concours/compétitions, emplois, conférences, programmes, appels à projets et autres opportunités. Ils ne sont pas tous représentés par une valeur distincte dans la politique actuelle.

Ils sont conservés comme **candidats d'évolution**, et non ajoutés artificiellement à la taxonomie v1 :

- `hackathon` ;
- `competition` ;
- `employment` ;
- `conference` ;
- `program` ;
- `call_for_projects`.

`bootcamp`, `workshop` et `course` sont actuellement regroupés dans `training`. Il faudra décider, à partir de cas réels et des différences de conditions, si cette famille doit rester unifiée ou être subdivisée. Il ne faut pas faire dépendre cette décision du seul mot rencontré dans un titre.

## 4. Facettes transversales à ne pas transformer en catégories

La classification existante comporte déjà plusieurs dimensions distinctes :

- `target_audience` et `audience_segments` ;
- `student_relevance` et `student_relevance_score` ;
- `international_individual_eligibility` ;
- `international_organization_eligibility` ;
- `foreign_components_allowed` ;
- `funding_coverage`.

Ces valeurs décrivent l'audience, la pertinence ou des signaux d'éligibilité/financement. Elles ne doivent pas devenir des catégories canoniques. Elles pourront influencer le **contexte d'application** d'un profil, mais une classification de public cible ne constitue jamais une preuve d'éligibilité individuelle.

## 5. Inventaire des chemins de champs déjà rencontrés

Les chemins ci-dessous existent dans le code ou les tests actuels. Le nombre indique uniquement le nombre d'occurrences textuelles dans les dossiers inspectés ; ce n'est ni une mesure de couverture des annonces ni une preuve de disponibilité réelle dans chaque source.

| Famille | Chemins observés | Remarque |
|---|---|---|
| Identité | `opportunity.title`, `opportunity.identifier`, `opportunity.call_identifier`, `opportunity.organizer`, `opportunity.programme` | Le titre est largement utilisé. L'identifiant de programme/appel est dépendant de la source. |
| Description et statut | `opportunity.description`, `opportunity.status`, `opportunity.publisher_attribution` | Attribution et statut ne doivent pas être confondus avec les faits d'éligibilité. |
| Calendrier de candidature | `application.open_date`, `application.deadline`, `application.url` | Une échéance peut être absente, continue, glissante ou conditionnelle ; ces cas doivent être distingués. |
| Éligibilité | `eligibility.applicant_types`, `eligibility.countries`, `eligibility.description` | Les conditions peuvent viser une personne, une institution ou plusieurs types de demandeurs. |
| Financement | `funding.amount`, `funding.award_floor`, `funding.award_ceiling`, `funding.categories`, `funding.cost_sharing`, `funding.description`, `funding.instruments` | Les montants et le cofinancement peuvent être inconnus, variables ou propres à une tranche. |
| Études / événements | `opportunity.study_level`, `event.identifier`, `event.title` | Leur caractère requis dépend du type et du public visé. |
| Autres | `opportunity.action_types`, `opportunity.deadline`, `opportunity.portal_url` | À examiner pour harmonisation ; ne pas supposer leur équivalence avec les chemins précédents. |

Cette liste sert de base d'analyse. Elle ne constitue pas encore un schéma métier exhaustif ni une liste de champs obligatoires. En particulier, `opportunity.deadline` et `application.deadline` ne doivent pas être fusionnés sans décision sur leur sémantique.

## 6. Profils candidats et questions à résoudre

Aucun `required_fields` ou `critical_fields` n'est déclaré ici comme règle finale. Les champs requis influencent directement le résultat `VERIFIED` : selon la politique v1, chaque champ requis doit disposer d'une assertion explicite et d'une preuve provenant d'une source autorisée pour ce champ exact. Une liste trop large ou mal définie bloquerait donc la vérification sans améliorer la fiabilité.

| Profil candidat | Questions métier à trancher avant d'écrire ses champs requis/critiques |
|---|---|
| `scholarship` | Le niveau d'études, le pays de résidence/nationalité, la prise en charge financière, la date limite et le portail de candidature sont-ils requis pour tous les usages ou seulement pour les bourses ciblant un public défini ? Comment traiter les bourses sans montant publié ? |
| `fellowship` | Faut-il distinguer fellowship de recherche, professionnelle et académique ? Le statut étudiant/jeune chercheur et les livrables attendus sont-ils des facettes ou des champs requis ? |
| `internship` | Le lieu/format, la période, la durée, la rémunération et le niveau d'études sont-ils requis, critiques ou simplement informatifs selon les usages ? |
| `training` | Comment différencier cours, atelier et bootcamp ? La durée, le coût, le format et le certificat sont-ils des champs nécessaires à la comparaison, sans être toujours indispensables à l'identification ? |
| `business_support` | L'aide vise-t-elle une entreprise, une startup ou une personne entrepreneure ? Faut-il distinguer subvention, accompagnement, incubation, prêt et investissement ? |
| `research_funding` | Le porteur éligible, le domaine, le pays, le montant, le cofinancement et le calendrier sont-ils fournis de manière suffisamment homogène pour un profil commun ? |
| `other_funding` | Quels sous-types concrets restent dans cette catégorie ? La catégorie doit-elle être scindée avant tout profil, plutôt que de créer une règle générique trop permissive ? |
| `unclassified` | Aucun profil de validation automatique proposé. La classification doit être clarifiée avant de choisir un rule set spécialisé. |

Les profils devront aussi préciser leur contexte : candidature individuelle ou institutionnelle, niveau d'études, zone géographique, type d'organisme, financement ou participation, et sous-type de programme. Une même catégorie nominale peut avoir des exigences différentes selon ces contextes.

## 7. Critères de conception d'un futur profil

Chaque profil approuvé devra documenter, au minimum :

1. une clé de catégorie contrôlée et sa définition sans ambiguïté ;
2. le périmètre d'applicabilité et les éventuelles sous-catégories/contextes ;
3. la sémantique de chaque chemin de champ (notamment les dates et les URLs) ;
4. les champs requis et les champs critiques, avec une justification métier pour chacun ;
5. les contrôles déterministes : type, format, bornes, cohérence chronologique et règles propres au domaine ;
6. le traitement des valeurs absentes, inconnues, conditionnelles, continues ou non applicables ;
7. les preuves acceptables et les besoins d'autorité par champ, alignés avec le registre de gouvernance ;
8. les scénarios de conflit, les motifs de revue et les tests positifs/négatifs ;
9. le propriétaire de la décision, la version, la date d'effet et les conditions de réexamen.

Le caractère critique ne signifie pas automatiquement qu'un champ doit être présent dans chaque publication. Il signifie que son absence, son inférence ou l'absence d'une preuve suffisamment autorisée empêche la vérification selon la règle approuvée. Les exceptions doivent être exprimées par des profils/contextes distincts, et non par des contournements dans le moteur.

## 8. Gouvernance proposée pour les profils

Avant tout branchement au worker, le registre de profils devrait gérer des versions immuables avec un état explicite :

- `DRAFT` : proposition non utilisable en attente de soumission ; la définition est immuable et toute correction crée une nouvelle identité/version ;
- `IN_REVIEW` : soumise à revue, non utilisable ;
- `APPROVED` : version approuvée par le propriétaire et candidate à l'utilisation après intégration explicite au cas d'utilisation d'assessment ;
- `RETIRED` : version conservée pour l'historique, mais non sélectionnable pour une nouvelle évaluation.

Le domaine contient maintenant le vocabulaire d'état et les transitions immuables (DRAFT, IN_REVIEW, APPROVED, RETIRED), le registre SQL versionné, les workflows applicatifs et l'API d'administration HTTP réservée au propriétaire. Les migrations 0023_opportunity_validation_profiles et 0024_bind_validation_assessments_to_profiles sont générées uniquement en SQL hors ligne et n'ont pas été appliquées à la base active. Le registre ne contient aucun profil préchargé ou approuvé. Le use case de persistance d'assessment exige maintenant l'identité, la révision et le contexte d'un profil qui était approuvé et effectif à la date d'évaluation ; il vérifie aussi les champs requis/critiques exacts. Les anciens snapshots sans liaison restent lisibles. Aucune intégration worker/scheduler ni publication n'est activée, et aucune donnée live n'a été modifiée. Toute modification des règles nécessite une nouvelle identité/version et ne modifie jamais les assessments antérieurs.

Le registre des profils et le registre d'autorité des sources sont deux contrôles séparés : approuver un profil ne confère aucun droit d'accès ni autorité à une source ; approuver une source ne valide aucun profil.

## 9. Décisions et garde-fous de cette proposition

- Aucun profil métier n'est approuvé par ce document.
- Aucun champ requis ou critique n'est activé pour `scholarship`, `fellowship`, `internship`, `training`, `business_support` ou `research_funding`.
- `other_funding` et `unclassified` ne reçoivent pas de profil automatique à ce stade.
- Les catégories envisagées mais absentes du classifieur ne sont pas ajoutées au catalogue.
- Aucun alias, aucune conversion de données historiques, aucune contrainte SQL sur `CanonicalOpportunity.category` et aucun changement de classification n'est réalisé.
- Aucune source ne reçoit de grant d'autorité ; les profils n'accordent jamais `PUBLIC_WEB_PAGE`, `REDISTRIBUTE_CONTENT` ou une autre permission de collecte/diffusion.
- Aucun worker, scheduler, statut canonique, endpoint d'assessment ou mécanisme de publication n'est modifié. Seule l'API d'administration des profils versionnés a été ajoutée ; elle ne déclenche pas d'assessment et n'expose aucun statut de vérification ou de publication.

## 10. Étapes nécessaires avant activation

1. Revoir les catégories candidates et leurs définitions à partir d'exemples représentatifs, y compris les faux positifs et les catégories ambiguës.
2. Décider les contextes d'usage qui nécessitent des profils distincts.
3. Stabiliser et versionner le vocabulaire canonique, puis définir une stratégie de compatibilité/migration des valeurs déjà enregistrées.
4. Approuver le schéma et le cycle de vie du registre de profils.
5. Concevoir chaque profil avec les propriétaires métier, les règles de champs et les preuves attendues.
6. Ajouter un jeu de tests annotés et mesurer les cas non vérifiables, les faux `VERIFIED`, les contradictions et les champs trop souvent absents.
7. Approuver explicitement les profils et les grants d'autorité correspondants avant tout déclenchement dans le pipeline.
8. Seulement ensuite, intégrer un déclencheur d'assessment idempotent au worker, avec transaction, reprise, revalidation sur nouvelle version source et séparation stricte entre `VERIFIED` et `PUBLISHABLE`.
