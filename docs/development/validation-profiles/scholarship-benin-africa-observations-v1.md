# Observations de candidatures bourses — Bénin et Afrique

**Corpus :** `benin-africa-scholarship-observations-v1`
**Date d'observation :** 28 décembre 2026
**Nombre d'observations :** 68
**État :** données source-dérivées pour tests internes ; aucune décision d'approbation métier.

## 1. Objet et méthode

Ce corpus complète les 56 scénarios synthétiques FR/EN et les 3 observations Grants.gov. Il conserve séparément les avis officiels béninois et les programmes panafricains/internationaux pour éprouver la politique sur d'autres canaux de dépôt que les propositions institutionnelles américaines.

Chaque observation se trouve dans `backend/tests/fixtures/validation/scholarship_benin_africa_observed_cases.json`. Le fichier conserve le titre de la source, l'organisme, l'URL officielle, la date de publication lorsqu'elle est explicitement connue, la date limite lorsqu'elle est indiquée, l'état de cette échéance au 28 décembre 2026, une citation/paraphrase de la preuve relative au demandeur, le canal effectif de candidature et une annotation du jugement.

Les extraits dans le fichier sont des segments représentatifs et non une reproduction intégrale des avis. Les deadlines laissées à `null` ne sont pas déduites : elles ne sont pas indiquées dans la page observée ou dépendent du partenaire/du programme.

## 2. Avis officiels béninois

### 2.1 Bourse chinoise 2027-2028 — DBAU / MESRS

Source officielle : [DBAU — Bourse chinoise 2027-2028](https://bourses.enseignementsuperieur.gouv.bj/bourse-chinoise-2027-2028/)

L'avis indique que les personnes intéressées peuvent faire acte de candidature et détaille les conditions selon le cycle (baccalauréat, licence, master ou doctorat), la nationalité, l'âge et les pièces du dossier. La procédure comprend le formulaire « Scholarship Application for Students » sur CampusChina (Type A, agence 2041) et le dépôt du dossier auprès de la DBAU. La date limite annoncée est le **12 janvier 2027 à 12 h 30**.

**Portée du demandeur :** personne physique / candidat individuel. La DBAU réceptionne et instruit le dossier dans la procédure nationale ; cela ne signifie pas qu'une université dépose la candidature à la place de l'étudiant.

### 2.2 Bourses chinoises pour les États membres de l'OCI 2027-2028

Source officielle : [DBAU — Bourses du Gouvernement chinois pour les États membres de l'OCI](https://bourses.enseignementsuperieur.gouv.bj/bourses-du-gouvernement-chinois-pour-les-etats-membres-de-loci-2027-2028/)
Communiqué signé : [Ministère de l'Économie et des Finances, 10 décembre 2026](https://bourses.enseignementsuperieur.gouv.bj/wp-content/uploads/2026/12/COM.-BOURSE-CHINE.pdf)

Le communiqué vise explicitement les personnes ressortissantes des États membres de l'OCI, dont le Bénin. Le candidat effectue la candidature sur CampusChina (Type A, agence 6821), remplit ses informations personnelles et dépose les pièces en ligne. Une seconde démarche consiste à transmettre à la DGCI des informations d'identification du candidat ; le communiqué précise qu'aucune pièce de candidature ne doit être envoyée à la DGCI. Cette transmission administrative ne constitue pas le dépôt de la demande de bourse.

**Portée du demandeur :** personne physique / ressortissant candidat. L'article consulté ne précise pas de date limite générale ; le corpus ne lui en invente donc pas.

### 2.3 Bourses de la Banque islamique de développement 2027-2028

Source officielle : [DBAU — Appel BID 2027-2028](https://bourses.enseignementsuperieur.gouv.bj/banque-islamique-de-developpement-bid-appel-a-candidatures-pour-les-bourses-detudes-2027-2028/)
Annonce officielle BID : [Programmes de bourses 2027-2028](https://bourses.enseignementsuperieur.gouv.bj/wp-content/uploads/2026/12/Announce-A.Y.-2027-2028.pdf)

L'appel vise les ressortissants des pays membres de la BID, dont le Bénin. Les programmes annoncés couvrent le master ès sciences, les études doctorales/postdoctorales en hautes technologies, ainsi que les études de licence et la formation technique/professionnelle. La candidature est exclusivement en ligne, directement sur le portail de la BID ; la direction béninoise ne reçoit pas de dossier physique. Date limite indiquée : **8 janvier 2027**.

**Portée du demandeur :** candidat individuel ressortissant d'un pays membre. Les conditions propres à chaque programme restent à vérifier sur le portail de la BID ; l'observation ne certifie pas l'éligibilité d'un candidat donné.

### 2.4 Allocations universitaires des Universités publiques du Bénin 2026-2027

Source officielle : [DBAU — Ouverture des demandes en ligne d'allocations universitaires 2026-2027](https://bourses.enseignementsuperieur.gouv.bj/ouverture-des-demandes-en-ligne-des-allocations-universitaires-au-titre-de-2025-2026/)

L'avis s'adresse aux étudiants allocataires des Universités publiques du Bénin. Il précise qu'aucun étudiant ne peut bénéficier de l'allocation sans soumettre sa demande en ligne dans les délais et qu'une inscription préalable dans une université publique est obligatoire. La clôture annoncée est le **5 février 2027 à minuit**.

**Portée du demandeur :** étudiant individuel déjà inscrit et allocataire. La mention des universités décrit l'affiliation exigée ; elle ne désigne pas ces universités comme demandeurs institutionnels.

### 2.5 Bourse algérienne 2026-2027 — formation universitaire (cas historique)

Source officielle : [DBAU — Bourse algérienne 2026-2027, formation universitaire](https://bourses.enseignementsuperieur.gouv.bj/bourse-algerienne-2026-2027_formation-universitaire/)

L'avis concerne 70 places de formation universitaire. Il décrit des conditions adressées aux candidats titulaires du baccalauréat et indique que la candidature s'effectue par dépôt d'un dossier physique à la DBAU. La date limite était le **17 septembre 2026 à 12 h 00** ; l'appel est donc classé `closed_historical` à la date d'observation.

**Portée du demandeur :** candidat individuel. Ce cas reste utile pour tester la portée même après clôture ; il ne doit pas être présenté comme une offre encore ouverte.

## 3. Programmes africains et internationaux

### 3.1 Mastercard Foundation Scholars Program

Source officielle : [Fondation Mastercard — Où postuler ?](https://mastercardfdn.org/fr/what-we-do/our-programs/mastercard-foundation-scholars-program/where-to-apply/)

La Fondation indique que le programme est mis en œuvre par des universités et ONG partenaires et que chaque partenaire gère le processus de candidature et la décision. La personne qui souhaite devenir boursière doit postuler directement auprès de l'établissement affilié qu'elle souhaite fréquenter. Les procédures et échéances varient selon le partenaire.

**Portée du demandeur :** candidat individuel (étudiant/jeune souhaitant devenir boursier). Le partenaire est le gestionnaire de la candidature, pas un demandeur qui remplace l'étudiant.

### 3.2 Masters conjoints Erasmus Mundus — information Campus France Bénin

Source officielle : [Campus France Bénin — Bourses](https://www.benin.campusfrance.org/les-bourses)

La page précise que les étudiants du monde entier peuvent postuler aux masters conjoints Erasmus Mundus et que les étudiants déposent directement leur candidature auprès de l'établissement qui gère le programme choisi. Les bourses peuvent couvrir les frais de voyage et de visa. Les échéances sont propres aux programmes ; cette page de guidance ne définit pas une date limite unique.

**Portée du demandeur :** étudiant individuel. Cette observation décrit le mécanisme de candidature des programmes, pas un appel unique à date uniforme.

### 3.3 Université panafricaine — appel 2026-2027 (cas historique)

Source officielle : [PAU — Appel à candidatures pour les bourses 2026-2027](https://pau-au.africa/news-events/news/news-detail?cHash=0b98eda861fb4e97b100672a8b4795c0&tx_news_pi1%5Baction%5D=detail&tx_news_pi1%5Bcontroller%5D=News&tx_news_pi1%5Bnews%5D=579)
Appel en français : [PDF officiel](https://www.pau-au.africa/fileadmin/user_upload/appel_candidature_%C3%A9tudiant_2026_fr.pdf)

L'UPA invite les jeunes candidats diplômés de pays africains et de la diaspora à postuler pour des programmes de master ou de doctorat. Les demandes de bourse sont remplies en ligne sur la plateforme de soumission. L'appel a été lancé le 15 novembre 2025 et clôturé le **15 décembre 2025** ; il est conservé comme observation historique, pas comme opportunité ouverte.

**Portée du demandeur :** candidat individuel originaire d'un pays africain ou de la diaspora.

### 3.4 Bourse Mandela Rhodes — promotion 2028

Source officielle : [Fondation Mandela Rhodes — Découvrir et postuler](https://www.mandelarhodes.org/fr/scholarship/apply/)

La Fondation cible notamment les étudiants citoyens de pays africains, âgés de 19 à 29 ans l'année de candidature, pour des études de deuxième cycle en Afrique du Sud. La candidature à la bourse se fait personnellement en ligne. Le candidat doit aussi demander lui-même son admission auprès d'un établissement sud-africain ; la Fondation ne réalise pas cette demande d'admission à sa place. L'ouverture de la candidature 2028 est annoncée au **9 mars 2027**, avec une date limite au **14 avril 2027 à 23 h 59 UTC+2**.

**Portée du demandeur :** candidat individuel citoyen d'un pays africain. Au 28 décembre 2026, la période est programmée mais pas encore ouverte (`scheduled_opening`).


### 3.5 AIMS AI for Science Master’s Program 2027-2028

Source officielle : [AIMS — Apply](https://ai.aims.ac.za/apply)
Présentation : [AIMS AI for Science](https://ai.aims.ac.za/)

Le programme vise des étudiants de pays africains qui résident en Afrique au moment de la candidature (avec une exception de résidence pour les étudiants déplacés par la guerre). Les candidats doivent satisfaire aux exigences de citoyenneté, de diplôme de premier cycle et d'absence de bourse antérieure auprès d'un centre AIMS. La candidature est individuelle sur le portail AIMS. L'ouverture est annoncée le **4 janvier 2027** et la date limite du premier tour est le **8 mars 2027 à 23 h 59 SAST**.

**Portée du demandeur :** étudiant africain candidat individuellement. Au 28 décembre 2026, l'ouverture est programmée mais pas encore effective (`scheduled_opening`).

### 3.6 DAAD In-Country/In-Region — Afrique subsaharienne (appel historique)

Source officielle : [DAAD — Scholarship database, programme In-Country/In-Region](https://www2.daad.de/deutschland/stipendium/datenbank/en/21148-scholarship-database/?daad=&detail=10000486&intention=&origin=140&page=1&q=&status=4&subjectGrps=)
Présentation : [DAAD — In-Country/In-Region Programme](https://www.daad.de/en/information-services-for-higher-education-institutions/further-information-on-daad-programmes/in-countryin-region-programme-in-developing-countries/)

Le programme finance des masters et doctorats liés au développement pour des diplômés et postgradués d'Afrique subsaharienne. Le candidat dépose sa demande selon les consignes du programme de diplôme et de l'établissement d'accueil ; les procédures varient selon la formation. La date limite affichée pour l'appel observé est le **21 décembre 2026** ; le cas est donc classé `closed_historical` au 28 décembre 2026.

**Portée du demandeur :** diplômé/postgradué individuel. L'établissement d'accueil met en œuvre le programme mais n'est pas le candidat à la place de l'étudiant.

### 3.7 Japan Africa Dream Scholarship (JADS) — Banque africaine de développement

Source officielle : [AfDB — Application Procedures](https://www.afdb.org/en/about-us/careers/japan-africa-dream-scholarship-jads-program/application-procedures)
Éligibilité : [AfDB — Who is eligible to apply?](https://www.afdb.org/fr/about-us/careers/japan-africa-dream-scholarship-jads-program/who-is-eligible-to-apply)

La procédure officielle indique que le candidat prépare et soumet lui-même une demande d'admission auprès d'une université partenaire JADS. L'université évalue les candidats, sélectionne les personnes admissibles, délivre une offre provisoire et transmet ensuite à la Banque africaine de développement la liste des candidats sélectionnés. La procédure précise qu'aucune demande distincte à la Banque n'est nécessaire. Cette notice décrit un mécanisme de programme ; elle ne fournit pas une échéance d'appel courant dans l'observation retenue.

**Portée du demandeur :** candidat individuel qui sollicite l'admission. L'université partenaire est l'évaluateur et l'organisme d'endossement, pas le bénéficiaire qui dépose en lieu et place du candidat. L'état est `programme_guidance_no_current_call`.

## 4. Résumé des statuts au 28 décembre 2026

| Observation | État de l'appel / calendrier | Canal de dépôt | Demandeur interprété |
|---|---|---|---|
| Bourse chinoise DBAU 2027-2028 | Ouvert ; 12 janv. 2027 | CampusChina + dossier DBAU | Personne physique |
| Chine / OCI 2027-2028 | Date limite non indiquée dans l'article consulté | CampusChina ; notification DGCI séparée | Ressortissant candidat |
| BID 2027-2028 | Ouvert ; 8 janv. 2027 | Portail BID direct | Ressortissant candidat |
| Allocations UPB 2026-2027 | Ouvert ; 5 févr. 2027 | Portail DBAU | Étudiant allocataire |
| Bourse algérienne 2026-2027 | Fermé ; 17 sept. 2026 | Dossier individuel DBAU | Candidat |
| Mastercard Foundation | Délais par partenaire | Établissement partenaire direct | Étudiant candidat |
| Erasmus Mundus | Délais par programme | Établissement gestionnaire | Étudiant candidat |
| Université panafricaine 2026-2027 | Fermé ; 15 déc. 2025 | Portail PAU | Jeune candidat africain |
| Mandela Rhodes 2028 | Ouverture 9 mars 2027 ; clôture 14 avr. 2027 | Plateforme Fondation puis admission universitaire séparée | Citoyen africain candidat |
| AIMS AI for Science 2027-2028 | Ouverture 4 janv. 2027 ; clôture 8 mars 2027 | Portail AIMS direct | Étudiant africain candidat |
| DAAD In-Country/In-Region | Fermé ; 21 déc. 2026 | Procédure du programme/établissement hôte | Diplômé candidat |
| AfDB JADS | Guidance programme, pas d'appel courant indiqué | Candidat demande admission à l'université partenaire ; celle-ci endosse à l'AfDB | Candidat individuel |
| MEXT Japon 2027 — Togo | Fermé ; 3 juin 2026 à 16 h | Pré-inscription individuelle à l'ambassade accréditée au Togo | Candidat togolais |
| Stipendium Hungaricum 2027-2028 — Nigeria | Date limite DSA le 28 déc. 2026, jour de l'observation ; heure non indiquée | Demande individuelle + dossier séparé au Department of Scholarship Awards | Candidat individuel |
| Bourse Kwara State 2026 — Nigeria | Fermé ; 8 nov. 2026 | Compte personnel et portail en ligne | Étudiant originaire de Kwara |
| Stipendium Hungaricum 2027-2028 — Ghana | Ouvert ; échéance nationale 16 janv. 2027 | Portail hongrois et pièces individuelles transmises à la Ghana Scholarships Authority | Candidat ghanéen |
| Bourses universitaires d'Arabie saoudite — Ghana | Fermé ; 28 oct. 2026 (badge de page encore « Open ») | Portail Study in Saudi | Candidat ghanéen |
| DAAD / UDS MPhil Agricultural Economics 2027-2028 — Ghana | Fermé ; 12 nov. 2026 | Portail DAAD et admission UDS séparée | Candidat national/résident d'Afrique subsaharienne |

## 5. Interprétation et limites

Les dix-huit observations indiquent une candidature portée par une personne physique, même lorsque le dépôt est réceptionné par une administration nationale ou géré par une université partenaire. La procédure de dépôt (`DBAU`, portail d'une organisation, admission universitaire séparée) doit être conservée distinctement de l'identité du demandeur.

Le cas des allocations des universités publiques montre qu'un nom d'université peut décrire le lieu d'inscription ou l'affiliation du candidat plutôt qu'un demandeur institutionnel. Le cas OCI-Chine montre aussi qu'une notification administrative parallèle à une autorité ne remplace pas la candidature en ligne du candidat.

Les résultats `ACCEPTED_FOR_DEDUPLICATION` de ce corpus testent uniquement la portée du demandeur au regard des extraits transcrits. Ils ne certifient pas la nationalité, l'âge, le diplôme, la filière, la situation financière, l'admission à l'université, le respect des dates, ou l'éligibilité personnelle d'un utilisateur. Les délais et règles des partenaires doivent être revérifiés au moment d'une recherche réelle. Le profil `scholarship-general-v1` reste un DRAFT non approuvé.


## 6. Extension de l'échantillon en Afrique de l'Ouest — 28 décembre 2026

### 6.1 Togo — bourses MEXT 2027

Source officielle : [Ambassade du Japon au Togo — MEXT 2027](https://www.ci.emb-japan.go.jp/itpr_ja/11_000001_01846.html)
FAQ officielle : [Bourses du Gouvernement du Japon 2027](https://www.ci.emb-japan.go.jp/files/101021097.pdf)

La page officielle précise que l'ambassade du Japon en Côte d'Ivoire est également accréditée au Togo. Pour l'édition 2027, les candidats togolais pouvaient postuler aux catégories « Research Students » et « Undergraduate Students ». La date limite de transmission de la pré-inscription était le **3 juin 2026 à 16 h**. La FAQ décrit une pré-inscription réalisée par le candidat, transmise par courriel ou par dépôt à l'ambassade. Le corpus classe donc ce cas comme `closed_historical` au 28 décembre 2026.

**Portée du demandeur :** candidat togolais individuel. La représentation diplomatique réceptionne le dossier, mais le candidat reste le demandeur.

### 6.2 Nigeria — Stipendium Hungaricum 2027-2028

Source officielle : [Federal Ministry of Education Nigeria — Stipendium Hungaricum 2027/2028](https://education.gov.ng/stipendium-hungaricum-scholarship-2027-2028-academic-year/)
Mise à jour du programme hongrois : [Prolongation du délai général au 1er février 2027](https://stipendiumhungaricum.hu/news/application-deadline-extended-to-1-february-2027-important-updates-for-applicants/)

L'avis du ministère nigérian, publié le 16 décembre 2026, demande aux candidats de fournir une copie du formulaire d'application, des pièces académiques (WAEC pour le premier cycle, diplôme pour les cycles supérieurs), du certificat NYSC le cas échéant et de l'acte de naissance au Department of Scholarship Awards. La date limite pour cette transmission nationale est le **28 décembre 2026**, sans heure de clôture indiquée. La plateforme hongroise a, séparément, prolongé la date générale de soumission en ligne au 1er février 2027. Ces deux dates concernent des étapes distinctes ; le corpus conserve la date nationale comme date limite du parcours relayé par le ministère.

**Portée du demandeur :** candidat individuel. La date nationale tombe exactement le jour de l'observation ; l'état `deadline_on_observation_date` évite d'affirmer que l'appel était déjà fermé ou encore ouvert à une heure non documentée.

### 6.3 Nigeria — Kwara State Scholarship Board 2026

Source officielle : [Kwara State Scholarship Board — portail d'inscription](https://scholarship.kwarastate.gov.ng/portal/register.php)
Guide et annonces : [Kwara State Scholarship Board — Eligibility](https://scholarship.kwarastate.gov.ng/portal/advert.php)

Le portail vise les étudiants de premier cycle originaires de l'État de Kwara et inscrits dans des établissements d'enseignement supérieur. Il indique que l'utilisateur doit créer un compte personnel et fournir des documents individuels, dont un certificat de citoyenneté de l'administration locale, une lettre d'admission et une carte d'identité institutionnelle. La fenêtre annoncée allait du **26 octobre au 8 novembre 2026** ; le portail affiche désormais « Application is closed ».

**Portée du demandeur :** étudiant individuel originaire de Kwara. Le fait d'être inscrit dans un établissement est une condition d'affiliation, pas une candidature déposée par cet établissement.

### 6.4 Ghana — Stipendium Hungaricum 2027-2028

Source officielle : [Ghana Scholarships Authority — offre de bourses du Gouvernement hongrois](https://scholarships.gov.gh/opportunities/offer-of-scholarships-by-the-government-of-hungary-under-the-educational-exchange-programme-tenable-in-hungary-1)
Mise à jour officielle du programme : [Prolongation du délai hongrois général](https://stipendiumhungaricum.hu/news/application-deadline-extended-to-1-february-2027-important-updates-for-applicants/)

L'avis publié le 21 décembre 2026 s'adresse aux citoyens ghanéens résidant au Ghana. Il décrit les critères par cycle : WASSCE et âge maximal pour le premier cycle ; diplôme pertinent, mention minimale, expérience professionnelle et service national accompli pour le master et le doctorat. Le candidat remplit le formulaire sur le portail hongrois puis transmet à la Ghana Scholarships Authority une version écrite avec ses pièces individuelles. La date limite de transmission à l'autorité ghanéenne est le **16 janvier 2027**. Le programme hongrois a repoussé son échéance générale en ligne au **1er février 2027** ; cette prolongation ne remplace pas la date antérieure fixée par l'autorité ghanéenne pour les pièces nationales.

**Portée du demandeur :** candidat individuel, citoyen ghanéen résidant au Ghana. Les deux dates sont conservées séparément pour ne pas fusionner les procédures nationales et internationales.

### 6.5 Ghana — bourses dans des universités d'Arabie saoudite 2026

Source officielle : [Ghana Scholarships Authority — Scholarship Opportunities in the Kingdom of Saudi Arabia](https://scholarships.gov.gh/opportunities/scholarship-oppurtunities-in-the-kingdom-of-saudi-arabia)

L'avis s'adresse aux citoyens ghanéens résidant au Ghana et demande aux candidats de déposer leur demande sur le portail Study in Saudi. La date limite publiée est le **28 octobre 2026**. Bien que la page consultée conserve un badge `Open`, sa date limite est passée au 28 décembre 2026 : le corpus retient donc `closed_historical` et signale explicitement cette incohérence d'interface.

**Portée du demandeur :** candidat individuel. L'annotation distingue le contenu daté de l'avis de son badge de statut qui paraît périmé.

### 6.6 Ghana et Afrique subsaharienne — DAAD / UDS 2027-2028

Source officielle : [University for Development Studies — DAAD Scholarship Applications 2027/2028](https://uds.edu.gh/announcements/call-for-daad-scholarship-applications-for-20272028-anc)

L'appel du 4 novembre 2026 porte sur le MPhil en Agricultural Economics. Il vise notamment les nationaux ou résidents permanents d'un pays d'Afrique subsaharienne titulaires d'une licence de trois ou quatre ans avec au moins une Second-Class Upper, dont le diplôme le plus récent ne remonte pas à plus de six ans. Le candidat doit effectuer deux démarches personnelles : candidature DAAD en ligne et demande distincte d'admission à l'UDS. La date limite DAAD était le **12 novembre 2026 à minuit CET** ; l'appel est historique à la date d'observation.

**Portée du demandeur :** candidat individuel d'Afrique subsaharienne. L'université est l'établissement d'accueil et d'admission, pas le demandeur de bourse à la place du candidat.

### 6.7 Couverture et précautions temporelles

Ces six ajouts portent le corpus source-dérivé à **18 observations** et ajoutent trois pays d'Afrique de l'Ouest aux cas béninois et panafricains déjà conservés. Les statuts couvrent des appels ouverts, historiques fermés et une échéance située exactement le jour de l'observation. Le portail Nigeria/Hongrie illustre qu'une échéance nationale et une échéance générale peuvent concerner deux étapes différentes. Le cas Ghana/Arabie saoudite illustre qu'un badge d'état visible peut être périmé alors que la date limite explicite est passée. Aucun de ces cas ne certifie l'éligibilité personnelle d'un utilisateur.

## 7. Extension GETFund et bourse régionale CEDEAO — 28 décembre 2026

### 7.1 Ghana — GETFund Local Scholarships 2026/2027

Source officielle : [GETFund — ouverture des bourses locales 2026/2027](https://getfund.gov.gh/news/getfund-opens-applications-for-2026-27-undergraduate-and-postgraduate-local-scholarships)
Avis officiel de prolongation : [GETFund — extension de l'échéance au 11 décembre 2026](https://www.getfund.gov.gh/news/getfund-extends-local-scholarship-application-deadline-to-december-11-2026)

Le Ghana Education Trust Fund a ouvert les candidatures locales 2026/2027 pour les diplômes, HND et licences au premier cycle, ainsi que les masters et doctorats au cycle postgraduate. L'avis initial du 2 octobre 2026 fixait la clôture au 27 novembre 2026 ; l'avis de prolongation du 27 novembre remplace cette échéance par le **11 décembre 2026**. Les candidatures et pièces justificatives sont déposées individuellement sur le portail officiel GETFund. À la date d'observation du 28 décembre, l'appel est donc `closed_historical`.

**Portée du demandeur :** candidat individuel inscrit ou admis dans un établissement tertiaire accrédité au Ghana. L'établissement constitue un critère d'admissibilité et non le demandeur de la bourse.

### 7.2 Ghana / CEDEAO — Presidential West African Scholarship Initiative (PWASI) 2026

Source officielle : [Ghana Scholarships Authority — Presidential West African Scholarship Initiative 2026](https://scholarships.gov.gh/opportunities/presidential-west-african-scholarship-initiative-pwasi-2026)

Le Gouvernement du Ghana propose des bourses d'études à temps plein dans les établissements publics ghanéens aux citoyens des États membres de la CEDEAO autres que le Ghana, pour les cycles licence, master et doctorat. L'avis publié le 3 juin 2026 mentionne notamment trois places pour le Bénin, trois pour le Togo et trois pour le Nigeria. Les domaines prioritaires incluent l'ingénierie, l'informatique, l'intelligence artificielle, la science des données, la cybersécurité, les énergies renouvelables, la santé et l'agriculture.

Le parcours comporte plusieurs étapes qu'il faut conserver séparément : le candidat sollicite personnellement une admission dans un établissement public ghanéen ; il transmet ensuite ses justificatifs académiques et sa demande sur le portail de la Ghana Scholarships Authority ; l'autorité présélectionne les dossiers et les transmet à l'agence nationale de nomination du pays concerné ; cette agence effectue la nomination et transmet le formulaire d'endossement national. La date limite indiquée pour la réception des formulaires nationaux par le Ghana est le **30 août 2026**. L'appel est `closed_historical` au 28 décembre 2026.

**Portée du demandeur :** candidat individuel ressortissant d'un État CEDEAO autre que le Ghana, dont le Bénin, le Togo ou le Nigeria. L'agence nationale intervient comme organe de nomination après la candidature personnelle ; elle ne remplace pas le candidat comme demandeur initial.

### 7.3 Couverture et précautions

Ces deux observations portent le corpus officiel à **20 cas**. Le cas GETFund illustre une modification explicite de deadline par un avis de prolongation ; le cas PWASI teste un parcours régional à plusieurs niveaux où une agence nationale intervient après la soumission individuelle. Les dates sont celles des étapes décrites dans les avis officiels et ne doivent pas être interprétées comme une preuve de l'ouverture actuelle d'un appel.

---

## 8. Extension Burkina Faso, Togo, Sénégal et Côte d’Ivoire — 28 décembre 2026

### 8.1 Burkina Faso — cinq parcours ouverts sur SIGOBS

Source officielle : [SIGOBS — Système intégré de gestion de l’orientation et des bourses scolaires, MESFPT](https://www.sigospb.formationpro.gov.bf/)

Au relevé du 28 décembre 2026, le portail SIGOBS affichait cinq offres ouvertes de la session 2026, toutes avec une clôture au **15 janvier 2027** :

- bourse spécifique en cours de cycle au post-primaire (enseignement général et technique) ;
- bourse spécifique en cours de cycle au secondaire (enseignement général et technique) ;
- bourse d’excellence en cours de cycle en formation professionnelle ;
- bourse d’excellence en cours de cycle au secondaire (enseignement général et technique) ;
- bourse d’excellence en cours de cycle au post-primaire (enseignement général et technique).

Pour les bourses spécifiques, la présentation de SIGOBS indique que le dispositif s’adresse aux apprenants en situation de vulnérabilité admis aux concours scolaires et inscrits dans les établissements concernés. Les cinq formulaires de création de compte recueillent des données personnelles et scolaires (nom, prénoms, date de naissance, moyenne 2025, téléphone et, facultativement, adresse électronique). Le portail indique un parcours individuel : vérification, création d’un compte personnel, choix d’une bourse puis soumission du dossier en ligne. Les critères complets de sélection des trois offres d’excellence ne sont pas tous exposés sur la page publique ; le corpus ne les complète pas par supposition.

**Portée du demandeur :** apprenant/candidat individuel. L’établissement est le lieu d’inscription, pas le demandeur qui dépose la bourse.

**État temporel :** cinq offres marquées ouvertes à l’observation du 28 décembre 2026, clôture commune le 15 janvier 2027.

### 8.2 Togo — bourses du Gouvernement indien AYUSH / ICCR 2026-2027

Source officielle : [Université de Kara — Bourses d’études du Gouvernement indien 2026-2027](https://univkara.tg/appel-a-candidatures-bourses-detudes-du-gouvernement-indien-2026-2027/)

L’avis du ministère délégué chargé de l’Enseignement supérieur et de la Recherche scientifique, relayé par l’Université de Kara le **29 avril 2026**, informe les étudiants togolais de bourses de l’ICCR offertes au nom du ministère AYUSH du Gouvernement indien. Les niveaux annoncés sont la licence, le master et le doctorat. Chaque étudiant intéressé doit soumettre personnellement sa candidature en ligne sur le portail A2A Scholarship de l’ICCR. La date limite publiée est le **15 mai 2026**.

**Portée du demandeur :** étudiant togolais candidat individuel. **État temporel :** appel historique fermé à la date d’observation.

### 8.3 Sénégal — EISMV Dakar, 12 bourses de master 2026-2027

Document officiel signé : [EISMV — Appel à candidature pour 12 bourses de Master en santé et productions animales](https://www.eismv.org/wp-content/uploads/2026/12/Appel-a-candidature-pour-12-bourses-de-Master-en-sante-et-Productions-animales.pdf)

L’appel signé par la Direction générale de l’EISMV est daté du **1er décembre 2026**. Il vise douze étudiants pour des recherches en santé et productions animales et réserve explicitement l’éligibilité aux personnes de nationalité sénégalaise titulaires d’un certificat de fin d’études de l’EISMV, d’un M1 en santé/production animale selon le sujet, ou d’un doctorat vétérinaire. Une excellente maîtrise du français et une assez bonne maîtrise de l’anglais sont requises. La bourse couvre l’année 2026-2027 à partir de janvier 2027, pour douze mois ; elle prend en charge les frais du master et prévoit un forfait annuel de **950 000 FCFA**. Chaque candidat envoie son dossier personnel par courriel à la Direction générale. La date limite était le **15 décembre 2026 à 17 h**.

**Portée du demandeur :** candidat individuel sénégalais. La restriction de nationalité est conservée telle qu’écrite et ne doit pas être généralisée aux autres pays membres de l’EISMV. **État temporel :** appel historique fermé au 28 décembre 2026.

### 8.4 Burkina Faso — bourses nationales de licence à 2iE et à l’ESMT 2026-2027

Communiqué officiel signé du MESRI/DGCOB : [Communiqué DGCOB du 26 octobre 2026 — hébergé par 2iE](https://www.2ie-edu.org/wp-content/uploads/2026/10/Communique-DGCOB.pdf)
Répertoire institutionnel : [Direction générale du Conseil à l’Orientation universitaire et des Bourses — offres de bourses](https://www.dgcob.gov.bf/bourses/offres-de-bourses)

Le communiqué ministériel du **26 octobre 2026** annonce quatre bourses nationales de licence à l’Institut International d’Ingénierie de l’Eau et de l’Environnement (2iE) et cinq à l’École Supérieure Multinationale des Télécommunications (ESMT), antenne de Ouagadougou. Le candidat devait être un bachelier burkinabè de la session 2026 admis au premier tour, avoir au moins **14/20**, être âgé de **22 ans au plus au 31 décembre 2026**, ne pas être salarié et être inscrit en première année de licence dans l’une des deux écoles. Chaque candidat devait choisir un seul établissement.

La candidature était personnelle sur CampusFaso avec l’Identifiant national étudiant (INE), en téléversant les pièces individuelles. La fenêtre de dépôt allait du **27 octobre au 1er novembre 2026 à 23 h 59**. Les deux voies sont conservées comme observations distinctes, car les quotas sont propres à chaque école.

**Portée du demandeur :** bachelier burkinabè individuel. **État temporel :** deux appels historiques fermés.

### 8.5 Côte d’Ivoire — documentation des voies de bourses nationales et à l’étranger

Source officielle : [Ministère de l’Enseignement supérieur et de la Recherche scientifique — Bourse Côte d’Ivoire et Hors Côte d’Ivoire](https://www.enseignement.gouv.ci/dossier/bourse-cote-divoire-et-hors-cote-divoire-12)

La page ministérielle décrit deux démarches distinctes. Pour une bourse d’études en Côte d’Ivoire, l’étudiant s’inscrit en ligne, imprime sa fiche et constitue un dossier personnel comprenant notamment les justificatifs d’identité et de scolarité ; le dépôt physique suit le circuit de la scolarité ou du CROUS compétent. Pour les bourses hors Côte d’Ivoire, le dossier est également nominatif et comprend notamment acte de naissance, certificat de nationalité ivoirienne, cursus détaillé, relevés de notes, carte d’étudiant et demande manuscrite. Une recommandation des autorités académiques fait partie du dossier, mais celles-ci n’en deviennent pas les demandeurs.

La page ne présente pas d’appel 2026-2027 daté, ne fournit pas de fenêtre courante et contient des exemples documentaires renvoyant à d’anciennes années académiques. Les deux observations sont donc classées `programme_guidance_no_current_call`, sans date limite inventée ; elles documentent le parcours administratif et non une opportunité actuellement ouverte.

**Portée du demandeur :** étudiant/élève candidat individuel ; les établissements, CROUS et autorités académiques interviennent comme lieux de dépôt ou instances de recommandation.

### 8.6 Bilan de l’extension

Cette extension ajoute **11 observations** : cinq voies SIGOBS actives au Burkina Faso, une bourse ICCR relayée au Togo, un appel de master réservé aux candidats sénégalais, deux appels ministériels burkinabè de bourses de licence et deux fiches de procédure générale ivoirienne sans appel courant. Le corpus source-dérivé officiel compte désormais **31 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 31 observations officielles = 90 cas**.

Les échéances restent séparées selon leur nature : appels ouverts à échéance future, appels historiques fermés et guidance sans appel actif. Ces résultats valident uniquement la portée apparente du demandeur dans les avis transcrits ; ils ne certifient pas l’éligibilité personnelle d’un utilisateur.

---

## 9. Extension Niger, Liberia, Sierra Leone et Guinée — 28 décembre 2026

### 9.1 Niger — 24 concours professionnels de bourses 2026-2027

Source officielle MFPTE : [Publication de la liste des candidats autorisés aux 24 concours professionnels — 22 décembre 2026](https://mfpte.gouv.ne/🇳🇪-mfpte-22-decembre-2026-publication-de-la-liste-des-candidats-autorises-aux-24-concours-professionnels/)
Rectificatif des places : [MFPTE — augmentation des bourses en GRH et Comptabilité-Fiscalité — 17 novembre 2026](https://mfpte.gouv.ne/🇳🇪-mfpte-17-novembre-2026-augmentation-des-bourses-en-gestion-des-ressources-humaines-et-en-comptabilite-fiscalite-dans-les-etablissements-de-formation-professionnelle-de-nia/)
Publication initiale : [MFPTE — 158 places réparties dans 24 concours professionnels — 9 novembre 2026](https://mfpte.gouv.ne/🇳🇪-mfpte-09-novembre-2026-le-nombre-de-bourses-des-concours-professionnels-de-formation-passe-de-123-a-158-places-pour-lannee-academique-2026-2027/)

Le Ministère de la Fonction publique, du Travail et de l’Emploi a ouvert 24 concours professionnels pour l’octroi de bourses de formation aux niveaux moyen et supérieur, au titre de l’année 2026-2027. L’avis du 9 novembre annonce 158 places ; le rectificatif du 16 novembre porte le total à **218 places**, notamment grâce à des augmentations dans les filières Master II Gestion des ressources humaines (12 places), Master II Comptabilité-Fiscalité (38 places) et Licence Gestion des ressources humaines (10 places). Les 24 concours couvrent notamment les niveaux Master II, licence, BTS, BAC professionnel et BEP.

**Portée du demandeur :** fonctionnaires et agents contractuels de l’État nigérien, candidats individuellement au concours professionnel correspondant à leur corps et à leur catégorie. Les conditions portent notamment sur le corps, le diplôme, l’âge (49 ou 50 ans au plus selon le concours) et une ancienneté de trois ou quatre ans selon la filière.

La liste des candidats autorisés a été publiée le **22 décembre 2026**. Les épreuves initialement annoncées pour le 26 décembre ont été reportées au **9 janvier 2027**. Au relevé du 28 décembre, les candidatures sont donc closes et la sélection/les épreuves restent à venir. La date limite initiale de dépôt des candidatures n’étant pas précisée dans les publications consultées, elle reste nulle dans le corpus. Le nouvel état `application_closed_selection_pending` enregistre la date future de l’épreuve sans inventer d’échéance de dépôt.

### 9.2 Liberia — Government of Liberia Local Scholarship Program 2026-2027

Source officielle : [Ministry of Education — re-advertisement et prolongation 2026-2027](https://moe.gov.lr/careers_archive/2026-2027-local-scholarship-announcement-by-the-government-of-liberia/)

Le Ministry of Education a rouvert les candidatures pour le second semestre 2026-2027 après une première clôture le 7 octobre 2026. La nouvelle fenêtre courait du **10 au 30 novembre 2026**. Les candidats de six comtés — River Gee, Sinoe, Grand Kru, Grand Cape Mount, Rivercess et Lofa — étaient particulièrement encouragés à déposer. La sélection est au mérite ; la notice demande notamment une lettre personnelle, une lettre d’admission et le relevé de notes récent. Un GPA de 3,0 est indiqué comme seuil de maintien du financement. Les dossiers physiques étaient remis individuellement au County Education Officer du comté de résidence.

**Portée du demandeur :** étudiant ou nouveau candidat individuel libérien. **État temporel :** appel fermé au 28 décembre 2026.

### 9.3 Liberia — MOA-GVL Scholarship Program 2026-2027

Document officiel : [Ministry of Agriculture — MOA-GVL Scholarship Announcement](https://www.moa.gov.lr/sites/default/files/documents/MOA_GVL%20SCHOLARSHIP%20ANNOUNCEMENT.pdf)

Le Ministry of Agriculture et Golden Veroleum Liberia ont proposé des bourses aux citoyens libériens admis ou inscrits dans un établissement accrédité au Liberia, pour les domaines agriculture, agribusiness, économie agricole, sciences animales et végétales, foresterie, environnement et ingénierie agricole. Les critères comprennent mérite académique, besoin financier et engagement en faveur du secteur agricole. Le candidat déposait personnellement son dossier (admission, relevé de notes, deux recommandations, statement de 500 mots maximum, pièce d’identité et photos) auprès de la Division des ressources humaines du ministère ou par courriel.

L’échéance était le **30 juin 2026** ; le test était annoncé le 3 juillet, les entretiens le 15 juillet et la notification des boursiers le 20 juillet 2026. **État temporel :** appel historique fermé.

### 9.4 Liberia — University of Geneva MEIG 2027-2028

Source officielle : [Ministry of Education — 2027-2028 University of Geneva Scholarship Announcement](https://moe.gov.lr/careers_archive/2027-2028-university-of-geneva-scholarship-announcement/)

Le ministère libérien a publié le **3 novembre 2026** une invitation adressée aux professionnels libériens intéressés par le Master of Advanced Studies in European and International Governance (MEIG) de l’Université de Genève pour 2027-2028. Le ministère conseille de soumettre la demande de bourse en même temps que la demande d’admission au programme. La date limite affichée est le **15 novembre 2026**. La page ministérielle ne reproduit pas la totalité des critères de l’affiche MEIG ; le corpus n’invente donc pas de seuils académiques ou professionnels complémentaires.

**Portée du demandeur :** professionnel libérien candidat individuel. **État temporel :** appel historique fermé.

### 9.5 Liberia — annonce de 140 bourses nationales et programme STEP

Source officielle : [Ministry of Education — 140 Scholarships Announced — 2 décembre 2026](https://moe.gov.lr/140-scholarships-announced-as-ministry-of-education-launches-new-program-to-support-young-innovators/)

Le 2 décembre 2026, le Ministry of Education a annoncé **140 bourses locales** destinées à des étudiants remarquables des promotions 2025 et 2026. Le ministère indique que la Scholarship Division a reçu instruction d’accélérer la préparation des modalités. L’annonce ne publie cependant ni critères complets, ni portail, ni échéance, ni date d’ouverture des candidatures.

**Portée du demandeur :** élèves diplômés et étudiants individuels des promotions 2025 et 2026. **État temporel :** `programme_guidance_no_current_call`, et non appel ouvert. Aucune date limite n’est inventée.

### 9.6 Liberia — Gbowee Peace Foundation Africa Scholarship 2026

Portail de référencement officiel : [Liberia Youth Employability Zone — GPFA 2026 Scholarship](https://yez.liberiasp.gov.lr/?action=view&id=12&page=scholarships)

Le portail Youth Employability Zone référence une bourse de la Gbowee Peace Foundation Africa (GPFA), avec une date limite au **30 novembre 2026**. Le dispositif holistique comprend plusieurs groupes de candidats individuels : apprenants TVET locaux, diplômés du secondaire entrant dans le supérieur, et étudiants de premier cycle locaux ou internationaux. Les seuils publiés comprennent cinq passes WAEC/WASSCE avec mathématiques et anglais pour certains groupes, une moyenne de 85 % pour les nouveaux entrants dans le supérieur et un GPA minimal de 3,50/4,0 ou 4,375/5,0 pour les étudiants déjà inscrits. La demande se fait en ligne avec pièces académiques, lettres de recommandation et essais personnels.

**Portée du demandeur :** candidat individuel. Le fournisseur est la fondation GPFA ; ce programme ne doit pas être confondu avec les bourses du Gouvernement libérien. **État temporel :** appel historique fermé.

### 9.7 Sierra Leone — policy Grant-in-Aid du MTHE

Document officiel : [Ministry of Technical and Higher Education — Policy for the Award of Grant-in-Aid and Other Awards to Sierra Leoneans](https://www.mothe.gov.sl/wp-content/uploads/2026/09/Policy-for-the-Award-of-Grant-In-Aid-and-Other-Awards.pdf)

Le document ministériel décrit un programme de Grant-in-Aid destiné aux étudiants sierra-léonais en difficulté financière poursuivant des études techniques ou supérieures dans le pays. Il indique que les prix sont annoncés dans les médias, que les étudiants remplissent et transmettent eux-mêmes les formulaires en ligne, puis que les candidats présélectionnés passent un entretien. Les bourses internationales font l’objet d’une procédure de sélection et de nomination ministérielle, avec des critères incluant la résidence ordinaire en Sierra Leone et les limites d’âge du programme concerné.

**Portée du demandeur :** étudiant sierra-léonais individuel. Le PDF constitue une politique/procédure générale et non un appel 2026-2027 daté ; aucun calendrier courant n’y est affirmé. **État temporel :** `programme_guidance_no_current_call`.

### 9.8 Guinée — enrôlement biométrique et accès à la bourse d’entretien

Source officielle : [MESRS Guinée — Enrôlement biométrique 2026-2027, publié le 16 novembre 2026](https://mesrs.gov.gn/2026/11/16/)

Le MESRS a lancé les opérations d’enrôlement biométrique pour les nouveaux étudiants dans les zones universitaires de Kankan, Boké et du Grand Conakry, notamment Dubréka. Le ministère précise que cet enrôlement est une étape essentielle pour accéder à plusieurs services, dont la **bourse d’entretien**, la carte d’étudiant, le diplôme authentifié et l’assurance maladie. Les étudiants doivent se munir de leur carte ou badge, du diplôme du baccalauréat et des justificatifs d’état civil et de réussite.

**Portée du demandeur :** nouvel étudiant individuel qui se fait enrôler auprès de son institution. Le communiqué décrit une formalité d’accès aux services et non un appel autonome de bourse avec date limite. **État temporel :** `programme_guidance_no_current_call`.

### 9.9 Couverture et précautions temporelles

Huit nouvelles observations portent le corpus officiel de 31 à **39 enregistrements** : un concours nigérien en phase d’épreuves/selection, cinq notices ou annonces libériennes, une politique de Grant-in-Aid sierra-léonaise et une formalité guinéenne donnant accès à la bourse d’entretien. Les statuts distinguent les appels historiques clos, les procédures générales sans appel courant et le concours nigérien dont les candidatures sont closes alors que les épreuves sont reportées au 9 janvier 2027.

Le total des trois corpus est désormais **56 scénarios synthétiques + 3 observations Grants.gov + 39 observations officielles = 98 cas**. Ces données testent la portée apparente des demandeurs ; elles ne certifient pas l’éligibilité personnelle d’un utilisateur.

---

## 10. Liberia — University of Tsukuba PEPP 2027-2029

Source officielle : [Ministry of Education Liberia — 2027-2029 University of Tsukuba’s Scholarship](https://moe.gov.lr/careers_archive/2027-2029-university-of-tsukubss-scholarship/)

Le Ministry of Education a publié le **3 novembre 2026** une annonce invitant les professionnels libériens à candidater au Program in Economic and Public Policy (PEPP) de l’Université de Tsukuba, au Japon, pour la période **2027-2029**. Le programme est présenté à destination de professionnels souhaitant approfondir leurs compétences en économie, politiques publiques et développement. Le ministère encourage à envoyer la demande de bourse en parallèle de la demande d’admission au programme. L’échéance publiée est le **15 novembre 2026**.

**Portée du demandeur :** professionnel libérien candidat individuel. La page ministérielle ne reproduit pas l’affiche complète ni l’ensemble des critères ; le corpus n’invente donc pas de seuil académique, d’expérience minimale ou de condition linguistique. **État temporel :** appel historique fermé à la date d’observation.

---

### Mise à jour du total du corpus

Avec cette observation distincte de l’appel MEIG de l’Université de Genève, le corpus officiel compte **40 observations**. Les trois corpus totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 40 observations officielles = 99 cas**.

## 11. Gambie — bourses de la fonction publique et formation TVET du NYSS

### 11.1 Government Scholarship du Personnel Management Office — agents de la fonction publique

Source officielle : [Personnel Management Office — Scholarships](https://pmo.gov.gm/scholarships)
Formulaire officiel : [Gambia Government Scholarship Application Form (Form L1)](https://pmo.gov.gm/sites/default/files/2025-02/GOVERNMENT%20OF%20THE%20GAMBIA%20SCHOLARSHIP%20APPLICATION%20FORM%20F1%20_hrdd%20%281%29_0.pdf)

La page du Personnel Management Office met à disposition un formulaire de demande de bourse du Gouvernement gambien. Le formulaire est conçu pour les agents de l’État : il recueille l’identité et la nationalité du candidat, son ministère ou département, son poste, son numéro de paie, son grade, les dates de première nomination et de confirmation, ainsi que le nombre d’années restantes avant la retraite. Il collecte aussi le programme d’études, l’établissement, le pays, les frais et la durée de la formation. Le demandeur doit expliquer en 150 mots maximum la pertinence de la formation pour son emploi, signer la demande et joindre une recommandation du responsable hiérarchique, une lettre d’admission, une fiche de paie récente et le diplôme le plus élevé. En cas d’approbation, l’agent s’engage à signer un cautionnement avec le Gouvernement et à déposer un titre foncier selon les conditions de restitution indiquées dans le formulaire.

**Portée du demandeur :** agent de la fonction publique gambienne candidat individuel. Ce dispositif n’est pas une bourse générale ouverte à tous les étudiants. La page et le formulaire fournissent la procédure, mais ne publient pas de fenêtre d’appel ni de date limite courante ; l’observation est classée `programme_guidance_no_current_call`.

### 11.2 National Youth Service Scheme — bourses TVET et allocations mensuelles

Source officielle : [National Youth Service Scheme — Programs](https://nyss.gov.gm/programs/)
Résultat officiel du programme : [NYSS — 245 jeunes déployés en formation TVET et bénéficiant de bourses complètes](https://nyss.gov.gm/did-you-know/)

Le programme TVET du NYSS recrute des jeunes de **17 à 35 ans**, leur fait suivre une orientation de trois à six semaines, puis les place dans un établissement TVET pour une formation certifiante de deux ans. Les domaines publiés comprennent la mécanique automobile, la couture, la plomberie, l’horticulture, la production rizicole et la soudure. Une publication officielle du NYSS indique que **245 jeunes Gambiens** (140 femmes et 105 hommes) ont été déployés dans des établissements TVET et bénéficient de bourses complètes et d’allocations mensuelles, financées par le Gouvernement gambien via le ministère de la Jeunesse et des Sports.

**Portée du demandeur :** jeune Gambien individuel recruté et sélectionné par le NYSS. Le portail décrit le programme, le processus de recrutement et les cohortes déjà déployées, mais ne publie pas de fenêtre de recrutement courante ni de deadline ; l’observation est classée `programme_guidance_no_current_call`.

### 11.3 Source gambienne non classée faute de critères vérifiables

Le site du ministère gambien de l’Éducation présente un formulaire 2026 de la MRC-Holland Foundation : [MRC-Holland Scholarship Application Form 2026](https://mobse.gov.gm/wp-content/uploads/2026/04/MRC-Holland-Scholarship-Application-Form-2026.pdf). Le document PDF n’a pas pu être rendu visuellement par l’outil de consultation, et les informations accessibles ne permettent pas de vérifier de manière fiable les critères, le canal complet ni la période de dépôt 2026. Il n’est donc pas ajouté aux observations source-dérivées tant que le formulaire et les règles de l’édition 2026 ne peuvent pas être examinés correctement. Les conditions documentées pour une édition antérieure ne sont pas transposées automatiquement à 2026.

### 11.4 Bilan

Deux observations de guidance gambienne sont ajoutées : la bourse du PMO réservée aux agents publics et le programme TVET du NYSS (17–35 ans, bourse complète et allocation mensuelle). Aucune des deux n’est présentée comme un appel actuellement ouvert, faute de calendrier de dépôt publié. Le corpus officiel passe à **42 observations** et les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 42 observations officielles = 101 cas**.

---

## 12. Mali — bourses Maroc, Inde, Chine, Russie et dispositif national CENOU

### 12.1 Maroc — bourses gouvernementales 2026-2027

Source institutionnelle : [DGESRS Mali — Bourses d’études pour le Maroc 2026-2027](https://dg-enseignementsup.ml/bourses-detudes-pour-le-maroc-au-titre-de-lannee-universitaire-2026-2027/)
Communiqué officiel signé : [Communiqué N°2026-007 MESRS-SG Maroc](https://dg-enseignementsup.ml/wp-content/uploads/2026/07/Communique-N%C2%B02026-007MESRS-SG-Maroc_060022.pdf)

Le communiqué officiel signé et tamponné le **14 juillet 2026** détaille une répartition de **155 places en licence, 25 en master et 10 en doctorat**, soit **190 places** au total. Pour la licence, les candidats doivent être des bacheliers réguliers maliens de juin 2026, âgés de 23 ans au plus et titulaires d’une mention Bien au minimum. Pour le master, le candidat doit être titulaire d’une licence marocaine ou d’un diplôme équivalent reconnu dans la filière demandée, avec mention Bien. Pour le doctorat, il faut un master ou un diplôme supérieur équivalent obtenu au Maroc et donnant accès à la formation. Les filières et établissements demandés doivent être précisés pour les cycles master/doctorat.

Les candidats remplissent un formulaire en ligne puis déposent individuellement un dossier physique à la DGESRS. La liste des pièces comprend notamment demande manuscrite timbrée à 200 FCFA, actes de naissance, certificats de nationalité, casiers judiciaires, diplômes et relevés, photos, équivalences et lettre d’engagement à étudier au Maroc. Le communiqué prévoit également 5 000 FCFA de frais de traitement non remboursables. Le dépôt devait parvenir à la DGESRS au plus tard le **24 juillet 2026 à 17 h** ; des documents complémentaires étaient demandés aux présélectionnés pour le 21 août.

**Précaution de source :** le résumé HTML de la page DGESRS présente seulement « 155 bourses », tandis que le communiqué officiel signé ventile 155 places de licence, 25 de master et 10 de doctorat. Le corpus suit la ventilation explicite du communiqué scanné et conserve cette divergence dans l’annotation, au lieu de reproduire le total incomplet du résumé HTML.

**Portée du demandeur :** candidats maliens individuels, avec critères propres à chaque cycle. **État temporel :** appel historique fermé.

### 12.2 Inde — India-Africa Maitri Scholarship / ICCR 2026-2027

Document officiel : [Ambassade de l’Inde à Bamako — Press Release India-Africa Maitri Scholarship Scheme 2026-27](https://www.embassyofindiabamako.gov.in/content/1771870543Press%20Release%20Announcement%20of%20ICCR%20Scholarship%20AY%202026-27.pdf)

L’avis de l’Ambassade de l’Inde à Bamako, daté du **23 février 2026**, annonce **20 bourses** pour des ressortissants maliens en licence, master et doctorat dans des universités indiennes sélectionnées. Les candidats à la licence et au master doivent avoir entre 18 et 40 ans (18 ans au 1er juillet 2026) ; les candidats au doctorat ne doivent pas dépasser 50 ans. Un passeport valable pendant toute la formation est requis. Chaque candidat peut indiquer jusqu’à cinq universités/instituts par ordre de préférence. Les documents originaux dans une langue autre que l’anglais doivent être accompagnés de traductions anglaises. Les formations médicales et paramédicales, nursing, physiothérapie, anesthésie, mode, droit et certaines formations intégrées sont exclues.

Les candidatures individuelles étaient déposées via le portail A2A de l’ICCR. Le portail devait ouvrir le **27 février 2026** et fermer le **15 avril 2026**. Un certificat médical est demandé au stade de l’attribution définitive.

**Portée du demandeur :** ressortissant malien candidat individuel. **État temporel :** appel historique fermé.

### 12.3 Chine — 22 bourses de master et doctorat 2027-2028

Source institutionnelle : [DGESRS Mali — Bourses pour la Chine 2027-2028](https://dg-enseignementsup.ml/bourses-detudes-pour-la-chine-au-titre-de-lannee-universitaire-2027-2028/)
Communiqué officiel signé : [Communiqué MESRS-SG n°0000015](https://dg-enseignementsup.ml/wp-content/uploads/2026/11/Bourses-d_etudes-pour-la-Chine-au-titre-de-l_annee-universitaire-2026-2027.pdf)

Le communiqué scanné, signé et tamponné le **24 novembre 2026**, annonce **22 bourses** pour des études de master et de doctorat en Chine au titre de 2027-2028. La bourse couvre l’aller-retour aérien, les frais d’études, le logement universitaire, une allocation de vie quotidienne et une assurance médicale élémentaire. Les candidats master doivent être maliens, avoir une licence avec mention Assez Bien (13,50/20) au moins et être âgés de 35 ans au plus. Pour le doctorat, il faut un master avec au moins 13,50/20 et être âgé de 40 ans au plus. Dans les deux cas, HSK niveau 4 en chinois ou TOEFL en anglais est exigé.

Chaque candidat constitue et dépose individuellement son dossier à la DGESRS. Le dossier inclut demande manuscrite timbrée, justificatifs de nationalité et de casier judiciaire, acte de naissance, photos, diplômes/relevés traduits et certifiés, équivalences éventuelles, et **5 000 FCFA de frais de traitement non remboursables**. Le communiqué distingue explicitement les quotas : le Mali présélectionne les **30 meilleurs dossiers** par ordre de mérite et les propose à la partie chinoise ; la sélection définitive est opérée par les autorités chinoises parmi ces 30 candidats proposés. Ces 30 dossiers ne sont donc pas 30 bourses supplémentaires.

Date limite de dépôt à la DGESRS : **11 décembre 2026 à 16 h**.

**Portée du demandeur :** candidat malien individuel. **État temporel :** appel historique fermé à l’observation du 28 décembre 2026.

### 12.4 Chine — MOFCOM Scholarship-CSC 2026-2027

Source institutionnelle : [DGESRS Mali — MOFCOM Scholarship-CSC 2026-2027](https://dg-enseignementsup.ml/bourses-detudes-du-programme-mofcom-scholarchip-csc-au-titre-de-lannee-universitaire-2026-2027/)
Document officiel : [Communiqué N-2026-00000005 MESRS-SG](https://dg-enseignementsup.ml/wp-content/uploads/2026/04/Communique-N-2026-00000005-MESRS-SG_Bourses-chinoises-2026-2027-1.pdf)

Le communiqué signé le **27 avril 2026** concerne les programmes MOFCOM Scholarship-University et MOFCOM Scholarship-CSC pour les cycles master et doctorat. Les candidatures individuelles sont ouvertes aux détenteurs d’une licence, d’un master ou d’un DEA ayant une moyenne générale supérieure ou égale à **13,5/20**. Le guide d’inscription en chinois et en anglais est publié par China-AIBO. Chaque candidat constitue son dossier personnel, acquitte les **5 000 FCFA de frais de traitement non remboursables** et le dépose à la DGESRS.

**Attention au quota :** le communiqué indique que le Mali doit proposer **dix dossiers de candidats** à la partie chinoise. Il ne présente pas ces dix dossiers comme dix bourses garanties ou comme un quota final confirmé d’attributions. La date limite de dépôt à la DGESRS était le **8 mai 2026 à 17 h 30**.

**Portée du demandeur :** candidat individuel malien aux cycles master/doctorat. **État temporel :** appel historique fermé.

### 12.5 Russie — 300 bourses 2026-2027

Document officiel : [MESRS Mali — Communiqué N°2025-0000014 relatif aux 300 bourses russes 2026-2027](https://dg-enseignementsup.ml/wp-content/uploads/2025/12/Communique-Russie-2026-2027.pdf)

Le communiqué ministériel tamponné le **28 novembre 2025** annonce **300 bourses** de la Fédération de Russie pour la licence, le master et le doctorat 2026-2027. Les candidats doivent posséder le diplôme requis pour leur cycle, être en bonne santé et disposer d’un passeport valide. Pour la licence, les bacheliers maliens réguliers des sessions 2024 ou 2025 doivent avoir 23 ans au plus et une mention Assez Bien au minimum. Pour le master, les titulaires d’une licence ou maîtrise doivent avoir 12/20 au moins et ne pas dépasser 35 ans ; pour le doctorat, les titulaires d’un master doivent avoir 12/20 au moins et ne pas dépasser 40 ans.

Le candidat s’inscrit personnellement sur le portail `education-in-russia.com`, puis dépose le dossier physique à la DGESRS. Les professionnels (fonctionnaires et agents des collectivités) doivent ajouter une autorisation de leur employeur. Le communiqué précise une couverture des frais de formation, mais indique que le visa, le logement, les frais de légalisation et de traduction, la nourriture et l’assurance médicale sont à la charge des boursiers sélectionnés. La date limite était le **26 décembre 2025 à 17 h 30**.

**Portée du demandeur :** candidat malien individuel, selon le cycle. **État temporel :** appel historique fermé.

### 12.6 Bourse nationale malienne — procédure générale CENOU / MON CENOU

Sources officielles : [CENOU Mali](https://cenoumali.ml/), [Administration malienne — Bourse d’étude nationale, demande](https://demarchesadministratives.gouv.ml/bourse-detude-nationale-demande/), [Politique de confidentialité MON CENOU, mise à jour du 6 septembre 2026](https://cenoumali.ml/privacy/), [Guide CENOU](https://cenoumali.ml/guide/).

La bourse nationale est attribuée à certains étudiants maliens régulièrement inscrits dans l’enseignement supérieur, âgés de moins de **25 ans** et disposant d’un matricule national CENOU. Les candidatures libres au baccalauréat ne sont pas admissibles à la bourse nationale. Le portail CENOU décrit des critères reposant notamment sur la performance académique, le parcours scolaire, le genre, la situation sociale et certains bonus de filières scientifiques. Les aides comprennent bourse entière ou demi-bourse, trousseaux et allocations de vacances selon le statut et la progression académique.

Le demandeur adresse personnellement son dossier au CENOU. Pour les nouveaux bacheliers, le parcours numérique MON CENOU prévoit création de compte, contribution aux œuvres universitaires via SAMA Money, téléversement des pièces d’identité et académiques, validation du dossier, récépissé et correction éventuelle des pièces rejetées. L’administration malienne indique que la période annuelle est fixée par communiqué ministériel, généralement autour d’octobre, et que l’étudiant dispose d’un mois à compter de l’ouverture de son établissement pour déposer sa demande. Les pages générales consultées ne constituent pas un appel courant daté ; aucune deadline 2026-2027 n’est inventée ici.

**Portée du demandeur :** étudiant malien individuel. **État temporel :** guidance générale sans appel courant publié.

### 12.7 CENOU — campagne en ligne des bacheliers de juin 2026

Source officielle : [CENOU — Ouverture des comptes SAMA Money et dépôt des demandes de bourse en ligne des bacheliers de juin 2026, publié le 8 septembre 2026](https://cenoumali.ml/%F0%9D%90%8E%F0%9D%90%94%F0%9D%90%95%F0%9D%90%84%F0%9D%90%91%F0%9D%90%93%F0%9D%90%94%F0%9D%90%91%F0%9D%90%84-%F0%9D%90%83%F0%9D%90%84%F0%9D%90%92-%F0%9D%90%82%F0%9D%90%8E%F0%9D%90%8C%F0%9D%90%8F/)

L’avis CENOU du **8 septembre 2026** annonce l’ouverture des comptes SAMA Money et le dépôt des demandes de bourse en ligne pour les bacheliers maliens de la session de juin 2026. Le demandeur crée son compte MON CENOU, paie la contribution aux œuvres universitaires via SAMA Money et téléverse ses pièces d’identité et académiques. Le CENOU contrôle les documents ; si le dossier est rejeté, une notification permet au candidat de corriger les pièces. Un récépissé est émis lorsque les pièces sont validées. Les situations sociales documentées peuvent nécessiter un complément physique auprès du CENOU ou d’un CROU régional.

L’article d’ouverture ne publie pas de date de clôture explicite. Le corpus conserve donc `published_deadline_not_stated_on_article` et ne prétend ni que la campagne était encore ouverte au 28 décembre, ni qu’elle était déjà close à une date non publiée.

**Portée du demandeur :** nouveau bachelier malien individuel de juin 2026. **État temporel :** échéance non publiée dans l’avis observé.

### 12.8 Bilan de l’extension Mali

Sept observations sont ajoutées : bourses Maroc (190 places selon le communiqué signé), Inde/ICCR (20 places), Chine 2027-2028 (22 bourses), MOFCOM/CSC (10 dossiers proposés par le Mali, sans quota final d’attribution précisé), Russie (300 bourses), procédure nationale générale CENOU/MON CENOU, et campagne CENOU des bacheliers de juin 2026 sans date de clôture publiée. Les appels historiques, les dossiers nationaux transmis pour sélection, les procédures générales et une campagne à deadline non indiquée sont conservés dans des états distincts.

Le corpus officiel compte désormais **49 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 49 observations officielles = 108 cas**. Ces fiches documentent la portée apparente des demandeurs et les étapes de dépôt ; elles ne certifient pas l’éligibilité personnelle d’un utilisateur.

---


## 13. Extension Afrique de l’Est — Ouganda et Tanzanie — 28 décembre 2026

Cinq observations officielles supplémentaires couvrent trois parcours relayés par le Ministry of Education and Sports de l’Ouganda et deux appels publiés par le Ministry of Education, Science and Technology de Tanzanie. Elles visent des demandeurs individuels et leurs candidatures sont encore ouvertes à la date d’observation du 28 décembre 2026.

### 13.1 Ouganda — bourses du Gouvernement chinois 2027-2028

Sources : [Ministry of Education and Sports — Scholarships](https://www.education.go.ug/scholarships/) ; [Chinese Government Scholarships for 2027/2028 — guidelines](https://www.education.go.ug/wp-content/uploads/2026/12/China-online-application-guidelines.pdf).

L’avis relatif aux bourses chinoises prévoit **huit places** destinées à des candidats ougandais proposés par le Gouvernement de l’Ouganda. Le ministère doit transmettre huit candidats prioritaires (avec au plus un candidat de premier cycle) et cinq candidats de réserve de cycles supérieurs. Chaque candidat soumet parallèlement son propre dossier dans le système officiel chinois `campuschina.org` au plus tard le **29 janvier 2027**. La note de nomination gouvernementale est attendue par l’ambassade de Chine le **22 janvier 2027** : ce délai institutionnel précède et ne remplace pas la date limite du portail candidat. Les candidats de premier cycle de septembre 2027 doivent également passer le China Scholastic Competency Assessment (CSCA) selon le calendrier de l’avis.

Le document de l’ambassade porte un cachet de réception du Ministry of Foreign Affairs daté du 16 novembre 2026. Cette date de réception n’est pas présentée comme une date de publication de l’appel. L’annonce gouvernementale ne reproduit pas l’ensemble des critères académiques et d’âge ; aucune condition absente n’est extrapolée.

**Portée du demandeur :** candidat ougandais individuel, dans un parcours de nomination nationale. **État temporel :** appel ouvert ; date limite candidat : 29 janvier 2027.

### 13.2 Ouganda — Stipendium Hungaricum 2027-2028

Sources : [Ministry of Education and Sports — Scholarships](https://www.education.go.ug/scholarships/) ; [advertisement for Hungary Government Scholarship 2027-2028](https://www.education.go.ug/wp-content/uploads/2026/12/ADVERT-FOR-THE-HUNGARY-GOVERNMENT-SCHOLARSHIP-FOR-AY-2027-2028.pdf).

L’avis ougandais répertorie des places par cycle et domaine : agriculture au doctorat ; informatique, agriculture et génie électrique au master ; génie civil au premier cycle ; médecine, pharmacie et odontologie en programme intégré. Les critères publiés comprennent notamment, pour le premier cycle, au moins deux Principal passes de niveau C aux matières essentielles, une ancienneté maximale de deux ans pour les résultats A-level et un âge maximal de 25 ans. Pour le master, le candidat doit avoir un diplôme pertinent, un CGPA d’au moins 3,60 et deux années d’expérience professionnelle pertinente. Le doctorat exige un master pertinent et un CGPA d’au moins 3,60.

La procédure comporte deux démarches personnelles : candidature universitaire sur `apply.stipendiumhungaricum.hu`, puis dépôt d’un formulaire et des pièces au Ministry of Education and Sports en Ouganda, physiquement ou par courriel selon l’avis. Le dossier ministériel devait parvenir au plus tard le **15 janvier 2027** ; la liste restreinte était annoncée pour le 22 janvier. La date d’envoi au ministère constitue la deadline du cas observé, indépendamment de l’échéance générale de la plateforme.

**Portée du demandeur :** candidat ougandais individuel, avec candidature universitaire et dossier national distincts. **État temporel :** appel ouvert au 28 décembre 2026.

### 13.3 Ouganda — Mauritius–Africa Scholarship Scheme 2027

Sources : [Ministry of Education and Sports — Scholarships](https://www.education.go.ug/scholarships/) ; [Mauritius–Africa Scholarship Scheme 2027 — advertisement](https://www.education.go.ug/wp-content/uploads/2026/10/ADVERT-FOR-MAURITIUS-2027-.pdf).

L’avis relayé par le ministère ougandais décrit des candidatures individuelles aux études de licence, master et doctorat dans une université publique mauricienne. Pour la licence, il demande au moins deux Principal passes de niveau C aux matières essentielles UACE et un âge supérieur à 18 ans mais inférieur à 26 ans au 1er janvier 2028. Les candidats au master doivent avoir un bachelor au moins équivalent à Second Class Honours Upper Division ; les candidats au doctorat doivent posséder un master. Pour les cycles master/doctorat, l’âge doit être inférieur à 40 ans au 1er janvier 2028. Les cycles concernés requièrent également une admission universitaire ou une preuve de paiement des frais de candidature à l’université.

Le candidat remplit individuellement le formulaire en ligne de l’autorité mauricienne, l’imprime et transmet son dossier au Consulat de la République de Maurice à Kampala avant le **28 février 2027**. L’avis examiné ne détaille pas la couverture financière de la bourse ; aucune prise en charge particulière n’est donc ajoutée à la fiche. Aucune restriction de nationalité non explicitement indiquée dans cet avis n’est inférée.

**Portée du demandeur :** candidat individuel au parcours relayé en Ouganda. **État temporel :** appel ouvert au 28 décembre 2026.

### 13.4 Tanzanie — Stipendium Hungaricum 2027-2028

Sources : [Ministry of Education, Science and Technology — Scholarships](https://www.moe.go.tz/sw/scholarships) ; [Ministry announcement register](https://www.moe.go.tz/sw/matangazo) ; [official Stipendium Hungaricum notice 2027-2028](https://www.moe.go.tz/cms-media?download=1&filename=the-stipendium-hungaricum-scholarship-available-for-the-academic-year-2027-2028.pdf&url=https%3A%2F%2Fcms.moe.go.tz%2Fmedia-assets%2F01MA49G2B3ST7QGBKVWMTMDKJR%2Fpreview).

L’avis ministériel daté du **18 décembre 2026** ouvre les candidatures aux ressortissants tanzaniens pour la licence, les programmes intégrés, le master et le doctorat en Hongrie. Les conditions académiques publiées distinguent les cycles : ACSEE Division I ou diplôme pertinent Upper Second pour les études de premier cycle/intégrées ; bachelor pertinent Upper Second pour le master ; master pertinent Upper Second pour le doctorat. Le dossier inclut notamment diplômes et relevés certifiés, lettre de motivation, preuve de compétence en anglais (IELTS/TOEFL), passeport ou pièce nationale et recommandation pour le doctorat.

La candidature est individuelle et exclusivement en ligne sur le portail Stipendium Hungaricum ; le ministère refuse les dépôts par courriel et sur papier. L’échéance indiquée est le **15 janvier 2027 à 14 h CET**, conservée avec son fuseau (`2027-01-15T14:00:00+01:00`). La bourse contribue aux frais de scolarité, au logement, à l’assurance médicale et aux dépenses courantes par une allocation ; l’avis précise que ces montants peuvent ne pas couvrir tous les coûts de la vie.

**Portée du demandeur :** candidat tanzanien individuel. **État temporel :** appel ouvert au 28 décembre 2026.

### 13.5 Tanzanie — Nagoya University Global 30, admission et bourse 2027

Sources : [Ministry of Education, Science and Technology — announcements](https://www.moe.go.tz/sw/matangazo) ; [official Nagoya University G30 notice relayed by the Ministry](https://www.moe.go.tz/cms-media?url=https%3A%2F%2Fcms.moe.go.tz%2Fstorage%2Fposts%2Fattachments%2FVjz8NmbcDbjHSHiVhkWBvii7UDOC5rwswfo2Iv49.pdf).

L’avis ministériel du **12 novembre 2026** s’adresse aux citoyens tanzaniens sollicitant une admission de premier cycle à Nagoya University. Il requiert la satisfaction des critères d’admission de l’université et l’achèvement (ou l’achèvement attendu) de douze années de scolarité au 30 septembre 2027. Des programmes sont mentionnés en ingénierie automobile, physique, chimie, sciences biologiques, sciences sociales et études Japon-Asie. Une preuve d’anglais est requise, sous réserve des cas d’exemption soumis à l’approbation de l’université.

Le candidat dépose personnellement sa candidature sur le portail Global 30 de Nagoya. Le second tour se clôture le **21 janvier 2027 à 6 h, heure de Tanzanie** (`2027-01-21T06:00:00+03:00`) et n’est disponible que pour certains programmes ; le candidat doit vérifier que le cursus choisi participe effectivement à ce tour. La bourse G30 est compétitive et distincte de l’admission : elle prévoit quatre années de frais de scolarité et une allocation annuelle de **500 000 JPY**, avec remboursement des frais d’inscription après l’inscription à l’université. L’étudiant doit avancer ces frais et une admission ne garantit pas l’attribution de la bourse.

**Portée du demandeur :** candidat tanzanien individuel. **État temporel :** second tour ouvert pour les seuls programmes concernés.

### 13.6 Cas non retenu — University of Dar es Salaam / MEIG

L’avis tanzanien sur le Master of Advanced Studies in European and International Governance (MEIG) de l’Université de Genève a été examiné mais n’est pas ajouté aux observations ouvertes de ce lot. La date limite de demande de soutien de bourse était le **20 décembre 2026**, antérieure à l’observation du 28 décembre, tandis que la date de candidature académique demeurait le **15 février 2027**. Le modèle du corpus utilise un seul champ `application_deadline` et ne peut pas représenter ces deux échéances distinctes sans les confondre. Le cas est donc exclu de cette extension plutôt que d’être faussement déclaré ouvert.

### 13.7 Bilan de l’extension

Les cinq observations ajoutées couvrent trois chemins en Ouganda (Chine, Hongrie/Stipendium Hungaricum et Mauritius–Africa Scholarship Scheme) et deux en Tanzanie (Stipendium Hungaricum et Nagoya G30). Les deadlines des candidats restent séparées des dates de nomination des gouvernements, des dates des shortlists et des décisions d’admission. Les dates avec fuseau sont conservées explicitement ; la sélection de bourse G30 reste distincte de l’admission universitaire.

Le corpus officiel compte désormais **54 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 54 observations officielles = 113 cas**. Le module `test_source_item_validation_policy.py` compte **150 tests** et le module d’audit autonome **19 tests**, soit **169 tests ciblés** passants ensemble. Aucune version de politique métier n’est changée par cette extension.


## 14. Extension Kenya et Zambie — 28 décembre 2026

Huit observations officielles supplémentaires portent sur des parcours de candidature individuels au Kenya et en Zambie : quatre appels encore ouverts à la date d'observation (Stipendium Hungaricum, Youth of Excellence Scheme of China, bourses médicales cubaines et Mauritius–Africa Scholarship Scheme au Kenya), trois appels historiques fermés (bourses gouvernementales chinoises du Kenya et les deux voies Elimu 2027), ainsi que les bourses TEVET 2027 de Zambie, fermées le 25 décembre. Les deux parcours Elimu sont gardés séparément : la voie générale couvre les élèves vulnérables à l'échelle nationale, tandis que le formulaire distinct pour réfugiés et communautés d'accueil vise Kakuma, Kalobeyei et Dadaab et prévoit des seuils KJSEA différenciés selon le sexe.

### 14.1 Kenya — Stipendium Hungaricum 2027-2028

Source officielle : [Ministry of Education, Kenya — Stipendium Hungaricum Scholarship for Academic Year 2027/2028](https://www.education.go.ke/index.php/scholarships) ; [notice ministérielle PDF](https://www.education.go.ke/sites/default/files/2026-12/document%28143%29_0.pdf).

L'avis du ministère kenyan annonce les bourses Stipendium Hungaricum pour les étudiants kényans en licence, programmes intégrés, master et doctorat. Les critères comprennent un KCSE moyen B (plain) au minimum pour le premier cycle, un âge maximal de 25 ans et une scolarité secondaire achevée au cours des trois années précédentes ; pour le master, un bachelor pertinent avec Second Class Upper Division et moins de 38 ans ; pour le doctorat, un master pertinent et moins de 45 ans. Les programmes intégrés incluent médecine générale, odontologie, pharmacie, architecture et médecine vétérinaire. La prise en charge inclut frais de scolarité, logement en résidence lorsque disponible ou contribution mensuelle de 40 000 HUF, assurance médicale et allocation. Le ministère avertit explicitement que ces prestations ne couvrent pas l'ensemble des coûts de vie.

Le parcours comporte deux dépôts personnels distincts : candidature en ligne auprès de Tempus Public Foundation sur `apply.stipendiumhungaricum.hu` avant le **1er février 2027 à 14 h CET** (`2027-02-01T14:00:00+01:00`), puis remise de deux copies du dossier au ministère kenyan avant **17 h heure du Kenya** le même jour. L'échéance enregistrée dans le champ unique `application_deadline` est celle du portail en ligne, la plus précoce ; l'échéance papier locale demeure explicitement documentée dans le canal.

**Portée :** candidat kényan individuel, avec présélection nationale obligatoire. **État temporel :** appel ouvert au 28 décembre 2026.

### 14.2 Kenya et monde — Youth of Excellence Scheme of China 2027-2028

Sources : [Ministry of Education, Kenya — Scholarships](https://www.education.go.ke/index.php/scholarships) ; [notice kenyane PDF](https://www.education.go.ke/sites/default/files/2026-12/Youth%20of%20excellence%20scheme%20China%202027%20%281%29.pdf) ; [China Scholarship Council — programme](https://www.campuschina.org/content/details3_790440.html) ; [Embassy of China — guidance for the scheme](https://ss.china-embassy.gov.cn/eng/zytx/202611/t20261103_12052603.htm).

Le programme 2027-2028 annonce **200 bourses complètes de master** destinées à des ressortissants non chinois, dans le cadre d'une sélection internationale relayée par le ministère kényan. Les candidats doivent être âgés de moins de 45 ans, posséder au moins un bachelor, justifier d'au moins trois années d'expérience professionnelle et relever d'un des groupes visés : cadres gouvernementaux de niveau division-chief ou supérieur, dirigeants d'institutions/entreprises, administrateurs d'universités ou d'instituts de recherche, ou personnes ayant une expérience pertinente auprès d'organisations internationales. Un pré-accord d'admission délivré par l'un des **92 sous-programmes** participants est requis. Les parcours durent généralement douze mois ; certains programmes 1+1 exigent une deuxième année dans le pays d'origine.

La personne candidate sollicite elle-même un pré-accord auprès du sous-programme, puis dépose son dossier au Chinese Government Scholarship System, Type A, agence **1563**, avant le **29 mars 2027 à 23 h 59 heure de Pékin** (`2027-03-29T23:59:00+08:00`). Le ministère kényan relaie la notice, mais ne soumet pas les candidatures à la place des candidats. Le programme est mondial : les 200 bourses ne sont pas un quota kényan.

**Portée :** candidat individuel non chinois répondant aux critères professionnels et académiques, appel mondial relayé par le Kenya. **État temporel :** appel ouvert.

### 14.3 Kenya — bourses du Gouvernement chinois 2027-2028 (cas historique)

Sources : [Ministry of Education, Kenya — scholarship register](https://www.education.go.ke/index.php/scholarships?page=1) ; [Chinese Government Scholarships for Academic Year 2027/2028 — PDF](https://www.education.go.ke/sites/default/files/2026-11/Chinese%20Sholarship_0.pdf).

L'avis du ministère annonce **15 bourses** du Gouvernement chinois pour des étudiants kényans en licence, master et doctorat. Les candidats au premier cycle doivent avoir un KCSE moyen B (plain) au minimum, avoir 25 ans au plus et avoir achevé leur scolarité secondaire dans les trois années précédentes ; un score CSCA est requis pour la licence. Le master exige un bachelor Second Class Upper Division et un âge inférieur à 35 ans ; le doctorat, un master pertinent et moins de 40 ans. Les candidats sollicitent individuellement l'admission universitaire, puis postulent au système CSC, Type A, agence **4041**, tout en déposant les pièces supplémentaires au ministère kényan, qui assure la présélection et la transmission des dossiers à la partie chinoise.

La date limite du dossier ministériel était le **18 novembre 2026 à 17 h heure du Kenya** (`2026-11-18T17:00:00+03:00`). L'évaluation CSCA programmée le 19 décembre est un événement postérieur de sélection, non une nouvelle date de dépôt. L'appel est donc conservé comme historique fermé au 28 décembre 2026.

**Portée :** candidat kényan individuel soumis à une présélection gouvernementale. **État temporel :** fermé.

### 14.4 Kenya — Elimu Scholarship Programme 2027, voie générale (cas historique)

Sources : [Ministry of Education, Kenya — Scholarships](https://www.education.go.ke/index.php/scholarships) ; [advertisement for Elimu Scholarship Programme 2027](https://www.education.go.ke/sites/default/files/2026-12/Advertisement%20for%20ESP%202026-%202027_5.pdf).

La Fondation Jomo Kenyatta, en collaboration avec le ministère de l'Éducation, a annoncé le programme Elimu 2027 pour des élèves vulnérables dans les **47 comtés**. Les candidats doivent avoir passé la KJSEA 2026 et rejoindre le secondaire supérieur en 2027. Le seuil général est d'au moins **45 points KJSEA** (niveaux 5 à 8) ; les élèves ayant des besoins spécifiques ou un handicap peuvent être considérés indépendamment du niveau de réussite. Les catégories sociales indiquées comprennent notamment l'orphelinat, les quartiers informels, la maladie/handicap grave dans la famille, la pauvreté, la négligence et les abus. Le soutien de trois ans couvre les frais scolaires, le transport, le kit scolaire, l'argent de poche, le mentorat et l'accompagnement psychosocial.

Le dossier individuel était déposé sur `scholarship.jkf.co.ke` ou en version papier auprès du bureau éducatif du sous-comté. Le formulaire était gratuit ; les candidats présélectionnés étaient convoqués à un entretien avec un parent ou tuteur. La clôture était fixée au **24 décembre 2026 à 17 h heure de l'Afrique de l'Est** (`2026-12-24T17:00:00+03:00`).

**Portée :** élève kényan individuel de la KJSEA 2026, sous critères de vulnérabilité. **État temporel :** fermé à l'observation.

### 14.5 Kenya — Elimu Scholarship Programme 2027, voie réfugiés et communautés d'accueil (cas historique)

Sources : [Ministry of Education, Kenya — Scholarships](https://www.education.go.ke/index.php/scholarships) ; [refugee-specific Elimu 2027 application form](https://www.education.go.ke/sites/default/files/2026-12/FINAL%20REFUGEES%20JKF%20ELIMU%20Application%20Form%202027.pdf) ; [national Elimu 2027 advertisement](https://www.education.go.ke/sites/default/files/2026-12/Advertisement%20for%20ESP%202026-%202027_5.pdf).

Cette voie distincte vise les élèves réfugiés des camps de **Kakuma, Kalobeyei et Dadaab**, ainsi que certains élèves des communautés d'accueil des écoles soutenues par l'UNHCR ou des établissements publics voisins. Seuls les candidats ayant passé la KJSEA 2026 sont concernés. Le seuil usuel pour les garçons réfugiés est de **45 points** ; les filles réfugiées peuvent être considérées dès **36 points** dans le cadre de la mesure affirmative prévue. Les critères généraux de vulnérabilité s'appliquent également. La bourse de trois ans couvre frais scolaires, transport, kit, argent de poche, mentorat et accompagnement psychosocial.

Le formulaire est nominatif et rempli par l'élève avec son parent ou tuteur. Il peut être transmis en ligne sur `scholarship.jkf.co.ke`, au directeur de l'éducation du sous-comté ou au Camp Manager à Kakuma ou Dadaab ; les formulaires sont également disponibles auprès des services éducatifs, gestionnaires de camp et bureaux UNHCR. L'avis national fixe la même clôture au **24 décembre 2026 à 17 h heure de l'Afrique de l'Est**. Le formulaire spécifique ne publie pas une seconde date distincte.

**Portée :** élève réfugié individuel ou élève admissible d'une communauté d'accueil dans les lieux précisés. **État temporel :** fermé.

### 14.6 Kenya — quatre bourses gouvernementales de médecine à Cuba 2027-2028

Source : [Ministry of Education, Kenya — Scholarships](https://www.education.go.ke/index.php/scholarships?page=1) ; [Cuba medical scholarships 2027 — PDF](https://www.education.go.ke/sites/default/files/2026-11/CUBA%20SCHOLARSHIP%20ADVERT%202027_0.pdf).

Le ministère indique une allocation de **quatre bourses** pour des études de médecine à Cuba pendant l'année universitaire 2027-2028. Le candidat doit présenter au minimum un KCSE B (plain), avoir 25 ans au plus, être issu d'une famille à faibles revenus (en particulier rurale) et posséder un passeport valide pour au moins six années. L'avis ne détaille pas la valeur totale ni l'ensemble des frais couverts : le candidat doit notamment s'engager à financer son billet d'avion aller-retour.

Chaque candidat constitue son propre dossier et le transmet au Directeur de l'enseignement supérieur au ministère de l'Éducation à Nairobi, par courrier ou dépôt à Telposta Towers, au plus tard le **26 février 2027 à 17 h heure du Kenya** (`2027-02-26T17:00:00+03:00`). Les pièces comprennent formulaire ministériel, certificat scolaire, examens médicaux originaux, certificat de bonne conduite, photographies, lettre personnelle, code d'éthique, passeport, acte de naissance et attestation de bourse cubaine. Les documents doivent être certifiés par les autorités émettrices, authentifiés par le ministère chargé des affaires étrangères et traduits en espagnol.

**Portée :** candidat kényan individuel en études médicales. **État temporel :** appel ouvert.

### 14.7 Kenya — Mauritius–Africa Scholarship Scheme 2027

Sources : [Ministry of Education, Kenya — Scholarships](https://www.education.go.ke/index.php/scholarships?page=1) ; [Mauritius–Africa Scholarship Scheme 2027 — Kenya notice](https://www.education.go.ke/sites/default/files/2026-11/MAURITIUS%20AFRICA%20SCHOLARSHIP%20ADVERT%202027%20FINAL.pdf) ; [Mauritius Higher Education Commission — guidelines for applicants](https://hec.mu/pdf_downloads/callforapplicationmass/2027/GuidelinesforApplicants.pdf) ; [application forms 2027](https://hec.mu/pdf_downloads/callforapplicationmass/2027/Applicationforms2027.pdf).

L'avis kényan annonce **15 bourses** pour les étudiants kényans en licence, MPhil, MPhil/PhD et doctorat dans les établissements publics d'enseignement supérieur de Maurice. Les candidats au premier cycle doivent avoir un KCSE moyen B (plain), avoir plus de 18 ans et ne pas avoir atteint 26 ans au 1er janvier 2028. Les candidats postgraduate doivent avoir accompli deux années continues de service public ou privé depuis leur dernier diplôme ; les masters exigent un bachelor Upper Second Class et le doctorat un master. La limite d'âge est de 40 ans au 1er janvier 2028. Le soutien couvre les frais de scolarité, contribue aux frais de vie et prend en charge un billet aller-retour économique.

Le parcours est à deux étapes : le candidat demande d'abord une place dans une université publique mauricienne avant la fin janvier 2027, puis remet **deux exemplaires** des formulaires et pièces au Ministry of Education du Kenya, à Nairobi. La date de clôture du dossier national est le **23 février 2027 à 17 h heure du Kenya** (`2027-02-23T17:00:00+03:00`). La candidature passe par l'agence nationale de nomination ; elle ne doit pas être envoyée directement par le candidat au ministère mauricien. Une place universitaire confirmée est nécessaire pour la sélection finale.

**Portée :** candidat kényan individuel, avec endossement national. **État temporel :** appel ouvert.

### 14.8 Zambie — bourses TEVET du Ministry of Skills and Higher Education 2027 (cas historique)

Sources : [TEVETA Zambia — notice de bourses](https://www.teveta.org.zm/new/system/) ; [Application for 2027 Academic Year TEVET Bursary Awards — notice PDF](https://www.teveta.org.zm/new/system/assets/docs/mshe-tevet-bursary-2027-notice.pdf).

Le comité TEVET a invité des sortants d'école zambiens ayant besoin d'un soutien pour suivre une formation dans les établissements du Ministry of Skills and Higher Education enregistrés auprès de TEVETA, des Skills Awards aux diplômes de technologue. Le candidat doit être citoyen zambien et posséder une Green National Registration Card, une lettre d'admission, ne pas bénéficier d'une autre bourse, avoir 35 ans au plus et justifier sa vulnérabilité auprès du département des services sociaux avec un rapport de district. Les qualifications scolaires varient selon la formation : grade 12 pour plusieurs certificats et diplômes ; grade 9 ou grade 7 pour certains Trade Tests. La bourse prend en charge **100 % des frais de scolarité et d'examen**, avec soutien d'hébergement pour les candidats admissibles, versé directement au prestataire de formation.

Chaque candidat dépose individuellement sa demande en ligne sur `tevetbursary.mots.gov.zm` et joint sa carte d'identité nationale, ses certificats scolaires, la lettre d'admission et une recommandation. La date limite était le **25 décembre 2026** ; l'appel est historique au 28 décembre.

**Portée :** candidat zambien individuel sortant d'école et répondant aux critères de vulnérabilité. **État temporel :** fermé.

### 14.9 Bilan Kenya / Zambie

Les huit ajouts couvrent des voies nationales et internationales en gardant distincts les programmes encore ouverts, les appels historiques, les dépôts nationaux et les candidatures aux portails universitaires. Les deux parcours Elimu ne sont pas fusionnés ; les seuils propres aux filles réfugiées ne sont pas généralisés à la voie Elimu générale. Les 200 bourses Youth of Excellence sont décrites comme une offre mondiale et non comme un quota kényan. Les soutiens financiers ne sont pas présentés comme une couverture intégrale des coûts lorsqu'une annonce contient une réserve explicite.

Le corpus officiel compte désormais **62 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 62 observations officielles = 121 cas**. Le module `test_source_item_validation_policy.py` compte **166 tests** et le module d'audit hors ligne **19 tests**, soit **185 tests ciblés** réunis. Les versions métier restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`.


## 15. Extension Rwanda et Afrique du Sud — 28 décembre 2026

Six observations officielles supplémentaires sont intégrées au corpus : trois bourses bilatérales du Higher Education Council (HEC) du Rwanda (Chine, Hongrie et Maurice), la bourse panafricaine E-JUST TICAD9 relayée par le HEC, le dispositif sud-africain Funza Lushaka 2027 pour la formation initiale des enseignants et les bursaries DSAC 2027 pour les études liées au patrimoine. Toutes les fenêtres sont encore ouvertes à la date d'observation du 28 décembre 2026.

### 15.1 Rwanda — bourses du Gouvernement chinois 2027-2028

Sources officielles : [HEC Rwanda — avis de bourses](https://www.hec.gov.rw/updates/scholarships) ; [People's Republic of China — Government of Rwanda Scholarships](https://www.hec.gov.rw/fileadmin/user_upload/HEC/Scholarships/China__Scholarship_2027__2028.pdf) ; [HEC MIS](https://hecmis.hec.gov.rw/) ; [China Scholarship Council](https://www.campuschina.org/).

L'avis du **1er décembre 2026** ouvre les bourses bilatérales Rwanda–Chine pour la rentrée de septembre 2027 en licence, master et doctorat. Les candidats doivent provenir d'un domaine scientifique. Les conditions nationales annoncées sont : **80 %** au Senior Six 2025 (ou équivalent) pour le premier cycle ; **Second Class Upper Division** pour le master ; bonne mention au niveau master pour le doctorat. Les documents incluent lettre au Directeur général du HEC, pièce d'identité ou passeport, CV, relevés/diplômes certifiés et formulaire chinois de bourse et d'examen médical. Le HEC ne précise pas le nombre de places attribuées au Rwanda.

Le candidat dépose personnellement sa demande sur HECMIS au plus tard le **8 janvier 2027**. Les instructions jointes du China Scholarship Council précisent également le portail CampusChina, la catégorie Type A et le code d'agence du Rwanda **6461**, l'obtention d'un document de pré-admission universitaire et les exigences générales CSC (notamment les seuils d'âge par cycle et le CSCA pour la licence). La date du 8 janvier est celle du dépôt national HECMIS ; aucune échéance CSC distincte n'est inventée.

**Portée :** candidat rwandais individuel avec formation scientifique. **État temporel :** appel ouvert au 28 décembre.

### 15.2 Rwanda — Stipendium Hungaricum 2027-2028

Sources officielles : [HEC Rwanda — avis de bourses](https://www.hec.gov.rw/updates/scholarships) ; [Republic of Hungary — Government of Rwanda Scholarships](https://www.hec.gov.rw/fileadmin/user_upload/HEC/Scholarships/REPUBLIC_OF_HUNGARY_-_GOVERNMENT_OF_RWANDA_SCHOLARSHIPS.pdf) ; [HEC MIS](https://hecmis.hec.gov.rw/) ; [Stipendium Hungaricum](https://apply.stipendiumhungaricum.hu/).

L'avis du **23 décembre 2026** invite les Rwandais à candidater aux études de licence, master et doctorat en Hongrie dans le cadre de Stipendium Hungaricum 2027-2028. Les pièces requises sont une lettre au Directeur général du HEC, une carte nationale d'identité, une photo et les qualifications académiques certifiées correspondant au cycle visé. Un IELTS d'au moins **6,5** est un avantage, tout comme une recommandation de l'employeur pour les candidats master et doctorat ; les candidats doctoraux doivent joindre un plan d'étude ou de recherche.

Le dépôt comporte deux étapes personnelles obligatoires : chargement des documents sur HEC MIS puis demande sur le portail Stipendium Hungaricum. Le HEC précise que les deux portails doivent être utilisés pour que la candidature soit considérée comme admissible. L'échéance commune est le **15 janvier 2027**. Les candidats admis dans des filières prioritaires nationales peuvent être considérés pour un soutien financier additionnel du Gouvernement rwandais ; ce soutien est conditionnel et non garanti.

**Portée :** candidat rwandais individuel en licence, master ou doctorat. **État temporel :** appel ouvert.

### 15.3 Rwanda — Mauritius–Africa Scholarship Scheme 2027

Sources officielles : [HEC Rwanda — avis de bourses](https://www.hec.gov.rw/updates/scholarships) ; [2027 Edition of the Mauritius–Africa Scholarship Scheme](https://www.hec.gov.rw/fileadmin/user_upload/HEC/Scholarships/2027_EDITION_OF_THE_MAURITIUS-AFRICA_SCHOLARSHIP_SCHEME__MASS_.pdf) ; [HEC MIS](https://hecmis.hec.gov.rw/studentPortal) ; [Higher Education Commission Mauritius](https://tertiaryeducation.govmu.org/te/index.php/mass/).

L'avis du **1er décembre 2026** annonce des bourses pour les étudiants rwandais en diplôme ou licence, MPhil, MPhil/PhD et PhD dans le cadre de l'édition 2027. Les candidats au premier cycle doivent avoir **plus de 18 ans et moins de 26 ans au 1er janvier 2028**. Les candidats MPhil, MPhil/PhD et PhD doivent avoir moins de 40 ans à cette même date. Tous doivent avoir demandé une place à temps plein et en présentiel dans un établissement public d'enseignement supérieur mauricien pour l'année 2027. Le dossier comprend notamment pièce d'identité, CV, diplômes/relevés certifiés, formulaire MASS, certificat médical et, pour les doctorants, un appui d'un superviseur mauricien.

Le candidat transmet sa demande personnelle par HEC MIS au plus tard le **22 février 2027**. Une offre conditionnelle ou la preuve que la demande d'admission et le paiement des frais universitaires ont été effectués peut être jointe. La bourse couvre les frais de scolarité, contribue aux dépenses de vie et fournit un billet d'avion aller-retour par l'itinéraire le plus économique ; elle n'est pas décrite comme couvrant nécessairement tous les frais de vie.

**Portée :** candidat rwandais individuel. **État temporel :** appel ouvert.

### 15.4 Afrique — E-JUST TICAD9 African Scholarships for STI, Fall 2027

Sources officielles : [HEC Rwanda — appel TICAD9](https://www.hec.gov.rw/updates/scholarships) ; [E-JUST TICAD9 — flyer officiel](https://www.ejust.edu.eg/assets/img/TICAD9-01.pdf) ; [session d'information E-JUST/JICA](https://webinar.ejust.edu.eg/international-admission-webinar) ; [E-JUST International Postgraduate Admission](https://www.ejust.edu.eg/international-pg).

L'appel E-JUST/JICA est ouvert aux candidats des pays africains pour des études postgraduate et des fellowships de recherche à l'automne 2027. Il distingue **20 places MSc**, **22 places PhD** et **10 fellowships postdoctoraux** (52 places au total, dont les 10 fellowships ne sont pas des diplômes). Les publics visés sont les chercheurs, enseignants ou personnes susceptibles d'exercer ces fonctions, dans les sciences, l'ingénierie, l'informatique et les technologies de l'information, les affaires internationales, les humanités et le patrimoine culturel. La prise en charge annoncée inclut scolarité, billet d'avion, logement, assurance médicale et allocation mensuelle ; les doctorants admissibles peuvent effectuer un séjour de recherche au Japon pouvant aller jusqu'à six mois.

Les candidatures sont individuelles sur le système en ligne E-JUST, avec proposition de recherche et pièces requises. La fenêtre est ouverte du 8 novembre 2026 au **10 janvier 2027**. L'avis HEC consulté relaie l'appel panafricain ; les conditions d'admission propres à chaque programme restent à vérifier dans le guide international d'E-JUST.

**Portée :** chercheur, enseignant ou futur chercheur/enseignant africain individuel. **État temporel :** appel ouvert.

### 15.5 Afrique du Sud — Funza Lushaka Teacher Education Bursary 2027, nouveaux candidats

Sources officielles : [Department of Basic Education — Funza Lushaka](https://www.education.gov.za/Programmes/FunzaLushaka.aspx) ; [notice d'ouverture du cycle 2027](https://www.education.gov.za/ArchivedDocuments/ArchivedArticles/2027FunzaLushakaBursaryProgramme.aspx) ; [guide de candidature](https://www.education.gov.za/Portals/0/Documents/Publications/Funza%20Lushaka/Funza%20Lushaka%20Bursary%20-%20How%20to%20apply%20info.pdf?ver=2026-10-06-115717-057) ; [FAQ officielle](https://www.funzalushaka.doe.gov.za/Home/FAQ) ; [priorités nationales 2027](https://www.education.gov.za/Portals/0/Documents/Publications/Funza%20Lushaka/2027%20National%20FLBP%20Priority%20Areas.pdf?ver=2026-10-06-091300-887).

Le programme finance la formation initiale d'enseignants sud-africains dans les spécialités prioritaires. Les candidats doivent être citoyens sud-africains de moins de **30 ans**, avoir un diplôme de fin d'études secondaires avec admission en licence ou satisfaire les conditions d'entrée à l'université, et être admis dans une qualification BEd ou PGCE admissible d'une université publique. Les candidatures doivent porter sur au moins deux matières prioritaires. Pour 2027, la priorité de phase concerne la Foundation Phase ; les domaines prioritaires comprennent langues autochtones, éducation inclusive, langue des signes, braille, coding/robotics, mathématiques, sciences et technologie selon la phase. Les bénéficiaires doivent enseigner dans une école publique pendant une durée au moins égale à celle de la bourse. Les frais couverts comprennent scolarité, logement ou transport, repas, matériel d'apprentissage, allocation de soins personnels et soutien à la pratique pédagogique.

Les nouveaux candidats déposent individuellement leur dossier sur le portail e-Services sud-africain. La fenêtre a ouvert le **1er octobre 2026** et se clôture le **31 janvier 2027** pour les nouveaux demandeurs. Les réinscriptions des boursiers existants avaient une échéance distincte, le 30 novembre 2026 ; cette observation traite uniquement des nouveaux candidats.

**Portée :** candidat sud-africain individuel à la formation initiale d'enseignant. **État temporel :** appel ouvert.

### 15.6 Afrique du Sud — DSAC Bursaries for Heritage Related Studies 2027

Sources officielles : [Department of Sport, Arts and Culture — appel 2027](https://www.dsac.gov.za/call-applications-dsac-bursaries-heritage-related-studies-2027) ; [advertisement officiel, trois pages](https://dsacevents.dsac.gov.za/dsacHer_Burs_Herit/public/docs/bursHer_advert_2027.pdf).

Le DSAC invite des étudiants sud-africains en premier ou deuxième cycle à déposer une demande individuelle pour des études à temps plein dans des domaines liés au patrimoine, dans un établissement d'enseignement supérieur accrédité. Les critères publiés sont : citoyenneté sud-africaine, âge maximal de 40 ans, résultats académiques d'au moins **65 %**, formation liée au patrimoine, absence d'emploi à temps plein dans l'État ou le secteur privé, revenu annuel du ménage ne dépassant pas **R350 000** et inscription (ou admission provisoire) en formation à temps plein. Les domaines comprennent notamment anthropologie, archéologie, archives et records management, conservation, musées et patrimoine, paléontologie, savoirs autochtones, histoire, numérisation patrimoniale et certaines études maritimes/numériques.

La valeur maximale annoncée est de **R110 000 par étudiant**. La bourse peut couvrir les frais de scolarité, les livres prescrits, un appareil électronique plafonné à R10 000, l'hébergement jusqu'à R50 000, les repas jusqu'à R18 500 et le transport jusqu'à R20 000, lorsque ces postes s'appliquent. Les fonds sont payés directement à l'établissement. Le département estime pouvoir soutenir environ **45 à 50** candidats ; une demande ne garantit pas l'attribution.

Chaque étudiant admissible dépose individuellement sa demande sur la plateforme en ligne officielle avec pièce d'identité, preuve d'admission ou d'inscription, résultats académiques et justificatifs de revenus. L'échéance est le **31 janvier 2027** ; les demandes tardives et celles qui ne passent pas par la plateforme en ligne ne sont pas considérées.

**Portée :** étudiant sud-africain individuel en études liées au patrimoine. **État temporel :** appel ouvert.

### 15.7 Bilan Rwanda / Afrique du Sud / E-JUST

Les six ajouts couvrent des appels bilatéraux rwandais et des parcours sud-africains ou panafricains. Les dossiers HEC Chine et Hongrie conservent les portails nationaux et internationaux séparés ; MASS conserve la condition d'admission dans une université publique mauricienne ; E-JUST sépare les places de diplôme des fellowships postdoctoraux ; Funza Lushaka sépare les nouveaux candidats des réinscriptions ; la bourse Heritage maintient ses plafonds de dépenses et son paiement direct à l'établissement.

Le corpus officiel compte désormais **68 observations**. Les trois corpus réunis totalisent **56 scénarios synthétiques + 3 observations Grants.gov + 68 observations officielles = 127 cas**. Le module `test_source_item_validation_policy.py` compte **178 tests** et le module d'audit offline **19 tests**, soit **197 tests ciblés** réunis. Les versions de politique restent `scholarship-applicant-scope-v6` et `source-item-evidence-validation-v7-scholarship-scope`.
