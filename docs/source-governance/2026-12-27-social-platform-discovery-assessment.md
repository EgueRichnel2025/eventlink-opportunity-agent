# Découverte d'opportunités sur les réseaux sociaux et le Web public

**Date :** 27 décembre 2026
**Projet :** EventLink / Akin
**État :** étude de faisabilité initiale ; aucun nouveau connecteur social n'est activé par ce document.

## 1. Objectif produit

Akin doit découvrir des bourses, stages, postes de recherche, programmes, hackathons, formations et appels à projets publiés aussi bien par des organismes que par des personnes (chercheurs, enseignants, responsables de laboratoires, recruteurs et responsables de programmes).

La couverture ne doit pas se limiter au catalogue Grants.gov ni aux portails structurés. Les publications sociales et les pages Web publiques constituent des pistes de découverte supplémentaires. Une découverte n'est jamais assimilée à une vérification : chaque piste conserve son URL d'origine, sa provenance, la date disponible et un statut de vérification distinct.

## 2. État réutilisable — ne pas reconstruire

- Grants.gov : connecteur officiel opérationnel.
- EU Funding & Tenders : connecteur officiel opérationnel côté Agent et collecte activée ; son scope actuel ne permet pas la redistribution dans le catalogue Akin. Voir `2026-12-27-eu-funding-tenders-activation.md` et `../integration/multi-source-catalog.md`.
- Tavily : fournisseur Web transitoire gouverné, déjà raccordé au parcours Akin. Les résultats sont non persistés par le fournisseur et restent des pistes non vérifiées. La clé et la configuration locales sont gérées hors Git.
- RSS générique : infrastructure existante ; chaque flux tiers doit être évalué et autorisé individuellement.
- DBAU, EURAXESS, Opportunity Desk, Opportunities for Africans, Brave, Exa et Serper : décisions et restrictions déjà documentées dans `2026-12-27-next-source-expansion-assessment.md`. Ne pas refaire ces études ni activer ces sources sans lever les conditions déjà relevées.

## 3. LinkedIn

### API officielle

Les API Posts et Community Management permettent certaines lectures de publications d'organisations ou de membres, mais les permissions sont soumises à approbation. `r_organization_social` concerne les organisations auxquelles le membre authentifié a accès ; `r_member_social` est une permission restreinte. La documentation précise que la Community Management API sert à gérer les pages et profils autorisés, et non à fournir un moteur général de recherche sur toutes les publications publiques.

Les données membres sont fortement encadrées : finalité limitée à la gestion des pages/profils LinkedIn, interdiction de les exporter ou de les redistribuer aux clients, durée de stockage très courte (48 h pour l'activité sociale, 24 h pour la plupart des données de profil), et interdiction d'utiliser les API Community Management pour construire un flux social. Ce cadre ne convient donc pas à un collecteur global qui aspirerait des publications individuelles et les republierait dans EventLink.

### Voie retenue pour expérimentation

- Rechercher les pages et publications LinkedIn déjà indexées publiquement par les moteurs via Tavily.
- Tester des requêtes ciblées sur `linkedin.com/posts/`, `linkedin.com/feed/update/` et les pages d'organisations publiques.
- Conserver uniquement les métadonnées minimales de la piste, son URL LinkedIn et l'attribution permise par le fournisseur ; ouvrir la publication d'origine pour toute vérification.
- Accepter que les publications non indexées, privées, réservées aux membres ou non accessibles ne soient pas découvertes.
- Ne pas automatiser une session utilisateur, contourner une connexion, utiliser des cookies de navigateur ni scraper les pages LinkedIn.

**Décision :** commencer par l'indexation publique via Tavily. Une intégration API LinkedIn directe reste conditionnée à l'approbation LinkedIn et à une confirmation écrite que le cas d'usage Akin — découverte et présentation de pistes d'opportunités à ses utilisateurs — est autorisé.

## 4. Facebook

L'API Graph permet de lire certaines publications de Pages, mais l'accès au contenu public dépend notamment de Page Public Content Access et des permissions applicables. La lecture de contenu appartenant à une Page requiert des permissions de Page ; la lecture des publications d'utilisateurs dépend du consentement de ces utilisateurs. Les groupes et publications privées ne constituent pas un flux public librement accessible.

### Voie retenue pour expérimentation

- Découvrir via Tavily les publications et pages Facebook publiques indexées, en ciblant les annonces de bourses, stages, appels à candidatures et programmes.
- Tester les URL publiques accessibles sans session et garder un lien vers la publication originale.
- Étudier séparément l'accès Graph API aux Pages partenaires que le propriétaire d'Akin administre ou qui autorisent explicitement l'application.
- Ne pas scraper les groupes, les profils personnels ou les contenus nécessitant une connexion.

**Décision :** recherche publique indexée d'abord ; connecteur Graph API limité aux Pages et permissions effectivement approuvées ensuite. Ne pas promettre une couverture générale des groupes Facebook.

## 5. X (Twitter)

L'API X v2 expose `Recent Search` sur les sept derniers jours et `Full-Archive Search` pour l'historique complet. Les deux permettent des requêtes par mots-clés, expressions, hashtags, comptes, langue et liens. La documentation tarifaire consultée indique un modèle pay-per-use et un prix de lecture par Post retourné ; ce coût doit être vérifié dans la console développeur avant toute activation.

### Voie retenue pour expérimentation

- Utiliser Tavily pour les publications X déjà indexées publiquement, avec requêtes ciblées sur `x.com` et `twitter.com`.
- Évaluer séparément l'API Recent Search sur un petit échantillon si un accès développeur sans dépense est réellement disponible dans le compte ; ne pas lancer d'achat de crédits ni d'auto-recharge sans décision explicite.
- Ne pas construire une collecte historique payante tant que son coût par résultat et son plafond budgétaire ne sont pas approuvés.

**Décision :** indexation publique via Tavily en première étape ; API X seulement après validation du coût réel et des conditions d'utilisation.

## 6. Moteurs de recherche généralistes

- Tavily est déjà intégré comme fournisseur de recherche Web complémentaire.
- Google Custom Search JSON API est fermé aux nouveaux clients ; les clients existants doivent migrer avant le 1er janvier 2027. Ne pas démarrer une nouvelle intégration fondée sur cette API.
- Les Bing Search APIs ont été retirées le 11 août 2025 ; ne pas concevoir de nouveau connecteur sur l'ancien endpoint. Grounding with Bing Search dans Azure AI Agents est un produit différent et ne doit pas être traité comme une API Bing Search autonome.
- Exa et Serper ont déjà été évalués dans le dossier d'expansion ; leurs conditions de réutilisation/affichage et leur adéquation au produit ne sont pas levées. Ne pas les intégrer sur la seule base d'une offre gratuite.

**Décision :** conserver une abstraction provider-neutral dans Opportunity Agent et utiliser Tavily comme premier fournisseur opérationnel. Ajouter un second moteur uniquement après validation technique, juridique et économique de l'affichage des résultats dans une application destinée aux utilisateurs.

## 7. Sources institutionnelles, académiques et communautaires

La découverte Web doit couvrir plusieurs familles, avec des requêtes et des évaluations de qualité séparées :

1. Organismes internationaux : ONU, UNESCO, Banque mondiale, Union africaine, agences et programmes spécialisés.
2. Universités : pages officielles de programmes, bourses, summer schools et stages (MIT, ETH Zurich, Oxford et autres établissements).
3. Laboratoires et chercheurs : pages de laboratoires, équipes, directeurs de recherche et annonces individuelles de recrutement/stages.
4. Plateformes : portails de bourses, internship boards, programmes de fellowship, appels à projets et hackathons.
5. Communautés : associations, ONG, réseaux étudiants, fondations et communautés scientifiques.

Chaque domaine doit être examiné individuellement : API ou flux documenté en priorité, conditions d'utilisation et mentions légales ensuite, collecte persistante uniquement si le droit correspondant est explicite. Une page publique n'implique pas automatiquement le droit de scraper, stocker ou redistribuer son contenu.

Les recherches institutionnelles par Tavily peuvent rester transitoires et pointer vers les pages originales, conformément au scope autorisé du fournisseur. Les sources déjà examinées (DBAU, EURAXESS, UNESCO, Union africaine, NSF, NIH, Mastercard Foundation) conservent leurs décisions antérieures.

## 8. Architecture cible de collecte

```text
Demande utilisateur
       |
       v
Plan de recherche et expansion de requêtes
       |
       +--> Recherche Web générale (Tavily)
       +--> Recherche ciblée LinkedIn indexé publiquement
       +--> Recherche ciblée Facebook indexé publiquement
       +--> Recherche ciblée X indexé publiquement
       +--> Requêtes institutionnelles / universités / laboratoires
       +--> Connecteurs API/RSS autorisés individuellement
       |
       v
Normalisation des pistes et provenance
       |
       v
Déduplication par URL / identité source
       |
       v
Qualification déterministe et revue des pages officielles
       |
       v
Résultats Akin avec statut de vérification explicite
```

Principes obligatoires :

- distinguer `discovery` (trouver une piste) de `fetch/verify` (lire une source autorisée) et de `redistribute` (afficher le contenu à l'utilisateur) ;
- appliquer la gouvernance à chaque opération et au type MIME exact ;
- ne pas conserver les extraits de moteurs au-delà de ce que leur contrat autorise ;
- conserver le lien, l'attribution et la date lorsqu'ils sont disponibles ;
- dédupliquer sans fusionner des annonces différentes uniquement parce que leurs titres se ressemblent ;
- marquer les résultats issus des réseaux sociaux comme non vérifiés jusqu'à confirmation par l'organisateur ou la page officielle ;
- exposer les limites de couverture : indexation partielle, contenus privés/non indexés et limites d'API.

## 9. Première tranche d'implémentation

La première tranche ne crée pas de scraper social ni de connecteur API non autorisé. Elle améliore la recherche Tavily déjà en place afin qu'une demande d'opportunités déclenche des requêtes ciblées et mesurables sur les domaines sociaux et institutionnels, tout en conservant une recherche Web générale.

Livrables :

1. Un générateur déterministe de requêtes de découverte par familles de sources et langues FR/EN.
2. Un appel Web général et des recherches ciblées bornées, avec plafond de requêtes/credits explicite.
3. Une fusion/déduplication conservant la requête et la famille de découverte pour chaque piste.
4. Des tests sur les requêtes, les limites, les échecs partiels et la provenance.
5. Un corpus d'évaluation reproductible de demandes d'opportunités Bénin/Afrique/international, avec mesure de couverture par famille de sources.

Aucun nouveau fournisseur payant, achat de crédits, scraping de session authentifiée, ajout de scope de gouvernance ou déploiement n'est autorisé implicitement par cette tranche.

## 10. Références officielles consultées

- LinkedIn — Getting Access to LinkedIn APIs: https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access
- LinkedIn — Posts API: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api
- LinkedIn — Community Management overview and approved use cases: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/community-management-overview
- LinkedIn — Restricted Uses of Marketing APIs and Data: https://learn.microsoft.com/en-us/linkedin/marketing/restricted-use-cases
- Meta — Graph API Post reference: https://developers.facebook.com/docs/graph-api/reference/post/
- Meta — Page reference and Page Public Content Access: https://developers.facebook.com/docs/graph-api/reference/page/
- X — Search Posts: https://docs.x.com/x-api/posts/search/introduction
- X — API pricing: https://docs.x.com/x-api/getting-started/pricing
- Google — Custom Search JSON API: https://developers.google.com/custom-search/v1/overview
- Microsoft — Bing Search APIs retirement: https://learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement
