# Corpus de portée des demandeurs — scholarship / general

**Version du corpus :** `scholarship-applicant-scope-corpus-v1` (synthétique)
**Version des observations :** `grantsgov-scholarship-observations-v1` (données dérivées des snapshots locaux)
**Date de relevé :** 28 décembre 2026
**État :** jeu de test interne, non approuvé comme politique d'éligibilité utilisateur.

## 1. Pourquoi deux corpus séparés

Les scénarios synthétiques et les fiches réellement observées répondent à des besoins distincts. Ils sont conservés dans trois fichiers séparés afin qu'une phrase inventée pour un test ne soit jamais présentée comme une citation officielle :

- `backend/tests/fixtures/validation/scholarship_applicant_scope_cases.json` contient **56 scénarios synthétiques annotés** en français et en anglais. Ils couvrent les demandeurs individuels, les établissements, les types génériques, les bénéficiaires, les négations, les candidatures au nom d'étudiants et les contradictions entre champs.
- `backend/tests/fixtures/validation/scholarship_grantsgov_observed_cases.json` contient **3 observations source-dérivées** relues dans les Source Items liés aux trois opportunités actuellement classées `SCHOLARSHIP` dans la base locale. Les références renvoient aux notices publiques Grants.gov.
- `backend/tests/fixtures/validation/scholarship_benin_africa_observed_cases.json` contient **68 observations source-dérivées** depuis les avis et pages officiels de la DBAU/MESRS/DGCI, de la BID, de la Fondation Mastercard, de Campus France Bénin, de l'Université panafricaine, de la Fondation Mandela Rhodes, d'AIMS, du DAAD, de la Banque africaine de développement, de l'Ambassade du Japon au Togo, du Federal Ministry of Education Nigeria, du Kwara State Scholarship Board, de la Ghana Scholarships Authority, de l'University for Development Studies au Ghana, du MESFPT/SIGOBS Burkina Faso, de l'Université de Kara au Togo, de l'EISMV de Dakar, de la DGCOB/MESRI du Burkina Faso et du MESRS de Côte d'Ivoire, de la DGESRS Mali, de l'Ambassade de l'Inde à Bamako et du CENOU Mali, du Ministry of Education and Sports ougandais, du Ministry of Education, Science and Technology tanzanien, de Nagoya University, du Ministry of Education kényan, de la Jomo Kenyatta Foundation et du Ministry of Skills and Higher Education / TEVETA zambien, du Higher Education Council rwandais, d’E-JUST/JICA, du Department of Basic Education sud-africain et du Department of Sport, Arts and Culture sud-africain. Leur analyse détaillée est dans `scholarship-benin-africa-observations-v1.md`.

Chaque cas porte un identifiant stable, la langue lorsqu'elle s'applique, les valeurs d'entrée, le statut attendu, une raison attendue lorsque nécessaire et une annotation expliquant le jugement. Les tests paramétrés vérifient aussi l'unicité des IDs, la version du schéma et les références source des notices observées.

## 2. Observations réelles tirées de Grants.gov

### 26-503 — CyberAI SFS

Notice : [Artificial Intelligence and Cybersecurity Education Innovation and Scholarship for Service (CyberAI SFS)](https://www.grants.gov/search-results-detail/361238)

Le champ `applicant_types` vaut `Others (see text field ... for clarification)`. Le champ de détails indique sous « Who May Submit Proposals » que, pour le Scholarship Track, les propositions sont soumises par des institutions d'enseignement supérieur accréditées situées aux États-Unis, agissant pour leurs membres du corps professoral. Le même bloc comporte une autre piste institutionnelle pour l'Innovation Track. Une section distincte « Who May Serve as PI » décrit les postes/qualifications du PI et du personnel clé ; elle ne transforme pas ces personnes en demandeurs qui déposent eux-mêmes la proposition.

Annotation conservatrice : `NEEDS_REVIEW` / `scholarship_applicant_scope_institutional_only`.

### 25-514 — NSF S-STEM

Notice : [NSF Scholarships in Science, Technology, Engineering, and Mathematics (S-STEM)](https://www.grants.gov/search-results-detail/357498)

Le type de demandeur est lui aussi `Others`. La section « Who May Submit Proposals » limite le dépôt aux institutions d'enseignement supérieur. La section suivante « Who May Serve as PI » précise les rôles de professeurs, d'administrateurs académiques et de chercheurs institutionnels. Les étudiants bénéficiaires du programme ne sont donc pas, sur la base de cette notice, les entités qui soumettent la proposition Grants.gov.

Annotation conservatrice : `NEEDS_REVIEW` / `scholarship_applicant_scope_institutional_only`.

### DE-FOA-0002265 — University Nuclear Leadership Program

Notice : [University Nuclear Leadership Program — Scholarship and Fellowship Support](https://www.grants.gov/search-results-detail/329436)

Le champ `applicant_types` nomme directement les établissements privés et publics d'enseignement supérieur. `eligibility_text` est absent dans le snapshot extrait.

Annotation conservatrice : `NEEDS_REVIEW` / `scholarship_applicant_scope_institutional_only`.

## 3. Règle testée pour les sections « Who May Submit »

La politique `ScholarshipApplicantScopePolicy` reconnaît désormais une structure explicite de notice :

`Who May Submit Proposals: Proposals may only be submitted by the following: ...`

Elle lit la liste de demandeurs qui suit cette formule et arrête ce segment avant les titres suivants de type `Who May Serve`, `Who May Be` ou `Who May Act`. Des rubriques dédiées sont également reconnues : `Eligible Applicants`, `Who Can Apply?`, `Who May Apply?`, `Candidats admissibles`, `Demandeurs admissibles` et `Qui peut déposer une demande ?`. Les termes d'établissements employés comme lieu d'inscription (`students enrolled at universities`) ou comme adjectif (`university students`) ne sont pas interprétés comme des demandeurs institutionnels. Cette borne est importante : les personnes qui peuvent agir comme Principal Investigator, Co-PI ou personnel clé ne sont pas automatiquement les personnes morales/physiques autorisées à déposer la demande.

Dans les deux exemples Grants.gov où `applicant_types` vaut `Others`, la liste de dépôt identifie les institutions. Dans le troisième cas, le type de demandeur identifie déjà les institutions, même si le champ de description manque. Les trois observations doivent donc rester en revue pour un profil qui cherche à éviter de présenter des bourses institutionnelles comme des candidatures étudiantes directes.

## 4. Limites d'interprétation

Ces trois notices sont un échantillon local réduit, principalement américain. Elles ne représentent ni l'ensemble des bourses Grants.gov, ni les programmes africains, ni les conditions d'un utilisateur béninois. Le mot `SCHOLARSHIP` est une catégorie de classement de l'opportunité et ne signifie pas que l'étudiant est le demandeur officiel.

Le statut `ACCEPTED_FOR_DEDUPLICATION` signifie uniquement que les contrôles du profil et les preuves requises ont été satisfaits pour poursuivre la déduplication. Il ne certifie pas l'éligibilité personnelle, le pays de résidence, la nationalité, le niveau d'étude, la discipline, les ressources financières ou la capacité juridique de déposer une candidature. Les cas contradictoires, institutionnels ou non résolus doivent rester en revue.

Le corpus source-dérivé conserve les titres, numéros de notices, URL publiques et extraits d'éligibilité nécessaires à la reproductibilité. Les valeurs sont celles des snapshots disponibles localement au 28 décembre 2026 ; une évolution de la notice officielle doit entraîner une nouvelle observation/version, pas une modification silencieuse du cas antérieur.

## 5. Exécution des tests

Depuis `backend/` :

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/pytest -p pytest_asyncio.plugin -q tests/unit/domain/validation/test_source_item_validation_policy.py
```

Les tests paramétrés exécutent les deux corpus avec la même politique métier, tout en maintenant leur provenance distincte.


## 6. Corpus Bénin et Afrique

Les trente et une observations Bénin/Afrique et Afrique de l'Ouest ne sont pas fusionnées avec les trois fiches Grants.gov ni avec les scénarios synthétiques. Elles comprennent des avis de bourses nationales et d'allocations universitaires, des programmes de la BID et de la Chine, ainsi que des programmes panafricains, des fondations et des programmes régionaux de bourses qui reçoivent directement les candidatures individuelles. Les sources, extraits, échéances et canaux de dépôt sont décrits dans `scholarship-benin-africa-observations-v1.md`. Les appels historiques et les calendriers futurs sont explicitement différenciés à la date d'observation du 28 décembre 2026.

## 7. Audit hors ligne des trois corpus

Un validateur autonome vérifie les trois fichiers JSON sans réseau ni base de données : `backend/scripts/validation/audit_scholarship_corpora.py`.

Depuis la racine du dépôt :

```bash
cd backend
.venv/bin/python scripts/validation/audit_scholarship_corpora.py
```

Le contrôle vérifie les versions de schéma et types de corpus attendus, les identifiants uniques, les champs de preuve/annotation, les statuts métier permis, les URL officielles HTTPS, les dates ISO, et la cohérence des dates limites avec l'état (`open`, `closed_historical`, `deadline_on_observation_date`, `scheduled_opening`, ou absence d'appel courant). Il conserve les formes natives des champs (`applicant_types` sous forme de chaîne ou de liste selon le fournisseur), vérifie l'ordre ouverture/échéance et refuse toute date de publication postérieure à `observed_at` ; il n'effectue aucun enrichissement automatique. Quinze tests unitaires couvrent le succès, les doublons, les échéances et ouvertures incohérentes, les dates de publication futures, les URL mal formées et les cas où aucun appel courant n'est annoncé.

Résultat de référence au 28 décembre 2026 : 56 scénarios synthétiques, 3 observations Grants.gov et 31 observations Bénin/Afrique et Afrique de l'Ouest, soit **90 entrées** réparties sur les trois corpus.


## 8. Révision du corpus synthétique — 28 décembre 2026

Le corpus synthétique est passé à **56 scénarios** avec un cas où plusieurs sections `Who May Submit Proposals` apparaissent dans la même notice, séparées par une section `Who May Serve as PI`. Les deux blocs de demandeurs sont agrégés avant le verdict : les pistes individuelles et institutionnelles combinées imposent `NEEDS_REVIEW` / `scholarship_applicant_scope_conflicting_evidence`. La politique courante est `scholarship-applicant-scope-v6` et la validation Source Item `source-item-evidence-validation-v7-scholarship-scope`. Le module ciblé compte 103 tests. Le validateur autonome passe 15 tests et confirme 56 + 3 + 20 = 79 entrées.


## 9. Extension Afrique de l'Ouest — 28 décembre 2026

Six nouvelles observations officielles sont ajoutées au fichier Bénin/Afrique : trois sources ghanéennes (Stipendium Hungaricum, bourses saoudiennes, appel DAAD/UDS), deux nigérianes (Stipendium Hungaricum relayé par le ministère fédéral et bourse Kwara State), et un appel MEXT pour les candidats togolais. Les détails et limites figurent dans `scholarship-benin-africa-observations-v1.md`.

Le lot illustre des délais propres à un partenaire national et au portail international (Ghana/Nigeria — Stipendium Hungaricum), une date limite qui tombe exactement le jour de l'observation (Nigeria, 28 décembre 2026, sans heure précisée), une page dont le badge reste `Open` après son échéance explicite (Ghana, Arabie saoudite), et des candidatures individuelles transmises par une ambassade ou déposées via un portail d'État.

L'audit ajoute l'état temporel `deadline_on_observation_date`. Il exige que `application_deadline` corresponde exactement à `observed_at` et qu'une date limite soit présente ; aucune heure de clôture n'est inventée. La couverture totale est maintenant de 56 scénarios synthétiques + 3 observations Grants.gov + 20 observations officielles Bénin/Afrique de l'Ouest = **79 cas**. Le module de politique passe 105 tests et le module d'audit en passe 15.


## Extension GETFund / PWASI — 28 décembre 2026

Deux observations supplémentaires sont intégrées : l'avis GETFund Ghana 2026/2027, dont l'échéance initiale du 27 novembre a été officiellement prolongée au 11 décembre 2026, et le Presidential West African Scholarship Initiative (PWASI) 2026 du Ghana, destiné aux citoyens des autres États CEDEAO. PWASI couvre notamment trois places pour le Bénin, trois pour le Togo et trois pour le Nigeria. Son parcours distingue la candidature personnelle et la nomination ultérieure par une agence nationale ; la date limite d'endossement national est le 30 août 2026. Les deux appels sont historiques à l'observation du 28 décembre. Le corpus officiel compte 20 cas et le total des corpus passe à **56 + 3 + 20 = 79 entrées**.


## 10. Extension Burkina Faso / Togo / Sénégal / Côte d’Ivoire — 28 décembre 2026

Onze observations source-dérivées supplémentaires sont intégrées au corpus officiel : cinq parcours individuels ouverts sur SIGOBS Burkina Faso (deux bourses spécifiques et trois bourses d’excellence, clôture 15 janvier 2027) ; l’appel ICCR/AYUSH du Gouvernement indien relayé par l’Université de Kara (candidats togolais, historique, 15 mai 2026) ; l’appel EISMV Dakar pour 12 bourses de master réservé aux candidats sénégalais (historique, 15 décembre 2026 à 17 h) ; deux voies burkinabè de bourses nationales de licence 2026-2027, quatre places à 2iE et cinq à l’ESMT (historique, clôture 1er novembre 2026 à 23 h 59) ; deux descriptions ministérielles ivoiriennes de procédures individuelles pour études en Côte d’Ivoire et à l’étranger. Ces deux dernières sont classées `programme_guidance_no_current_call` : aucune fenêtre active ni échéance actuelle n’est publiée dans la page générale. Les détails, sources et limites se trouvent dans `scholarship-benin-africa-observations-v1.md`.

Le corpus source-dérivé officiel compte désormais **31 observations**. Le total combiné est **56 scénarios synthétiques + 3 observations Grants.gov + 31 observations officielles = 90 cas**. Le module `test_source_item_validation_policy.py` compte **116 tests** et l’audit autonome reste à **15 tests**. Les politiques métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope` ; ce lot n’a nécessité aucun changement de politique.


## 11. Extension Niger / Liberia / Sierra Leone / Guinée — 28 décembre 2026

Huit observations supplémentaires sont intégrées au corpus officiel : (1) les 24 concours professionnels du MFPTE Niger, dont le total corrigé est de 218 places et dont les épreuves sont reportées au 9 janvier 2027 ; les candidatures sont closes, mais la sélection reste à venir, état représenté par `application_closed_selection_pending` et un `selection_event_date` obligatoire ; (2) Government of Liberia Local Scholarship Program 2026-2027, réouvert jusqu’au 30 novembre 2026 ; (3) MOA-GVL Agriculture Scholarship, clôture 30 juin 2026 ; (4) University of Geneva MEIG via le ministère libérien, échéance 15 novembre 2026 ; (5) annonce de 140 bourses du ministère libérien en préparation, classée en guidance sans appel ; (6) Gbowee Peace Foundation Africa Scholarship 2026, clôture 30 novembre 2026, distinguée des bourses publiques ; (7) policy Grant-in-Aid du ministère sierra-léonais, sans échéance courante ; (8) enrôlement biométrique MESRS Guinée, formalité individuelle liée à l’accès à la bourse d’entretien, sans deadline d’appel.

Le corpus source-dérivé officiel compte désormais **39 observations**. Le total des trois corpus est **56 synthétiques + 3 Grants.gov + 39 observations officielles = 98 entrées**. Le module Source Item compte **124 tests** et le module d’audit autonome **19 tests**, soit **143 tests ciblés** ensemble. Les politiques métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`.


## 12. Extension Liberia — University of Tsukuba PEPP 2027-2029

Une observation supplémentaire conserve l’annonce du Ministry of Education Liberia du 3 novembre 2026 pour le Program in Economic and Public Policy de l’Université de Tsukuba au Japon (2027-2029). L’appel s’adresse aux professionnels libériens et porte une date limite au 15 novembre 2026. Les candidatures sont individuelles et doivent être déposées auprès du programme PEPP parallèlement à la demande d’admission. La page du ministère ne reproduit pas la fiche de critères complète : aucune condition académique, linguistique ou d’expérience non explicitée n’est ajoutée. Cette observation reste distincte de l’annonce du programme MEIG de l’Université de Genève.

Le corpus source-dérivé officiel compte maintenant **40 observations**, pour un total de **56 synthétiques + 3 Grants.gov + 40 officielles = 99 cas**. Le module Source Item compte **125 tests** ; le module d’audit offline compte **19 tests** ; les deux passent **144 tests** ensemble.


## 13. Extension Gambie — 28 décembre 2026

Deux observations officielles supplémentaires sont intégrées : (1) le formulaire de bourse du Personnel Management Office du Gouvernement gambien, destiné aux fonctionnaires et agents publics dont le programme d’études doit être relié à leur emploi ; les modalités sont disponibles, mais aucune fenêtre courante ni deadline n’est publiée ; (2) le programme TVET du National Youth Service Scheme, qui recrute individuellement des jeunes de 17 à 35 ans, les place pour deux ans dans une filière certifiante et documente la prise en charge complète et des allocations mensuelles pour les participants. Les deux cas sont classés `programme_guidance_no_current_call` et ne sont pas des appels ouverts datés.

Le formulaire MRC-Holland Foundation 2026 apparaît dans les ressources du ministère gambien de l’Éducation, mais le PDF n’a pas pu être inspecté visuellement et les critères/fenêtre 2026 ne sont pas vérifiables dans les informations accessibles. Il est donc exclu du corpus observé ; les critères d’une édition passée ne sont pas réutilisés pour l’année 2026.

Le corpus officiel compte désormais **42 observations**. Le total combiné est **56 synthétiques + 3 Grants.gov + 42 officielles = 101 cas**. Le module Source Item compte **127 tests** et le validateur offline **19 tests**, soit **146 tests** ensemble.


## 14. Extension Mali — 28 décembre 2026

Sept observations officielles supplémentaires couvrent les bourses Maroc 2026-2027 (190 places selon le communiqué signé : 155 licence, 25 master, 10 doctorat ; dépôt clos le 24 juillet), Inde/ICCR (20 bourses individuelles, clôture 15 avril), Chine 2027-2028 (22 bourses master/doctorat, dépôt clos le 11 décembre à 16 h), MOFCOM/CSC 2026-2027 (le Mali devait proposer dix dossiers, sans quota final de bourses explicitement indiqué ; clôture 8 mai à 17 h 30), Russie 2026-2027 (300 bourses annoncées, clôture 26 décembre 2025 à 17 h 30), procédure nationale générale CENOU/MON CENOU (guidance sans appel courant) et campagne CENOU en ligne des bacheliers de juin 2026 (article du 8 septembre sans échéance publiée).

Les données distinguent notamment les bourses annoncées des dossiers que l'État devait proposer à un partenaire étranger, et distinguent le résumé HTML DGESRS du communiqué marocain signé qui indique une ventilation complète des cycles. Aucun calendrier absent des annonces CENOU n'est inventé.

Le corpus source-dérivé officiel compte désormais **49 observations**. Le total combiné est **56 scénarios synthétiques + 3 observations Grants.gov + 49 observations officielles = 108 cas**. Le module `test_source_item_validation_policy.py` compte **140 tests**, le validateur offline **19 tests**, soit **159 tests ciblés**. Les versions métier restent inchangées (`scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`).


## 15. Extension Afrique de l’Est — 28 décembre 2026

Cinq observations officielles supplémentaires documentent des candidatures individuelles en Ouganda et en Tanzanie : Chinese Government Scholarship 2027-2028 (huit places, avec une nomination gouvernementale distincte du dépôt candidat sur CampusChina) ; Stipendium Hungaricum ougandais 2027-2028 (candidature universitaire et dossier national séparés, échéance nationale 15 janvier 2027) ; Mauritius–Africa Scholarship Scheme 2027 (dépôt personnel au Consulat de Maurice à Kampala, échéance 28 février 2027) ; Stipendium Hungaricum tanzanien (candidature en ligne exclusivement, clôture 15 janvier 2027 à 14 h CET) ; Nagoya University G30 2027 (second tour au 21 janvier 2027 à 6 h en Tanzanie, limité aux programmes participants et bourse compétitive distincte de l’admission).

Un avis MEIG tanzanien n'est pas compté : la date limite de demande de soutien financier (20 décembre 2026) est antérieure à la date d'observation, alors que la demande d'admission académique reste ouverte jusqu'au 15 février 2027. Le schéma actuel à deadline unique ne permet pas de représenter correctement les deux échéances ; le cas est exclu plutôt que de confondre admission et demande de bourse.

Le corpus source-dérivé officiel compte désormais **54 observations**. Le total des trois corpus est **56 cas synthétiques + 3 observations Grants.gov + 54 observations officielles = 113 cas**. Le module Source Item passe **150 tests** et l'audit offline **19 tests**, soit **169 tests ciblés** réunis. Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`.


## 16. Extension Kenya et Zambie — 28 décembre 2026

Huit observations officielles supplémentaires sont intégrées : Stipendium Hungaricum et Youth of Excellence Scheme of China (programme mondial relayé par le Kenya), bourses chinoises gouvernementales 2027-2028 (appel historique), Elimu 2027 voie générale (historique) et voie réfugiés/communautés d'accueil (historique, seuils distincts), bourses médicales cubaines (quatre places, appel ouvert), Mauritius–Africa Scholarship Scheme (15 places, appel ouvert) et bourses TEVET 2027 de Zambie (historique). Les cas conservent les étapes individuelles et nationales, les fuseaux horaires, les quotas et les critères de vulnérabilité ; les annonces de couverture partielle des frais ne sont pas transformées en prise en charge intégrale.

Le corpus source-dérivé officiel compte désormais **62 observations**. Le total des trois corpus est **56 cas synthétiques + 3 observations Grants.gov + 62 observations officielles = 121 cas**. Le module Source Item compte **166 tests** et le validateur offline **19 tests**, soit **185 tests ciblés**. Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`.


## 17. Extension Rwanda / Afrique du Sud / E-JUST — 28 décembre 2026

Six observations officielles sont ajoutées : bourses Rwanda–Chine 2027/2028 (échéance HECMIS 8 janvier), Stipendium Hungaricum Rwanda (double dépôt HEC MIS + portail international, 15 janvier), Mauritius–Africa Scholarship Scheme Rwanda (22 février), E-JUST TICAD9 africain (20 MSc, 22 PhD et 10 fellowships postdoctoraux, 10 janvier), Funza Lushaka Afrique du Sud pour les nouveaux candidats (31 janvier) et bourses DSAC 2027 en études patrimoniales (31 janvier). Les états et dates ont été observés au 28 décembre 2026 ; les différents canaux et types de soutien restent distingués.

Le corpus officiel compte **68 observations**. Le total combiné est **56 cas synthétiques + 3 Grants.gov + 68 observations officielles = 127 cas**. `test_source_item_validation_policy.py` passe **178 tests** et `test_scholarship_corpus_audit.py` **19 tests**, soit **197 tests ciblés**. Les versions métier ne changent pas.
