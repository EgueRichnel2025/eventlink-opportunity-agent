# Profil de validation `scholarship / general` — proposition DRAFT v1

**État : PROPOSITION DRAFT — NON SOUMISE — NON APPROUVÉE — NON ACTIVÉE**
**Date : 28 décembre 2026**
**Catégorie :** `scholarship`
**Contexte :** `general`
**Version proposée :** `scholarship-general-v1`

Ce document prépare le premier profil du Validation Engine. Il ne constitue pas une approbation métier, n'accorde aucune autorité à une source et ne rend aucune opportunité vérifiée ou publiable. Le gate Stage C reste vide/désactivé.

## 1. Pourquoi commencer par `scholarship`

La taxonomie existante confirme que `SCHOLARSHIP` est une valeur effectivement produite par `OpportunityRelevancePolicy`. La base locale contient actuellement trois opportunités canoniques distinctes `SCHOLARSHIP`, représentées par cinq snapshots versionnés (sur 1 277 opportunités et 3 006 snapshots toutes catégories confondues). L'échantillon montre néanmoins que le libellé ne garantit pas une candidature individuelle : certaines fiches nommées « Scholarship » ne ciblent que des établissements d'enseignement supérieur, tandis que d'autres utilisent le type générique `Others` et renvoient aux détails d'éligibilité.

Le classifieur choisit la catégorie à partir du titre et des catégories de financement. Il calcule séparément l'audience et la pertinence étudiant. Le profil ne doit donc jamais interpréter `SCHOLARSHIP` comme une preuve qu'un étudiant peut déposer lui-même une candidature.

## 2. Champs proposés

Les quatre chemins ci-dessous sont pris en charge par l'extracteur déterministe Grants.gov. Lorsqu'une valeur existe, l'extracteur émet une assertion explicite et une preuve liées à la version exacte du Source Item ; sinon, il persiste un état `MISSING`.

| Chemin | Champ fournisseur | Rôle | Justification |
|---|---|---|---|
| `opportunity.title` | `title` | Requis + critique | Identifie précisément l'opportunité ; preuve structurée du titre source. |
| `opportunity.identifier` | `opportunity_number` | Facultatif | Identifiant officiel utile à la déduplication lorsqu'il existe ; son absence ne masque pas l'opportunité. |
| `eligibility.applicant_types` | `applicant_types` | Facultatif | Permet de distinguer les candidatures individuelles des demandes institutionnelles lorsqu'il est publié. |
| `eligibility.description` | `eligibility_text` | Facultatif | Détaille les restrictions et clarifie les valeurs génériques telles que `Others` lorsqu'une source le publie. Son absence déclenche un avertissement d'éligibilité, pas un rejet automatique. |

Le profil proposé utilise donc :

- `required_fields` : `opportunity.title` uniquement ;
- `critical_fields` : `opportunity.title` uniquement.

Décision métier intégrée : l'absence d'une date limite, d'un montant, d'un identifiant fournisseur ou d'une information d'éligibilité ne doit pas, à elle seule, faire disparaître une opportunité. Ces informations restent facultatives et sont affichées comme non publiées / à confirmer lorsqu'elles manquent. Le titre explicite et sa preuve restent le minimum nécessaire à ce profil. Les contrôles sémantiques d'éligibilité s'exécutent lorsqu'une information est présente, mais une éligibilité inconnue produit un avertissement utilisateur plutôt qu'un rejet automatique.

## 3. Champs explicitement non requis

Ne pas imposer les champs ci-dessous à toutes les bourses : leur absence est variable ou leur sémantique n'est pas assez stable pour en faire une condition universelle.

- `opportunity.organizer` : l'extracteur copie `agency_name`, qui peut contenir le nom d'un agent de programme ou d'un contact, pas nécessairement le nom normalisé de l'organisme.
- `application.open_date` et `application.deadline` : des programmes peuvent avoir des dates continues, variables, prolongées ou absentes ; la date de clôture reste utile à afficher lorsqu'elle est disponible.
- `funding.award_floor`, `funding.award_ceiling`, `funding.instruments`, `funding.categories`, `funding.cost_sharing` : les montants et modalités varient, et une valeur numérique nulle ne signifie pas à elle seule « aucun financement ».
- `application.url` : ce chemin n'est pas fourni par le `GrantsGovMetadataExtractor` actuel. L'extracteur conserve `official_detail_url` dans le snippet, mais ne l'émet pas comme assertion `application.url`.

Ces champs peuvent être exploités comme informations complémentaires après extraction/normalisation dédiée, mais ne doivent pas être inventés ni devenir des prérequis implicites.

## 4. Preuves et autorité attendues

Chaque valeur requise doit être :

1. une assertion `EXPLICIT` (jamais `INFERRED`) ;
2. liée au `source_item_id` et à la version courante exacte ;
3. liée au lot exact `grants-gov-structured-metadata-v1` / `not_applicable_deterministic_extractor` / `grants-gov-assertions-v1` ;
4. accompagnée d'une preuve qui localise le champ dans le titre structuré ou dans le JSON fournisseur ;
5. couverte par un grant de la source pour la catégorie `scholarship` et le chemin exact, avec une base documentaire examinée par le propriétaire.

État vérifié en base le 28 décembre 2026 : la révision courante 3 de l'autorisation Grants.gov est `APPROVED`, mais `authoritative_fields` contient **zéro grant**. Les autres sources examinées ont également zéro grant dans leur révision courante. La seule approbation de collecte `ANALYZE_CONTENT` ou l'état `APPROVED` de la source ne prouve pas l'autorité métier du champ.

En conséquence, même après l'enregistrement de ce profil en DRAFT, aucune assertion Grants.gov ne satisfera actuellement `SourceFieldAuthorityPolicy` pour `scholarship`. Il faudra une décision de gouvernance séparée, champ par champ, fondée sur une référence vérifiable. Ce document ne crée et ne recommande aucun grant automatique.

## 5. Contrôle sémantique déterministe — implémenté localement, non activé

Le contrôle existe dans `ScholarshipApplicantScopePolicy` (`scholarship-applicant-scope-v6`) et dans `SourceItemValidationPolicy` (`source-item-evidence-validation-v7-scholarship-scope`). Il ne bloque une validation que si un profil choisit explicitement de rendre les deux chemins d'éligibilité obligatoires. Le profil `scholarship-general-v1` proposé ici ne les rend pas obligatoires : l'absence ou l'ambiguïté d'éligibilité ne doit donc pas bloquer l'affichage. Les corpus existants continuent de tester le contrôle séparément : 56 scénarios synthétiques FR/EN, 3 observations réelles Grants.gov et 68 observations officielles Bénin/Afrique et Afrique de l'Ouest ; voir les documents `scholarship-applicant-scope-corpus-v1.md` et `scholarship-benin-africa-observations-v1.md`.

Règles conservatrices :

- Un type de candidat qui désigne explicitement des individus ou étudiants (par exemple `Undergraduate students`) satisfait le contrôle de portée du demandeur ; les exigences génériques de preuve et d'autorité continuent de s'appliquer.
- Une valeur générique ou non reconnue (`Others`, `Unrestricted`, variantes et libellés ambigus) peut être clarifiée par `eligibility.description` avec une formulation qui relie explicitement des individus/étudiants au dépôt d'une candidature (par exemple « graduate students may apply » ou « eligible applicants include students »). En l'absence de cette précision, l'éligibilité reste inconnue et la fiche reste visible avec l'avertissement utilisateur.
- Une phrase qui dit seulement que des étudiants bénéficient de la bourse, reçoivent une aide ou étudient dans les établissements financés ne prouve pas qu'ils peuvent eux-mêmes candidater ; elle ne doit donc pas produire une éligibilité individuelle positive.
- Un type explicitement réservé aux institutions/organisations renvoie `scholarship_applicant_scope_institutional_only`. La politique reconnaît aussi la structure officielle `Who May Submit Proposals: Proposals may only be submitted by the following:` et borne l'analyse avant les sections `Who May Serve as PI` / rôles du personnel. Elle traite également les rubriques structurées `Eligible Applicants`, `Who Can Apply?`, `Who May Apply?`, `Candidats admissibles`, `Demandeurs admissibles` et `Qui peut déposer une demande ?`, sans confondre une université lieu d'inscription avec le demandeur.
- Une portée explicitement institutionnelle renvoie `scholarship_applicant_scope_institutional_only` et la fiche est classée `INSTITUTIONAL_FUNDING`, pas comme bourse individuelle.
- Une portée générique ou inconnue non résolue est conservée comme opportunité avec l'état d'éligibilité `NOT_STATED` / `CONFLICTING_SIGNALS` et l'avertissement utilisateur validé ci-dessous ; elle n'est pas présentée comme une éligibilité confirmée.
- Les contradictions matérielles restent signalées et peuvent nécessiter une revue, sans transformer le silence de la source en preuve d'inéligibilité.

Les tests unitaires couvrent les formulations positives en anglais et en français, les bénéficiaires sans droit de candidature, les candidatures institutionnelles au nom d’étudiants, les négations, les contradictions entre le type et la description, les types institutionnels ambigus (« individual institutions »), les noms d’établissements dans un complément (« enrolled in a university »), les types individuels explicites, les types mixtes individus/institutions et les descriptions qui contredisent le type déclaré, ainsi que l’absence de description. Le module ciblé `test_source_item_validation_policy.py` passe actuellement **178 tests**, couvrant 56 cas synthétiques, 3 observations Grants.gov, 68 observations officielles Bénin/Afrique et Afrique de l'Ouest et les contrôles de provenance/calendrier. Le validateur autonome `backend/scripts/validation/audit_scholarship_corpora.py` vérifie aussi les versions, les identifiants, les sources HTTPS et la cohérence temporelle des trois fichiers sans accès réseau ni base. Cet audit reconnaît aussi une échéance exactement égale à la date d'observation (`deadline_on_observation_date`) sans inventer une heure de clôture.

Limite importante : il s'agit d'un contrôle lexical déterministe versionné, pas d'un avis juridique, d'une interprétation exhaustive des règlements, ni d'une certification de l'éligibilité d'un utilisateur béninois. Les formulations non reconnues restent en revue. Les 68 observations Bénin/Afrique et Afrique de l'Ouest élargissent les sources et canaux de dépôt : appels ouverts du Burkina Faso, appels historiques du Togo, du Sénégal et du Burkina Faso, ainsi que des procédures générales ivoiriennes sans appel courant. Cet échantillon couvre désormais aussi les appels et procédures du Niger, du Liberia, de la Sierra Leone, de la Guinée, de la Gambie et du Mali, mais ne représente pas l'ensemble des pays, programmes ou cycles d'études. Des avis supplémentaires et une revue métier restent nécessaires avant approbation. Le contexte `general` valide la fiche d'opportunité ; il ne certifie pas l'éligibilité personnelle d'un utilisateur donné.

## 6. Règles d'affichage métier confirmées

- Date limite absente : conserver l'opportunité ; afficher « date limite non publiée » uniquement si la source ne publie effectivement aucune date. Afficher « candidature continue » seulement si la source le dit explicitement.
- Montant absent : conserver l'opportunité ; afficher « montant non publié ». Ne jamais déduire ni inventer un montant.
- Financement réservé aux universités / établissements / organisations : classer en `INSTITUTIONAL_FUNDING`, jamais comme bourse individuelle destinée à un étudiant.
- Éligibilité inconnue ou insuffisamment documentée : conserver l'opportunité et afficher exactement :

> **Éligibilité : informations à confirmer.**
> La source ne permet pas de déterminer avec certitude si votre profil correspond aux candidats admissibles. Consultez les conditions officielles avant de postuler.

- Restrictions de nationalité ou de pays : comparer les restrictions explicites au profil de recherche utilisateur ; ne pas recommander indistinctement une opportunité explicitement réservée à une autre population. Une absence d'information reste « à confirmer », jamais « ouvert à tous ».

## 7. Critères de sortie du DRAFT

Le profil ne pourra quitter DRAFT qu'après :

- revue métier de la signification de « scholarship » et du contexte `general` ;
- revue et enrichissement des corpus annotés (actuellement 56 synthétiques + 3 Grants.gov + 68 observations officielles Bénin/Afrique et Afrique de l'Ouest) avec des avis supplémentaires représentatifs ;
- revue et enrichissement du contrôle sémantique implémenté en section 5 à partir de cas annotés réels ;
- décision distincte sur les grants d'autorité `scholarship` de chaque source et de chaque champ ;
- tests PostgreSQL/RabbitMQ de bout en bout pour Stage A → Stage B → projection/revue ;
- soumission explicite puis approbation propriétaire via l'API d'administration.

Aucun de ces critères n'est réputé rempli par la création du brouillon.

## 8. Requête de création du DRAFT

La requête prévue pour `POST /api/v1/admin/opportunity-validation-profiles` est conservée dans `scholarship-general-v1-draft-request.json`. L'API exige un Bearer token vérifié et l'identité propriétaire configurée. Le fichier JSON est un payload préparé, pas la preuve qu'une ligne a été insérée dans PostgreSQL.
