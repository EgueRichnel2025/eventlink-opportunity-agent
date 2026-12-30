# Élargissement des sources Opportunity Agent — état et décisions préalables

**Date de vérification :** 27 décembre 2026
**Périmètre :** sources de bourses, stages, formations, hackathons, appels à projets et opportunités accessibles aux étudiants et jeunes professionnels du Bénin et d'Afrique.
**État :** inventaire documenté ; aucune nouvelle source n'a été enregistrée, autorisée ou activée par cette note.

## 1. État des sources déjà présentes

| Source | Connecteur / mode | Gouvernance et exploitation | Point restant |
|---|---|---|---|
| Grants.gov | API officielle dédiée | `APPROVED` / `ENABLED`, collecte et projection déjà actives | Élargir la couverture thématique et contrôler la fraîcheur ; ne pas refaire le connecteur |
| European Commission Funding & Tenders | Search API officielle dédiée | `APPROVED` / `ENABLED`, première page collectée et projetée | `REDISTRIBUTE_CONTENT` n'est pas autorisé pour le catalogue public ; ne pas confondre collecte interne et publication |
| Tavily Search | Fournisseur Web transitoire | `APPROVED` / `ENABLED`, scope `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`; configuration keyless chargée par l'API Agent | Le client Akin est déjà implémenté et ses tests passent ; la configuration locale EventLink et le parcours HTTP Akin→Agent restent à terminer |
| Brave Search API | Aucun adaptateur présent dans `connectors/search` | Enregistrement `APPROVED` observé dans le registre ; ne pas assimiler cet état à un connecteur opérationnel | Inspecter le scope exact et les restrictions de rétention avant de développer un adaptateur ; ne pas persister les réponses sans droit explicite |
| RSS générique | `RssFeedConnector` et extracteur dédiés | Infrastructure disponible ; les flux candidats ne sont pas activés | Chaque feed doit avoir son propre identifiant, ses droits exacts et une décision d'activation |

## 2. DBAU — source officielle béninoise prioritaire, autorisation écrite requise

La Direction des Bourses et Aides Universitaires (DBAU) est une source de forte valeur pour EventLink : ses missions incluent la diffusion des appels à candidatures aux bourses nationales et internationales ainsi que l'aide à la préparation des dossiers.

### Accès techniques observés depuis le poste de développement

Les requêtes de découverte, en lecture seule, ont confirmé les réponses suivantes sur `https://bourses.enseignementsuperieur.gouv.bj` :

- `/robots.txt` : HTTP 200 ; l'index renvoie vers `/wp-sitemap.xml`.
- `/feed/` : HTTP 200, `application/rss+xml`, flux RSS intitulé `DBAU`, dernier `lastBuildDate` observé `2026-12-16T17:53:28Z`.
- `/wp-json/wp/v2/posts` : HTTP 200, JSON WordPress public.
- `/wp-sitemap.xml` : HTTP 200 ; sitemap des publications, pages et catégories.
- `/actualites/` et `/communiques/` : HTTP 200.

L'échantillon RSS comprend notamment les appels de bourses du Gouvernement chinois 2027–2028, de la Banque islamique de développement 2027–2028, le stage de formation en Égypte sur la production du coton, le catalogue Erasmus Mundus 2027–2028 et le programme Future Sustainability Leaders 2027. La source est particulièrement pertinente pour les opportunités destinées aux étudiants béninois.

### Restriction de réutilisation

Les mentions légales de la DBAU indiquent que le contenu du site appartient à la DBAU et que toute reproduction, distribution, modification, adaptation, retransmission ou publication, même partielle, est interdite sans son accord exprès écrit. La disponibilité du RSS et de l'API WordPress, ainsi que les règles `robots.txt`, ne constituent donc pas une licence de collecte, de stockage, d'analyse IA ou de redistribution.

**Décision :** ne pas enregistrer le feed pour ingestion, ne pas programmer de collecte, ne pas stocker d'items/extraits et ne pas exposer de contenu DBAU avant d'avoir obtenu un accord écrit précisant au minimum :

1. l'accès automatisé au RSS et/ou à l'API WordPress ;
2. la conservation des métadonnées nécessaires à l'indexation ;
3. l'analyse automatisée/IA des titres, descriptions et pages ;
4. l'affichage dans EventLink des titres, dates, extraits éventuels, attribution et liens ;
5. la fréquence, les quotas, les règles de suppression/correction et la durée de conservation.

Contacts publiés par la DBAU : `secretariat.dbau@gouv.bj`, téléphone `+229 01 20 21 39 88`. Une demande de partenariat ou d'autorisation est le préalable utile ; aucun contact n'a été envoyé par cette note.

## 3. EURAXESS — forte valeur internationale, mécanisme de lecture dédié non identifié

EURAXESS expose publiquement des recherches d'offres d'emploi dans la recherche, d'offres d'accueil et d'opportunités de financement. Le portail indique des offres provenant de plus de 43 pays et régions. La consultation des offres publiques ne nécessite pas de compte utilisateur ; la publication d'offres exige un compte rattaché à une organisation.

La documentation officielle trouvée sur l'import XML décrit un flux **entrant vers EURAXESS** : une organisation ou plateforme envoie son propre XML pour publier ses offres dans la base Jobs EURAXESS, après validation par le support. Le schéma XSD et la `datasourceKey` documentent ce mécanisme de publication ; ils ne constituent pas une API de lecture ou d'extraction du catalogue EURAXESS.

Aucune API publique de lecture, aucun flux RSS public de recherche et aucun export ouvert du catalogue n'ont été identifiés dans la documentation officielle consultée. Cela ne prouve pas qu'aucun accès partenaire n'existe.

**Décision :** ne pas détourner le mécanisme XML d'import, ne pas reverse-engineer les appels internes du portail et ne pas automatiser une collecte HTML durable à ce stade. Garder les pages EURAXESS comme pistes consultables par la recherche Web transitoire Tavily ; demander au support s'il existe un endpoint de lecture, un flux partenaire ou une autorisation de collecte pour un service tiers.

Contact support publié : `support@euraxess.org`.

## 4. Autres flux RSS candidats déjà évalués

`Opportunity Desk` (`https://opportunitydesk.org/feed/`) et `Opportunities for Africans` (`https://www.opportunitiesforafricans.com/feed/`) ont été testés et parsés en mémoire le 24 décembre 2026. Ce sont des agrégateurs tiers, avec recouvrement entre les deux flux. La disponibilité HTTP/RSS ne démontre ni les droits de stockage, ni l'autorisation d'analyse IA, ni la licence de redistribution. Ils restent désactivés jusqu'à revue de leurs conditions et approbation exacte.

Le flux RSS historique Funding & Tenders est écarté : les premiers éléments examinés étaient datés de 2024. Le Search API REST officiel de la Commission a depuis été intégré et activé ; il ne faut pas réintroduire ce flux RSS ancien.

## 5. Prochain ordre d'exécution

1. Finaliser la liaison locale Akin→Tavily : source ID et Bearer service partagé dans le `.env` privé EventLink, puis essai HTTP de bout en bout. L'adaptateur, la source gouvernée et les tests du client Akin existent déjà.
2. Obtenir l'accord écrit DBAU. Après réponse seulement, fixer le mode d'accès autorisé, les champs stockables, les règles d'analyse, l'attribution et la finalité de redistribution ; ensuite créer/activer son binding RSS ou API.
3. Demander à EURAXESS un mode de lecture partenaire et les conditions applicables. Développer un connecteur dédié uniquement après réception d'un contrat de lecture supporté.
4. Réexaminer Opportunity Desk, Opportunities for Africans et Brave Search individuellement ; ne jamais transformer `APPROVED` dans le registre en preuve qu'un adaptateur existe ou que toutes les formes de réutilisation sont permises.
5. Étendre la couverture de manière mesurable avec un corpus de requêtes français/anglais sur le Bénin, l'Afrique francophone et les opportunités internationales accessibles aux candidats africains.

## 6. Références officielles

- DBAU — missions et attributions : https://bourses.enseignementsuperieur.gouv.bj/mission-et-attributions/
- DBAU — mentions légales : https://bourses.enseignementsuperieur.gouv.bj/mentions-legales-et-gestion-des-coockies/
- DBAU — contacts : https://bourses.enseignementsuperieur.gouv.bj/contacts/
- EURAXESS — Jobs & Opportunities : https://euraxess.ec.europa.eu/jobs
- EURAXESS — FAQ / import XML : https://euraxess.ec.europa.eu/contact-us
- EURAXESS — XML guidelines : https://euraxess.ec.europa.eu/api/xmlguidelines
- EURAXESS — XSD : https://euraxess.ec.europa.eu/api/schema/JobOpportunitySchema.xsd


## 7. Brave Search API — registered, but not ready to activate

The live source registry contains `Brave Search API` (`01a29233-74a7-7608-9f93-3483853fa4d5`) as `APPROVED` at revision 2. Its sole approved use is `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`. No operational-state row was present, no Brave-specific provider binding or API credential was configured in the active API container, and no Brave adapter exists in `backend/src/opportunity_agent/connectors/search`.

The current Brave self-serve Search plan includes US$5 of monthly credits (listed as 1,000 searches at US$5 per 1,000 requests), but activating a plan still requires a credit card and the current official quickstart says a card is required. This is not a standalone no-card free tier. It is therefore not an automatic next step for this no-budget project.

The current standard Search API terms prohibit storing/caching results or creating a database from them, except transient storage for application operation, and restrict redistribution and derivative uses. Brave's current help page says custom terms are required for result storage or training. Before any connector work, the project must determine whether Akin's intended downstream use (filtering/ranking and presenting the transient results in an AI-assisted opportunity workflow) is permitted under the selected plan, and record any required written permission. The existing owner approval of `DISCOVER` is not a waiver of provider contract restrictions and does not mean the adapter exists.

**Decision:** leave Brave inactive. Consider it only if the monthly credits and card requirement are acceptable and Brave confirms the intended Akin inference/display flow under the standard or a custom agreement. Tavily remains the active transient Web search provider in the meantime.

Official references checked 27 December 2026:

- Brave Search API pricing: https://api-dashboard.search.brave.com/documentation/pricing
- Brave Search API help and retention FAQ: https://api-dashboard.search.brave.com/documentation/resources/help-feedback
- Brave Search API terms (updated 1 September 2026): https://api-dashboard.search.brave.com/documentation/resources/terms-of-service
- Brave Search API quickstart / card requirement: https://api-dashboard.search.brave.com/documentation/quickstart

## 8. Autres pistes officielles examinées

### Union africaine — opportunités pertinentes, mais collecte automatisée à autoriser

Le portail Careers de l'Union africaine est opéré sur `jobs.au.int` (SAP SuccessFactors) et présente une rubrique de recherche d'emplois ainsi que des annonces. La page officielle de l'AUC Internship renvoie les candidatures vers ce portail. Elle indique notamment une éligibilité pour les ressortissants des États membres, les étudiants de fin de premier cycle/études supérieures ou diplômés, avec une tranche d'âge 22–32 ans ; le programme d'internat n'offre pas de prise en charge des frais de voyage, logement ou vie courante. Le portail constitue une source de stages et d'emplois potentiellement utile, mais ce programme d'internat n'est pas une opportunité financée.

Aucun flux RSS public ni API publique de lecture n'a été identifié sur le portail Careers. La notice légale de l'Union africaine interdit par défaut la reproduction et l'utilisation de son contenu dans un système de stockage ou de récupération d'informations sans autorisation écrite ; elle prévoit un traitement spécifique des contenus d'actualité, qui ne doit pas être étendu automatiquement aux offres d'emploi.

**Décision :** conserver comme source candidate prioritaire à contacter, mais ne pas créer de crawler SuccessFactors ni de collecte persistante avant autorisation écrite et confirmation d'un accès automatisé supporté.

### UNESCO — appels pertinents, mais extraction systématique interdite par défaut

Les pages UNESCO peuvent annoncer des fellowships utiles, dont le programme Great Wall 2027–2028. Les conditions d'utilisation du site distinguent les contenus sous licence individuelle et les contenus sans licence explicite. Elles interdisent par défaut le scraping/crawling/harvesting automatisé, ainsi que l'extraction répétée ou systématique de parties substantielles ou même non substantielles d'une base de données ; les exceptions de consultation individuelle non commerciale ne créent pas une autorisation de constituer un catalogue automatisé dans EventLink.

**Décision :** pas de collecteur général UNESCO. Les offres peuvent rester des pistes découvertes par recherche Web transitoire et ouvrir sur leur page officielle ; une intégration persistante exigerait une licence applicable à chaque contenu et une permission compatible avec l'usage du produit.

### Mastercard Foundation — source de découverte des partenaires, pas de flux centralisé

Le programme Mastercard Foundation Scholars est distribué par des universités partenaires et des ONG. Les partenaires gèrent individuellement candidatures, critères et échéances ; il n'existe donc pas un calendrier de candidatures unique à synchroniser depuis la Fondation. Le répertoire des partenaires peut servir à identifier des institutions sources, mais les opportunités et deadlines doivent être vérifiées auprès de chaque partenaire.

**Décision :** ne pas créer un connecteur central Mastercard Foundation qui prétendrait exposer des candidatures uniques. Prioriser les pages officielles des établissements partenaires identifiés, après examen individuel de leur accès et de leurs droits.

### NSF et NIH — utilité limitée ou doublon de source existante

La National Science Foundation publie bien un RSS officiel de ses appels de financement et indique que la plupart des textes de ses pages sont des travaux gouvernementaux réutilisables avec attribution, sous réserve des éléments tiers signalés. Un test du feed `https://www.nsf.gov/rss/rss_www_funding_pgm_annc_inf.xml` a renvoyé HTTP 200, MIME `application/rss+xml` et 15 entrées. L'échantillon contient principalement des sollicitations institutionnelles/programmes de recherche américains ; il ne constitue pas un flux général de bourses accessibles aux étudiants béninois. Le programme NSF Graduate Research Fellowship est à examiner selon ses propres critères et ne doit pas être présenté comme ouvert aux candidats internationaux sans vérification.

Le NIH a annoncé qu'à partir de l'exercice fiscal 2026 les notices de financement (NOFO) ne sont plus publiées dans son NIH Guide ; Grants.gov est devenu sa source officielle unique pour ces annonces. Le RSS NIH n'ajoute donc pas de couverture d'appels de financement à Grants.gov et son activation créerait surtout du bruit ou des doublons.

**Décision :** NSF reste un candidat secondaire pour une catégorie « subventions institutionnelles/recherche », à mesurer séparément ; ne pas l'intégrer au flux prioritaire étudiant. Ne pas ajouter le RSS NIH pour les NOFO déjà pris en charge par Grants.gov.

Références officielles complémentaires :

- African Union Careers : https://jobs.au.int/
- African Union Internship : https://au.int/en/internships
- African Union Legal Notice : https://au.int/en/legal_notice
- UNESCO Terms of Use : https://www.unesco.org/en/terms-use
- UNESCO Great Wall Fellowships 2027–2028 : https://www.unesco.org/en/fellowships/greatwall
- Mastercard Foundation Scholars — where to apply : https://mastercardfdn.org/en/what-we-do/our-programs/mastercard-foundation-scholars-program/where-to-apply/
- NSF Funding RSS : https://www.nsf.gov/rss/rss_www_funding_pgm_annc_inf.xml
- NSF digital reuse policy : https://www.nsf.gov/policies/digital
- NIH notice that Grants.gov is the sole official NOFO source from FY2026 : https://grants.nih.gov/grants/guide/notice-files/NOT-OD-25-143.html

## 9. Search APIs with no-card free access — commercial-use gate

### Exa Search — attractive free allowance, but output display is not cleared

Exa's official pricing page lists a Starter plan with **US$10 monthly credits** (about 2,500 Lite searches), a one-time onboarding bonus, and no payment method requirement. Its official Search API uses `POST https://api.exa.ai/search`; the `lite` mode supports up to 10 results and query-focused highlights, at a published rate of US$4 per 1,000 requests. It is technically a strong semantic-search candidate for opportunity discovery.

However, the current Exa Terms of Service (PDF, section 4.2(a)) prohibit downloading, copying, distributing, transmitting, displaying, reproducing, publishing, licensing or creating derivative works from information obtained through the Services, except temporary browser caching/display or where expressly permitted by the Terms or Exa in writing. Section 1.2(c) also grants Exa a broad license over submitted inputs and outputs for service provision and product improvement. The published Zero Data Retention option is available on Growth/Enterprise rather than the free Starter plan.

**Decision:** do not wire Exa results into Akin's user-facing opportunity cards under the free plan without written clarification/permission covering EventLink's use case: sending user-derived search queries to Exa and displaying result titles, excerpts and links to EventLink users. If Exa confirms this use in writing, its no-card monthly free allowance makes it a strong second provider. Do not send personal identifiers in search queries.

Official references:

- Exa pricing: https://exa.ai/pricing/
- Exa Search API quickstart: https://exa.ai/docs/search/quickstart
- Exa Terms of Service: https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf

### Serper — no-card trial, but B2B and third-party content restrictions need a decision

Serper's official site advertises **2,500 free queries without a credit card**. Its terms page (updated 29 May 2024 at the time of the check) describes Serper as a business-to-business service that does not provide end-user consumer services. It also warns that returned data can contain third-party content and says publicly accessible or public-domain material can still be subject to intellectual-property rights; its Data License requires source/author/copyright notices not to be misrepresented or removed.

The page does not provide a sufficiently clear affirmative licence for a B2C app to display Google result titles/snippets to end users. The API's B2B-only characterization is an additional fit issue for EventLink's user-facing Akin feature.

**Decision:** do not integrate Serper into Akin until Serper confirms in writing that this business-to-consumer application flow is allowed, specifies display/redistribution rights for returned titles and snippets, and clarifies the duration and conditions of the 2,500-query free allowance. If approved, use only transient results, preserve the destination publisher and source attribution, and open the original publisher URL for verification.

Official references:

- Serper API and free-query offer: https://serper.dev/
- Serper Terms of Service: https://serper.dev/terms

## 10. Addendum — état Tavily après la reprise du 27 décembre au soir

Cet addendum remplace le point 1 de la section 5 et les observations antérieures indiquant que la clé Tavily ou le raccordement Akin restaient à finaliser.

- La clé API Tavily est maintenant configurée dans les fichiers d'environnement privés du poste et du conteneur, avec permissions restrictives ; aucun secret n'est suivi par Git.
- Le fournisseur Tavily authentifié a répondu avec succès lors d'un appel réel. Le parcours Akin → EventLink → Opportunity Agent → Tavily a été exercé ; la recherche Web a renvoyé des pistes non persistées et explicitement non vérifiées.
- Le correctif de classement Akin réserve désormais une part des résultats aux pistes Web lorsque le catalogue et la recherche Web renvoient tous deux des candidats. Les tests backend EventLink correspondants passent.
- Les sources structurées et le fournisseur Web doivent rester distingués : les pistes Tavily ne sont pas transformées en SourceItems persistés ni en opportunités vérifiées.

Le chantier peut donc passer de l'activation du fournisseur à l'élargissement de la couverture des requêtes et des familles de domaines. Voir `2026-12-27-social-platform-discovery-assessment.md` pour la faisabilité LinkedIn/Facebook/X, les moteurs généralistes et la première tranche de recherche ciblée.

## 11. Prochain ordre d'exécution révisé

1. Construire et tester une expansion déterministe des requêtes Akin (FR/EN) : recherche Web générale, publications sociales indexées publiquement, pages institutionnelles/universitaires/laboratoires et communautés.
2. Borner le nombre d'appels Tavily, les résultats et les crédits ; fusionner et dédupliquer les pistes tout en conservant la requête et la famille de découverte.
3. Évaluer la couverture par famille de sources sur un corpus fixe de demandes d'opportunités Bénin/Afrique/international.
4. Développer les connecteurs API sociaux seulement après approbation d'accès et de finalité : LinkedIn est très restreint et ne propose pas de recherche globale libre ; Facebook exige des permissions/accès Page ; X est pay-per-use et doit respecter un plafond de dépense explicite.
5. En parallèle, poursuivre les démarches d'autorisation DBAU/EURAXESS et l'examen individuel des flux tiers déjà documentés ; ne pas activer une source tant que son scope exact n'est pas approuvé.

Aucun nouveau connecteur social n'est déclaré opérationnel par cette mise à jour. Aucun push, déploiement ou changement de gouvernance n'est effectué.
