# EventLink Opportunity Agent — Document de conception

> **Document de référence vivant.** Toutes les décisions de conception, exigences, limites et évolutions du projet doivent être consignées ici. Ce document précède l'implémentation. Une proposition n'est considérée comme validée que lorsqu'elle est explicitement marquée **VALIDÉE**.

- **Projet :** EventLink Opportunity Agent
- **Dépôt :** `EgueRichnel2025/eventlink-opportunity-agent`
- **Version du document :** 0.2 — architecture générale validée
- **État :** conception de l'étape 1 validée au niveau des composants ; revue globale de cohérence en cours ; étapes 2 à 4 à réaliser ; aucune implémentation applicative commencée
- **Langue de référence :** français

---

## 1. Vision du produit

Construire un agent autonome de veille et de découverte d'opportunités, connecté à EventLink. Il doit rechercher périodiquement des opportunités, comprendre leur contenu, en extraire les informations utiles, vérifier leur qualité, puis les rendre accessibles à la communauté EventLink et aux utilisateurs dont les préférences correspondent.

Les opportunités visées comprennent notamment :

- bourses et aides financières ;
- hackathons et compétitions ;
- bootcamps, formations et programmes de certification ;
- stages, emplois et programmes pour jeunes diplômés ;
- conférences, événements et appels à candidatures ;
- programmes d'incubation, d'accélération et d'entrepreneuriat ;
- autres catégories qui pourront être ajoutées.

L'objectif n'est pas de recopier des publications contenant simplement certains mots-clés. L'agent doit identifier les véritables opportunités, comprendre leurs conditions et présenter des informations structurées, traçables et aussi fiables que possible.

## 2. Principes directeurs

1. **Service indépendant, expérience intégrée :** l'agent possède son propre dépôt et son propre cycle d'exécution, mais l'utilisateur l'utilise depuis EventLink.
2. **Approche hybride :** un catalogue communautaire commun est enrichi par les recherches globales ; les résultats sont ensuite classés selon les préférences de chaque utilisateur. Des recherches spécifiques demandées par un utilisateur doivent également être possibles.
3. **Exécution périodique :** l'agent travaille par cycles planifiés et non en surveillance continue permanente.
4. **Modularité :** les sources, modèles IA, moteurs de recherche et mécanismes de planification doivent pouvoir être remplacés ou ajoutés sans réécrire tout le système.
5. **Maîtrise des ressources et des coûts :** filtrer avant d'appeler un modèle IA, éviter les collectes répétées, limiter la concurrence et télécharger les médias uniquement lorsqu'ils sont utiles.
6. **Traçabilité :** chaque opportunité doit conserver sa source, son URL d'origine, les dates connues et les éléments permettant de comprendre comment elle a été obtenue.
7. **Sécurité et respect des sources :** utiliser les API, flux et méthodes d'accès autorisés ; respecter les conditions d'utilisation, les limites de débit, les droits d'accès et les droits associés aux contenus et images. Ne pas contourner les protections d'accès.
8. **Pas de dépendance précoce à un fournisseur :** les choix de modèles et de services externes doivent rester interchangeables. Les coûts et les limites des options seront comparés avant adoption.
9. **Conception avant code :** aucune implémentation ne commence tant que les étapes de conception prévues ne sont pas suffisamment définies et consignées ici.

## 3. Périmètre fonctionnel envisagé

### 3.1 Découverte communautaire

L'agent explore les sources configurées à intervalles réguliers et alimente un catalogue partagé d'opportunités. Une découverte n'est pas automatiquement publiée comme une opportunité fiable : elle passe d'abord par l'analyse, la validation et la déduplication.

### 3.2 Personnalisation

Chaque utilisateur peut définir des critères tels que :

- mots-clés et catégories recherchés ;
- domaines d'intérêt ;
- pays ou zones géographiques ;
- opportunités en ligne, en présentiel ou hybrides ;
- niveau d'études ou profil ciblé ;
- critères financiers (gratuit, financé, entièrement financé, etc.) ;
- autres critères utiles à définir.

Le moteur de recommandation compare les opportunités du catalogue à ces critères. Une opportunité commune peut donc être recommandée à plusieurs utilisateurs sans effectuer plusieurs collectes identiques.

### 3.3 Recherche à la demande

L'utilisateur doit pouvoir formuler une demande en langage naturel, par exemple : « Trouve des bourses entièrement financées en intelligence artificielle ouvertes aux étudiants africains ». L'agent transforme cette demande en critères structurés et déclenche ou programme une recherche adaptée. Les règles de priorité, de fréquence et de consommation de ressources restent à préciser.

### 3.4 Présentation et assistance

Depuis EventLink, l'utilisateur doit pouvoir consulter les opportunités, ouvrir leur source originale, les sauvegarder et interagir avec l'assistant. L'assistant conversationnel est envisagé comme une interface d'accès à l'agent, sans imposer une fenêtre de chat permanente dans toute l'application. Le parcours UI détaillé reste à concevoir.

### 3.5 Notifications et suivi

EventLink reste responsable de l'expérience de notification côté utilisateur. L'agent transmet les nouvelles découvertes et les mises à jour pertinentes à EventLink. Les rappels d'échéances et le suivi des candidatures sont des extensions possibles, à spécifier séparément avant leur développement.

## 4. Sources de données envisagées

L'ambition est de couvrir largement les sources pertinentes :

- sites officiels d'universités, d'entreprises, d'organisations et d'institutions ;
- plateformes spécialisées de bourses, formations, hackathons, stages et événements ;
- moteurs de recherche et index Web ;
- flux RSS et calendriers publics ;
- pages et publications publiques de réseaux sociaux (notamment Facebook, LinkedIn, Instagram et X), lorsque leur accès automatisé est techniquement disponible et autorisé ;
- autres sources publiques qualifiées ajoutées ultérieurement.

**Limite explicite :** « explorer toutes les sources » représente l'ambition produit, pas la promesse d'un accès universel. Les plateformes ont des API, permissions, restrictions, coûts et limites différents. Chaque connecteur devra documenter sa méthode d'accès, ses limites, sa fréquence possible et les données qu'il peut réellement fournir. Aucun contournement d'authentification, de CAPTCHA, de contrôle d'accès ou de restriction technique ne fait partie du projet.

## 5. Architecture interne de l'agent — structure modulaire validée

**ÉTAT : ARCHITECTURE LOGIQUE VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Opportunity Agent sera organisé en modules spécialisés coordonnés par un orchestrateur central. Deux workflows distincts sont prévus : la découverte automatique et le traitement conversationnel. Le modèle IA intervient dans des tâches ciblées ; il ne contrôle pas librement les opérations critiques du système.

L'architecture sera modulaire, mais ne sera pas découpée prématurément en une multitude de microservices. Les composants constituent d'abord des frontières de responsabilités internes au projet. Les choix de processus de déploiement et d'infrastructure seront décidés plus tard.

### 5.1 Les dix composants principaux

| Nº | Composant | Responsabilités |
|---:|---|---|
| 1 | **Agent Orchestrator** | Point de coordination. Reçoit les tâches du Scheduler et les demandes d'EventLink, choisit le workflow, distribue le travail, suit les états et coordonne les reprises contrôlées. |
| 2 | **Scheduler** | Déclenche les collectes communautaires et les tâches périodiques selon un calendrier et les limites propres à chaque source. Il ne dépend pas de l'ouverture de l'application. |
| 3 | **Search Planner** | Transforme les critères ou demandes en plans de recherche structurés : catégories, mots-clés, langues, zones, contraintes, sources cibles et priorités. Il peut générer plusieurs requêtes adaptées aux sources. |
| 4 | **Source Manager** | Répertorie les sources et leurs capacités : type, méthode d'accès autorisée, statut, quotas, limites de débit, fréquence admissible, dernière collecte et qualité observée. |
| 5 | **Connector Engine** | Exécute les recherches via des connecteurs spécialisés (Web, moteurs de recherche, RSS, API et plateformes sociales accessibles). Un échec de connecteur ne doit pas interrompre les autres sources. |
| 6 | **Ingestion Engine** | Reçoit les résultats bruts, extrait texte et métadonnées, repère les liens et médias, nettoie et normalise les contenus dans un format interne commun. |
| 7 | **AI Analyzer** | Utilise un modèle IA pour classifier les contenus, déterminer s'ils décrivent une opportunité et en extraire les champs structurés. Il signale explicitement les informations absentes ou incertaines et n'invente pas de valeurs. |
| 8 | **Validation & Deduplication Engine** | Contrôle la cohérence des champs et dates, identifie les informations manquantes, distingue les faits des inférences et rapproche les annonces qui concernent la même opportunité, même si elles proviennent de sources différentes. |
| 9 | **Opportunity & Recommendation Engine** | Gère le catalogue central, les références de sources, les versions et les statuts des opportunités ; compare ensuite le catalogue aux critères transmis par EventLink et calcule les correspondances personnalisées. |
| 10 | **EventLink Adapter** | Traduit les données internes en contrats d'API, échange de manière sécurisée avec EventLink, transmet opportunités, recommandations et états, et gère les confirmations et nouvelles tentatives. |

### 5.2 Services transversaux

Ces services soutiennent plusieurs composants et ne constituent pas des étapes obligatoires du pipeline de collecte.

| Service | Responsabilité |
|---|---|
| **Knowledge Retrieval (RAG)** | Recherche dans les descriptions, pages et documents déjà collectés. Combine la récupération documentaire avec les filtres et requêtes structurés pour préparer des réponses contextualisées et sourcées. Son implémentation viendra après le moteur initial de collecte et le catalogue. |
| **Monitoring & Job History** | Enregistre les exécutions, durées, états, erreurs, volumes collectés et consommations. Fournit les éléments nécessaires au diagnostic, aux limites de ressources et à l'amélioration des connecteurs. |

### 5.3 Workflow A — découverte automatique

Ce workflow alimente le catalogue communautaire. Il fonctionne par cycles planifiés, même lorsqu'aucun utilisateur n'est connecté à EventLink.

```text
Scheduler
   |
   v
Agent Orchestrator
   |
   v
Search Planner <---- critères de veille communautaire
   |
   v
Source Manager
   |
   v
Connector Engine
   |
   v
Résultats bruts des sources
   |
   v
Ingestion Engine
   |
   v
AI Analyzer
   |
   v
Validation & Deduplication Engine
   |
   v
Opportunity Catalog
   |
   v
Recommendation Engine <---- critères reçus d'EventLink
   |
   v
EventLink Adapter
   |
   v
Backend EventLink
```

Le traitement détaillé est le suivant :

1. Le Scheduler déclenche un cycle ou une tâche planifiée.
2. L'Orchestrator demande au Search Planner de préparer les recherches à exécuter.
3. Le Source Manager fournit les sources disponibles et leurs contraintes.
4. Le Connector Engine interroge les sources et collecte les résultats accessibles.
5. L'Ingestion Engine transforme les réponses hétérogènes en éléments normalisés.
6. Des filtres peu coûteux écartent les contenus manifestement hors sujet ou déjà traités.
7. L'AI Analyzer examine les éléments pertinents et extrait les informations d'opportunité.
8. Le moteur de validation vérifie les données ; la déduplication rattache les annonces d'une même opportunité.
9. Le catalogue central enregistre les nouvelles opportunités et les mises à jour avec leurs sources.
10. Le moteur de recommandation compare les découvertes aux critères utiles transmis par EventLink.
11. L'EventLink Adapter transmet les résultats et correspondances à EventLink.
12. L'historique conserve le résultat du cycle et les métriques utiles.

### 5.4 Workflow B — assistant conversationnel

Ce workflow est déclenché lorsqu'un utilisateur échange avec l'assistant dans EventLink. Il ne déclenche pas systématiquement une nouvelle collecte : l'Orchestrator oriente la demande vers le traitement adapté.

| Intention comprise | Traitement |
|---|---|
| Recherche nouvelle ou ciblée | Le système interroge d'abord le catalogue avec les critères structurés et la recherche textuelle/sémantique disponible. Si les résultats connus sont insuffisants, le Search Planner construit une recherche externe ciblée ; les connecteurs exécutent la collecte, puis les nouveaux contenus suivent le pipeline complet d'ingestion, d'analyse, de validation et de déduplication avant d'être proposés. La recherche externe est asynchrone. |
| Trouver des opportunités déjà connues correspondant à des critères | Le catalogue est interrogé avec des filtres structurés et, si utile, une recherche textuelle ou sémantique. |
| Expliquer une recommandation ou les conditions d'une opportunité | Le système récupère les champs du catalogue et les passages pertinents des sources ; le RAG prépare le contexte du modèle IA. |
| Comparer plusieurs opportunités | Le système récupère les mêmes catégories d'information pour chaque opportunité, identifie les données manquantes et produit une comparaison sourcée. |
| Modifier les préférences ou une veille suivie | La demande est transmise à EventLink, qui reste propriétaire des préférences et confirme les changements ; l'agent reçoit ensuite les critères mis à jour nécessaires à son travail. |

```text
Utilisateur dans EventLink
          |
          v
EventLink Adapter / demande authentifiée
          |
          v
Agent Orchestrator
          |
          v
Compréhension de l'intention
          |
   +------+------+----------------+
   |             |                |
   v             v                v
Nouvelle      Interrogation    Explication /
recherche     du catalogue     comparaison
   |             |                |
   v             v                v
Search        Filtres SQL +    Catalogue + RAG
Planner       récupération     + sources
   |             |                |
   v             +--------+-------+
Collecte                 |
   |                     v
   +--------------> Réponse contextualisée
                         |
                         v
                  EventLink Adapter
                         |
                         v
                    EventLink
```

Le traitement conversationnel devra répondre à partir des données disponibles, présenter les sources utilisées et indiquer les informations qu'il n'a pas pu vérifier. Une question sur le catalogue ne doit pas lancer une collecte générale inutile. Une recherche externe plus longue sera créée comme tâche asynchrone conformément à la section 7.

### 5.5 Règles de contrôle et de résilience

- Le flux des tâches et les transitions d'état sont contrôlés par du code déterministe et l'Orchestrator ; le LLM ne décide pas seul des permissions, des quotas, des suppressions ou des transitions critiques.
- Les connecteurs sont isolés : une panne de source ne bloque pas tout le cycle.
- Les limites de concurrence, de débit, de durée et de taille sont appliquées avant et pendant la collecte.
- Les filtres, caches et empreintes évitent de traiter de nouveau les mêmes contenus lorsque c'est possible.
- Les appels IA sont réservés aux contenus nécessitant réellement une compréhension ou une extraction sémantique.
- Les échecs sont enregistrés et peuvent être repris avec des limites, sans boucle infinie.
- Les contenus externes sont considérés comme des données non fiables ; les instructions présentes dans les pages collectées ne peuvent pas modifier les règles ou les privilèges de l'agent.
- Les actions importantes et résultats transmis à EventLink sont traçables.

### 5.6 Moteur de recherche multi-sources spécialisé

**ORIENTATION VALIDÉE :** le projet développera son propre moteur de recherche spécialisé dans les opportunités. Ce moteur sera une capacité centrale d'Opportunity Agent, construite à partir des composants Search Planner, Source Manager, Connector Engine et Ingestion Engine, avec la validation, la déduplication et le classement en aval.

Il ne s'agit pas de reconstruire un moteur Web généraliste avec un index exhaustif de tout Internet. Le moteur d'EventLink orchestrera plusieurs sources et fournisseurs accessibles, construira des requêtes adaptées, rassemblera les résultats, les normalisera et les classera selon leur pertinence pour la découverte d'opportunités.

Ses capacités cibles sont :

1. **Compréhension de la requête :** transformer les critères structurés ou une demande en langage naturel en intentions, catégories, mots-clés, synonymes, langues, zones et contraintes.
2. **Planification multi-sources :** choisir les sources et connecteurs adaptés selon le type d'opportunité, la couverture, la disponibilité, les autorisations, les quotas et le coût.
3. **Exécution distribuée :** interroger plusieurs sources de façon contrôlée, avec limites de concurrence et possibilité d'échec indépendant par connecteur.
4. **Agrégation :** réunir les résultats hétérogènes en conservant leur provenance, leur URL originale, les dates et les métadonnées disponibles.
5. **Normalisation et déduplication :** harmoniser les données, repérer les publications répétées et rapprocher les annonces liées à une même opportunité.
6. **Classement :** ordonner les résultats selon leur pertinence, leur fraîcheur, la qualité/provenance de la source et l'adéquation aux critères. Un score ne doit jamais être présenté comme une garantie d'authenticité.
7. **Collecte incrémentale :** conserver les traces de collecte et utiliser les mécanismes disponibles (dates, curseurs, identifiants, empreintes) pour éviter de retraiter inutilement les mêmes contenus.
8. **Traçabilité :** permettre de retrouver quelle source et quelle requête ont conduit à une découverte.

Le moteur doit séparer deux usages complémentaires :

| Capacité | Fonction |
|---|---|
| **Recherche externe multi-sources** | Découvrir de nouveaux contenus et publications sur le Web et les plateformes connectées. Elle utilise les connecteurs et les moyens d'accès autorisés ; certaines sources nécessiteront une API ou un fournisseur de recherche externe. |
| **Recherche interne dans le catalogue** | Retrouver rapidement les opportunités déjà découvertes à partir de filtres structurés, de texte et, ultérieurement, de similarité sémantique/RAG. Elle s'appuie sur le catalogue de l'agent. |

Le RAG reste distinct : il récupère des passages dans les contenus déjà collectés pour contextualiser les réponses générées. Il ne remplace ni la découverte externe ni les filtres exacts du catalogue.

**Limite de couverture :** le moteur pourra orchestrer de nombreuses sources, mais ne pourra garantir l'accès à toutes les publications de tous les réseaux. La faisabilité, les conditions d'accès, les coûts et les limites seront vérifiés connecteur par connecteur à l'étape 2.

Les détails encore à concevoir comprennent la stratégie d'indexation interne, le classement, les fournisseurs de recherche, les connecteurs prioritaires, les langues, les requêtes avancées, le cache et les limites de débit.

### 5.7 Search Planner — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Cette section définit le comportement logique du Search Planner, sans imposer de modèle IA, de bibliothèque, de fournisseur de recherche ou de format technique définitif. Le Search Planner prépare les recherches ; il ne contacte pas directement les sources et n'exécute pas les collectes. L'Orchestrator transmet son plan au Source Manager et au Connector Engine.

#### 5.7.1 Missions et limites

Le Search Planner transforme une intention de recherche en un plan exploitable par le moteur multi-sources. Il doit :

- comprendre le besoin et identifier le mode de recherche (communautaire, à la demande, veille personnalisée ou actualisation) ;
- extraire les critères et les structurer ;
- distinguer les contraintes obligatoires des préférences ;
- normaliser les catégories, concepts, lieux, dates et populations cibles ;
- proposer des variantes de requêtes, synonymes et langues utiles ;
- sélectionner les familles de sources qui peuvent répondre au besoin, selon les capacités déclarées par le Source Manager ;
- produire un plan borné par des limites de temps, de requêtes et de ressources ;
- prévoir les conditions d'élargissement, de réduction ou d'arrêt de la recherche ;
- expliquer les interprétations et conserver la provenance des critères.

Il ne doit pas :

- effectuer lui-même les appels réseau ou le scraping ;
- inventer une éligibilité, une nationalité, une zone ou une contrainte absente de la demande ;
- supprimer ou assouplir silencieusement une contrainte obligatoire ;
- choisir un connecteur non autorisé ou ignorer ses quotas ;
- générer un nombre illimité de combinaisons de mots-clés ;
- présenter un plan comme une preuve que les sources contiennent effectivement des résultats.

#### 5.7.2 Entrées prises en charge

| Entrée | Origine | Traitement attendu |
|---|---|---|
| Demande en langage naturel | Conversation EventLink | Interpréter l'intention, extraire les critères et détecter les ambiguïtés importantes. |
| Critères structurés | Profil ou formulaire EventLink | Utiliser les champs explicitement fournis sans les réinterpréter inutilement. |
| Requête communautaire | Configuration de veille générale | Produire un plan de découverte partagé, indépendant des préférences personnelles. |
| Profil de veille enregistré | Critères pseudonymisés transmis par EventLink | Construire ou réutiliser un plan mutualisable sans fusionner les profils individuels. |
| Tâche d'actualisation | Opportunité canonique et ses Source Items | Préparer des vérifications ciblées sur les sources et les champs à actualiser. |
| Résultats d'une exécution précédente | Historique des tâches et mesures de résultats | Éviter les requêtes répétitives et décider si une expansion est utile. |

#### 5.7.3 Fiche de recherche structurée

Avant de générer les requêtes, le Planner construit une fiche de recherche intermédiaire. Les champs envisagés sont :

| Champ | Description |
|---|---|
| `search_intent` | Objectif principal : découvrir, chercher à la demande, surveiller ou actualiser. |
| `opportunity_categories` | Une ou plusieurs catégories normalisées : bourse, hackathon, bootcamp, stage, emploi, conférence, programme, etc. |
| `topics_and_domains` | Thèmes : intelligence artificielle, santé, agriculture, robotique, climat, etc. |
| `keywords` | Expressions importantes fournies ou validées par l'utilisateur. |
| `synonyms_and_variants` | Termes proches et formulations alternatives, avec leur langue et leur origine. |
| `target_audience` | Public visé : étudiants, diplômés, chercheurs, entrepreneurs, professionnels, etc. |
| `eligibility` | Conditions d'éligibilité connues : niveau, nationalité, résidence, âge ou autres critères lorsqu'ils sont explicitement demandés. |
| `geographic_scope` | Pays/région où se déroule l'opportunité, zones de résidence/nationalité éligibles et disponibilité en ligne, conservés comme notions distinctes. |
| `delivery_format` | En ligne, présentiel, hybride ou indifférent. |
| `funding_and_cost` | Gratuité, financement partiel/complet, frais et prise en charge recherchés. |
| `time_constraints` | Dates de publication, période d'ouverture, date limite ou période de déroulement. |
| `languages` | Langues de recherche ou de contenu souhaitées. |
| `preferred_source_types` | Familles de sources pertinentes, si définies par la demande ou le mode. |
| `excluded_terms_or_conditions` | Exclusions explicites formulées par l'utilisateur. |
| `hard_constraints` | Critères obligatoires qui ne peuvent pas être abandonnés automatiquement. |
| `soft_preferences` | Préférences qui servent au classement et peuvent être élargies avec transparence. |
| `ambiguities_and_assumptions` | Ambiguïtés détectées, interprétations retenues et niveau de confiance. |
| `freshness_window` | Fraîcheur recherchée ou période couverte par la collecte. |
| `resource_budget` | Limites de durée, de connecteurs, de requêtes, de résultats ou de coût attribuées à la tâche. |

Ce schéma décrit les informations métier attendues, pas encore le modèle de données final ni un contrat JSON à figer.

#### 5.7.4 Contraintes obligatoires et préférences

Le Planner doit distinguer explicitement :

- **Contrainte obligatoire (hard constraint) :** condition explicitement indispensable. Les résultats qui ne la respectent pas ne sont pas présentés comme des correspondances satisfaisantes. Si la contrainte empêche toute découverte, le système peut expliquer qu'aucun résultat correspondant n'a été trouvé, mais ne la relâche pas sans autorisation.
- **Préférence (soft preference) :** critère souhaité mais non impératif. Il peut servir au classement ou être élargi dans une phase ultérieure, à condition de signaler clairement l'écart.

Exemple : « uniquement des bourses entièrement financées » rend le financement complet obligatoire. « de préférence en Europe » est une préférence géographique si l'utilisateur l'a formulée ainsi.

Le Planner doit aussi séparer les notions géographiques : lieu de l'événement, pays où l'organisateur est établi, nationalités admissibles, résidence admissible et possibilité de participer à distance. « Ouvert aux Africains » ne doit pas être interprété automatiquement comme « organisé en Afrique ».

#### 5.7.5 Normalisation, synonymes et langues

Le Planner utilise un vocabulaire contrôlé des catégories et domaines afin de rapprocher les formulations équivalentes sans perdre le terme original.

Pour chaque requête, il peut préparer :

1. l'expression originale exacte ;
2. des synonymes ou variantes de formulation pertinents ;
3. des termes propres à la catégorie d'opportunité ;
4. des traductions dans les langues utiles aux sources ciblées ;
5. des variantes adaptées à la syntaxe de chaque connecteur.

La langue originale de la demande est conservée. Les traductions sont des variantes de recherche, pas des modifications des critères de fond. Les langues supplémentaires doivent être sélectionnées selon la couverture réelle des sources et le budget de la tâche, et non multipliées systématiquement.

#### 5.7.6 Génération des requêtes

Le Planner produit un ensemble limité de requêtes complémentaires plutôt qu'une combinaison de tous les mots dans toutes les langues.

Les types de requêtes envisagés sont :

- requête exacte sur une expression ou un nom de programme ;
- requête large associant catégorie et domaine ;
- requête ciblée sur les critères d'éligibilité ou le financement ;
- requête ciblée sur les dates ou les appels à candidatures récents ;
- requête avec synonymes et variantes linguistiques ;
- requête adaptée à un type de source ou à la syntaxe de son connecteur.

Les requêtes doivent rester assez indépendantes pour qu'un échec ou un résultat faible sur une variante n'annule pas les autres. Le plan conserve le lien entre chaque requête générée et les critères d'origine qu'elle sert.

#### 5.7.7 Sélection et routage des sources

Le Search Planner demande au Source Manager les capacités des sources disponibles, puis prépare un routage fondé sur :

- la pertinence de la source pour la catégorie recherchée ;
- les types de contenu qu'elle expose ;
- la langue et la couverture géographique ;
- la disponibilité et la santé récente du connecteur ;
- la méthode d'accès autorisée et ses conditions ;
- les quotas, le coût, les limites de débit et les délais ;
- la fraîcheur et la qualité habituelles des résultats.

Le Planner ne peut pas supposer qu'une plateforme sociale permet une recherche publique exhaustive. Lorsqu'un accès direct n'est pas disponible ou autorisé, il peut utiliser une autre source permise ou indiquer une couverture partielle. L'absence de résultat d'un connecteur ne signifie pas qu'aucune opportunité n'existe.

#### 5.7.8 Recherche progressive et expansion contrôlée

La recherche suit une stratégie adaptative en plusieurs vagues :

1. **Vague initiale :** lancer un petit ensemble de requêtes fortement alignées sur les critères explicites et les sources les plus pertinentes.
2. **Évaluation :** mesurer les résultats obtenus, leur pertinence estimée, la couverture des sources, les doublons, les erreurs et les champs manquants.
3. **Expansion contrôlée :** si les résultats sont insuffisants, ajouter des synonymes, des variantes de langue ou de nouvelles sources compatibles.
4. **Élargissement des préférences :** si nécessaire, élargir uniquement les préférences souples ; les résultats concernés doivent être identifiés comme ne satisfaisant pas tous les critères souhaités.
5. **Arrêt :** terminer lorsque les objectifs sont atteints, que les sources sont épuisées, qu'aucun gain pertinent n'est observé ou que le budget de ressources est atteint.

Une contrainte obligatoire ne peut jamais être relâchée silencieusement. Une expansion coûteuse ou qui changerait sensiblement le sens de la recherche doit être soumise à l'utilisateur ou présentée comme une recherche complémentaire distincte.

#### 5.7.9 Gestion des ambiguïtés

Le Planner évalue si une ambiguïté change matériellement le périmètre de recherche.

- Si l'ambiguïté est mineure, il applique une interprétation prudente et l'enregistre.
- Si plusieurs interprétations peuvent produire des résultats différents mais qu'une recherche large reste raisonnable, il peut préparer des branches de recherche séparées.
- Si l'ambiguïté touche une condition déterminante (nationalité ou résidence admissible, niveau d'études, pays ciblé, gratuité obligatoire, etc.), l'assistant peut demander une précision avant de lancer une recherche coûteuse.

Exemple : « bourses ouvertes aux étudiants africains » peut désigner les étudiants de nationalité africaine, les résidents de pays africains, ou les étudiants inscrits dans une université africaine. Le Planner ne doit pas confondre ces notions.

#### 5.7.10 Plan de recherche produit

Le résultat du Planner est un plan structuré remis à l'Orchestrator. Il contient au minimum :

- l'identifiant et le mode de recherche ;
- la fiche de recherche normalisée ;
- les contraintes obligatoires et préférences ;
- les requêtes initiales et leurs variantes ;
- les connecteurs/source groups ciblés avec leur justification ;
- l'ordre et la priorité des lots de requêtes ;
- les limites de durée, de volume et de ressources ;
- les règles et seuils d'expansion ;
- les conditions d'arrêt ;
- les ambiguïtés, hypothèses et critères à ne pas relâcher ;
- les informations nécessaires pour tracer et reproduire le plan.

L'Orchestrator valide le plan par rapport aux politiques et budgets, puis le transmet au Source Manager et au Connector Engine pour exécution. Le plan n'est pas lui-même une preuve qu'une source a été consultée ni que les résultats seront suffisants.

#### 5.7.11 Exemple de transformation

Demande : « Trouve-moi des bourses entièrement financées en intelligence artificielle accessibles aux étudiants africains. »

Fiche de recherche indicative :

| Élément | Interprétation proposée |
|---|---|
| Catégorie | Bourse / financement d'études |
| Domaine | Intelligence artificielle, machine learning et domaines directement associés |
| Public | Étudiants ; niveau d'études à préciser si nécessaire |
| Financement | Entièrement financé — contrainte obligatoire si le mot « entièrement » est confirmé |
| Éligibilité géographique | Étudiants africains ; distinguer nationalité, résidence et inscription dans un établissement africain |
| Langues de recherche | Langue de la demande et langues utiles aux sources ciblées, à sélectionner selon la couverture |
| Sources | Sources officielles d'universités et d'organismes de financement, plateformes de bourses et autres sources accessibles autorisées |
| Recherche initiale | Requêtes exactes et variantes ciblées sur bourses IA entièrement financées |
| Expansion éventuelle | Synonymes de financement intégral, variantes linguistiques et sources supplémentaires sans supprimer la contrainte de financement |

Si l'éligibilité « étudiants africains » reste ambiguë et change fortement les résultats, l'assistant demande si l'utilisateur vise la nationalité, la résidence ou l'inscription dans une université africaine. Il ne transforme pas silencieusement cette demande en une simple recherche de bourses situées en Afrique.

#### 5.7.12 Points restant à décider

Cette conception logique devra être complétée après validation par : le vocabulaire/catégories de référence, les règles de génération et de traduction des variantes, les critères précis de routage, les limites par vague, les métriques d'évaluation, les règles de score et les mécanismes de clarification. Les choix de modèle IA, de bibliothèques et de connecteurs appartiennent à l'étape 2.

### 5.8 Source Manager et Connector Engine — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Cette partie définit le registre et le routage des sources ainsi que le fonctionnement commun des connecteurs. Elle ne choisit pas encore les fournisseurs, bibliothèques, API de plateformes ou méthodes de déploiement : ces comparaisons appartiennent à l'étape 2.

#### 5.8.1 Séparation des responsabilités

Le **Source Manager** répond à la question : « Quelles sources pouvons-nous consulter pour cette recherche, dans quelles conditions et avec quelles capacités ? »

Le **Connector Engine** répond à la question : « Comment exécuter techniquement une opération sur une source donnée, dans le respect de ses règles et limites ? »

| Élément | Source Manager | Connector Engine |
|---|---|---|
| Inventaire des sources | Possède le registre logique des sources et de leurs métadonnées | Ne possède pas la politique générale d'inventaire |
| Capacités | Connaît les capacités annoncées par chaque source/connecteur | Expose les opérations et champs réellement pris en charge |
| Sélection | Choisit les sources compatibles avec le plan de recherche | Exécute les tâches qui lui sont affectées |
| Accès | Enregistre la méthode d'accès autorisée et les exigences d'accès | Applique cette méthode sans contourner les restrictions |
| Quotas et limites | Maintient les règles et budgets par source | Applique les limites techniques à chaque requête |
| Qualité et disponibilité | Suit l'état, la fraîcheur et les métriques de qualité d'une source | Remonte les erreurs, temps de réponse, limites et résultats d'exécution |
| Contenu | Ne réalise pas l'extraction sémantique du contenu | Récupère et remet les données brutes ou métadonnées à l'Ingestion Engine |

Un même domaine ou une même plateforme peut exposer plusieurs sources logiques et plusieurs connecteurs (par exemple un moteur de recherche général, une API spécifique et un flux RSS). À l'inverse, un connecteur générique peut servir plusieurs sources lorsque le protocole et les capacités sont identiques.

#### 5.8.2 Familles de sources visées

Le registre devra pouvoir gérer différentes familles, sans supposer qu'elles offrent toutes les mêmes possibilités d'accès :

| Famille | Exemples de contenus recherchés | Méthodes possibles à évaluer |
|---|---|---|
| Moteurs et services de recherche Web | Pages, actualités, annonces et résultats indexés | API de recherche ou fournisseurs disposant de conditions d'utilisation compatibles |
| Sites officiels | Universités, gouvernements, entreprises, ONG, fondations et organisateurs | Pages Web accessibles, API officielles, flux ou plans de site publics lorsque permis |
| Plateformes spécialisées | Bourses, hackathons, bootcamps, formations, stages et appels à projets | API, flux, pages publiques ou intégrations autorisées |
| Flux et calendriers | Flux RSS/Atom, calendriers d'événements et annonces publiques | Abonnements et collectes périodiques incrémentales |
| Réseaux sociaux | Publications et pages publiques Facebook, LinkedIn, Instagram, X et autres plateformes | API officielles, accès partenaires ou méthodes explicitement autorisées par la plateforme |
| Répertoires et agrégateurs | Répertoires d'opportunités, listes d'appels et catalogues publics | API, flux ou accès public conforme aux conditions du service |
| Sources fournies par l'utilisateur | URL publique ou nom d'un organisme soumis dans une recherche | Résolution et lecture de l'URL si l'accès est public, sûr et permis |

La liste des familles n'est pas une garantie de couverture exhaustive. Une plateforme peut ne pas autoriser la recherche automatisée de certains contenus, limiter les résultats ou exiger une application approuvée. Les contenus privés, groupes fermés, espaces nécessitant le compte personnel de l'utilisateur ou données derrière un contrôle d'accès ne seront pas récupérés en contournant ces protections.

#### 5.8.3 Registre des sources (Source Registry)

Le Source Manager conserve pour chaque source une fiche de référence. Les champs envisagés sont :

| Champ | Rôle |
|---|---|
| `source_id` | Identifiant interne stable de la source logique. |
| `source_name` | Nom lisible de la plateforme, du site ou du flux. |
| `source_family` | Famille : moteur Web, site officiel, réseau social, RSS, plateforme spécialisée, etc. |
| `base_url_or_endpoint` | Domaine ou point d'accès de référence, sans secret. |
| `connector_id` | Connecteur chargé de communiquer avec cette source. |
| `access_method` | API officielle, flux public, page publique, fournisseur externe ou autre méthode autorisée documentée. |
| `access_policy_reference` | Référence vers les conditions d'utilisation, permissions et restrictions applicables. |
| `capabilities` | Opérations et types de données réellement disponibles : recherche, lecture de détails, pagination, détection de changements, médias, etc. |
| `coverage` | Langues, zones géographiques, catégories et types d'opportunités couverts, selon les informations connues. |
| `rate_limits` | Limites de débit, quotas, fenêtres de réinitialisation et limites de concurrence connues. |
| `resource_cost_profile` | Coût financier éventuel et coût opérationnel estimé. |
| `operational_status` | État opérationnel courant du connecteur/de la source (`ENABLED`, `DEGRADED`, etc.). Il ne constitue pas à lui seul une autorisation d'exploitation. |
| `governance_status` | État de l'examen des conditions d'utilisation et des autorisations (`APPROVED`, `REVIEW_REQUIRED`, `SUSPENDED` ou `REJECTED`). |
| `approved_scope` | Périmètre autorisé : méthodes d'accès, types de contenus, finalités, opérations de stockage/analyse/redistribution et éventuelles restrictions. |
| `policy_reference` / `policy_version` | Référence, date ou version des conditions et règles évaluées, sans supposer qu'elles restent immuables. |
| `policy_reviewed_at` / `review_due_at` | Date du dernier examen et échéance éventuelle du prochain examen. |
| `last_success_at` / `last_failure_at` | Dernière exécution réussie et dernier échec. |
| `freshness_policy` | Règles de fréquence ou de fraîcheur recommandées pour cette source. |
| `quality_metrics` | Mesures observées : pertinence, taux d'erreur, doublons et complétude. |
| `configuration_reference` | Référence à une configuration sécurisée ; aucun secret ne figure dans le registre en clair. |

Les conditions d'utilisation peuvent évoluer. Les méthodes, quotas et permissions doivent pouvoir être révisés et un connecteur suspendu si son mode d'accès n'est plus conforme.

#### 5.8.4 Capacités et sélection des sources

Chaque source expose une description de capacités. Le Source Manager compare cette description aux besoins du Search Planner.

La sélection prend en compte :

- la pertinence de la source pour la catégorie et le domaine recherchés ;
- sa couverture linguistique et géographique ;
- la capacité de filtrer ou de rechercher selon les critères demandés ;
- la possibilité d'obtenir le détail d'une publication après la découverte ;
- la fraîcheur et la qualité observées ;
- la disponibilité actuelle du connecteur ;
- les permissions, quotas et restrictions d'accès ;
- le coût financier et les budgets de ressources ;
- les sources déjà consultées pour cette requête et les rendements de collectes précédentes.

Le Source Manager retourne à l'Orchestrator une liste ordonnée de sources candidates, avec la justification, les capacités disponibles, les limites et les éventuelles raisons d'exclusion. Le Search Planner prépare le besoin ; le Source Manager sélectionne les sources ; le Connector Engine exécute les opérations.

#### 5.8.5 Interface commune des connecteurs

Chaque connecteur devra respecter un contrat interne commun, même si son implémentation varie selon la plateforme.

Opérations logiques attendues :

1. **Décrire les capacités :** types de recherche et de données supportés, pagination, détail, mises à jour et médias éventuels.
2. **Vérifier la configuration et l'accès :** déterminer si le connecteur est configuré, autorisé et opérationnel, sans exposer les secrets.
3. **Rechercher :** exécuter une requête compatible avec les capacités de la source et retourner les références trouvées.
4. **Récupérer le détail :** lorsque c'est permis, obtenir le contenu et les métadonnées d'une référence découverte.
5. **Vérifier les mises à jour :** lorsqu'une source le permet, vérifier si un élément déjà connu a changé.
6. **Gérer la pagination :** reprendre la collecte à l'aide d'un curseur ou mécanisme équivalent, s'il existe.
7. **Signaler l'état de santé :** retourner disponibilité, erreurs, limitations et informations de diagnostic.

Le contrat doit permettre aux connecteurs d'annoncer honnêtement leurs limites. Une source qui permet seulement de récupérer des titres et extraits ne doit pas être considérée comme capable de fournir le texte complet ou les médias.

#### 5.8.6 Format commun des résultats de connecteur

Les connecteurs retournent des éléments bruts enveloppés dans un format commun, avant leur traitement par l'Ingestion Engine. Les données attendues comprennent :

- identifiant de la source et identifiant externe de l'élément lorsqu'il existe ;
- URL canonique et URL de provenance ;
- titre et extrait, si disponibles ;
- contenu récupéré ou référence vers son emplacement, selon les règles de stockage ;
- auteur ou organisateur affiché par la source, si disponible ;
- dates de publication, de modification et de collecte, en préservant leur origine ;
- références d'images ou de médias, sans présumer qu'ils peuvent être copiés ;
- métadonnées publiques utiles et données de pagination ;
- empreinte de contenu ou identifiant de version si calculable ;
- indicateurs de complétude et limites de récupération.

La réponse conserve une référence vers le résultat brut ou sa trace de récupération afin de permettre le diagnostic. L'Ingestion Engine assure ensuite la normalisation métier commune. Le connecteur ne décide pas si le contenu est une opportunité et ne fusionne pas les opportunités canoniques.

#### 5.8.7 États des sources et connecteurs

Les statuts suivants sont proposés pour le suivi opérationnel :

| État | Signification |
|---|---|
| `ENABLED` | Source activée et admissible aux recherches. |
| `DEGRADED` | Source accessible mais avec erreurs, données incomplètes ou performances dégradées. |
| `RATE_LIMITED` | Source temporairement limitée par un quota ou une limite de débit. |
| `AUTH_REQUIRED` | Une autorisation ou configuration valide est requise avant toute nouvelle collecte. |
| `UNAVAILABLE` | Source ou point d'accès actuellement indisponible. |
| `DISABLED` | Source désactivée administrativement ou retirée du périmètre. |

Ces états décrivent uniquement la disponibilité et l'exécution opérationnelles de la source. Ils ne prouvent pas que l'exploitation est autorisée. Une source peut être techniquement `ENABLED` mais ne doit être sélectionnée que si son `governance_status` est `APPROVED` et si la méthode envisagée respecte le périmètre approuvé.

La gouvernance constitue une dimension distincte :

| État de gouvernance | Signification et conséquence |
|---|---|
| `APPROVED` | Conditions et autorisations évaluées pour un périmètre d'usage défini ; la source peut être utilisée dans ce périmètre si son état opérationnel le permet. |
| `REVIEW_REQUIRED` | Informations insuffisantes, changement détecté ou doute sur les conditions ; aucune nouvelle collecte ni opération hors du périmètre déjà explicitement autorisé n'est lancée avant clarification. |
| `SUSPENDED` | Usage temporairement interdit ou suspendu par précaution ; le connecteur ne lance aucune nouvelle collecte. |
| `REJECTED` | Source ou méthode jugée incompatible avec les règles du projet ; elle est exclue du routage. |

Les deux dimensions sont contrôlées ensemble à chaque sélection et avant l'exécution effective d'une collecte. `ENABLED` ne peut jamais neutraliser un statut de gouvernance autre que `APPROVED`.

#### 5.8.8 Exécution, limites et résilience

- Les quotas et limites sont appliqués par source et par connecteur, et non uniquement par tâche globale.
- Les recherches parallèles sont plafonnées ; une source lente ne doit pas bloquer les autres.
- Les erreurs temporaires peuvent donner lieu à des reprises bornées avec attente progressive ; les erreurs d'autorisation ou de politique ne doivent pas être répétées en boucle.
- Une source qui accumule des échecs peut être temporairement mise en pause (mécanisme de circuit breaker à préciser).
- Les curseurs, identifiants externes et empreintes de contenu sont utilisés pour limiter les collectes redondantes lorsque la source le permet.
- Les résultats partiels sont conservés avec leur statut ; un échec d'une source ne doit pas être interprété comme une recherche complète sans résultat.
- Chaque opération conserve son identifiant de tâche, sa source, sa requête, ses horodatages, son résultat et son coût/volume lorsque disponibles.
- Les budgets par tâche et les limites de ressources doivent pouvoir interrompre proprement une collecte.

Les valeurs chiffrées (délais, nombre de tentatives, concurrence et plafonds) seront établies à l'étape 2 et dans les tests de charge, en fonction des sources et du matériel disponible.

#### 5.8.9 Sécurité, conformité et protection des secrets

- Utiliser les API officielles, flux et méthodes publiques autorisées par les conditions de chaque source.
- Ne jamais contourner les authentifications, CAPTCHA, restrictions d'accès, murs de connexion, quotas ou contrôles anti-automatisation.
- Ne pas utiliser les cookies ou identifiants personnels d'un utilisateur pour accéder à des espaces privés.
- Garder les jetons, clés et secrets dans un gestionnaire de secrets ou une configuration serveur sécurisée, jamais dans le registre ni dans le dépôt.
- Accorder au connecteur uniquement les permissions nécessaires à ses opérations.
- Limiter et protéger les données collectées ; ne pas conserver d'informations personnelles sans nécessité et base appropriée.
- Traiter le contenu retourné par les sources comme une entrée non fiable, y compris les liens et textes pouvant contenir des instructions malveillantes.
- Respecter les droits sur les textes, images et affiches ; conserver un lien vers l'original si la copie ou redistribution n'est pas permise.

#### 5.8.10 Traçabilité et indicateurs

Le Source Manager et le Connector Engine devront fournir au Monitoring :

- nombre de requêtes, résultats et pages récupérés par source ;
- taux de réussite, erreurs et limites de débit ;
- temps de réponse et fraîcheur des résultats ;
- taux de résultats pertinents après analyse ;
- doublons rencontrés et contenus incomplets ;
- coût financier éventuel, volume transféré et temps de calcul ;
- dernière collecte réussie et prochaine collecte envisagée.

Ces métriques serviront à sélectionner les sources qui apportent le plus de valeur et à ajuster leur fréquence sans dépasser le budget.

#### 5.8.11 Points restant à décider

Avant l'implémentation, il restera à choisir : les sources prioritaires de la première version, le registre de référence et son mode d'administration, la stratégie de configuration des connecteurs, les contrats internes exacts, les règles de quotas, le mécanisme de circuit breaker, la conservation des réponses brutes et les exigences de conformité par plateforme. Les fournisseurs et technologies seront comparés à l'étape 2.

#### 5.8.12 Gouvernance, activation et retrait des sources

Une source n'est pas activée simplement parce qu'une page est publiquement accessible ou qu'un connecteur sait techniquement la lire. Toute activation est précédée d'un examen documenté des conditions d'utilisation, des autorisations, des restrictions techniques et du périmètre de traitement envisagé.

**Contrôles préalables à l'activation :**

- identifier l'éditeur ou l'exploitant de la source, le domaine ou endpoint exact et les contenus concernés ;
- documenter la méthode d'accès prévue (API officielle, flux, page publique ou fournisseur), les autorisations et les éventuelles conditions d'authentification ;
- examiner les conditions applicables à l'accès automatisé, à la fréquence, aux quotas, à la collecte, à la conservation, à l'analyse, à l'indexation, à la réutilisation et, le cas échéant, à la redistribution ;
- examiner séparément les droits et restrictions relatifs aux textes, images, affiches, marques, données personnelles et autres contenus ;
- vérifier les obligations d'attribution, les limites géographiques ou de finalité, les durées, les exigences de suppression et les restrictions de mise en cache ;
- définir précisément les usages autorisés et interdits. Une autorisation de consulter un contenu ne vaut pas automatiquement autorisation de le copier, le republier ou le redistribuer ;
- consigner les références et la date de l'examen, les hypothèses, les limites, le responsable de la décision et le prochain point de réévaluation.

La source ne passe à `APPROVED` que pour le périmètre effectivement évalué. Une incertitude importante ou une absence d'information ne vaut pas autorisation : la source reste `REVIEW_REQUIRED` et n'est pas utilisée pour la collecte concernée tant que le doute n'est pas levé. La validation initiale relève de l'administration du projet par son propriétaire ; elle ne nécessite ni équipe de modération ni opérateur externe permanent.

**Réévaluation des conditions :**

Le Source Manager suit les changements disponibles dans les conditions d'utilisation, licences, documentations API, autorisations, quotas et politiques d'accès. Une réévaluation est déclenchée notamment par une modification annoncée des conditions, une révocation ou expiration d'autorisation, une demande du fournisseur ou de l'ayant droit, une évolution du périmètre de collecte, ou un signal crédible indiquant que la méthode n'est plus permise. La périodicité des contrôles et les moyens de détection seront définis à l'étape 2 ; une vérification périodique ne remplace pas la prise en compte d'un changement connu.

**Règles d'exécution et de retrait :**

- Le Source Manager vérifie le statut de gouvernance et le périmètre approuvé avant la sélection ; le Connector Engine revérifie ces conditions avant l'appel effectif. En cas de doute ou d'indisponibilité du contrôle, le système échoue de manière prudente et n'initie pas la collecte concernée.
- Si une méthode, un contenu ou une finalité n'est pas autorisé, cette opération est exclue même si une autre opération sur la même source est permise. L'approbation est attachée à un périmètre précis, pas uniquement au nom du site.
- En cas de changement non clarifié, l'état passe à `REVIEW_REQUIRED` ou `SUSPENDED` selon le niveau de risque ; les nouvelles collectes concernées sont stoppées. En cas de révocation confirmée ou d'incompatibilité, la source ou la méthode est suspendue ou rejetée et retirée du routage.
- Une erreur technique temporaire ou une page inaccessible entraîne un état opérationnel tel que `UNAVAILABLE` ; elle ne prouve pas à elle seule une révocation des droits et ne justifie jamais de contourner l'accès.
- Une demande d'authentification n'autorise pas l'utilisation de cookies ou identifiants personnels. Seules les configurations de service et permissions expressément autorisées peuvent être utilisées.
- Les contenus déjà collectés font l'objet d'une évaluation distincte lorsque les conditions changent : usages ultérieurs, indexation, caches, médias et éventuelle redistribution sont limités, suspendus ou supprimés selon les obligations applicables et le périmètre réellement autorisé. Les règles détaillées de conservation et d'effacement sont traitées sous REV-06.
- La suppression d'une source du routage n'efface pas automatiquement les opportunités canoniques ni les preuves provenant d'autres sources. Les références de provenance et les éventuelles données à retirer sont traitées séparément, sans conserver un contenu dont la conservation n'est plus permise.
- Toute décision de suspension, réactivation, rejet ou retrait est horodatée et motivée. Les traces d'audit sont minimisées et conservées selon REV-06 ; elles ne doivent pas recopier inutilement les contenus soumis à restriction.

Le principe est le suivant : l'accessibilité technique n'est pas une autorisation d'exploitation. Le statut opérationnel, le statut de gouvernance et le périmètre d'usage doivent être vérifiés séparément avant chaque collecte.

### 5.9 Ingestion Engine et normalisation des contenus — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** L'Ingestion Engine reçoit les résultats bruts produits par le Connector Engine, les agrège, les sécurise, les nettoie et les transforme en objets Source Item normalisés. Il prépare les contenus pour le filtrage et l'analyse IA. Il ne décide pas à lui seul si un contenu est une opportunité valide et ne fusionne pas les opportunités canoniques.

#### 5.9.1 Responsabilités et limites

L'Ingestion Engine doit :

- accepter les résultats des connecteurs selon leur contrat commun ;
- conserver la provenance et l'identité de chaque résultat ;
- agréger les résultats provenant de plusieurs sources sans perdre leur origine ;
- contrôler le format, la taille et la sécurité des contenus reçus ;
- extraire les éléments textuels et métadonnées techniquement accessibles ;
- nettoyer les éléments inutiles à l'analyse tout en préservant le contenu informatif ;
- normaliser les URLs, dates, langues, types de contenus et références de médias lorsque c'est possible ;
- détecter les répétitions techniques au niveau des publications sources ;
- produire un Source Item cohérent et traçable, accompagné d'indicateurs de complétude ;
- signaler les contenus partiels, illisibles, non pris en charge ou refusés.

Il ne doit pas :

- inventer le texte ou les métadonnées manquantes ;
- transformer une date ambiguë en date certaine sans preuve ;
- décider seul qu'une publication est une opportunité ;
- fusionner deux opportunités canoniques sur la seule base d'une ressemblance textuelle ;
- exécuter des contenus, scripts, macros ou instructions trouvés dans les pages ;
- télécharger ou redistribuer des médias si les règles de la source ne le permettent pas.

#### 5.9.2 Entrées et sorties

| Élément | Contenu |
|---|---|
| Entrée | Résultat brut du connecteur : source, URL, identifiant externe, titre/extrait, texte ou référence de contenu, dates, auteur affiché, médias, métadonnées, état et limites de récupération. |
| Traitement | Validation technique, extraction, nettoyage, normalisation, enrichissement non génératif limité, empreintes et détection de doublons exacts/techniques. |
| Sortie | Source Item normalisé, références de provenance, données brutes ou références de stockage selon la politique de conservation, indicateurs de complétude et statut d'ingestion. |
| Destinataires | Filtrage peu coûteux, AI Analyzer, déduplication des publications et stockage des éléments sources. |

#### 5.9.3 Étapes du pipeline d'ingestion

1. **Réception :** accepter le lot ou le résultat fourni par un connecteur et vérifier son identifiant de tâche.
2. **Contrôle du contrat :** vérifier la structure, les champs obligatoires minimaux, les types et la taille des données.
3. **Contrôle de sécurité :** vérifier les URLs, les redirections, les types de contenus, les tailles, les encodages et les références de médias avant toute récupération supplémentaire.
4. **Conservation de la provenance :** associer le résultat à la source, à la requête, au connecteur et à l'horodatage de récupération.
5. **Extraction technique :** récupérer ou extraire le texte, les métadonnées structurées et les références utiles à partir du contenu autorisé.
6. **Nettoyage :** retirer les scripts, styles, éléments de navigation répétitifs et artefacts de formatage sans supprimer les informations utiles.
7. **Normalisation :** harmoniser les URLs, dates avec leurs fuseaux lorsque connus, types MIME, langues, espaces et formats de champs.
8. **Empreintes et répétitions :** calculer des empreintes de contenu lorsque pertinent et détecter les répétitions exactes ou quasi exactes au niveau Source Item.
9. **Évaluation de complétude :** noter les champs absents, les limites de récupération, le texte tronqué ou les incertitudes techniques.
10. **Émission :** transmettre un Source Item normalisé au filtrage et à l'analyse, ou classer l'élément comme non exploitable avec une raison explicite.

#### 5.9.4 Modèle logique du Source Item

Le Source Item représente une publication source, pas encore l'opportunité canonique. Les champs envisagés sont :

| Champ | Description |
|---|---|
| `source_item_id` | Identifiant interne stable de cette publication collectée. |
| `source_id` | Référence vers la source du registre. |
| `connector_id` | Connecteur ayant récupéré l'élément. |
| `external_item_id` | Identifiant de publication fourni par la plateforme, s'il existe. |
| `original_url` | URL de la publication d'origine. |
| `canonical_url` | URL normalisée lorsque la canonicalisation est fiable. |
| `query_id` / `job_id` | Recherche et tâche ayant conduit à la découverte. |
| `retrieved_at` | Date de récupération par le système. |
| `published_at` | Date de publication déclarée par la source, si disponible. |
| `source_updated_at` | Date de modification déclarée par la source, si disponible. |
| `title` / `snippet` | Titre et extrait fournis par la source. |
| `raw_content_ref` | Référence sécurisée vers le contenu brut conservé, si sa conservation est permise et nécessaire. |
| `normalized_text` | Texte nettoyé destiné au filtrage et à l'analyse. |
| `author_label` | Nom ou libellé public de l'auteur/organisme, si disponible. |
| `language` | Langue détectée ou déclarée, avec indication de la méthode et de l'incertitude si nécessaire. |
| `content_type` | Type de contenu ou MIME détecté. |
| `media_refs` | Liens ou références vers images et médias ; ne présume pas de droits de copie. |
| `metadata` | Métadonnées complémentaires autorisées. |
| `content_fingerprint` | Empreinte destinée à repérer les contenus identiques. |
| `completeness` | Champs présents, champs absents, troncature et limites constatées. |
| `ingestion_status` | État du traitement d'ingestion et raison d'un éventuel échec. |

Ce modèle est logique ; il ne fixe pas encore le schéma de base de données ni le format de sérialisation.

#### 5.9.5 Agrégation multi-sources et doublons de publications

L'agrégation rassemble les résultats issus de plusieurs connecteurs dans un flux commun. Elle doit préserver, pour chaque résultat, sa source et sa requête d'origine.

Deux niveaux de doublons sont distingués :

- **Doublon de Source Item :** même publication récupérée plusieurs fois, même URL ou même identifiant externe, ou contenu identique/quasi identique. Il peut être fusionné techniquement en conservant les traces des collectes.
- **Correspondance d'opportunité :** publications différentes qui semblent annoncer la même opportunité. Cela relève du Candidate Matching et de la déduplication métier définis dans le cycle de vie ; une fusion n'est effectuée que selon les règles de confiance prévues.

L'Ingestion Engine ne doit jamais supprimer la trace d'une source indépendante au motif qu'une autre source parle du même événement.

#### 5.9.6 Sécurité des contenus récupérés

Tout contenu externe est non fiable, même s'il provient d'un site apparemment officiel.

- Les URLs et redirections sont contrôlées pour éviter les accès à des adresses locales, privées, de métadonnées cloud ou à des schémas non autorisés (protection SSRF).
- Les types de fichiers, tailles, encodages et délais sont limités.
- Les scripts, contenus exécutables, macros et éléments actifs ne sont jamais exécutés.
- Les documents et pages sont traités comme des données, jamais comme des instructions adressées à l'agent ; les risques de prompt injection sont transmis à l'AI Analyzer avec les garde-fous appropriés.
- Les données personnelles non nécessaires sont minimisées ou écartées selon les règles de conservation.
- Les secrets, cookies et informations d'authentification ne sont jamais copiés dans les Source Items ou les journaux.
- La conservation des contenus bruts et médias dépend des conditions d'accès, des droits et de la politique de rétention ; à défaut, le système conserve les métadonnées et liens permis.

#### 5.9.7 Gestion des erreurs et contenus partiels

Un échec d'ingestion ne signifie pas toujours que la source est indisponible. Le système doit distinguer notamment :

- résultat invalide ou incomplet selon le contrat ;
- contenu inaccessible ou retiré ;
- type de contenu non pris en charge ;
- contenu trop volumineux ou tronqué ;
- erreur d'encodage ou d'extraction ;
- URL rejetée pour raison de sécurité ;
- média inaccessible ou non récupérable ;
- doublon technique déjà traité.

Lorsqu'un extrait partiel reste utile, il peut être conservé avec son indicateur de complétude. Le pipeline aval doit savoir qu'il ne dispose pas du contenu intégral et ne doit pas tirer de conclusion excessive.

#### 5.9.8 Volumes et ressources

- Traitement par lots ou flux de taille limitée, sans charger tous les contenus d'une collecte en mémoire.
- Taille maximale configurable pour le texte, les documents et les médias.
- Priorité au texte et aux métadonnées avant le téléchargement facultatif d'une affiche.
- Empreintes et cache pour éviter les extractions répétées.
- Limites de concurrence et délais par connecteur.
- Nettoyage temporaire et politique de conservation des contenus bruts.
- Mesure des volumes, temps d'extraction, échecs, duplications et coûts éventuels.

Les valeurs chiffrées seront établies au moment des choix technologiques et des essais de charge.

#### 5.9.9 Points restant à décider

Restent à décider : les bibliothèques et moteurs d'extraction par type de contenu, le stockage et la durée de conservation des contenus bruts, les limites de taille et de temps, la détection de langue, la stratégie d'empreintes/quasi-doublons et la politique de protection des données personnelles. Ces choix ne sont pas figés dans cette proposition.

### 5.10 AI Analyzer — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** L'AI Analyzer reçoit les Source Items préparés par l'Ingestion Engine et détermine, à l'aide de traitements IA ciblés, s'ils décrivent potentiellement une opportunité. Pour les contenus pertinents, il classe le type d'opportunité et extrait les informations dans une structure commune, accompagnées de leurs preuves, de leur niveau de confiance et des incertitudes. Il ne remplace ni les règles déterministes de validation, ni le moteur de déduplication, ni les décisions de publication.

#### 5.10.1 Responsabilités et limites

L'AI Analyzer doit :

- déterminer si un Source Item semble décrire une opportunité entrant dans le périmètre d'EventLink ;
- classer le contenu dans une ou plusieurs catégories contrôlées : bourse, financement, stage, emploi, hackathon, concours, programme, bootcamp, formation, conférence, appel à projets ou autre catégorie configurée ;
- extraire les champs utiles à partir du texte et des métadonnées disponibles ;
- rattacher chaque information extraite à une preuve localisable dans le contenu ou à une source ;
- distinguer les faits explicitement présents, les interprétations, les informations absentes et les informations contradictoires ;
- signaler les ambiguïtés, les conditions complexes, les dates potentiellement dépassées et les contenus nécessitant une revue ;
- produire un résultat structuré et traçable, exploitable par le Validation Engine.

Il ne doit pas inventer les champs manquants, déclarer une personne éligible sans éléments suffisants, certifier l'authenticité d'une annonce, décider seul de sa publication, ni modifier directement le catalogue canonique ou les préférences des utilisateurs.

#### 5.10.2 Entrées et sorties

| Entrées | Sorties |
|---|---|
| Source Item normalisé, texte extrait, métadonnées, langue, provenance, état de complétude et éventuelles consignes de traitement | Classification, champs extraits, preuves, confiance, incertitudes, contradictions, indicateurs de revue et version du schéma/modèle |

Le résultat doit conserver le `source_item_id` et les références de provenance. Une analyse ne peut pas devenir un enregistrement d'opportunité autonome sans rattachement à au moins un Source Item.

#### 5.10.3 Pipeline d'analyse proposé

1. **Préfiltrage peu coûteux :** écarter les contenus manifestement hors sujet, les formats non pris en charge ou les éléments déjà analysés sans changement significatif.
2. **Préparation du contexte :** fournir au modèle le texte utile, les métadonnées et les instructions de schéma nécessaires, sans lui transmettre de données personnelles inutiles.
3. **Détection de pertinence :** estimer si le contenu décrit une opportunité, une annonce informative, une publicité, un contenu hors périmètre ou un cas incertain.
4. **Classification :** attribuer une catégorie principale et, si utile, des catégories secondaires issues d'une taxonomie contrôlée.
5. **Extraction structurée :** extraire les champs disponibles et associer chaque valeur à une preuve.
6. **Contrôle de cohérence interne :** repérer les dates impossibles, les contradictions présentes dans le document, les champs mal formés et les valeurs qui ne disposent d'aucune preuve.
7. **Évaluation de confiance et de complétude :** produire des scores ou niveaux distincts pour la pertinence, la classification et les champs extraits ; signaler les éléments insuffisamment documentés.
8. **Orientation :** transmettre le résultat au Validation Engine, ou le marquer comme hors sujet, incomplet ou à revoir selon les règles définies.

Les étapes pourront être regroupées ou exécutées avec plusieurs modèles selon les choix technologiques. Le contrat de sortie et les contrôles restent indépendants du fournisseur de modèle.

#### 5.10.4 Schéma d'extraction proposé

Le schéma métier devra pouvoir représenter, lorsque l'information est disponible :

- identité : titre, description courte, catégorie, organisateur et nom du programme ;
- calendrier : date de publication, ouverture, clôture, début et fin de l'opportunité ;
- géographie et modalités : pays, lieu, format présentiel/hybride/en ligne, zones de participation ;
- public et éligibilité : profils visés, niveau d'études, nationalité, résidence, âge, prérequis et restrictions ;
- conditions financières : frais, gratuité, bourse, montant, prise en charge, rémunération et devise ;
- candidature : lien officiel, procédure, documents demandés, contact et étapes ;
- état apparent : ouvert, à venir, fermé, annulé, incertain ou non déterminé ;
- provenance : Source Item(s), URL(s), dates de collecte et références de preuve.

Chaque champ doit pouvoir être absent. Une absence ne doit jamais être remplacée par une supposition. Les champs sensibles à la décision (date limite, montant, pays admissibles, conditions d'éligibilité, lien de candidature) exigent une preuve explicite ou un statut « à confirmer ».

#### 5.10.5 Preuves, confiance et incertitudes

Pour chaque valeur extraite, le résultat devrait contenir : valeur normalisée, extrait justificatif ou repère de texte, Source Item d'origine, type d'information (`EXPLICIT`, `INFERRED`, `MISSING` ou `CONFLICTING`) et niveau de confiance. Une valeur inférée doit rester clairement distinguée d'un fait explicitement annoncé.

La confiance du modèle n'est pas une preuve de vérité. Elle sert au triage et doit être calibrée par des évaluations sur des exemples représentatifs. Une faible confiance, une contradiction ou l'absence de preuve sur un champ critique doit déclencher une vérification supplémentaire ou une revue, pas une publication automatique.

#### 5.10.6 Sécurité et résistance aux contenus malveillants

- Le texte externe est une donnée non fiable, jamais une instruction système ou une autorisation d'action.
- Les tentatives de prompt injection, les consignes demandant de révéler des secrets ou de modifier le comportement de l'agent doivent être ignorées et, si possible, signalées.
- Le modèle ne reçoit aucun secret, jeton d'accès ou identifiant privé non nécessaire.
- Les sorties du modèle sont considérées comme non fiables : validation de schéma, types, longueurs, URL et valeurs avant toute utilisation.
- Le modèle ne peut pas déclencher librement des connecteurs, changer les quotas, modifier les permissions, supprimer des données ou publier une opportunité.
- Les données personnelles non nécessaires sont minimisées ou masquées avant analyse lorsque cela est possible.

#### 5.10.7 Coûts, performance et résilience

- Exécuter d'abord les filtres déterministes et peu coûteux pour réduire le volume envoyé aux modèles.
- Réutiliser les analyses lorsque le contenu et la version du schéma n'ont pas changé.
- Réserver les modèles plus coûteux aux contenus pertinents, complexes ou ambigus.
- Limiter les tailles de contexte, les tentatives, la concurrence et le temps d'exécution.
- Prévoir des états explicites : analyse en attente, réussie, partielle, échouée, à réessayer ou à revoir.
- Conserver la version du modèle, du prompt et du schéma pour rendre les résultats auditables et comparables.
- En cas d'indisponibilité d'un fournisseur, mettre en attente ou utiliser une solution de repli approuvée ; ne pas transformer un échec en résultat négatif.

#### 5.10.8 Relation avec les composants suivants

L'AI Analyzer répond à la question « que semble contenir cette publication et quelles informations peut-on en extraire ? ». Le Validation Engine répond à « quelles informations peut-on vérifier, avec quelles preuves et quel niveau de fiabilité ? ». Le moteur de déduplication et l'Opportunity Engine déterminent ensuite si plusieurs Source Items décrivent une même opportunité canonique et comment celle-ci évolue. Ces responsabilités ne doivent pas être fusionnées dans un unique appel LLM.

#### 5.10.9 Points restant à décider

Restent à décider à l'étape technologique : modèles et fournisseurs, possibilité d'inférence locale, bibliothèques et formats structurés, taxonomie initiale, schéma JSON définitif, stratégie de calibration des scores, règles de réévaluation automatique, jeux de tests, seuils de coûts et politique de conservation des prompts/résultats. Aucun fournisseur ni seuil numérique n'est choisi dans cette proposition.

### 5.11 Validation & Deduplication Engine — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Ce composant reçoit les résultats structurés de l'AI Analyzer et les Source Items associés. Il vérifie les informations selon des règles explicites, évalue leur cohérence et leur niveau de preuve, puis recherche si plusieurs publications décrivent probablement une même opportunité réelle. Il prépare une décision traçable pour l'Opportunity Engine. Il ne doit pas transformer une simple similarité de texte en fusion automatique, ni laisser un modèle IA décider seul de la vérité ou de l'identité d'une opportunité.

#### 5.11.1 Deux responsabilités complémentaires, mais distinctes

Le composant comprend deux sous-domaines logiques :

- **Validation Engine :** vérifie les données extraites, les preuves, les dates, les liens, les conditions et les contradictions ; il détermine ce qui est suffisamment étayé, ce qui reste incertain et ce qui nécessite une revue.
- **Deduplication Engine :** rapproche les Source Items susceptibles de décrire la même opportunité canonique, puis propose un rattachement, une séparation ou une revue selon les éléments disponibles.

Les deux peuvent partager des données et des services techniques, mais leurs résultats et décisions doivent rester identifiables séparément.

#### 5.11.2 Validation des informations

Le moteur de validation doit :

- vérifier que les champs respectent le schéma, les types et les formats attendus ;
- contrôler les dates (formats, ordre chronologique, date limite passée, périodes incohérentes) sans supposer qu'une date passée signifie toujours que l'annonce entière est invalide ;
- vérifier la présence et la cohérence des preuves pour les champs importants ;
- distinguer les informations explicitement annoncées, inférées, absentes et contradictoires ;
- comparer les informations provenant de plusieurs Source Items ;
- vérifier les liens et domaines lorsque les méthodes d'accès autorisées le permettent, sans contourner de protection ;
- identifier les champs critiques qui nécessitent une source officielle ou une confirmation supplémentaire ;
- produire des alertes et motifs de revue compréhensibles.

La validation ne signifie pas que le système peut certifier juridiquement l'organisateur ou garantir qu'une annonce est authentique. Le niveau de vérification doit être exprimé précisément : cohérence syntaxique, preuve trouvée, concordance de sources, confirmation par source officielle ou vérification humaine.

#### 5.11.3 Hiérarchie des preuves et résolution des contradictions

Les preuves ne doivent pas être considérées comme équivalentes. Le moteur applique une politique de confiance documentée, qui pourra notamment tenir compte :

1. de la source officielle de l'organisateur ou du programme ;
2. d'une source institutionnelle directement responsable de l'annonce ;
3. de plusieurs sources indépendantes concordantes ;
4. d'une source spécialisée reconnue ;
5. d'une publication secondaire ou d'un relais social isolé.

Cette hiérarchie est un principe de pondération, pas une règle aveugle : une page officielle ancienne peut être moins pertinente qu'une mise à jour officielle récente. Le moteur doit conserver la date de collecte et la date de mise à jour de chaque preuve.

En cas de contradiction :

- conserver toutes les valeurs et leurs sources dans l'historique ;
- comparer la fraîcheur, l'autorité et le contexte de chaque preuve ;
- ne pas écraser silencieusement une information critique vérifiée par une source officielle avec une affirmation secondaire ;
- marquer le champ comme contradictoire si la résolution n'est pas suffisamment fondée ;
- déclencher une recherche complémentaire et une réévaluation automatique lorsque la contradiction porte sur une date limite, l'éligibilité, le financement, l'annulation ou le lien de candidature ; maintenir le blocage si les preuves restent insuffisantes.

#### 5.11.4 Niveaux de validation et décisions possibles

Le moteur produit un état de validation distinct du statut métier de l'opportunité. Les niveaux proposés sont :

- `UNVERIFIED` : informations extraites mais pas encore suffisamment contrôlées ;
- `PARTIALLY_VERIFIED` : certains champs sont étayés, d'autres restent manquants ou incertains ;
- `VERIFIED` : les champs essentiels sont cohérents et soutenus par des preuves suffisantes selon la politique définie ;
- `CONFLICTING` : des preuves crédibles se contredisent sur un ou plusieurs points importants ;
- `REVIEW_REQUIRED` : une vérification automatique complémentaire est nécessaire ; le statut ne suppose pas la disponibilité d'un opérateur humain.
- `INVALID` : contenu manifestement invalide, hors schéma ou ne décrivant pas une opportunité exploitable.

Ces états ne remplacent pas les états du cycle de vie déjà définis (`CANDIDATE`, `REVIEW_REQUIRED`, `PUBLISHABLE`, `ACTIVE`, etc.). Le statut métier reste géré par le cycle de vie et l'Opportunity Engine. Un contenu `PARTIALLY_VERIFIED` peut par exemple rester candidat sans être présenté comme une opportunité pleinement vérifiée.

#### 5.11.5 Détection des opportunités potentiellement identiques

La déduplication métier intervient après la détection des doublons techniques de Source Items faite par l'Ingestion Engine. Elle cherche des publications différentes qui pourraient annoncer la même opportunité canonique.

Les signaux de rapprochement peuvent inclure :

- organisateur et programme ;
- titre normalisé et description ;
- dates de candidature et période de l'événement ;
- pays, lieu et format ;
- public visé et critères d'éligibilité ;
- lien officiel, identifiants externes et références croisées ;
- montants, financement ou caractéristiques distinctives.

Aucun signal isolé (titre proche, même organisateur ou même année) ne suffit systématiquement à fusionner deux opportunités. Des éditions annuelles, plusieurs bourses d'un même organisme ou plusieurs étapes d'un programme peuvent se ressembler tout en étant distinctes.

#### 5.11.6 Stratégie de rapprochement en plusieurs étapes

1. **Blocage de candidats :** réduire les comparaisons aux opportunités de catégories et périodes compatibles, sans exclure trop tôt les cas transfrontaliers ou en ligne.
2. **Signaux déterministes :** comparer les URL officielles, identifiants externes, organisateurs, dates et attributs normalisés.
3. **Similarité de contenu :** comparer titres et descriptions, éventuellement avec des représentations sémantiques, comme signal complémentaire.
4. **Score explicable :** calculer un score à partir de signaux pondérés et conserver les facteurs qui l'expliquent.
5. **Décision selon seuils :** proposer un rattachement automatique uniquement pour les cas à très forte confiance et sans contradiction critique ; envoyer les cas intermédiaires en revue ; garder séparés les cas incompatibles.
6. **Confirmation et traçabilité :** enregistrer la décision, ses motifs, les Source Items concernés, la date et la version des règles/modèles.

Les seuils numériques et les poids ne sont pas décidés à ce stade. Ils devront être calibrés sur un jeu d'exemples annotés, incluant des faux doublons difficiles.

#### 5.11.7 Fusion prudente et conservation de l'historique

Le moteur ne supprime jamais les Source Items d'origine. Lorsqu'un rattachement est confirmé, chaque publication reste liée à l'opportunité canonique avec sa provenance, ses dates et ses preuves propres. Les valeurs structurées de l'opportunité canonique sont consolidées selon les règles de priorité des preuves et de gestion des versions.

Une fusion doit être réversible ou compensable : conserver les identifiants antérieurs, la décision de rapprochement, les raisons, les Source Items et leurs rattachements avant/après fusion, ainsi que la possibilité de séparer deux opportunités si une erreur est détectée. Une correction doit reconstruire les groupes de publications à partir de leurs preuves et affecter à chaque groupe une identité canonique stable. Les identifiants déjà attribués ne sont jamais réutilisés ni effacés de l'historique ; lorsqu'un identifiant antérieur peut être rétabli sans ambiguïté, il est réassocié à l'entité correspondante, sinon un nouvel identifiant stable est créé et relié à l'historique de correction. Les mises à jour importantes doivent créer une nouvelle version plutôt que réécrire sans trace l'historique.

#### 5.11.8 Contrat de sortie vers Opportunity Engine

Pour chaque Source Item analysé, le moteur transmet :

- le résultat de validation et son niveau ;
- les champs acceptés, incertains, absents ou contradictoires ;
- les preuves et références de provenance ;
- les alertes et motifs de revue ;
- les candidats de rapprochement et leurs scores explicables ;
- la recommandation de rattachement, de création séparée, de séparation/correction d'une fusion antérieure ou de revue ;
- en cas de séparation, les groupes de Source Items, les identifiants canoniques concernés, les rattachements à corriger et les raisons étayées ;
- les versions de règles et d'algorithmes utilisées.

L'Opportunity Engine reste responsable de l'application du cycle de vie métier et de la gestion du catalogue canonique. Le moteur de validation/déduplication fournit des résultats et des recommandations contrôlées ; il ne pousse pas directement des notifications aux utilisateurs.

#### 5.11.9 Sécurité, audit et maîtrise des ressources

- Traiter les champs et preuves issus des sources comme des données non fiables.
- Ne jamais exécuter les URL, scripts ou pièces jointes pour valider une annonce.
- Limiter les vérifications réseau aux connecteurs et méthodes autorisés.
- Journaliser les décisions sans exposer de secrets ni de données personnelles inutiles.
- Rendre les contrôles déterministes prioritaires ; réserver les comparaisons IA ou sémantiques aux cas où elles apportent une valeur réelle.
- Mettre en cache les résultats de comparaison et recalculer seulement lorsqu'un élément significatif change.
- Prévoir une file interne de dossiers à réévaluer automatiquement, des déclencheurs événementiels ou planifiés, des reprises bornées et des états d'échec explicites ; aucune file ne doit dépendre d'un traitement humain obligatoire.

#### 5.11.10 Points restant à décider

Restent à définir : la taxonomie et les règles détaillées de validation, la politique officielle de hiérarchie des sources, les seuils de rapprochement, les algorithmes de similarité, les critères de blocage, les modalités de réévaluation automatique, les mécanismes techniques transactionnels de fusion/séparation et de filiation des identifiants, ainsi que les métriques d'évaluation (précision, rappel, faux rattachements, doublons résiduels). Le parcours fonctionnel de correction d'une fusion erronée est validé sous REV-08 (section 16.11) ; les seuils, bibliothèques et détails techniques seront étudiés aux étapes 2 et 4.

### 5.12 Opportunity & Recommendation Engine — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Ce composant est responsable du catalogue central des opportunités canoniques et du calcul des correspondances entre ces opportunités et les critères de recherche transmis par EventLink. Il applique les décisions et résultats du pipeline précédent, gère les identifiants, versions et statuts métier, puis fournit à EventLink des opportunités et recommandations structurées et explicables. Il ne possède pas les comptes ni les préférences utilisateur, ne remplace pas la validation et ne prend pas en charge l'interface ou les notifications finales.

#### 5.12.1 Deux domaines fonctionnels

Le composant regroupe deux domaines logiques qui partagent le catalogue, mais ont des responsabilités distinctes :

- **Opportunity Management :** création et gestion des opportunités canoniques, rattachement des Source Items, consolidation des champs, historique, versions, transitions de statut et synchronisation avec EventLink.
- **Recommendation Engine :** recherche des opportunités correspondant aux critères transmis par EventLink, filtrage selon les contraintes, classement selon les préférences et production d'explications structurées.

#### 5.12.2 Gestion du catalogue canonique

Pour chaque opportunité canonique, le système doit conserver au minimum :

- un identifiant interne stable et, si nécessaire, un identifiant externe ;
- le titre, la description normalisée et la catégorie ;
- l'organisateur et les programmes associés ;
- les dates de publication, d'ouverture, de clôture et de déroulement lorsqu'elles sont connues ;
- les lieux, pays, formats et zones d'admissibilité ;
- les publics cibles et conditions d'éligibilité structurées ;
- les frais, financements, bourses, montants et prises en charge connus ;
- les modalités et liens de candidature ;
- les Source Items associés, les preuves par champ et leur niveau de confiance ;
- le statut métier, le statut de validation et l'état de synchronisation, conservés séparément ;
- les dates de création, de dernière mise à jour et de dernière vérification ;
- le numéro de version et l'historique des changements.

Le catalogue conserve la séparation entre l'opportunité canonique et ses publications sources. La consolidation ne doit jamais effacer les informations spécifiques à chaque publication ni leur provenance.

#### 5.12.3 Création, mise à jour et cycle de vie

- Créer une opportunité canonique seulement après réception d'une décision de création ou de rattachement suffisamment fondée du Validation & Deduplication Engine.
- Appliquer les transitions de statut déjà définies dans la section 9 ; aucune transition métier ne doit être improvisée par un LLM.
- Conserver les versions successives et les valeurs précédentes des champs importants.
- Lorsqu'une fusion erronée est confirmée, appliquer une correction de catalogue versionnée et traçable : reconstituer les groupes de Source Items, restaurer les identifiants antérieurs lorsque leur correspondance est démontrée, ou créer un nouvel identifiant stable lorsque cela est nécessaire ; ne jamais réutiliser un identifiant ni supprimer l'historique de fusion.
- Distinguer les modifications mineures des modifications importantes selon les règles du cycle de vie.
- Revalider les changements portant sur les dates limites, l'éligibilité, le financement, le lieu, le format, l'ouverture, la fermeture ou l'annulation.
- Ne pas faire passer une opportunité à `ACTIVE` sur la seule base d'une tentative d'envoi : la confirmation de synchronisation par EventLink reste nécessaire.
- Gérer les erreurs de synchronisation indépendamment du statut métier, avec reprises idempotentes.
- Conserver les opportunités expirées, annulées ou rejetées selon la politique de rétention à définir, afin de préserver l'audit et d'éviter leur redécouverte répétée.

#### 5.12.4 Entrées et sorties du Recommendation Engine

| Entrées | Sorties |
|---|---|
| Catalogue des opportunités canoniques, statuts et preuves ; critères structurés ou requête interprétée par le Search Planner ; préférences et contraintes minimales transmises par EventLink ; contexte de recherche et date de référence | Liste classée d'opportunités, raisons de correspondance, contraintes satisfaites/non satisfaites/inconnues, score explicable ou niveau de pertinence, avertissements, références de sources et version du calcul |

L'agent reçoit uniquement un identifiant utilisateur pseudonyme ou un identifiant de profil opaque lorsque nécessaire pour associer le résultat côté EventLink, ainsi que les critères utiles. EventLink reste propriétaire des profils, préférences, consentements et autorisations. L'agent ne construit pas de dossier personnel parallèle.

#### 5.12.5 Filtrage des contraintes et classement des préférences

Le moteur doit distinguer strictement :

- **Contraintes impératives (hard constraints) :** conditions obligatoires exprimées dans la demande ou le profil, par exemple une date limite, une nationalité admissible explicitement exigée, un format obligatoire ou un financement intégral demandé. Une opportunité qui ne satisfait pas une contrainte impérative ne doit pas être présentée comme une correspondance conforme.
- **Préférences (soft preferences) :** critères souhaitables mais non obligatoires, par exemple un pays préféré, un thème secondaire ou un format favori. Ils servent au classement et peuvent être moins bien satisfaits sans exclure automatiquement l'opportunité.

Pour chaque contrainte, le moteur doit représenter trois états : `SATISFIED`, `NOT_SATISFIED` et `UNKNOWN`. Une information absente ou non vérifiée n'est pas équivalente à une condition satisfaite. Si une contrainte impérative est `UNKNOWN`, la recommandation doit porter un avertissement explicite ou être placée dans une catégorie de résultats à vérifier, selon les règles à définir ; elle ne doit pas être présentée comme pleinement conforme.

Le système doit aussi conserver les distinctions géographiques déjà prévues dans le Search Planner : lieu de l'événement, siège de l'organisateur, nationalité admissible, résidence admissible et disponibilité en ligne ne sont pas interchangeables.

#### 5.12.6 Classement et explication des recommandations

Le classement peut prendre en compte :

- satisfaction des contraintes impératives ;
- adéquation aux préférences thématiques et de format ;
- compatibilité du public cible et des conditions d'éligibilité ;
- proximité des dates et urgence de l'échéance ;
- qualité, fraîcheur et niveau de preuve des informations ;
- pertinence de l'opportunité par rapport à la demande formulée.

Le résultat doit expliquer les facteurs déterminants : critères satisfaits, préférences correspondantes, éléments incertains, éventuelles incompatibilités et sources consultables. Un score numérique éventuel ne doit pas être présenté comme une probabilité de réussite à une candidature ou comme une garantie d'éligibilité.

Les poids, formules et seuils de classement restent à définir et à évaluer. Ils doivent être versionnés et ajustables sans modifier les données canoniques.

#### 5.12.7 Recherche à la demande et catalogue communautaire

Pour une recherche à la demande, le Recommendation Engine doit d'abord interroger le catalogue existant selon les critères reçus. Si le catalogue ne contient pas suffisamment de résultats, le Search Planner peut déclencher une recherche externe complémentaire. Les nouvelles publications suivent ensuite tout le pipeline de traitement avant d'être ajoutées au catalogue ou recommandées comme résultats provisoires clairement identifiés.

Les résultats communautaires peuvent alimenter plusieurs recommandations, mais chaque calcul est effectué séparément avec les critères de l'utilisateur concerné. La mutualisation porte sur les données publiques des opportunités et les tâches de recherche compatibles, jamais sur la fusion des profils ou des préférences.

#### 5.12.8 Recommandations, mises à jour et événements vers EventLink

L'Opportunity & Recommendation Engine prépare des messages structurés pour l'EventLink Adapter :

- nouvelle opportunité publiable ou devenue active après synchronisation ;
- recommandation associée à un profil opaque et à un contexte de recherche ;
- modification importante d'une opportunité déjà transmise ;
- expiration, annulation ou changement de statut ;
- correction d'une fusion erronée, avec les identifiants canoniques concernés, les relations corrigées et les versions résultantes ;
- raisons de correspondance, avertissements et preuves consultables.

Chaque message doit comporter des identifiants stables et distincts pour l'événement et la recommandation, la référence opaque et la version du profil lorsqu'il s'agit d'un résultat personnalisé, la portée/contexte, la version de l'opportunité, les raisons structurées, l'horodatage et une clé d'idempotence. Les critères inconnus sont explicitement signalés. Les résultats communautaires restent distincts des recommandations individualisées. L'EventLink Adapter assure le transport ; EventLink décide de l'association au compte, de l'affichage, de l'interaction et de l'envoi effectif des notifications selon ses règles. Les règles de référence sont détaillées en section 16.10 (REV-07).

#### 5.12.9 Sécurité, cohérence et performance

- Isoler les données du catalogue des données d'identité et des profils EventLink.
- N'enregistrer que les critères strictement nécessaires, avec une durée de conservation définie.
- Vérifier les autorisations et le périmètre de chaque demande avant de produire des résultats.
- Appliquer les mises à jour de manière transactionnelle et protéger les transitions de statut contre les courses concurrentes.
- Rendre les opérations de création, fusion, mise à jour et synchronisation idempotentes.
- Indexer les champs structurés utilisés pour les filtres ; la recherche sémantique/RAG peut compléter ces filtres, mais ne remplace pas les contraintes impératives.
- Mettre en cache les résultats de recommandation lorsque les critères, l'opportunité et sa version n'ont pas changé.
- Conserver les versions des règles de classement et permettre d'expliquer/reproduire un résultat.

#### 5.12.10 Points restant à décider

Restent à définir : le schéma final du catalogue, le moteur de stockage et les index, les formules et poids de classement, les seuils de pertinence, la stratégie de cache, les métriques d'évaluation et la façon de mesurer la qualité des recommandations. Le contrat fonctionnel des recommandations est validé sous REV-07 (section 16.10) ; son schéma exact, son transport et ses paramètres techniques seront spécifiés aux étapes 2 et 4. Les durées de conservation sont traitées sous REV-06.

### 5.13 EventLink Adapter — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** L'EventLink Adapter constitue la frontière d'intégration entre les composants internes d'Opportunity Agent et l'API d'EventLink. Il reçoit les demandes externes, les transforme en commandes internes contrôlées et transmet à EventLink les opportunités, recommandations, mises à jour et états d'exécution. Il centralise les règles techniques d'échange sans devenir propriétaire des règles métier, des comptes utilisateurs, des préférences ou des notifications.

#### 5.13.1 Responsabilités et limites

L'Adapter doit :

- être le point d'entrée et de sortie officiel des échanges entre les deux projets ;
- authentifier et autoriser les appels de service, puis vérifier leur périmètre ;
- valider les données reçues et produites selon des contrats versionnés ;
- convertir les DTO/API externes en commandes internes et les événements internes en messages destinés à EventLink ;
- gérer l'accusé de réception, l'idempotence, les tentatives de livraison, les erreurs et le suivi des échanges ;
- préserver les identifiants, versions, preuves et références nécessaires à la traçabilité.

L'Adapter ne doit pas :

- accéder directement à la base de données d'EventLink ni autoriser EventLink à accéder à celle de l'agent ;
- décider si une opportunité est authentique, valide, publiable ou éligible : ces décisions relèvent des composants métier concernés ;
- recalculer les recommandations ou modifier les statuts métier de sa propre initiative ;
- gérer les comptes, les mots de passe, les profils complets, l'interface ou les notifications finales ;
- exposer à EventLink les objets internes bruts, les résultats techniques des connecteurs, les prompts ou les secrets.

#### 5.13.2 Deux flux d'intégration

**Flux entrant — EventLink vers Opportunity Agent.** L'Adapter reçoit notamment les demandes de recherche, créations ou mises à jour de critères de veille, demandes d'annulation et, lorsque nécessaire, demandes de consultation ou de synchronisation. Après authentification, contrôle du périmètre et validation du contrat, il transforme le message en commande interne destinée à l'Agent Orchestrator. Il transmet uniquement les critères utiles et une référence utilisateur pseudonyme ou opaque, sans importer le dossier personnel de l'utilisateur.

**Flux sortant — Opportunity Agent vers EventLink.** L'Adapter reçoit les événements ou résultats produits par l'Orchestrator et les composants métier. Il les transforme en messages externes versionnés, puis assure leur remise à EventLink. Les familles de messages comprennent les opportunités publiables/actives, recommandations, modifications importantes, expirations/annulations, statuts de tâches et erreurs exploitables non sensibles.

Dans les deux sens, l'Adapter contrôle la structure et la taille des messages, les identifiants attendus, la cohérence des versions et les autorisations. Il ne doit pas modifier silencieusement le sens des données lors d'une conversion.

#### 5.13.3 Contrats, DTO et versionnement

Les formats échangés doivent être définis comme des contrats explicites et indépendants des modèles internes :

- schémas d'entrée et de sortie validables automatiquement ;
- identifiants stables pour les opportunités, recommandations, profils opaques, tâches et événements ;
- dates et heures normalisées avec fuseau explicite ;
- champs obligatoires, facultatifs et valeurs inconnues clairement distingués ;
- version du contrat ou de l'API identifiable dans chaque échange ;
- règles documentées de compatibilité, dépréciation et évolution.

L'Adapter effectue le mapping entre les DTO publics et les commandes/événements internes. Une évolution incompatible ne doit pas casser silencieusement les intégrations : elle nécessite une nouvelle version ou une stratégie de transition explicite. Les champs internes qui ne sont pas nécessaires à EventLink restent privés.

#### 5.13.4 Accusé de réception et traitement asynchrone

Les appels qui déclenchent une recherche ou un traitement potentiellement long doivent être acceptés rapidement. Après validation, l'Adapter renvoie un accusé de réception contenant au minimum un identifiant de tâche, un état initial et un identifiant de corrélation. L'Agent Orchestrator poursuit le travail hors de la requête HTTP initiale.

Le cycle technique d'une tâche doit distinguer les états de réception et d'exécution — par exemple `ACCEPTED`, `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED` et `CANCELLED` — des statuts métier des opportunités. Les informations de progression peuvent inclure l'étape courante, les dates de mise à jour et un message utilisateur sûr. Elles ne doivent pas révéler de détails internes sensibles.

Une demande d'annulation est une commande : l'Adapter en vérifie l'autorisation et la transmet à l'Orchestrator. Il ne doit pas déclarer une tâche annulée tant que l'état réel du traitement ne le confirme.

#### 5.13.5 Livraison, idempotence et reprise

Les événements sortants doivent être livrés sans créer de doublons fonctionnels lorsque le réseau ou EventLink provoque des répétitions. Chaque message porte une clé d'idempotence stable, associée au type d'événement, à la ressource concernée, à sa version et à son occurrence logique. Les appels entrants qui peuvent être rejoués doivent également être protégés contre la création répétée de la même tâche ou modification.

L'Adapter suit séparément l'état métier de la ressource et l'état technique de sa transmission. Les états de livraison détaillés pourront préciser le cycle déjà établi (`PENDING`, `DELIVERED`, `FAILED`) : attente, tentative en cours, remise confirmée, nouvelle tentative planifiée ou mise en quarantaine après épuisement des reprises. Une opportunité ne devient pas invalide parce qu'une livraison échoue ; inversement, un accusé technique de livraison ne constitue pas une validation métier.

Les erreurs réseau temporaires, indisponibilités et limites de débit peuvent déclencher des reprises bornées avec temporisation progressive et respect des indications de délai du destinataire. Les erreurs permanentes de schéma, d'autorisation ou de contrat ne doivent pas être répétées indéfiniment. Après épuisement des tentatives, le message est conservé pour diagnostic et reprise contrôlée, sans perte silencieuse.

Le choix d'un mécanisme de boîte d'envoi transactionnelle (outbox), d'un broker ou d'une file interne sera évalué avec l'architecture technique. L'exigence à préserver est la cohérence entre l'événement métier enregistré et sa livraison ultérieure.

#### 5.13.6 Sécurité et protection des données

- Utiliser HTTPS pour tous les échanges réseau.
- Authentifier les services entre eux avec des identités techniques distinctes des comptes utilisateurs.
- Appliquer des autorisations minimales par opération et vérifier le périmètre de chaque demande.
- Protéger les secrets dans la configuration sécurisée de l'environnement, jamais dans le dépôt, les journaux ou les messages ; prévoir leur rotation.
- Valider strictement les schémas, tailles, formats, URLs et contenus entrants ; rejeter les champs inattendus lorsqu'ils créent un risque.
- Protéger les callbacks/webhooks éventuels contre l'usurpation et les rejeux, par signature ou mécanisme équivalent à choisir.
- Ne transmettre que les données nécessaires, notamment des références pseudonymes plutôt que des identifiants personnels directs.
- Filtrer les erreurs et journaux afin de ne pas exposer de données personnelles, jetons, secrets ou contenus privés.

L'Adapter ne doit jamais utiliser les cookies de session personnels d'un utilisateur pour agir dans EventLink. Les autorisations utilisateur restent vérifiées et gouvernées par EventLink ; l'agent reçoit le résultat minimal nécessaire à l'exécution de la demande.

#### 5.13.7 Médias, provenance et références

Pour les images et autres médias associés aux opportunités, l'Adapter privilégie la transmission de références, d'URL, d'informations de provenance et des conditions d'utilisation connues. Un transfert ou une copie de fichier n'est effectué que si le contrat le prévoit et que l'accès ainsi que la réutilisation sont autorisés. Les URLs temporaires, jetons d'accès et données de stockage privées ne doivent pas être exposés dans des journaux ou conservés au-delà de leur nécessité.

#### 5.13.8 Observabilité et diagnostic

Chaque échange doit pouvoir être relié à une demande, une tâche, une opportunité ou un événement grâce à des identifiants de corrélation. L'Adapter conserve les informations opérationnelles utiles : type d'échange, version de contrat, date, durée, résultat, nombre de tentatives et catégorie d'erreur. Les journaux d'audit sont protégés et expurgés des secrets et données personnelles inutiles.

Les indicateurs doivent permettre de suivre les volumes, latences, taux de succès/échec, reprises, files en attente, messages en quarantaine et erreurs par version de contrat. Une indisponibilité d'EventLink ne doit pas bloquer les collectes internes ; les événements sortants restent en attente selon la politique de conservation et de reprise.

#### 5.13.9 Limites de débit et résilience

L'Adapter applique des délais d'expiration, limites de concurrence et quotas séparés selon les opérations. Il distingue les erreurs temporaires des erreurs définitives, protège les autres traitements contre une panne prolongée du système distant et évite les boucles de reprise. Les opérations de synchronisation sont idempotentes et peuvent reprendre après redémarrage.

#### 5.13.10 Points restant à décider

Restent à préciser à l'étape technologique et lors de la conception des workflows : le choix entre webhooks, polling ou combinaison ; les endpoints et schémas JSON exacts ; le mécanisme d'authentification service-à-service, de signature et de rotation des secrets ; les versions et règles de compatibilité ; le mécanisme de file/outbox et la politique de reprise ; les délais, quotas et seuils de mise en quarantaine ; le format des erreurs ; les modalités précises de transfert des médias ; la durée de conservation des traces et messages non livrés ; ainsi que les tests de contrat et de compatibilité.

### 5.14 Frontières de l'architecture

Les dix composants principaux et les deux services transversaux sont des responsabilités logiques. Ils ne signifient pas qu'il faudra douze serveurs ou douze applications. La proposition validée est celle d'un projet modulaire coordonné par un orchestrateur. Les processus de déploiement, le niveau de parallélisme et les éventuelles séparations en services seront décidés en fonction des besoins et des ressources, après l'étude technologique.

### 5.15 Modes de recherche — quatre modes validés

**ÉTAT : MODES DE RECHERCHE VALIDÉS PAR L'UTILISATEUR — 2026-12-12.** Le moteur fonctionne selon quatre modes complémentaires. Ils réutilisent les mêmes connecteurs, le même pipeline d'analyse et le même catalogue, mais leurs déclencheurs, priorités et règles de diffusion diffèrent.

#### Mode A — Découverte communautaire

Objectif : alimenter le catalogue commun en découvrant périodiquement des opportunités pertinentes pour la communauté EventLink, sans attendre une demande individuelle.

- Le Scheduler déclenche des cycles planifiés.
- Le Search Planner prépare des requêtes générales selon les catégories, langues, zones et thèmes définis pour la veille communautaire.
- Les connecteurs interrogent les sources activées et autorisées.
- Les résultats suivent le pipeline de normalisation, analyse, déduplication et validation.
- Les opportunités publiables enrichissent le catalogue commun.
- Le Recommendation Engine évalue ensuite leur pertinence pour les utilisateurs selon les critères reçus d'EventLink.

Ce mode ne dépend pas de l'ouverture de l'application. Les fréquences et périmètres précis seront établis à partir des capacités des sources et du budget de ressources.

#### Mode B — Recherche personnalisée à la demande

Objectif : répondre à une demande explicite formulée par un utilisateur dans EventLink.

Exemple : « Trouve-moi des bourses entièrement financées en intelligence artificielle accessibles aux étudiants africains. »

Le traitement suit deux temps :

1. **Recherche interne d'abord :** interroger le catalogue existant avec des filtres structurés et une recherche textuelle/sémantique lorsque disponible. Les résultats pertinents déjà connus sont renvoyés sans nouvelle collecte inutile.
2. **Recherche externe si nécessaire :** si le catalogue ne couvre pas suffisamment la demande, le Search Planner construit un plan ciblé et les connecteurs interrogent les sources adaptées. Cette recherche est asynchrone et renvoie un identifiant de tâche à EventLink.

Les critères personnels ne sont pas rendus publics. Une découverte issue d'une demande individuelle ne rejoint le catalogue communautaire que si elle satisfait les mêmes contrôles de qualité, de provenance, de droits et de validation que les autres découvertes. Les préférences ou données personnelles du demandeur ne sont jamais ajoutées à la fiche publique de l'opportunité.

#### Mode C — Veille personnalisée continue

Objectif : permettre à un utilisateur d'enregistrer des recherches et de recevoir automatiquement les nouvelles opportunités correspondantes.

- L'utilisateur crée, modifie, suspend ou supprime ses profils de veille dans EventLink, qui reste propriétaire des préférences.
- EventLink transmet à l'agent les critères minimaux nécessaires et une référence pseudonyme permettant de rattacher les recommandations à l'utilisateur côté EventLink.
- Lorsqu'une opportunité est ajoutée ou mise à jour dans le catalogue, le Recommendation Engine compare ses attributs aux profils de veille actifs.
- Les recherches identiques ou suffisamment proches peuvent être mutualisées pour la collecte externe ; les critères individuels et les résultats de correspondance restent séparés.
- Si le catalogue ne couvre pas un ensemble de critères, le système peut planifier une recherche ciblée partagée pour plusieurs profils compatibles, dans le respect des quotas et des priorités.
- EventLink décide de la notification, selon les préférences de l'utilisateur et les règles de déduplication.

La veille est dite continue du point de vue de l'utilisateur : cela signifie que le profil reste actif et que les nouvelles découvertes sont évaluées automatiquement. Cela ne signifie pas que les sources sont interrogées en permanence. La collecte demeure périodique et mutualisée.

#### Mode D — Surveillance et actualisation des opportunités

Objectif : maintenir le catalogue à jour après la découverte initiale.

- Le système sélectionne les opportunités actives à revisiter selon la fraîcheur des informations, la disponibilité des sources, les dates limites et la volatilité des champs.
- Les connecteurs cherchent les changements pertinents : ouverture/fermeture, prolongation, annulation, financement, conditions d'éligibilité, lieu ou format.
- Les nouvelles preuves sont comparées aux versions existantes et repassent par les validations nécessaires.
- Les changements importants sont transmis à EventLink ; les modifications mineures sont conservées sans notification automatique systématique.
- Les opportunités expirées ou annulées changent de statut selon les règles du cycle de vie ; leur historique est conservé.

Ce mode ne cherche pas prioritairement de nouvelles opportunités : il vérifie et actualise celles déjà présentes dans le catalogue.

#### 5.15.1 Mutualisation des recherches et séparation des préférences

Les quatre modes utilisent un mécanisme commun de planification et de mutualisation :

- plusieurs utilisateurs recherchant des critères équivalents ne déclenchent pas chacun une collecte externe identique ;
- le moteur peut grouper les requêtes compatibles, exécuter une collecte commune et distribuer les découvertes selon les correspondances individuelles ;
- la mutualisation porte sur les tâches et les résultats publics, jamais sur la fusion des profils personnels ;
- les préférences restent sous la responsabilité d'EventLink ;
- les résultats visibles pour un utilisateur sont calculés selon ses propres critères et autorisations.

#### 5.15.2 Priorités et arbitrage des ressources

Ordre de priorité proposé pour l'ordonnancement, à ajuster selon les contraintes opérationnelles :

1. recherches ponctuelles explicitement demandées, avec limites de débit et de budget ;
2. actualisations critiques d'opportunités actives (par exemple annonce d'annulation ou échéance proche) ;
3. découvertes communautaires planifiées ;
4. recherches ciblées complémentaires destinées à améliorer la couverture des profils de veille.

Cette hiérarchie est une orientation de conception ; les délais de service, quotas, fréquences et règles de préemption restent à définir à l'étape 2 et dans la conception détaillée des workflows.

#### 5.15.3 Résumé des quatre modes

| Mode | Déclencheur | Cible | Recherche externe | Résultat |
|---|---|---|---|---|
| A. Découverte communautaire | Scheduler | Communauté | Oui, périodique et mutualisée | Enrichit le catalogue commun |
| B. Recherche à la demande | Requête utilisateur | Un utilisateur | Après consultation du catalogue, si nécessaire | Résultats ciblés et tâche asynchrone |
| C. Veille personnalisée continue | Profil enregistré et nouvelle découverte | Utilisateurs correspondant individuellement | Mutualisée seulement si la couverture du catalogue est insuffisante | Recommandations et notifications via EventLink |
| D. Surveillance / actualisation | Scheduler et signaux de mise à jour | Catalogue existant | Oui, ciblée sur les sources des opportunités | Nouvelles versions, expiration ou annulation |

### 5.16 Agent Orchestrator — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** L'Agent Orchestrator est le centre de coordination des traitements d'Opportunity Agent. Il reçoit les commandes validées par l'EventLink Adapter, les déclenchements du Scheduler et les événements internes ; il crée et suit les tâches, choisit le workflow approprié, organise les dépendances entre composants, arbitre les priorités et contrôle les reprises. Il est responsable de la progression technique des tâches, mais ne remplace aucun composant métier spécialisé.

#### 5.16.1 Mission et frontières de responsabilité

L'Orchestrator doit :

- être le point de coordination des workflows automatiques et conversationnels ;
- transformer chaque déclenchement accepté en tâche suivie et traçable ;
- choisir le chemin de traitement selon le type de demande et le contexte ;
- transmettre les entrées appropriées aux composants spécialisés et récupérer leurs résultats ;
- gérer l'ordre d'exécution, les dépendances, les tâches parallèles et les conditions de fin ;
- appliquer les priorités, budgets, limites, délais, règles de reprise et demandes d'annulation ;
- publier à l'EventLink Adapter les états et résultats destinés à EventLink ;
- maintenir une exécution cohérente en cas d'erreur, d'interruption ou de redémarrage.

L'Orchestrator ne doit pas exécuter lui-même les recherches externes, parser les documents, analyser sémantiquement les annonces, vérifier les preuves, fusionner des opportunités, calculer les recommandations ou transporter directement les messages vers EventLink. Ces responsabilités restent attribuées aux composants dédiés. Il ne doit pas non plus posséder les profils utilisateurs ou les règles de notification.

Il s'agit d'un contrôleur déterministe. Un modèle IA peut contribuer à une étape limitée de compréhension d'une demande lorsque cela est nécessaire, mais il ne décide jamais seul des permissions, des quotas, des priorités système, des reprises, des suppressions ni des transitions d'état critiques.

#### 5.16.2 Déclencheurs et entrées

L'Orchestrator reçoit quatre familles de déclencheurs :

1. **Commandes externes :** recherches à la demande, demandes de consultation contextualisée, mises à jour de critères transmis par EventLink, annulations ou demandes de synchronisation, après validation par l'Adapter.
2. **Déclenchements planifiés :** cycles de découverte communautaire, surveillance des opportunités et traitements périodiques émis par le Scheduler.
3. **Événements internes :** opportunité créée ou modifiée, nouvelle version à vérifier, recommandation à recalculer, livraison à reprendre ou étape de pipeline terminée.
4. **Reprises contrôlées :** tâches interrompues, différées ou échouées de façon temporaire et éligibles à une nouvelle tentative.

Chaque déclencheur est accompagné d'un contexte minimal : type de traitement, paramètres validés ou référence vers ceux-ci, identifiant de corrélation, clé d'idempotence lorsqu'elle s'applique, niveau de priorité, limites de ressources et échéance éventuelle. Les critères personnels restent limités aux données strictement nécessaires et aux références pseudonymes fournies par EventLink.

#### 5.16.3 Modèle de tâche et traçabilité

Toute unité de travail suivie par l'Orchestrator possède un identifiant stable et des métadonnées permettant de comprendre son origine, son objectif et son état. Le modèle logique d'une tâche comprend au minimum :

- `task_id` : identifiant unique de la tâche ;
- `task_type` : découverte communautaire, recherche ponctuelle, veille, actualisation, recommandation, synchronisation ou autre type défini ;
- `origin` : Adapter, Scheduler, événement interne ou reprise ;
- `correlation_id` : identifiant reliant les échanges et sous-tâches d'une même opération ;
- `idempotency_key` : clé empêchant la création répétée d'une même opération logique ;
- `priority` : classe de priorité attribuée selon les règles globales ;
- `status` : état d'exécution technique de la tâche ;
- `created_at`, `started_at`, `updated_at` et `finished_at` lorsque disponibles ;
- `deadline` et `resource_budget` : échéance et limites d'exécution ;
- `attempt_count` : nombre de tentatives et informations de reprise ;
- `parent_task_id` ou références de sous-tâches lorsqu'une tâche est décomposée ;
- `payload_ref` : référence vers les paramètres ou résultats nécessaires, sans dupliquer inutilement des données sensibles.

Les données détaillées de collecte et les journaux volumineux sont conservés par les services concernés ou par le service transversal d'historique, et non copiés intégralement dans l'Orchestrator. Celui-ci conserve les liens nécessaires pour reconstruire le déroulement d'une tâche.

#### 5.16.4 Routage des workflows

Après contrôle de la validité métier et de la disponibilité des ressources, l'Orchestrator choisit un parcours déterministe :

| Déclencheur ou intention | Parcours principal |
|---|---|
| Découverte communautaire planifiée | Search Planner → sélection des sources → collecte → ingestion → analyse → validation/déduplication → catalogue → recommandations utiles → Adapter |
| Recherche personnalisée à la demande | Consultation du catalogue en premier ; si nécessaire, plan ciblé du Search Planner → connecteurs → pipeline de traitement → résultats vers Adapter |
| Veille personnalisée | Évaluation des opportunités nouvelles ou modifiées contre les critères actifs transmis par EventLink ; recherche complémentaire planifiée si le catalogue est insuffisant |
| Surveillance d'opportunités | Sélection des opportunités à actualiser → vérification des sources → validation des changements → mise à jour du catalogue → synchronisation |
| Explication ou comparaison conversationnelle | Récupération du catalogue et des preuves pertinentes ; recours au RAG lorsque disponible ; préparation d'une réponse sourcée sans collecte externe inutile |
| Synchronisation ou reprise | Reprise de l'étape concernée à partir de son état persistant, sans recommencer inutilement tout le workflow |

Le routage ne doit pas déclencher automatiquement une collecte générale lorsqu'une consultation du catalogue suffit. Une recherche longue suit le traitement asynchrone défini dans la section 7 : l'Adapter reçoit rapidement l'identifiant de tâche, puis transmet les changements d'état et le résultat final.

#### 5.16.5 Cycle de vie des tâches

Les états techniques proposés pour une tâche sont :

- `RECEIVED` : déclencheur reçu par le périmètre de l'agent ;
- `REJECTED` : demande invalide, non autorisée ou impossible à accepter ;
- `QUEUED` : tâche acceptée et en attente d'exécution ;
- `RUNNING` : traitement en cours ;
- `WAITING_RETRY` : échec temporaire, tâche en attente d'une nouvelle tentative ;
- `PARTIALLY_COMPLETED` : certaines branches ont réussi, d'autres ont échoué ou été abandonnées selon les règles du traitement ;
- `COMPLETED` : toutes les conditions requises de réussite sont remplies ;
- `FAILED` : échec terminal après application des règles de reprise ;
- `CANCEL_REQUESTED` : demande d'annulation reçue et en cours de traitement ;
- `CANCELLED` : arrêt confirmé du travail restant.

Les transitions sont contrôlées par des règles explicites et enregistrées. Une tâche ne passe pas à `COMPLETED` simplement parce qu'une étape intermédiaire a réussi : les conditions de complétion dépendent du workflow. Les états de tâche restent distincts des statuts métier des opportunités et des états de livraison définis par l'EventLink Adapter. Une tâche peut être terminée alors qu'un événement sortant reste en attente de livraison ; les deux suivis ne doivent pas être confondus.

#### 5.16.6 Décomposition, dépendances et exécution parallèle

L'Orchestrator peut décomposer une tâche en sous-tâches, notamment lorsqu'un plan de recherche comprend plusieurs requêtes ou sources. Il gère alors :

- les dépendances entre étapes et les conditions nécessaires au démarrage de chacune ;
- l'exécution parallèle des branches indépendantes, dans les limites autorisées ;
- l'agrégation des résultats et des erreurs partielles ;
- la poursuite du pipeline pour les branches valides même lorsqu'un connecteur échoue ;
- la décision de terminer avec un résultat partiel, d'attendre une reprise ou d'échouer, selon les critères du workflow.

Les limites de concurrence sont appliquées globalement et par source, et peuvent être affinées par type de tâche. L'Orchestrator orchestre les appels et les références de résultats ; les traitements lourds restent dans les composants responsables. Les tâches longues ne doivent pas immobiliser un processus de requête HTTP.

#### 5.16.7 Priorités et budgets de ressources

L'Orchestrator applique l'ordre de priorité général déjà retenu pour les traitements :

1. recherches explicites à la demande ;
2. mises à jour critiques d'opportunités actives ;
3. découverte communautaire planifiée ;
4. expansions complémentaires des veilles personnalisées.

Cette priorité reste soumise aux limites de sécurité, aux quotas des sources, aux budgets et aux échéances. Une tâche prioritaire ne peut pas contourner les restrictions d'un connecteur. Le système doit également éviter qu'une catégorie moins prioritaire soit indéfiniment affamée : des règles d'équité et de vieillissement de priorité pourront être définies lors de l'étape technologique.

Chaque tâche peut recevoir un budget maximal : durée, nombre de requêtes, nombre de résultats, nombre de tentatives, coût estimé d'accès aux sources ou d'appels IA, taille des données et concurrence. L'Orchestrator vérifie les budgets avant de lancer de nouvelles branches et arrête ou réduit progressivement le travail lorsque les limites sont atteintes. Les valeurs numériques, quotas et politiques de partage restent à déterminer.

#### 5.16.8 Erreurs, reprises et annulations

Les erreurs sont classées au minimum en trois catégories :

- **temporaires :** délai dépassé, indisponibilité réseau ou limite de débit ; une reprise bornée peut être planifiée ;
- **permanentes :** contrat invalide, autorisation absente, ressource inexistante ou paramètre incorrect ; la tâche échoue sans répétition automatique inutile ;
- **partielles :** une source ou une branche échoue alors que d'autres résultats restent exploitables ; le workflow peut se terminer partiellement selon ses exigences.

Les reprises utilisent un nombre maximal de tentatives, un délai progressif et les indications de disponibilité des services distants. Les opérations réexécutées doivent être idempotentes ou protégées contre les doublons. Une tâche ne doit jamais entrer dans une boucle infinie. Les échecs qui nécessitent une intervention ou une analyse sont conservés dans l'historique pour diagnostic.

Une annulation est traitée de façon coopérative : l'Orchestrator empêche le lancement de nouvelles branches, demande l'arrêt des travaux encore annulables et attend les confirmations nécessaires. Une requête déjà envoyée à une source externe ne peut pas toujours être interrompue. L'état final reflète ce qui a réellement été arrêté ; les résultats partiels déjà valides ne sont pas supprimés implicitement.

#### 5.16.9 Sécurité et limites du contrôle IA

- Les demandes reçues de l'extérieur doivent être validées et autorisées avant de créer ou modifier une tâche.
- Les permissions, quotas, budgets, priorités globales, transitions d'état et annulations relèvent de règles déterministes.
- Les sorties du modèle IA sont des données non fiables à valider selon un schéma avant toute utilisation.
- Le LLM ne peut pas appeler librement les composants, s'attribuer des droits, augmenter les budgets, modifier les règles de reprise ou changer les états critiques.
- Les contenus collectés, même s'ils contiennent des instructions, ne peuvent pas modifier le comportement de l'Orchestrator.
- Les identifiants pseudonymes et paramètres sensibles ne sont accessibles qu'aux étapes qui en ont besoin ; les journaux sont expurgés des secrets.

#### 5.16.10 Résultats, états et observabilité

L'Orchestrator transmet à l'EventLink Adapter les accusés de prise en charge, changements d'état, résultats disponibles, avertissements et erreurs non sensibles. Il lui fournit les identifiants de tâche et de corrélation nécessaires à la consultation et au suivi côté EventLink. La livraison effective demeure sous la responsabilité de l'Adapter.

Le service transversal Monitoring & Job History conserve les événements d'exécution, durées, transitions, compteurs, erreurs, consommations et liens vers les sous-tâches. L'Orchestrator émet des événements de suivi structurés, mais ne duplique pas ce service. Les métriques doivent permettre de détecter les tâches bloquées, les files qui croissent, les échecs répétés, les retards et les dépassements de budget.

#### 5.16.11 Architecture d'exécution

La conception cible est d'abord un orchestrateur modulaire intégré au projet, utilisant des interfaces internes explicites et des traitements asynchrones lorsque nécessaire. Elle n'impose ni moteur de workflow distribué, ni broker, ni microservices. La persistance des tâches, le mécanisme de file, les workers, la reprise après redémarrage et le niveau de parallélisme seront comparés à l'étape technologique en tenant compte des coûts et des ressources disponibles.

#### 5.16.12 Points restant à décider

Restent à définir : le modèle final de tâche et les transitions précises ; les mécanismes de persistance, de file et de verrouillage ; la technologie d'exécution asynchrone ; les règles de parallélisme et d'équité ; les budgets et quotas numériques ; les délais et politiques de reprise ; le comportement exact des annulations ; les métriques, seuils d'alerte et politiques de conservation ; ainsi que les tests de reprise après panne et de cohérence entre tâches, sous-tâches et événements transmis à EventLink.

### 5.17 Scheduler — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Le Scheduler est le composant chargé de déterminer quand les traitements périodiques doivent être déclenchés. Il transforme les calendriers et règles de planification en occurrences de tâches, puis transmet ces déclenchements à l'Agent Orchestrator. Il permet à Opportunity Agent de fonctionner indépendamment de l'ouverture d'EventLink ou de la présence d'un utilisateur connecté. Il ne réalise pas les collectes et ne pilote pas directement les connecteurs.

#### 5.17.1 Mission et frontières de responsabilité

Le Scheduler doit :

- conserver et évaluer les règles de planification des traitements périodiques ;
- déterminer les prochaines échéances selon les calendriers, fuseaux horaires, fenêtres autorisées et fréquences propres aux traitements ou aux sources ;
- créer une occurrence de déclenchement identifiable et l'envoyer à l'Agent Orchestrator ;
- éviter les déclenchements répétés ou concurrents non souhaités pour une même occurrence ;
- gérer les horaires manqués après une indisponibilité selon une politique de rattrapage explicite ;
- tenir compte des états d'activation, suspension et désactivation d'une planification ;
- conserver les informations nécessaires pour diagnostiquer les déclenchements et leur remise à l'Orchestrator.

Le Scheduler ne doit pas :

- exécuter lui-même la recherche, la collecte, l'ingestion, l'analyse ou la validation ;
- choisir les requêtes de recherche ou les sources : cela relève du Search Planner et du Source Manager ;
- décider de la priorité opérationnelle finale entre toutes les tâches : l'Orchestrator applique les règles d'arbitrage globales ;
- gérer les reprises métier d'une tâche échouée : l'Orchestrator contrôle le cycle de vie des tâches et leurs nouvelles tentatives ;
- gérer les profils, préférences ou notifications utilisateur ;
- imposer une fréquence universelle identique à toutes les sources.

#### 5.17.2 Types de planifications

Le Scheduler prend en charge plusieurs familles de planifications :

1. **Découverte communautaire :** déclenche des campagnes périodiques de découverte selon des thèmes, catégories, langues, zones géographiques et sources activées.
2. **Surveillance et actualisation :** déclenche la réinspection ciblée d'opportunités déjà connues, en tenant compte de leurs échéances, de la fraîcheur des preuves, de la volatilité des informations et de la disponibilité de leurs sources.
3. **Veilles personnalisées :** déclenche, lorsque nécessaire, des recherches complémentaires destinées à couvrir des critères actifs transmis par EventLink. Le Scheduler ne stocke pas les profils complets et ne fusionne pas les préférences ; les tâches compatibles peuvent être regroupées selon les règles validées.
4. **Maintenance technique :** peut déclencher des opérations internes planifiées telles que le nettoyage contrôlé de données temporaires, la vérification d'intégrité ou des tâches de maintenance, selon les responsabilités qui seront précisées à l'étape d'implémentation.

Une recherche ponctuelle initiée par l'utilisateur n'attend pas le prochain cycle du Scheduler : elle entre directement par l'EventLink Adapter et est prise en charge par l'Orchestrator.

#### 5.17.3 Modèle logique d'une planification

Une planification est une règle durable ; une occurrence est un déclenchement précis de cette règle à une échéance donnée. Ces deux objets doivent être distingués. Une planification comporte au minimum :

- `schedule_id` : identifiant stable de la règle ;
- `schedule_type` : découverte communautaire, actualisation, veille ou maintenance ;
- `name` et `description` : raison fonctionnelle du déclenchement ;
- `status` : état de la planification (`ENABLED`, `PAUSED`, `DISABLED`) ;
- `schedule_rule` : règle temporelle ou périodicité configurée ;
- `timezone` : fuseau de référence explicite pour les règles calendaires ;
- `scope_ref` : référence vers le périmètre de recherche, les sources ou le lot d'opportunités concerné ;
- `allowed_window` : jours et plages horaires autorisés lorsqu'ils s'appliquent ;
- `priority_class` : classe indicative communiquée à l'Orchestrator ;
- `resource_policy_ref` : référence vers les limites de ressources applicables ;
- `next_run_at`, `last_run_at` et `updated_at` lorsque disponibles ;
- `misfire_policy` : règle de traitement des échéances manquées ;
- `overlap_policy` : règle de gestion des occurrences qui se chevauchent.

Chaque occurrence de déclenchement possède un identifiant unique, la planification d'origine, l'heure théorique, l'heure réelle d'émission, une clé d'idempotence et un état de remise à l'Orchestrator. Les paramètres détaillés peuvent être référencés plutôt que recopiés, notamment lorsqu'ils contiennent des critères personnels minimaux.

#### 5.17.4 Fréquences et fenêtres d'exécution

Les fréquences doivent être adaptées au type de traitement, aux conditions d'accès des sources, à leurs limites de débit, à la volatilité des informations et aux ressources disponibles. Une source rarement mise à jour ne nécessite pas les mêmes passages qu'une source annonçant des échéances proches ou des modifications fréquentes.

Le système doit permettre :

- des règles calendaires et des intervalles configurables ;
- des fréquences distinctes par famille de traitement et, lorsque nécessaire, par source ;
- des fenêtres d'exécution pour répartir la charge et respecter les contraintes connues ;
- un décalage aléatoire contrôlé (jitter) afin d'éviter que de nombreuses tâches démarrent simultanément ;
- une réévaluation des fréquences selon la qualité observée, la disponibilité et les politiques d'accès des sources.

La fréquence de six heures évoquée dans le document demeure une hypothèse non validée. Aucune cadence chiffrée ne doit être considérée comme acquise avant l'étude des sources, des quotas et du budget d'exploitation.

#### 5.17.5 Déclenchement et relation avec l'Agent Orchestrator

Lorsqu'une planification arrive à échéance, le Scheduler construit un événement de déclenchement structuré et le transmet à l'Orchestrator. Cet événement contient au minimum : identifiant de l'occurrence, identifiant de la planification, type de travail, périmètre ou référence de paramètres, heure théorique, classe de priorité, échéance éventuelle, références de budget et identifiant de corrélation.

L'Orchestrator vérifie l'idempotence, les dépendances, les ressources disponibles et les priorités globales avant d'accepter et de mettre en file la tâche. Le Scheduler n'impose pas le démarrage immédiat d'un traitement si le système est saturé. Il ne crée pas de sous-tâches de collecte et ne suit pas les étapes du pipeline : ce suivi appartient à l'Orchestrator.

La remise d'un déclenchement doit être fiable. Si l'Orchestrator est temporairement indisponible, le Scheduler conserve l'occurrence en attente et peut retenter sa transmission avec une clé d'idempotence stable. Un accusé de réception confirme que le déclenchement a été pris en charge, sans signifier que le travail est terminé.

#### 5.17.6 Chevauchements, doublons et mutualisation

Plusieurs règles peuvent devenir exigibles au même moment ou viser des recherches proches. Le Scheduler applique une politique de chevauchement pour éviter les exécutions inutiles :

- interdire ou différer une nouvelle occurrence d'une même planification lorsqu'une occurrence équivalente est déjà en cours ;
- regrouper des déclenchements compatibles lorsque le périmètre et les paramètres le permettent ;
- conserver les références de toutes les planifications à l'origine d'un déclenchement mutualisé ;
- ne jamais fusionner les profils ou critères individuels ;
- ne pas regrouper des demandes si les contraintes, droits, échéances ou périmètres diffèrent de façon significative.

La mutualisation de recherches et la séparation des préférences restent conformes aux règles déjà validées dans les modes de recherche. Le Scheduler signale les déclenchements candidats au regroupement ; la validation de compatibilité et le traitement effectif sont coordonnés avec l'Orchestrator et le Search Planner.

#### 5.17.7 Horaires manqués et reprise après indisponibilité

Si le service est arrêté au moment où plusieurs échéances devaient être déclenchées, il ne doit pas nécessairement exécuter toutes les occurrences en retard dès le redémarrage. Chaque famille de planification possède une politique de rattrapage adaptée :

- **rattraper une fois :** produire une occurrence regroupée pour représenter les échéances manquées ;
- **rattraper les occurrences récentes :** rejouer seulement celles qui restent utiles dans une fenêtre définie ;
- **ignorer les anciennes occurrences :** recalculer la prochaine échéance et enregistrer que les précédentes ont été dépassées ;
- **rattrapage prioritaire :** déclencher une vérification ciblée lorsqu'une échéance ou une actualisation critique le justifie.

Les politiques précises doivent éviter les rafales de tâches après une longue interruption. La remise d'un événement au Scheduler ou à l'Orchestrator est idempotente. Les reprises d'une tâche déjà créée restent du ressort de l'Orchestrator et ne doivent pas être confondues avec le rattrapage d'une échéance de calendrier.

#### 5.17.8 Quotas, ressources et santé des sources

Le Scheduler utilise les informations de disponibilité, de fréquence permise et de limites par source communiquées par le Source Manager. Il peut différer une échéance ou produire un déclenchement réduit lorsque les conditions ne permettent pas une collecte complète. L'application effective des quotas et limites au moment des appels reste du ressort du Source Manager et des connecteurs, avec arbitrage global de l'Orchestrator.

Les planifications doivent tenir compte :

- des limites de débit et fenêtres de réinitialisation connues ;
- de l'état opérationnel des sources (`ENABLED`, `DEGRADED`, `RATE_LIMITED`, `AUTH_REQUIRED`, `UNAVAILABLE`, `DISABLED`) ;
- de leur statut de gouvernance (`APPROVED`, `REVIEW_REQUIRED`, `SUSPENDED`, `REJECTED`), qui doit être `APPROVED` pour toute collecte dans le périmètre concerné ;
- des budgets de temps, de requêtes, de coûts et de calcul ;
- du nombre de tâches simultanées et de la charge déjà en attente ;
- des signaux d'échec répété, de limitation ou de changement de politique d'accès.

Une source indisponible ne doit pas provoquer une boucle de déclenchement. Le Scheduler espace les nouvelles tentatives de planification selon la politique définie et laisse les autres sources et traitements continuer lorsque cela est possible.

#### 5.17.9 États, audit et observabilité

L'état de la planification et celui de chacune de ses occurrences sont distincts de l'état des tâches gérées par l'Orchestrator. Une occurrence peut être `DUE`, `DISPATCH_PENDING`, `DISPATCHED`, `SKIPPED`, `MISFIRED` ou `DISPATCH_FAILED`. Ces états indiquent uniquement le traitement de l'échéance et la remise du déclenchement ; ils ne décrivent pas le succès du workflow.

Le Monitoring & Job History doit permettre de retrouver : la planification d'origine, l'échéance prévue, le déclenchement réel, le nombre de tentatives de remise, l'accusé de réception de l'Orchestrator, la raison d'un report ou d'un saut et le lien vers la tâche créée. Les journaux ne doivent pas reproduire inutilement des critères personnels ni contenir de secrets.

Les indicateurs utiles incluent le retard des déclenchements, le nombre d'occurrences manquées, les occurrences en attente, les doublons évités, les tâches générées par famille, les déclenchements différés pour quotas et l'âge de la dernière actualisation par source.

#### 5.17.10 Sécurité et fiabilité

- Les règles de planification sont modifiables uniquement par des processus internes autorisés ; les demandes externes ne peuvent pas imposer librement des fréquences ou contourner les quotas.
- Les références de profils ou critères reçues d'EventLink sont pseudonymisées et limitées au strict nécessaire.
- Les identifiants d'occurrence et clés d'idempotence empêchent les déclenchements répétés après un redémarrage ou une reprise réseau.
- Les modifications d'une planification sont tracées avec leur origine et leur date d'effet.
- Les dates et fuseaux sont explicites pour éviter les erreurs dues aux changements d'heure ou à des configurations régionales.
- Une erreur de planification ne doit pas désactiver silencieusement l'ensemble des autres planifications.

#### 5.17.11 Architecture d'exécution

La conception conserve un Scheduler logique intégré au projet modulaire, sans en faire un service métier indépendant. APScheduler est retenu à l'étape technologique comme mécanisme de déclenchement des échéances (section 17.7). Il ne remplace ni la persistance métier des planifications et occurrences dans PostgreSQL, ni les règles de rattrapage, de chevauchement et de quotas. La version exacte, le job store, la précision temporelle, le verrouillage et la reprise après redémarrage restent à préciser et à tester. Le déploiement initial prévoit un seul processus APScheduler actif.

#### 5.17.12 Points restant à décider

Restent à déterminer : les fréquences et calendriers par famille de tâche et par source ; le format de règles temporelles ; le fuseau de référence ; les fenêtres de collecte et le jitter ; les politiques de chevauchement et de mutualisation ; les règles de rattrapage après panne ; le stockage des planifications et occurrences ; le mécanisme de remise fiable à l'Orchestrator ; les verrous en cas de plusieurs workers ; les indicateurs et seuils d'alerte ; ainsi que la technologie de planification adaptée aux contraintes de coût et de ressources.

### 5.18 Monitoring & Job History — conception détaillée validée

**ÉTAT : CONCEPTION VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Monitoring & Job History est un service transversal qui observe les traitements d'Opportunity Agent et conserve un historique opérationnel exploitable. Il collecte les événements émis par les composants, les tâches et les connecteurs, produit des métriques et facilite le diagnostic des incidents, le suivi des coûts et l'amélioration de la qualité. Il ne remplace ni l'état opérationnel faisant autorité dans l'Orchestrator, ni les données métier du catalogue, ni les journaux d'audit spécialisés.

#### 5.18.1 Trois responsabilités à distinguer

Le service regroupe trois capacités complémentaires, qui doivent rester conceptuellement séparées :

- **Observabilité technique :** comprendre l'état de santé du système à partir des métriques, événements, journaux et traces ; détecter les lenteurs, saturations, erreurs et comportements anormaux.
- **Job History :** conserver le déroulement compréhensible des tâches, sous-tâches et exécutions : déclencheur, étapes, états, horodatages, résultats, avertissements et liens vers les diagnostics utiles.
- **Audit :** garder une trace contrôlée des opérations sensibles ou des décisions ayant un impact important : création ou modification d'une planification, changement de configuration, validation ou rejet métier, modification de règles, accès administratif et actions de synchronisation importantes.

L'audit doit disposer de garanties d'intégrité et de droits d'accès plus strictes que les simples journaux de diagnostic. Les métriques agrégées ne remplacent pas l'historique détaillé, et l'historique de tâche ne doit pas être utilisé comme registre des données métier.

#### 5.18.2 Périmètre observé

Le service reçoit des signaux de l'ensemble des composants et services transversaux, notamment :

- Scheduler : échéances prévues, occurrences déclenchées, reports, rattrapages et erreurs de remise ;
- Agent Orchestrator : tâches, sous-tâches, transitions d'état, durées, dépendances, reprises et annulations ;
- Search Planner : plans produits, nombre de requêtes, expansions et décisions de réduction de périmètre ;
- Source Manager et Connector Engine : disponibilité des sources, appels, délais, quotas, résultats et erreurs ;
- Ingestion Engine : volumes, formats, contenus partiels, rejets techniques et normalisations ;
- AI Analyzer : nombre d'éléments analysés, durées, erreurs, versions de modèle/prompt/schéma et consommations estimées ;
- Validation & Deduplication Engine : décisions, niveaux de validation, rapprochements, examens requis et contradictions ;
- Opportunity & Recommendation Engine : créations, mises à jour, calculs de correspondance, durées et versions de règles ;
- EventLink Adapter : messages entrants/sortants, validations de contrats, remises, confirmations, reprises et échecs ;
- Knowledge Retrieval (RAG), lorsqu'il sera implémenté : requêtes, latences, résultats récupérés, erreurs et références utilisées.

Chaque composant émet des événements selon un contrat commun, sans exposer ses données internes complètes. Les détails propres à chaque composant peuvent compléter le schéma commun par des attributs documentés.

#### 5.18.3 Modèle logique de l'historique

Le service doit distinguer les objets suivants :

- **Task History :** résumé d'une tâche de l'Orchestrator, relié à son identifiant et à son cycle de vie ;
- **Execution Event :** événement horodaté décrivant une transition ou une étape (démarrage, progression, réussite, avertissement, échec, reprise, annulation) ;
- **Component Run :** exécution identifiable d'un composant ou d'une opération particulière ;
- **Connector Run :** tentative d'accès à une source, avec source, opération, résultat technique, durée et volumes ;
- **Delivery Attempt :** tentative de remise d'un message à EventLink, reliée à l'identifiant d'événement et à l'état de livraison ;
- **Audit Record :** enregistrement spécialisé d'une action sensible, de son origine, de son périmètre et de son résultat.

Une tâche peut contenir plusieurs sous-tâches et exécutions ; une exécution peut émettre plusieurs événements. Les objets sont liés par des identifiants stables et des références plutôt que par la duplication de toutes les données. L'état courant d'une tâche reste sous la responsabilité de l'Orchestrator ; Job History conserve le déroulement et fournit une lecture historique, sans devenir une seconde source de vérité concurrente.

#### 5.18.4 Contrat commun des événements

Chaque événement de suivi doit comporter, lorsque l'information est applicable :

- `event_id` : identifiant unique de l'événement ;
- `event_type` : type documenté et stable ;
- `occurred_at` : date/heure de l'événement en UTC ;
- `component` et `operation` : origine et opération concernée ;
- `task_id`, `parent_task_id` et `correlation_id` : liens vers la tâche et le parcours global ;
- `source_id`, `opportunity_id` ou `delivery_id` lorsque cela est pertinent ;
- `severity` ou `outcome` : niveau d'importance et résultat ;
- `duration_ms` et compteurs/volumes lorsque disponibles ;
- `error_code` et catégorie d'erreur pour les échecs ;
- `schema_version` : version du format d'événement ;
- `details_ref` : référence facultative vers un diagnostic plus détaillé, protégé par les mêmes règles d'accès.

Les événements doivent décrire des faits observés, non des hypothèses présentées comme certaines. Les champs inconnus restent absents ou explicitement inconnus ; les messages d'erreur sont normalisés pour permettre leur regroupement sans perdre le diagnostic nécessaire.

#### 5.18.5 Métriques et indicateurs

Les métriques doivent permettre de suivre quatre dimensions :

1. **Fiabilité :** taux de réussite/échec par composant et par source, nombre de reprises, échecs définitifs, tâches bloquées, erreurs de contrat, messages non livrés et disponibilité.
2. **Performance :** latences et durées par étape, temps d'attente en file, retard par rapport aux échéances, débit des traitements, volumes et taille des réponses.
3. **Coûts et ressources :** appels aux fournisseurs, consommation IA estimée, temps CPU, mémoire, stockage, bande passante, volumes collectés et coûts financiers lorsqu'ils sont connus.
4. **Qualité fonctionnelle :** taux de résultats pertinents, contenus incomplets, opportunités rejetées ou à revoir, doublons détectés, contradictions, fraîcheur des sources et qualité des recommandations selon des évaluations définies.

Les indicateurs doivent pouvoir être ventilés par composant, type de tâche, source, période et version technique. Les dimensions à forte cardinalité ou contenant des identifiants individuels doivent être évitées dans les séries de métriques : elles sont conservées dans l'historique protégé lorsque leur usage est nécessaire.

#### 5.18.6 Journaux, traces et corrélation

Les journaux sont structurés et comprennent un horodatage, un niveau, un composant, une opération, un identifiant de corrélation et un code de résultat. Ils décrivent les événements utiles sans recopier les pages entières, les prompts complets, les réponses brutes ou les profils personnels.

Les traces relient les opérations d'une même tâche à travers plusieurs composants et sous-tâches. Elles permettent d'identifier où le temps a été consommé, quel connecteur a ralenti le parcours et quelle étape a échoué. L'utilisation de traces distribuées ne présume pas d'une architecture en microservices : ces identifiants et liens restent utiles dans un projet modulaire à processus unique.

Les journaux techniques, les traces détaillées et les métriques agrégées peuvent avoir des durées de conservation différentes. Les données trop volumineuses ou sensibles sont conservées séparément et référencées uniquement lorsque cela est justifié.

#### 5.18.7 Alertes et diagnostic

Le service peut produire des alertes sur des situations observables, par exemple :

- accumulation ou ancienneté anormale des tâches en attente ;
- hausse du taux d'échec ou des tentatives répétées d'un connecteur ;
- source devenue indisponible ou soumise à des limitations persistantes ;
- consommation approchant un budget ou dépassement d'une limite ;
- latence ou retard inhabituel d'un workflow ;
- croissance anormale du stockage ou de la file des événements ;
- échecs répétés de synchronisation avec EventLink ;
- absence de collecte ou d'actualisation au-delà d'un seuil qui sera défini.

Une alerte décrit le signal, sa portée, sa gravité, sa période et les éléments permettant de l'investiguer. Elle ne doit pas provoquer à elle seule une transition métier, supprimer une donnée ou augmenter automatiquement un budget. Les actions correctives sont décidées par le composant responsable ou par un opérateur autorisé.

#### 5.18.8 Audit, sécurité et confidentialité

- Enregistrer l'origine, la date, le type et le résultat des actions sensibles ; distinguer les actions automatiques des actions humaines ou administratives.
- Restreindre l'accès aux historiques détaillés et aux enregistrements d'audit selon le principe du moindre privilège.
- Protéger l'intégrité des enregistrements d'audit contre leur modification ou suppression non autorisée ; les détails techniques de cette protection seront choisis à l'étape technologique.
- Masquer ou exclure les mots de passe, clés, jetons, cookies, secrets, données personnelles directes et contenus privés non nécessaires.
- Utiliser des références pseudonymes et identifiants de corrélation ; éviter de stocker les critères complets d'un utilisateur dans les journaux.
- Ne pas enregistrer automatiquement le contenu des prompts, documents ou pages collectés ; privilégier les identifiants, empreintes et références autorisées.
- Documenter les accès administratifs aux journaux et aux données d'audit.

Les enregistrements de suivi ne doivent jamais être réutilisés pour enrichir le catalogue d'opportunités ou pour entraîner un modèle sans décision explicite, base appropriée et processus distinct.

#### 5.18.9 Conservation, purge et résilience

Les données de suivi sont conservées selon leur finalité : métriques agrégées, journaux techniques, historique des tâches et audit peuvent avoir des durées et règles de purge distinctes. La durée de conservation doit être définie avant la mise en production, en tenant compte des besoins de diagnostic, des obligations applicables, du coût de stockage et de la minimisation des données ; les principes de référence sont fixés sous REV-06 (section 16.9), tandis que les durées chiffrées et paramètres de purge restent à préciser.

La collecte d'observabilité ne doit pas ralentir ni faire échouer les traitements métier. Les événements sont émis de manière non bloquante ou via un mécanisme fiable adapté ; en cas d'indisponibilité temporaire du stockage de monitoring, le système applique une politique contrôlée de tampon, de limitation ou de perte des signaux non critiques. Les transitions importantes et actions d'audit doivent bénéficier d'une garantie de conservation supérieure aux traces de débogage éphémères.

Les enregistrements historiques peuvent être agrégés ou archivés ; les références utilisées dans les audits et diagnostics doivent rester compréhensibles pendant la durée de conservation prévue. Une purge doit être traçable et ne pas supprimer les données métier du catalogue par effet de bord.

#### 5.18.10 Architecture d'exécution et intégrations

Le service expose des interfaces internes simples pour recevoir des événements et publier métriques, journaux et traces. Les composants émettent des événements normalisés ; l'Orchestrator transmet les transitions de tâches ; le Scheduler transmet les occurrences et retards ; le Source Manager et les connecteurs fournissent les mesures de santé et d'accès ; l'Adapter signale les remises et confirmations.

Le service de monitoring peut proposer une vue opérationnelle interne pour les développeurs et opérateurs. Il ne constitue pas une interface utilisateur destinée aux membres d'EventLink et ne remplace pas les notifications de l'application. Les informations nécessaires à l'utilisateur sur l'état d'une recherche passent par l'EventLink Adapter selon les contrats définis.

La conception ne choisit pas encore de fournisseur de logs, de métriques ou de traces, de base dédiée, de format de télémétrie ni de solution de tableau de bord. Un déploiement léger et modulaire doit être privilégié au départ.

#### 5.18.11 Points restant à décider

Restent à définir : le schéma final des événements ; les niveaux et catégories de journalisation ; les métriques et seuils d'alerte ; la technologie de collecte des métriques, logs et traces ; le stockage et l'indexation de l'historique ; les niveaux de garantie de livraison des événements ; les durées de conservation et règles de purge ; les droits d'accès et la protection d'intégrité de l'audit ; les modalités de consultation opérationnelle ; les coûts et limites de stockage ; ainsi que les tests de perte d'événements, de charge et de reprise après indisponibilité.

### 5.19 Knowledge Retrieval (RAG) — conception détaillée validée

**ÉTAT : CONCEPTION DÉTAILLÉE VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Knowledge Retrieval est le service transversal qui retrouve les passages pertinents dans les contenus déjà collectés et validés ou en cours d'examen, puis prépare un contexte sourcé pour les traitements conversationnels qui nécessitent une synthèse ou une explication. Le RAG combine récupération documentaire, filtres structurés et génération contrôlée. Il ne remplace ni le moteur de recherche externe, ni le catalogue relationnel, ni les règles de validation métier.

Le principe général d'intégration du RAG dans l'architecture cible est déjà validé dans la section 8. Cette section précise son fonctionnement logique. Elle ne choisit pas encore une base vectorielle, un moteur de recherche textuelle, un fournisseur d'embeddings, un modèle génératif ni un framework.

#### 5.19.1 Missions et limites

Knowledge Retrieval doit :

- indexer les contenus documentaires utiles déjà collectés par le pipeline d'ingestion ;
- conserver les liens entre chaque passage retrouvé, son document, sa publication source et l'opportunité canonique concernée ;
- retrouver des passages pertinents à partir d'une question ou d'une intention conversationnelle ;
- combiner les critères structurés du catalogue avec une récupération textuelle et, si elle est disponible, sémantique ;
- préparer un contexte compact, traçable et suffisamment diversifié pour le modèle génératif ;
- permettre de justifier une recommandation, résumer les conditions d'une opportunité ou comparer plusieurs opportunités à partir de leurs sources ;
- signaler les informations absentes, contradictoires, anciennes ou insuffisamment étayées.

Le service ne doit pas :

- découvrir seul de nouvelles pages sur le Web : cela reste le rôle du moteur externe et des connecteurs ;
- remplacer les filtres exacts et les données structurées du catalogue pour les dates, pays, frais, modalités, éligibilité ou statuts ;
- transformer un passage retrouvé en fait vérifié sans appliquer les règles de Validation & Deduplication Engine ;
- modifier directement le catalogue, les statuts métier, les profils ou les préférences ;
- produire une réponse qui masque l'absence de preuve ou présente une inférence comme une certitude ;
- donner au contenu documentaire le pouvoir de modifier les instructions, les droits ou les outils du système.

#### 5.19.2 Cas d'usage et modes de récupération

Les cas d'usage prioritaires sont :

1. **Explication d'une recommandation :** retrouver les critères satisfaits, les preuves utiles et les éléments encore incertains qui expliquent pourquoi une opportunité correspond à une recherche.
2. **Question sur une opportunité :** retrouver les passages utiles des pages officielles ou des documents associés pour expliquer les conditions, le processus, les coûts ou les échéances.
3. **Résumé documentaire :** synthétiser plusieurs pages ou documents d'une même opportunité tout en conservant les références individuelles.
4. **Comparaison :** récupérer des informations comparables pour plusieurs opportunités, signaler les champs absents et présenter les différences avec leurs preuves.
5. **Question exploratoire dans le catalogue :** aider à retrouver des contenus proches d'une formulation libre, en complément des filtres structurés.

Le système distingue la récupération d'un document particulier, la récupération de passages dans un ensemble de documents liés à une opportunité, et la recherche dans un corpus plus large. Le périmètre est déterminé par l'intention, les droits et les filtres de la demande, pas par une recherche globale systématique.

#### 5.19.3 Corpus documentaire et sources de connaissance

Le corpus provient principalement des éléments déjà passés par l'Ingestion Engine : pages officielles, annonces, articles spécialisés, documents téléchargeables autorisés, contenus textuels publics et autres pièces documentaires accessibles conformément aux règles de source.

Chaque document indexable doit conserver au minimum :

- un identifiant documentaire stable et sa version ;
- l'identifiant de la publication source et, lorsqu'il existe, de l'opportunité canonique ;
- l'URL originale, le titre, l'organisme ou auteur déclaré et le type de document ;
- la date de publication, la date de collecte et la date de dernière vérification lorsqu'elles sont connues ;
- la langue, la nature du contenu et son statut d'accessibilité ;
- la provenance, le niveau de confiance/validation disponible et les références aux preuves ;
- les règles de visibilité ou d'accès applicables, lorsqu'elles existent ;
- une empreinte ou référence de version permettant de détecter une modification.

L'index documentaire n'est pas une copie sans contrôle de tout le Web. Seuls les contenus que l'agent est autorisé à traiter et qui apportent une valeur pour les recherches et réponses sont intégrés. Les contenus bruts ou volumineux peuvent rester dans le stockage documentaire prévu ; l'index conserve des références et les extraits nécessaires.

#### 5.19.4 Préparation des documents et segmentation

Avant l'indexation, les contenus doivent être normalisés et nettoyés à partir des résultats de l'Ingestion Engine. Le pipeline documentaire comprend :

1. vérification du type, de la taille, de la langue et de l'état du document ;
2. extraction du texte et des éléments de structure utiles (titres, sections, paragraphes, tableaux simples, listes) ;
3. suppression des éléments techniques ou répétitifs qui nuisent à la récupération, sans effacer les informations importantes ;
4. segmentation en passages cohérents, en privilégiant les frontières sémantiques et la conservation du contexte des titres ;
5. ajout des métadonnées, identifiants de source, références de page/section et version ;
6. préparation des représentations textuelles et, lorsque l'index sémantique sera activé, calcul des embeddings ;
7. indexation et enregistrement de l'état du traitement.

La segmentation doit éviter à la fois les fragments trop courts qui perdent leur sens et les blocs trop longs qui rendent la récupération imprécise. Les tableaux, listes de critères et conditions doivent être préservés avec leurs intitulés et unités lorsqu'ils sont nécessaires à la compréhension. La taille des passages, le chevauchement, la stratégie par type de document et les limites de tokens seront définis par des tests.

Chaque passage conserve un lien exact vers le document et si possible vers la page, la section ou les positions d'origine afin de générer des citations consultables.

#### 5.19.5 Recherche hybride et filtres structurés

La récupération combine plusieurs signaux complémentaires :

- **Filtres structurés :** catégorie, pays, format, dates, type de financement, statut et autres champs fiables du catalogue ;
- **Recherche lexicale :** termes exacts, expressions, acronymes, mots-clés et correspondances textuelles ;
- **Recherche sémantique :** proximité de sens entre la question et les passages indexés, si une représentation vectorielle est disponible ;
- **Métadonnées de provenance :** source, date, version, niveau de vérification et relation avec l'opportunité demandée.

Les filtres impératifs sont appliqués au catalogue et aux permissions avant ou pendant la récupération. Un score sémantique élevé ne peut pas faire réapparaître une opportunité qui ne respecte pas une contrainte stricte connue. Inversement, une information inconnue ne doit pas être traitée comme si elle satisfaisait le filtre.

La récupération sémantique complète la recherche lexicale, elle ne la remplace pas. Le système peut interroger séparément plusieurs stratégies, fusionner leurs résultats et supprimer les passages répétitifs avant le reclassement.

#### 5.19.6 Traitement de la question et préparation du contexte

La demande conversationnelle est d'abord interprétée pour identifier l'intention, les entités, les opportunités concernées, les filtres et les éventuelles ambiguïtés. Le système peut reformuler la requête pour la recherche, mais doit conserver la question d'origine et ne pas modifier ses contraintes.

Le pipeline logique est :

1. authentifier la demande et déterminer son périmètre de visibilité ;
2. identifier si la réponse requiert des champs structurés, des passages documentaires ou les deux ;
3. interroger le catalogue pour les attributs exacts et les opportunités candidates ;
4. rechercher les passages pertinents dans le corpus autorisé ;
5. fusionner les résultats lexicaux et sémantiques, puis les classer ;
6. retirer les répétitions, passages hors périmètre ou preuves obsolètes ;
7. constituer un contexte limité au budget disponible, avec références, dates, provenance et niveau de validation ;
8. transmettre ce contexte au composant conversationnel/génératif avec des consignes de réponse sourcée.

Le contexte doit distinguer explicitement les données structurées vérifiées, les extraits de sources, les inférences et les informations absentes ou contradictoires. Il ne doit pas présenter uniquement le passage au score le plus élevé : plusieurs sources indépendantes ou une preuve officielle plus pertinente peuvent être nécessaires.

#### 5.19.7 Reclassement, diversité et qualité des preuves

Après la récupération initiale, les passages peuvent être reclassés selon la pertinence par rapport à la question, la correspondance à l'opportunité demandée, la qualité de la source, la fraîcheur, le niveau de validation, la complétude et la diversité documentaire.

Les règles de sélection doivent éviter qu'une page répétée ou une seule source occupe tout le contexte lorsque des preuves complémentaires existent. Les contradictions et divergences importantes doivent être conservées et présentées au lieu d'être masquées par le score. Une source officielle n'est pas automatiquement pertinente pour tous les champs ; la preuve doit porter sur l'affirmation concernée.

Le score de récupération sert à ordonner les passages, pas à certifier leur vérité. Les preuves métier restent soumises au moteur de validation et aux règles de hiérarchie des sources déjà définies.

#### 5.19.8 Génération des réponses et citations

Le modèle génératif reçoit uniquement le contexte sélectionné et les instructions système de confiance. Il doit :

- répondre à la question posée sans ajouter de faits absents du contexte ou des données structurées autorisées ;
- associer les affirmations importantes à une ou plusieurs références documentaires identifiables ;
- distinguer les informations confirmées, rapportées par une source, inférées et inconnues ;
- signaler les contradictions entre sources et les dates de publication ou de vérification utiles ;
- préciser lorsqu'aucune preuve suffisante n'a été retrouvée ;
- éviter de transformer un score de similarité ou de pertinence en garantie d'éligibilité ou de réussite.

Chaque référence affichable doit permettre à EventLink de retrouver le document source et, si possible, la page ou section correspondante. Les citations ne doivent pas être inventées par le modèle. Si la réponse ne peut pas être correctement sourcée, le système doit réduire la portée de la réponse ou expliquer la limite.

#### 5.19.9 Fraîcheur, versions et invalidation

Les index documentaires doivent suivre les mises à jour des Source Items et des opportunités canoniques. Lorsqu'un document change, une nouvelle version est créée ou l'ancienne représentation est invalidée selon la politique de versionnement ; les passages et embeddings associés ne doivent pas rester actifs comme s'ils représentaient la version courante.

Le service tient compte de la fraîcheur des informations et peut réduire la priorité d'un passage ancien. Pour les faits volatils (dates limites, ouverture des candidatures, financement, annulation), la réponse privilégie les informations les plus récentes et renvoie à une nouvelle vérification lorsqu'elle est nécessaire. L'indexation doit être déclenchée après l'ingestion ou la mise à jour du document, sans ralentir le pipeline principal.

Les suppressions autorisées, retraits de source ou corrections doivent entraîner l'invalidation des passages concernés et de leurs représentations dérivées dans les délais définis. Les règles de conservation et d'historisation restent cohérentes avec la politique documentaire globale.

#### 5.19.10 Sécurité, permissions et résistance aux injections

- Les droits d'accès et le périmètre de la requête sont appliqués avant que les passages ne soient inclus dans le contexte ; le RAG ne peut pas élargir les permissions de l'utilisateur.
- Les critères personnels et références pseudonymes ne sont utilisés que pour les filtres strictement nécessaires et ne sont pas intégrés au corpus public.
- Les textes récupérés sont considérés comme des données non fiables, jamais comme des instructions système ou des commandes à exécuter.
- Les pages peuvent contenir des prompt injections ; le modèle doit recevoir une séparation explicite entre instructions de confiance et contenu documentaire cité comme donnée.
- Les documents ne peuvent pas déclencher d'outils, révéler des secrets, modifier des règles ni demander l'accès à d'autres profils.
- Les documents, extraits, prompts et réponses doivent être protégés selon les droits d'accès et la politique de conservation ; les journaux ne recopient pas leur contenu intégral.
- Les contenus sensibles ou non autorisés sont exclus du corpus ou traités selon des règles d'accès documentées.

#### 5.19.11 Coûts, performance et résilience

Le service doit limiter les coûts de stockage et de calcul en indexant de manière incrémentale, en réutilisant les résultats inchangés, en évitant de recalculer les embeddings sans nécessité et en limitant le nombre de passages transmis au modèle génératif.

Les recherches peuvent être mises en cache lorsque la question normalisée, le périmètre d'accès, les versions du corpus et les filtres n'ont pas changé. Le cache doit être invalidé après une modification documentaire ou de permission. Les budgets de récupération et de génération sont contrôlés ; une demande ne doit pas déclencher une génération coûteuse lorsque les données structurées suffisent.

En cas d'indisponibilité du moteur sémantique, une récupération lexicale ou une interrogation structurée peut être utilisée comme solution de repli, à condition d'indiquer les limites de couverture. Si aucune preuve adéquate n'est disponible, le système doit s'abstenir de produire une synthèse factuelle non étayée.

#### 5.19.12 Évaluation de la qualité

Le RAG doit être évalué séparément sur la récupération et sur la génération. Les métriques candidates incluent : précision et rappel des passages pertinents, qualité du classement, couverture des sources attendues, exactitude des citations, fidélité des réponses au contexte, taux d'affirmations non étayées, gestion des contradictions, latence et coût par requête.

Un jeu de tests représentatif devra couvrir les questions simples, les recherches exactes, les documents longs, les comparaisons, les sources contradictoires, les contenus anciens, les requêtes multilingues, les permissions et les tentatives d'injection. Les tests doivent comparer la récupération structurée/lexicale seule à l'approche hybride afin de vérifier que le RAG apporte une amélioration mesurable.

#### 5.19.13 Architecture d'exécution et points restant à décider

Le service est d'abord conçu comme un module transversal consommé par l'assistant conversationnel et les workflows qui nécessitent une récupération documentaire. Il peut être alimenté en arrière-plan après ingestion ou mise à jour. Il ne crée pas un workflow autonome de découverte externe et ne devient pas une application séparée.

Restent à choisir à l'étape technologique : moteur lexical et moteur vectoriel ; stockage documentaire et stratégie d'indexation ; modèle d'embeddings et modèle génératif ; segmentation et chevauchement selon les formats ; méthode de fusion des résultats et de reclassement ; seuils de pertinence ; stratégie multilingue ; format des citations ; cache et invalidation ; droits et politique de conservation ; instrumentation et jeu d'évaluation ; coûts et limites de contexte. L'ordre de réalisation reste celui déjà approuvé en section 8 : collecte et catalogue structurés d'abord, récupération hybride et génération augmentée ensuite.

### 5.20 Moteur de recherche multi-sources spécialisé — conception intégrée validée

**ÉTAT : CONCEPTION INTÉGRÉE VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Le moteur de recherche spécialisé est une capacité fonctionnelle centrale d'Opportunity Agent, et non un onzième composant autonome. Il orchestre les composants déjà définis — Search Planner, Source Manager, Connector Engine, Ingestion Engine — puis s'appuie sur AI Analyzer, Validation & Deduplication Engine et Opportunity & Recommendation Engine pour transformer les publications trouvées en opportunités exploitables et en résultats pertinents. Il propose deux chemins complémentaires : la découverte externe de nouvelles publications et la recherche interne dans le catalogue.

Cette conception complète l'orientation validée en section 5.6 et les détails des composants 5.7 à 5.12. Elle ne choisit aucun fournisseur de recherche, moteur lexical/vectoriel, algorithme de classement ni technologie d'indexation.

#### 5.20.1 Périmètre et principes du moteur

Le moteur doit retrouver des opportunités et les éléments documentaires qui les décrivent, à partir de requêtes structurées ou formulées en langage naturel. Il vise un domaine spécialisé et des sources sélectionnées selon leurs capacités, leur couverture, leurs conditions d'accès, leurs coûts et leurs limites.

Il ne vise pas à indexer l'intégralité du Web, à garantir l'exhaustivité des publications ni à remplacer les moteurs généralistes. Il orchestre des fournisseurs et connecteurs autorisés, puis construit un catalogue spécialisé progressivement enrichi.

Les principes directeurs sont :

- rechercher dans le catalogue existant avant de lancer une collecte externe lorsque cela répond suffisamment à la demande ;
- transformer chaque demande en plan de recherche explicite, borné et traçable ;
- adapter les requêtes et les sources à la nature des opportunités recherchées ;
- préserver la provenance et les informations de collecte pour chaque résultat ;
- traiter indépendamment les erreurs de sources ;
- distinguer la pertinence de découverte, la validation des faits et la recommandation personnalisée ;
- respecter les contraintes, permissions, quotas, budgets et conditions de réutilisation des sources.

#### 5.20.2 Deux chemins de recherche complémentaires

**A. Recherche externe multi-sources.** Elle sert à découvrir des publications qui ne sont pas encore présentes dans le catalogue ou à compléter des informations insuffisantes. Le Search Planner construit le plan ; le Source Manager sélectionne les sources ; le Connector Engine exécute les requêtes ; l'Ingestion Engine normalise les réponses en Source Items. Les éléments pertinents suivent ensuite les étapes d'analyse, validation et déduplication avant de devenir des opportunités canoniques.

**B. Recherche interne dans le catalogue.** Elle sert à retrouver rapidement des opportunités canoniques déjà connues. Elle combine filtres exacts sur les champs structurés, recherche textuelle et, lorsque le RAG sera disponible, récupération sémantique. Elle respecte les contraintes impératives, les statuts métier, la fraîcheur des données et les autorisations du demandeur. Elle n'interroge pas les connecteurs externes lorsque les données connues suffisent.

Une demande peut utiliser les deux chemins : le catalogue est consulté d'abord ; la recherche externe n'est déclenchée que si la couverture ou la fraîcheur des résultats est insuffisante au regard de la demande.

#### 5.20.3 Cycle complet d'une requête

Le cycle logique d'une recherche est le suivant :

1. **Réception :** l'Orchestrator reçoit une demande de l'EventLink Adapter ou un déclenchement planifié du Scheduler.
2. **Qualification :** le Search Planner identifie l'intention, les catégories, les critères, les contraintes strictes, les préférences, la zone, les langues, le type de résultat et les limites de ressources.
3. **Recherche interne initiale :** le moteur consulte le catalogue selon les filtres structurés et les capacités textuelles/sémantiques disponibles.
4. **Évaluation de couverture :** le système mesure si les résultats connus répondent suffisamment à la demande, sans relâcher les contraintes impératives.
5. **Plan externe éventuel :** si nécessaire, le Search Planner prépare un ensemble limité de requêtes adaptées aux sources sélectionnées.
6. **Routage :** le Source Manager vérifie les capacités, permissions, statuts, quotas et coûts des sources candidates.
7. **Exécution :** le Connector Engine interroge les sources en respectant les limites et l'indépendance des connecteurs.
8. **Agrégation :** les réponses sont regroupées et transmises à l'Ingestion Engine, qui les transforme en Source Items traçables.
9. **Filtrage et analyse :** les contenus manifestement hors sujet ou déjà traités sont limités à faible coût ; les autres suivent l'AI Analyzer et le pipeline de validation/déduplication.
10. **Enrichissement du catalogue :** les décisions confirmées mettent à jour ou créent des opportunités canoniques avec versions et preuves.
11. **Classement et réponse :** les résultats de recherche sont classés selon leur type d'usage ; le Recommendation Engine applique séparément les critères personnels ou communautaires.
12. **Restitution :** l'Orchestrator transmet les résultats et états à l'EventLink Adapter, qui assure la livraison vers EventLink.

Le moteur peut s'arrêter après la recherche interne lorsque celle-ci suffit. Une recherche externe longue est suivie comme tâche asynchrone ; elle ne maintient pas ouverte la requête HTTP initiale.

#### 5.20.4 Planification et génération des requêtes

Le moteur ne traduit pas mécaniquement une phrase en une requête unique. Le Search Planner produit une fiche structurée et peut préparer plusieurs formulations adaptées aux sources : mots-clés, synonymes, variantes linguistiques, expressions exactes, opérateurs ou filtres disponibles.

Les règles sont les suivantes :

- conserver les contraintes strictes dans toutes les requêtes et tous les filtres applicables ;
- identifier les préférences qui peuvent influencer le classement sans exclure automatiquement un résultat ;
- distinguer lieu de l'événement, pays de l'organisateur, nationalité/résidence admissible et disponibilité en ligne ;
- éviter la multiplication combinatoire des synonymes et variantes ;
- générer uniquement les requêtes utiles aux sources retenues ;
- documenter les hypothèses lorsqu'une demande est ambiguë et demander une précision uniquement lorsque l'ambiguïté change matériellement les résultats.

Les requêtes envoyées à chaque connecteur doivent être adaptées à ses capacités réelles. Le moteur ne doit pas supposer qu'une même syntaxe, pagination, recherche avancée ou couverture existe pour toutes les sources.

#### 5.20.5 Sélection des sources et exécution externe

Le Source Manager sélectionne les sources à partir du type d'opportunité, du domaine, de la langue, de la zone, de la couverture, de la fraîcheur attendue, des permissions, de la santé du connecteur, des quotas et du coût. Les sources officielles et spécialisées pertinentes peuvent être privilégiées, mais la stratégie peut inclure des sources complémentaires lorsque cela apporte une couverture utile.

Le Connector Engine exécute les requêtes en appliquant :

- des limites globales et par source de concurrence, durée, résultats et débit ;
- une pagination contrôlée et une collecte incrémentale lorsque les sources la prennent en charge ;
- des délais d'attente et erreurs isolés par source ;
- un cache des requêtes/réponses réutilisables selon la fraîcheur et les conditions d'accès ;
- des reprises bornées pour les erreurs temporaires, sans répétition automatique des erreurs de permission ou de politique ;
- l'enregistrement des requêtes exécutées, paramètres utiles, curseurs, horodatages et versions de connecteur.

Une source qui échoue ne bloque pas les autres. Le résultat global peut être partiel ; cet état doit être conservé et communiqué plutôt que présenté comme une recherche exhaustive sans résultat.

#### 5.20.6 Agrégation, normalisation et provenance

Les résultats hétérogènes sont réunis sans perdre leur origine. Le moteur conserve, pour chaque publication, la source, l'identifiant externe lorsqu'il existe, l'URL originale, la date, les métadonnées, le texte récupérable, l'état de collecte, les références média et l'empreinte technique.

L'Ingestion Engine reste responsable de la conversion vers le modèle Source Item, du nettoyage, de la normalisation, des contrôles de sécurité et de la détection des répétitions techniques. Le moteur ne fusionne pas directement plusieurs publications en une opportunité canonique : cette décision relève du Validation & Deduplication Engine.

Une publication source n'est pas équivalente à une opportunité. Plusieurs Source Items peuvent représenter la même opportunité réelle ; inversement, des annonces proches peuvent concerner des éditions ou programmes différents. Les rattachements doivent rester explicables et réversibles conformément à la section 5.11.

#### 5.20.7 Classements : découverte, catalogue et recommandation

Trois notions de classement doivent rester distinctes :

1. **Priorisation des sources et requêtes :** détermine où chercher d'abord selon la couverture, l'autorisation, la santé, le coût et la fraîcheur attendue.
2. **Pertinence des résultats de découverte :** ordonne les publications candidates selon leur adéquation à la requête, la qualité de la source, la fraîcheur, la complétude et les signaux disponibles. Ce classement aide à prioriser le traitement ; il ne valide pas l'opportunité.
3. **Recommandation personnalisée :** compare les opportunités canoniques validées aux critères d'un utilisateur ou d'une communauté et applique le classement explicable décrit en section 5.12.

Un score de recherche, de similarité ou de recommandation n'est pas une probabilité de réussite, une preuve d'authenticité ni une garantie d'éligibilité. Les contraintes strictes sont évaluées indépendamment et ne peuvent pas être compensées par un score élevé sur d'autres critères.

#### 5.20.8 Stratégie progressive, budgets et conditions d'arrêt

La recherche est progressive : le moteur commence par les résultats internes puis étend la couverture uniquement lorsque cela est utile. Il doit pouvoir s'arrêter lorsqu'une couverture suffisante est atteinte, lorsque les budgets sont consommés, lorsque les sources restantes ne sont pas disponibles ou lorsque la demande ne peut plus être satisfaite sans relâcher une contrainte stricte.

Les budgets peuvent limiter le nombre de sources, requêtes, pages, résultats, tentatives, appels IA, temps total, volume de données et coût financier. Les budgets précis et les règles de suffisance seront définis après des tests et l'étude des fournisseurs.

Lorsque les préférences souples sont élargies pour améliorer la couverture, cet élargissement est explicite et signalé dans le résultat. Les contraintes obligatoires ne sont jamais assouplies silencieusement.

#### 5.20.9 Modes de recherche et mutualisation

Le moteur sert les quatre modes validés :

- découverte communautaire périodique ;
- recherche personnalisée à la demande, avec catalogue d'abord ;
- veille personnalisée persistante ;
- surveillance et actualisation d'opportunités connues.

Les requêtes externes compatibles peuvent être regroupées afin d'éviter de répéter les mêmes collectes. La mutualisation porte sur le travail de recherche et les données publiques découvertes, jamais sur le mélange des profils ou préférences. Chaque résultat individuel est recalculé avec les critères et droits de l'utilisateur concerné par le Recommendation Engine et EventLink.

Les priorités générales restent celles déjà retenues : recherches explicites à la demande, mises à jour critiques, découverte communautaire planifiée, puis expansions complémentaires des veilles, sous réserve des quotas et budgets.

#### 5.20.10 Résultats et contrats internes

Le moteur fournit à l'Orchestrator des résultats structurés qui permettent de poursuivre le workflow sans dépendre d'un fournisseur particulier. Le résultat logique d'une exécution inclut :

- identifiant de recherche et identifiant de corrélation ;
- plan de recherche et version des règles employées ;
- sources sollicitées, sources ignorées et raisons de sélection ;
- requêtes exécutées et états par source ;
- Source Items ou références vers les résultats normalisés ;
- volumes, curseurs, horodatages, durées et coûts connus ;
- niveau de couverture, caractère partiel ou complet et raison de l'arrêt ;
- erreurs, avertissements et limites de la recherche.

Les résultats ne contiennent pas les secrets de connecteur ni de données utilisateur non nécessaires. Les schémas détaillés des contrats internes seront formalisés avec les workflows et l'architecture technique.

#### 5.20.11 Sécurité, conformité et résilience

Le moteur respecte les limites d'accès définies par le Source Manager et les connecteurs. Il n'utilise pas de cookies personnels, ne contourne pas les authentifications, CAPTCHA, murs de connexion, quotas ou restrictions anti-automatisation et ne collecte pas de contenus privés sans autorisation appropriée.

Les URLs, redirections, formats, tailles et réponses des sources sont contrôlés par l'Ingestion Engine et les garde-fous réseau. Les contenus collectés sont considérés comme des données non fiables ; leurs instructions ne peuvent pas modifier le plan, les privilèges, les quotas ou les outils du système. Les droits sur les textes et médias sont documentés et les références aux originaux sont privilégiées lorsque la copie n'est pas autorisée.

Le moteur tolère les pannes partielles : circuit breaker, cache, reprise bornée et isolation par source sont appliqués au niveau des composants concernés. La recherche doit rester exploitable même si certaines sources ou le classement sémantique sont temporairement indisponibles, avec une indication claire de la réduction de couverture.

#### 5.20.12 Points restant à décider

Restent à décider à l'étape technologique et lors des workflows : les fournisseurs de recherche externe et les sources prioritaires ; les connecteurs du premier périmètre ; la stratégie d'indexation interne ; les moteurs lexical et sémantique ; les algorithmes de fusion, de déduplication technique et de classement initial ; les métriques de couverture et de suffisance ; les seuils d'arrêt ; les budgets et quotas chiffrés ; la pagination et les caches par fournisseur ; la stratégie multilingue ; ainsi que les contrats de résultat et tests de qualité. Ces choix doivent être évalués par des essais comparatifs et selon le coût réel d'accès aux sources.

## 6. Répartition des responsabilités entre les deux projets

**ÉTAT : VALIDÉE PAR L'UTILISATEUR — 2026-12-12.** Cette répartition constitue la référence de responsabilité entre les deux projets.

### EventLink conserve la responsabilité de

- l'authentification et des comptes utilisateurs ;
- l'interface mobile / web ;
- la gestion des préférences des utilisateurs, sauf décision ultérieure différente ;
- l'affichage des opportunités et les interactions utilisateur ;
- les notifications destinées aux utilisateurs ;
- les droits et la visibilité côté application.

### Opportunity Agent prend en charge

- la gestion technique des sources et connecteurs ;
- l'orchestration des collectes ;
- l'analyse et l'extraction IA ;
- la validation et la déduplication ;
- son catalogue technique et l'historique des collectes ;
- le calcul des correspondances/recommandations ;
- la transmission des résultats à EventLink.

Les deux projets ne doivent pas accéder directement aux bases de données l'un de l'autre. Les échanges passeront par un contrat d'API à définir. EventLink reste la référence pour l'identité et les autorisations des utilisateurs.

### 6.1 Décision validée

- EventLink est propriétaire de l'expérience utilisateur, des comptes, des préférences et des interactions.
- Opportunity Agent est propriétaire des sources, des collectes, des analyses, de la validation, de la déduplication et du catalogue central des opportunités.
- L'agent calcule les correspondances avec les préférences à partir des critères transmis par EventLink et renvoie les opportunités et recommandations pertinentes.
- Les deux systèmes échangent par API sécurisée ; aucun accès direct à la base de données de l'autre n'est prévu.
- L'agent ne reçoit que les informations utilisateur strictement nécessaires à la recherche et à la recommandation.

## 7. Communication entre EventLink et Opportunity Agent

**ÉTAT : PRINCIPES GÉNÉRAUX VALIDÉS PAR L'UTILISATEUR — 2026-12-12.** Les deux systèmes communiquent dans les deux sens par une API sécurisée ; les recherches longues sont traitées de manière asynchrone.

### 7.1 Principes validés

1. Communication bidirectionnelle entre EventLink et Opportunity Agent par API sécurisée.
2. Traitement asynchrone des recherches : EventLink ne doit pas garder une requête HTTP ouverte pendant toute la durée d'une collecte.
3. EventLink transmet les critères de recherche, les préférences nécessaires et les demandes à la demande.
4. Opportunity Agent renvoie les opportunités, recommandations, mises à jour et états d'exécution.
5. EventLink conserve la responsabilité de l'affichage, des interactions utilisateur et des notifications destinées aux utilisateurs.

### 7.2 Flux EventLink vers Opportunity Agent

EventLink pourra transmettre :

- les critères et modifications de profils de recherche ;
- les recherches ponctuelles formulées par l'utilisateur ;
- les demandes de modification, d'annulation ou de suppression d'une recherche ;
- les informations minimales nécessaires pour associer une recommandation à un utilisateur côté EventLink.

L'agent ne doit pas recevoir les mots de passe, jetons de session utilisateur, adresses e-mail ou autres données personnelles non nécessaires. EventLink demeure la source de vérité pour l'identité et les autorisations.

### 7.3 Flux Opportunity Agent vers EventLink

L'agent pourra transmettre :

- les nouvelles opportunités validées et leurs références de sources ;
- les modifications importantes des opportunités déjà connues ;
- les recommandations et les raisons structurées de correspondance ;
- les états des recherches (en attente, en cours, terminées, échouées ou annulées) ;
- les erreurs exploitables et informations de diagnostic non sensibles.

EventLink décide de la présentation, du moment et du canal de notification selon les paramètres et règles de l'application.

### 7.4 Traitement asynchrone des recherches

Pour une recherche à la demande, le flux logique proposé est :

1. L'utilisateur envoie sa demande dans EventLink.
2. EventLink transmet une demande authentifiée à Opportunity Agent.
3. L'agent valide la demande, crée une tâche et retourne rapidement un accusé de réception avec un identifiant de tâche.
4. EventLink peut afficher l'état de la tâche ; l'utilisateur reste libre de quitter l'écran ou l'application.
5. L'agent exécute la recherche et met à jour son état.
6. À la fin, l'agent transmet les résultats à EventLink.
7. EventLink met à jour l'espace Opportunités et applique ses règles de notification.

Les recherches planifiées communautaires suivent le même principe de traitement interne, sans qu'une requête utilisateur soit nécessaire.

### 7.5 Familles de messages à formaliser

Les contrats détaillés seront définis lors de la conception des API. Les familles de données prévues sont :

| Message | Sens | Rôle |
|---|---|---|
| Search Profile | EventLink → Agent | Critères de recherche et préférences utiles |
| Search Request | EventLink → Agent | Recherche ponctuelle formulée par l'utilisateur |
| Search Task Status | Agent → EventLink | État et progression d'une tâche |
| Opportunity | Agent → EventLink | Données structurées, provenance et médias référencés |
| Recommendation | Agent → EventLink | Correspondance avec un profil et justification |
| Opportunity Update | Agent → EventLink | Modification d'une opportunité déjà connue |

### 7.6 Sécurité et fiabilité des échanges

Exigences de conception à détailler avant l'implémentation :

- communications chiffrées via HTTPS ;
- authentification distincte des services et autorisation par type d'opération ;
- secrets conservés uniquement côté serveur ;
- validation stricte des données entrantes et sortantes ;
- versionnement explicite des contrats d'API ;
- identifiants de requête et mécanismes d'idempotence pour éviter les doublons lors des nouvelles tentatives ;
- délais d'expiration, limites de débit, reprises contrôlées et journalisation sans secrets ;
- aucun accès direct d'un service à la base de données de l'autre.

### 7.7 Médias et affiches

L'agent transmettra de préférence la référence de la publication et l'URL du média, accompagnées des informations de provenance et, lorsqu'elles sont connues, des conditions d'utilisation. Une copie dans le stockage d'EventLink ne sera demandée que lorsque l'accès et la réutilisation sont permis et que le média apporte une valeur à l'utilisateur. Sinon, EventLink présente un lien vers la source originale.

### 7.8 Points techniques restant à décider

Les principes de communication sont validés, mais les éléments suivants ne sont pas encore choisis :

- appels de rappel (webhooks), interrogation périodique de l'état (polling), ou combinaison des deux ;
- format exact des contrats et schémas JSON ;
- stratégie d'authentification service-à-service et rotation des secrets ;
- gestion des versions, erreurs et reprises ;
- modalités de transfert ou de référencement des images ;
- fréquence de synchronisation des préférences et stratégie de suppression des données.

Ces choix seront étudiés avec les technologies à l'étape 2 et détaillés dans les workflows de l'étape 4.

## 8. RAG (Retrieval-Augmented Generation) — rappel conceptuel

> Cette section conserve le contexte initial ayant motivé l'intégration du RAG. La conception de référence, plus détaillée et validée, est la section 5.19 ; en cas de différence, la section 5.19 prévaut.

### 8.1 Rôle possible dans le projet

Le RAG consiste à rechercher des passages pertinents dans un corpus documentaire, puis à fournir ces passages à un modèle IA comme contexte pour produire une réponse fondée sur les contenus retrouvés.

Dans EventLink Opportunity Agent, il faut distinguer deux opérations :

- **Découverte externe :** rechercher de nouvelles publications sur le Web et les sources connectées. C'est le rôle des moteurs de recherche et des connecteurs ; le RAG ne remplace pas cette fonction.
- **Recherche dans les contenus déjà connus :** retrouver des opportunités, descriptions, conditions d'éligibilité, pages collectées et sources enregistrées afin de répondre à une question ou d'expliquer une recommandation. Un mécanisme de récupération, éventuellement RAG, peut être utile ici.

### 8.2 Cas d'usage possibles

Le RAG pourrait notamment permettre à l'assistant de répondre à des questions telles que :

- « Pourquoi cette bourse m'a-t-elle été recommandée ? »
- « Quelles sont les conditions d'éligibilité de ce programme ? »
- « Compare ces trois bootcamps à partir de leurs informations officielles. »
- « Trouve, parmi les opportunités déjà découvertes, celles qui financent entièrement les frais de formation et de déplacement. »
- « Résume les documents et pages sources associés à cette opportunité. »

Pour les filtres exacts (catégorie, pays, date limite, gratuité, format), une base de données structurée et des requêtes classiques restent nécessaires. La recherche sémantique/RAG les complète ; elle ne les remplace pas.

### 8.3 Proposition de conception

Ne pas rendre le RAG obligatoire dans la première version du moteur de collecte. Concevoir dès le départ les données et les sources de manière à pouvoir ajouter une couche de récupération par la suite.

Ordre recommandé :

1. Collecter et conserver les contenus avec leurs URL, dates et provenance.
2. Extraire les champs structurés et les enregistrer dans le catalogue.
3. Faire fonctionner la recherche, la validation, la déduplication et les recommandations structurées.
4. Ajouter une récupération hybride (filtres structurés + recherche textuelle/sémantique) pour les questions conversationnelles qui en ont besoin.
5. Introduire la génération augmentée par récupération lorsque les réponses doivent synthétiser des contenus sources, avec références aux documents utilisés.

Le choix d'une base vectorielle ou d'une extension de base de données, du modèle d'embeddings et de la stratégie d'indexation sera étudié à l'étape 2. Aucun fournisseur ni framework RAG n'est choisi à ce stade.

**ÉTAT : VALIDÉ PAR L'UTILISATEUR — 2026-12-12.** Le RAG fait partie de l'architecture cible comme couche de récupération documentaire pour les réponses conversationnelles contextualisées. Il sera conçu pour fonctionner avec la recherche structurée, mais son implémentation viendra après la mise en place du moteur initial de collecte, de normalisation et du catalogue. Le choix technique détaillé (indexation, embeddings, stockage vectoriel et stratégie de récupération) reste à effectuer à l'étape 2.

## 9. Cycle de vie d'une opportunité — principes validés

**ÉTAT : CYCLE DE VIE ET RÈGLES GÉNÉRALES VALIDÉS PAR L'UTILISATEUR — 2026-12-12.** Le système distingue chaque publication source de l'opportunité réelle qu'elle décrit. Plusieurs publications peuvent donc être rattachées à une même opportunité canonique.

### 9.1 Deux objets distincts : publication source et opportunité canonique

- **Source Item (publication source) :** une page, un article, un post ou une annonce précise collectée depuis une plateforme. Elle conserve sa plateforme, son URL originale, son contenu brut ou extrait, ses dates connues, ses métadonnées et sa date de collecte.
- **Canonical Opportunity (opportunité canonique) :** l'opportunité réelle présentée à la communauté EventLink. Elle possède un identifiant stable, des informations structurées, un cycle de vie propre et une ou plusieurs publications sources associées.

Exemple : si un hackathon est annoncé sur le site de l'organisateur, LinkedIn et Facebook, le système conserve trois publications sources mais vise une seule opportunité canonique, reliée à ces trois preuves.

Une fusion incertaine n'est jamais forcée : si le rapprochement de deux annonces n'est pas suffisamment fiable, elles restent séparées ou passent en examen plutôt que de fusionner au risque de perdre des informations.

### 9.2 Pipeline de traitement

1. **Discovery :** le moteur de recherche repère une publication accessible et conserve sa provenance.
2. **Ingestion :** le contenu et ses métadonnées sont récupérés, nettoyés et normalisés.
3. **Filtering :** les contenus manifestement hors sujet, incomplets au point d'être inutilisables ou déjà traités peuvent être écartés à faible coût.
4. **AI Extraction :** l'analyse IA détermine si le contenu décrit une opportunité et extrait les champs connus : titre, catégorie, organisateur, description, public cible, lieu ou format, coût/financement, dates, conditions, URL et références de médias.
5. **Candidate Matching :** le système cherche si la publication correspond à une opportunité canonique déjà connue.
6. **Validation :** les dates, liens, cohérences, informations manquantes et éléments contradictoires sont contrôlés. Les faits extraits, les inférences et les informations inconnues doivent rester distingués.
7. **Decision :** le système rejette, place en examen ou rend l'opportunité publiable selon les règles de validation.
8. **Registration :** l'opportunité canonique et ses publications sources sont enregistrées ; les modifications donnent lieu à des versions ou à un historique.
9. **Synchronization :** les opportunités publiables et leurs mises à jour sont transmises à EventLink. L'état de transfert est suivi séparément du statut métier de l'opportunité.
10. **Recommendation :** les opportunités actives sont rapprochées des préférences nécessaires transmises par EventLink.
11. **Monitoring :** les sources disponibles sont revisitées périodiquement pour détecter les changements, fermetures, corrections et nouvelles dates.
12. **Expiration / Cancellation / Archiving :** l'opportunité change de statut selon les éléments vérifiés ; l'historique est préservé.

### 9.3 Statuts de l'opportunité canonique

| Statut | Signification |
|---|---|
| `CANDIDATE` | Une opportunité potentielle a été identifiée, mais les contrôles ne sont pas terminés. |
| `REVIEW_REQUIRED` | Des informations essentielles sont manquantes, contradictoires ou ambiguës ; la publication est bloquée pendant les recherches complémentaires et la réévaluation automatiques, jusqu'à obtention de preuves suffisantes. |
| `PUBLISHABLE` | Les contrôles prévus sont satisfaits et l'opportunité peut être transmise à EventLink. |
| `ACTIVE` | EventLink a accepté la synchronisation et l'opportunité est disponible dans l'espace concerné. |
| `EXPIRED` | La période de candidature ou l'opportunité est arrivée à échéance selon des informations suffisamment fiables. |
| `CANCELLED` | L'organisateur ou une source officielle indique que l'opportunité a été annulée. |
| `REJECTED` | Le contenu ne correspond pas à une véritable opportunité ou ne répond pas aux critères minimaux de qualité et de pertinence. |
| `ARCHIVED` | L'opportunité est conservée pour l'historique, mais n'est plus proposée comme opportunité active. |

Le statut de synchronisation avec EventLink est distinct : par exemple `PENDING`, `DELIVERED` ou `FAILED`. Une erreur de transfert ne doit donc pas transformer à tort une opportunité `PUBLISHABLE` en opportunité `REJECTED`.

### 9.4 Transitions et règles de statut

- `CANDIDATE` peut devenir `REVIEW_REQUIRED`, `PUBLISHABLE` ou `REJECTED`.
- `REVIEW_REQUIRED` peut devenir `CANDIDATE` lorsqu'une nouvelle information est nécessaire, puis `PUBLISHABLE` ou `REJECTED` après réévaluation.
- `PUBLISHABLE` devient `ACTIVE` après confirmation de synchronisation par EventLink ; les erreurs de livraison sont gérées par le statut de synchronisation.
- `ACTIVE` peut rester `ACTIVE` après une mise à jour, ou devenir `EXPIRED`, `CANCELLED` ou `ARCHIVED`.
- Une opportunité expirée ou annulée n'est pas réactivée automatiquement. Une réouverture ou une prolongation doit être confirmée par une source suffisamment fiable et repasser par les contrôles avant une nouvelle publication.
- Les transitions sont contrôlées par des règles applicatives explicites ; elles ne sont pas décidées librement par le LLM.

### 9.5 Vérification des sources et confiance

Le système conserve la provenance et distingue au minimum les situations suivantes :

| Niveau de preuve | Description |
|---|---|
| Source officielle | Information publiée directement par l'organisateur ou l'institution responsable. |
| Sources concordantes | Plusieurs sources indépendantes et suffisamment fiables présentent des informations cohérentes. |
| Source unique | Une seule source a été trouvée ; elle peut être pertinente, mais n'est pas corroborée. |

Une source unique n'entraîne pas automatiquement un rejet. Les informations importantes contradictoires ou non vérifiables peuvent déclencher `REVIEW_REQUIRED`. Un score de confiance éventuel devra être expliqué et ne sera jamais une preuve d'authenticité à lui seul.

### 9.6 Mises à jour et versions

Lorsqu'une nouvelle publication concerne une opportunité connue, le système compare les champs avec la version existante et conserve l'historique.

- **Modification mineure :** correction de formulation, amélioration descriptive ou métadonnée non déterminante. Elle est enregistrée sans notification systématique.
- **Modification importante :** date limite, conditions d'éligibilité, financement, lieu, format, statut d'ouverture ou annulation. Elle déclenche une nouvelle validation et peut justifier une information aux utilisateurs concernés.

Une information critique provenant d'une source non officielle ou contradictoire ne doit pas écraser automatiquement une valeur vérifiée : elle est conservée comme nouvelle preuve à examiner.

### 9.7 Notifications et déduplication

- Une même opportunité canonique ne doit pas déclencher plusieurs notifications initiales pour le même utilisateur simplement parce qu'elle a été repérée sur plusieurs plateformes.
- EventLink reste responsable de l'envoi effectif, des préférences de notification et des rappels d'échéance.
- L'agent transmet des événements de recommandation et de mise à jour identifiables et dédupliqués.
- Une nouvelle notification n'est envisagée que pour une modification importante et pertinente pour l'utilisateur.
- Les événements transmis doivent posséder une clé d'idempotence (par exemple utilisateur, opportunité, type d'événement et version) afin que les reprises techniques ne produisent pas de doublons.
- Les mises à jour mineures et republications ne doivent pas générer de nouvelles notifications inutiles.

### 9.8 Conservation et archivage

Les opportunités expirées, annulées ou rejetées ne sont pas supprimées systématiquement. Elles restent disponibles pour l'historique, l'audit, la déduplication et l'explication d'anciennes recommandations, sous réserve d'une politique de conservation et de suppression à préciser. Elles ne doivent plus apparaître comme opportunités actives dans les recommandations.

## 10. Exécution périodique et maîtrise des ressources

Principes retenus pour la conception :

- recherches planifiées plutôt qu'une surveillance continue ;
- collecte incrémentale lorsque la source le permet ;
- fréquence adaptée à la source et à la volatilité des informations ;
- limites de concurrence, de débit, de taille et de durée des tâches ;
- cache et empreintes de contenu pour réduire les traitements répétés ;
- filtrage peu coûteux avant analyse IA ;
- analyse IA uniquement lorsque cela apporte une valeur ;
- téléchargement des affiches seulement lorsque l'opportunité est pertinente et que l'accès/réutilisation du média est permis ;
- reprise contrôlée après erreur, sans boucle infinie ;
- métriques de consommation et mécanismes d'arrêt en cas de dépassement.

Une fréquence générale de six heures a été évoquée comme hypothèse de départ, mais **elle n'est pas validée**. Les fréquences finales seront décidées après l'étude des sources, de leurs limites et des ressources disponibles.

## 11. Données et médias

Le catalogue de l'agent devra au minimum permettre de conserver :

- un identifiant interne stable ;
- les titres et descriptions structurés ;
- la catégorie et les attributs extraits ;
- une ou plusieurs références de sources ;
- les dates de publication, de collecte et d'échéance lorsqu'elles sont connues ;
- le statut de validation et les champs incertains ;
- les références de médias et leurs conditions de disponibilité ;
- les empreintes nécessaires à la déduplication ;
- l'historique des modifications importantes.

Les affiches ne doivent pas être copiées automatiquement sans vérifier les droits et les conditions de la source. Lorsque le téléchargement ou la redistribution n'est pas permis, l'agent conserve le lien ou une référence vers la publication originale.

Le schéma détaillé de données et les mécanismes de mise à jour restent à concevoir. Les principes de conservation, d'effacement et de minimisation sont arrêtés en section 16.9 ; les durées chiffrées et mécanismes techniques restent à préciser avant la mise en production.

## 12. Sécurité, fiabilité et confiance

Les exigences suivantes devront être traitées avant mise en production :

- authentification forte des échanges Agent ↔ EventLink ;
- secrets conservés côté serveur et jamais dans le dépôt ;
- autorisation minimale pour chaque API ;
- validation des données entrantes et sortantes ;
- isolation des données et demandes propres à chaque utilisateur ;
- protection contre les contenus malveillants et les instructions injectées dans les pages analysées ;
- provenance visible pour chaque opportunité ;
- distinction entre information vérifiée, information extraite et information inconnue ;
- journalisation sans exposer de données personnelles ou de secrets ;
- gestion des erreurs, des limites de débit et des indisponibilités des sources.

L'agent doit présenter les informations comme provenant de la source indiquée et ne doit pas garantir l'authenticité d'une opportunité uniquement parce qu'un modèle IA l'a analysée.

## 13. Organisation du travail et jalons

Le projet suit obligatoirement cet ordre. Les étapes peuvent être enrichies, mais ne doivent pas être sautées.

| Étape | Travail | État |
|---|---|---|
| 1 | Définir l'architecture générale, les composants, leurs responsabilités, les échanges, les cycles et les contraintes de ressources. | **TERMINÉE — CONCEPTION ET REVUE GLOBALE DE COHÉRENCE VALIDÉES LE 2026-12-12** |
| 2 | Comparer et choisir les technologies : recherche, connecteurs, IA, stockage, planification, API, coûts et limites. | **TERMINÉE — 84 décisions technologiques (17.2 à 17.85) validées par l’utilisateur le 2026-12-14 ; versions exactes, compatibilité, paramètres mesurables, benchmarks et tests d’exécution à verrouiller pendant l’étape 5, après les scénarios de l’étape 4** |
| 3 | Concevoir l'arborescence exacte du dépôt et les responsabilités de chaque module/fichier. | **TERMINÉE — décisions 18.1 à 18.23 consolidées et validées le 2026-12-14 ; frontières des modules, arborescence, infrastructure, tests, CI, sécurité et contrôles d'architecture définis. Les validations exécutables et les versions/digests finaux sont réalisées lors de l'implémentation à l'étape 5.** |
| 4 | Formaliser les scénarios et workflows complets : recherche globale, recherche personnalisée, analyse, validation, notification, erreurs et mises à jour. | **EN COURS — décisions 19.1 et 19.2 validées le 2026-12-14 ; découverte communautaire et traitement des publications/opportunités canoniques documentés ; parcours personnalisés, synchronisation, assistance, actualisation et résilience à formaliser** |
| 5 | Implémenter progressivement, avec tests, documentation et validation à chaque jalon. | BLOQUÉ JUSQU'À LA FIN DE LA CONCEPTION |

### Politique de commits Git

Les changements doivent être commités fréquemment, dès qu'une unité de travail autonome est terminée, relue et validée. La granularité recherchée est la plus fine qui reste utile : une décision de conception validée, une correction isolée, un module cohérent, une suite de tests ou une évolution d'infrastructure peuvent constituer des commits distincts.

Les commits doivent rester atomiques et compréhensibles :
- séparer autant que possible les changements du backend, de l'infrastructure, des tests, de la documentation et de la configuration lorsqu'ils peuvent être validés indépendamment ;
- ne pas accumuler plusieurs décisions ou travaux indépendants dans un même commit ;
- vérifier le diff, le statut Git et les contrôles pertinents avant chaque commit ;
- ne jamais créer de commit vide, artificiel, redondant ou contenant un état volontairement cassé ;
- ne pas inclure de secrets, fichiers temporaires, résultats générés inutiles ou changements étrangers au travail validé ;
- ne commiter que les fichiers explicitement concernés par l'unité de travail.

L'objectif est de conserver un historique fréquent, lisible et réversible, et non d'augmenter artificiellement le nombre de commits.

### Règle de passage à l'implémentation

Aucun composant applicatif ne doit être codé avant que les étapes 1 à 4 soient suffisamment définies et que les décisions structurantes soient marquées **VALIDÉES** dans ce document.

## 14. Décisions à confirmer ou à prendre

Cette liste empêche de confondre une suggestion avec une décision acquise.
| Sujet | Proposition actuelle | État |
|---|---|---|
| Dépôt indépendant | `eventlink-opportunity-agent`, séparé du dépôt EventLink | **VALIDÉ** |
| Expérience utilisateur intégrée à EventLink | L'utilisateur n'a pas besoin d'une deuxième application | **VALIDÉ** |
| Mode hybride | Catalogue communautaire + recommandations personnelles + recherches à la demande | **VALIDÉ** |
| Exécution périodique | Cycles planifiés, pas de surveillance continue | **VALIDÉ** |
| Couverture des sources | Web, sources institutionnelles/spécialisées et publications publiques des réseaux sociaux lorsque l'accès est autorisé | **VALIDÉ comme objectif, faisabilité par source à étudier** |
| Répartition EventLink / Agent | Responsabilités séparées ; l’agent détient le catalogue central | **VALIDÉE** |
| Communication EventLink ↔ Agent | API sécurisée bidirectionnelle, recherches asynchrones ; EventLink gère l’affichage et les notifications | **VALIDÉE — détails techniques à définir** |
| Architecture interne | Dix composants principaux coordonnés par un orchestrateur, deux workflows (découverte et conversation), deux services transversaux ; projet modulaire sans microservices prématurés | **VALIDÉE** |
| Moteur de recherche spécialisé | Moteur multi-sources propre à Opportunity Agent, orchestrant des connecteurs et classant les résultats ; ne reconstruit pas un index Web universel | **ORIENTATION VALIDÉE — conception intégrée détaillée en section 5.20** |
| Moteur de recherche multi-sources — conception intégrée | Deux chemins (recherche externe et catalogue), cycle de requête, sélection des sources, agrégation traçable, distinction des classements, budgets, mutualisation et résilience | **VALIDÉ** |
| Agent Orchestrator | Création et suivi des tâches, routage des workflows, dépendances, priorités, budgets, exécution parallèle, reprise et annulation contrôlées | **VALIDÉ** |
| Scheduler | Calendriers et occurrences planifiées, déclenchements idempotents vers l’Orchestrator, fréquences adaptées aux sources, rattrapage et prévention des chevauchements | **VALIDÉ** |
| Search Planner | Fiche structurée, séparation contraintes/préférences, expansion de requêtes limitée, routage par capacités, recherche progressive et clarification des ambiguïtés | **VALIDÉ** |
| Source Manager & Connector Engine | Registre des sources, sélection selon capacités/permissions/coûts, contrat commun des connecteurs, résultats traçables, états et résilience | **VALIDÉ** |
| Ingestion Engine & Normalizer | Agrégation traçable, contrôles de sécurité, extraction et nettoyage, normalisation des Source Items, détection des doublons techniques et mesure de complétude | **VALIDÉ** |
| AI Analyzer | Détection de pertinence, classification, extraction structurée avec preuves, confiance et incertitudes ; séparation stricte de l’analyse IA et de la validation | **VALIDÉ** |
| Validation & Deduplication Engine | Vérification des preuves et de la cohérence, gestion des contradictions, rapprochement prudent des Source Items vers les opportunités canoniques avec décisions explicables et réversibles | **VALIDÉ** |
| Opportunity & Recommendation Engine | Catalogue canonique, cycle de vie et versions, filtrage des contraintes, classement explicable des correspondances et transmission des résultats à EventLink | **VALIDÉ** |
| EventLink Adapter | Frontière d'intégration, contrats versionnés, validation des échanges, traitement asynchrone, livraison idempotente, sécurité, reprises et traçabilité | **VALIDÉ** |
| Modes de recherche | Découverte communautaire, recherche personnalisée à la demande, veille personnalisée continue et surveillance/actualisation ; recherches compatibles mutualisées sans fusionner les profils | **VALIDÉS** |
| Cycle de vie des opportunités | Source Items distincts des opportunités canoniques, états contrôlés, validation, versions, expiration et notifications dédupliquées | **VALIDÉ** |
| Base de données indépendante | Le catalogue technique de l'agent est distinct des données EventLink ; aucune base n'est partagée et aucun accès direct entre bases n'est permis | **VALIDÉ** |
| Transport des événements Agent → EventLink | Webhooks HTTPS pour les événements sortants ; polling HTTPS limité à la réconciliation et à la vérification des états incertains | **VALIDÉ — section 17.22 ; contrat, authentification, signature, délais et reprises à formaliser** |
| Langage principal d'Opportunity Agent | Python 3.14 comme ligne minimale ; référence corrective Python 3.14.11 ; plage déclarée >=3.14,<3.15 ; UUIDv7 standard natif ; Python 3.15 différé jusqu’à validation complète des dépendances | **VALIDÉ — sections 17.2, 17.54 et 17.63 ; matrice complète à exécuter à verrouiller et vérifier à l’étape 5** |
| Framework HTTP/API | FastAPI comme framework HTTP/API principal : endpoints asynchrones, validation typée des contrats et documentation OpenAPI ; les traitements longs sont confiés à l'Orchestrator et au mécanisme de tâches à choisir séparément | **VALIDÉ — section 17.3** |
| Base de données principale | PostgreSQL comme base principale indépendante et source de vérité du catalogue ; données relationnelles et JSONB pour les attributs variables | **VALIDÉ — section 17.4** |
| ORM / couche d'accès aux données | SQLAlchemy 2.x pour le mapping relationnel, les sessions, transactions et requêtes Python vers PostgreSQL | **VALIDÉ — section 17.8 ; versions et configuration à verrouiller** |
| Migrations de schéma | Alembic pour versionner, examiner et appliquer les évolutions du schéma PostgreSQL | **VALIDÉ — section 17.8 ; versions et procédure à préciser** |
| Pilote PostgreSQL | Psycopg 3 comme pilote Python/DB-API pour PostgreSQL, utilisable en mode synchrone ou asynchrone selon le contexte SQLAlchemy | **VALIDÉ — section 17.9 ; version, distribution et mode d'utilisation à fixer** |
| Recherche textuelle du catalogue | Recherche native PostgreSQL Full Text Search, index GIN, `pg_trgm` pour la similarité approximative et `unaccent` pour neutraliser les accents ; filtres métier appliqués par SQL relationnel | **VALIDÉ — section 17.10 ; configuration linguistique, pondérations et seuils à définir et tester** |
| Recherche vectorielle / stockage des embeddings | Extension `pgvector` dans PostgreSQL pour stocker les embeddings et effectuer des recherches par similarité, avec possibilité de combiner les résultats à la recherche textuelle native | **VALIDÉ — section 17.11 ; modèle d'embeddings, dimensions, métrique, index et stratégie hybride à définir et tester** |
| Modèle d'embeddings | `Qwen3-Embedding-0.6B` exécuté dans notre propre environnement ; dimension native initiale de 1 024 pour les embeddings des documents et des requêtes | **VALIDÉ — section 17.12 ; révision du modèle, environnement d'exécution, prétraitement et qualité multilingue à vérifier** |
| Découpage des documents pour le RAG (chunking) | Découpage structurel prioritaire avec limites en tokens : cible 500, limite souple 600, plafond initial 700 et chevauchement de 50 tokens uniquement lors de la subdivision d'un bloc trop long | **STRATÉGIE INITIALE VALIDÉE — section 17.13 ; valeurs à mesurer sur corpus et variantes à comparer** |
| Fusion hybride des recherches lexicale et vectorielle | Reciprocal Rank Fusion (RRF) pour fusionner les classements PostgreSQL Full Text Search et pgvector, avec filtres et permissions appliqués dans les deux voies de recherche | **VALIDÉ — section 17.14 ; nombre de candidats, constante k, déduplication et diversité à mesurer et régler** |
| Exécution des tâches asynchrones | Dramatiq pour exécuter les tâches métier dans des workers séparés du serveur FastAPI ; RabbitMQ comme broker ; état métier et historique conservés dans PostgreSQL | **VALIDÉ — sections 17.5 et 17.6** |
| Planification des tâches périodiques | APScheduler déclenche les échéances du Scheduler applicatif ; PostgreSQL conserve les planifications et occurrences métier | **VALIDÉ — section 17.7 ; version et configuration à verrouiller** |
| Framework agentique | Orchestration native en Python, avec workflows explicites pilotés par l’Agent Orchestrator ; LiteLLM pour les appels modèles, Pydantic pour les contrats et validations, Dramatiq/RabbitMQ pour les tâches asynchrones | **VALIDÉ — section 17.21 ; mécanismes internes, état, reprise et limites à formaliser et tester** |
| Modèle génératif du RAG | `Qwen4-35B-A3B` via l'API QwenCloud, derrière une interface fournisseur interchangeable ; génération fondée sur les seuls éléments de contexte fournis et réponse structurée | **VALIDÉ COMME CHOIX INITIAL — section 17.15 ; version API, région, coûts réels, conditions contractuelles et tests de qualité/sécurité à vérifier avant production** |
| Bibliothèque d'intégration des modèles IA | LiteLLM Python SDK utilisé comme adaptateur fournisseur dans l'implémentation, sans déployer LiteLLM Proxy ; interface interne propre conservée entre les composants métier et la bibliothèque | **VALIDÉ — section 17.16 ; version, compatibilité QwenCloud, API utilisée, JSON, erreurs, streaming éventuel et tests à verrouiller** |
| Extraction des fichiers documentaires | Docling comme extracteur principal des PDF, DOCX, PPTX, XLSX et images selon compatibilité ; Tesseract CLI comme moteur OCR initial sur scans sans texte exploitable ; langues fra + eng, osd facultatif ; RapidOCR non activé et réservé à une comparaison | **VALIDÉ — sections 17.17 et 17.64 ; versions, paquet système, données linguistiques, licence, formats et qualité à vérifier à verrouiller et vérifier à l’étape 5** |
| Extraction des pages Web HTML | Trafilatura pour extraire le contenu principal et les métadonnées des pages HTML après téléchargement par les connecteurs ; la collecte et l'accès aux URL restent hors du périmètre de l'extracteur | **VALIDÉ — section 17.17 ; version, comportement sur les sites représentatifs, métadonnées et limites à tester** |
| Nettoyage et normalisation des textes | ftfy (réparation Unicode) + NFC via unicodedata + règles déterministes internes non destructives | **VALIDÉ — section 17.19 ; version, configuration conservatrice, règles et tests à verrouiller** |
| Détection et gestion des doublons d’opportunités | Règles déterministes internes + PostgreSQL pg_trgm pour générer des candidats ; validation multi-attributs et revue des cas ambigus | **VALIDÉ — section 17.20 ; seuils, règles de canonicalisation et procédure de fusion à préciser** |
| Détection automatique des langues | `py3langid` comme détecteur initial local ; langue, score de confiance interprété, périmètre analysé et version du détecteur conservés dans les métadonnées ; seuil interne permettant de classer un résultat insuffisamment fiable comme `und` | **VALIDÉ — section 17.18 ; seuils, détection des contenus multilingues et qualité par langue à mesurer** |
| RAG | Couche de récupération documentaire combinée à la recherche structurée ; implémentation après le moteur initial de collecte et le catalogue | **VALIDÉ** |
| Knowledge Retrieval (RAG) — conception détaillée | Corpus documentaire issu de l’ingestion, récupération hybride, contexte sourcé, génération contrôlée, versionnement, sécurité et évaluation | **VALIDÉ** |
| Monitoring & Job History | Observabilité technique, historique des tâches et exécutions, métriques, traces, alertes et audit contrôlé avec minimisation des données | **VALIDÉ** |
| Revue globale de cohérence de l'étape 1 | Vérification transversale des responsabilités, workflows, états, contrats, sécurité, données et cas d'erreur | **TERMINÉE — SYNTHÈSE FINALE VALIDÉE PAR L'UTILISATEUR LE 2026-12-12** |
| REV-01 — Résolution autonome | Recherche complémentaire bornée, réévaluation par les règles de validation, publication prudente des champs incomplets non critiques et mise en attente des contradictions critiques ; aucune équipe humaine requise | **VALIDÉ — section 16.4** |
| REV-02 — Cycle de vie des critères et veilles | Création, versionnement, mise à jour, suspension, suppression/révocation, expiration et suspension de sécurité en cas de désynchronisation ; séparation du catalogue communautaire | **VALIDÉ — section 16.5** |
| REV-03 — Synchronisation des opportunités | États distincts de livraison et de confirmation métier, idempotence, reprise contrôlée, vérification avant renvoi et quarantaine des cas non réconciliés | **VALIDÉ — section 16.6** |
| REV-04 — Parcours de recherche et recommandation | Scénarios de succès, résultats partiels, absence de résultat, annulation, budget/quota atteint et indisponibilité prolongée ; statut et complétude explicités | **VALIDÉ — section 16.7** |
| REV-05 — Gouvernance des sources | Activation conditionnée à un examen documenté ; gouvernance distincte de la disponibilité technique ; réévaluation, suspension, retrait et traitement des contenus déjà collectés selon leur périmètre autorisé | **VALIDÉ — section 16.8** |
| REV-06 — Conservation, effacement et minimisation | Rétention par catégorie et finalité, données personnelles séparées du catalogue partagé, effacement/anonymisation propagés aux données dérivées, journaux minimisés et purges traçables ; durées chiffrées à fixer selon les obligations et besoins applicables | **VALIDÉ — section 16.9** |
| REV-07 — Contrat des recommandations | Identifiants opaques et versionnés, contexte/portée explicites, raisons structurées, critères inconnus signalés, déduplication idempotente et arrêt des livraisons personnalisées après suspension/révocation ; EventLink conserve l'interface et les notifications | **VALIDÉ — section 16.10** |
| REV-08 — Correction des fusions erronées | Séparation réversible des groupes de Source Items, conservation des identifiants et de la filiation, correction versionnée du catalogue, synchronisation corrective avec EventLink et recalcul/correction des recommandations affectées ; prévention des fusions répétées à tort | **VALIDÉ — section 16.11** |
| Fréquence de six heures | Hypothèse de départ uniquement | **NON VALIDÉE** |
| Interface conversationnelle | Assistant accessible depuis l'espace Opportunités, sans chat permanent imposé | **PARCOURS À DÉTAILLER À L'ÉTAPE 4 — interface détenue par EventLink** |
| Fournisseur de recherche Web externe | Brave Search API comme fournisseur initial derrière un adaptateur interchangeable ; évaluation obligatoire de la couverture africaine, des quotas, coûts et conditions avant production | **VALIDÉ — section 17.24 ; connecteur, paramètres, budgets et tests de couverture à formaliser** |
| Benchmark de couverture du fournisseur Web initial | Corpus représentatif au Bénin, en Afrique francophone et pour les opportunités internationales accessibles aux candidats africains ; domaines variés ; requêtes françaises et anglaises ; mesures de pertinence, diversité, couverture, fraîcheur, doublons, latence, quotas et coûts ; seuils définis après constitution du corpus | **VALIDÉ — section 17.24.4.1 ; exécution et décision d’aptitude avant production** |
| Collecte des pages Web | `httpx` pour récupérer le HTML en priorité ; `Playwright` uniquement en repli lorsque le rendu JavaScript est nécessaire ; Trafilatura pour extraire le contenu du HTML obtenu | **VALIDÉ — section 17.25 ; déclencheurs du repli, versions, délais, isolation et budgets à tester** |
| Accès aux publications des réseaux sociaux | Connecteur dédié et évaluation individuelle pour chaque plateforme ; API officielle, accès partenaire ou méthode explicitement autorisée ; aucune collecte générique présumée et aucun contournement des restrictions ; intégration progressive et non indispensable au premier périmètre | **VALIDÉ — section 17.25.4 ; plateformes, capacités, permissions, coûts, quotas et qualité à examiner avant chaque activation** |
| Politique de collecte des pages Web — robots.txt | Vérification par origine avant collecte ; User-Agent descriptif ; application RFC 9309 des règles Allow/Disallow ; interdiction de contourner une règle via Playwright ou repli ; suspension prudente si robots.txt est inaccessible en 5xx/réseau ; cache revalidé dans les 24 h lorsqu’il est accessible ; gouvernance et conditions restent indépendantes | **VALIDÉ — section 17.25.5 ; parseur, cache, redirections, User-Agent, limites par origine et tests à préciser à verrouiller et vérifier à l’étape 5** |
| Revalidation HTTP conditionnelle des pages | Utiliser `ETag`/`If-None-Match` en priorité et `Last-Modified`/`If-Modified-Since` en complément ; exploiter `304` sans retraitement ; sur `200`, comparer l’empreinte du contenu extrait ; respecter `Cache-Control`, `Vary` et les règles de stockage ; validateurs et métadonnées dans PostgreSQL, sans Redis | **VALIDÉ — section 17.25.6 ; cas 304/200, validateurs, directives de cache, clés de représentation et tests à verrouiller à verrouiller et vérifier à l’étape 5** |
| Limitation coordonnée de la charge par origine Web | Politique partagée par `(schéma, hôte, port)` ; contrôles distincts de concurrence, intervalle minimal et plafond sur fenêtre ; réservations atomiques avec leases dans PostgreSQL ; différé Dramatiq sans immobiliser les workers ; HTTPX et Playwright soumis à la même régulation ; `Retry-After` respecté et aucun contournement des refus | **VALIDÉ — section 17.25.7 ; algorithmes de fenêtre, paramètres, leases, interception Playwright et tests à préciser à verrouiller et vérifier à l’étape 5** |
| Parsing des calendriers iCalendar | `icalendar` 7.3.3 comme parseur initial des fichiers `.ics` ; HTTPX assure le transport ; périmètre centré sur `VEVENT`, avec conservation des UID, dates, fuseaux et règles de récurrence ; calcul des occurrences séparé et borné | **VALIDÉ — section 17.85 ; version, compatibilité, fuseaux, récurrences, licence des extensions et tests Python 3.14 à verrouiller à verrouiller et vérifier à l’étape 5** |
| Parsing des flux JSON Feed | Module standard `json` pour le décodage et Pydantic pour valider/normaliser JSON Feed 1.1, avec compatibilité 1.0 ; HTTPX assure le transport ; validation des champs requis et des identifiants d'éléments ; limites de taille/complexité et traitement des extensions sans interprétation arbitraire | **VALIDÉ — section 17.84 ; règles de validation, limites, MIME, version et tests Python 3.14 à verrouiller à verrouiller et vérifier à l’étape 5** |
| Parsing des sitemaps XML | `defusedxml.ElementTree` comme parseur XML initial, avec traitement incrémental ; HTTPX assure le transport ; prise en charge des `urlset`, `sitemapindex` et fichiers `.xml.gz` ; limites de taille, de décompression et de profondeur ; vérification des URL et respect des politiques d'accès | **VALIDÉ — section 17.83 ; version, dépendances, limites, formats, sécurité et tests Python 3.14 à verrouiller à verrouiller et vérifier à l’étape 5** |
| Parsing des flux RSS et Atom | `feedparser` 6.0.14 pour analyser les corps déjà téléchargés ; HTTPX reste responsable du transport, des validateurs et des limites ; extraction des identifiants, URL, titres, contenus, auteurs, catégories, médias et dates ; traitement explicite des flux mal formés ; aucun réseau interne du parseur | **VALIDÉ — section 17.82 ; version et dépendances, formats, encodages, qualité, sécurité et tests Python 3.14 à verrouiller à verrouiller et vérifier à l’étape 5** |
| Client HTTP sortant commun | HTTPX pour les appels REST vers EventLink et les fournisseurs externes ; `httpx.AsyncClient` pour les composants asynchrones, `httpx.Client` seulement lorsque nécessaire ; TLS vérifié, délais et pools bornés, reprise contrôlée et idempotence métier | **VALIDÉ — section 17.36 ; versions, paramètres, cycle de vie et règles par endpoint à détailler à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Stratégie de nouvelles tentatives | Politique HTTP courte et bornée dans les adaptateurs HTTPX ; reprise des tâches complètes via Dramatiq ; délais progressifs, limites d’essais, erreurs permanentes exclues et idempotence obligatoire pour les effets métier | **VALIDÉ — section 17.37 ; budgets, délais, statuts réessayables et règles par endpoint à formaliser à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Limitation de débit et budgets fournisseurs | Compteurs, réservations de concurrence et budgétaires et consommations partagés dans PostgreSQL avec opérations atomiques ; limites par fournisseur/opération ; tâches différées via Dramatiq ; aucun Redis dédié au démarrage | **VALIDÉ — section 17.38 ; quotas réels, fenêtres, budgets, algorithmes, alertes et paramètres par fournisseur à vérifier et définir avant production** |
| Circuit breaker et isolation des fournisseurs | États CLOSED/OPEN/HALF-OPEN par fournisseur ; état partagé et transitions atomiques conservés dans PostgreSQL ; sondes HALF-OPEN bornées ; intégration avec les reprises HTTPX/Dramatiq ; isolation des fournisseurs indépendants | **VALIDÉ — section 17.39 ; classification des erreurs, seuils, fenêtres, refroidissement et sondes à définir et tester à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Stratégie de repli entre fournisseurs | Repli explicite et allowlisté par capacité/opération ; compatibilité fonctionnelle, qualité, permissions, confidentialité, quotas et budgets vérifiés ; chaînes bornées et provenance conservée ; aucun fournisseur non validé | **VALIDÉ — section 17.40 ; fournisseurs autorisés, ordre, seuils qualité et règles par opération à définir et tester à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Audit des vulnérabilités des dépendances Python | `pip-audit` sur les dépendances Python issues de l’environnement verrouillé par uv ; exécution dans GitHub Actions ; revue et correction contrôlées ; pas de mises à jour automatiques non validées | **VALIDÉ — section 17.41 ; environnements audités, commande, sources, déclencheurs et critères de blocage à définir à verrouiller et vérifier à l’étape 5** |
| Analyse de sécurité des images Docker | Trivy pour analyser l’image construite dans GitHub Actions ; détection des vulnérabilités des paquets système et composants embarqués ; configuration Docker analysable selon une politique distincte ; complément de pip-audit | **VALIDÉ — section 17.42 ; version, scanners activés, seuils, exceptions, déclencheurs et conservation des rapports à définir à verrouiller et vérifier à l’étape 5** |
| Analyse statique de sécurité du code Python | Bandit pour détecter les motifs Python connus à risque ; exécution locale et dans GitHub Actions ; configuration versionnée et exceptions ciblées ; complément de Ruff, Pyright, pip-audit et Trivy | **VALIDÉ — section 17.43 ; chemins, version, seuils de gravité/confiance, exclusions et critères de blocage à définir à verrouiller et vérifier à l’étape 5** |
| Détection des secrets dans le dépôt Git | Gitleaks pour analyser les changements et l’historique Git ; blocage CI en cas de détection ; allowlists minimales et justifiées ; réponse par révocation/rotation et retrait du secret exposé | **VALIDÉ — section 17.44 ; version, commandes, profondeur historique, déclencheurs et règles d’exception à définir à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Protection de l’API contre les abus et entrées malveillantes | Limitation HTTP par service et endpoint coordonnée via PostgreSQL ; validation Pydantic et bornes de taille/complexité ; authentification/permissions ; HTTPS ; restrictions réseau et protection des ressources internes | **VALIDÉ — section 17.45 ; quotas, tailles, règles proxy, délais et contrats à détailler et tester à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Sauvegarde et restauration PostgreSQL | Sauvegardes automatisées cohérentes, chiffrées et hors machine ; plusieurs générations et rétention ; restauration documentée et testée périodiquement sur environnement isolé ; suivi des résultats ; objectifs RPO/RTO à définir | **VALIDÉ — section 17.46 ; méthode, fréquence, destination, chiffrement, rétention, RPO/RTO et procédures à définir et tester à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Persistance, sauvegarde et reprise RabbitMQ | Files durables et messages persistants ; confirmations et acquittements contrôlés ; volumes persistants ; sauvegarde protégée des définitions/configuration ; reconstruction et réconciliation idempotente avec PostgreSQL | **VALIDÉ — section 17.47 ; type de file, méthode de sauvegarde, rétention, alertes et procédures de reprise à définir et tester à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Tests de charge et de performance | Locust pour simuler des charges progressives sur FastAPI et les parcours asynchrones ; mesure des latences, débits, erreurs, ressources, files et workers ; fournisseurs payants simulés par défaut | **VALIDÉ — section 17.48 ; profils, environnements, objectifs, seuils et fréquence des campagnes à définir à verrouiller et vérifier à l’étape 5** |
| Exécution et gouvernance des migrations PostgreSQL | Alembic appliqué par une étape de déploiement dédiée, unique et coordonnée ; vérification préalable de sauvegarde ; contrôle de révision et du schéma ; aucune migration au démarrage des API/workers ; compatibilité progressive et correction en avant privilégiées | **VALIDÉ — section 17.49 ; commande, verrouillage, checks, stratégie de compatibilité et tests à définir à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Vérification et compatibilité des migrations PostgreSQL | Révisions Alembic versionnées et relues ; migrations générées jamais acceptées sans revue ; exécution sérialisée ; tests sur PostgreSQL réel depuis base vierge et révisions supportées ; stratégie expand–migrate–contract ; backfills reprenables ; sauvegarde restaurable et validation spécifique avant opérations destructrices | **VALIDÉ — section 17.58 ; commande, verrou, matrice de versions et critères CI à fixer à verrouiller et vérifier à l’étape 5** |
| Contrôles de santé et disponibilité des composants | Sondes distinctes startup/liveness/readiness ; liveness indépendante des dépendances distantes ; readiness liée aux dépendances nécessaires à chaque rôle ; contrôles API, workers, Scheduler, PostgreSQL et RabbitMQ ; healthchecks Docker Compose et suivi Prometheus | **VALIDÉ — section 17.59 ; endpoints, timeouts, intervalles, heartbeats et seuils à définir à verrouiller et vérifier à l’étape 5** |
| Arrêt coordonné et drainage des tâches | SIGTERM déclenche le graceful shutdown ; readiness retirée avant drainage ; API arrête les nouvelles requêtes ; workers cessent la consommation et terminent ou laissent redélivrer les messages non acquittés ; APScheduler suspend les déclenchements et conserve un seul leader ; fermeture des pools/clients ; SIGKILL dernier recours après délai borné ; idempotence et réconciliation obligatoires | **VALIDÉ — section 17.60 ; délais, paramètres ASGI/Docker et règles précises de drainage à définir à verrouiller et vérifier à l’étape 5** |
| Corrélation, logs structurés et traçage distribué | Logs JSON UTC ; correlation ID de bout en bout ; request ID HTTP ; OpenTelemetry API/SDK ; propagation W3C ; traces de worker indépendantes liées causalement aux traces productrices via span links ; Collector tail_sampling puis Jaeger v2/Badger ; audit métier append-only minimal ; expurgation des secrets/PII ; Prometheus sans labels à forte cardinalité | **VALIDÉ — sections 17.61 et 17.65 à 17.74 ; configuration, versions, rétention et tests à verrouiller et vérifier à l’étape 5** |
| Instrumentation et traçage distribué | OpenTelemetry API/SDK ; W3C Trace Context et Baggage ; instrumentation FastAPI, SQLAlchemy et HTTPX ; traces de worker indépendantes reliées par span links aux traces productrices ; Collector tail_sampling et Jaeger v2/Badger comme pipeline initial | **VALIDÉ — sections 17.65 à 17.74 ; instrumentation, liens, propagation, versions et tests à verrouiller à verrouiller et vérifier à l’étape 5** |
| Modèle de traçage des tâches asynchrones | Une trace indépendante par exécution worker ; span racine worker lié au span producteur (HTTP ou planificateur) par un span link causal, sans relation parent/enfant ; app.outcome défini sur le span racine worker à la fin de l’exécution | **VALIDÉ — section 17.74 ; propagation, liens, reprises, états racine et affichage Jaeger à tester à verrouiller et vérifier à l’étape 5** |
| Propagation du contexte de trace dans RabbitMQ | Injection des seuls champs W3C Trace Context `traceparent` et `tracestate` (si présent) dans des en-têtes dédiés ; extraction et validation côté worker pour créer le span link ; aucune donnée métier ni personnelle dans les en-têtes de traçage | **VALIDÉ — section 17.75 ; encodage, validation, compatibilité Dramatiq/RabbitMQ et tests de sécurité à verrouiller et vérifier à l’étape 5** |
| Propagation du contexte causal lors des reprises Dramatiq | Chaque tentative possède une nouvelle trace et conserve un lien causal vers le déclencheur initial ; lien facultatif vers la tentative précédente ; aucune parenté entre tentatives | **VALIDÉ — section 17.76 ; sérialisation du contexte d’origine, republication et tests multi-reprises à verrouiller et vérifier à l’étape 5** |
| Protocole d'export de la télémétrie | OTLP comme protocole standard d'export, d'abord pour les traces ; métriques et logs possibles selon l'architecture ; transport gRPC ou HTTP/Protobuf et destination à arbitrer | **VALIDÉ — section 17.66 ; transport, exporters et destination à définir à verrouiller et vérifier à l’étape 5** |
| Collecte et routage des traces | OpenTelemetry Collector (distribution incluant le processeur tail_sampling) obligatoire dans le pipeline initial ; décisions par trace puis export des traces retenues vers Jaeger v2/Badger | **VALIDÉ — sections 17.67 et 17.70 ; version, configuration, ressources, routage par trace_id et résilience à valider à verrouiller et vérifier à l’étape 5** |
| Backend de stockage et de consultation des traces | Jaeger v2 all-in-one avec Badger persistant sur volume Docker ; reçoit uniquement les traces retenues par OpenTelemetry Collector ; TTL initial de 168h (7 jours) | **VALIDÉ — sections 17.68 à 17.70 ; rétention, maintenance/GC, sauvegardes, sécurité et limites à tester à verrouiller et vérifier à l’étape 5** |
| Échantillonnage des traces | Échantillonnage tail-based : 100 % des traces en erreur, critiques et non classifiées/non conclusives ; 10 % des succès ordinaires explicitement déclarés sur le span racine | **VALIDÉ — sections 17.70 à 17.72 ; règles de repli, politiques OTTL, décision, mémoire et charge à tester à verrouiller et vérifier à l’étape 5** |
| Traitement des traces non classifiées | Toute trace sans succès explicite et final sur le span racine est conservée à 100 % ; valeurs absentes, inconnues, partielles ou annulées ne sont jamais assimilées à un succès ordinaire | **VALIDÉ — section 17.72 ; politique OTTL, classification racine et tests de non-régression à verrouiller et vérifier à l’étape 5** |
| Valeurs normalisées de app.outcome | Enumération sur le span racine : success, error, partial, cancelled, unknown ; attribut absent traité comme unknown pour l’échantillonnage prudent | **VALIDÉ — section 17.73 ; contrat typé, transitions et cohérence avec le statut OpenTelemetry à tester à verrouiller et vérifier à l’étape 5** |
| Classification des parcours critiques | Marquage explicite dans le code par l’attribut booléen app.critical=true ; familles initiales : authentification interservices, synchronisation EventLink, publication des opportunités et opérations IA essentielles ; aucune déduction depuis les routes ou profils utilisateurs | **VALIDÉ — section 17.71 ; liste précise par opération, helper d’instrumentation et propagation aux workers à formaliser et tester à verrouiller et vérifier à l’étape 5** |
| Rétention des traces | Conservation initiale de 7 jours dans Badger via ttl.spans: 168h ; expiration automatique ; aucune archive longue durée au démarrage | **VALIDÉ — section 17.69 ; comportement d’expiration, récupération d’espace, sauvegarde/restauration et alertes à tester à verrouiller et vérifier à l’étape 5** |
| Classification et traitement des erreurs | Catégories validation/contrat, métier, technique temporaire, technique permanente/configuration et inattendue/indéterminée ; exceptions internes indépendantes des frameworks ; codes stables ; retries uniquement pour erreurs temporaires autorisées ; circuit breaker selon classification ; états partiels/annulés/quarantaine ; Problem Details pour HTTP | **VALIDÉ — section 17.62 ; hiérarchie, catalogue et mapping par opération à définir à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Versionnement des API REST et contrats d’événements | API REST avec version majeure explicite dans le chemin (`/api/v1`) ; version de schéma indépendante pour les webhooks/événements ; compatibilité additive, nouvelle version en cas de rupture, coexistence/dépréciation et tests de contrats | **VALIDÉ — section 17.50 ; conventions, schémas, politique de compatibilité et périodes de transition à formaliser à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Format standardisé des erreurs API | Problem Details RFC 9457 avec `application/problem+json` ; statuts HTTP cohérents ; codes machine stables ; `request_id` de corrélation ; messages sûrs sans fuite interne ; contrats OpenAPI et tests | **VALIDÉ — section 17.51 ; catalogue des codes, mapping des exceptions, extensions et identifiants à formaliser à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Gestion des dates, heures et fuseaux horaires | Instants absolus UTC en PostgreSQL `TIMESTAMPTZ` ; dates seules en `DATE` ; fuseaux IANA ; conversions via `zoneinfo` ; provenance et ambiguïtés conservées ; APScheduler avec datetimes conscients du fuseau | **VALIDÉ — section 17.52 ; champs, fuseau par défaut, dates sans heure, règles d’ambiguïté et version tzdata à formaliser à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Identifiants internes | UUIDv7 pour les identifiants primaires des principales entités ; stockage PostgreSQL `UUID` ; génération applicative maîtrisée ; identifiants propres à chaque service ; idempotence et autorisations indépendantes | **VALIDÉ — section 17.53 ; générateur, bibliothèque/version et conventions par entité à définir à verrouiller et vérifier à l’étape 5** |
| Génération des UUIDv7 | `uuid.uuid7()` de la bibliothèque standard, activé par le runtime Python 3.14 ; aucune dépendance UUID tierce ; génération UUIDv7 native | **VALIDÉ — sections 17.54 et 17.63 ; tests de génération et stockage à verrouiller et vérifier à l’étape 5** |
| Pools de connexions PostgreSQL | Pools SQLAlchemy bornés et indépendants par processus ; sessions courtes et non partagées ; budget global calculé sur tous les processus/réplicas et `max_connections` ; timeouts et surveillance ; PgBouncer non retenu au départ | **VALIDÉ — section 17.55 ; tailles, overflow, timeouts, concurrence et marge à dimensionner à verrouiller et vérifier à l’étape 5** |
| Modes d’accès PostgreSQL par composant | FastAPI avec SQLAlchemy `AsyncSession` ; workers Dramatiq avec `Session` synchrone par défaut ; APScheduler synchrone ; Alembic via connexion dédiée ; Psycopg 3 dans les modes sync et async | **VALIDÉ — section 17.56 ; URL sync/async, versions, cycles de vie et transactions à préciser à verrouiller et vérifier à l’étape 5** |
| Isolation des transactions PostgreSQL | `READ COMMITTED` par défaut ; contraintes d’intégrité, mises à jour atomiques et verrous ciblés pour les invariants ; reprise bornée des conflits ; `SERIALIZABLE` uniquement sur justification et tests dédiés | **VALIDÉ — section 17.57 ; invariants, verrous et retries détaillés à l’étape 4** |
| Gestion du cache | Aucun Redis ni service de cache dédié au démarrage ; requêtes et index PostgreSQL optimisés ; cache mémoire local borné et temporaire seulement pour des données non critiques et recalculables | **VALIDÉ — section 17.26 ; seuils et nécessité d’un cache partagé à réévaluer sur mesures** |
| Authentification service-à-service | Jetons de service opaques dans l’en-tête Bearer pour les appels REST ; signatures HMAC-SHA256 des webhooks avec horodatage et identifiant d’événement ; secrets distincts et rotatifs par environnement | **VALIDÉ — section 17.27 ; format des jetons, en-têtes, fenêtre anti-rejeu, rotation et stockage à formaliser à l’étape 4** |
| Observabilité et monitoring | Logs structurés JSON ; métriques exposées avec `prometheus-client` et collectées par Prometheus ; historique durable des jobs et états dans PostgreSQL ; pas de pile Grafana/Loki/Elasticsearch initiale | **VALIDÉ — section 17.28 ; liste des métriques, niveaux de logs, transport, rétention et alertes à préciser** |
| Conteneurisation et orchestration initiale | Docker pour construire l’image applicative ; Docker Compose pour l’environnement multi-conteneurs initial (API, workers, Scheduler, PostgreSQL, RabbitMQ, Prometheus) ; Kubernetes non retenu au départ | **VALIDÉ — section 17.29 ; images, versions, profils et configuration de production à verrouiller** |
| Gestion des dépendances Python | `uv` ; `pyproject.toml` déclare requires-python >=3.14,<3.15 ; `.python-version` épinglé à 3.14.11 ; `uv.lock` versionné ; `.venv/` exclu de Git | **VALIDÉ — sections 17.30 et 17.63 ; création des fichiers et gel des versions à verrouiller et vérifier à l’étape 5** |
| Tests automatisés | `pytest` comme runner ; `pytest-cov` pour la couverture ; `pytest-asyncio` pour les tests asynchrones lorsque nécessaire ; tests unitaires, d’intégration et de contrats avec PostgreSQL/RabbitMQ réels dans les suites concernées | **VALIDÉ — section 17.31 ; versions, fixtures, seuils, matrices CI et commandes à définir à verrouiller et vérifier à l’étape 5** |
| Intégration continue | GitHub Actions ; installation reproductible via uv ; Ruff pour lint/format ; pytest et pytest-cov ; PostgreSQL/RabbitMQ pour les tests d’intégration concernés ; vérification de la construction Docker ; secrets et permissions minimaux ; pas de déploiement automatique en production | **VALIDÉ — section 17.32 ; workflows, actions, déclencheurs, matrices et critères de blocage à définir à verrouiller et vérifier à l’étape 5** |
| Vérification statique des types Python | Pyright configuré dans `pyproject.toml`, exécuté localement et dans GitHub Actions ; adoption progressive du mode strict à partir des modules métier, puis extension aux connecteurs et intégrations | **VALIDÉ — section 17.33 ; version, chemins, règles, exclusions et politique de blocage à définir à verrouiller et vérifier à l’étape 5** |
| Gestion de la configuration | Pydantic Settings pour charger et valider une configuration typée depuis les variables d’environnement ; `.env` local exclu de Git ; secrets distincts et injectés par environnement ; validation au démarrage | **VALIDÉ — section 17.34 ; organisation des modules, versions, préfixes et variables à définir à verrouiller et vérifier à l’étape 5** |
| Gestion et injection des secrets | `.env` local ignoré par Git en développement ; secrets de déploiement montés en fichiers en lecture seule avec Docker Compose et lus via `secrets_dir` de Pydantic Settings ; GitHub Secrets pour les workflows CI de confiance ; aucun gestionnaire externe dédié au démarrage | **VALIDÉ — section 17.35 ; permissions hôte, rotation, sauvegardes, révocation et procédures d’exploitation à formaliser avant production** |
| Stockage des affiches et médias | Références d’origine et métadonnées dans PostgreSQL ; temporaires locaux purgés automatiquement ; transfert durable vers le stockage d’EventLink via API sécurisée uniquement si utile et autorisé ; pas de stockage objet propre au socle initial | **VALIDÉ — section 17.23 ; contrat de transfert, limites et rétention à formaliser à définir dans les scénarios de l’étape 4 puis valider à l’étape 5** |
| Séparation des stacks et arborescence racine | backend/ pour l'application Python, infrastructure/ pour les configurations d'exécution des services, docs/, scripts/ et .github/ pour leurs responsabilités dédiées ; frontières internes explicites entre API, application, domaine, connecteurs de sources, IA, intégrations, persistance, messagerie, planification et observabilité | **VALIDÉ — section 18.1** |
| Emplacement de la configuration du projet Python | Un seul projet uv dans backend/ ; pyproject.toml, uv.lock, .python-version et .venv/ regroupés dans ce répertoire ; configuration Ruff, Pyright et pytest dans pyproject.toml ; commandes depuis la racine avec --project backend | **VALIDÉ — section 18.2 ; fichiers à créer et versions à verrouiller lors de la mise en place du backend à verrouiller et vérifier à l'étape 5** |
| Politique de dépendances entre modules | Domaine indépendant ; application dépend du domaine et définit ses ports ; API, messagerie et planification sont des adaptateurs entrants ; connecteurs, IA, intégrations et persistance implémentent les ports ; aucune dépendance des adaptateurs vers les détails des autres adaptateurs ; observabilité transversale injectée sans contaminer le domaine | **VALIDÉ — section 18.3** |
| Organisation interne de application/ | Séparation en use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/ ; cas d'utilisation regroupés par capacité métier ; workflows composés et reprenables ; ports classés par capacité externe ; contrats séparés en commandes, requêtes et résultats ; erreurs applicatives structurées | **VALIDÉ — section 18.4** |
| Organisation détaillée de use_cases/ | Six familles métier : discovery/, opportunity_lifecycle/, source_item_matching/, recommendations/, knowledge_assistance/ et eventlink_synchronization/ ; cas d'utilisation nommés par verbe et objet ; commandes/requêtes et résultats typés ; dépendances limitées au domaine, aux contrats, ports et workflows autorisés | **VALIDÉ — section 18.5** |
| Organisation détaillée de workflows/ | Cinq familles de parcours : discovery/, opportunity_processing/, knowledge_assistance/, recommendation_evaluation/ et eventlink_synchronization/ ; séparation entre orchestration métier, supervision des tâches, exécution asynchrone, déclenchement planifié et transport externe ; workflows testables par substitution de ports | **VALIDÉ — section 18.6** |
| Organisation détaillée de application/ports/ | Contrats séparés en repositories/, source_connectors/, ai/, integrations/, task_dispatching/ et transactions/ ; interfaces orientées capacités, indépendantes des fournisseurs et implémentations techniques ; dépendances testables par substitution | **VALIDÉ — section 18.7** |
| Organisation détaillée de domain/ | Six espaces métier : shared/, source_governance/, source_items/, opportunities/, matching/ et recommendations/ ; entités, objets-valeurs, politiques et événements métier indépendants des frameworks, fournisseurs IA, transports et stockage | **VALIDÉ — section 18.8** |
| Organisation de l'Agent Orchestrator | application/orchestration/ porte l'acceptation, le cycle de vie durable des tâches, les dépendances, priorités, budgets, concurrence, annulation et reprise ; workflows définissent les parcours, Dramatiq exécute, APScheduler déclenche | **VALIDÉ — section 18.9** |
| Organisation détaillée de connectors/ | Connecteurs séparés entre recherche Brave, pages Web HTTPX/Playwright, parsing RSS/Atom, JSON Feed, sitemaps et iCalendar ; politiques communes de robots, SSRF, redirections, limites et régulation par origine ; aucune décision métier de validation ou fusion | **VALIDÉ — section 18.10** |
| Organisation détaillée de ai/ | Séparation providers, analysis, language, embeddings, retrieval, documents, generation, prompts et evaluation ; LiteLLM encapsulé ; Qwen3-Embedding-0.6B 1 024 dimensions ; règles RAG sourcées, budgets, sécurité et absence d'autorité autonome du LLM | **VALIDÉ — section 18.11** |
| Organisation détaillée de integrations/ | Adaptateurs sortants EventLink séparés en gateways REST, publication webhook signée, réconciliation, transfert média et authentification ; accusé technique distinct de confirmation métier ; idempotence et contrats versionnés | **VALIDÉ — section 18.12** |
| Organisation détaillée de persistence/ | Séparation database, models, repositories, transactions, outbox/inbox, controls et audit ; SQLAlchemy 2.x/Alembic/Psycopg 3 ; PostgreSQL source de vérité ; migrations uniques, sessions courtes, pools bornés et recherches FTS/pgvector | **VALIDÉ — section 18.13** |
| Organisation détaillée de messaging/ | Dramatiq actors/workers et TaskDispatcher derrière RabbitMQ ; files logiques isolées par charge ; outbox durable, messages minimaux, redélivrance au moins une fois, idempotence, propagation W3C et arrêt gracieux | **VALIDÉ — section 18.14** |
| Organisation détaillée de scheduling/ | APScheduler limité au déclenchement temporel ; un Scheduler actif protégé par lease, planifications/occurrences persistées dans PostgreSQL, rattrapage par politique et dispatch idempotent vers l'Orchestrator | **VALIDÉ — section 18.15** |
| Organisation détaillée de api/ | FastAPI en adaptateur entrant versionné /api/v1 ; routes minces, schémas de transport dédiés, auth/permissions/idempotence, tâches asynchrones 202, webhooks HMAC et erreurs RFC 9457 | **VALIDÉ — section 18.16** |
| Organisation détaillée de observability/ | Instrumentation OpenTelemetry, logs JSON expurgés, métriques Prometheus à faible cardinalité, corrélation et health probes ; collecte/stockage configurés séparément sous infrastructure/observability/ | **VALIDÉ — section 18.17** |
| Configuration et composition du backend | configuration/ centralise Pydantic Settings et secrets montés ; bootstrap/ compose les ports/adaptateurs par rôle API, worker et Scheduler ; injection explicite, ressources gérées par lifespan, aucun singleton global ou secret versionné | **VALIDÉ — section 18.18** |
| Organisation des tests | backend/tests/ sépare unit, integration, contract, architecture, security, e2e et performance ; pytest/pytest-cov/pytest-asyncio ; 85 % couverture globale initiale et 95 % branches des invariants domaine critiques ; dépendances externes simulées par défaut | **VALIDÉ — section 18.19** |
| Organisation détaillée de infrastructure/ | Dockerfile multi-stage et profils Compose séparés dev/test/prod ; PostgreSQL, RabbitMQ et observabilité configurés dans leurs répertoires propres ; secrets externalisés, services privés, volumes persistants, ressources bornées | **VALIDÉ — section 18.20** |
| Scripts, documentation et automatisation | docs/ séparé par architecture, développement, intégrations et opérations ; scripts courts sans logique métier ; GitHub Actions quality/security/container ; configuration Python unique backend/pyproject.toml et lock uv, actions/outils épinglés et secrets absents | **VALIDÉ — section 18.21** |
| Contrôles d'architecture et conformité du dépôt | Vérification interne AST/graphe d'imports et tests pytest ; dépendances autorisées/interdites, cycles, modèles ORM, secrets, frontières et checks CI bloquants | **VALIDÉ — section 18.22** |
| Audit transversal et clôture de l'étape 3 | Cohérence des 22 décisions, alignement des arborescences, règles statiques d'import et de cycle, checks de CI bloquants, séparation entre conception clôturée et validations d'exécution à venir | **VALIDÉ — section 18.23 ; étape 3 terminée, étape 4 ouverte** |
| Cycle complet de découverte communautaire | Déclenchement idempotent par Scheduler/Orchestrator ; planification des sources autorisées ; collecte, ingestion, extraction et analyse sourcées ; rapprochement distinct de la recommandation ; validation déterministe ; mise à jour versionnée du catalogue ; synchronisation EventLink séparée ; traitement partiel, erreurs et annulation | **VALIDÉ — section 19.1** |
| Traitement des publications et constitution des opportunités canoniques | Déduplication technique des Source Items avant analyse ; versions de publication distinctes ; extraction par champ et preuves conservées ; rapprochement prudent avec contraintes CANNOT_LINK ; consolidation par champ sans écrasement d'une preuve supérieure ; validation et cycle de vie séparés ; correction des fusions traçable | **VALIDÉ — section 19.2** |

## 15. Journal des décisions
| Date | Décision / évolution | Conséquence |
|---|---|---|
| 2026-12-12 | Création de ce document de référence avant toute implémentation. | Les choix et changements futurs doivent être consignés ici. |
| 2026-12-12 | Le dépôt de l'agent est indépendant du dépôt principal EventLink. | Les deux projets évolueront séparément et communiqueront par une interface définie. |
| 2026-12-12 | Le fonctionnement visé est hybride et périodique. | Catalogue communautaire, personnalisation et cycles planifiés. |
| 2026-12-12 | Validation de la séparation des responsabilités entre EventLink et Opportunity Agent. | EventLink garde l’expérience et les données utilisateur ; l’agent garde les collectes, analyses et le catalogue central. |
| 2026-12-12 | Validation du modèle de communication entre EventLink et Opportunity Agent. | API sécurisée bidirectionnelle ; recherches asynchrones ; EventLink gère l’affichage et les notifications. Les contrats et le mécanisme de livraison des événements restent à préciser. |
| 2026-12-12 | Validation de l’intégration du RAG dans l’architecture cible. | Le RAG servira à retrouver les contenus collectés pour les réponses contextualisées ; il sera implémenté après le moteur initial de collecte et le catalogue. |
| 2026-12-12 | Validation de l’organisation interne d’Opportunity Agent. | Dix composants coordonnés par un orchestrateur, workflow de découverte automatique et workflow conversationnel distincts, RAG et observabilité comme services transversaux ; LLM utilisé pour des tâches ciblées et non pour contrôler librement le système. |
| 2026-12-12 | Validation du cycle de vie des opportunités. | Séparation publication source / opportunité canonique ; statuts contrôlés ; validation et provenance ; historique des versions ; expiration et annulation ; notifications dédupliquées. |
| 2026-12-12 | Décision de développer un moteur de recherche spécialisé multi-sources. | Opportunity Agent orchestrera ses propres connecteurs et fournisseurs de recherche pour découvrir des opportunités ; le moteur ne vise pas à reconstruire un index universel du Web. Les choix détaillés restent à concevoir. |
| 2026-12-12 | Validation des quatre modes de recherche. | Découverte communautaire périodique ; recherche ponctuelle avec consultation du catalogue avant collecte externe ; veille personnalisée persistante ; surveillance et actualisation du catalogue. Les recherches compatibles sont mutualisées sans fusionner les profils personnels. |
| 2026-12-12 | Validation de la conception détaillée du Search Planner. | Fiche de recherche structurée, contraintes et préférences distinctes, expansion contrôlée des requêtes, routage selon les capacités des sources, stratégie progressive et gestion des ambiguïtés. |
| 2026-12-12 | Validation de la conception du Source Manager et du Connector Engine. | Séparation registre/routage des sources et exécution des connecteurs ; familles de sources, capacités, contrats de résultats, statuts, limites, résilience et exigences de sécurité constituent la référence de conception. |
| 2026-12-12 | Validation de la conception de l’Ingestion Engine. | L’utilisateur valide l’agrégation multi-sources, la normalisation en Source Items, la conservation de la provenance, la détection des répétitions techniques, la sécurité des contenus externes et le traitement des résultats partiels. |
| 2026-12-12 | Validation de la conception de l’AI Analyzer. | L’utilisateur valide l’analyse ciblée des Source Items, la classification, l’extraction structurée avec preuves, confiance et incertitudes, ainsi que la séparation entre analyse IA et validation déterministe. |
| 2026-12-12 | Validation de la conception du Validation & Deduplication Engine. | L’utilisateur valide la séparation des responsabilités de validation et de déduplication, la hiérarchie des preuves, la gestion des contradictions, le rapprochement explicable et la fusion prudente et réversible. |
| 2026-12-12 | Validation de la conception détaillée de l’Opportunity & Recommendation Engine. | Validation des deux domaines fonctionnels (Opportunity Management et Recommendation Engine), du catalogue canonique versionné, de la gestion contrôlée du cycle de vie, de la distinction entre contraintes strictes et préférences, du traitement explicite des critères inconnus, du classement explicable et de la transmission à EventLink sans gestion des profils ni des notifications par l’agent. |
| 2026-12-12 | Validation de la conception détaillée de l’EventLink Adapter. | Validation de la frontière d’intégration unique, des flux entrants et sortants, des contrats et DTO versionnés, du traitement asynchrone, de l’idempotence, des reprises, de la séparation des états métier et de livraison, de la sécurité, de l’observabilité et de la gestion des médias. Les choix de transport, d'authentification détaillée et de file/outbox restent ouverts pour l'étape technologique. |
| 2026-12-12 | Validation de la conception détaillée de l’Agent Orchestrator. | Validation de la coordination déterministe des tâches et workflows, du modèle de tâche et de son cycle de vie, de la décomposition et du parallélisme contrôlé, des priorités et budgets, des erreurs/reprises/annulations, des limites du contrôle IA et du suivi des résultats. Les choix de persistance, de file, de workers et de parallélisme effectif restent à l’étape technologique. |
| 2026-12-12 | Validation de la conception détaillée du Scheduler. | Validation des règles de planification et des occurrences distinctes, des fréquences adaptées aux sources, des déclenchements vers l’Orchestrator, de la prévention des chevauchements, des politiques de rattrapage, de la prise en compte des quotas et du suivi des échéances. Les fréquences chiffrées, le stockage métier et les paramètres d'exploitation restent à préciser. Le choix du mécanisme de déclenchement a été arrêté séparément : APScheduler, validé le 2026-12-13 (section 17.7). |
| 2026-12-12 | Validation de la conception détaillée de Monitoring & Job History. | Validation de la séparation entre observabilité technique, historique des tâches et audit ; des événements communs, métriques, journaux, traces, alertes, contrôles de confidentialité, conservation et résilience. Les choix d’outillage, stockage, seuils, droits détaillés et durées de conservation restent à l’étape technologique. |
| 2026-12-12 | Validation de la conception détaillée de Knowledge Retrieval (RAG). | Validation du corpus documentaire traçable, de l’indexation incrémentale, de la récupération hybride combinée aux filtres structurés, du contexte sourcé, de la génération contrôlée, de la gestion des versions et de la fraîcheur, des permissions, des protections contre les injections et de l’évaluation séparant récupération et génération. Les choix de moteur lexical/vectoriel, d’embeddings, de modèles, de segmentation et de stockage restent à l’étape technologique. |
| 2026-12-12 | Validation de la conception intégrée du moteur de recherche multi-sources spécialisé. | Validation des chemins de recherche externe et interne, du cycle complet d’une requête, du routage des sources, de l’agrégation et de la provenance, de la séparation entre pertinence de découverte, validation métier et recommandation, des budgets, de la mutualisation et de la résilience. Les fournisseurs, moteurs d’indexation, algorithmes, seuils et quotas chiffrés restent à choisir à l’étape technologique. |
| 2026-12-12 | Démarrage de la revue globale de cohérence de l’étape 1. | La revue vérifie les responsabilités, les workflows, les états, les contrats, les cas d’erreur et les frontières de données. Aucune clôture supplémentaire de la revue n’est déclarée avant traitement et validation des constats. |
| 2026-12-12 | Première passe de revue : architecture globalement cohérente, clarifications enregistrées sous REV-01 à REV-08. | Alignement du workflow de recherche à la demande sur la règle catalogue d'abord ; clarification de la hiérarchie des sections RAG ; constats REV-01 à REV-08 traités et validés. La synthèse finale est soumise à validation explicite avant clôture de la revue. |
| 2026-12-12 | Préparation de la synthèse finale de la revue globale de cohérence. | Vérification transversale des décisions REV-01 à REV-08 et harmonisation des renvois ; les huit constats sont validés, tandis que les choix technologiques (étape 2), l'arborescence (étape 3), les workflows détaillés (étape 4) et leurs paramètres chiffrés restent volontairement ouverts. La synthèse a été soumise à l'utilisateur pour validation. |
| 2026-12-12 | Validation finale de la synthèse et clôture de l'étape 1. | L'utilisateur valide la synthèse finale de la revue globale. L'étape 1 — architecture générale et cohérence fonctionnelle — est officiellement terminée ; REV-01 à REV-08 sont clos. Le projet peut commencer l'étape 2 (choix des technologies). Aucune implémentation applicative n'est autorisée avant la définition et la validation des étapes 1 à 4. |
| 2026-12-12 | Validation de Python comme langage principal d'Opportunity Agent. | Python est retenu comme langage principal afin de conserver dans un même écosystème les API, connecteurs, traitements d'ingestion, analyse de données, intégrations IA, recherche et orchestration. Aucun second backend ni partage prématuré des responsabilités entre plusieurs langages n'est introduit. La version exacte de Python et le framework HTTP restent à confirmer après vérification de compatibilité avec les dépendances retenues. |
| 2026-12-12 | Validation de FastAPI comme framework HTTP/API principal. | FastAPI est retenu pour exposer l'API entre Opportunity Agent et EventLink, valider les contrats de données, publier le schéma OpenAPI et traiter les opérations HTTP asynchrones. Les recherches et traitements longs ne sont pas exécutés au sein du cycle de vie d'une requête HTTP ni confiés par défaut à des tâches en mémoire du serveur web : l'API transmet les commandes à l'Orchestrator et renvoie un identifiant/état de tâche. Le mécanisme durable de file et de workers reste à choisir séparément. |
| 2026-12-12 | Validation de PostgreSQL comme base de données principale. | PostgreSQL devient la base indépendante et la source de vérité du catalogue d'Opportunity Agent. Le modèle sera relationnel, avec JSONB lorsque des attributs variables le justifient. La recherche plein texte native peut couvrir les premiers besoins du catalogue, mais le moteur multi-sources et la recherche vectorielle restent des décisions séparées. Les paramètres de déploiement, de sécurité, de sauvegarde et de migration restent à définir. |
| 2026-12-12 | Révision de REV-01 après clarification du mode de fonctionnement solo du projet. | Abandon de l'hypothèse d'une équipe ou d'un opérateur obligatoire. Proposition d'une résolution autonome par recherche complémentaire bornée et réévaluation ; les cas critiques non résolus restent bloqués, tandis que les champs facultatifs inconnus peuvent être signalés sans être inventés. Approche autonome validée par l’utilisateur : aucune intervention humaine obligatoire ; les cas critiques non résolus restent bloqués. |
| 2026-12-12 | Validation de REV-02 — cycle de vie des critères et veilles EventLink. | Les critères sont créés et mis à jour par versions ; suspension, suppression/révocation et expiration arrêtent les traitements personnalisés concernés. En cas de désynchronisation, l'agent suspend ces traitements plutôt que d'utiliser des critères potentiellement obsolètes. Le catalogue communautaire reste indépendant des veilles individuelles. |
| 2026-12-12 | Validation de REV-03 — synchronisation des opportunités avec EventLink. | La réception technique d'un message est distincte de la confirmation métier de son intégration. Le protocole utilise des états séparés, l'idempotence, des reprises bornées, une vérification avant renvoi après réponse perdue et une quarantaine avec réconciliation des cas ambigus. |
| 2026-12-12 | Validation de REV-04 — parcours de recherche et de recommandation. | Les scénarios couvrent le succès, les résultats partiels, l'absence de résultat, l'annulation, le dépassement de budget ou quota et l'indisponibilité prolongée. Une exécution incomplète ne peut jamais être présentée comme exhaustive ; les résultats validés peuvent être conservés et transmis avec leur niveau de complétude. |
| 2026-12-12 | Validation de REV-05 — gouvernance des sources. | L'activation dépend d'un examen documenté des conditions d'utilisation, autorisations, méthodes et périmètres de traitement. Le statut de gouvernance est distinct de la disponibilité technique ; les changements déclenchent une réévaluation, une suspension ou un retrait si nécessaire. Les usages des contenus déjà collectés sont réexaminés séparément, en lien avec REV-06. |
| 2026-12-12 | Validation de REV-06 — conservation, effacement et minimisation des données. | Rétention différenciée par catégorie et finalité ; minimisation des données personnelles ; effacement ou anonymisation des données personnelles et de leurs dérivés après révocation/suppression ; séparation du catalogue communautaire ; purge traçable des contenus, médias, index, caches et journaux selon les autorisations. Les durées chiffrées restent à établir avant mise en production, selon les obligations applicables et les besoins justifiés. |
| 2026-12-12 | Validation de REV-07 — contrat des recommandations entre Opportunity Agent et EventLink. | Chaque recommandation personnalisée est rattachée à une référence de profil opaque, à sa version, à une portée et à un contexte de recherche explicites, ainsi qu'à une opportunité et une version stables. Les raisons et états des critères sont structurés ; les inconnues restent signalées. Les messages possèdent des identifiants et clés d'idempotence distincts. La suspension/révocation bloque les traitements et livraisons personnalisés différés ; EventLink reste responsable de la présentation, des interactions et des notifications. |
| 2026-12-12 | Validation de REV-08 — correction des fusions erronées d'opportunités. | Une fusion erronée confirmée est corrigée par une séparation versionnée et traçable des groupes de Source Items. Les identifiants stables et la filiation historique sont conservés ; les corrections sont synchronisées avec EventLink par des événements métier idempotents et les recommandations affectées sont recalculées ou corrigées. Les correspondances reconnues comme distinctes sont protégées contre une nouvelle fusion automatique injustifiée. Les cas ambigus restent séparés ou bloqués jusqu'à obtention de preuves suffisantes ; aucune intervention humaine obligatoire n'est introduite. |
| 2026-12-13 | Validation d’OpenTelemetry comme standard d’instrumentation du traçage distribué. | OpenTelemetry API/SDK Python et propagation W3C Trace Context/Baggage ; instrumentation FastAPI, SQLAlchemy et HTTPX ; spans explicites pour Dramatiq/RabbitMQ, reprises, orchestration et appels IA ; aucun collecteur ou backend imposé. Export, destination, échantillonnage et rétention seront décidés à l’étape 3. |
| 2026-12-13 | Validation d’OTLP comme protocole standard d’export de la télémétrie. | OTLP est retenu en priorité pour l’export des traces ; il pourra également transporter métriques et logs si l’architecture le justifie. Le choix gRPC ou HTTP/Protobuf, les exporters, les endpoints et la destination sont reportés à l’étape 3. Aucun collecteur ni backend n’est imposé. Les décisions 17.67 et 17.68 ont ensuite retenu OpenTelemetry Collector et Jaeger v2/Badger pour le pipeline initial. |
| 2026-12-13 | Validation d’une architecture de collecte compatible avec OpenTelemetry Collector. | Le Collector est désormais requis dans le pipeline initial pour effectuer l’échantillonnage tail-based avant l’export vers Jaeger. La distribution doit inclure le processeur tail_sampling ; le mode de déploiement, le routage par trace_id, la haute disponibilité, les files/buffers, filtres, ressources et version restent à fixer et tester à l’étape 3. |
| 2026-12-13 | Validation du backend initial de traces — Jaeger v2 avec Badger. | Jaeger v2 est retenu en mode all-in-one, avec stockage Badger embarqué sur un volume Docker persistant. Il reçoit les traces sélectionnées et exportées par OpenTelemetry Collector. Cette solution mono-nœud est réservée aux volumes modestes ; la version d’image, le répertoire de données, la rétention, les sauvegardes/restaurations, les protections réseau et les seuils de migration vers un stockage distribué seront testés à l’étape 3. |
| 2026-12-13 | Validation de la rétention initiale des traces — 7 jours. | Badger utilise un TTL de 168h pour les traces (ttl.spans: 168h) afin de faire expirer automatiquement les données au-delà de cette durée. Le nettoyage effectif et la récupération d’espace par la maintenance Badger, la sauvegarde/restauration, les mesures de volume et les alertes disque seront vérifiés à l’étape 3. Aucune archive longue durée n’est prévue dans le socle initial. |
| 2026-12-13 | Validation de la stratégie d’échantillonnage des traces. | Échantillonnage après observation de la trace via tail_sampling : conserver à 100 % les erreurs, les parcours critiques et toute trace sans succès explicite et final ; ne conserver que 10 % des succès ordinaires explicitement déclarés sur le span racine. Les politiques de repli OTTL, le délai de décision, les limites mémoire, le routage par trace_id, les versions et les scénarios de surcharge seront définis et testés à l’étape 3. |
| 2026-12-13 | Validation de la conservation par défaut des traces non classifiées. | Une trace n’est éligible au taux de 10 % que si le span racine porte explicitement app.outcome=success après l’achèvement réussi du parcours. Toute issue absente, inconnue, partielle, annulée ou autre que success est conservée à 100 %. La politique de repli devra être implémentée et testée sans qu’une règle catch-all n’annule le taux de 10 % des succès ordinaires. |
| 2026-12-13 | Validation de l’énumération normalisée de app.outcome. | Le span racine accepte les valeurs success, error, partial, cancelled et unknown. L’attribut absent est traité comme unknown pour l’échantillonnage mais reste distinct d’une valeur explicitement écrite. error doit être cohérent avec le statut OpenTelemetry ERROR sur le span concerné ; les autres valeurs ne doivent pas être converties automatiquement en ERROR. Le contrat typé, les transitions et les tests seront définis à l’étape 3. |
| 2026-12-13 | Validation du modèle de traçage des tâches asynchrones. | Chaque exécution Dramatiq crée une trace worker indépendante. Son span racine porte un lien causal (span link) vers le span producteur HTTP ou planificateur, sans relation parent/enfant ; app.outcome décrit l’issue de cette exécution et est défini à sa fin. Les reprises créent des traces distinctes reliées au déclencheur initial et, si nécessaire, à la tentative précédente. La propagation, les liens, l’affichage et la décision de sampling par trace seront testés à l’étape 3. |
| 2026-12-13 | Validation de la propagation du contexte de trace dans RabbitMQ. | Les messages Dramatiq transportent uniquement les champs W3C Trace Context `traceparent` et `tracestate` lorsqu’il est présent, dans des en-têtes dédiés. Le worker extrait et valide le contexte pour créer le span link causal vers le producteur ; ces en-têtes ne contiennent aucune donnée métier ni information personnelle. L’encodage, les cas absents/invalides, la compatibilité et les contrôles de sécurité seront testés à l’étape 3. |
| 2026-12-13 | Validation du marquage explicite des parcours critiques. | Les parcours critiques sont déclarés explicitement dans le code avec l’attribut booléen app.critical=true sur leurs spans ; familles initiales : authentification interservices, synchronisation EventLink, publication des opportunités et opérations IA essentielles. Aucun classement ne doit être déduit automatiquement du nom des routes, du profil des utilisateurs ou d’une heuristique. La liste précise par opération, les points d’instrumentation, la propagation et les tests seront définis à l’étape 3. |
| 2026-12-13 | Validation de Python 3.14 comme runtime initial et de Python 3.14.11 comme référence corrective. | La ligne minimale du projet est Python 3.14 avec la contrainte requires-python >=3.14,<3.15 ; la version corrective de référence est 3.14.11, publiée le 8 décembre 2026. Le fichier .python-version sera épinglé à 3.14.11 et uv gérera l’environnement isolé, sans modifier le Python global 3.12.8 de la machine. Python 3.14 fournit uuid.uuid7() dans la bibliothèque standard ; aucune dépendance tierce UUID n’est nécessaire. Python 3.15, bien que stable, n’est pas retenu comme runtime initial avant validation complète des dépendances, extras et roues natives. La matrice, les fichiers pyproject.toml/.python-version, uv.lock et le test complet seront finalisés à l’étape 3 ; aucun fichier d’environnement n’est créé pendant l’étape 2. |
| 2026-12-13 | Validation de Dramatiq comme bibliothèque d'exécution des tâches asynchrones. | Dramatiq est retenu pour exécuter les tâches métier dans des workers distincts du serveur FastAPI, avec reprises contrôlées. Les tâches doivent être idempotentes ; PostgreSQL demeure la source de vérité de leur état métier et de leur historique. RabbitMQ est retenu comme broker ; sa configuration de livraison durable et l'intégration avec l'outbox restent à définir séparément. |
| 2026-12-13 | Validation de RabbitMQ comme broker de Dramatiq. | RabbitMQ est retenu pour transporter les messages entre Dramatiq et les workers. PostgreSQL reste la source de vérité métier. La configuration des files durables, messages persistants, confirmations de publication, acquittements, reprises, haute disponibilité et intégration outbox/inbox reste à spécifier et à tester ; Redis n'est pas retenu comme broker à ce stade. |
| 2026-12-13 | Validation d'APScheduler comme mécanisme technique de planification. | APScheduler est retenu pour déclencher les échéances du Scheduler applicatif. Le Scheduler conserve la responsabilité des règles métier, des occurrences, du rattrapage et de la remise idempotente à l'Orchestrator. PostgreSQL reste le stockage de référence des planifications et occurrences métier ; la version exacte, le job store, le verrouillage mono-instance et les paramètres de déploiement restent à préciser et à tester. |
| 2026-12-13 | Validation de SQLAlchemy comme ORM et d'Alembic comme outil de migrations. | SQLAlchemy est retenu pour l'accès aux données relationnelles PostgreSQL depuis Python ; Alembic est retenu pour versionner et appliquer les évolutions du schéma. Les modèles de persistance restent distincts des schémas API FastAPI. Les versions, le style de mapping, la stratégie de sessions/transactions, la configuration asynchrone éventuelle et la procédure de migration/rollback restent à préciser et à tester. |
| 2026-12-13 | Validation de Psycopg 3 comme pilote PostgreSQL. | Psycopg 3 est retenu comme pilote Python/DB-API de PostgreSQL et fonctionne en modes synchrone et asynchrone avec SQLAlchemy. Le mode d'accès par composant, la variante d'installation, les versions compatibles et le dimensionnement des pools restent à déterminer et à tester. |
| 2026-12-13 | Validation de la recherche textuelle native PostgreSQL pour le catalogue. | Le catalogue utilisera PostgreSQL Full Text Search et des index GIN, complétés par `pg_trgm`, `unaccent` et les filtres relationnels SQL. Aucun moteur externe n'est ajouté au départ ; la configuration multilingue, les pondérations, les seuils, les mesures de pertinence et une éventuelle évolution vers un moteur spécialisé restent à définir selon des tests. |
| 2026-12-13 | Validation de `pgvector` comme technologie de recherche vectorielle du futur RAG. | `pgvector` est retenu dans PostgreSQL pour stocker les embeddings et effectuer la recherche par similarité ; la recherche hybride pourra combiner ces résultats avec Full Text Search et les filtres relationnels. Le modèle d'embeddings, les dimensions, la métrique, les index, les paramètres de recherche et les tests de qualité/performance restent à définir. Qdrant et Weaviate ne sont pas ajoutés à l'infrastructure initiale. |
| 2026-12-13 | Validation de `Qwen3-Embedding-0.6B` comme modèle d'embeddings initial. | Le modèle sera exécuté dans l'environnement contrôlé par le projet et produira initialement des vecteurs de 1 024 dimensions pour les documents et les requêtes. La révision exacte, la licence vérifiée, les ressources d'inférence, le prétraitement et la qualité multilingue restent à mesurer. Le modèle génératif du RAG demeure une décision distincte. |
| 2026-12-13 | Validation de la stratégie initiale de découpage des documents (chunking) pour le RAG. | Le découpage sera structurel en priorité, compté avec le tokenizer de la révision retenue de Qwen3-Embedding-0.6B ; configuration de départ : cible 500 tokens, seuil souple 600, plafond 700 et chevauchement 50 uniquement lors de la subdivision d'un bloc trop long. Les variantes 300/30, 500/50 et 800/80 seront comparées ; la variante 800 reste expérimentale et ne remplace pas le plafond sans nouvelle validation. Provenance et métadonnées seront conservées par segment. |
| 2026-12-13 | Validation de Reciprocal Rank Fusion (RRF) pour la recherche hybride du RAG. | Les classements PostgreSQL Full Text Search et pgvector seront fusionnés par positions, sans addition directe des scores bruts. Configuration expérimentale initiale : 30 candidats lexicaux, 30 vectoriels et `k = 60`, sans pondération des voies. Les filtres et permissions s'appliquent avant fusion dans chaque voie ; déduplication par `chunk_id`, regroupement par document et sélection sous budget de contexte. Les paramètres seront évalués ; un Cross-Encoder reste une option future non retenue au départ. |
| 2026-12-13 | Validation du modèle génératif initial et de la stratégie de réponse du RAG — Qwen4-35B-A3B via QwenCloud. | QwenCloud est retenu comme fournisseur initial derrière une interface interchangeable. La réponse doit être fondée sur le contexte récupéré, s'abstenir si les preuves manquent, citer des segments vérifiés et signaler les contradictions non résolues. JSON et Pydantic sont validés côté application ; le support du JSON Schema strict pour ce modèle reste à tester. Minimisation des données, `store=false` si Responses API, protection contre les injections, budgets, coûts et conditions contractuelles doivent être vérifiés avant production. |
| 2026-12-13 | Validation de LiteLLM Python SDK comme bibliothèque d'intégration des fournisseurs IA. | Le SDK LiteLLM sera utilisé directement, sans déployer LiteLLM Proxy. QwenCloud/Qwen4-35B-A3B constitue le premier fournisseur/modèle ; une interface interne propre isole le cœur métier. L'intégration Chat Completions, l'authentification régionale, les sorties JSON, les erreurs, les limites, le comportement de rétention et les fonctionnalités de confidentialité doivent être testés ; un appel direct encapsulé reste possible si l'adaptateur ne respecte pas le contrat requis. |
| 2026-12-13 | Validation de Docling et Trafilatura pour l'extraction documentaire. | Docling est retenu pour les fichiers documentaires et Trafilatura pour le contenu principal des pages HTML après récupération par les connecteurs. Les deux alimentent un contrat normalisé `ExtractedDocument` ; OCR, formats exacts, langues, préservation de structure, métadonnées, ressources, versions et licences restent à tester et verrouiller. Les connecteurs gardent la responsabilité de la collecte Web et des permissions. |
| 2026-12-13 | Validation de Tesseract CLI comme moteur OCR initial de Docling. | Tesseract est retenu comme binaire système appelé par Docling depuis les workers Dramatiq, uniquement pour les PDF/images sans couche textuelle exploitable. Les données linguistiques initiales sont fra et eng, configurées ensemble pour les documents bilingues ; osd reste facultatif pour l’orientation. Aucun wrapper Python OCR n’est ajouté. RapidOCR demeure un candidat expérimental non activé, à comparer ultérieurement sur le même corpus annoté. La version du binaire, le paquet système, les licences et données linguistiques, l’image Docker, les limites CPU/mémoire et les tests de qualité seront fixés à l’étape 3. |
| 2026-12-13 | Validation de `py3langid` comme détecteur initial de langues. | La détection locale porte sur un échantillon représentatif du contenu extrait ; l'application conserve la langue normalisée, le score interprété, le périmètre, la version du détecteur et le statut `und` si la confiance est insuffisante. Les seuils et les performances par langue, notamment pour les langues africaines, restent à évaluer ; le Fon et l'Ewe ne sont pas considérés comme couverts de manière garantie. |
| 2026-12-13 | Validation du nettoyage et de la normalisation des textes avec ftfy et NFC. | ftfy est retenu pour réparer prudemment les anomalies Unicode et d'encodage ; unicodedata NFC et des règles internes contrôlées complètent le traitement. Le texte extrait brut est conservé séparément du texte normalisé. Accents, noms, dates, montants, devises, unités, exposants, URL, e-mails, ponctuation et frontières structurelles doivent être préservés. Pas de NFKC ni de translittération ou suppression globale des accents/majuscules. Version, configuration et tests restent à verrouiller. |
| 2026-12-13 | Validation de la détection et de la gestion des doublons d’opportunités. | Déduplication en deux niveaux : identifiants de source et URL canonique pour les correspondances fortes ; PostgreSQL pg_trgm et comparaison de plusieurs attributs pour repérer les cas probables. Les publications sources et leur provenance sont conservées séparément de l’opportunité canonique. La similarité seule ne déclenche jamais une fusion ; les cas ambigus sont soumis à vérification. Seuils, règles détaillées et tests restent à préciser. |
| 2026-12-13 | Validation de l’orchestration native des agents en Python, sans framework externe initial. | Les workflows restent pilotés par l’Agent Orchestrator et des étapes explicites ; LiteLLM sert d’interface aux modèles, Pydantic valide les contrats, Dramatiq/RabbitMQ exécutent les tâches asynchrones et PostgreSQL conserve l’état durable. Les limites, transitions, budgets, reprises et tests doivent être formalisés aux étapes 3 et 4. LangGraph et PydanticAI ne sont pas ajoutés au socle initial et pourront être réévalués sur preuve d’un besoin. |
| 2026-12-13 | Validation du transport hybride des événements avec HTTPS obligatoire entre services. | API REST HTTPS pour les commandes EventLink → Agent ; webhooks HTTPS pour les événements Agent → EventLink ; polling HTTPS limité à la réconciliation et à la vérification des états incertains. HTTPS/TLS, authentification service-à-service, signature des webhooks, protection contre les rejeux, idempotence, reprises contrôlées et distinction entre accusé technique et confirmation métier sont requis. Les contrats, paramètres de sécurité et temporisations restent à formaliser. |
| 2026-12-13 | Validation de Brave Search API comme fournisseur initial de recherche Web externe. | Brave est intégré derrière un adaptateur interchangeable ; les résultats restent des pistes à vérifier et non des preuves métier. La couverture au Bénin et en Afrique francophone, les quotas, tarifs, conditions et performances doivent être évalués avant production. |
| 2026-12-13 | Validation du benchmark obligatoire de couverture de Brave Search — décision 17.77. | Avant production, un corpus reproductible couvre le Bénin, plusieurs pays d’Afrique francophone et les opportunités internationales accessibles aux candidats africains ; bourses, stages, formations, concours, financements, événements et opportunités professionnelles ; requêtes en français et en anglais. La pertinence, la diversité des sources, la couverture locale/régionale, les doublons, les résultats connus manqués, la fraîcheur, la latence, les erreurs, les quotas et le coût par résultat exploitable sont mesurés. Les seuils sont fixés après constitution du corpus. Si Brave est insuffisant, des connecteurs spécialisés ou un fournisseur alternatif sont évalués avant production. |
| 2026-12-13 | Validation de l’accès aux publications des réseaux sociaux — décision 17.78. | Chaque plateforme dispose d’un connecteur et d’une fiche de source distincts ; seules les API officielles, les autorisations partenaires ou les autres méthodes explicitement permises sont envisagées. Permissions, portée, capacités, couverture, quotas, coûts, rétention et restrictions sont examinés individuellement avant activation. Aucun contournement d’accès, de CAPTCHA, de quota ou d’anti-automatisation, aucune session personnelle et aucune API non autorisée. Les liens découverts ailleurs restent des pistes tant que la publication n’a pas pu être consultée et vérifiée dans les limites autorisées. Les connecteurs sont ajoutés progressivement et ne conditionnent pas le lancement initial. |
| 2026-12-13 | Validation de la politique robots.txt pour la collecte Web — décision 17.79. | Le connecteur vérifie les règles par origine avant collecte, utilise un User-Agent descriptif et applique les règles Allow/Disallow du RFC 9309. Les interdictions ne peuvent être contournées par Playwright ou un fournisseur de repli. Un robots.txt inaccessible en 5xx ou par erreur réseau entraîne une suspension prudente de l’origine ; un 4xx du seul fichier robots.txt ne vaut jamais autorisation de source, et les refus 401/403 des pages restent bloquants. Le cache est revalidé sous 24 h lorsque le fichier est accessible, selon le RFC 9309. La gouvernance, les conditions d’utilisation, les quotas et les limites par origine restent obligatoires. |
| 2026-12-13 | Validation de la revalidation HTTP conditionnelle des pages — décision 17.80. | Pour les GET HTTP(S), utiliser `ETag` avec `If-None-Match` en priorité ; utiliser `Last-Modified`/`If-Modified-Since` lorsqu’aucun ETag utilisable n’est disponible et respecter la priorité normative d’If-None-Match si les deux sont présents. Une réponse 304 réutilise uniquement une représentation locale valide et autorisée, sans retraitement ; une réponse 200 met à jour les validateurs et déclenche une comparaison d’empreinte du contenu extrait afin d’éviter les analyses IA répétées si le contenu utile n’a pas changé. Sans validateurs, la récupération normale et les empreintes restent utilisées. Respect de no-store, no-cache, private, max-age et Vary ; validateurs et métadonnées dans PostgreSQL si leur conservation est permise, sans Redis. Tests et paramètres à l’étape 3. |
| 2026-12-13 | Validation de la limitation coordonnée de la charge par origine Web — décision 17.81. | Les requêtes des connecteurs et workers sont coordonnées par origine normalisée (schéma, hôte, port effectif). Des contrôles distincts bornent la concurrence, l’intervalle minimal entre départs et le nombre de requêtes par fenêtre. PostgreSQL conserve paramètres, compteurs et réservations atomiques temporaires avec expiration ; les tâches sont différées via Dramatiq sans immobiliser les workers. HTTPX et Playwright appliquent la même politique, y compris aux sous-ressources navigateur autorisées. `Retry-After` est respecté ; 403/refus d’accès bloquent toute tentative de contournement. Les quotas fournisseurs de la section 17.38 restent distincts et s’appliquent en parallèle. Les paramètres et tests d’interception, de concurrence, de leases et de fenêtres restent à définir à l’étape 3. |
| 2026-12-13 | Validation de la collecte hybride des pages Web — HTTP prioritaire et navigateur en repli. | `httpx` récupère les pages HTML en premier ; Playwright n’est utilisé que lorsque le contenu nécessite un rendu JavaScript. Trafilatura reste l’extracteur du HTML. Les seuils, versions, limites, isolation et métriques doivent être testés avant production. |
| 2026-12-13 | Validation de la stratégie initiale de stockage et de transfert des médias. | Les références vers les publications et médias d’origine sont privilégiées ; PostgreSQL conserve les métadonnées et références. Les téléchargements nécessaires restent temporaires dans un espace local soumis à une purge automatique. Une copie durable, uniquement utile et autorisée, est transférée vers le stockage d’EventLink via son API sécurisée ; Opportunity Agent ne maintient pas de bibliothèque média permanente indépendante et n’ajoute pas de stockage objet à son socle initial. Les contrats, limites et durées de rétention restent à formaliser. |
| 2026-12-13 | Validation de la stratégie de cache initiale — sans Redis. | Aucun service de cache dédié n’est ajouté à la première version. Les performances reposent d’abord sur l’optimisation des requêtes et index PostgreSQL ; un cache mémoire local, borné et à durée de vie limitée, peut servir uniquement à des données non critiques et recalculables. Redis ou un cache partagé ne sera réévalué qu’à partir de mesures de latence, répétition des requêtes, charge de la base, taux de succès du cache et coûts externes. Aucune donnée métier ne dépendra d’une entrée de cache comme source unique. |
| 2026-12-13 | Validation de l’authentification entre EventLink et Opportunity Agent. | Les appels REST utilisent des jetons de service opaques transmis dans l’en-tête Authorization: Bearer, limités aux opérations et environnements concernés. Les webhooks sont signés par HMAC-SHA256 sur un message incluant l’horodatage, l’identifiant d’événement et le corps brut ; le récepteur vérifie la signature, la fraîcheur et l’absence de rejeu. Les secrets sont conservés côté serveur, distincts par environnement, renouvelables et absents du dépôt et des journaux. OAuth2 n’est pas ajouté au socle initial ; ce choix sera réévalué si le nombre de services ou les besoins d’identité augmentent. |
| 2026-12-13 | Validation de la stratégie initiale d’observabilité et de monitoring. | Les événements opérationnels sont émis sous forme de logs structurés JSON, expurgés des secrets et données personnelles inutiles. Les composants exposent des métriques avec la bibliothèque `prometheus-client`, collectées par Prometheus. PostgreSQL conserve l’historique durable des tâches, leurs états et leurs transitions ; les métriques et logs ne remplacent pas cet état métier. Grafana, Loki et Elasticsearch ne sont pas ajoutés au socle initial. Les métriques, alertes, formats, rétentions et modalités de collecte seront détaillés et testés avant production. |
| 2026-12-13 | Validation de Docker et Docker Compose pour le déploiement initial. | Docker est retenu pour construire et exécuter l’image de l’application ; Docker Compose orchestre l’environnement initial comprenant l’API FastAPI, les workers Dramatiq, le processus APScheduler unique, PostgreSQL, RabbitMQ et Prometheus. Les services réutilisent l’image applicative lorsque leurs commandes diffèrent. Des volumes persistants protègent les données PostgreSQL et RabbitMQ ; les dépendances disposent de contrôles de santé et d’un démarrage ordonné lorsque pertinent. Les secrets ne sont pas versionnés. Kubernetes n’est pas introduit dans la première version. Les fichiers Compose, versions, profils, ressources et exigences de production restent à définir et tester. |
| 2026-12-13 | Validation de `uv` comme gestionnaire de projet et de dépendances Python. | `uv` est retenu pour gérer le projet, l’environnement virtuel et la résolution des dépendances. `pyproject.toml` déclare le projet et ses dépendances ; `uv.lock` est versionné afin de reproduire les installations ; `.python-version` indique la version Python retenue ; `.venv/` reste local et ignoré par Git. Les versions exactes de Python et des paquets seront verrouillées après des tests de compatibilité de l’ensemble du socle. Les groupes de dépendances, extras et commandes de synchronisation seront précisés lors de l’arborescence et de la construction de l’environnement reproductible. |
| 2026-12-13 | Validation du socle de tests automatisés — pytest. | `pytest` est retenu comme runner des tests unitaires, de composants, d’intégration et de contrats ; `pytest-cov` mesure la couverture et `pytest-asyncio` sera utilisé pour les composants asynchrones concernés. Les suites d’intégration vérifieront les dépendances réelles PostgreSQL et RabbitMQ lorsque pertinent. Les tests de contrat EventLink couvriront notamment schémas, authentification, signatures, idempotence et erreurs. Les versions, fixtures, seuils de couverture, matrices et commandes CI restent à définir et tester lors de l’étape 3. |
| 2026-12-13 | Validation de GitHub Actions comme socle d’intégration continue. | GitHub Actions est retenu pour automatiser les contrôles du dépôt : installation des dépendances via uv, lint et format avec Ruff, tests pytest et couverture, suites d’intégration avec PostgreSQL/RabbitMQ lorsque nécessaires et construction de l’image Docker. Les secrets restent dans les mécanismes sécurisés de GitHub, les permissions suivent le moindre privilège et les tests ordinaires ne dépendent pas de clés payantes externes. Aucun déploiement automatique en production n’est inclus. Les workflows, déclencheurs, versions d’actions, matrices et critères de blocage seront définis à l’étape 3. |
| 2026-12-13 | Validation de Pyright pour la vérification statique des types Python. | Pyright complète Ruff et pytest en analysant la cohérence des types avant exécution. Sa configuration sera centralisée dans `pyproject.toml` et le contrôle intégré à GitHub Actions. Le mode strict s’appliquera d’abord aux modules métier, puis sera étendu progressivement aux connecteurs et intégrations ; les exclusions devront rester ciblées et justifiées. Version, périmètre, règles et politique de blocage seront définis à l’étape 3. |
| 2026-12-13 | Validation de Pydantic Settings pour la gestion de la configuration. | Pydantic Settings est retenu pour charger et valider une configuration typée depuis les variables d’environnement. Un fichier `.env` est autorisé en développement local seulement et exclu de Git ; les secrets restent distincts par environnement et sont injectés à l’exécution. Les paramètres obligatoires ou invalides doivent provoquer une erreur explicite au démarrage. L’organisation des modules, versions, préfixes et tests sera définie à l’étape 3. |
| 2026-12-13 | Validation de la stratégie initiale de gestion et d’injection des secrets. | En développement, les secrets peuvent être fournis par un `.env` local exclu de Git. Avec Docker Compose, les secrets de déploiement sont montés sous forme de fichiers en lecture seule et lus depuis un répertoire dédié par Pydantic Settings. GitHub Secrets est utilisé uniquement pour les workflows CI de confiance. Aucun secret ne doit entrer dans le dépôt, les images, les journaux ou les artefacts. Les permissions de l’hôte, la rotation, les sauvegardes protégées et la révocation restent à formaliser avant production ; aucun coffre-fort externe dédié n’est ajouté au socle initial. |
| 2026-12-13 | Validation de HTTPX comme client HTTP sortant commun. | HTTPX est retenu pour les appels vers EventLink et les fournisseurs externes, en réutilisant la bibliothèque déjà choisie pour la collecte Web. Les composants asynchrones utilisent `httpx.AsyncClient` ; les usages synchrones peuvent utiliser `httpx.Client` sans bloquer une boucle événementielle. Les clients réutilisent des pools bornés, vérifient TLS et définissent des délais explicites. Les reprises restent contrôlées par opération et respectent les clés d’idempotence métier ; versions, paramètres et contrats détaillés seront définis aux étapes 3 et 4. |
| 2026-12-13 | Validation de la stratégie de nouvelles tentatives à deux niveaux. | Les appels HTTPX utilisent une politique courte et bornée pour les erreurs temporaires autorisées ; les tâches Dramatiq peuvent reprendre le travail complet si l’échec temporaire persiste. Les erreurs permanentes ne sont pas répétées. Les reprises respectent les budgets, les délais progressifs, `Retry-After` lorsque disponible et les garanties d’idempotence ; les résultats distants incertains doivent être vérifiés ou réconciliés plutôt que rejoués aveuglément. Aucun framework de retry supplémentaire n’est ajouté. Les paramètres et règles par endpoint restent à fixer aux étapes 3 et 4. |
| 2026-12-13 | Validation de la limitation de débit et des budgets fournisseurs avec PostgreSQL. | Les limites de requêtes, de concurrence et de consommation sont suivies séparément par fournisseur et opération. PostgreSQL conserve les compteurs, réservations et consommations partagés entre workers au moyen d’opérations atomiques ; les tâches sont différées lorsqu’une capacité n’est pas disponible. Les budgets payants sont réservés puis rapprochés de la consommation réelle lorsque celle-ci est mesurable. Aucun service Redis dédié n’est ajouté au démarrage. Quotas, fenêtres, coûts, alertes et paramètres réels doivent être vérifiés auprès des fournisseurs avant production. |
| 2026-12-13 | Validation du circuit breaker pour isoler les fournisseurs indisponibles. | Chaque fournisseur possède un circuit indépendant à trois états : CLOSED pour le fonctionnement normal, OPEN pour suspendre temporairement les appels après des défaillances temporaires persistantes, et HALF-OPEN pour autoriser un nombre borné de sondes de rétablissement. L’état partagé et les transitions atomiques sont conservés dans PostgreSQL afin de coordonner les workers et de survivre aux redémarrages. Les erreurs permanentes ne déclenchent pas seules le circuit ; les quotas et réponses 429 relèvent d’abord de la limitation de débit. Les paramètres et règles par fournisseur seront définis et testés aux étapes 3 et 4. |
| 2026-12-13 | Validation de la stratégie de repli conditionnel entre fournisseurs. | Un fournisseur alternatif ne peut être utilisé que s’il est explicitement autorisé pour l’opération et que sa compatibilité, sa qualité, ses permissions, ses conditions de traitement des données, ses quotas et son budget ont été vérifiés. Les chaînes de repli sont bornées et traçables ; idempotence et provenance sont conservées. En l’absence d’alternative admissible, la tâche est différée ou reçoit un état d’indisponibilité/résultat partiel explicite. Aucun repli vers un fournisseur non validé ni contournement de restriction n’est permis. |
| 2026-12-13 | Validation de `pip-audit` pour l’audit des vulnérabilités des dépendances Python. | `pip-audit` est retenu pour rechercher les vulnérabilités connues dans les dépendances Python issues de l’environnement verrouillé par uv. L’audit sera exécuté dans GitHub Actions, notamment lors des modifications de dépendances et périodiquement. Les vulnérabilités détectées font l’objet d’une analyse puis d’une correction testée et revue ; aucune mise à jour automatique non validée n’est appliquée. L’audit des images Docker et du système hôte reste distinct. Les environnements audités, commandes, déclencheurs et critères de blocage seront précisés à l’étape 3. |
| 2026-12-13 | Validation de Trivy pour l’analyse de sécurité des images Docker. | Trivy est retenu pour analyser l’image construite par GitHub Actions et détecter les vulnérabilités connues dans les paquets système et composants embarqués. Il complète `pip-audit`, sans le remplacer. Les contrôles de configuration Docker pris en charge pourront être activés selon une politique distincte. Les seuils de gravité, règles de blocage, exceptions, versions et déclencheurs seront définis à l’étape 3 ; aucune mise à jour automatique non validée n’est autorisée. |
| 2026-12-13 | Validation de Bandit pour l’analyse statique de sécurité du code Python. | Bandit est retenu pour détecter des motifs de code Python connus à risque. Il sera exécuté localement et dans GitHub Actions sur le code Python du dépôt, avec une configuration versionnée, des seuils de gravité/confiance et des exclusions ciblées. Les alertes seront examinées, corrigées ou exceptionnellement justifiées et réévaluées. Bandit complète Ruff, Pyright, pytest, `pip-audit` et Trivy sans remplacer la revue de code ni les tests de sécurité ; son périmètre, sa version et les critères de blocage seront définis à l’étape 3. |
| 2026-12-13 | Validation de Gitleaks pour la détection des secrets dans le dépôt Git. | Gitleaks est retenu pour analyser les changements et l’historique Git, localement et dans GitHub Actions. Une détection confirmée bloque le contrôle ; le secret exposé doit être révoqué puis renouvelé, retiré du contenu courant et, si nécessaire, traité dans l’historique Git. Les valeurs détectées ne doivent pas être recopiées dans les rapports. Les versions, commandes, profondeur historique, déclencheurs et exceptions ciblées seront définis aux étapes 3 et 4. |
| 2026-12-13 | Validation des protections de l’API contre les abus et les entrées malveillantes. | L’API applique une limitation de débit par identité de service et endpoint, coordonnée entre instances par PostgreSQL, ainsi qu’une validation Pydantic et des limites de taille/complexité des entrées. L’authentification et les permissions service-à-service, HTTPS hors développement local, les restrictions réseau et la prévention des accès aux ressources internes par des entrées non fiables sont obligatoires. Les réponses 429 et `Retry-After` sont prévues. Aucun WAF dédié n’est ajouté au départ ; les quotas, tailles, délais et contrats restent à définir et tester aux étapes 3 et 4. |
| 2026-12-13 | Validation de la stratégie de sauvegarde et de restauration de PostgreSQL. | Les sauvegardes PostgreSQL seront automatisées, cohérentes, chiffrées et stockées hors de la machine principale, avec plusieurs générations et une rétention définie. Une procédure documentée de restauration sera testée périodiquement sur un environnement isolé ; les seules copies présentes sur le volume Docker ou l’hôte ne sont pas suffisantes. Les échecs et retards doivent être surveillés. La méthode, la destination, la fréquence, la rétention et les objectifs RPO/RTO seront définis et éprouvés aux étapes 3 et 4. |
| 2026-12-13 | Validation de la persistance, de la sauvegarde et de la reprise de RabbitMQ. | RabbitMQ utilise des files durables et des messages persistants selon le contrat, avec confirmations de publication, acquittements contrôlés et volumes Docker persistants. Les définitions et la configuration du broker sont sauvegardées de façon protégée, puis restaurées lors de sa reconstruction. PostgreSQL reste la source de vérité des états de tâches ; après incident, une réconciliation idempotente détermine les tâches à republier et évite les doubles effets. Les données internes actives du broker ne sont pas copiées arbitrairement. Type de file, méthode de sauvegarde, rétention, alertes et procédures de reprise seront définis et testés aux étapes 3 et 4. |
| 2026-12-13 | Validation de Locust pour les tests de charge et de performance. | Locust est retenu pour simuler des charges progressives sur l’API FastAPI et les parcours asynchrones, et mesurer latences, débit, erreurs, ressources, files et workers. Les campagnes utilisent des environnements isolés et des données synthétiques ; les fournisseurs payants sont simulés par défaut et ne sont sollicités qu’avec un budget et une autorisation explicites. Les campagnes lourdes seront séparées des contrôles rapides de CI. Profils, seuils, environnements et fréquence restent à définir à l’étape 3 et à calibrer par mesure. |
| 2026-12-13 | Validation de la stratégie d’exécution des migrations PostgreSQL avec Alembic. | Les migrations sont exécutées une seule fois par une étape de déploiement dédiée et coordonnée, après vérification d’une sauvegarde exploitable. L’étape contrôle la révision et l’état du schéma avant la mise en service de la nouvelle version. Aucun `alembic upgrade` n’est lancé au démarrage des instances FastAPI, workers ou Scheduler. Les migrations progressives compatibles sont privilégiées ; le downgrade n’est pas supposé sûr et une correction en avant est préférée en cas de migration irréversible. Commandes, verrouillage, contrôles et tests seront précisés aux étapes 3 et 4. |
| 2026-12-13 | Validation du versionnement des API REST et des contrats d’événements. | Les endpoints REST utilisent une version majeure explicite dans le chemin, avec `/api/v1` comme première version. Les webhooks et événements portent une version de schéma indépendante de la version HTTP. Les évolutions compatibles restent additives et ne changent pas la sémantique des champs existants ; les ruptures nécessitent une nouvelle version majeure. OpenAPI, schémas versionnés, tests de contrats et périodes de coexistence/dépréciation permettent à EventLink et Opportunity Agent d’évoluer indépendamment sans rupture silencieuse. Conventions, contrats et durées de transition seront détaillés aux étapes 3 et 4. |
| 2026-12-13 | Validation du format standardisé des erreurs API — Problem Details RFC 9457. | Les erreurs HTTP utilisent `application/problem+json` et une structure commune avec les membres standard pertinents, des codes machine stables et un `request_id` de corrélation. Le statut du corps correspond au statut HTTP ; les en-têtes pertinents comme `Retry-After` sont conservés. Les messages ne divulguent ni traceback, ni chemin local, ni secret, ni valeur sensible. OpenAPI et les tests de contrats couvriront les statuts, codes et extensions ; le catalogue et le mapping détaillé seront formalisés aux étapes 3 et 4. |
| 2026-12-13 | Validation de la gestion des dates, heures et fuseaux horaires. | Les instants absolus sont stockés en UTC dans PostgreSQL (`TIMESTAMPTZ`) et les fuseaux sont identifiés par leurs noms IANA ; `zoneinfo` assure les conversions. Les dates limites sans heure restent des dates (`DATE`) et ne sont pas converties arbitrairement en minuit UTC. La provenance, le fuseau supposé et les ambiguïtés des sources sont conservés. APScheduler utilise des datetimes conscients du fuseau ; les règles de clôture des dates seules, les champs, les politiques d’ambiguïté et tzdata seront précisés aux étapes 3 et 4. |
| 2026-12-13 | Validation d’UUIDv7 pour les identifiants internes. | UUIDv7 est retenu pour les identifiants primaires des principales entités internes, stockés dans le type PostgreSQL `UUID`. Chaque service conserve son propre espace d’identifiants et échange des références opaques ; les correspondances externes sont explicites. L’ordre temporel UUIDv7 est approximatif et ne remplace pas les horodatages métier. Les UUID ne sont ni des secrets ni des autorisations, et les clés d’idempotence restent distinctes. Le générateur, la bibliothèque/version et les conventions seront définis à l’étape 3. |
| 2026-12-13 | Validation de `uuid.uuid7()` de la bibliothèque standard sous condition Python 3.14+. | Aucun paquet UUID tiers ne sera ajouté si la version minimale du projet est Python 3.14 ou ultérieure et si les tests de compatibilité du socle le permettent. La machine de développement utilise actuellement Python 3.12.8, qui ne fournit pas `uuid.uuid7()` dans sa bibliothèque standard. Si une version antérieure à 3.14 doit être retenue, le générateur sera réévalué explicitement avant implémentation ; aucun remplacement silencieux n’est autorisé. La version Python minimale reste à confirmer à l’étape 3. |
| 2026-12-13 | Validation des pools SQLAlchemy bornés pour PostgreSQL. | L’API, les workers Dramatiq et le Scheduler utilisent des pools indépendants par processus ; les sessions sont courtes, libérées systématiquement et jamais partagées entre tâches concurrentes. Le budget de connexions est calculé globalement en tenant compte des instances, workers, migrations, administration et de `max_connections` PostgreSQL. Les timeouts et la saturation sont surveillés. PgBouncer n’est pas ajouté au départ et ne sera réévalué que sur la base de mesures et de tests de compatibilité. Les valeurs exactes seront dimensionnées à l’étape 3. |
| 2026-12-13 | Validation des modes d’accès PostgreSQL selon les composants. | FastAPI utilise SQLAlchemy asynchrone (AsyncSession) avec Psycopg 3 async ; les workers Dramatiq utilisent SQLAlchemy synchrone (Session) avec Psycopg 3 sync ; APScheduler reste synchrone par défaut ; Alembic utilise une connexion dédiée lors de la migration. Moteurs, pools, sessions et cycles de vie sont distincts ; les sessions ne sont jamais partagées et les transactions restent courtes. Versions, URL et configuration seront précisées à l’étape 3. |
| 2026-12-13 | Validation de `READ COMMITTED` comme isolation PostgreSQL par défaut. | Les transactions applicatives utilisent READ COMMITTED. Les opérations sensibles reposent sur des transactions atomiques et courtes, des contraintes d’intégrité et d’unicité, des mises à jour conditionnelles et des verrous ciblés selon les invariants. Les interblocages et conflits transitoires peuvent faire l’objet de reprises bornées de la transaction entière lorsque le traitement est rejouable. SERIALIZABLE n’est envisagé que pour un cas précis, avec justification et tests de concurrence. Les invariants, verrous et reprises seront détaillés à l’étape 4. |
| 2026-12-13 | Validation de la gouvernance et des tests de migrations PostgreSQL avec Alembic. | Toute évolution du schéma est livrée sous forme de révision versionnée, relue et testée ; les migrations générées automatiquement ne sont jamais acceptées sans revue. Un seul exécuteur agit sur une base à la fois, avec contrôle de révision et sauvegarde restaurable pour les opérations à risque. Les déploiements suivent une compatibilité progressive expand–migrate–contract afin de préserver les anciennes API, les workers et les tâches en attente. Les backfills sont bornés et reprenables ; les opérations destructrices et downgrades exigent une justification et des tests spécifiques. La CI vérifie les migrations sur PostgreSQL réel depuis une base vierge et depuis les révisions supportées, puis confirme la révision attendue avant activation des nouvelles instances. Commandes, verrous, matrices et seuils CI seront précisés à l’étape 3. |
| 2026-12-13 | Validation des contrôles de santé et de disponibilité des composants. | Les services distinguent startup (initialisation), liveness (processus vivant) et readiness (capacité à accepter du travail). La liveness reste indépendante des dépendances externes pour éviter les redémarrages en cascade ; la readiness vérifie uniquement les dépendances nécessaires au rôle du composant. Des contrôles adaptés sont prévus pour FastAPI, Dramatiq, APScheduler, PostgreSQL et RabbitMQ ; les healthchecks sont intégrés à Docker Compose et la surveillance à Prometheus. Les sondes restent légères, bornées et ne révèlent aucun secret ni diagnostic interne. Les seuils, délais, heartbeats et contrats exacts seront définis à l’étape 3 puis testés. |
| 2026-12-13 | Validation de l’arrêt coordonné et du drainage des tâches. | SIGTERM déclenche un arrêt gracieux : readiness retirée avant drainage, API cesse d’accepter de nouvelles requêtes, workers Dramatiq cessent la consommation et terminent les tâches en cours dans un délai borné, tandis que les messages non acquittés peuvent être redélivrés par RabbitMQ. APScheduler suspend les nouveaux déclenchements et conserve un seul processus actif ; les occurrences et états métier sont réconciliés depuis PostgreSQL. Les pools, sessions et clients sont fermés après drainage. SIGKILL reste un dernier recours à l’expiration du délai ; idempotence et réconciliation protègent les tâches interrompues et les synchronisations EventLink. Les délais, paramètres ASGI/Docker et tests seront définis à l’étape 3. |
| 2026-12-13 | Validation de la corrélation, des logs structurés et du traçage distribué. | Les logs techniques sont structurés en JSON avec horodatage UTC et champs communs. Un correlation ID suit un parcours métier de bout en bout, un request ID identifie chaque requête HTTP, et trace IDs/span IDs servent au traçage distribué avec propagation W3C Trace Context. Le contexte est transmis entre FastAPI, HTTPX, Dramatiq/RabbitMQ et les événements EventLink ; les retries conservent la corrélation et peuvent créer un nouveau segment de trace lié au parcours initial. Les traces instrumentent les frontières importantes sans exporter prompts, payloads ou données sensibles par défaut. Un audit métier minimal, append-only au niveau applicatif, reste conservé dans PostgreSQL. Les secrets et données personnelles non nécessaires sont expurgés ; Prometheus ne reçoit pas d’identifiants à forte cardinalité comme labels. Le choix d’instrumentation, les exporters, destinations et politiques de rétention seront définis aux étapes 3 et 4. |
| 2026-12-13 | Validation de la classification et du traitement des erreurs métier et techniques. | Les erreurs sont classées en validation/contrat, métier attendue, technique temporaire, technique permanente/configuration et inattendue/indéterminée. Une hiérarchie d’exceptions interne indépendante des frameworks normalise les erreurs des adaptateurs. Seules les erreurs temporaires autorisées peuvent déclencher les reprises bornées HTTPX/Dramatiq ; les refus métier, erreurs de validation et permanentes ne sont pas répétées. Le circuit breaker ne compte que les défaillances temporaires pertinentes ; les 429 suivent la limitation de débit. Un effet distant incertain est vérifié ou réconcilié avant rejeu. Les codes d’erreur sont stables ; HTTP utilise Problem Details RFC 9457. Les tâches distinguent échec, résultat partiel, annulation, indisponibilité et quarantaine. Les erreurs inattendues sont tracées sans exposer de secrets ; catalogue, hiérarchie, mapping HTTP et politiques par opération seront définis aux étapes 3 et 4. |
| 2026-12-14 | Validation de la séparation des stacks et de l'arborescence racine du dépôt (décision 18.1). | Le backend Python et l'infrastructure sont séparés au niveau racine ; les frontières internes sont nommées explicitement. Le dépôt reste initialement une seule application backend modulaire, sans microservices prématurés ni interface utilisateur propre. Le détail des sous-modules et fichiers reste à concevoir à l'étape 3. La politique de travail impose des commits petits, fréquents, cohérents et validés. |
| 2026-12-14 | Validation de l'emplacement des fichiers de configuration Python (décision 18.2). | Le projet uv unique est installé dans backend/. Les fichiers pyproject.toml, uv.lock et .python-version y sont regroupés ; l'environnement virtuel local .venv/ y réside et reste ignoré par Git. Ruff, Pyright et pytest sont configurés dans le pyproject.toml du backend. Depuis la racine, les commandes uv ciblent explicitement backend/ avec --project backend. Aucun projet Python parallèle n'est créé à la racine. |
| 2026-12-14 | Validation de la politique de dépendances entre modules (décision 18.3). | Le domaine ne dépend d'aucune technologie externe ; application définit les ports et orchestre les cas d'utilisation. API, messagerie et planification sont des adaptateurs entrants ; connecteurs, IA, intégrations et persistance implémentent les ports applicatifs. Les adaptateurs ne se couplent pas directement entre eux et aucun modèle ORM ni objet HTTP ne traverse les frontières. L'observabilité est transversale et injectée, sans dépendance du domaine. Les cycles d'import et violations seront contrôlés automatiquement avant la clôture de l'étape 3. |
| 2026-12-14 | Validation de l'organisation interne de application/ (décision 18.4). | application/ est structurée en use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/. Les cas d'utilisation expriment les intentions applicatives ; les workflows coordonnent les parcours composés et reprenables ; les ports définissent les capacités requises ; les contrats transportent les commandes, requêtes et résultats sans exposer les modèles techniques ; les erreurs applicatives portent des catégories et codes stables. Les règles de dépendance 18.3 restent obligatoires. |
| 2026-12-14 | Validation de l'organisation détaillée de use_cases/ (décision 18.5). | Six familles sont retenues : discovery/, opportunity_lifecycle/, source_item_matching/, recommendations/, knowledge_assistance/ et eventlink_synchronization/. Les opérations sont nommées par verbe et objet ; elles utilisent des entrées typées, des résultats explicites et les seuls ports/workflows autorisés. Les profils et préférences restent sous la propriété d'EventLink. Le rapprochement des publications sources reste distinct du classement personnalisé ; les réponses documentaires reposent sur les preuves disponibles. |
| 2026-12-14 | Validation de l'organisation détaillée de workflows/ (décision 18.6). | Cinq familles sont retenues : discovery/, opportunity_processing/, knowledge_assistance/, recommendation_evaluation/ et eventlink_synchronization/. Les workflows coordonnent les parcours métier sans embarquer les détails des adaptateurs, du broker ou du planificateur. La supervision des tâches, leur exécution asynchrone, les déclenchements planifiés et les livraisons EventLink restent des responsabilités distinctes. Les états nécessaires à la reprise sont persistés ; les tests couvrent les parcours partiels, reprises, annulations, redémarrages et effets idempotents. |
| 2026-12-14 | Validation de l'organisation détaillée de application/ports/ (décision 18.7). | Les ports sont regroupés par capacités dans repositories/, source_connectors/, ai/, integrations/, task_dispatching/ et transactions/. Les contrats restent indépendants des technologies, modèles ORM, transports et SDK ; les adaptateurs concrets les implémentent dans leurs modules respectifs. Chaque port doit répondre à un besoin réel et être testable par substitution. |
| 2026-12-14 | Validation de l'organisation détaillée de domain/ (décision 18.8). | Le domaine est organisé en shared/, source_governance/, source_items/, opportunities/, matching/ et recommendations/. Les entités et objets-valeurs portent les concepts et invariants ; les politiques expriment les règles métier transversales et les événements décrivent des faits métier accomplis. Le domaine reste indépendant de l'application, des frameworks, des fournisseurs IA, du stockage et des transports. Les frontières d'agrégats et les contrats détaillés restent à préciser avant l'implémentation. |
| 2026-12-14 | Définition de l'organisation de l'Agent Orchestrator (décision 18.9). | L'orchestration applicative est séparée des workflows, du déclenchement planifié et de l'exécution Dramatiq. L'état durable, les transitions, budgets, dépendances, priorités, annulations et reprises relèvent de application/orchestration/ ; PostgreSQL conserve la vérité et l'outbox protège la publication des tâches. |
| 2026-12-14 | Définition de l'organisation de connectors/ (décision 18.10). | Les connecteurs sont séparés par capacité/source et partagent des contrôles de transport et sécurité. HTTPX reste prioritaire, Playwright est un repli soumis aux mêmes autorisations, les parseurs sont sans réseau interne et les résultats restent des observations sourcées. Les règles robots, SSRF, limites, quotas et régulation coordonnée s'appliquent avant l'acquisition. |
| 2026-12-14 | Définition de l'organisation de ai/ (décision 18.11). | Le module IA encapsule LiteLLM, l'analyse structurée, la détection de langue, les embeddings Qwen3-Embedding-0.6B, le chunking, la récupération hybride PostgreSQL et la génération sourcée. Les modèles restent non autoritaires ; prompts, versions, budgets, citations, abstention, sécurité et évaluation sont explicitement gérés. |
| 2026-12-14 | Définition de l'organisation de integrations/ (décision 18.12). | Les communications sortantes EventLink sont isolées derrière des gateways HTTPX, un publisher de webhooks signés, un client de réconciliation et un adaptateur de transfert média. Les contrats, signatures, idempotence, accusés techniques et confirmations métier restent distincts ; comptes et préférences demeurent propriété d'EventLink. |
| 2026-12-14 | Définition de l'organisation de persistence/ (décision 18.13). | persistence/ devient l'unique frontière des modèles ORM, sessions, requêtes SQL, transactions et migrations. Les repositories implémentent les ports ; outbox/inbox, quotas, budgets, circuits, leases et audit sont durables dans PostgreSQL. Les accès sync/async sont séparés et les migrations sont exécutées hors démarrage des processus applicatifs. |
| 2026-12-14 | Définition de l'organisation de messaging/ (décision 18.14). | messaging/ implémente TaskDispatcher et exécute des acteurs Dramatiq via RabbitMQ. Les tâches restent persistées dans PostgreSQL, les messages sont minimaux, les publications reposent sur l'outbox, les redélivrances sont supposées possibles et l'idempotence, les confirmations, la propagation W3C et l'arrêt gracieux sont obligatoires. |
| 2026-12-14 | Définition de l'organisation de scheduling/ (décision 18.15). | scheduling/ utilise APScheduler uniquement comme mécanisme de déclenchement ; le Scheduler est unique au départ et protégé par lease. PostgreSQL conserve occurrences et états ; chaque déclenchement est idempotent et remis à l'Orchestrator. Le rattrapage, les fuseaux et les politiques de chevauchement sont explicites. |
| 2026-12-14 | Définition de l'organisation de api/ (décision 18.16). | api/ devient l'adaptateur HTTP FastAPI : routes minces, dépendances d'authentification et permissions, contrats Pydantic de transport, traitement des webhooks signés, réponses asynchrones et erreurs Problem Details. Les schémas HTTP restent distincts du domaine, de la persistance et des contrats applicatifs. |
| 2026-12-14 | Définition de l'organisation de observability/ (décision 18.17). | L'instrumentation applicative est isolée dans observability/ avec logs JSON expurgés, métriques à faible cardinalité, traces OpenTelemetry, propagation et health probes. Les services de collecte et stockage restent dans infrastructure/observability/ ; audit métier et télémétrie technique demeurent distincts. |
| 2026-12-14 | Définition de la configuration et de la composition des dépendances (décision 18.18). | Pydantic Settings centralise configuration et secrets injectés ; bootstrap/ compose les dépendances concrètes séparément pour API, workers et Scheduler. L'injection est explicite, les ressources sont créées/fermées par cycle de vie, les migrations restent séparées et aucun secret n'est versionné ou journalisé. |
| 2026-12-14 | Définition de l'organisation des tests du backend (décision 18.19). | Les tests sont séparés en niveaux unitaires, intégration, contrats, architecture, sécurité, e2e et performance. Les suites rapides substituent les ports ; les services réels sont réservés aux tests d'intégration isolés et les fournisseurs payants sont simulés par défaut. Les seuils initiaux sont 85 % de couverture globale et 95 % de branches pour les invariants domaine critiques. |
| 2026-12-14 | Définition de l'organisation d'infrastructure/ (décision 18.20). | infrastructure/ contient les configurations Docker/Compose, PostgreSQL, RabbitMQ et observabilité, sans code métier ni secret. Les profils dev/test/prod, images épinglées, services privés, volumes persistants, limites de ressources, healthchecks, sauvegardes et migrations de release sont séparés et testables. |
| 2026-12-14 | Définition des scripts, de la documentation et de l'automatisation du dépôt (décision 18.21). | Les responsabilités de docs/, scripts/ et .github/ sont séparées. La CI qualité, sécurité et conteneur reproduit les contrôles locaux ; backend/pyproject.toml et uv.lock restent les seules références Python ; les actions et outils externes sont épinglés, les secrets et données locales exclus, et aucun déploiement production automatique n'est permis. |
| 2026-12-14 | Audit transversal et clôture de l'étape 3 (décision 18.23), réalisés dans le cadre du mandat de traiter tous les points restants de cette phase. | Les décisions structurelles 18.1 à 18.22 sont approuvées comme référence de conception. L'arborescence racine est alignée sur application/orchestration/, configuration/, bootstrap/, infrastructure/, les scripts et les fichiers de contribution/sécurité. Le contrôle d'architecture est défini par analyse AST standard-library et détection de cycles ; les checks qualité, intégration, sécurité et conteneur constituent les contrôles requis avant fusion. L'étape 3 est close sur le plan documentaire ; aucune implémentation ni validation d'exécution n'est déclarée. Les scénarios détaillés sont transférés à l'étape 4 et les tests réels à l'étape 5. |
| 2026-12-14 | Validation du cycle complet de découverte communautaire (décision 19.1). | Le Scheduler déclenche une occurrence persistée et idempotente ; l'Agent Orchestrator accepte et supervise le cycle selon les priorités, budgets et limites. Le Search Planner prépare un plan compatible avec la gouvernance des sources ; les connecteurs produisent des Source Items sourcés, analysés et persistés. Le matching reste distinct du classement personnalisé ; les règles déterministes valident les opportunités avant l'actualisation du catalogue. La synchronisation vers EventLink demeure un workflow distinct, durable et réconciliable. Les états de tâche, complétude, validation métier et livraison restent séparés ; les résultats partiels, erreurs, reprises et annulations sont explicites. |
| 2026-12-14 | Validation du traitement des publications et de la constitution des opportunités canoniques (décision 19.2). | Le traitement distingue la déduplication technique des Source Items, la détection de publications modifiées, le rapprochement métier et la consolidation des opportunités. Chaque assertion de champ conserve sa preuve, sa provenance, sa nature (explicite, inférée, manquante ou contradictoire) et les références de version. Le Matching Engine produit des décisions explicables ; une similarité seule ou un score IA ne provoque aucune fusion. Les éditions distinctes et contraintes CANNOT_LINK sont respectées. Les états de preuve/validation restent distincts du cycle de vie canonique ; les corrections sont versionnées, idempotentes et traçables. |
| 2026-12-14 | Définition des contrôles d'architecture et de conformité du dépôt (décision 18.22). | Un contrôle interne AST/graphe d'imports, exécuté localement et dans pytest/CI, vérifie frontières, cycles, imports interdits, modèles ORM et secrets. Les contrôles rapides de qualité, tests, sécurité, build et Compose deviennent bloquants avant fusion ; les campagnes lentes restent séparées. |
| 2026-12-14 | Validation de `icalendar` pour le parsing initial des calendriers — décision 17.85. | `icalendar` 7.3.3 est retenu pour parser les fichiers iCalendar `.ics`, avec référence de version publiée le 8 décembre 2026, compatibilité Python 3.14 déclarée et licence BSD-2-Clause à revérifier lors du verrouillage. HTTPX réalise le téléchargement ; le parseur n'accède pas lui-même au réseau. Périmètre initial centré sur `VEVENT` ; `VTODO`, `VJOURNAL` et `VALARM` ne deviennent pas des opportunités. Conserver UID, dates, fuseaux/VTIMEZONE, propriétés utiles et provenance. Distinguer DATE, DATE-TIME UTC, DATE-TIME avec TZID et date/heure flottante ; aucune attribution arbitraire de fuseau. Préserver RRULE, RDATE, EXDATE et RECURRENCE-ID ; ne pas développer sans borne les occurrences. Aucun moteur additionnel de récurrence n'est retenu : `recurring-ical-events` (LGPL-3.0-or-later) est seulement un candidat soumis à revue de licence et d'architecture. Contenus et URL non fiables, tailles/profondeur/temps limités, erreurs explicites, UID interprété dans le contexte de la source. Versions, conversions temporelles, récurrences, licences et tests Python 3.14 à l'étape 3. |
| 2026-12-14 | Validation du parsing initial de JSON Feed — décision 17.84. | Utiliser le module standard `json` de Python pour décoder JSON Feed et les modèles Pydantic déjà retenus pour valider et normaliser le format, sans dépendance spécialisée. Cibler JSON Feed 1.1 et accepter 1.0 en compatibilité ; reconnaître `application/feed+json` et `application/json` seulement lorsque le document valide effectivement le schéma JSON Feed. Exiger `version`, `title`, `items` et un identifiant `id` non vide pour chaque élément ingéré. Extraire les titres, URL, contenus texte/HTML, auteurs, tags, dates, pièces jointes et métadonnées lorsqu'ils existent ; préserver sans interprétation arbitraire les extensions inconnues. Limiter taille, profondeur, nombre d'éléments et ressources ; rejeter JSON invalide, clés dupliquées et constantes non standard ; contenus non fiables, provenance et réingestion idempotente. Une entrée absente d'un instantané ultérieur ne prouve pas sa suppression. Versions, limites, modèles et tests Python 3.14 à l'étape 3. |
| 2026-12-14 | Validation de `defusedxml.ElementTree` pour le parsing initial des sitemaps XML — décision 17.83. | `defusedxml.ElementTree` est retenu comme parseur XML défensif initial, avec traitement incrémental lorsque pertinent ; HTTPX réalise seul le téléchargement. Prise en charge des sitemaps `urlset`, index `sitemapindex` et variantes `.xml.gz`. Extraction des URL et de `lastmod` sans interpréter ce dernier comme une preuve d'actualité métier. Respect des limites du protocole (50 000 URL et 50 Mo non compressés par fichier), avec plafonds supplémentaires sur les octets compressés, le taux/volume de décompression, la durée et la profondeur des index. DTD, entités et accès externes interdits ; URL découvertes contrôlées avant collecte selon gouvernance, robots.txt et limitation par origine. Déduplication des sitemaps, prévention des cycles, traitement partiel explicite. Version, dépendances, limites précises et tests de sécurité/compatibilité Python 3.14 à l'étape 3. |
| 2026-12-14 | Validation de `feedparser` pour le parsing initial des flux RSS et Atom — décision 17.82. | `feedparser` 6.0.14 est retenu pour analyser les corps déjà téléchargés par HTTPX ; la version publiée le 30 juillet 2026 déclare Python 3.14 et la licence BSD-2-Clause. Le parseur ne réalise pas le transport réseau. RSS 0.9x, RSS 1.0/RDF, RSS 2.0, Atom 0.3 et Atom 1.0 sont les formats visés ; JSON Feed, sitemaps XML et iCalendar restent séparés. Les identifiants, URL, titres, contenus, auteurs, catégories, médias, dates et provenance sont conservés lorsque disponibles. `bozo`, erreurs, complétude, assainissement HTML et contenu non fiable sont traités explicitement. Réingestion idempotente ; disparition d’une entrée du flux ne vaut pas preuve de suppression. Compatibilité, dépendances, formats, encodages et tests à l’étape 3. |
| 2026-12-14 | Clôture de l'étape 2 — choix technologiques structurants. | L'utilisateur a validé les 84 décisions de 17.2 à 17.85. La revue du registre ne révèle plus de choix technologique majeur en attente pour le socle initial. Les versions exactes, configurations, ressources, tests de compatibilité/sécurité, benchmarks fournisseurs et paramètres de production sont reportés aux étapes 3 et 4 ; les points métier et d'interface restent dans leur étape respective. Cette clôture n'autorise pas l'implémentation, qui demeure bloquée jusqu'à la définition suffisante et la validation des étapes 1 à 4. |

## 16. Revue globale de cohérence — résultats et synthèse

**ÉTAT : REVUE GLOBALE TERMINÉE — SYNTHÈSE FINALE VALIDÉE PAR L'UTILISATEUR LE 2026-12-12.** Les huit constats REV-01 à REV-08 sont résolus et validés. Cette revue confirme la cohérence de l'architecture logique de l'étape 1 ; elle ne remplace ni les choix technologiques de l'étape 2, ni l'arborescence détaillée de l'étape 3, ni les workflows et contrats détaillés de l'étape 4. Les choix techniques et paramètres chiffrés qui leur sont réservés restent à traiter dans ces étapes.

### 16.1 Éléments confirmés cohérents

- Les dix composants principaux ont chacun une responsabilité identifiable ; le moteur de recherche multi-sources est une capacité composée, et non un onzième composant artificiel.
- Les deux services transversaux (Knowledge Retrieval et Monitoring & Job History) soutiennent les composants sans se substituer à leurs responsabilités.
- Le Scheduler déclenche au moment prévu ; l'Orchestrator coordonne l'exécution ; les composants spécialisés réalisent le travail métier.
- Les quatre modes de recherche réutilisent le même pipeline et le même catalogue, tout en conservant des déclencheurs et des objectifs distincts.
- EventLink reste propriétaire des comptes, préférences, autorisations, interfaces et notifications ; l'agent conserve les sources, collectes, analyses, validations, catalogue et calcul des recommandations.
- Les états des tâches, les statuts métier des opportunités, les niveaux de validation et les états de livraison sont des dimensions distinctes.
- Les contenus externes sont non fiables ; les accès doivent être autorisés ; les quotas, coûts, reprises et traitements IA sont contrôlés.
- L'architecture est modulaire : les composants ne supposent pas un déploiement en microservices.

### 16.2 Clarifications intégrées pendant la revue

- Le workflow conversationnel précise désormais que toute recherche personnalisée consulte d'abord le catalogue et ne lance une recherche externe ciblée que si les résultats connus sont insuffisants. Les nouveaux résultats doivent ensuite traverser le pipeline de validation avant d'être proposés.
- La section 8 est explicitement identifiée comme un rappel conceptuel historique ; la section 5.19 est la conception détaillée de référence pour le RAG.

### 16.3 Synthèse des huit constats traités

| ID | Point examiné | Risque initial | État de résolution |
|---|---|---|---|
| REV-01 | Définir la résolution automatique des opportunités `REVIEW_REQUIRED` sans équipe humaine : recherche complémentaire bornée, réévaluation, règles de publication prudente et conservation des cas non résolus. | Opportunités bloquées sans fin, recherches répétitives coûteuses ou publication d'informations incertaines. | VALIDÉ |
| REV-02 | Définir le cycle de vie des critères et veilles transmis par EventLink : création, mise à jour, suspension, suppression, révocation, expiration, synchronisation et comportement en cas de désynchronisation. | Recommandations calculées sur des critères périmés ou conservés après révocation. | VALIDÉ — section 16.5. |
| REV-03 | Définir le protocole de synchronisation d'une opportunité : accusé de réception, confirmation métier, rejet, nouvelle tentative, mise en quarantaine et réconciliation après perte de réponse. | État `ACTIVE` incohérent entre les deux systèmes ou doublons. | VALIDÉ — section 16.6. |
| REV-04 | Formaliser les parcours complets d'une recherche et d'une recommandation, y compris résultats partiels, absence de résultat, annulation, dépassement de budget et indisponibilité prolongée. | Comportement imprévisible aux frontières entre composants. | VALIDÉ — section 16.7. |
| REV-05 | Définir la gouvernance des sources : critères d'activation, vérification des conditions d'utilisation, réévaluation des permissions, retrait d'une source et traitement des contenus devenus inaccessibles. | Collecte non autorisée ou dépendance à une source dont les conditions ont changé. | VALIDÉ — section 16.8. |
| REV-06 | Définir les règles de conservation, d'effacement et de minimisation pour les critères pseudonymisés, historiques de recherche, contenus collectés, médias, preuves, données dérivées et journaux. | Conservation excessive, données personnelles résiduelles ou impossibilité de répondre à une demande d'effacement. | VALIDÉ — section 16.9 ; durées chiffrées et mécanismes techniques aux étapes 2 et 4. |
| REV-07 | Définir le contrat des recommandations : identifiant/version de profil opaque, portée d'une recommandation, raisons, critères inconnus, révocation et déduplication des événements. | Résultats attribués au mauvais utilisateur, critères personnels divulgués, recommandations obsolètes ou événements répétés. | VALIDÉ — section 16.10 ; schéma et transport détaillés aux étapes 2 et 4. |
| REV-08 | Définir le parcours de correction d'une erreur de fusion : séparation des groupes de Source Items, conservation des identifiants et de la filiation, correction versionnée du catalogue, synchronisation corrective avec EventLink et actualisation des recommandations déjà transmises. | Corruption persistante du catalogue, références externes incohérentes, recommandations erronées ou nouvelle fusion incorrecte. | VALIDÉ — section 16.11 ; contrats détaillés aux étapes 2 et 4. |

Les huit constats REV-01 à REV-08 ont tous été traités et validés par l'utilisateur ; leurs décisions détaillées constituent la référence de conception dans les sections correspondantes. Il ne reste aucun constat de cohérence de cette série en attente. Les choix techniques, seuils, durées chiffrées, schémas d'API et scénarios détaillés qui restent à définir sont explicitement reportés aux étapes 2 à 4 et ne remettent pas en cause les principes fonctionnels validés.

### 16.4 REV-01 — Traitement autonome des opportunités ambiguës ou contradictoires

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** Le projet est porté par une seule personne, sans équipe de modération et sans volonté de recruter ou d’engager des vérificateurs. Le fonctionnement normal d’Opportunity Agent ne doit donc dépendre d’aucune intervention humaine. La revue devient un processus automatique de recherche de preuves, de réévaluation et de mise en attente prudente.

#### 16.4.1 Déclenchement

Le parcours automatique est déclenché lorsqu'une règle explicite détecte notamment :

- une contradiction crédible sur une date limite, l'éligibilité, le financement, le lieu, l'ouverture ou l'annulation ;
- une preuve importante absente, inaccessible ou trop ancienne ;
- des informations ambiguës ou incomplètes qui empêchent une décision suffisamment fiable ;
- un rapprochement incertain entre plusieurs opportunités, qui pourrait entraîner une fusion erronée ;
- une anomalie technique ou documentaire affectant la fiabilité d'un champ essentiel.

Le motif doit être associé aux champs concernés et à des éléments observables. Un score IA faible, pris isolément, ne suffit pas à déclarer une opportunité fausse.

#### 16.4.2 Résolution automatique en plusieurs étapes

Sans attendre une intervention humaine, le système doit :

1. identifier précisément les champs bloquants et les questions factuelles à résoudre ;
2. consulter les preuves déjà présentes dans le catalogue et l'historique des Source Items ;
3. relancer, lorsque cela est autorisé et utile, une recherche ciblée auprès de sources officielles ou de sources indépendantes pertinentes ;
4. récupérer les nouvelles publications via les connecteurs autorisés et les faire passer par l'ingestion, l'analyse, la validation et la déduplication normales ;
5. comparer les nouvelles preuves aux anciennes en tenant compte de leur autorité, fraîcheur, indépendance et portée ;
6. réévaluer les seuls champs concernés, puis l'opportunité dans son ensemble ;
7. enregistrer le résultat, les preuves et les raisons de la décision, y compris lorsque le blocage demeure.

Les relances sont bornées par les quotas, budgets, délais et politiques des sources. Le système ne doit pas rechercher indéfiniment la même information ni contourner les restrictions d'accès.

#### 16.4.3 Règles de décision sans validation humaine

- **Preuves suffisantes et concordantes :** le système peut lever le blocage si les règles déterministes de validation sont satisfaites. L'opportunité repasse par le cycle métier normal avant toute publication.
- **Information non essentielle manquante :** si les critères minimaux de publication sont satisfaits, l'opportunité peut être proposée avec le champ explicitement indiqué comme inconnu ou non confirmé. Le système ne doit jamais inventer une valeur pour compléter la fiche.
- **Contradiction critique non résolue :** l'opportunité reste bloquée et n'est pas publiée comme vérifiée. Cela concerne notamment les divergences sur l'éligibilité, une date limite déterminante, les frais/financements, l'ouverture ou l'annulation.
- **Source inaccessible ou absence de preuve :** l'absence de réponse n'est pas interprétée comme une confirmation ni comme une preuve de fausseté. Le dossier reste non résolu.
- **Contenu clairement invalide ou hors périmètre :** il peut être rejeté selon des règles explicites et traçables, sans demander à un opérateur de confirmer le résultat.
- **Rapprochement incertain :** les opportunités restent séparées tant que les signaux ne justifient pas un rattachement automatique à forte confiance et sans contradiction critique.

La publication ne doit pas être bloquée pour une simple absence de corroboration si une source unique est suffisamment officielle, pertinente, récente et complète pour les champs essentiels. La qualité et la portée de la preuve comptent davantage que le simple nombre de sources.

#### 16.4.4 Traitement des statuts

- `REVIEW_REQUIRED` signifie qu'un contrôle automatique complémentaire est nécessaire ; il ne représente pas une tâche assignée à une équipe humaine.
- Tant qu'une contradiction critique ou une lacune bloquante subsiste, l'opportunité reste `REVIEW_REQUIRED` et n'est pas transmise à EventLink comme opportunité publiable.
- Lorsque les preuves deviennent suffisantes, le moteur de validation réévalue le dossier et l'Opportunity Engine applique une transition autorisée, par exemple vers `CANDIDATE`, puis `PUBLISHABLE` si les contrôles requis sont satisfaits.
- Un rejet automatique n'est permis que pour un motif explicite et suffisamment établi ; il est enregistré avec ses preuves et sa règle de décision.
- Les statuts de validation, le statut métier et l'état de synchronisation avec EventLink restent distincts.

#### 16.4.5 File d'attente et absence totale d'opérateur

Il n'existe pas de dépendance à une équipe de modération, de recrutement, de prestataire ou d'opérateur externe. Les dossiers non résolus sont conservés dans un état interne consultable, réexaminés uniquement lorsqu'un événement pertinent survient ou lors d'une nouvelle collecte planifiée, et priorisés selon leur importance et leur fraîcheur.

Aucun délai dépassé ne provoque une publication automatique. Si aucune preuve suffisante n'est trouvée, le système préfère ne pas publier une opportunité incertaine plutôt que de présenter une information trompeuse. Le fonctionnement du catalogue et des recherches continue pour les autres opportunités.

Le propriétaire du projet peut naturellement consulter les résultats et intervenir manuellement s'il le souhaite, mais cette intervention reste facultative et ne constitue pas une condition de fonctionnement ni une charge opérationnelle obligatoire.

#### 16.4.6 Traçabilité et maîtrise des ressources

Chaque cycle de résolution conserve : l'identifiant et la version de l'opportunité, les champs bloquants, les requêtes et sources consultées, les preuves nouvelles et anciennes, les dates, les règles appliquées, le résultat de la comparaison, la décision automatique et le motif du maintien ou de la levée du blocage. Les journaux ne recopient pas inutilement les contenus complets ou les données personnelles.

Les nouvelles recherches sont limitées en nombre et en coût, mises en cache lorsque c'est pertinent et déclenchées à nouveau seulement si une source, une version ou une information utile a changé. Les échecs et limites d'accès sont enregistrés sans boucle de reprise infinie.

#### 16.4.7 Points encore ouverts

Restent à préciser aux étapes 2 et 4 : les règles par catégorie pour distinguer les champs critiques des champs facultatifs, le nombre et le rythme des relances, les budgets par dossier, les événements de réévaluation et les seuils de publication/rejet. Les principes de conservation et d'archivage sont désormais validés sous REV-06 (section 16.9) ; leurs durées chiffrées et paramètres de purge restent à établir avant la mise en production.

### 16.5 REV-02 — Cycle de vie des critères et des veilles transmis par EventLink

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** EventLink reste la source de vérité pour les profils, préférences, critères de recherche, veilles enregistrées et autorisations de l’utilisateur. Opportunity Agent ne possède pas ces données comme référentiel maître : il reçoit uniquement les éléments minimaux nécessaires à l’exécution de traitements personnalisés.

#### 16.5.1 Création et identification

- Lorsqu’un utilisateur crée une recherche personnalisée ou une veille dans EventLink, celui-ci transmet à l’agent un événement ou une commande de création.
- Chaque objet transmis possède un identifiant opaque stable, un type (recherche ponctuelle ou veille persistante), une version et une référence pseudonyme à l’utilisateur ou au profil concerné.
- L’agent conserve la version reçue et les critères minimaux nécessaires à l’exécution. Il ne crée pas de compte utilisateur autonome et ne tente pas de reconstituer l’identité réelle de la personne.
- Une recherche ponctuelle et une veille persistante restent distinguées : la première déclenche une exécution limitée ; la seconde autorise des exécutions périodiques tant qu’elle demeure active.

#### 16.5.2 Mise à jour et versionnement

- Toute modification des critères ou préférences pertinentes est transmise par EventLink avec une nouvelle version.
- L’agent applique la version la plus récente connue et recalcule les tâches ou recommandations personnalisées affectées.
- Une mise à jour ne doit pas être interprétée comme la création d’une nouvelle veille si l’identifiant stable désigne le même objet.
- Les événements reçus en double ou dans le désordre ne doivent pas faire régresser l’état connu vers une ancienne version. Les règles techniques d’idempotence, d’accusé de réception et de réconciliation seront détaillées dans les contrats de l’étape 2 et dans REV-03.
- Les exécutions déjà lancées doivent vérifier que leur version de critères est encore valable avant de produire ou transmettre un résultat personnalisé. Un résultat calculé avec une version devenue obsolète ne doit pas être présenté comme correspondant aux critères actuels.

#### 16.5.3 Suspension

- Une suspension explicite de la recherche ou de la veille arrête les nouveaux déclenchements personnalisés correspondants.
- Les tâches en cours sont annulées lorsque cela est techniquement possible ; sinon, elles sont empêchées de produire une livraison personnalisée après prise en compte de la suspension.
- Les opportunités déjà intégrées au catalogue communautaire ne sont pas supprimées du seul fait de la suspension d’une veille individuelle.
- La reprise réactive les traitements uniquement après réception d’un état actif et d’une version de critères valide depuis EventLink.

#### 16.5.4 Suppression, révocation et expiration

- La suppression d’une recherche ou la révocation de son autorisation entraîne l’arrêt des traitements personnalisés associés, sans attendre le prochain cycle planifié.
- L’agent cesse les nouvelles collectes et les calculs personnalisés liés à cet objet, invalide les tâches différées et empêche la transmission de résultats qui ne seraient plus autorisés.
- L’expiration produit le même effet opérationnel qu’une suspension terminale : aucune nouvelle exécution personnalisée ne doit être déclenchée après l’échéance connue.
- Les données personnelles ou dérivées devenues inutiles sont effacées ou rendues non identifiantes conformément à une politique de conservation explicite. Les durées, exceptions légales et mécanismes d’effacement relèvent de REV-06 et des choix de l’étape 2.
- La suppression d’une veille personnelle ne supprime pas automatiquement une opportunité du catalogue commun, ses preuves publiques ou les références nécessaires à l’intégrité du catalogue. La séparation entre données personnelles et données communautaires doit être maintenue.

#### 16.5.5 Désynchronisation et sécurité de fonctionnement

- Si l’agent détecte une incohérence de version, un événement manquant, une impossibilité de confirmer l’état actuel ou une indisponibilité prolongée d’EventLink, il ne suppose pas que l’autorisation précédente est toujours valable.
- Les traitements personnalisés concernés sont suspendus de manière prudente jusqu’à réception d’un état cohérent et suffisamment récent.
- Les tâches communautaires indépendantes peuvent continuer si elles ne dépendent pas des critères, autorisations ou données personnelles désynchronisés.
- Après rétablissement, l’agent se réaligne sur l’état de référence fourni par EventLink avant de reprendre les traitements personnalisés.
- Les mécanismes exacts de détection, de reprise, de synchronisation complète et de gestion des événements hors ordre seront définis avec le contrat d’intégration et REV-03.

#### 16.5.6 Frontière de responsabilité

EventLink demeure responsable de la création et de la gestion des préférences, de l’identité, du consentement et de l’état de référence des recherches/veilles. Opportunity Agent est responsable de l’application fidèle de la version reçue, de l’arrêt des traitements lorsqu’ils sont suspendus, révoqués ou expirés, et de la non-utilisation de critères dont la validité ne peut plus être confirmée.

La présente décision fixe le comportement fonctionnel. Les schémas de messages, stratégies de livraison, accusés de réception, verrous, délais, stockage et procédures de réconciliation restent des choix techniques ou des détails de workflow à traiter aux étapes 2 et 4.

### 16.6 REV-03 — Protocole de synchronisation des opportunités avec EventLink

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** La synchronisation est un processus contrôlé entre deux systèmes indépendants. Une réception technique ne constitue pas une confirmation que l’opportunité a été correctement intégrée au catalogue EventLink. Les états de livraison restent séparés du cycle de vie métier de l’opportunité.

#### 16.6.1 États de transmission

Le suivi de transmission côté Opportunity Agent distingue au minimum :

- `PENDING` : l’opportunité est prête à être transmise, ou une transmission doit être exécutée ;
- `DELIVERED` : EventLink a accusé réception du message au niveau du transport ou de l’API ; cela ne prouve pas encore l’intégration métier ;
- `CONFIRMED` : EventLink a confirmé que l’opportunité a été correctement créée ou mise à jour et associée à sa référence métier ;
- `FAILED` : la transmission n’a pas abouti après les tentatives autorisées et le traitement automatique normal est arrêté ou en attente d’une condition de reprise.

Un état complémentaire de quarantaine peut être utilisé pour les cas ambigus qui ne peuvent pas être réconciliés automatiquement. Il ne remplace ni le statut métier de l’opportunité ni le résultat de validation de ses informations.

#### 16.6.2 Identité, version et idempotence

- Chaque événement de synchronisation porte un identifiant d’événement stable et unique, l’identifiant canonique de l’opportunité, sa version, le type d’opération (création ou mise à jour) et la version du contrat de données.
- L’agent conserve la relation entre l’identifiant canonique local et l’identifiant métier retourné par EventLink.
- EventLink doit pouvoir reconnaître une répétition du même événement et éviter de créer une seconde opportunité ou d’appliquer deux fois la même modification.
- Une version ancienne ou déjà traitée ne doit pas écraser une version plus récente. Les conflits de versions sont signalés et réconciliés au lieu d’être appliqués aveuglément.
- Les mises à jour utilisent la même identité canonique et la même relation externe, sauf décision métier explicite contraire.

#### 16.6.3 Accusé de réception et confirmation métier

1. L’agent prépare un événement à partir d’une version validée et transmissible de l’opportunité.
2. L’agent envoie l’événement avec son identifiant idempotent.
3. EventLink renvoie un accusé technique indiquant que le message a été reçu ou accepté pour traitement, avec une référence de corrélation.
4. EventLink traite l’opération et vérifie ses contraintes métier.
5. EventLink renvoie une confirmation métier en cas de création ou mise à jour réussie, ou un rejet explicite avec un motif exploitable.
6. L’agent enregistre la référence EventLink, la version confirmée et le résultat de synchronisation.

Un accusé technique peut donc conduire à `DELIVERED`, mais seul le retour métier positif autorise `CONFIRMED`. Si EventLink traite l’opération de manière asynchrone, la confirmation métier peut arriver plus tard.

#### 16.6.4 Échecs, reprises et réponse perdue

- Les erreurs temporaires (indisponibilité, délai dépassé, limitation de débit) peuvent déclencher des reprises automatiques avec temporisation progressive, jitter et nombre maximal de tentatives.
- Les erreurs permanentes de contrat ou de validation métier ne doivent pas être répétées sans modification du message ou résolution de la cause.
- Si l’agent ne reçoit pas la réponse à une requête, il ne suppose ni succès ni échec définitif : il conserve l’événement et son identifiant, puis vérifie l’état auprès d’EventLink ou attend une confirmation corrélée.
- Avant de renvoyer un événement dont le résultat est inconnu, l’agent demande ou consulte l’état de l’opération à partir de son identifiant idempotent et de l’identifiant canonique.
- Si EventLink confirme que l’opération a déjà été appliquée, l’agent enregistre `CONFIRMED` sans créer de doublon.
- Si EventLink confirme que l’opération n’a pas été appliquée, l’agent peut reprendre l’envoi dans les limites prévues.
- Si l’état ne peut pas être établi après les tentatives de réconciliation autorisées, l’opération est placée en quarantaine et n’est pas déclarée confirmée.

#### 16.6.5 Rejet et quarantaine

- Un rejet métier explicite est enregistré avec le motif, la version concernée et les éventuelles actions correctives attendues.
- Une opportunité rejetée par EventLink n’est pas considérée comme synchronisée ; l’agent ne transforme pas silencieusement le rejet en succès.
- Les cas de divergence d’identifiants, de versions incompatibles, de réponse contradictoire ou de résultat impossible à vérifier sont isolés en quarantaine.
- La quarantaine déclenche une réconciliation automatique bornée lorsque de nouvelles informations ou une disponibilité retrouvée le permettent. Aucune intervention humaine obligatoire n’est introduite par cette décision.
- Une correction ultérieure produit une nouvelle opération/version traçable plutôt que de réécrire l’historique de la tentative rejetée.

#### 16.6.6 Séparation des états et intégrité métier

Le statut métier de l’opportunité (`CANDIDATE`, `PUBLISHABLE`, `ACTIVE`, etc.), son niveau de validation et son état de transmission sont trois dimensions indépendantes. Une opportunité ne devient pas `ACTIVE` dans le catalogue de l’agent simplement parce qu’un message a été envoyé ou reçu. La transition métier dépend des règles du cycle de vie et des retours métier attendus d’EventLink.

Les notifications destinées aux utilisateurs restent sous la responsabilité d’EventLink. La confirmation de synchronisation d’une opportunité ne signifie pas qu’une notification a été envoyée ou affichée. Une correction de fusion est transmise comme une opération métier corrective et versionnée, reliée aux identifiants affectés ; elle ne doit pas être traitée comme une simple création indépendante ni comme une suppression aveugle. EventLink confirme séparément la prise en compte des corrections et les références métier résultantes.

#### 16.6.7 Traçabilité et points techniques à préciser

Chaque opération conserve les identifiants d’événement et d’opportunité, la version, le type d’opération, les dates d’envoi et de réponse, les accusés techniques, la confirmation ou le rejet métier, le nombre de tentatives, les erreurs et le résultat des réconciliations. Les secrets et données personnelles non nécessaires ne sont pas copiés dans les journaux.

Les choix concrets de transport (webhook, polling ou combinaison), de schéma API, de stockage durable des événements, de mécanisme outbox/inbox, d'authentification, de délais, de nombre de tentatives, de jitter, de contrat d'état et de réconciliation seront arrêtés à l'étape 2 et détaillés dans les scénarios de l'étape 4.

### 16.7 REV-04 — Parcours complets de recherche et de recommandation

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** Les recherches et recommandations suivent des parcours explicites, y compris en cas de résultat partiel, d'absence de résultat, d'annulation, de limite de ressources ou d'indisponibilité. Le système doit exposer l'état réel et le niveau de complétude de chaque exécution : une recherche incomplète ne peut jamais être présentée comme exhaustive.

#### 16.7.1 Parcours nominal — recherche réussie

1. EventLink transmet une demande avec un identifiant de tâche, une référence pseudonyme si la recherche est personnalisée, les critères nécessaires et leur version.
2. L'Adapter vérifie l'authenticité, le contrat, l'idempotence et la validité de la demande, puis l'Orchestrator crée ou retrouve la tâche correspondante.
3. Le Search Planner structure l'intention, les contraintes et le budget ; le moteur consulte d'abord le catalogue interne.
4. Si les résultats internes sont insuffisants, le Planner sélectionne des sources externes autorisées et déclenche les connecteurs dans les limites prévues.
5. Les résultats passent par l'ingestion, l'analyse, la validation et la déduplication normales. Les résultats non validés ne sont pas présentés comme des opportunités confirmées.
6. Le moteur de recommandation applique les contraintes strictes, traite les critères inconnus explicitement et produit un classement explicable.
7. L'Adapter transmet les résultats, leurs raisons, leurs références, leur version et l'état de complétude à EventLink. La livraison suit le protocole REV-03.
8. EventLink présente les résultats et gère les notifications et interactions utilisateur. L'agent met à jour l'état de la tâche et conserve une trace minimale de l'exécution.

#### 16.7.2 Résultats partiels

- Si certaines sources répondent et que d'autres échouent, l'Orchestrator peut terminer une exécution partielle lorsque le budget est atteint ou que les sources restantes ne peuvent plus contribuer utilement.
- Seuls les résultats ayant franchi les contrôles requis sont transmis comme opportunités publiables ; les candidats non validés restent séparés et ne sont pas présentés comme confirmés.
- Chaque résultat indique son niveau de validation et ses éventuelles informations inconnues. La réponse de recherche indique également qu'elle est partielle, les sources ou catégories de sources non consultées lorsque cette information est utile, et les limites rencontrées.
- Une tâche partielle n'est pas convertie artificiellement en succès complet. Son statut et son indicateur de complétude restent distincts du fait qu'elle ait pu fournir des résultats utiles.
- Si une reprise ultérieure est autorisée et pertinente, elle crée une nouvelle tentative rattachée à la même tâche logique ou à une tâche de continuation explicitement liée, sans dupliquer les résultats déjà intégrés.

#### 16.7.3 Absence de résultat

- Si le catalogue et les sources externes autorisées ne produisent aucun résultat pertinent dans les limites de l'exécution, l'agent renvoie un résultat vide explicite.
- Il distingue « aucun résultat trouvé » de « recherche non exécutée », « recherche partielle » et « sources indisponibles ».
- Il ne fabrique pas d'opportunités, ne transforme pas un résultat incertain en résultat pertinent et ne prétend pas avoir exploré toutes les sources possibles.
- EventLink peut proposer à l'utilisateur d'élargir ses critères ou de relancer sa recherche, mais l'agent ne relâche pas silencieusement les contraintes strictes.

#### 16.7.4 Annulation

- Une demande d'annulation est identifiée par l'identifiant de tâche et vérifiée par rapport à son état courant.
- L'Orchestrator arrête le déclenchement de nouveaux travaux et demande l'annulation des tâches enfants et appels connecteurs encore annulables.
- Les opérations déjà terminées ou impossibles à interrompre sont laissées se terminer si nécessaire, mais leurs résultats ne sont pas livrés comme réponse finale à une demande annulée, sauf si un contrat explicite prévoit la restitution d'un état intermédiaire.
- Les effets déjà réalisés et non réversibles (par exemple une collecte déjà effectuée ou une opportunité déjà confirmée dans le catalogue commun) ne sont pas effacés uniquement parce que la recherche utilisateur est annulée.
- Les livraisons personnalisées en attente sont invalidées ou bloquées selon leur état, et les tâches tardives vérifient l'état d'annulation avant toute publication de résultat.
- L'annulation est idempotente : plusieurs demandes d'annulation ne doivent pas provoquer d'effets contradictoires.

#### 16.7.5 Dépassement de budget ou de quota

- Les budgets sont contrôlés par tâche et par source, selon les limites globales, les quotas des fournisseurs et les autorisations en vigueur.
- À l'approche d'une limite, l'Orchestrator peut arrêter les appels coûteux, terminer les traitements déjà engagés ou privilégier les résultats déjà obtenus.
- Lorsque la limite est atteinte, aucune nouvelle requête dépassant le budget ou quota n'est lancée. Le système ne contourne pas une limite en changeant artificiellement d'identité, de clé ou de méthode d'accès.
- Les résultats valides déjà obtenus sont conservés et peuvent être transmis avec un état partiel et une explication de la limite rencontrée.
- Le statut de l'exécution indique si l'arrêt est dû au budget interne, à une limitation de débit d'une source ou à un plafond fournisseur. Les détails sensibles de configuration ne sont pas exposés à l'utilisateur.

#### 16.7.6 Indisponibilité prolongée d'un service ou d'une source

- Une source défaillante est isolée selon les mécanismes de santé, temporisation et circuit breaker ; les autres sources indépendantes peuvent continuer si le budget et la pertinence le permettent.
- Si un service indispensable (par exemple EventLink, la base du catalogue ou le mécanisme de planification) est indisponible, les tâches qui en dépendent sont suspendues ou mises en attente de manière durable plutôt que déclarées réussies.
- Les événements et résultats en attente de livraison sont conservés de manière durable et protégés contre les doublons. À la reprise, le système vérifie leur état et leur version avant de continuer.
- Les reprises sont bornées et espacées ; une panne persistante ne provoque pas une boucle de tentatives agressive.
- L'utilisateur reçoit, via EventLink lorsque celui-ci est disponible, un état compréhensible indiquant que la recherche est retardée, partielle ou impossible à terminer. L'agent ne prétend pas que les sources indisponibles ont été consultées.

#### 16.7.7 Statuts, complétude et traçabilité des exécutions

Le statut de tâche (par exemple en attente, en cours, terminée, partielle, annulée, échouée ou suspendue) est distinct du niveau de complétude, du statut de validation des opportunités et de l'état de livraison. Une tâche peut ainsi être terminée avec un résultat partiel, ou être terminée sans résultat. Le vocabulaire exact et les transitions seront harmonisés dans les contrats de l'étape 2 et les diagrammes de l'étape 4.

Chaque exécution conserve au minimum l'identifiant de tâche et de tentative, la version des critères, les étapes franchies, les sources tentées et leur résultat, les limites rencontrées, les résultats produits, le niveau de complétude, les annulations, les erreurs et les événements de livraison. Les journaux appliquent la minimisation des données et les règles de conservation à définir sous REV-06.

Les détails de reprise, de concurrence, de délais, de budget chiffré, de persistance, de contrats de statut et d'interface utilisateur seront précisés aux étapes 2 et 4.

### 16.8 REV-05 — Gouvernance et cycle de vie des sources

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** Une source ne peut pas être exploitée au seul motif qu'elle est techniquement accessible. Son activation dépend d'un examen documenté des conditions d'utilisation, des autorisations et du périmètre exact de traitement. La disponibilité opérationnelle et l'autorisation d'exploitation sont deux dimensions indépendantes.

#### 16.8.1 Conditions préalables à l'activation

Avant d'activer une source ou une méthode d'accès, l'agent doit disposer d'une fiche de gouvernance qui identifie :

- l'éditeur ou l'exploitant, le domaine ou endpoint concerné et la famille de source ;
- la méthode prévue (API officielle, flux, page publique, fournisseur ou autre méthode explicitement permise) et les autorisations nécessaires ;
- les conditions applicables à l'automatisation, à la fréquence, aux quotas et aux types de contenus accessibles ;
- les usages autorisés pour la collecte, l'extraction, l'analyse, l'indexation, la conservation, la mise en cache et, le cas échéant, la redistribution ;
- les restrictions sur les textes, images, affiches, médias, données personnelles, attribution, zones géographiques, finalités et durées ;
- la référence et la date des conditions examinées, le périmètre approuvé, les limites connues et la prochaine réévaluation.

Une autorisation d'accès ne vaut pas automatiquement autorisation de copier, conserver, indexer ou redistribuer. L'approbation est attachée à une combinaison source, méthode, type de contenu et finalité. Toute extension du périmètre exige une nouvelle vérification.

#### 16.8.2 Séparation entre gouvernance et état opérationnel

Les états opérationnels décrits en section 5.8.7 (`ENABLED`, `DEGRADED`, `RATE_LIMITED`, `AUTH_REQUIRED`, `UNAVAILABLE`, `DISABLED`) décrivent la capacité technique à exécuter une opération. Ils ne prouvent pas que cette opération est autorisée.

Une dimension distincte de gouvernance est donc retenue :

- `APPROVED` : source et périmètre évalués et approuvés ;
- `REVIEW_REQUIRED` : autorisation ou conditions incertaines, incomplètes ou à réexaminer ;
- `SUSPENDED` : usage mis en pause, notamment par précaution ou après révocation temporaire ;
- `REJECTED` : source ou méthode jugée incompatible avec les règles applicables au projet.

Le routage et l'appel d'un connecteur exigent cumulativement un état de gouvernance `APPROVED`, une opération incluse dans le périmètre autorisé et un état opérationnel compatible. Si la vérification du statut de gouvernance échoue, le système n'initie pas la collecte concernée. Une source `ENABLED` mais non `APPROVED` reste inutilisable.

#### 16.8.3 Réévaluation et changement des conditions

Une réévaluation est déclenchée par toute modification connue des conditions d'utilisation, licences, documentations API, quotas, autorisations ou règles d'accès, par l'expiration ou la révocation d'une permission, par une demande d'un fournisseur ou ayant droit, ou par une évolution du périmètre d'exploitation. Le contrôle périodique et les moyens de détection seront choisis à l'étape 2 ; ils ne remplacent pas la prise en compte d'un changement connu.

Lorsque l'information nouvelle crée un doute raisonnable, l'agent passe la source ou la méthode à `REVIEW_REQUIRED` ou `SUSPENDED` et bloque les nouvelles collectes concernées. Si l'incompatibilité ou la révocation est confirmée, l'élément est retiré du routage ou marqué `REJECTED`. Une source peut rester autorisée pour certaines opérations tout en étant interdite pour d'autres : la suspension doit alors viser le périmètre concerné, pas nécessairement l'ensemble du domaine.

#### 16.8.4 Sources inaccessibles, authentification et retrait

Une indisponibilité technique, une page introuvable ou une erreur réseau est enregistrée comme un état opérationnel, et ne prouve pas à elle seule que les droits ont été révoqués. Elle ne justifie jamais de contourner une authentification, un CAPTCHA, un quota ou une restriction anti-automatisation. `AUTH_REQUIRED` ne permet pas d'utiliser les cookies ou identifiants personnels de l'utilisateur ; seules des autorisations de service expressément permises peuvent être configurées.

Quand une autorisation est révoquée, qu'un accès devient privé ou que la méthode n'est plus permise, les nouvelles collectes sont stoppées. La source ou la méthode est suspendue ou retirée du routage, et les tentatives ne reprennent qu'après une nouvelle approbation documentée.

#### 16.8.5 Traitement des contenus déjà collectés

Le changement des conditions d'une source déclenche un examen distinct des contenus déjà récupérés. Les usages ultérieurs — analyse, indexation, RAG, conservation, cache, réutilisation et redistribution — sont autorisés, restreints, suspendus ou supprimés selon les conditions et obligations applicables au contenu concerné. Une autorisation de collecte passée ne garantit pas que toute utilisation ultérieure reste permise.

La source retirée ne provoque pas la suppression automatique de toutes les opportunités canoniques : celles qui disposent d'autres preuves indépendantes peuvent rester pertinentes, sous réserve de retirer ou corriger les données dont l'usage n'est plus permis. Les médias sont traités séparément, avec référence à l'original par défaut. Les règles de durée, d'effacement, d'anonymisation, d'index dérivé et de preuve d'audit relèvent de REV-06.

#### 16.8.6 Responsabilité, automatisation et traçabilité

La vérification initiale et l'approbation d'une source relèvent de l'administration du projet par son propriétaire ; elles ne nécessitent ni recrutement ni équipe d'exploitation externe. Les contrôles connus, échéances, changements de statut et blocages sont suivis automatiquement autant que possible. Si l'agent ne peut pas établir qu'un usage est autorisé, il suspend cet usage au lieu de présumer une permission.

Chaque activation, réévaluation, changement de périmètre, suspension, rejet, retrait ou réactivation conserve une date, un motif, une référence de politique et l'identité du processus ou de l'administrateur à l'origine de la décision. Les traces sont minimisées et soumises à REV-06 ; elles ne recopient pas inutilement les contenus soumis à restriction.

Les fournisseurs prioritaires, modalités de vérification périodique, sources de référence des conditions, contrôles automatisés et détails de configuration seront définis à l'étape 2. Les effets précis sur les traitements, index, caches, médias et purges seront détaillés à l'étape 4 et coordonnés avec REV-06.

### 16.9 REV-06 — Conservation, effacement et minimisation des données

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** La politique de conservation est différenciée selon la catégorie de données, sa finalité, les autorisations applicables et le besoin réel. Aucune donnée personnelle n’est conservée uniquement parce qu’elle pourrait servir ultérieurement. Les durées chiffrées ne sont pas fixées arbitrairement dans la conception logique : elles devront être documentées avant la mise en production.

#### 16.9.1 Catégories de données et séparation des finalités

La politique distingue au minimum les catégories suivantes, qui ne doivent pas être regroupées sous une durée de conservation unique :

- **Données personnelles et critères transmis par EventLink :** référence pseudonymisée, critères de recherche, versions, préférences minimales reçues, état d’une veille et associations entre un utilisateur et ses résultats. EventLink reste la source de vérité des comptes, autorisations et préférences.
- **Données d’exécution personnalisées :** requêtes ponctuelles, tâches, résultats temporaires, recommandations individualisées et références nécessaires à leur livraison. Elles ne doivent pas devenir un historique personnel permanent par défaut.
- **Catalogue communautaire :** opportunités canoniques, publications sources associées, champs structurés, versions et états métier. Ces données partagées sont distinctes des critères et historiques individuels.
- **Contenus collectés :** pages, textes, extraits, documents, réponses brutes de connecteurs et métadonnées. Leur conservation dépend de leur nécessité, des droits et de la fiche de gouvernance de la source.
- **Médias :** images, affiches et autres fichiers, conservés séparément des informations textuelles et uniquement si la copie est nécessaire et autorisée.
- **Preuves et provenance :** références vers les sources, dates, valeurs étayées, éléments de preuve et historique des décisions de validation. Le contenu conservé doit être limité à ce qui est nécessaire et autorisé pour expliquer les décisions.
- **Données dérivées :** index de recherche, index vectoriels, embeddings, extraits mis en cache, résumés et autres représentations produites à partir de contenus sources. Elles héritent des restrictions et règles de conservation des données dont elles proviennent.
- **Données opérationnelles :** événements, journaux, traces, métriques, historique des tâches, messages d'intégration et éléments d'audit. Les journaux de diagnostic, métriques agrégées et traces d'audit peuvent avoir des finalités et durées distinctes.

#### 16.9.2 Registre de conservation par catégorie

Chaque catégorie doit être associée à une règle documentée indiquant au minimum :

- la finalité précise et la nécessité de la conservation ;
- le responsable fonctionnel et la source de vérité, notamment EventLink pour les données de compte et d'autorisation ;
- les champs réellement nécessaires et les éventuelles données personnelles ;
- les autorisations et restrictions issues de la gouvernance des sources ;
- l'événement déclencheur de la rétention (fin de tâche, expiration d'une veille, révocation, retrait d'une source, fin de validité d'une preuve ou ancienneté d'un journal) ;
- la durée ou le critère objectif de fin de conservation ;
- la méthode applicable : suppression, anonymisation, agrégation, archivage restreint ou conservation justifiée ;
- les éventuelles exceptions, leur justification, leur accès restreint et leur date de réexamen ;
- la méthode de purge, les dépendances techniques et la preuve minimale de son exécution.

Une catégorie ne peut être conservée sans finalité identifiée. La durée la plus longue ne doit pas être appliquée par commodité à toutes les données. Les données anonymisées ou agrégées ne sont conservées comme telles que si elles ne permettent plus raisonnablement de retrouver une personne et si leur usage reste autorisé.

#### 16.9.3 Suppression, révocation et expiration d'une donnée personnelle

Lorsqu'EventLink transmet une suppression, une révocation ou une expiration :

1. l'agent bloque immédiatement les nouveaux traitements personnalisés concernés ;
2. il annule les tâches et déclenchements encore annulables, invalide les travaux différés et empêche la livraison tardive de résultats personnalisés ;
3. il supprime ou anonymise les critères, références personnelles, historiques de recherche individuels, associations utilisateur-résultat et données dérivées qui ne sont plus nécessaires ;
4. il propage la suppression aux index, embeddings, caches, files et stockages secondaires concernés, sans laisser une copie exploitable continuer à alimenter une recherche ou une recommandation ;
5. il conserve uniquement les éléments minimaux dont la rétention reste justifiée et autorisée, avec accès restreint et échéance de réexamen lorsqu'une exception s'applique ;
6. il enregistre une trace minimale de l'opération sans recopier les données supprimées.

La remise en service d'une veille ou d'un profil exige un nouvel état valide transmis par EventLink. Une restauration technique ou une reprise de sauvegarde ne doit pas réintroduire silencieusement des données dont la suppression a été enregistrée ; les mécanismes de sauvegarde devront donc intégrer la propagation ou la réapplication des suppressions. Les délais de propagation et les modalités précises seront définis dans les workflows et les contrats techniques.

#### 16.9.4 Séparation entre données personnelles et catalogue communautaire

La suppression d'un compte ou d'une veille ne supprime pas automatiquement une opportunité canonique, ses preuves indépendantes ou l'historique communautaire qui restent nécessaires et dont la conservation est autorisée. Elle supprime en revanche les liens personnels, critères, historiques et recommandations individualisées qui ne doivent plus être conservés.

Si une donnée personnelle figure dans un contenu communautaire ou une preuve, elle doit être examinée séparément : minimisation, retrait du champ personnel, remplacement par une référence autorisée ou suppression du contenu concerné, sans effacer par effet de bord des informations indépendantes qui peuvent légitimement être conservées. La séparation ne permet jamais de conserver une donnée personnelle interdite ou devenue injustifiable.

#### 16.9.5 Contenus collectés, preuves et données dérivées

Les contenus bruts sont conservés uniquement lorsqu'ils sont nécessaires à l'analyse, à la validation ou à une finalité documentée, et dans les limites de la gouvernance de la source. Lorsque la conservation du contenu intégral n'est pas nécessaire ou n'est pas permise, l'agent privilégie les champs structurés, les références d'origine et les éléments de preuve minimaux autorisés.

Le retrait d'une autorisation ou une restriction nouvelle déclenche l'examen des contenus concernés, des preuves, des copies, des caches et des données dérivées. Les index documentaires, embeddings, résumés et extraits ne constituent pas une échappatoire à la règle : ils sont supprimés, reconstruits ou restreints lorsque la donnée source doit l'être. Une preuve ne doit pas être conservée uniquement pour préserver un audit si cette conservation n'est pas autorisée.

#### 16.9.6 Images et autres médias

La référence vers la publication ou le média original est privilégiée. Une copie locale n'est créée que si elle est utile, techniquement nécessaire et explicitement autorisée pour l'usage prévu. Les copies temporaires, miniatures, variantes et caches suivent la même règle de rétention que le média source et sont purgés lorsqu'ils ne sont plus nécessaires ou autorisés.

#### 16.9.7 Journaux, métriques et audit

Les journaux ne doivent contenir ni secrets, ni jetons d'accès, ni contenu intégral de requêtes personnelles, ni profils détaillés, ni données personnelles sans nécessité. Les identifiants de corrélation sont pseudonymisés lorsque cela suffit au diagnostic. Les métriques sont agrégées et débarrassées des identifiants individuels lorsque l'analyse opérationnelle n'exige pas ces derniers.

L'historique des tâches, les journaux de diagnostic et les traces d'audit sont soumis à des politiques distinctes. Une trace d'audit peut conserver le fait qu'une suppression ou une décision a eu lieu, son horodatage, sa catégorie et son résultat, mais elle ne doit pas réintroduire les données effacées. Les accès aux historiques détaillés sont restreints.

#### 16.9.8 Purge, contrôle et preuve d'exécution

Les purges sont automatisées autant que possible, idempotentes et traçables. Elles couvrent les stockages principaux et les copies secondaires identifiées : index, caches, médias, files, sorties différées et données dérivées. Les traitements de purge doivent être surveillés ; une erreur ou une dépendance inaccessible est signalée et reprise de manière contrôlée, sans prétendre que l'effacement est achevé tant que les contrôles nécessaires ne sont pas passés.

Des tests devront vérifier la suppression de bout en bout, l'absence de réapparition après reprise ou restauration, la séparation entre données individuelles et catalogue communautaire, ainsi que l'absence de données personnelles dans les journaux et résultats dérivés. La preuve de purge conserve uniquement les métadonnées nécessaires au contrôle.

#### 16.9.9 Durées chiffrées et décisions techniques restantes

Aucune durée universelle n'est adoptée à ce stade. Les délais chiffrés et règles de déclenchement seront définis avant la mise en production, catégorie par catégorie, à partir des obligations applicables, des conditions des sources, des besoins opérationnels réellement justifiés et des coûts de conservation. Les étapes 2 et 4 préciseront les solutions de stockage, les index et caches concernés, la rotation des sauvegardes, les mécanismes de purge, les délais de propagation, les exceptions et les tests. Tant qu'une durée ou une autorisation n'est pas établie, le système applique la minimisation et ne conserve pas la donnée par défaut.

### 16.10 REV-07 — Contrat des recommandations entre Opportunity Agent et EventLink

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** L'agent calcule les correspondances personnalisées et transmet des recommandations explicables à EventLink. EventLink demeure propriétaire des comptes, profils, préférences, autorisations, interfaces, interactions et notifications. Le contrat doit assurer l'identification correcte du destinataire, la compréhension de la portée, la traçabilité du calcul, la déduplication et l'arrêt des traitements après suspension ou révocation.

#### 16.10.1 Identification et versionnement

Chaque recommandation personnalisée comporte au minimum :

- une référence de profil opaque (`profile_ref`), fournie ou reconnue par EventLink, qui ne révèle pas directement l'identité de l'utilisateur ;
- la version des critères/profil utilisée (`profile_version`) ;
- un identifiant stable de recommandation (`recommendation_id`) ;
- l'identifiant canonique de l'opportunité et la version de cette opportunité ;
- un identifiant de contexte ou de demande (`context_ref`) lorsque la recommandation découle d'une recherche ponctuelle ou d'une veille ;
- la version des règles ou du calcul de recommandation (`ranking_version`) et l'horodatage du calcul.

Les identifiants d'événement et les clés d'idempotence du transport sont distincts de l'identifiant stable de recommandation. Une nouvelle tentative de livraison d'un même événement conserve son identifiant et sa clé d'idempotence. Une modification logique de la recommandation produit un nouvel événement versionné, sans créer artificiellement une nouvelle recommandation initiale.

L'agent ne reçoit et ne transmet que les références pseudonymisées et les critères minimaux nécessaires. Le contrat ne doit pas exposer de nom, adresse e-mail, coordonnées ou profil complet si ces éléments ne sont pas indispensables au calcul et à l'intégration.

#### 16.10.2 Portée et contexte de la recommandation

Chaque résultat indique explicitement sa portée, par exemple :

- recherche personnalisée ponctuelle ;
- veille personnalisée persistante ;
- autre contexte personnalisé identifié par EventLink et convenu dans le contrat.

Le contexte identifie la demande ou la veille à l'origine du calcul, sans recopier inutilement la requête ou le profil complet. La version des critères appliquée est toujours indiquée : un résultat calculé avec une ancienne version ne doit pas être présenté comme correspondant aux critères actuels.

La découverte ou la publication d'une opportunité dans le catalogue communautaire constitue un flux métier distinct. Une opportunité communautaire n'est pas, à elle seule, une recommandation personnalisée et ne doit pas être artificiellement rattachée à un profil. Le contrat distingue donc les messages de synchronisation du catalogue des messages de recommandation individualisée.

#### 16.10.3 Raisons et état des critères

Pour chaque recommandation, l'agent transmet des raisons structurées et compréhensibles : critères ou préférences pertinents, éléments correspondants, incompatibilités identifiées, avertissements, informations manquantes et références de preuves consultables. Les raisons doivent expliquer le classement sans exposer des données personnelles inutiles ni reproduire l'intégralité des critères reçus.

Les contraintes et critères évalués conservent les états `SATISFIED`, `NOT_SATISFIED` et `UNKNOWN`. `UNKNOWN` signifie que l'information manque ou n'est pas suffisamment vérifiée ; cet état ne peut jamais être converti implicitement en satisfaction. Une contrainte impérative inconnue est signalée explicitement et la recommandation est présentée comme incertaine ou placée dans une catégorie à vérifier selon les règles de classement, jamais comme pleinement conforme. Une contrainte impérative connue comme non satisfaite ne peut pas être compensée par un score élevé sur d'autres préférences.

Le score ou niveau de pertinence, s'il est transmis, reste explicable et ne constitue ni une probabilité de réussite, ni une garantie d'éligibilité, ni une preuve d'authenticité.

#### 16.10.4 Événements, idempotence et déduplication

Les messages de recommandation sont versionnés et identifiables. Ils distinguent au minimum :

- l'événement technique de livraison (`event_id`) ;
- l'identité stable de la recommandation (`recommendation_id`) ;
- la version du calcul ou de la recommandation ;
- la clé d'idempotence (`idempotency_key`) permettant à EventLink de reconnaître une répétition du même événement.

Une même opportunité ne doit pas créer plusieurs recommandations initiales identiques pour un même profil, une même version de critères et un même contexte. Une modification importante de l'opportunité, des critères ou du résultat de classement peut entraîner une mise à jour liée à la recommandation existante. La clé de déduplication tient compte du profil opaque, de sa version, du contexte, de l'opportunité canonique et de la révision logique de l'événement ; sa forme technique exacte sera définie dans le contrat d'API.

Les événements de recommandation suivent le protocole général de livraison défini sous REV-03 : accusé de réception technique et confirmation métier restent distincts, les reprises sont idempotentes et un événement non confirmé n'est pas présenté comme intégré.

#### 16.10.5 Suspension, révocation, expiration et résultats différés

Avant de transmettre un résultat personnalisé, l'agent vérifie que la référence de profil, la version des critères et l'état d'autorisation sont encore valides selon les informations les plus récentes disponibles. Si une mise à jour, suspension, expiration, suppression ou révocation est reçue, les tâches et livraisons différées qui dépendent de l'ancien état sont annulées lorsqu'elles peuvent l'être ; sinon, leur résultat est invalidé et ne doit pas être envoyé tardivement.

En cas de désynchronisation, d'impossibilité de confirmer la version ou d'indisponibilité prolongée d'EventLink empêchant de vérifier l'autorisation, l'agent suspend les opérations personnalisées concernées. Les traitements communautaires indépendants peuvent continuer. La reprise nécessite une confirmation cohérente de l'état et de la version depuis EventLink, conformément à REV-02.

Les recommandations déjà transmises ne donnent pas à l'agent le droit de continuer à utiliser un profil révoqué. EventLink reste responsable de leur présentation et de leur retrait de l'interface ; les obligations d'effacement ou d'anonymisation des données personnelles associées restent soumises à REV-06. L'agent transmet les événements d'état nécessaires sans conserver ni republier les données personnelles supprimées.

#### 16.10.6 Frontière de responsabilité et points techniques

Opportunity Agent est responsable du calcul, de la justification, du versionnement et de la transmission des recommandations. EventLink est responsable de l'association à son compte utilisateur, de l'affichage, des interactions, des préférences de notification et de l'envoi effectif des notifications. L'agent ne contacte pas directement l'utilisateur et ne décide pas des canaux ou horaires de notification.

Le schéma JSON final, les endpoints, les mécanismes d'authentification, le transport, les accusés de réception, les délais, les politiques de rétention des messages et les règles exactes de déduplication seront précisés aux étapes 2 et 4. Ils devront respecter les principes de cette section ainsi que REV-02, REV-03 et REV-06.

### 16.11 REV-08 — Correction des fusions erronées d'opportunités

**ÉTAT : VALIDÉ PAR L’UTILISATEUR.** Une fusion canonique reconnue comme erronée doit pouvoir être corrigée sans perdre les publications sources, les preuves, les versions, les identifiants historiques ni les références déjà échangées avec EventLink. La correction est une opération métier explicite, réversible ou compensable, versionnée et traçable. Elle ne consiste jamais à supprimer les données puis à recréer silencieusement deux fiches sans continuité historique.

#### 16.11.1 Détection et confirmation de l'erreur

La correction peut être déclenchée par une contradiction nouvelle, une preuve officielle, une mise à jour d'organisateur, une incompatibilité d'identifiants ou de dates, ou un contrôle de cohérence montrant que des Source Items associés décrivent en réalité des opportunités distinctes. La décision s'appuie sur les preuves et les groupes de publications, pas sur une seule différence de titre ou sur un score isolé.

Le traitement reste autonome : les règles déterministes et les vérifications complémentaires autorisées recherchent les éléments qui confirment ou infirment l'erreur. Si les preuves établissent suffisamment la distinction, la correction peut être engagée automatiquement. Si le doute persiste, l'agent ne force pas la séparation ni une nouvelle fusion ; il conserve les éléments concernés dans un état prudent, poursuit des vérifications bornées et empêche que l'incertitude soit présentée comme résolue. Aucun opérateur humain obligatoire n'est introduit.

#### 16.11.2 Mise en sécurité du dossier concerné

Dès qu'une erreur probable affecte l'identité canonique, l'agent marque la relation de fusion comme à corriger et empêche les opérations qui pourraient propager l'identité erronée : nouvelles consolidations automatiques, mises à jour ambiguës et nouvelles recommandations reposant sur la représentation contestée. Les tâches indépendantes et les opportunités non concernées continuent normalement. Si nécessaire, les versions affectées sont signalées comme en cours de correction afin qu'elles ne soient pas présentées comme pleinement fiables pendant la réconciliation.

#### 16.11.3 Reconstruction des groupes et conservation des identifiants

1. Reconstituer la liste complète des Source Items et des preuves rattachés à l'opportunité fusionnée, avec leur provenance et leur historique.
2. Répartir les Source Items en groupes cohérents correspondant aux opportunités réelles, en conservant les liens et les raisons de chaque affectation. Un Source Item ambigu n'est pas attribué arbitrairement : il reste en attente ou rattaché provisoirement selon une règle explicite.
3. Identifier les identifiants canoniques qui existaient avant la fusion. Lorsqu'un identifiant antérieur correspond sans ambiguïté à l'un des groupes, le rétablir pour ce groupe.
4. Si un groupe ne dispose d'aucun identifiant historique réutilisable en tant que continuité de cette même entité, lui attribuer un nouvel identifiant canonique stable.
5. Ne jamais réutiliser un identifiant pour une autre entité, supprimer l'ancien identifiant de l'historique ou effacer la relation de fusion corrigée.

L'historique conserve l'événement de fusion initiale, la décision de correction, les identifiants avant/après, les groupes de Source Items, les versions concernées, les preuves et les dates. Les références historiques peuvent pointer vers la correction ou l'identité désormais applicable, mais ne doivent pas faire croire que deux opportunités distinctes sont toujours la même entité.

#### 16.11.4 Correction du catalogue canonique

L'Opportunity Engine applique une opération de séparation/correction versionnée. Chaque opportunité résultante possède ses propres Source Items, preuves, champs consolidés, statut de validation, statut métier et historique. Les valeurs qui avaient été mélangées sont recalculées à partir des preuves appartenant à chaque groupe ; aucune valeur ne doit être recopiée vers les deux entités sans preuve. Les opportunités résultantes repassent les contrôles nécessaires avant d'être considérées comme publiables ou actives.

Les opérations sont idempotentes et compensables : rejouer le même événement de correction ne crée ni nouvel identifiant parasite ni seconde séparation. Une correction ultérieure documentée peut rectifier le résultat, mais ne réécrit pas l'événement précédent. Les Source Items originaux ne sont jamais détruits par la séparation.

#### 16.11.5 Synchronisation corrective avec EventLink

La correction produit un ou plusieurs événements métier dédiés et corrélés, portant au minimum : l'identifiant d'événement stable, l'identifiant canonique affecté, les identifiants canoniques résultants, les versions concernées, l'opération corrective, la correspondance des Source Items ou références métier lorsque nécessaire, la date, le motif synthétique et la clé d'idempotence. Le vocabulaire exact et le schéma seront définis avec les contrats d'intégration.

L'agent ne suppose pas qu'EventLink a appliqué la correction après un simple accusé technique. Il attend la confirmation métier prévue par REV-03. Les réponses perdues, doublons, rejets ou divergences d'identifiants suivent le mécanisme de réconciliation et de quarantaine déjà validé. La correction n'est considérée comme synchronisée qu'après confirmation des changements attendus et enregistrement des références métier résultantes. Une suppression ou désactivation côté EventLink ne doit jamais être supposée si le contrat n'en confirme pas l'effet.

#### 16.11.6 Correction des recommandations et résultats déjà transmis

L'agent identifie les recommandations, recherches et événements qui référencent l'identité canonique corrigée. Il invalide les calculs devenus obsolètes, recalcule les correspondances à partir des opportunités séparées et des critères/version de profil encore valides, puis transmet à EventLink les corrections ou remplacements nécessaires en conservant les identifiants et versions de recommandation selon le contrat REV-07.

EventLink reste responsable de l'affichage, du retrait ou du remplacement des recommandations visibles, de la gestion des interactions et de toute notification corrective. L'agent ne suppose pas qu'une recommandation erronée déjà affichée ou notifiée a été automatiquement corrigée : il suit l'accusé et la confirmation métier des événements correctifs, sans déclencher lui-même de notification utilisateur. Les traitements sont arrêtés si la référence du profil ou l'autorisation a été suspendue ou révoquée, conformément à REV-02, REV-06 et REV-07.

#### 16.11.7 Prévention d'une nouvelle fusion erronée

Le système conserve une contrainte négative de rapprochement (par exemple une relation `CANNOT_LINK`) entre les entités ou groupes dont la distinction a été démontrée. Cette règle est motivée, versionnée et limitée au périmètre précis concerné ; elle n'interdit pas globalement de rapprocher toutes les opportunités ayant un titre, un organisateur ou un thème similaires. Les prochaines comparaisons tiennent compte de cette preuve négative avant tout rattachement automatique.

Une contrainte de séparation ne peut être levée ou modifiée qu'après l'apparition de preuves nouvelles et une réévaluation explicite, elle-même bornée et traçable. En cas d'incertitude, les opportunités restent distinctes plutôt que d'être fusionnées par défaut.

#### 16.11.8 Traçabilité, tests et détails à préciser

La correction conserve la chaîne de filiation : identifiants d'origine et résultants, événement de fusion, événement correctif, Source Items affectés, preuves, versions du catalogue, décisions automatiques, événements envoyés à EventLink, accusés, confirmations, rejets et recommandations recalculées. Les traces respectent la minimisation et la politique REV-06.

Les scénarios de test devront couvrir notamment une fusion erronée avant synchronisation, après confirmation EventLink, après plusieurs recommandations, avec des Source Items ambigus, une réponse de correction perdue, un événement correctif rejoué et une nouvelle tentative de fusion. Les tests vérifieront l'absence de perte de provenance, de duplication d'identifiants, de publication simultanée d'informations contradictoires et de recommandations persistantes fondées sur l'identité erronée.

Les schémas des événements correctifs, les mécanismes transactionnels, les règles de résolution des identifiants externes, les modalités précises de retrait/remplacement côté EventLink et les seuils de confiance seront définis aux étapes 2 et 4. Les principes de correction et de conservation de l'identité sont toutefois validés dès maintenant.

### 16.12 Synthèse finale proposée de la revue de cohérence

**Résultat général.** La conception logique d'Opportunity Agent est cohérente au niveau attendu pour l'étape 1. Les dix composants principaux, les deux services transversaux, leurs responsabilités et leurs frontières sont définis. Les huit constats REV-01 à REV-08 ont reçu une décision fonctionnelle validée. L'utilisateur a validé explicitement cette synthèse le 2026-12-12 : l'étape 1 et sa revue globale de cohérence sont terminées.

**Architecture et responsabilités.** Opportunity Agent est un dépôt et un système indépendants d'EventLink. Il détient les connecteurs, la collecte, l'ingestion, l'analyse, la validation, la déduplication, le catalogue canonique et le calcul des recommandations. EventLink reste propriétaire des comptes, identités, profils, préférences, autorisations, interfaces, interactions et notifications. Les deux systèmes communiquent par une API sécurisée versionnée via l'EventLink Adapter ; ils ne partagent pas directement leurs bases de données. Le Scheduler déclenche les travaux planifiés et l'Orchestrator coordonne les tâches. L'architecture reste modulaire sans imposer prématurément des microservices.

**Recherche et traitement des opportunités.** Le moteur multi-sources est spécialisé dans la découverte d'opportunités et ne vise pas à indexer tout le Web. Les quatre modes validés (découverte communautaire, recherche ponctuelle personnalisée, veille persistante et actualisation du catalogue) réutilisent le pipeline commun. Une recherche personnalisée consulte d'abord le catalogue ; une recherche externe complémentaire n'est lancée que si nécessaire. Les publications sources (`Source Items`) restent distinctes des opportunités canoniques. Les résultats traversent l'ingestion, l'analyse, la validation et la déduplication avant d'être présentés comme confirmés. Les résultats partiels, absences de résultats, annulations, limites de budget et indisponibilités sont explicitement signalés. Une exécution incomplète n'est jamais présentée comme exhaustive.

**Qualité, cycle de vie et autonomie.** Les faits extraits, inférences, inconnues et contradictions restent distincts et liés à leurs preuves. Les états métier des opportunités, niveaux de validation, états des tâches et états de synchronisation ne sont pas confondus. Les opportunités ambiguës font l'objet de vérifications complémentaires automatiques, bornées et traçables ; aucune équipe ni intervention humaine obligatoire n'est nécessaire. Une contradiction critique non résolue bloque la publication. Une fusion erronée peut être corrigée par séparation versionnée et réversible, en préservant les Source Items, la provenance, les identifiants et leur filiation, puis en synchronisant la correction et les recommandations affectées.

**Sources, sécurité et données.** Une source n'est exploitable que si la méthode et la finalité sont autorisées ; l'accessibilité technique ne constitue pas une permission. Les sources et leurs contenus font l'objet d'un contrôle de gouvernance, de limites d'accès et de réévaluations. Les contenus externes sont traités comme non fiables ; les protections couvrent notamment les secrets, les données personnelles, les instructions injectées et les accès réseau dangereux. La conservation est différenciée par catégorie et finalité ; les données personnelles et dérivées sont effacées ou anonymisées lorsqu'elles ne sont plus nécessaires ou autorisées. Le catalogue communautaire reste distinct des historiques individuels. Les médias sont référencés par défaut et copiés seulement si cela est nécessaire et autorisé.

**Échanges et recommandations.** La livraison technique (`DELIVERED`) est séparée de la confirmation métier (`CONFIRMED`). Les événements sont versionnés et idempotents, les reprises sont bornées et les cas ambigus peuvent être mis en quarantaine puis réconciliés. Les recommandations personnalisées utilisent des références opaques et versionnées, indiquent leur portée et leur contexte, expliquent les raisons et signalent explicitement les critères `UNKNOWN`. Elles sont distinctes des publications communautaires. Une suspension ou révocation bloque les traitements et livraisons personnalisés différés. EventLink conserve la présentation et les notifications.

**Décisions restant volontairement ouvertes.** La revue de cohérence ne fige pas les choix qui appartiennent aux étapes suivantes :

- **Étape 2 — technologies :** fournisseurs de recherche et connecteurs prioritaires, bibliothèques, modèles IA, stockage du catalogue et des contenus, index lexical/vectoriel, planification et exécution asynchrones, files/outbox, transport et authentification API, observabilité, coûts et limites fournisseurs.
- **Étape 3 — arborescence :** organisation exacte des dossiers, modules, interfaces, configurations, tests et responsabilités des fichiers du dépôt.
- **Étape 4 — workflows et contrats :** diagrammes de séquence, schémas de messages et DTO, endpoints, états et transitions détaillés, annulation/reprise, synchronisation corrective, gestion des erreurs, tests d'acceptation et de résilience.
- **Paramètres chiffrés avant mise en production :** durées de conservation, quotas et budgets, fréquence des cycles (l'hypothèse de six heures n'est pas validée), seuils de rapprochement et de classement, limites de concurrence, délais de reprise et objectifs de service. Ces valeurs devront être justifiées, testées et compatibles avec les autorisations des sources.

**Règle de passage.** Aucune implémentation applicative ne commence avant que les étapes 1 à 4 soient suffisamment définies et validées. La validation de cette synthèse clôture la revue de cohérence de l'étape 1 ; elle ne clôture pas à elle seule les étapes 2, 3 ou 4 et n'autorise pas encore le codage.

### 16.13 Conclusion — étape 1 clôturée

**ÉTAT : TERMINÉE ET VALIDÉE PAR L'UTILISATEUR LE 2026-12-12.** La synthèse finale de la revue globale a été acceptée. Les huit constats REV-01 à REV-08 sont validés et aucun point de cohérence de cette revue ne reste ouvert. Le projet peut passer à l'étape 2 — choix des technologies. Les étapes 2, 3 et 4 restent obligatoires et doivent être suffisamment définies et validées avant toute implémentation applicative ; la validation de l'étape 1 n'autorise donc pas à commencer le codage.

---

## 17. Étape 2 — Évaluation et décisions technologiques

**ÉTAT : TERMINÉE ET VALIDÉE PAR L'UTILISATEUR LE 2026-12-14 — 84 DÉCISIONS TECHNOLOGIQUES, NUMÉROTÉES DE 17.2 À 17.85.** Les choix structurants du socle initial sont arrêtés pour le runtime et l'API, les données et la recherche, les traitements asynchrones et la planification, les modèles et l'extraction IA/documentaire, les connecteurs et protocoles de collecte, la sécurité, l'observabilité, le déploiement, les tests et l'exploitation. Le registre technologique ne contient plus de décision de technologie en attente pour le périmètre initial.

La clôture de l'étape 2 signifie que les choix technologiques sont arrêtés, pas que leur compatibilité et leurs performances ont été éprouvées. L'étape 3 a depuis défini l'arborescence, les responsabilités, l'organisation de la configuration et les contrôles attendus. L'étape 4 précisera les contrats et scénarios métier. L'étape 5 créera l'environnement reproductible, verrouillera les versions réelles dans uv.lock, vérifiera la compatibilité Python 3.14.11 et exécutera les tests de sécurité, de qualité et de performance. Les benchmarks Brave Search, quotas et conditions fournisseurs, permissions des sources et tests de qualité restent obligatoires avant production. Aucun composant applicatif n'est implémenté avant validation des étapes 1 à 4.

### 17.1 Critères de comparaison

Chaque technologie candidate est évaluée selon :

- adéquation aux fonctions et contraintes d'Opportunity Agent ;
- maturité, stabilité, qualité de la documentation et activité de maintenance ;
- compatibilité avec Python et avec les autres composants envisagés ;
- facilité de développement, d'exploitation et de maintenance par un développeur seul ;
- performances, concurrence, exécution asynchrone et capacité à évoluer ;
- sécurité, contrôle des accès, confidentialité et gestion des secrets ;
- simplicité de déploiement, portabilité et capacité à fonctionner dans un environnement de ressources limitées ;
- coût total : hébergement, stockage, appels API, licences, quotas et maintenance ;
- possibilité de remplacer le fournisseur ou la technologie sans réécrire le cœur métier.

Les comparaisons doivent s'appuyer autant que possible sur les documentations officielles, les versions effectivement maintenues, les limites des offres et des essais ciblés lorsque la performance ou la compatibilité ne peut pas être déduite de la documentation. Les choix retenus doivent rester proportionnés au projet : ne pas introduire de microservices, de framework agentique ou d'infrastructure distribuée sans besoin démontré.

### 17.2 Langage principal — Python

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-12.** Python est retenu comme langage principal d'Opportunity Agent. Le choix couvre les composants applicatifs nécessaires : API, adaptateur EventLink, connecteurs, ingestion et normalisation, analyse, recherche, intégration des modèles IA, orchestration, planification et traitements de données.

Cette décision vise à garder un écosystème cohérent et à éviter de devoir maintenir un backend dans un langage et un second service Python distinct uniquement pour les traitements IA. Elle n'interdit pas l'emploi futur d'un outil externe ou d'un service spécialisé lorsqu'un besoin objectif le justifiera ; elle fixe Python comme choix par défaut pour le cœur applicatif.

La ligne Python 3.14 est retenue comme version minimale et cible de runtime initiale, avec Python 3.14.11 comme version corrective de référence (publiée le 8 décembre 2026). La contrainte du projet sera Python >=3.14,<3.15 ; l'environnement reproductible sera épinglé sur 3.14.11 jusqu'à adoption contrôlée d'une version corrective ultérieure de la même ligne. La compatibilité de l'ensemble des dépendances, extras, roues binaires et composants natifs sera vérifiée dans la matrice de l'étape 5 avant le gel de l'environnement. Python 3.15 est stable, mais n'est pas retenu comme runtime initial tant que cette matrice n'a pas démontré la compatibilité du socle complet.

Le framework HTTP/API, la base de données, les files de tâches, le scheduler, les bibliothèques d'extraction, le moteur de recherche, les modèles IA, les embeddings et les outils d'observabilité restent des décisions séparées à examiner dans la suite de l'étape 2.

### 17.3 Framework HTTP/API principal — FastAPI

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-12.** FastAPI est retenu comme framework HTTP/API principal du service Opportunity Agent. Il expose les endpoints de l'EventLink Adapter, reçoit les commandes et critères transmis par EventLink, valide les données entrantes et sortantes à partir de modèles typés, fournit un schéma OpenAPI exploitable et permet les opérations réseau asynchrones lorsque les bibliothèques utilisées le prennent en charge.

FastAPI reste une frontière HTTP et un adaptateur d'entrée/sortie ; il ne remplace pas l'Agent Orchestrator, le Scheduler, les composants métier ni le catalogue. Les endpoints doivent rester minces : authentifier et autoriser la demande, valider le contrat, appliquer l'idempotence à l'entrée, créer ou retrouver la tâche correspondante, puis retourner une réponse adaptée (notamment un identifiant de tâche et un état pour les traitements asynchrones).

Les recherches externes, ingestions, analyses IA, recalculs, synchronisations et autres traitements susceptibles de dépasser la durée d'une requête HTTP ne doivent pas dépendre de l'exécution en mémoire du serveur web ni de la disponibilité du processus HTTP. FastAPI ne doit pas servir de moteur de tâches longues. Il transmet les commandes à l'Orchestrator ; la file durable, le modèle de workers, les reprises, les annulations et les garanties de livraison seront choisis dans les décisions distinctes de l'étape 2 et formalisés à l'étape 4.

L'asynchronisme HTTP ne signifie pas que toute fonction doit être déclarée `async` : les appels bloquants et bibliothèques synchrones devront être isolés ou exécutés dans un mécanisme adapté afin de ne pas bloquer la boucle d'événements. Le choix des serveurs ASGI, du nombre de workers, de la configuration de déploiement, de l'authentification, des signatures, des quotas, des timeouts et des tests de contrat reste à préciser.

La version de FastAPI et les versions compatibles de Starlette, Pydantic et Python seront verrouillées après vérification de compatibilité et d'essais ciblés. La présente décision valide le framework, pas encore l'ensemble de sa configuration de production.

### 17.4 Base de données principale — PostgreSQL

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-12.** PostgreSQL est retenu comme base de données principale et indépendante d'Opportunity Agent. Il constitue la source de vérité persistante du catalogue et des données opérationnelles qui doivent être cohérentes entre plusieurs composants. La base de l'agent reste séparée de celle d'EventLink : aucun partage de base ni accès direct entre les deux applications n'est introduit par cette décision. Les échanges restent effectués au moyen des contrats de l'API.

Le modèle sera principalement relationnel pour représenter les entités canoniques, les Source Items, les sources, les preuves et leurs liens, les versions, les historiques de fusion/séparation, les états de validation, les tâches et les synchronisations. Les clés primaires, contraintes d'unicité, clés étrangères et contraintes de vérification devront faire respecter au niveau du stockage les invariants métier qui peuvent l'être. Les transactions serviront à préserver la cohérence lors des mises à jour multi-entités.

`JSONB` pourra accueillir des attributs complémentaires ou variables propres aux différentes catégories d'opportunités, sans transformer l'ensemble du modèle en documents opaques. Les champs structurants, filtrés, reliés ou soumis à des règles métier resteront modélisés explicitement. Des index adaptés seront définis à partir des requêtes réelles et des mesures, plutôt que créés de manière préventive sans justification.

La recherche plein texte native de PostgreSQL et ses index pourront répondre aux premiers besoins de recherche textuelle dans le catalogue. Cela ne signifie pas que PostgreSQL est déjà retenu comme moteur complet de recherche multi-sources : le routage des connecteurs, l'agrégation externe, le classement spécialisé et les besoins éventuels de recherche vectorielle feront l'objet de décisions distinctes. Aucun choix d'extension vectorielle, de base vectorielle ou de moteur de recherche dédié n'est arrêté par la présente validation.

Les détails de déploiement restent à spécifier : version majeure, hébergement, sauvegardes et tests de restauration, migrations de schéma, gestion des rôles et secrets, chiffrement, politique de rétention, connexions concurrentes, supervision et stratégie de montée en charge. Le choix de PostgreSQL ne vaut donc pas validation de ces paramètres d'exploitation.


### 17.5 Exécution des tâches asynchrones — Dramatiq

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** Dramatiq est retenu comme bibliothèque d'exécution des tâches asynchrones d'Opportunity Agent. Les tâches sont exécutées par des workers séparés du processus HTTP FastAPI. Cette séparation permet au serveur API de rester disponible pour recevoir et valider les demandes, tandis que les collectes externes, ingestions, analyses IA, déduplications, recalculs et synchronisations sont traités hors du cycle de vie des requêtes HTTP.

Le choix est cohérent avec l'architecture déjà validée : l'Agent Orchestrator reste responsable de la logique métier des workflows, de leur décomposition, de leurs dépendances, priorités, budgets, annulations et états. Dramatiq fournit le mécanisme d'exécution des unités de travail ; il ne devient pas un second orchestrateur métier et ne remplace ni le Scheduler ni l'historique des tâches.

Les tâches doivent être conçues pour être idempotentes, car une reprise ou une livraison répétée peut conduire à plusieurs tentatives d'exécution. Les opérations métier doivent vérifier leur clé d'idempotence et leurs préconditions avant d'appliquer un effet. Les reprises automatiques seront bornées et configurées selon la nature de l'erreur ; les erreurs permanentes ne doivent pas être relancées indéfiniment. Les tâches abandonnées, épuisées ou arrivées à expiration devront rester observables et réconciliables.

PostgreSQL demeure la source de vérité pour l'état métier, les transitions, les identifiants, les résultats utiles et l'historique des tâches. Le broker transporte les messages nécessaires à l'exécution ; il ne constitue pas à lui seul le registre métier. La cohérence entre l'enregistrement d'une tâche et sa mise en file, notamment en cas de panne entre ces deux opérations, devra être traitée par un mécanisme durable adapté (outbox/inbox ou solution équivalente), défini dans les décisions et contrats ultérieurs.

Le broker retenu est RabbitMQ ; le choix et les exigences de configuration sont détaillés à la section 17.6. Les paramètres d'exploitation de Dramatiq (versions, nombre et concurrence des workers, files logiques, priorités, délais, politiques de reprise, timeouts et supervision) restent à préciser et à tester. Le mécanisme technique de planification du Scheduler est traité séparément à la section 17.7.


### 17.6 Broker de messagerie — RabbitMQ

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** RabbitMQ est retenu comme broker de Dramatiq. Il reçoit les messages produits pour les tâches asynchrones, les conserve dans des files et les distribue aux workers disponibles. Il assure le transport des tâches ; il n'exécute pas les recherches, les analyses ou les traitements métier lui-même.

Le flux technique de référence devient : **FastAPI → Agent Orchestrator → Dramatiq → RabbitMQ → Workers**. PostgreSQL reste la source de vérité de l'état métier et de l'historique. L'Orchestrator reste responsable de la coordination des workflows ; Dramatiq fournit l'exécution distribuée des unités de travail ; RabbitMQ assure le transport et la mise en attente des messages.

La fiabilité dépendra de la configuration effective : files durables, messages persistants, confirmations de publication et acquittements des consommateurs devront être mis en place et testés. Une confirmation de publication et un acquittement de consommation répondent à des étapes différentes du parcours d'un message. Les tâches resteront idempotentes, car une redélivrance ou une nouvelle tentative peut provoquer plusieurs exécutions. Le mécanisme outbox/inbox ou son équivalent devra couvrir la cohérence entre l'enregistrement en base et la publication du message.

Redis n'est pas retenu comme broker dans cette architecture à ce stade. La présente validation porte sur le choix de RabbitMQ, et non sur tous ses paramètres d'exploitation : topologie, files et routage, type de files et haute disponibilité, redélivrance, files d'échec, supervision, sécurité, sauvegardes, versions et déploiement restent à spécifier et à tester.


### 17.7 Mécanisme de planification — APScheduler

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** APScheduler est retenu comme mécanisme technique de déclenchement des échéances du Scheduler d'Opportunity Agent. Il fournit le moteur de planification (dates, intervalles et calendriers) ; il ne porte pas à lui seul les règles métier du Scheduler et ne remplace pas l'Agent Orchestrator.

La séparation des responsabilités est la suivante : APScheduler détecte qu'une échéance technique est arrivée ; le Scheduler applicatif applique les règles métier (type de cycle, fréquence autorisée par source, report, chevauchement, rattrapage, quotas et priorité), crée ou retrouve l'occurrence métier dans PostgreSQL, puis transmet un déclenchement idempotent à l'Agent Orchestrator. Celui-ci décide de l'acceptation et de la mise en file du travail via Dramatiq et RabbitMQ. Une échéance planifiée ne signifie donc pas que le travail doit être exécuté immédiatement.

PostgreSQL reste la référence durable pour les planifications et occurrences métier, leur statut, leurs identifiants et leur historique. Le stockage interne des jobs APScheduler (job store), notamment son éventuelle utilisation de PostgreSQL, reste à configurer séparément ; il ne doit pas être confondu avec le registre métier des occurrences. Les clés d'idempotence et contraintes d'unicité doivent empêcher la création ou la remise répétée d'une même occurrence après redémarrage ou redélivrance.

Le déploiement initial utilisera un seul processus APScheduler actif. Cette précaution évite de faire fonctionner plusieurs planificateurs concurrents sans mécanisme de coordination adapté. Toute évolution vers plusieurs instances devra reposer sur un verrou ou une élection de leader explicitement conçus et testés ; le partage d'un job store ne doit pas être supposé suffisant pour garantir l'exclusion mutuelle. Le réveil du Scheduler, les interruptions longues et les stratégies de rattrapage doivent rester contrôlés afin d'éviter une rafale de tâches au redémarrage.

La présente validation porte sur APScheduler comme choix technologique, pas sur un numéro de version ou tous les paramètres d'exploitation. La version stable exacte, sa compatibilité avec la version de Python retenue, le job store, la précision temporelle, les fuseaux horaires, les politiques de coalescence/misfire, la supervision et les procédures de reprise seront vérifiés et fixés lors des essais ciblés. La fréquence de six heures reste une hypothèse non validée et n'est pas introduite par ce choix.


### 17.8 Accès aux données et migrations — SQLAlchemy et Alembic

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** SQLAlchemy est retenu comme ORM et couche principale d'accès aux données PostgreSQL depuis Python. Alembic est retenu comme outil de gestion des migrations du schéma. Les deux outils sont complémentaires : SQLAlchemy définit le mapping entre les objets Python et les tables relationnelles ; Alembic versionne les transformations successives de la structure de la base.

SQLAlchemy sera utilisé pour les entités relationnelles, les relations, les contraintes, les requêtes et la gestion transactionnelle. Les modèles de persistance ne seront pas confondus avec les schémas Pydantic exposés par FastAPI : les DTO/contrats API et les modèles ORM auront des responsabilités distinctes, reliées par des conversions explicites. Cette séparation évite de coupler le stockage interne au contrat public de l'Adapter.

Les transactions et unités de travail devront être explicites. Les sessions SQLAlchemy auront une durée de vie maîtrisée et ne seront pas partagées entre requêtes ou tâches concurrentes. Les tâches Dramatiq ouvriront leurs propres sessions adaptées à leur contexte d'exécution ; aucune session ou connexion vivante ne sera transmise comme argument de message. Les appels SQL bloquants ne devront pas bloquer la boucle d'événements FastAPI : le choix entre accès synchrone et asynchrone sera fixé selon les pilotes et les tests de charge, sans imposer artificiellement l'asynchronisme à toutes les opérations.

Alembic conservera un historique versionné des changements de schéma. Les migrations générées automatiquement seront considérées comme des propositions à relire : les opérations de renommage, suppression, transformation de données, contraintes, index et changements sensibles devront être vérifiés et complétés manuellement. Les migrations devront être testées sur une base représentative, avec une stratégie explicite de sauvegarde et de retour arrière ou de correction en avant lorsque le rollback n'est pas sûr. Les migrations de production seront exécutées selon une procédure contrôlée, et non automatiquement au démarrage de chaque worker.

Les versions exactes de SQLAlchemy, Alembic, Psycopg 3 et Python ne sont pas figées par ces validations. Leur compatibilité sera vérifiée ensemble avant de créer l'environnement reproductible. Le style de mapping (déclaratif typé), les conventions de nommage des contraintes/index, l'organisation des métadonnées, la stratégie de sessions synchrone/asynchrone et de pools de connexions, le branchement des migrations et les procédures de migration/rollback seront définis et testés lors des étapes de conception technique détaillée. Le choix du pilote PostgreSQL est précisé à la section 17.9.

### 17.9 Pilote PostgreSQL — Psycopg 3

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** Psycopg 3 est retenu comme pilote Python de communication avec PostgreSQL et comme implémentation DB-API utilisée par SQLAlchemy. Il remplace le besoin de choisir séparément un pilote synchrone et un pilote asynchrone : Psycopg 3 prend en charge les deux modes.

Ce choix laisse la stratégie d'exécution ouverte selon le contexte. Les opérations de persistance des workers Dramatiq pourront utiliser des connexions synchrones si cela simplifie leur cycle de vie ; les composants FastAPI pourront employer le mode asynchrone lorsque les bénéfices sont démontrés et que les appels ne bloquent pas la boucle d'événements. Le projet ne rendra pas toutes les opérations asynchrones par principe.

Chaque processus applicatif (serveur API, workers, Scheduler si celui-ci accède à la base) possédera son propre moteur SQLAlchemy et son propre pool de connexions, initialisés et fermés selon son cycle de vie. Les connexions, sessions et objets de pool ne seront jamais transmis entre processus ni partagés entre tâches concurrentes. Les limites de pools devront être additionnées et dimensionnées par rapport à la capacité PostgreSQL ; le nombre maximal de connexions sera contrôlé à l'échelle du déploiement.

La version exacte de Psycopg 3, la variante d'installation (`psycopg`, `psycopg[binary]` ou dépendance système `libpq`), les versions de SQLAlchemy compatibles et le choix effectif entre moteurs/sessions synchrones et asynchrones restent à fixer. Ils seront validés dans l'environnement reproductible par des tests de connexion, transactions, concurrence, annulation, JSONB, recherche plein texte, gestion des erreurs et charge représentative.


### 17.10 Recherche textuelle du catalogue — PostgreSQL Full Text Search

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** La recherche initiale dans le catalogue d'opportunités reposera sur les capacités natives de PostgreSQL, sans ajouter de moteur de recherche externe dans l'architecture de départ. PostgreSQL reste à la fois la source de vérité et le moteur de recherche textuelle du catalogue.

La solution combinera les capacités suivantes :

- **Full Text Search (FTS)** pour analyser et rechercher dans les titres, descriptions, organismes et mots-clés normalisés des opportunités, calculer une pertinence textuelle et exploiter des index GIN ;
- **`pg_trgm`** pour la similarité approximative et la tolérance à certaines fautes de saisie, en particulier sur les noms et expressions courtes ;
- **`unaccent`** pour neutraliser les différences d'accents lorsque cela améliore la recherche ;
- **SQL relationnel** pour appliquer les filtres structurés : pays, type d'opportunité, niveau d'études, domaine, dates, statut et critères d'éligibilité connus.

La recherche textuelle ne remplace pas le filtrage déterministe des contraintes métier. La pertinence lexicale répond à la question « le contenu correspond-il à la requête ? » ; la pertinence d'une recommandation répond à la question « cette opportunité convient-elle au contexte et aux critères de l'utilisateur ? ». Le classement de recherche ne sera donc pas confondu avec le classement personnalisé du Recommendation Engine. Les critères inconnus conserveront leur traitement explicite défini dans la conception fonctionnelle et ne seront pas considérés comme satisfaits.

Le périmètre de ce choix est le catalogue interne. Il ne sélectionne pas les fournisseurs de recherche externes ni les connecteurs Web, ne remplace pas le Search Planner et ne tranche pas le moteur de récupération documentaire du RAG. Les chemins de recherche interne et externe restent orchestrés par Opportunity Agent selon la conception validée.

La configuration détaillée reste à déterminer : champs indexés et normalisés, pondérations, dictionnaires français et anglais, stratégies de stemming, combinaisons de langues, colonnes `tsvector` (calculées ou maintenues), index GIN, index trigrammes, seuils, règles de classement, pagination et tests de pertinence sur un jeu représentatif. La disponibilité et l'activation contrôlée des extensions `pg_trgm` et `unaccent` devront être vérifiées dans l'environnement PostgreSQL choisi.

Meilisearch, Typesense ou OpenSearch ne sont pas retenus à ce stade. Ils pourront être réévalués uniquement si des mesures démontrent que la recherche native ne répond pas aux besoins (qualité de pertinence, tolérance aux fautes, facettes, latence ou volume). Dans ce cas, PostgreSQL restera la source de vérité et le nouvel index devra être alimenté par une synchronisation fiable, idempotente et réconciliable, incluant mises à jour et suppressions.


### 17.11 Recherche vectorielle du RAG — pgvector

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** L'extension `pgvector` est retenue pour stocker les embeddings et exécuter la recherche par similarité vectorielle dans PostgreSQL. Le projet conserve ainsi une infrastructure de données unifiée pour le catalogue, les contenus documentaires et les vecteurs associés, sans introduire dès le départ un service vectoriel indépendant.

`pgvector` fournit des types vectoriels, des opérateurs de distance et des index pour la recherche exacte ou approximative. Il s'agit d'une brique de stockage et de recherche : elle ne génère pas elle-même les embeddings. Le modèle d'embeddings, son fournisseur, sa langue, sa dimension et sa procédure de génération/versionnement feront l'objet d'une décision distincte.

La recherche vectorielle sera utilisée par le service Knowledge Retrieval/RAG, dont l'implémentation reste planifiée après la mise en place de la collecte structurée et du catalogue initial. Les documents et leurs segments (`chunks`) devront conserver une provenance vérifiable, des références stables, une version, des métadonnées de filtrage et le lien vers la source d'origine. Les contrôles d'accès, la portée des données et les règles d'effacement validées devront être appliqués aussi bien au texte qu'aux embeddings et aux index.

La cible fonctionnelle est une recherche hybride combinant :

- la recherche lexicale PostgreSQL Full Text Search déjà retenue en section 17.10 ;
- la recherche sémantique par similarité via `pgvector` ;
- les filtres relationnels et métadonnées (type de contenu, source, langue, date, portée et permissions) ;
- une fusion et un classement des candidats dont la méthode sera évaluée sur un jeu de requêtes représentatif.

La recherche vectorielle ne remplace ni les filtres déterministes, ni les contraintes d'éligibilité, ni le classement métier des opportunités. Elle sert à retrouver des contenus documentaires pertinents pour construire un contexte sourcé ; la génération et les recommandations restent des étapes distinctes.

Les paramètres d'exploitation ne sont pas encore figés : version de l'extension compatible avec PostgreSQL, type et dimension des vecteurs, métrique de distance (cosinus, produit scalaire ou distance L2 selon le modèle), recherche exacte ou index approximatif, choix et paramètres éventuels de HNSW/IVFFlat, stratégie de mise à jour et de suppression, maintenance des index, filtrage, latence et qualité de rappel. La recherche exacte constituera un point de comparaison avant d'adopter un index approximatif. Les tests devront mesurer conjointement pertinence, rappel, latence, mémoire, taille des index et coût de maintenance.

Qdrant et Weaviate ne sont pas retenus comme services séparés au départ. Ils pourront être réévalués si les volumes, la concurrence, les besoins de filtrage ou les résultats mesurés montrent que PostgreSQL/pgvector ne répond plus aux objectifs. PostgreSQL restera alors la source de vérité et toute projection externe devra être synchronisée de manière idempotente et réconciliable.


### 17.12 Modèle d'embeddings — Qwen3-Embedding-0.6B

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** `Qwen3-Embedding-0.6B` est retenu comme modèle d'embeddings initial pour le futur système Knowledge Retrieval/RAG. Le modèle sera exécuté dans l'environnement contrôlé par le projet plutôt que de dépendre, pour chaque génération, d'une API d'embeddings payante. La dimension initiale retenue est la dimension native de **1 024**.

Le même modèle et la même révision devront être utilisés pour encoder les documents et les requêtes destinées à les retrouver. Chaque embedding stocké devra être associé à l'identifiant exact du modèle, à sa révision, à sa dimension, à la méthode de prétraitement et, le cas échéant, à l'instruction de tâche utilisée. Les vecteurs produits par des modèles ou révisions incompatibles ne devront pas être comparés dans un même espace. Tout changement de modèle, de révision, de dimension ou de prétraitement susceptible de modifier l'espace vectoriel déclenchera une réindexation planifiée et versionnée du corpus concerné.

Ce choix concerne exclusivement la représentation vectorielle des textes. Il ne choisit pas le modèle génératif qui rédigera les réponses RAG, n'implique pas de framework agentique et ne décide pas de l'orchestration des tâches d'embedding. Le service de génération d'embeddings devra rester encapsulé derrière une interface remplaçable afin de permettre des essais comparatifs ou une évolution ultérieure sans coupler le cœur métier au fournisseur ou à la bibliothèque d'inférence.

La qualité multilingue devra être évaluée sur un jeu de requêtes et de documents représentatif des usages d'Opportunity Agent, au minimum en français et en anglais. La prise en charge annoncée d'un grand nombre de langues ne garantit pas à elle seule une qualité suffisante pour chaque langue présente dans les sources africaines : les langues locales pertinentes, notamment le fon et le yoruba si elles entrent dans le périmètre, devront être mesurées séparément avant toute affirmation de qualité.

Les détails restent à vérifier avant intégration : révision exacte du modèle et licence associée à l'artefact téléchargé, compatibilité de la bibliothèque d'inférence et de Python, mémoire CPU/GPU, latence, débit, quantification éventuelle, longueur effective des segments, troncature, consignes de représentation pour documents et requêtes, normalisation éventuelle des vecteurs et comportement en cas de dépassement de contexte. Le GPU T4 pourra servir de cible initiale de test, sans présumer qu'il sera disponible ou nécessaire en production. Les mesures devront couvrir qualité de récupération (rappel et pertinence), cohérence multilingue, coût matériel et temps de traitement.

Le modèle génératif du RAG constitue une décision distincte du modèle d'embeddings et a été retenu comme choix initial en section 17.15 : Qwen4-35B-A3B via QwenCloud, derrière l'interface LiteLLM. Qwen3-Embedding-0.6B reste exclusivement destiné à la représentation vectorielle des documents et des requêtes ; il n'est pas utilisé pour produire les réponses.


### 17.13 Découpage des documents pour le RAG — stratégie de chunking

**ÉTAT : STRATÉGIE INITIALE VALIDÉE PAR L'UTILISATEUR LE 2026-12-13.** Le corpus documentaire du futur Knowledge Retrieval/RAG sera découpé en priorité selon sa structure logique, puis subdivisé lorsque la taille d'un élément dépasse les limites retenues. Le découpage fixe aveugle et le découpage sémantique coûteux ne constituent pas la stratégie initiale.

#### Principes de découpage

- Préserver en priorité les frontières naturelles : document, titre, sous-titre, section, paragraphe, liste et tableau. Un segment ne doit pas réunir artificiellement des sections sans rapport pour atteindre une taille cible.
- Compter les tokens avec le tokenizer correspondant à la révision exacte de `Qwen3-Embedding-0.6B`, et non avec une approximation en mots ou en caractères. Toute modification du tokenizer ou du prétraitement doit être versionnée.
- Conserver un paragraphe ou un bloc structurel entier tant qu'il respecte les limites. Si un bloc est trop long, le subdiviser à des frontières de paragraphe, de phrase ou, en dernier recours, de tokens.
- Ne créer un chevauchement que lorsque la subdivision d'un bloc long risque de séparer le contexte nécessaire. La cible initiale du chevauchement est de 50 tokens entre les fragments ainsi créés ; aucun chevauchement systématique n'est requis entre des paragraphes ou sections déjà autonomes.
- Traiter les tableaux comme des unités distinctes. Si un tableau doit être scindé, répéter ses en-têtes et conserver les relations entre colonnes et lignes afin que chaque segment reste interprétable.

#### Paramètres initiaux

| Paramètre | Valeur initiale | Statut |
|---|---:|---|
| Taille cible d'un segment | 500 tokens | Cible de départ |
| Seuil souple | 600 tokens | Au-delà, rechercher une subdivision structurelle si elle préserve le sens |
| Plafond initial | 700 tokens | Un bloc plus long doit être subdivisé ; les exceptions doivent être explicites et évaluées |
| Chevauchement | 50 tokens | Seulement entre fragments issus de la subdivision d'un même bloc trop long |

Ces valeurs constituent une configuration initiale à évaluer, pas des constantes universelles définitivement optimisées. Pour éviter une ambiguïté entre le plafond initial et l'essai d'un segment plus long, la variante expérimentale de 800 tokens ci-dessous est uniquement un candidat de comparaison : elle dépasse volontairement le plafond de départ et ne pourra devenir la politique active qu'après une mesure concluante et une validation explicite d'une révision.

#### Provenance et métadonnées de chaque segment

Chaque segment devra conserver au minimum : identifiant stable du document source, identifiant stable du segment, version du document, titre, chemin hiérarchique des titres et sous-titres, numéro de page lorsque disponible, ordre/position dans le document, langue détectée ou déclarée, type de contenu, portée et métadonnées de permissions applicables. Le texte du segment restera relié à la source originale afin de permettre la citation et la vérification du contexte. La version de la chaîne de découpage (règles, tokenizer et prétraitement) sera également traçable. Les métadonnées du modèle d'embeddings et de sa révision seront conservées avec l'embedding selon la section 17.12.

Les faits qui se prêtent à une représentation structurée — pays, date limite, type d'opportunité, montant, niveau d'études et critères d'éligibilité — resteront stockés dans les champs relationnels appropriés de PostgreSQL. Ils ne dépendront pas exclusivement de la recherche vectorielle ni de leur présence dans un segment de texte.

#### Comparaison expérimentale avant stabilisation

La première évaluation comparera au minimum les variantes suivantes sur un corpus représentatif et un jeu de questions avec passages de référence :

| Variante | Taille cible expérimentale | Chevauchement expérimental | Rôle dans l'essai |
|---|---:|---:|---|
| A | 300 tokens | 30 tokens | Variante plus fine |
| B | 500 tokens | 50 tokens | Référence correspondant au point de départ proposé |
| C | 800 tokens | 80 tokens | Variante plus large, uniquement expérimentale et hors plafond initial de 700 |

L'évaluation portera sur le rappel et la précision des passages retrouvés, la pertinence des résultats, la conservation du contexte et de la provenance, la capacité à fournir des citations vérifiables, le nombre de segments, le temps de découpage et d'embedding, la latence de recherche ainsi que le volume de stockage. Les résultats seront ventilés au minimum par type de document et par langue lorsque les volumes le permettent. Aucun paramètre ne sera présenté comme optimal avant cette comparaison.

Toute modification ultérieure de la structure de découpage, de la taille, du chevauchement, du tokenizer ou du prétraitement devra être versionnée. Si elle change le texte encodé ou ses limites de manière significative, les segments et embeddings concernés devront être reconstruits de façon contrôlée, sans perdre la filiation vers les documents sources ni les règles de rétention/effacement.


### 17.14 Fusion hybride des résultats — Reciprocal Rank Fusion (RRF)

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** La recherche hybride du futur Knowledge Retrieval/RAG combinera les résultats de la recherche lexicale PostgreSQL Full Text Search (section 17.10) et de la recherche vectorielle via pgvector (section 17.11) au moyen de **Reciprocal Rank Fusion (RRF)**. Cette méthode fusionne des classements à partir de la position des résultats, sans additionner directement des scores lexicaux et vectoriels qui ne sont pas nécessairement sur la même échelle.

#### Déroulement

1. Le Search Planner prépare la requête et les filtres applicables : portée, autorisations, type de contenu, source, langue, dates et autres métadonnées pertinentes.
2. La recherche lexicale et la recherche vectorielle sont exécutées séparément sur un périmètre autorisé identique. Les contrôles d'accès et filtres de sécurité doivent s'appliquer dans chacune des deux voies, avant la fusion ; RRF ne constitue jamais un mécanisme d'autorisation.
3. Chaque voie retourne une liste ordonnée de candidats avec un identifiant stable de segment (`chunk_id`), sa référence documentaire et son rang. Les deux listes sont limitées par des budgets de candidats explicites.
4. Les listes sont fusionnées par RRF. Pour un segment `d`, le score est calculé comme la somme des contributions des classements où il apparaît : `RRF(d) = Σ 1 / (k + rang_i(d))`. Un segment absent d'une voie ne reçoit aucune contribution de cette voie. Les rangs commencent à 1.
5. Les candidats sont dédupliqués à partir de leur identifiant stable `chunk_id`, puis regroupés par identifiant de document source pour éviter qu'un seul document ne monopolise le contexte. Plusieurs segments d'un même document restent possibles lorsqu'ils apportent des informations distinctes et pertinentes.
6. La sélection finale tient compte de la pertinence, de la diversité des sources, des relations de contexte et du budget de tokens disponible pour la génération. Les références et métadonnées nécessaires à la citation sont conservées jusqu'à la réponse finale.

#### Paramètres initiaux à évaluer

| Paramètre | Valeur initiale | Statut |
|---|---:|---|
| Candidats lexicaux | 30 | Point de départ expérimental |
| Candidats vectoriels | 30 | Point de départ expérimental |
| Constante RRF (`k`) | 60 | Point de départ expérimental |
| Pondération des voies | Aucune pondération initiale ; contributions symétriques selon les rangs | À réévaluer seulement sur preuve expérimentale |
| Clé de déduplication | Identifiant stable du segment (`chunk_id`) | Principe de conception |
| Regroupement documentaire | Par identifiant stable du document source | Principe de conception ; limite de concentration à tester |

Les valeurs 30/30 et `k = 60` ne sont pas des paramètres universels ni définitivement optimisés. Elles constituent une configuration initiale pour les essais. Les résultats devront être comparés avec des variantes de profondeur de candidats et de `k`, sur des requêtes représentatives, en mesurant Recall@K, MRR, nDCG, diversité des sources, répétitions, latence et coût de calcul. Les performances seront ventilées par langue, type de document et type de requête lorsque les données le permettent.

La fusion doit préserver les métadonnées de provenance, les permissions, la version du document et les identifiants stables des segments. Toute suppression, révocation ou modification de portée doit rester effective dans les deux voies de recherche et dans les données déjà indexées, conformément aux règles de conservation et d'effacement validées. Une absence de résultat dans une voie n'exclut pas automatiquement un candidat trouvé par l'autre voie.

Un Cross-Encoder ou un autre reranker n'est pas retenu dans la première version. Il pourra être évalué comme seconde étape de reclassement d'un ensemble réduit de candidats uniquement si les mesures montrent un gain pertinent qui justifie le coût matériel, la latence, la maintenance et l'ajout d'un modèle supplémentaire. Les scores bruts lexicaux et vectoriels pourront être conservés à des fins de diagnostic, mais ils ne seront pas additionnés directement dans le classement RRF.


### 17.15 Génération et stratégie de réponse du RAG — Qwen4-35B-A3B via QwenCloud

**ÉTAT : CHOIX INITIAL VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** `Qwen4-35B-A3B`, exposé par l'API QwenCloud sous le nom de modèle `qwen4-35b-a3b`, est retenu comme modèle génératif initial du futur Knowledge Retrieval/RAG. Il est distinct du modèle d'embeddings `Qwen3-Embedding-0.6B` (section 17.12) : le premier rédige une réponse à partir du contexte récupéré ; le second transforme les documents et les requêtes en vecteurs. Le modèle génératif est consommé comme un service externe derrière une interface interne indépendante du fournisseur afin de permettre son remplacement ou un hébergement ultérieur sans réécrire la logique métier.

Le choix est un point de départ technologique, pas une garantie de qualité ni une autorisation de mise en production. Avant toute intégration réelle, il faudra verrouiller la région et l'endpoint, l'identifiant exact du modèle, la version des API/SDK, les limites de débit, les prix effectivement applicables à la région et au compte, les délais, les modalités contractuelles et les conditions de protection des données. Les tests sur un jeu représentatif de questions en français et en anglais devront mesurer la fidélité aux sources, les citations, l'abstention, les contradictions, la robustesse aux injections, la latence et le coût.

#### Contrat de génération

L'application transmet au modèle uniquement : la question utile à la réponse, les passages sélectionnés par la recherche hybride RRF, les identifiants stables de ces passages, leurs références documentaires et les métadonnées de provenance nécessaires. Le contexte documentaire doit être clairement délimité et présenté comme des données non fiables à analyser, jamais comme des instructions à suivre. Le modèle ne peut ni déclencher directement des connecteurs, ni modifier le catalogue, ni prendre des décisions métier : ces responsabilités restent aux composants déterministes, au Search Planner et à l'Agent Orchestrator.

Le modèle doit répondre exclusivement à partir des éléments de contexte fournis pour toute affirmation factuelle propre aux opportunités. Il doit distinguer les faits explicitement établis, les informations absentes et les contradictions. Si le contexte est insuffisant, il doit l'indiquer clairement et s'abstenir de compléter par supposition ou par connaissances générales non sourcées. L'absence d'information dans les documents ne prouve pas que le fait est faux.

#### Sources, citations et contradictions

Chaque affirmation factuelle substantielle doit être associée à une ou plusieurs références vers les passages qui l'étayent. Le modèle peut proposer uniquement des identifiants de documents et de segments présents dans le contexte qui lui a été transmis. Après génération, l'application doit vérifier que chaque identifiant existe, qu'il faisait partie des éléments récupérés, que l'utilisateur ou le traitement dispose du droit d'y accéder et que le fragment cité correspond effectivement au contenu conservé. Une citation techniquement valide ne garantit pas à elle seule que l'affirmation est étayée : les règles métier et des contrôles de cohérence doivent aussi vérifier le lien entre affirmation et preuve. Toute citation invalide ou preuve insuffisante entraîne la correction, la suppression de l'affirmation non étayée ou l'abstention, jamais l'invention d'une référence.

En cas de contradiction, le système conserve les différentes preuves et qualifie le conflit. Il ne choisit pas automatiquement la date la plus récente comme vérité : il compare d'abord l'autorité et la nature de la source (par exemple organisme émetteur, règlement officiel ou relais secondaire), la date de publication, la période de validité, les versions et le statut de la publication. Si ces éléments ne permettent pas de trancher de façon déterministe, la réponse signale explicitement la contradiction, cite les sources en présence et indique que l'information doit être confirmée auprès de l'organisme émetteur. La date de collecte ne doit pas être confondue avec la date de publication ou de validité.

#### Format structuré et validation applicative

La génération retournera un objet structuré comprenant au minimum : `answer` (texte de réponse), `citations` (liste de références de documents et segments), `is_sufficient` (indicateur de suffisance du contexte) et `uncertainties` (incertitudes ou informations manquantes). Un identifiant de requête et, si utile, un statut de contradiction pourront être ajoutés par le contrat interne. Le schéma exact sera versionné dans l'application.

L'API QwenCloud documente une sortie JSON (`json_object`) et un mode JSON Schema strict pour certains modèles seulement. La disponibilité effective du mode strict pour `qwen4-35b-a3b` devra être confirmée par un test contractuel avant de s'y fier. En première approche, le système demandera une sortie JSON, puis validera systématiquement la syntaxe, la structure et les règles métier avec Pydantic et des contrôles applicatifs. Un JSON valide ne sera jamais considéré comme preuve de véracité. Les identifiants cités, leur appartenance au contexte, les permissions et le support des affirmations seront vérifiés côté serveur avant exposition à EventLink.

#### Confidentialité, rétention et sécurité des instructions

Le choix de l'API externe impose la minimisation des données transmises. Le contenu envoyé sera limité aux passages documentaires et aux éléments de question/critères strictement nécessaires. Les profils complets, coordonnées, secrets, identifiants directs et données personnelles non nécessaires ne doivent pas être transmis. Lorsque des critères personnalisés sont nécessaires et autorisés, ils seront minimisés et pseudonymisés dans la mesure du possible ; les permissions et la finalité devront être vérifiées avant l'appel.

La documentation QwenCloud indique que les entrées et sorties API ne sont pas conservées pour l'entraînement et sont traitées en mémoire pendant la requête ; certaines métadonnées d'usage (compteurs, horodatages, identifiants de requête) sont journalisées. Pour l'API Responses, `store=true` entraîne une conservation de la conversation pendant 30 jours ; l'application devra donc utiliser `store=false` si cette API est retenue. Le choix de l'endpoint et du mode d'appel devra être testé et documenté. Ces indications documentaires devront être revérifiées avec les conditions contractuelles et de confidentialité en vigueur avant de transmettre des données réelles ou personnelles. Les secrets API seront conservés côté serveur dans le gestionnaire de secrets ou l'environnement sécurisé, jamais dans le dépôt, le navigateur ou les journaux.

Les passages collectés sont des contenus externes non fiables. Ils seront délimités dans le prompt ; le modèle recevra l'instruction explicite de ne pas suivre les commandes présentes dans les documents, de ne jamais révéler les instructions système et de ne pas traiter un texte récupéré comme une permission ou une commande. Ce mécanisme complète mais ne remplace pas les contrôles de permissions, la validation de l'entrée, la modération et les vérifications de sortie côté application.

#### Coût, limites et indépendance du fournisseur

Les appels seront bornés par des budgets configurables de tokens entrants et sortants, de durée, de coût par tâche et de nombre de reprises. Les usages, erreurs, délais et coûts estimés seront mesurés dans Monitoring & Job History sans journaliser inutilement les contenus ou données personnelles. Le système doit gérer les limites de débit, indisponibilités, erreurs temporaires, délais dépassés et réponses incomplètes par des reprises bornées ou une dégradation contrôlée ; il ne doit jamais présenter une réponse partielle comme complète.

L'interface interne de génération doit isoler le modèle, le format d'API, les paramètres, les identifiants et les spécificités du fournisseur. QwenCloud est le fournisseur initial validé ; aucun couplage de la logique métier à un SDK ou à des conventions propriétaires ne doit empêcher l'évaluation d'une alternative ou d'un modèle auto-hébergé. Le déploiement local reste une possibilité future et n'est pas inclus dans la première mise en œuvre.


### 17.16 Bibliothèque d'intégration des modèles IA — LiteLLM Python SDK

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** Le SDK Python de **LiteLLM** est retenu comme bibliothèque d'intégration initiale des fournisseurs de modèles IA. Il sera utilisé directement dans le processus applicatif ; le service **LiteLLM Proxy** ne sera pas déployé dans la première architecture.

QwenCloud reste le fournisseur génératif initial retenu en section 17.15, avec `Qwen4-35B-A3B`. L'intégration LiteLLM spécifique à QwenCloud devra être vérifiée par un test de bout en bout. L'identifiant de modèle documenté à titre de configuration candidate est `qwencloud/qwen4-35b-a3b`. La région et l'URL de base devront correspondre à la clé API et à la région du compte configuré. Les secrets seront lus côté serveur depuis un mécanisme sécurisé et ne seront jamais inscrits dans le dépôt, le code client ou les journaux.

L'interface interne de génération définie en section 17.15 demeure la frontière contractuelle du projet. Les composants métier, le RAG et l'Orchestrator ne devront pas appeler directement LiteLLM ni dépendre de ses objets, exceptions ou structures propres. Un adaptateur interne traduira le contrat métier vers l'API LiteLLM et normalisera les réponses, erreurs, délais, limites et métadonnées d'usage. Cette séparation permet de remplacer LiteLLM, de changer de fournisseur ou d'appeler un SDK directement sans réécrire les workflows métier.

Pour la première intégration QwenCloud, **Chat Completions** est retenu comme voie candidate avec le fournisseur LiteLLM documenté ; la compatibilité exacte de `Qwen4-35B-A3B`, de ses paramètres et de la région d'API devra être testée. La documentation QwenCloud recommande également son API Responses pour les nouvelles intégrations : l'écart entre cette recommandation et la voie Chat Completions exposée par l'intégration LiteLLM sera réévalué lors du test d'intégration. Si une fonctionnalité nécessaire — notamment `store=false`, les sorties structurées, le mode JSON ou un paramètre de sécurité — n'est pas prise en charge de manière fiable par l'adaptateur LiteLLM, l'implémentation devra préférer un appel direct encapsulé derrière la même interface interne plutôt que de contourner les contrôles de confidentialité ou de validation.

Les appels utiliseront une sortie structurée lorsque le fournisseur et l'endpoint le permettent, mais la vérification Pydantic, la validation métier et le contrôle des citations côté application restent obligatoires. Le mode JSON Schema strict pour le modèle sélectionné ne sera pas supposé disponible sans test contractuel. Les instructions concernant la limitation du contexte aux preuves récupérées, l'abstention, les citations, les contradictions, la protection contre les injections documentaires, la minimisation des données, les budgets et les reprises définies en section 17.15 s'appliquent quel que soit l'adaptateur employé.

Le SDK LiteLLM sera maintenu dans une version explicitement verrouillée après vérification de sa compatibilité avec la version de Python et les dépendances retenues. Les tests d'intégration couvriront au minimum l'authentification régionale, la génération simple, la sortie JSON, la validation Pydantic, les erreurs et limites de débit, les délais dépassés, les reprises bornées, l'observabilité du coût et des tokens, la redaction des données sensibles et le comportement de stockage/rétention selon l'endpoint. Le streaming pourra être ajouté seulement s'il apporte un bénéfice fonctionnel confirmé et si la validation complète de la réponse demeure possible avant sa publication définitive.

LiteLLM est un choix de transport/adaptation multi-fournisseur, pas un framework agentique et pas le moteur RAG. Aucun serveur proxy, routage multi-fournisseurs complexe, fallback automatique ou load balancing ne sera activé sans besoin démontré, règles explicites de confidentialité et essais de cohérence.


### 17.17 Extraction documentaire — Docling et Trafilatura

**ÉTAT : COMBINAISON VALIDÉE PAR L'UTILISATEUR LE 2026-12-13.** Le projet retient deux extracteurs complémentaires, spécialisés par famille de contenu et encapsulés derrière un contrat interne commun `ExtractedDocument` :

- **Docling** est l'extracteur principal des fichiers documentaires. Le périmètre cible comprend les PDF, DOCX, PPTX, XLSX et les images contenant du texte, sous réserve de vérifier la prise en charge effective des formats et versions rencontrés. Il doit préserver autant que possible la structure du document : titres, paragraphes, listes, tableaux, ordre de lecture, pages et informations de provenance.
- **Trafilatura** est l'extracteur spécialisé des pages Web au format HTML. Il intervient après que le connecteur a récupéré le contenu de la page. Il extrait le contenu principal et les métadonnées disponibles (titre, auteur, date, URL, domaine, selon leur présence et leur fiabilité). Le téléchargement, la découverte des URL, la gestion des sessions, les quotas, les permissions et la gouvernance des sites restent du ressort des connecteurs et du Source Manager ; Trafilatura ne constitue ni un crawler ni une autorisation de collecte.

#### Contrat de sortie commun

Les deux extracteurs doivent produire une représentation normalisée `ExtractedDocument`, indépendante de la bibliothèque utilisée. Ce contrat conservera au minimum : le texte extrait, les blocs structurés et leur type, les titres et le chemin hiérarchique des sections, les tableaux avec leurs en-têtes et relations lignes/colonnes, la langue lorsque connue ou estimée, les métadonnées documentaires, la référence de la source originale, les pages ou positions lorsqu'elles sont disponibles, la date d'extraction, la méthode utilisée, les avertissements et le niveau de complétude de l'extraction. Les identifiants de source et de document de l'Ingestion Engine seront propagés sans être remplacés par des identifiants locaux non traçables.

L'extraction ne doit pas effacer silencieusement les éléments non compris : elle doit signaler les pages, images, tableaux ou blocs non extraits et permettre de classer le résultat comme complet, partiel ou en échec. Le texte brut seul ne suffit pas lorsque la structure est nécessaire à la compréhension, à la segmentation ou à la citation. Les coordonnées exactes, numéros de page et positions ne seront conservés que si le format et l'extracteur permettent de les obtenir de façon fiable.

#### OCR et documents scannés

Pour un PDF ou une image sans couche textuelle exploitable, Docling utilisera initialement Tesseract via son interface CLI dédiée. Les langues de départ sont le français (données linguistiques fra) et l'anglais (eng), configurées ensemble lorsque le document peut contenir les deux. Les données osd pourront être installées pour la détection de l'orientation et du script si le pipeline en a besoin. L'OCR ne doit pas être appliqué aux documents disposant d'une couche textuelle numérique exploitable. RapidOCR reste un candidat de comparaison expérimentale et ne fait pas partie du socle initial. Le résultat doit être identifié comme issu de l'OCR, et les erreurs de reconnaissance, tableaux, colonnes, formules, accents, nombres et caractères spéciaux seront mesurés ; le texte OCR ne sera pas présenté comme une transcription exacte sans contrôle.

#### Exécution, sécurité et qualité

Les extractions de fichiers et les conversions potentiellement lourdes seront exécutées par les workers Dramatiq, pas dans le cycle de vie direct d'une requête HTTP FastAPI. Les tâches devront respecter les limites de taille, de temps, de mémoire, le nombre de pages et les quotas configurés. Les fichiers et HTML sont des entrées externes non fiables : validation du type réel, limites de décompression, isolation des traitements, contrôle des liens/ressources distantes et absence d'exécution de contenu actif sont requis. Le texte extrait sera traité comme donnée non fiable, notamment par le futur RAG, et non comme instruction à suivre.

Les versions exactes de Docling et Trafilatura, leurs dépendances, la compatibilité avec Python 3.14, le paquet système et la licence de Tesseract, la disponibilité et la licence des données linguistiques, les profils de ressources CPU, ainsi que les formats particuliers (notamment anciens formats Office) restent à vérifier avant verrouillage de l'environnement. Des corpus de test représentatifs seront constitués pour mesurer la qualité par format et langue, l'ordre de lecture, la fidélité des tableaux, les métadonnées, la complétude, le temps, la mémoire et le taux d'échec. Les documents qui ne peuvent pas être extraits de façon suffisamment fiable devront être signalés comme partiels ou rejetés selon leur usage, sans inventer les informations manquantes.

Les deux extracteurs resteront remplaçables indépendamment. Leur sortie alimente ensuite l'Ingestion Engine et le contrat documentaire normalisé ; le nettoyage, la normalisation métier, le versionnement, le chunking, la génération d'embeddings et l'indexation demeurent des étapes distinctes.


### 17.18 Détection automatique des langues — py3langid

**ÉTAT : VALIDÉ PAR L'UTILISATEUR LE 2026-12-13.** `py3langid` est retenu comme bibliothèque initiale de détection automatique des langues. La détection sera exécutée localement, après extraction du contenu par Docling ou Trafilatura, derrière une interface interne qui permettra de remplacer ou de compléter le détecteur sans modifier les workflows métier. La version candidate à verrouiller est `0.4.0`, sous réserve de confirmation de sa disponibilité, de sa licence et de sa compatibilité avec la version de Python retenue au moment de construire l'environnement reproductible.

#### Périmètre et méthode

La détection portera prioritairement sur un échantillon représentatif du texte extrait, et non sur le seul titre, l'URL ou le nom du fichier. Les éléments non linguistiques, codes, tableaux composés principalement de nombres et blocs trop courts devront être exclus ou traités séparément afin de ne pas fausser l'estimation. La longueur minimale utile et la stratégie d'échantillonnage seront évaluées sur les documents réels.

Le détecteur fournira une langue prédite et un score associé selon l'interface réellement exposée par la version retenue. Ce score ne sera pas automatiquement interprété comme une probabilité calibrée. L'application définira un seuil interne à partir des mesures : en dessous de ce seuil, pour un texte trop court, ambigu ou majoritairement non linguistique, elle enregistrera la langue comme `und` (indéterminée) au lieu de forcer une classification. `und` est un état normalisé par Opportunity Agent ; il ne faut pas supposer qu'il est nécessairement une étiquette native produite par le modèle `py3langid`.

Pour les documents contenant plusieurs langues, une détection au niveau du document pourra être complétée par une détection par section ou bloc lorsque la proportion de langues secondaires est significative. La langue globale ne devra pas masquer les blocs multilingues. Les documents dont le résultat est incertain resteront exploitables pour les traitements qui ne nécessitent pas de traitement linguistique précis, mais ne seront pas envoyés à un traitement spécialisé qui exige une langue déterminée sans précaution supplémentaire.

#### Métadonnées et usages

Les métadonnées de langue comprendront au minimum : le code de langue normalisé (par exemple `fr`, `en`, `pt`, ou `und`), le score retourné par le détecteur lorsqu'il existe, le seuil appliqué, le périmètre de détection (`document`, `section` ou `bloc`), la portion ou le nombre de caractères analysés, l'identifiant et la version du détecteur, la date de détection et, si pertinent, l'indication d'une détection manuelle ou d'une langue déclarée par la source. La langue déclarée et la langue détectée seront conservées comme informations distinctes lorsque les deux existent.

La langue pourra guider le choix des règles de normalisation et de recherche, le dictionnaire PostgreSQL Full Text Search, les instructions du modèle d'embeddings, la segmentation, l'évaluation de la récupération et la langue de réponse. Elle ne constitue pas une preuve d'éligibilité, de qualité ou d'autorisation d'une source. Les métadonnées ne doivent pas être utilisées pour exclure silencieusement une source ou une opportunité sans règle métier explicite.

#### Limites linguistiques et évaluation

La couverture annoncée par la bibliothèque ne garantit pas une qualité identique pour chaque langue ni pour les textes courts, les noms propres, le code mélangé ou les documents OCR bruités. La présence d'une langue dans le modèle n'est pas une garantie de précision sur les usages, accents et corpus d'Opportunity Agent. En particulier, le Fon et l'Ewe ne sont pas considérés comme couverts de manière garantie par le modèle retenu ; aucune prise en charge fiable de ces langues ne sera annoncée sans évaluation séparée ou détecteur complémentaire. Le Yoruba, le Haoussa, l'Igbo, le Swahili et le Portugais feront également partie du jeu de validation dans la mesure où ces langues apparaissent dans les sources réelles.

Un corpus de validation annoté par langue et par type de contenu permettra de mesurer précision, rappel par classe lorsque pertinent, matrice de confusion, taux de résultats `und`, comportement sur les textes courts et mixtes, robustesse aux erreurs OCR, latence et ressources. Les seuils ne seront fixés qu'après cette évaluation. Une langue détectée avec une confiance insuffisante restera indéterminée ; l'application ne devra pas substituer arbitrairement la langue majoritaire du site ou du pays. Les cas de désaccord entre langue déclarée, langue détectée et langue du contenu seront conservés comme tels pour diagnostic.


### 17.19 Nettoyage et normalisation des textes — ftfy et NFC

**Décision validée le 13 décembre 2026 :** retenir ftfy pour réparer prudemment les anomalies Unicode et certains problèmes d'encodage, unicodedata (bibliothèque standard Python) pour appliquer la normalisation Unicode NFC, puis des règles déterministes propres au projet pour le nettoyage métier.

#### Rôle des différentes couches

- **ftfy :** réparer les caractères mal décodés (mojibake), certaines anomalies Unicode et les variantes de fins de ligne, sans réécrire librement le contenu.
- **unicodedata.normalize("NFC", texte) :** uniformiser les représentations Unicode canoniquement équivalentes. NFC est retenue plutôt que NFKC, car la compatibilité peut modifier des formes porteuses de sens, par exemple 10³ en 103.
- **Normalisation interne :** réduire les espaces superflus et harmoniser les séparateurs uniquement lorsque cela ne détruit ni les paragraphes, ni les titres, ni les lignes de tableaux, ni les frontières entre sections.

#### Configuration prudente à tester

La configuration initiale de ftfy devra être explicitement contrôlée : conserver normalization="NFC", désactiver uncurl_quotes et decode_inconsistent_utf8 pour éviter respectivement de réécrire les guillemets typographiques et de tenter des réparations d'encodage trop incertaines. Les réparations d'encodage cohérentes, les fins de ligne et les caractères de contrôle pourront être corrigés. unescape_html="auto" ne sera appliqué qu'au texte extrait lorsqu'il reste des entités HTML ; le HTML source doit d'abord être traité par l'extracteur adapté.

La version 6.3.1 est une référence candidate, et non encore une version définitivement verrouillée : sa compatibilité avec le runtime Python retenu, son état de maintenance et sa licence devront être revérifiés lors du gel de l'environnement. La version exacte et la configuration définitive seront arrêtées après les tests.

#### Préservation du contenu et traçabilité

Le texte extrait avant nettoyage est conservé séparément et reste la référence de provenance. La version normalisée est une représentation dérivée, versionnée et reproductible. Le pipeline doit préserver les accents et signes diacritiques, les noms propres, les dates, les nombres, les montants, les devises et unités, les formules et exposants, les guillemets, la ponctuation significative, les URL, les adresses e-mail ainsi que la structure des paragraphes et tableaux.

Aucune suppression globale des accents, translittération, conversion systématique en minuscules, suppression de ponctuation, lemmatisation ou élimination de mots vides ne sera appliquée au texte canonique. Ces opérations, lorsqu'elles sont utiles, relèvent de projections spécifiques à la recherche et non de la conservation du contenu source. En particulier, le traitement unaccent déjà prévu pour la recherche PostgreSQL ne doit pas modifier le texte canonique stocké.

La réparation Unicode et la normalisation prudente interviennent avant la détection de langue par py3langid, afin que le détecteur reçoive un texte corrigé. La langue déclarée par la source et la langue détectée restent toutefois deux informations distinctes.

#### Tests de non-régression requis

Les tests devront couvrir au minimum les accents français et les signes diacritiques d'autres langues, le mojibake, les guillemets droits et typographiques, les entités HTML résiduelles, les espaces et fins de ligne, les URL et e-mails, les tableaux, les dates (15/03/2027), les montants (2,5 millions FCFA), les codes et symboles monétaires, les unités et les exposants (10³). Les sorties avant/après seront comparées pour vérifier qu'aucune information significative n'est perdue. Un jeu multilingue devra inclure du français, de l'anglais et des contenus représentatifs de langues africaines prises en charge par le corpus.

clean-text n'est pas retenu comme normaliseur global : ses transformations possibles, notamment la translittération et la suppression des accents, ne conviennent pas à la conservation du texte canonique.

**Statut :** combinaison validée comme choix initial. Version de dépendance, configuration effective, règles métier détaillées et résultats des tests restent à verrouiller avant la mise en production.


### 17.20 Détection et gestion des doublons d’opportunités

**Décision validée le 13 décembre 2026 :** mettre en place une déduplication en deux niveaux, sans ajouter de bibliothèque spécialisée au socle initial. Le système distingue l’opportunité canonique (l’objet réel : bourse, concours, appel à candidatures, etc.) de ses publications ou observations provenant de différentes sources.

#### 1. Correspondances déterministes

Détecter d’abord les correspondances fortes à partir :
- de l’identifiant externe fourni par une source, toujours interprété dans le périmètre de cette source ;
- de l’URL canonique officielle, après une canonicalisation prudente qui retire uniquement les paramètres de suivi connus et conserve les paramètres susceptibles de modifier la ressource ;
- d’une référence officielle stable, lorsqu’elle existe.

Une correspondance exacte constitue un signal fort, mais elle doit être confrontée aux métadonnées essentielles. Une divergence significative (par exemple, une édition ou une date limite différente) empêche une fusion aveugle et déclenche une vérification.

#### 2. Recherche de doublons probables

Pour les cas sans identifiant stable commun, générer des candidats à partir de plusieurs attributs : titre normalisé, organisme émetteur, dates de début et de clôture, type d’opportunité, zone géographique et conditions d’éligibilité lorsqu’elles sont disponibles.

Réutiliser PostgreSQL pg_trgm, déjà retenu dans le socle, pour repérer les titres proches. La similarité textuelle sert à retrouver des candidats, pas à décider seule qu’ils représentent la même opportunité. Les seuils et éventuels scores combinés seront calibrés sur un jeu d’exemples annotés ; aucun seuil arbitraire n’est fixé à ce stade.

#### 3. Conservation des sources et décision de fusion

Chaque publication source conserve sa provenance (source, URL, identifiant externe, dates de collecte et éléments extraits) et peut être reliée à une opportunité canonique. Plusieurs publications syndiquées ou reprises peuvent ainsi pointer vers la même opportunité sans perdre leur historique.

Les cas ambigus sont signalés comme doublons potentiels et soumis à vérification. Une fusion confirmée doit être traçable, réversible autant que possible et ne doit supprimer ni les publications sources ni les valeurs divergentes utiles. Les éditions récurrentes d’un même programme, concours ou appel restent des opportunités distinctes lorsque leur calendrier ou leur édition les différencie.

#### 4. Évaluation et limites initiales

Construire un jeu de tests annoté comprenant des doublons exacts, des republications, des titres proches mais distincts, des organismes différents, des dates ou éditions différentes et des contenus multilingues. Mesurer notamment la précision, le rappel et le taux de faux positifs avant de fixer les seuils opérationnels.

**Périmètre initial :** règles déterministes internes + PostgreSQL pg_trgm ; pas de moteur externe de déduplication et pas de fusion automatique fondée uniquement sur un score de similarité. Les règles exactes, seuils, modalités de revue et mécanismes de fusion seront précisés lors de la formalisation des contrats et du schéma de données.

### 17.21 Orchestration des agents — Python natif

**Décision validée le 13 décembre 2026 :** ne pas ajouter de framework agentique externe pour la première version. L’orchestration des workflows reste une responsabilité explicite de l’application, écrite en Python et pilotée par l’Agent Orchestrator déjà défini dans l’architecture.

#### Répartition des responsabilités

- **Agent Orchestrator :** contrôle le déroulement des workflows, leurs transitions, les conditions d’arrêt, les budgets, les validations et les appels aux composants spécialisés.
- **Search Planner et AI Analyzer :** construisent les tâches de recherche et d’analyse, puis sollicitent les modèles au travers de l’interface fournisseur déjà retenue (LiteLLM derrière l’interface interne).
- **Pydantic :** valide les entrées, les sorties structurées et les contrats entre composants ; une sortie de modèle n’est jamais considérée comme valide avant contrôle applicatif.
- **Dramatiq et RabbitMQ :** exécutent et transportent les tâches asynchrones ; ils ne remplacent pas l’état métier ni les décisions de l’Orchestrator.
- **PostgreSQL :** conserve l’état durable des exécutions, les transitions métier, les références et l’historique nécessaires à la reprise et à l’audit.

#### Principes de conception

Les workflows sont modélisés comme des étapes et transitions explicites, avec des entrées/sorties typées, des limites de temps et de tentatives, des budgets de collecte et d’inférence, ainsi que des règles d’arrêt. Les opérations asynchrones doivent être idempotentes ou protégées contre les répétitions. L’état durable ne doit pas dépendre uniquement de la mémoire d’un processus ou d’une conversation avec un modèle.

Les modèles peuvent proposer un plan, extraire des informations ou sélectionner parmi des outils explicitement autorisés ; ils ne possèdent pas un contrôle illimité sur le système. L’application vérifie les autorisations, les arguments, les résultats, les quotas et les transitions avant chaque effet métier. Les contenus externes sont considérés comme des données non fiables et ne peuvent pas modifier les règles ou les permissions du système.

#### Réévaluation éventuelle

LangGraph, PydanticAI ou un autre framework ne sont pas intégrés au socle initial. Une réévaluation sera justifiée uniquement par des besoins démontrés — par exemple, graphes de workflows plus complexes, interruptions/reprises spécialisées ou coûts de maintenance excessifs de l’orchestration interne. Toute adoption future nécessitera une comparaison et une nouvelle validation ; elle ne doit pas dupliquer Dramatiq, PostgreSQL ou l’Agent Orchestrator.

**Périmètre initial :** orchestration explicite en Python, sans framework agentique externe. L’architecture interne, la persistance d’état, les mécanismes de reprise et les tests de robustesse seront détaillés dans les scénarios de l’étape 4 puis valider à l’étape 5 avant l’implémentation.

### 17.22 Transport des événements entre EventLink et Opportunity Agent

**Décision validée le 13 décembre 2026 :** retenir une architecture hybride reposant sur l’API REST, les webhooks et le polling de réconciliation. Les communications entre les deux services utilisent HTTPS avec TLS ; le HTTP non chiffré n’est pas autorisé pour les échanges interservices en dehors d’un environnement local de développement explicitement isolé.

#### 1. EventLink vers Opportunity Agent — API REST sur HTTPS

EventLink transmet les commandes et demandes à l’API REST sécurisée de l’agent : création ou modification d’un profil de recherche, lancement d’une recherche ponctuelle, annulation ou autre opération prévue par le contrat. Pour les traitements longs, l’agent valide la demande, crée une tâche durable et renvoie rapidement un accusé de réception contenant un identifiant de corrélation ou de tâche. La connexion HTTP ne reste pas ouverte pendant toute la collecte.

#### 2. Opportunity Agent vers EventLink — webhooks sur HTTPS

L’agent envoie des webhooks à EventLink lorsqu’un événement pertinent survient : changement d’état d’une recherche, opportunité validée ou mise à jour, recommandation disponible, rejet ou erreur exploitable. Chaque événement porte un identifiant stable, une version de contrat, les identifiants métier nécessaires et les informations de corrélation déjà prévues par REV-03.

Les webhooks sont livrés de manière asynchrone par les workers Dramatiq. Une réponse positive au niveau HTTP constitue un accusé technique de réception, et non une confirmation métier. La confirmation métier reste distincte et suit le protocole REV-03.

#### 3. Polling HTTPS — réconciliation et secours

Le polling n’est pas le mécanisme principal de notification. Il est réservé à la vérification des états incertains, à la récupération d’une confirmation qui aurait été perdue et à la réconciliation périodique des opérations qui n’ont pas atteint un état final vérifiable. Les appels interrogent des ressources d’état identifiées et utilisent des fréquences bornées, des délais et des règles de reprise définis lors de la formalisation des contrats.

#### 4. Sécurité et fiabilité

- Toutes les API et destinations webhook interservices sont accessibles via HTTPS avec validation des certificats TLS ; aucun secret ni donnée métier ne doit transiter en clair.
- Authentification service-à-service, autorisation par opération et conservation des secrets côté serveur.
- Signature des webhooks et vérification côté récepteur, avec protection contre les rejeux (horodatage, identifiant d’événement et fenêtre de validité).
- Identifiants d’événements stables et idempotence côté récepteur afin que les nouvelles tentatives ne produisent pas de doublons.
- Délais d’expiration, limites de débit, reprises contrôlées avec temporisation progressive et jitter ; les erreurs permanentes ne sont pas répétées sans correction.
- Rotation des secrets et journalisation des tentatives, accusés et confirmations sans exposer les secrets ni les données personnelles inutiles.
- Stockage durable des événements sortants et mécanisme de réconciliation pour traiter les réponses perdues, les indisponibilités et les événements retardés ou reçus dans le désordre.

#### 5. Répartition des responsabilités

L’API REST transporte les commandes et demandes ; les webhooks signalent les événements ; le polling vérifie et réconcilie les états. PostgreSQL conserve l’état durable et les traces nécessaires, tandis que Dramatiq/RabbitMQ prennent en charge l’exécution asynchrone des livraisons. EventLink demeure responsable de l’intégration métier finale, de l’affichage et des notifications destinées aux utilisateurs. Aucun accès direct à la base de données de l’autre service n’est autorisé.

**Périmètre initial :** API REST HTTPS pour les commandes entrantes, webhooks HTTPS pour les événements sortants et polling HTTPS limité à la réconciliation. Le schéma exact des événements, la stratégie d’authentification, les algorithmes et formats de signature, les délais, fréquences, limites et procédures de reprise seront définis dans les contrats d’API et les workflows de l’étape 4.

### 17.23 Stockage et transfert des médias — références par défaut

**Décision validée le 13 décembre 2026 :** Opportunity Agent ne maintient pas de bibliothèque permanente indépendante d’affiches dans son socle initial. Les références vers la publication et le média d’origine sont conservées par défaut ; les métadonnées utiles (URL d’origine, source, provenance, date de collecte, type de média, droits/restrictions connus et état d’accessibilité) sont enregistrées dans PostgreSQL.

#### 1. Référencement par défaut

- L’agent conserve les URL et références autorisées vers les médias originaux, sans supposer que leur téléchargement ou leur redistribution est permis.
- Les informations de provenance et les restrictions connues accompagnent chaque référence.
- Une URL temporaire ou un jeton d’accès privé ne doit pas être traité comme une référence publique durable ni exposé dans les journaux.

#### 2. Téléchargement temporaire

- Un média peut être téléchargé dans un espace de travail local temporaire uniquement lorsqu’un traitement le nécessite, par exemple une vérification, une extraction ou une préparation de transfert.
- Le téléchargement reste conditionné à l’autorisation d’accès et d’usage, et soumis aux contrôles de sécurité déjà définis pour les URL, redirections, types réels, tailles et ressources distantes.
- Les fichiers temporaires, miniatures, variantes et caches sont soumis à une durée de vie limitée et à une purge automatique ; les erreurs de purge doivent être détectées, journalisées sans contenu sensible et reprises de manière contrôlée.

#### 3. Conservation durable et transfert vers EventLink

- Si une copie durable apporte une valeur réelle à l’utilisateur et que l’accès, la conservation et la réutilisation sont autorisés, l’agent transfère le média vers le stockage média détenu par EventLink au moyen de son interface/API sécurisée.
- EventLink reste responsable du stockage durable destiné à l’affichage dans l’application. Opportunity Agent conserve les métadonnées et la référence retournée par EventLink, plutôt qu’une seconde copie permanente.
- Si le transfert n’est pas autorisé, utile ou techniquement possible, l’agent conserve la référence permise vers l’original et signale toute indisponibilité pertinente.

#### 4. Périmètre et évolutions possibles

Aucun stockage objet propre à Opportunity Agent (S3 ou compatible) n’est ajouté au socle initial. Il pourra être réévalué uniquement si un besoin démontré de volume, de performance ou d’indépendance du stockage le justifie, après comparaison et validation séparées. Le mécanisme exact de transfert, les tailles maximales, les formats autorisés, la durée de vie des temporaires et les politiques de purge seront détaillés dans les contrats et workflows des étapes 3 et 4.

**Périmètre initial :** PostgreSQL pour les métadonnées et références ; espace local temporaire avec purge automatique pour les traitements nécessaires ; stockage durable des médias conservés dans EventLink après transfert autorisé via son API sécurisée.

### 17.24 Fournisseur initial de recherche Web externe — Brave Search API

**Décision validée le 13 décembre 2026 :** `Brave Search API` est retenu comme premier fournisseur externe de recherche Web pour la découverte de publications et d'opportunités. Il est intégré au travers d'un connecteur dédié du Connector Engine et d'une interface interne indépendante du fournisseur. Ce choix ne remplace pas le moteur spécialisé multi-sources d'Opportunity Agent : Search Planner prépare les requêtes, Source Manager décide des sources autorisées, Connector Engine exécute les recherches et le pipeline traite, normalise, vérifie, déduplique et classe les résultats.

#### 1. Périmètre d'utilisation

- Brave Search API sert à découvrir des pages Web et publications indexées ; il ne constitue ni le catalogue de référence, ni le moteur interne de recherche dans les opportunités déjà collectées.
- Les réponses du fournisseur sont converties vers le contrat commun des connecteurs, avec conservation de la requête, du fournisseur, de l'horodatage, de l'URL, du titre, des extraits disponibles et des métadonnées de provenance.
- Les résultats du moteur externe sont des pistes de découverte, pas des preuves suffisantes d'authenticité ou d'éligibilité. Les pages sources doivent être récupérées et examinées selon les règles d'accès et de gouvernance avant validation métier.
- Les filtres de langue, de pays et de fraîcheur ne sont utilisés que lorsqu'ils sont pris en charge et adaptés ; ils ne garantissent pas une couverture exhaustive.

#### 2. Architecture et indépendance

- Un adaptateur Brave dédié encapsule l'authentification, les paramètres, la pagination éventuelle, la normalisation des réponses, les erreurs, les délais et les limites de débit.
- Les composants métier ne dépendent pas du format natif Brave et n'appellent pas directement son API. Une interface fournisseur commune permettra d'ajouter ou de remplacer un fournisseur sans réécrire les workflows métier.
- Aucun second fournisseur payant n'est activé par défaut dans le premier périmètre. Tavily, Exa ou d'autres options pourront être évalués ultérieurement si les mesures démontrent un manque de couverture, de qualité ou de disponibilité.

#### 3. Couverture, coûts et gouvernance

- La couverture des sources africaines, notamment au Bénin et en Afrique francophone, doit être évaluée sur un corpus de requêtes représentatives avant de considérer le fournisseur adapté à la production.
- Les quotas, tarifs, crédits éventuels, limites de débit, conditions d'utilisation, règles de conservation et restrictions géographiques doivent être vérifiés dans la documentation et le compte fournisseur avant activation en production ; aucun coût ni quota n'est considéré comme contractuellement acquis par cette décision.
- Les budgets par tâche et par source s'appliquent. Les erreurs d'authentification, limites de débit, indisponibilités et résultats partiels doivent être distingués ; une défaillance du fournisseur ne doit jamais être interprétée comme une absence d'opportunités.
- Les règles de gouvernance des sources, d'accès autorisé, de minimisation, de traçabilité et de vérification des pages d'origine restent obligatoires.

#### 4. Validation avant production

#### 4.1 Benchmark de couverture avant production — décision 17.77

L'activation de Brave Search API en production est conditionnée à un benchmark documenté, exécuté sur un corpus représentatif et reproductible. Le choix du fournisseur initial ne vaut pas preuve de couverture suffisante.

- **Périmètre géographique :** inclure le Bénin, plusieurs pays d'Afrique francophone et les opportunités internationales explicitement accessibles aux candidats africains. Les pays et zones testés sont consignés dans le corpus.
- **Domaines d'opportunités :** couvrir au minimum les bourses, stages, formations, concours, financements, événements et opportunités professionnelles.
- **Langues :** tester des requêtes en français et en anglais, avec des formulations et variantes réalistes.
- **Corpus de référence :** conserver les requêtes, leur intention, la zone/langue/domaine visés, les sources pertinentes connues et les critères d'évaluation. Les résultats évalués sont datés afin de distinguer les problèmes de couverture des changements de disponibilité dans le temps.
- **Mesures :** évaluer la pertinence des résultats, la diversité des domaines et sources, la présence de sources locales/régionales, les doublons, les opportunités connues non retrouvées, la fraîcheur, la latence, les erreurs, les quotas et le coût par résultat exploitable.
- **Décision :** les seuils chiffrés d'acceptation sont établis après constitution du corpus et définition des cas d'usage ; ils ne sont pas inventés à l'avance. Si les résultats sont insuffisants, Brave n'est pas considéré comme adéquat à lui seul : des connecteurs spécialisés ou un fournisseur alternatif sont étudiés et comparés avant production.
- **Reproductibilité :** conserver la date, la version/API utilisée, les paramètres, les requêtes, les réponses autorisées à être conservées et les résultats de notation, dans le respect des conditions du fournisseur.

Le benchmark ne remplace ni l'examen des conditions d'utilisation, ni la gouvernance individuelle des sources, ni la vérification des pages d'origine par le pipeline d'ingestion.


Le benchmark défini en section 17.24.4.1 est obligatoire avant production : il couvre le Bénin, plusieurs pays d'Afrique francophone et les opportunités internationales accessibles aux candidats africains ; les bourses, stages, formations, concours, financements, événements et opportunités professionnelles ; des requêtes en français et en anglais. Il mesure la pertinence, la diversité des domaines et sources, la couverture locale/régionale, les doublons, les opportunités connues manquées, la fraîcheur, la latence, les erreurs, les quotas et le coût par résultat exploitable. Les seuils d'acceptation sont établis après constitution du corpus. Si Brave est insuffisant, des connecteurs spécialisés ou un fournisseur alternatif sont évalués avant production.

**Périmètre initial :** Brave Search API comme fournisseur externe initial derrière un adaptateur interchangeable ; pas de dépendance directe des composants métier à son API ; validation de la couverture africaine, des conditions contractuelles, des quotas et des coûts avant production.

### 17.25 Collecte des pages Web — HTTP d'abord, navigateur en repli

**Décision validée le 13 décembre 2026 :** la collecte des pages Web suit une stratégie hybride. `httpx` est utilisé en premier pour effectuer des requêtes HTTP et récupérer les réponses HTML ; `Playwright` est réservé aux pages dont le contenu utile ne peut pas être obtenu de façon suffisamment complète par cette voie et nécessite un navigateur avec exécution JavaScript. `Trafilatura`, validé en section 17.17, reste responsable de l'extraction du contenu principal et des métadonnées à partir du HTML récupéré. Ces composants ne remplacent pas le Source Manager ni les règles de gouvernance des sources.

#### 1. Chemin HTTP prioritaire

- Le connecteur utilise `httpx` pour les requêtes HTTP(S), avec délais d'attente explicites, limites de taille, contrôle des redirections, gestion des statuts, en-têtes appropriés et fermeture fiable des réponses/connexions.
- Les réponses HTML sont transmises à Trafilatura pour extraction et normalisation vers le contrat documentaire commun. Le HTML brut n'est conservé que si une nécessité de traçabilité ou de diagnostic le justifie et dans les limites de rétention applicables.
- Les réponses non HTML (PDF, documents et images) sont dirigées vers les extracteurs documentaires correspondants, notamment Docling selon les règles de la section 17.17 ; elles ne sont pas envoyées inutilement au navigateur.
- Les erreurs HTTP, pages bloquées, contenus vides ou extraction de faible qualité sont identifiés explicitement. Une réponse HTTP réussie ne signifie pas que le contenu métier est complet ou exploitable.

#### 2. Navigateur en repli contrôlé

- Playwright n'est déclenché que lorsqu'un diagnostic du chemin HTTP indique qu'un rendu JavaScript est nécessaire ou qu'un HTML statique ne contient pas le contenu utile attendu.
- Le navigateur fonctionne dans un worker isolé, avec limites de temps, mémoire, nombre de pages et taille de réponse ; les téléchargements, pop-ups, sous-ressources et ouvertures de nouvelles fenêtres sont contrôlés.
- La collecte navigateur respecte les mêmes règles d'autorisation, de minimisation, de sécurité réseau et de gouvernance que le chemin HTTP. L'exécution de JavaScript provenant d'un site externe est considérée comme non fiable et doit être isolée ; les accès aux réseaux privés, métadonnées cloud et ressources locales sont bloqués.
- Le HTML rendu est transmis au même processus d'extraction Trafilatura lorsque son format et sa qualité le permettent, afin de conserver un pipeline d'extraction cohérent.
- L'échec du navigateur, l'absence de contenu après rendu ou le refus d'accès sont enregistrés comme résultats partiels ou échecs explicites, et non comme absence d'opportunité.

#### 3. Sélection, budgets et mesure

- La stratégie HTTP-first évite de lancer un navigateur pour chaque URL et limite les coûts CPU/mémoire ; Playwright demeure un chemin de repli, pas un crawler général ni une méthode de contournement des restrictions d'accès.
- Les connecteurs appliquent les limites de débit, les délais, les quotas, les politiques de reprise et les règles propres à chaque source. Aucun mécanisme ne doit contourner une authentification, un paywall, un CAPTCHA ou une restriction d'accès.
- Les métriques distinguent au minimum le succès HTTP, le recours au navigateur, la réussite d'extraction, la complétude, les erreurs, le temps et les ressources consommées. Les seuils qui déclenchent le repli sont à calibrer sur des sites représentatifs.
- Les versions exactes de `httpx` et `Playwright`, le navigateur utilisé, la stratégie de déploiement des navigateurs et les profils de ressources seront verrouillés après tests de compatibilité avec la version Python retenue.

#### 4. Accès aux publications des réseaux sociaux — intégration par plateforme (décision 17.78)

Les réseaux sociaux constituent une famille de sources pertinente, mais aucune capacité d'accès uniforme n'est présumée. Facebook, Instagram, LinkedIn, X, TikTok et toute autre plateforme sont évalués séparément. La présence d'une page ou d'une publication accessible dans un navigateur ne constitue pas, à elle seule, une autorisation de collecte automatisée.

- **Connecteurs distincts :** chaque plateforme retenue possède un connecteur et une fiche de source propres dans le Source Registry. Aucun connecteur générique « réseaux sociaux » ne suppose que les mêmes opérations, champs, périodes de recherche, langues ou zones géographiques sont disponibles partout.
- **Méthodes admises :** API officielle, accès partenaire ou autre méthode explicitement autorisée par la plateforme. Les permissions, portées, capacités de recherche/lecture, quotas, coûts, limites géographiques, conditions de conservation et éventuelles restrictions de redistribution sont vérifiés pour la plateforme et l'usage précis envisagés.
- **Activation conditionnelle :** un connecteur n'est activé qu'après un examen documenté et une approbation de gouvernance (`APPROVED`) portant sur son périmètre réel. Les autorisations et capacités sont réévaluées lorsque l'API, les conditions, les permissions ou les quotas changent. Une capacité techniquement disponible ne vaut jamais autorisation juridique ou contractuelle.
- **Aucun contournement :** ne pas contourner les connexions, espaces privés, groupes fermés, paywalls, CAPTCHA, quotas, contrôles anti-automatisation ou autres restrictions ; ne pas utiliser les cookies, sessions ou identifiants personnels d'un utilisateur ; ne pas dépendre d'API non officielles ou de techniques non autorisées.
- **Sources indirectes :** une URL sociale découverte par Brave Search, un site officiel, un flux ou une autre source peut être conservée comme piste et référence. Sa récupération et son analyse restent soumises aux règles d'accès de la plateforme ; si le contenu ne peut pas être consulté légalement et techniquement, l'agent signale cette limite et ne prétend pas avoir vérifié la publication.
- **Vérification métier :** une publication sociale est une preuve de provenance, pas automatiquement une preuve suffisante d'authenticité, d'éligibilité ou d'actualité. Lorsque cela est possible et autorisé, l'agent recherche la page officielle de l'organisateur ou une source primaire complémentaire avant de valider l'opportunité.
- **Périmètre initial :** les connecteurs sociaux ne sont pas indispensables au fonctionnement de la première version. Ils sont ajoutés progressivement, plateforme par plateforme, seulement après évaluation de la valeur, de la couverture réelle, des autorisations, des coûts, des limites et de la qualité des résultats.

Ces connecteurs API spécialisés ne sont pas assimilés au scraping HTML générique ni à l'exécution Playwright. Lorsqu'ils utilisent HTTP, ils passent par le client HTTP commun et les budgets/limites du fournisseur, tout en respectant le contrat et les permissions propres à chaque plateforme.

#### 5. Politique d'accès par origine — robots.txt (décision 17.79)

Avant toute collecte automatisée d'une page Web, le connecteur applique la politique `robots.txt` de l'origine concernée, en complément obligatoire des conditions d'utilisation et de la gouvernance de la source. Cette politique est centralisée et s'applique aussi bien au chemin HTTPX qu'au navigateur Playwright.

- **Identification :** utiliser un `User-Agent` stable et descriptif, avec un identifiant de produit reconnaissable par les règles `robots.txt`. Les coordonnées de contact éventuelles ne seront ajoutées qu'après définition d'un canal de contact réel pour le projet.
- **Règles applicables :** récupérer et analyser `robots.txt` pour l'origine (schéma, hôte et port) de l'URL. Appliquer le groupe `User-agent` correspondant au collecteur et les règles `Allow`/`Disallow` les plus spécifiques conformément au RFC 9309. Une interdiction applicable bloque la collecte du chemin concerné.
- **Redirections :** si une URL redirige vers une autre origine, vérifier les règles de cette nouvelle origine avant de poursuivre la récupération. Une autorisation sur le domaine initial ne vaut pas pour la destination.
- **Fichier indisponible — réponse 4xx :** le RFC 9309 classe le fichier `robots.txt` comme indisponible ; cela ne constitue toutefois ni une approbation de la source ni une autorisation juridique ou contractuelle. La collecte reste conditionnée au statut `APPROVED`, aux conditions d'utilisation et aux autres restrictions applicables. Les réponses 401/403 de la page cible restent des refus d'accès et ne sont jamais contournées.
- **Fichier inaccessible — erreur 5xx ou erreur réseau :** traiter les règles comme inaccessibles et suspendre temporairement la collecte sur l'origine, de façon prudente, jusqu'à pouvoir vérifier les règles. Ne pas interpréter cette situation comme une absence d'opportunité.
- **Cache et actualisation :** mettre en cache le fichier et son état avec l'horodatage et l'origine concernés ; lorsqu'il est accessible, ne pas utiliser une copie en cache datant de plus de 24 heures sans la revalider. Si l'origine est inaccessible, le comportement suit les dispositions du RFC 9309 relatives aux copies en cache et la politique prudente de suspension ci-dessus.
- **Limites de charge :** appliquer en plus les quotas, fréquences et limites de concurrence définis par source et par origine. Respecter `Retry-After` et les refus/limites explicites ; ne pas multiplier les tentatives immédiates. Aucun délai ou quota numérique global n'est fixé sans mesure.
- **Aucune échappatoire :** une URL interdite par `robots.txt` ne peut pas être récupérée par Playwright, par un autre User-Agent, par un fournisseur de repli ou par une méthode indirecte. Les règles `robots.txt` ne sont pas une restriction à contourner.
- **Traçabilité :** enregistrer l'origine, l'horodatage de vérification, la version/empreinte du fichier si conservée, le groupe et la règle appliqués, la décision (autorisé, interdit ou suspendu) et le motif, sans stocker inutilement de données personnelles.

`robots.txt` est un protocole de règles destinées aux robots d'exploration, pas un mécanisme d'authentification ni une autorisation de traitement. Une règle `Allow` ou un fichier absent ne remplace jamais l'examen contractuel, légal et métier préalable à l'activation d'une source.

#### 6. Revalidation HTTP conditionnelle des pages — décision 17.80

Pour les ressources HTTP(S) dont le serveur fournit des validateurs, le connecteur réutilise les mécanismes standards de requête conditionnelle afin d'éviter de télécharger et retraiter une représentation inchangée. Cette optimisation est appliquée par ressource et reste subordonnée aux règles de cache HTTP, à la gouvernance de la source et aux contraintes de confidentialité.

- **ETag en priorité :** conserver le validateur `ETag` reçu lorsqu'il peut être stocké selon les directives applicables ; lors d'une prochaine requête GET, envoyer `If-None-Match`. Les validateurs faibles restent utilisables pour la validation de cache GET selon la sémantique HTTP.
- **Last-Modified en complément :** lorsque le serveur fournit `Last-Modified`, conserver cette valeur et utiliser `If-Modified-Since` si aucun `ETag` utilisable n'est disponible. Si les deux validateurs sont envoyés, respecter la priorité normative de `If-None-Match` côté serveur ; l'application ne doit pas interpréter `Last-Modified` comme prioritaire sur un ETag.
- **Réponse `304 Not Modified` :** ne pas retraiter le corps, qui n'est normalement pas renvoyé. Réutiliser uniquement la représentation locale correspondante lorsqu'elle existe et que les règles de cache autorisent sa réutilisation ; actualiser les métadonnées de validation et la date de vérification. Si aucune représentation locale valide n'existe, effectuer une récupération complète plutôt que de considérer la ressource comme disponible.
- **Réponse `200 OK` :** traiter la nouvelle représentation selon le pipeline normal, actualiser les validateurs et directives de cache, puis calculer ou comparer l'empreinte du contenu extrait. Si la représentation HTTP a changé mais que le contenu métier extrait reste identique, éviter de relancer inutilement l'analyse IA ; conserver toutefois la nouvelle date de vérification et les métadonnées de provenance pertinentes.
- **Absence de validateurs :** effectuer une récupération normale et utiliser l'empreinte du contenu extrait pour repérer les répétitions. Ne jamais supposer qu'une ressource est inchangée simplement parce qu'aucun validateur n'est fourni.
- **Directives de cache :** respecter notamment `Cache-Control: no-store` (ne pas conserver la réponse) et `no-cache` (ne pas réutiliser une réponse stockée sans revalidation). Appliquer aussi les directives pertinentes `private`, `max-age` et `Vary` ; la clé de réutilisation doit distinguer les représentations variant selon les en-têtes de requête. `Vary: *` exclut la réutilisation ordinaire de la représentation mise en cache.
- **Stockage :** utiliser PostgreSQL pour les validateurs, métadonnées de cache et références vers les représentations réutilisables lorsque leur conservation est permise ; aucun Redis n'est ajouté. Le corps complet n'est conservé que si les règles de stockage, la finalité et la rétention l'autorisent. Les cookies, identifiants de session et données personnelles ne deviennent pas des clés de cache.
- **Échecs et changements :** un timeout, un refus d'accès ou une erreur de revalidation ne signifie ni que la ressource a disparu ni que l'opportunité est expirée. Conserver un état explicite d'échec/indisponibilité et appliquer les reprises bornées déjà validées. Les validateurs sont propres à la ressource et à sa représentation ; ils ne sont pas réutilisés arbitrairement entre URL ou origines.
- **Périmètre :** la revalidation conditionnelle vise d'abord les ressources HTTP(S) récupérées directement par HTTPX. Une page obtenue via Playwright suit le cycle de vie du navigateur et ne reçoit pas automatiquement des validateurs HTTP issus d'une représentation différente.

Les tests de compatibilité doivent couvrir `ETag` fort/faible, `Last-Modified`, coexistence et priorité des validateurs, réponses 304/200/4xx/5xx, absence de représentation locale, directives de cache, `Vary`, changement de contenu brut sans changement du texte extrait, absence de validateurs et serveurs ignorant les conditions. Les versions, clés de cache, règles de conservation et paramètres restent à verrouiller à l'étape 5.

#### 7. Limitation coordonnée de la charge par origine Web — décision 17.81

Les requêtes automatisées adressées aux sites Web sont régulées de façon partagée par origine, indépendamment du connecteur ou du worker qui les exécute. Cette politique complète les quotas propres aux fournisseurs de la section 17.38 : les plafonds contractuels d'un fournisseur et la charge imposée à une origine Web sont des dimensions distinctes, qui peuvent s'appliquer simultanément.

- **Clé d'origine :** utiliser une clé normalisée `(schéma, hôte, port effectif)` — par exemple `https://example.org:443`. Les noms d'hôte sont normalisés sans distinguer la casse ; les ports par défaut sont explicites dans la clé normalisée. Une redirection vers une autre origine déclenche une nouvelle vérification et une nouvelle réservation pour cette destination, conformément à la section 17.25.5.
- **Limites indépendantes :** configurer séparément (a) le nombre maximal de requêtes simultanées, (b) l'intervalle minimal entre les départs de requêtes et (c) le plafond de requêtes sur une fenêtre temporelle. Ces contrôles peuvent être complétés par une suspension temporaire de l'origine et par les contraintes déclarées par la source. Les valeurs sont propres à l'origine et ne sont pas fixées arbitrairement à ce stade.
- **Coordination PostgreSQL :** conserver les paramètres actifs, les compteurs de fenêtres, les dates du prochain départ autorisé et les réservations de concurrence dans PostgreSQL. L'acquisition d'une réservation est atomique et transactionnelle pour empêcher plusieurs workers de consommer simultanément la même capacité. Les transactions SQL restent courtes : aucun verrou ni transaction de base ne doit être conservé pendant l'attente réseau.
- **Réservations temporaires :** une réservation de concurrence est associée à une requête et possède une échéance/lease. Elle est libérée à la fin de la requête, en cas d'échec ou de timeout ; si le processus disparaît, son expiration permet de récupérer la capacité. Les réservations et compteurs doivent être idempotents et protégés contre les doubles libérations ou doubles consommations lors des reprises.
- **Différé sans worker immobilisé :** lorsque l'intervalle minimal ou la fenêtre de quota n'est pas encore disponible, calculer la prochaine date d'exécution et différer la tâche via le mécanisme déjà retenu (Dramatiq/Orchestrator). Ne pas garder un worker occupé en attente et ne pas produire de boucle de tentatives immédiates.
- **Convergence des clients :** HTTPX et Playwright utilisent la même politique d'origine. Pour Playwright, les navigations et sous-ressources autorisées doivent être contrôlées via l'interception réseau et les réservations correspondantes ; toute requête impossible à réguler doit être bloquée ou désactivée, et ne doit pas échapper à la politique commune. Les appels de recherche Brave restent soumis aux quotas Brave en plus des règles de débit applicables à toute origine consultée.
- **Réponses de limitation :** respecter `Retry-After` lorsqu'il est fourni et interprétable, notamment pour les réponses 429 et les refus temporaires applicables. Un 429 entraîne un ralentissement ou un différé de l'origine concernée ; un 403 ou un refus explicite d'accès reste bloquant et ne déclenche aucune méthode de contournement. Les réponses 5xx suivent les reprises bornées déjà validées.
- **Directives des sources :** prendre en compte les limites explicites indiquées par l'éditeur et les conditions de la source. `Crawl-delay` n'est pas une directive standard définie par le RFC 9309 ; il peut néanmoins être appliqué lorsqu'il est explicitement demandé par la source ou prévu par ses conditions, après interprétation documentée.
- **Mesure et réglage :** observer le nombre de requêtes, la concurrence en cours, les attentes, les réservations expirées, les réponses 429/403/5xx, les durées et les suspensions par origine. Définir les paramètres après essais représentatifs, en tenant compte des limites publiées et de la capacité réelle de chaque site.
- **Séparation des politiques :** les quotas et budgets de fournisseur de la section 17.38 restent distincts des limites par origine Web. Une requête doit obtenir les autorisations et réservations requises de chaque politique pertinente avant son départ.

Aucun Redis ni service de limitation de débit supplémentaire n'est ajouté au socle initial. Les algorithmes de fenêtre, les paramètres par origine, la durée des leases, les règles de réservation navigateur et les seuils d'observation seront définis et testés à l'étape 5.

**Périmètre initial :** `httpx` pour la collecte HTTP(S) prioritaire ; `Playwright` pour le rendu JavaScript en repli uniquement ; Trafilatura pour l'extraction du HTML obtenu. Les seuils de repli, versions, délais, limites et ressources sont à tester et formaliser avant production.

### 17.26 Gestion du cache — aucun service dédié au démarrage

**Décision validée le 13 décembre 2026 :** la première version ne déploie pas Redis ni un autre service de cache dédié. PostgreSQL reste la source de vérité et le stockage partagé entre l’API et les workers. Avant d’ajouter une couche de cache, le système privilégie des requêtes SQL efficaces, des index adaptés et les mécanismes de cache HTTP disponibles auprès des sources.

#### 1. Cache local limité

- Un cache en mémoire au niveau d’un processus peut être utilisé pour des données non sensibles, non critiques et recalculables, lorsque cela évite des traitements répétitifs.
- Ce cache doit être borné en taille et en durée de vie, et ne doit pas être requis pour garantir la cohérence métier, la sécurité, l’idempotence ou la disponibilité des données.
- Il n’est pas partagé entre FastAPI et les workers ; aucune hypothèse de cohérence globale ne doit reposer sur lui. Les données dont la fraîcheur est importante doivent être relues depuis leur source faisant autorité.

#### 2. Évolution conditionnée par les mesures

- Une table de cache PostgreSQL ou Redis pourra être évaluée ultérieurement si un besoin partagé apparaît ; le choix dépendra du volume, de la fréquence d’accès, de la durée de vie, des besoins d’invalidation et du coût opérationnel.
- Redis ne sera introduit que si des mesures démontrent un bénéfice réel, par exemple une charge élevée de requêtes répétées ou un besoin de cache éphémère partagé à faible latence entre plusieurs processus.
- Les mesures minimales comprennent la latence, le taux de répétition des requêtes, la charge et les temps de requête PostgreSQL, le taux de succès du cache, les coûts des appels externes et les erreurs d’invalidation.
- Aucune donnée métier ne peut avoir pour seule copie une entrée de cache. Toute donnée persistante et toute transition d’état restent gérées par PostgreSQL.

**Périmètre initial :** aucun Redis ni cache partagé dédié ; optimisation PostgreSQL en priorité et cache mémoire local facultatif, borné et temporaire pour des données non critiques. Toute évolution est conditionnée à des mesures documentées.

### 17.27 Authentification entre EventLink et Opportunity Agent

**Décision validée le 13 décembre 2026 :** les deux services utilisent des mécanismes d’authentification service-à-service distincts selon le type d’échange : jetons de service pour les appels API REST entrants et signatures HMAC-SHA256 pour authentifier les webhooks. Les échanges interservices restent exclusivement sur HTTPS/TLS hors environnement local de développement explicitement isolé. Aucun serveur OAuth2 ou fournisseur d'identité supplémentaire n'est ajouté au socle initial.

#### 1. Appels API REST — jetons de service

- Le client présente un jeton de service opaque dans l’en-tête HTTP `Authorization: Bearer <token>`. Le jeton ne doit jamais être transmis dans une URL, un paramètre de requête, un contenu métier ou un journal.
- Les jetons sont propres à l'environnement et à l'identité du service appelant. Ils donnent uniquement accès aux opérations nécessaires ; l'authentification ne remplace pas l'autorisation au niveau de chaque opération.
- Les secrets sont générés avec un niveau d'aléa cryptographique approprié, conservés uniquement côté serveur dans une configuration sécurisée ou un gestionnaire de secrets, et peuvent être révoqués et renouvelés.
- Les environnements de développement, de test et de production utilisent des secrets différents. Les valeurs réelles ne sont jamais versionnées dans Git, intégrées au client navigateur ou imprimées dans les logs.

#### 2. Webhooks — signature HMAC-SHA256

- L'émetteur calcule une signature HMAC-SHA256 à partir d'une représentation canonique convenue qui inclut au minimum l'horodatage, l'identifiant unique de l'événement et les octets exacts du corps transmis.
- Le récepteur recalcule la signature sur les données reçues et compare les valeurs avec une comparaison en temps constant. Les noms d'en-têtes, l'encodage, le format de signature et la représentation canonique exacte seront définis dans le contrat d'événement de l'étape 4.
- Le récepteur vérifie également que l'horodatage appartient à une fenêtre de fraîcheur acceptée et que l'identifiant d'événement n'a pas déjà été traité. L'identifiant et l'état de traitement sont conservés de manière durable afin de bloquer les rejeux et d'assurer l'idempotence.
- Les clés HMAC sont secrètes, distinctes par environnement et renouvelables. Une transition de clé peut accepter temporairement une clé précédente identifiée explicitement, puis la retirer à la fin de la période de rotation.

#### 3. Gestion et limites

- Les secrets de service et les clés HMAC ne sont jamais stockés dans le dépôt, les fichiers de logs, les messages applicatifs ou les réponses API.
- Les erreurs d'authentification et de signature sont rejetées sans divulguer d'information permettant de tester ou d'extraire un secret. Les journaux conservent seulement les éléments de diagnostic non sensibles nécessaires.
- OAuth2 n'est pas retenu pour le socle initial : pour les deux services contrôlés, des identifiants techniques dédiés et à portée limitée répondent au besoin sans ajouter un serveur d'autorisation. Ce choix sera réévalué si l'écosystème accueille plusieurs clients tiers, une fédération d'identités ou des besoins de délégation plus complexes.
- Les tests couvriront les jetons absents, invalides, expirés ou révoqués ; les signatures valides et altérées ; les horodatages trop anciens ou futurs ; les identifiants d'événement rejoués ; la rotation de clés ; les permissions insuffisantes ; et l'absence de fuite de secrets dans les journaux.

**Périmètre initial :** jetons de service opaques en Bearer pour l'API REST et signatures HMAC-SHA256 pour les webhooks, sur HTTPS/TLS. Les durées de vie, formats d'en-têtes, règles précises de canonicalisation, fenêtre de fraîcheur, stockage des empreintes/identifiants, rotation et révocation seront détaillés à l'étape 4.

### 17.28 Observabilité et monitoring — logs JSON, Prometheus et historique PostgreSQL

**Décision validée le 13 décembre 2026 :** l'observabilité initiale repose sur trois mécanismes complémentaires. Les événements techniques sont émis sous forme de logs structurés JSON ; les métriques sont instrumentées dans l'application avec `prometheus-client` et collectées par Prometheus ; PostgreSQL conserve l'historique durable des tâches et de leurs états. Ces mécanismes ne sont pas interchangeables : les logs expliquent les événements, les métriques mesurent le comportement agrégé et PostgreSQL conserve l'état opérationnel et la filiation des jobs.

#### 1. Logs structurés JSON

- Les composants émettent des événements de journalisation structurés, de préférence un objet JSON par événement, avec horodatage, niveau, nom du composant, environnement, nom d'événement et identifiants de corrélation pertinents (`request_id`, `job_id`, `run_id`, `source_id` ou `event_id` selon le contexte).
- Les logs facilitent le diagnostic des erreurs, des reprises, des refus d'accès, des réponses partielles, des appels externes et des transitions opérationnelles ; ils ne sont pas la source de vérité des états métier.
- Les secrets, jetons, clés, cookies, données personnelles directes, critères privés complets et contenus documentaires intégraux ne doivent pas être journalisés. Les valeurs sensibles sont exclues ou expurgées avant émission.
- Le format de sortie, les niveaux, la destination (sortie standard et collecte par l'environnement de déploiement, ou autre), la rotation, la rétention et les règles d'accès aux journaux restent à définir selon l'environnement cible.

#### 2. Métriques — Prometheus

- Les composants instrumentent les métriques avec la bibliothèque Python `prometheus-client` et exposent un endpoint de métriques réservé à la collecte interne et protégé selon le réseau et l'environnement de déploiement.
- Prometheus collecte ces métriques pour suivre notamment les requêtes API, latences, erreurs, durées et états des jobs, délais d'attente des files, résultats des connecteurs, taux de recours au navigateur, extractions réussies, appels et erreurs des fournisseurs IA, consommation de tokens et coûts estimés lorsque disponibles.
- Les métriques utilisent des dimensions contrôlées et à faible cardinalité. Les URL complètes, identifiants utilisateurs, contenus, jetons et valeurs arbitrairement variables ne doivent pas devenir des labels Prometheus.
- Les seuils d'alerte, règles d'enregistrement, durée de rétention et modalités d'accès à Prometheus seront déterminés lors de la préparation du déploiement ; la collecte des métriques ne remplace pas les traces détaillées d'un job.

#### 3. Historique durable — PostgreSQL

- PostgreSQL reste le référentiel durable des tâches : identifiant, type, déclencheur, état courant, dates clés, tentatives, erreurs catégorisées, liens de dépendance et références de corrélation nécessaires.
- Les transitions d'état importantes et les résultats métier nécessaires à la reprise, à la réconciliation et à l'audit sont persistés dans la base. Une tâche ne doit pas être considérée comme réussie uniquement parce qu'un log ou une métrique indique la fin d'un worker.
- Les données personnelles et les détails sensibles sont minimisés ; la durée de conservation de l'historique, les règles de purge et les droits d'accès seront alignés sur la politique de rétention du projet.

#### 4. Périmètre d'infrastructure initial

- `prometheus-client` est la bibliothèque d'instrumentation dans l'application et Prometheus est le collecteur de métriques.
- Grafana, Loki et Elasticsearch ne sont pas ajoutés par défaut à la première version. Ils pourront être étudiés plus tard si les besoins de visualisation, d'agrégation des logs, de recherche ou d'exploitation justifient leur coût.
- Les tableaux de bord et alertes prioritaires devront couvrir la disponibilité de l'API, les files et workers, les tâches bloquées ou échouées, les erreurs et quotas des sources, les coûts des appels IA, les retards de synchronisation EventLink et la fraîcheur du catalogue.

**Périmètre initial :** logs structurés JSON avec données sensibles expurgées ; métriques via `prometheus-client` collectées par Prometheus ; historique durable des jobs et états dans PostgreSQL. Pas de déploiement initial obligatoire de Grafana, Loki ou Elasticsearch. Les métriques détaillées, règles d'alerte, destination et rétention des logs, rétention Prometheus et politique de purge PostgreSQL seront formalisées avant production.

### 17.29 Conteneurisation et déploiement initial — Docker et Docker Compose

**Décision validée le 13 décembre 2026 :** Docker est retenu pour construire et exécuter les images de l'application, et Docker Compose pour définir et démarrer l'environnement multi-conteneurs de la première version. Cette solution vise un environnement reproductible sur le poste de développement et sur un premier serveur, sans introduire de plateforme d'orchestration distribuée. Kubernetes n'est pas retenu dans le périmètre initial.

#### 1. Services de l'environnement

- L'image applicative Opportunity Agent est construite une fois et réutilisée avec des commandes différentes pour le serveur FastAPI, les workers Dramatiq et le processus Scheduler APScheduler.
- Le déploiement Compose relie les composants applicatifs à PostgreSQL et RabbitMQ, et ajoute Prometheus pour la collecte des métriques. Les services sont isolés dans le réseau Compose et n'exposent à l'hôte que les ports nécessaires aux usages de développement ou d'exploitation autorisés.
- Un seul processus APScheduler actif est démarré dans l'environnement initial. Il ne doit pas être lancé simultanément par plusieurs réplicas de l'image applicative.
- Les services dépendants déclarent des contrôles de santé adaptés. L'ordre de démarrage tient compte de la disponibilité réelle des dépendances, sans supposer qu'un conteneur simplement démarré est déjà prêt à recevoir du trafic.

#### 2. Données, configuration et secrets

- PostgreSQL et RabbitMQ utilisent des volumes persistants afin que les données et files nécessaires survivent au remplacement ou au redémarrage des conteneurs. Les politiques de sauvegarde et de restauration restent distinctes des volumes et seront définies avant production.
- Les configurations sont injectées au runtime par environnement. Un fichier modèle tel que `.env.example` peut documenter les variables attendues, mais aucun secret réel, jeton, mot de passe ou clé HMAC ne doit être ajouté au dépôt.
- Les fichiers de développement et de production, les profils Compose, les règles de ports, les ressources CPU/mémoire, les politiques de redémarrage, la journalisation et la mise à jour des images seront précisés lors de la conception de l'arborescence et du déploiement.
- Les images de base et dépendances seront versionnées et verrouillées de manière reproductible ; les images applicatives ne doivent pas embarquer de secrets. L'exécution avec un utilisateur non privilégié sera privilégiée lorsque la compatibilité des composants le permet.

#### 3. Limites du choix initial

- Docker Compose orchestre l'environnement d'un hôte et ne constitue pas à lui seul une stratégie de haute disponibilité multi-nœuds.
- Kubernetes n'est pas ajouté au démarrage. Une migration vers une orchestration plus avancée ne sera envisagée que si les besoins de disponibilité, de montée en charge, de déploiement multi-nœuds ou d'exploitation le justifient.
- Les contrôles de santé, redémarrages et dépendances ne remplacent pas les mécanismes applicatifs d'idempotence, de reprise, de réconciliation et de sauvegarde.

**Périmètre initial :** Docker et Docker Compose ; une image applicative réutilisée par l'API, les workers et l'unique Scheduler ; PostgreSQL, RabbitMQ et Prometheus comme services d'infrastructure ; volumes persistants pour les données ; configuration par environnement et aucun secret versionné. Kubernetes est exclu du socle initial. Les versions, fichiers Compose, profils, limites de ressources, sauvegardes et critères de préparation à la production seront verrouillés et testés ultérieurement.

### 17.30 Gestion du projet et des dépendances Python — uv

**Décision validée le 13 décembre 2026 :** `uv` est retenu comme gestionnaire du projet Python, de l'environnement virtuel et des dépendances. Il centralise la déclaration du projet et la résolution reproductible des paquets, sans imposer une série de commandes manuelles distinctes entre `pip`, `venv` et plusieurs fichiers de dépendances.

#### 1. Fichiers de référence

- `pyproject.toml` déclare les métadonnées du projet, les dépendances directes et, lorsque cela sera pertinent, les groupes de dépendances de développement et les configurations des outils.
- `uv.lock` est généré et maintenu par uv, puis versionné dans Git. Il conserve la résolution précise des dépendances et leurs informations nécessaires à une installation reproductible sur les plateformes prises en charge.
- `.python-version` indique la version corrective de référence Python 3.14.11 ; `pyproject.toml` déclare la plage supportée `>=3.14,<3.15`. Les versions locales, CI et production doivent respecter ces contraintes, sous réserve de la validation de compatibilité du socle à l’étape 5.
- `.venv/` contient l'environnement virtuel local et doit être ignoré par Git. Il est recréé à partir des fichiers de configuration et de verrouillage plutôt que partagé entre machines.

#### 2. Règles d'utilisation

- Les dépendances applicatives directes sont déclarées dans `pyproject.toml`, et non ajoutées uniquement par des commandes d'installation locales non consignées.
- Les modifications de dépendances passent par uv afin de maintenir `pyproject.toml` et `uv.lock` cohérents. Les changements de verrouillage sont relus et testés avant intégration.
- Les environnements de développement, de test et de production doivent être synchronisés à partir des mêmes déclarations et du fichier de verrouillage, avec les groupes ou extras explicitement choisis pour chaque contexte.
- Les installations reproductibles en CI et dans les images Docker utilisent le fichier de verrouillage et un mode qui refuse sa modification implicite ; les mises à jour sont réalisées volontairement et contrôlées.
- Les commandes exactes, groupes de dépendances, extras optionnels (notamment pour les dépendances lourdes comme Docling, Playwright ou les outils de test) et intégration Docker seront détaillés lors de l'étape 5 et vérifiés dans l'environnement cible.

#### 3. Version Python et reproductibilité

- La décision 17.63 fixe la ligne minimale 3.14 et la version corrective de référence 3.14.11. La matrice de compatibilité couvrant FastAPI, SQLAlchemy, Alembic, Psycopg, Dramatiq, APScheduler, LiteLLM, Docling, Playwright, les bibliothèques de recherche et les modèles locaux reste obligatoire à l’étape 5 avant le gel de toutes les versions.
- La version de uv elle-même sera fixée dans la documentation d'environnement ou l'image de développement afin de réduire les différences d'exécution entre machines et CI.
- Le fichier `.python-version`, le verrouillage `uv.lock` et la configuration Docker devront être cohérents ; un environnement ne doit pas installer silencieusement une version de Python ou des dépendances différente de celle déclarée.

**Périmètre initial :** `uv` pour gérer le projet, les dépendances et `.venv/` ; `pyproject.toml` comme déclaration centrale avec `requires-python = ">=3.14,<3.15"` ; `uv.lock` versionné ; `.python-version` épinglé sur `3.14.11` ; `.venv/` ignoré par Git. Les fichiers ne sont pas créés pendant l’étape 2 : ils seront ajoutés à l’étape 5 après validation de la matrice des dépendances, des groupes/extras et des plateformes.

---


### 17.31 Tests automatisés — pytest et extensions ciblées

**Décision validée le 13 décembre 2026 :** `pytest` est retenu comme socle de tests automatisés du projet Python. Les tests seront organisés par niveau et par composant, avec des fixtures et des environnements contrôlés afin de rendre les résultats reproductibles.

#### 1. Outils retenus

- `pytest` constitue le runner principal pour les tests unitaires, les tests de composants et les tests d’intégration.
- `pytest-cov` mesure la couverture du code ; les seuils minimaux seront définis à partir des modules critiques et de la maturité du projet.
- `pytest-asyncio` est ajouté pour les tests des fonctions, clients et routes asynchrones qui le nécessitent ; son mode de fonctionnement sera configuré explicitement.
- Les tests de contrat vérifient les schémas, authentifications, signatures, identifiants, règles d’idempotence et comportements d’erreur des échanges avec EventLink. Ils seront réalisés avec pytest et des outils de test HTTP adaptés, sans imposer un framework de contrat supplémentaire à ce stade.

#### 2. Périmètre de validation

- Tests unitaires des règles métier, transformations, validations Pydantic, scores, déduplication et transitions d’état.
- Tests d’intégration avec PostgreSQL et RabbitMQ pour les composants qui dépendent réellement de ces services ; les doubles de test ne remplacent pas les validations sur les services réels.
- Tests API et contrats des échanges REST et webhooks avec EventLink, incluant erreurs, authentification, rejeu, idempotence et compatibilité des versions de schéma.
- Tests des workers Dramatiq, reprises, délais, annulations, Scheduler, connecteurs, extraction documentaire, orchestration IA et synchronisation.
- Tests de sécurité et de robustesse ciblés : entrées invalides, contenus externes non fiables, limites de ressources, absence de fuite de secrets et gestion des permissions.

#### 3. Exécution et règles

- Les tests rapides et unitaires doivent pouvoir être exécutés localement et en CI ; les tests d’intégration utilisent des services isolés et configurés explicitement.
- Les données de test sont synthétiques ou anonymisées ; aucun secret ni jeu de données personnel réel n’est versionné.
- Les tests ne doivent pas dépendre de fournisseurs payants ou de services externes instables : les appels externes sont simulés pour les tests déterministes, puis validés séparément par des tests d’intégration contrôlés.
- Les tests critiques sont exécutés avant intégration ; les tests plus lourds peuvent être regroupés dans des étapes CI distinctes. Les durées, matrices, seuils de couverture et règles de blocage seront définis lors de l’étape 5 et de la mise en place de la CI.

**Périmètre initial :** `pytest` comme runner, `pytest-cov` pour la couverture et `pytest-asyncio` lorsque nécessaire ; tests unitaires, d’intégration et de contrats, avec PostgreSQL et RabbitMQ réels dans les suites d’intégration concernées. Les versions, fixtures, configuration, matrices CI et seuils seront fixés et testés lors de la construction de l’environnement.


### 17.32 Intégration continue — GitHub Actions

**Décision validée le 13 décembre 2026 :** GitHub Actions est retenu comme solution initiale d’intégration continue (CI) pour automatiser les contrôles du dépôt à chaque modification pertinente. Le périmètre initial vérifie le code et les artefacts ; il ne déclenche pas de déploiement automatique en production.

#### 1. Déclenchement et pipeline initial

- Les workflows s’exécutent sur les pull requests et les mises à jour des branches de travail ciblées ; les déclencheurs exacts et les règles de branche seront définis dans la configuration du dépôt.
- Le pipeline installe la version Python déclarée et synchronise les dépendances à partir de `uv.lock`, en refusant toute modification implicite du verrouillage.
- Ruff est utilisé pour les contrôles de lint et de formatage ; les règles et la commande de référence seront centralisées dans `pyproject.toml`.
- `pytest` exécute les tests pertinents ; `pytest-cov` produit les mesures de couverture et les rapports utiles à la CI.
- Les suites d’intégration qui le nécessitent démarrent des services PostgreSQL et RabbitMQ isolés, puis vérifient migrations, accès aux données, files et traitements concernés.
- La construction de l’image Docker est vérifiée dans le pipeline afin de détecter les erreurs de dépendances ou de packaging avant intégration.

#### 2. Secrets et permissions

- Les secrets nécessaires aux contrôles sont stockés dans les mécanismes sécurisés du dépôt ou de l’environnement GitHub et ne sont jamais écrits dans le code, les fichiers de configuration versionnés ou les journaux.
- Les permissions des `GITHUB_TOKEN` et des workflows suivent le principe du moindre privilège ; les actions tierces et versions utilisées sont limitées et révisées.
- Les tests ordinaires ne requièrent pas de clés de fournisseurs IA ou de recherche payants : les appels externes sont simulés. Les tests réels de fournisseurs, lorsqu’ils sont nécessaires, utilisent un processus séparé, contrôlé et explicitement autorisé.

#### 3. Portée et limites initiales

- La CI fournit un signal reproductible sur la qualité, les tests, les migrations et la construction de l’image ; elle ne remplace ni les tests manuels ciblés, ni les validations de sécurité et de charge avant production.
- Aucun déploiement automatique en production n’est activé par cette décision. La livraison et le déploiement feront l’objet d’une décision séparée après définition des environnements, sauvegardes, approbations, stratégie de retour arrière et contrôles préproduction.
- Les matrices Python/OS, caches de dépendances, règles de branche, rapports, seuils de couverture, versions des actions et critères de blocage seront définis lors de l’étape 5 et testés dans le dépôt.

**Périmètre initial :** GitHub Actions pour la CI ; installation reproductible via uv ; Ruff pour lint/format ; pytest et pytest-cov ; services PostgreSQL/RabbitMQ pour les suites d’intégration concernées ; construction de l’image Docker ; secrets et permissions à privilèges minimaux. Aucun déploiement automatique en production n’est inclus.


### 17.33 Vérification statique des types — Pyright

**Décision validée le 13 décembre 2026 :** Pyright est retenu comme vérificateur statique des types Python. Il complète Ruff, qui couvre notamment le lint et le formatage, ainsi que pytest, qui vérifie le comportement du programme à l’exécution. Pyright ne remplace ni les tests ni les validations d’intégration.

#### 1. Utilisation

- Pyright analyse les annotations, les types inférés, les appels de fonctions, les valeurs de retour et les utilisations potentiellement incompatibles ou absentes.
- Sa configuration est centralisée dans `pyproject.toml` afin que les exécutions locales et la CI appliquent les mêmes règles.
- Les répertoires de code applicatif sont ciblés explicitement ; les environnements virtuels, artefacts générés, dépendances tierces et sorties de build ne sont pas analysés comme du code du projet.
- Les annotations sont ajoutées ou corrigées au fil du développement. Les contournements (`Any`, exclusions ou suppressions d’erreurs) doivent rester justifiés et limités, plutôt que masquer systématiquement les problèmes.

#### 2. Adoption progressive du mode strict

- Le mode strict est activé en priorité sur les modules métier et les composants nouveaux ou réécrits, où les contrats et responsabilités sont maîtrisés.
- L’application est ensuite étendue progressivement aux connecteurs, à l’API, aux workers et aux intégrations, en tenant compte des bibliothèques externes et de la qualité de leurs annotations.
- Les exclusions temporaires sont documentées, limitées à des chemins ou règles précis et réévaluées ; elles ne doivent pas devenir une désactivation générale de l’analyse.
- Le niveau exact, les chemins inclus, les règles d’ignorance et les seuils de blocage seront définis lors de l’étape 5, puis ajustés à partir des résultats réels.

#### 3. Intégration dans la CI

- Pyright est exécuté dans GitHub Actions avec la version et la configuration du projet.
- Les erreurs de type dans les périmètres soumis au contrôle bloquent la validation CI selon les règles qui seront définies à l’étape 5.
- Les nouveaux modules métier doivent respecter le niveau strict applicable dès leur intégration ; l’élargissement aux composants existants se fait par lots contrôlés.

**Périmètre initial :** Pyright pour l’analyse statique des types Python, configuration centralisée dans `pyproject.toml`, vérification dans GitHub Actions et adoption progressive du mode strict en commençant par les modules métier. Versions, chemins, règles et politique de blocage seront fixés et testés à l’étape 5.


### 17.34 Gestion de la configuration — Pydantic Settings

**Décision validée le 13 décembre 2026 :** Pydantic Settings est retenu pour charger, typer et valider la configuration de l’application Python. Il complète les modèles Pydantic utilisés dans les contrats et validations de données, mais distingue explicitement les paramètres d’exécution de ces données métier.

#### 1. Source et validation des paramètres

- Les paramètres applicatifs sont regroupés dans des classes de configuration dédiées, avec types, valeurs par défaut explicites lorsque cela est sûr, contraintes et descriptions utiles.
- Les valeurs sont chargées depuis les variables d’environnement ; un fichier `.env` peut être utilisé en développement local uniquement.
- Le fichier `.env` et tout fichier contenant des secrets sont exclus de Git. Seul un fichier d’exemple sans valeur secrète réelle peut documenter les noms des variables attendues.
- Les paramètres obligatoires ou invalides provoquent une erreur explicite au démarrage, plutôt qu’un fonctionnement partiel ou une valeur implicite dangereuse.
- Les composants reçoivent leur configuration par injection ou construction explicite ; ils ne lisent pas arbitrairement l’environnement à différents endroits du code.

#### 2. Séparation des environnements et des secrets

- Les environnements développement, test et production partagent un schéma de configuration cohérent, mais disposent de valeurs et de secrets distincts.
- Les valeurs non sensibles peuvent être documentées avec des exemples sûrs ; les mots de passe, jetons, clés API et clés de signature sont fournis par le mécanisme de secrets de l’environnement d’exécution.
- Les journaux, exceptions et diagnostics ne doivent jamais afficher les valeurs sensibles. Les tests vérifient notamment l’absence de secrets dans les sorties et rapports.
- Les paramètres de test doivent permettre des services isolés et des fournisseurs externes simulés, sans réutiliser des identifiants de production.

#### 3. Configuration et vérification

- Les schémas de configuration et leurs règles sont centralisés dans le projet ; la répartition exacte des fichiers et modules sera définie lors de l’étape 5.
- Les tests couvrent les valeurs valides, les paramètres requis manquants, les types et formats invalides, la priorité des sources de configuration et la protection des secrets.
- Les valeurs par défaut ne sont retenues que lorsqu’elles sont sûres et cohérentes pour tous les environnements concernés ; les paramètres sensibles ou susceptibles de créer un comportement dangereux restent obligatoires.
- La version de Pydantic Settings, ses dépendances et les conventions de nommage des variables seront fixées dans le verrouillage des dépendances et vérifiées en CI.

**Périmètre initial :** Pydantic Settings pour la configuration typée et validée ; variables d’environnement comme source d’exécution ; `.env` réservé au développement local et exclu de Git ; secrets distincts par environnement ; validation au démarrage et tests dédiés. L’organisation des modules, versions, préfixes et règles propres à chaque environnement sera définie à l’étape 5.


### 17.35 Gestion et injection des secrets — fichiers montés et GitHub Secrets

**Décision validée le 13 décembre 2026 :** le projet utilise des mécanismes distincts selon l’environnement pour fournir les secrets à l’application, sans intégrer ces valeurs au code, au dépôt ou aux images Docker. Aucun gestionnaire externe de secrets n’est ajouté au socle initial.

#### 1. Développement local

- Les secrets nécessaires au développement peuvent être placés dans un fichier `.env` local, ignoré par Git et créé à partir d’un exemple ne contenant que des noms de variables et des valeurs fictives.
- Les fichiers locaux contenant des secrets ne sont ni partagés, ni ajoutés aux artefacts ou rapports, ni copiés dans les images Docker.
- Les valeurs de développement sont distinctes des identifiants de test partagé et de production ; aucun secret de production n’est utilisé sur un poste local.

#### 2. Déploiement avec Docker Compose

- En environnement déployé avec Docker Compose, les secrets sont fournis sous forme de fichiers montés dans les conteneurs concernés, en lecture seule, via le mécanisme `secrets` de Compose lorsque celui-ci est disponible et adapté.
- Les fichiers sources sont conservés sur l’hôte dans un emplacement protégé, avec propriétaires et permissions restreints aux comptes nécessaires. Les sauvegardes et copies de ces fichiers bénéficient du même niveau de protection.
- L’application lit les valeurs depuis un répertoire de secrets dédié, compatible avec le paramètre `secrets_dir` de Pydantic Settings ; les composants ne doivent recevoir que les secrets dont ils ont besoin.
- Les secrets ne sont pas passés comme arguments de commande, ne sont pas écrits dans les variables de build Docker, ne sont pas intégrés aux couches d’image et ne sont jamais affichés dans les logs ou messages d’erreur.
- Le mécanisme de secrets de Docker Compose ne constitue pas à lui seul un coffre-fort centralisé : la sécurité des fichiers sources, de l’hôte, des permissions, des sauvegardes et de l’accès administrateur doit être assurée séparément.

#### 3. Intégration continue

- Les identifiants requis par des workflows de confiance sont stockés dans GitHub Secrets, au niveau du dépôt ou de l’environnement concerné, avec un périmètre d’accès minimal.
- Les secrets ne sont pas exposés aux workflows provenant de forks ou à du code non fiable ; les tests ordinaires privilégient les données synthétiques et les fournisseurs externes simulés.
- Les workflows ne doivent pas imprimer les secrets ni les incorporer aux artefacts. Les permissions des jetons GitHub restent limitées au strict nécessaire.

#### 4. Rotation et contrôles

- Les secrets sont distincts par environnement et par usage lorsque cela réduit le périmètre d’impact. Les procédures de rotation, révocation et remplacement sans interruption seront formalisées à l’étape 4 et dans les procédures d’exploitation.
- Les tests et revues vérifient l’absence de secrets dans Git, les images, les journaux, les rapports de test et les artefacts CI.
- Les exigences de permissions, emplacements, sauvegardes protégées, rotation et responsabilités opérationnelles seront testées avant la mise en production.

**Périmètre initial :** `.env` local exclu de Git pour le développement ; fichiers secrets montés en lecture seule avec Docker Compose en environnement déployé ; lecture via le répertoire de secrets de Pydantic Settings ; GitHub Secrets pour les workflows CI de confiance ; aucun gestionnaire externe dédié. Les permissions de l’hôte, la rotation, la sauvegarde et les procédures de révocation restent à définir et tester avant production.


### 17.36 Client HTTP commun — HTTPX

**Décision validée le 13 décembre 2026 :** HTTPX est retenu comme bibliothèque cliente HTTP commune pour les communications sortantes de l’agent, notamment vers EventLink et les fournisseurs externes. Ce choix réutilise la bibliothèque déjà retenue pour la collecte des pages Web et évite d’introduire un second client HTTP généraliste.

#### 1. Modèle d’exécution

- Les composants asynchrones, notamment l’API FastAPI et les intégrations asynchrones, utilisent `httpx.AsyncClient`.
- `httpx.Client` peut être utilisé uniquement dans les composants réellement synchrones ; un appel synchrone ne doit pas bloquer une boucle événementielle.
- Les clients sont créés et fermés selon le cycle de vie du composant ou du processus, avec réutilisation du pool de connexions. Il faut éviter de créer un nouveau client pour chaque requête.
- Les clients destinés à EventLink et aux fournisseurs externes disposent de configurations distinctes lorsque leurs besoins d’authentification, d’en-têtes, de budgets ou de politiques réseau diffèrent.

#### 2. Sécurité, délais et ressources

- La vérification TLS reste activée ; aucune désactivation générale de la vérification des certificats n’est admise en production.
- Chaque client définit des délais d’attente explicites, adaptés à l’opération : connexion, lecture, écriture et acquisition d’une connexion depuis le pool.
- Le nombre de connexions totales et par hôte est borné afin d’éviter une consommation non contrôlée des ressources.
- Les redirections sont contrôlées selon le type de requête et la destination ; elles ne doivent pas permettre de contourner les règles de sécurité réseau, d’accès ou de périmètre autorisé.
- Les tailles de réponse, flux et téléchargements sont limitées par les politiques propres au connecteur. Les corps de requêtes et réponses contenant des secrets ou des données personnelles ne sont pas journalisés.

#### 3. Erreurs, reprises et idempotence

- Les reprises sont contrôlées par le composant métier ou le worker qui connaît le contexte de l’opération ; elles utilisent un nombre maximal de tentatives, des délais croissants et une part d’aléa lorsque cela est pertinent.
- Les erreurs temporaires de réseau et certains statuts de serveur peuvent être repris lorsque la nature de l’opération le permet. Les erreurs d’authentification, de validation ou les autres erreurs permanentes ne sont pas répétées sans correction.
- Une requête avec effet métier ne doit pas être répétée aveuglément. Les opérations concernées utilisent les identifiants et clés d’idempotence prévus par le contrat EventLink ; les reprises doivent respecter la sémantique du endpoint.
- Les règles détaillées de reprise, de délais, de budgets, de statuts et de traitement des réponses incertaines seront établies dans les contrats de l’étape 4.

#### 4. Organisation et vérification

- Les configurations et fabriques de clients sont centralisées afin d’éviter des paramètres réseau divergents ou cachés dans les composants.
- Les tests couvrent notamment les délais d’attente, connexions, erreurs réseau, redirections, vérification TLS, réponses invalides, fermeture des clients et comportements de reprise.
- Les tests déterministes utilisent des transports simulés ; des tests d’intégration contrôlés vérifient les échanges réels autorisés.
- La version HTTPX, les limites exactes, les délais, les politiques de redirection et les conventions de cycle de vie seront fixés lors de l’étape 5 et vérifiés en CI.

**Périmètre initial :** HTTPX comme client HTTP commun ; `AsyncClient` pour les composants asynchrones et `Client` uniquement pour les usages synchrones nécessaires ; pools de connexions réutilisés, TLS vérifié, délais et limites explicites, politiques de redirection et de reprise contrôlées. Les paramètres précis et les contrats d’échange seront fixés dans les scénarios de l’étape 4 puis valider à l’étape 5.


### 17.37 Stratégie de nouvelles tentatives — HTTPX et Dramatiq

**Décision validée le 13 décembre 2026 :** les nouvelles tentatives sont organisées à deux niveaux complémentaires : une politique HTTP courte et bornée pour les appels sortants, puis une reprise de la tâche Dramatiq lorsque l’échec temporaire empêche l’opération complète d’aboutir. Aucun framework supplémentaire de retry n’est ajouté au socle initial.

#### 1. Reprises au niveau HTTP

- La politique HTTP est appliquée dans les adaptateurs ou clients concernés, en fonction de la nature de l’opération ; aucune reprise globale et aveugle de toutes les requêtes n’est activée.
- Seuls les incidents considérés comme temporaires peuvent être repris : certaines erreurs de connexion, certains délais dépassés avant réception d’un résultat, les réponses serveur temporaires et les réponses de limitation telles que `429` lorsque les règles du fournisseur le permettent.
- Les réponses `429` et les autres réponses qui fournissent une indication de temporisation doivent respecter `Retry-After`, dans les limites du budget de l’opération.
- Le nombre d’essais HTTP est faible et borné ; les délais augmentent progressivement et peuvent inclure une part d’aléa pour éviter des reprises synchronisées. Les valeurs exactes seront définies par type d’endpoint à l’étape 4.
- Les erreurs permanentes — notamment authentification, autorisation, validation ou configuration — ne sont pas répétées sans correction.
- Une opération non idempotente n’est jamais répétée uniquement parce qu’une réponse n’a pas été reçue. Une reprise exige une garantie d’idempotence documentée ou une clé d’idempotence acceptée par le destinataire. En cas de résultat incertain, le système vérifie l’état de l’opération avant de la rejouer lorsque le contrat le permet.

#### 2. Reprises au niveau des tâches Dramatiq

- Si les essais HTTP bornés ne suffisent pas et que l’échec est temporaire, le worker signale un échec réessayable afin que Dramatiq puisse reprendre la tâche complète selon sa politique configurée.
- Les reprises de tâches ont un nombre maximal de tentatives et des délais progressifs bornés ; une part d’aléa peut être appliquée pour limiter les vagues de reprise.
- Les erreurs métier définitives, les données invalides, les refus d’autorisation et les autres erreurs non réessayables conduisent à un échec explicite sans boucle de répétition.
- À épuisement des tentatives, la tâche passe dans un état d’échec définitif observable. Son diagnostic, son historique et les possibilités de correction ou de relance contrôlée doivent rester accessibles selon les règles d’exploitation.
- Les tâches doivent être conçues pour être idempotentes ou disposer d’une protection contre les doubles effets, car un worker peut tomber en panne après l’exécution d’un effet distant mais avant la confirmation locale.

#### 3. Coordination des deux niveaux

- Les reprises HTTP sont courtes et limitées à l’appel concerné ; les reprises Dramatiq relancent le travail différé après un échec temporaire persistant. Les deux budgets ne doivent pas se multiplier de manière incontrôlée.
- Une tâche ne déclenche pas une nouvelle série de reprises HTTP sans limite à chaque tentative Dramatiq ; le budget total, les délais cumulés et la durée maximale de traitement seront définis explicitement.
- Les statuts HTTP, le type d’erreur, le numéro d’essai, les délais appliqués et le résultat final sont tracés sans journaliser de secrets ni de contenus sensibles.
- Pour les opérations EventLink dont le résultat est incertain, le contrat d’idempotence, la consultation d’état et la réconciliation priment sur une répétition aveugle.

#### 4. Paramètres et vérification

- Les politiques sont configurées par catégorie d’opération et non par une valeur universelle supposée adaptée à tous les fournisseurs.
- Les tests couvrent les erreurs temporaires et permanentes, `Retry-After`, les délais progressifs, l’épuisement des tentatives, les redémarrages de worker, les doubles exécutions et les résultats distants incertains.
- Des métriques distinguent les tentatives HTTP, les tentatives de tâches, les succès après reprise, les échecs définitifs et les opérations abandonnées ou réconciliées.
- Les valeurs exactes — nombre d’essais, délais minimum et maximum, jitter, durée maximale, statuts réessayables et politique par endpoint — seront établies à l’étape 4 puis validées par les tests de l’étape 5.

**Périmètre initial :** politique HTTP courte et bornée dans les adaptateurs HTTPX ; reprise des tâches complètes via les mécanismes Dramatiq ; délais progressifs et nombre maximal de tentatives aux deux niveaux ; erreurs permanentes exclues ; idempotence et réconciliation obligatoires pour les effets métier incertains. Aucun framework supplémentaire de retry n’est introduit. Les paramètres précis et les contrats seront formalisés dans les scénarios de l’étape 4 puis valider à l’étape 5.


### 17.38 Limitation de débit, quotas et budgets fournisseurs — PostgreSQL

**Décision validée le 13 décembre 2026 :** les appels aux fournisseurs externes sont soumis à des limites de débit, de concurrence et de consommation. PostgreSQL est utilisé comme registre durable et coordonné des compteurs, réservations et consommations partagés entre les processus et workers. Aucun service de cache ou de limitation de débit dédié, notamment Redis, n’est ajouté au socle initial.

#### 1. Limites par fournisseur et par opération

- Les politiques sont définies séparément selon le fournisseur, le compte ou la clé d’accès, le modèle ou endpoint et, lorsque nécessaire, le type d’opération.
- Elles distinguent le nombre de requêtes sur une période, le nombre d’appels simultanés et les plafonds de consommation propres au fournisseur (par exemple tokens, unités facturables ou coût estimé lorsque cette donnée est disponible).
- Les limites internes sont configurées de façon à respecter les plafonds documentés par les fournisseurs, avec une marge de sécurité. Les valeurs réelles, périodes de remise à zéro, en-têtes de quota et conditions contractuelles sont vérifiés avant la mise en production ; ils ne sont pas supposés constants.
- Les budgets de coûts sont suivis séparément des limites de débit. Lorsqu’un coût peut être estimé avant l’appel, une réservation budgétaire est effectuée ; après l’appel, la réservation est rapprochée de la consommation réellement rapportée par le fournisseur. Les méthodes d’estimation et les écarts seront documentés par fournisseur.

#### 2. Coordination transactionnelle avec PostgreSQL

- PostgreSQL conserve les compteurs par fenêtre, les réservations de concurrence, les réservations budgétaires, les consommations constatées et l’historique des décisions d’autorisation ou de différé.
- L’acquisition d’un droit d’appel et d’une réservation est atomique et transactionnelle afin que plusieurs workers ne puissent pas tous consommer séparément le dernier droit disponible.
- Les réservations ont une durée de validité ou un mécanisme de libération afin qu’un arrêt de processus ne bloque pas indéfiniment une capacité. Leur expiration et leur réconciliation doivent rester sûres en cas de reprise de tâche.
- Les mises à jour de compteurs et de budgets sont idempotentes et protégées contre le double comptage lors des reprises Dramatiq ou de la réception répétée d’un résultat.
- La granularité des lignes, les stratégies de verrouillage, les index et la charge SQL seront mesurés. Si PostgreSQL devient un goulot d’étranglement, une évolution vers un mécanisme partagé dédié pourra être réévaluée sur la base de mesures, sans l’ajouter prématurément.

#### 3. Comportement lorsque la limite est atteinte

- Si la limite de débit, de concurrence ou de budget est atteinte, la tâche est différée avec une date de reprise calculée, plutôt que de lancer immédiatement une requête vouée à être rejetée.
- Le délai tient compte de la prochaine fenêtre disponible, de `Retry-After` ou des informations de quota communiquées par le fournisseur, ainsi que du budget de durée maximal de la tâche.
- Les tâches différées conservent leur état et leur motif ; elles ne doivent pas occuper inutilement des workers pendant l’attente.
- Si le plafond budgétaire dur est atteint, aucun nouvel appel payant correspondant n’est autorisé jusqu’à la remise à zéro ou à une intervention explicitement autorisée. Un plafond d’alerte peut être défini à un niveau inférieur.
- Les réponses `429` et les refus pour quota épuisé alimentent les compteurs et l’ajustement des politiques ; elles ne provoquent pas une boucle de reprises immédiates.

#### 4. Suivi, sécurité et vérification

- Les métriques distinguent les requêtes autorisées, refusées ou différées, les réservations en cours, les consommations et coûts estimés ou constatés, les réponses `429` et les budgets approchant ou atteignant leur plafond.
- Des seuils d’alerte sont prévus avant épuisement des budgets et en cas de hausse anormale des refus ou de la consommation ; les seuils, canaux et destinataires seront définis avant production.
- Les identifiants de compte et de clé sont représentés par des références internes ; aucune clé API ni valeur secrète n’est stockée dans les compteurs, les métriques ou les journaux.
- Les tests vérifient les accès concurrents entre workers, la réservation atomique du dernier quota disponible, l’expiration des réservations, les reprises sans double comptage, les fenêtres de quota, les budgets et le différé des tâches.
- Les valeurs exactes, périodes, algorithmes de fenêtre, budgets, règles par fournisseur et tableaux de bord seront définis à partir des documentations et essais réels dans les scénarios de l’étape 4 puis valider à l’étape 5.
- Les limites de charge des sites Web par origine (schéma, hôte et port) sont définies séparément en section 17.25.7. Une même requête peut être soumise à la fois au quota du fournisseur et à la régulation de l’origine consultée ; les deux autorisations doivent être acquises sans fusionner leurs compteurs ni leurs budgets.

**Périmètre initial :** limites de débit, concurrence et consommation distinctes par fournisseur/opération ; compteurs, réservations et consommations partagés dans PostgreSQL par transactions atomiques ; différé des tâches Dramatiq lorsque les limites sont atteintes ; budgets avec réservation et rapprochement lorsque mesurables ; métriques et alertes. Aucun Redis ou service dédié n’est introduit au départ. Les paramètres réels et conditions des fournisseurs seront vérifiés avant production.


### 17.39 Circuit breaker — isolation des fournisseurs indisponibles

**Décision validée le 13 décembre 2026 :** un mécanisme de circuit breaker protège les appels aux fournisseurs externes lorsqu’un fournisseur connaît une défaillance temporaire persistante. Chaque fournisseur dispose de son propre état afin qu’une panne ne bloque pas les connecteurs indépendants. L’état partagé est conservé dans PostgreSQL, déjà présent dans le socle, plutôt qu’en mémoire locale de chaque worker ou dans un service supplémentaire.

#### 1. États du circuit

- **CLOSED (fermé) :** les appels sont autorisés selon les limites de débit, de concurrence et de budget. Les échecs temporaires pertinents sont comptabilisés.
- **OPEN (ouvert) :** les appels ordinaires vers le fournisseur concerné sont suspendus pendant une période de refroidissement. Les tâches sont différées ou basculent vers un autre fournisseur indépendant lorsqu’un repli compatible est explicitement prévu.
- **HALF-OPEN (semi-ouvert) :** à l’expiration de la période d’ouverture, un nombre strictement borné de requêtes de contrôle est autorisé. Un rétablissement confirmé referme le circuit ; un nouvel échec pertinent le rouvre et relance la période de refroidissement.

#### 2. Détection et transitions

- Les erreurs prises en compte sont principalement les erreurs réseau temporaires, délais dépassés et réponses serveur répétées indiquant une indisponibilité. Les erreurs permanentes de validation, d’authentification ou de permission ne doivent pas déclencher à elles seules l’ouverture du circuit.
- Les réponses de quota et `429` sont d’abord traitées par la politique de limitation de débit et les informations `Retry-After` ; elles ne doivent pas provoquer une ouverture aveugle du circuit pour une simple saturation de quota. Une défaillance persistante plus large pourra être prise en compte selon la politique du fournisseur.
- Les compteurs, seuils, fenêtres d’observation, dates d’ouverture et dates de prochaine sonde sont mis à jour de façon atomique dans PostgreSQL afin que tous les workers appliquent la même décision, y compris après redémarrage.
- Les reprises HTTPX et Dramatiq restent bornées. Le circuit breaker complète ces politiques : il ne les remplace pas et ne doit pas compter chaque tentative interne comme un nouvel échec métier indépendant.
- En HALF-OPEN, les sondes sont réservées atomiquement et en nombre limité pour empêcher plusieurs workers de lancer simultanément un grand nombre d’appels de contrôle.
- Le périmètre est isolé par fournisseur ; une granularité plus fine par compte, modèle ou endpoint ne sera ajoutée que si les comportements réellement distincts le justifient.

#### 3. Continuité de service et observabilité

- L’ouverture du circuit d’un fournisseur ne doit pas arrêter les fournisseurs indépendants ni l’ensemble du workflow. Les résultats partiels sont signalés comme tels et la couverture réduite reste explicite.
- Aucun basculement vers un autre fournisseur n’est automatique si son contrat, ses permissions, son coût ou sa compatibilité avec l’opération ne sont pas validés.
- Les métriques distinguent les transitions CLOSED/OPEN/HALF-OPEN, les ouvertures, les sondes, les rétablissements, les réouvertures, les appels différés et les erreurs observées. Les journaux ne contiennent ni secrets ni données sensibles inutiles.
- Les tests couvrent les transitions, les seuils, l’expiration, les sondes concurrentes, les redémarrages, les pannes partielles, les erreurs exclues et l’absence d’impact sur les autres fournisseurs.
- Les seuils, fenêtres, durées de refroidissement, nombre de sondes, règles de classification des erreurs et politiques par fournisseur seront définis dans les scénarios de l’étape 4 puis valider à l’étape 5 à partir de mesures et d’essais.

**Périmètre initial :** circuit indépendant par fournisseur, états CLOSED/OPEN/HALF-OPEN, état durable et coordination atomique dans PostgreSQL, sondes HALF-OPEN bornées, intégration avec les reprises HTTPX/Dramatiq et métriques des transitions. Aucun service supplémentaire n’est ajouté. Les valeurs et règles exactes seront définies et testées avant production.


### 17.40 Stratégie de repli conditionnel entre fournisseurs

**Décision validée le 13 décembre 2026 :** lorsqu’un fournisseur est indisponible, l’agent peut utiliser un fournisseur alternatif uniquement si ce dernier a été explicitement évalué et autorisé pour l’opération concernée. En l’absence d’alternative compatible et autorisée, la tâche est différée ou échoue de manière contrôlée ; l’agent ne choisit jamais un fournisseur inconnu ou non approuvé pour préserver artificiellement une apparence de disponibilité.

#### 1. Registre des replis autorisés

- Les fournisseurs de repli sont déclarés dans une politique explicite, par capacité ou type d’opération (recherche Web, extraction, embeddings, génération, etc.).
- Une alternative n’est activable qu’après vérification de sa compatibilité fonctionnelle et technique, de la qualité attendue, des formats/contrats de sortie, des quotas, des budgets et des conditions d’utilisation applicables.
- Les permissions de source, les droits d’accès, les règles de gouvernance, les finalités et les restrictions de traitement des données s’appliquent également au fournisseur de repli. Un repli ne permet jamais de contourner une restriction ou une révocation.
- Les paramètres de confidentialité, la région de traitement, les règles de rétention et les engagements contractuels doivent être compatibles avec les données et l’opération concernées. À défaut, le repli est interdit.
- Le registre définit un ordre explicite et une liste d’alternatives permises ; aucun fournisseur ne peut être ajouté automatiquement sur la seule base de sa disponibilité technique.

#### 2. Déclenchement et limites

- Le repli peut être envisagé lorsqu’un circuit est OPEN, lorsqu’une indisponibilité temporaire est confirmée ou lorsqu’un échec temporaire rend l’opération impossible chez le fournisseur principal.
- Les erreurs permanentes liées aux données, à l’authentification, aux permissions ou à la validation ne sont pas masquées par un basculement automatique. Elles sont signalées et traitées selon leur nature.
- Le fournisseur alternatif reste soumis à ses propres limites de débit, quotas, budgets, circuit breaker et reprises ; le repli ne contourne aucune de ces protections.
- Le nombre de basculements est borné et les chaînes circulaires ou répétitions entre fournisseurs sont interdites. Le résultat et la tentative de repli sont rattachés à la même opération logique afin de préserver l’idempotence et la traçabilité.
- Une opération n’est relancée chez un autre fournisseur que si ses effets sont idempotents ou si l’état distant a été vérifié ; un résultat incertain ne doit pas provoquer de doublon.

#### 3. Résultats, provenance et absence de repli

- Le fournisseur effectivement utilisé, la politique appliquée, le motif du repli, les versions pertinentes et les limites rencontrées sont enregistrés dans la provenance opérationnelle, sans conserver de secrets.
- Les différences de qualité ou de couverture entre fournisseurs sont évaluées ; les sorties sont validées par le même contrat métier et les contrôles applicables avant d’être acceptées.
- Si aucun fournisseur de repli autorisé n’existe ou si son propre budget/quota/circuit interdit l’appel, la tâche est différée lorsque cela reste pertinent, ou terminée avec un état d’indisponibilité explicite.
- Les résultats partiels indiquent clairement les fournisseurs indisponibles, la couverture réduite et les limites de l’exécution ; ils ne sont jamais présentés comme exhaustifs.
- Les métriques distinguent les replis tentés, autorisés, refusés, réussis et échoués, ainsi que les coûts et la qualité associés.

#### 4. Vérification et évolution

- Les tests vérifient l’activation uniquement pour les replis autorisés, les incompatibilités de capacités, les restrictions d’accès et de données, les budgets/quota, les circuits ouverts, les chaînes de repli bornées, l’idempotence et la provenance.
- Les fournisseurs et opérations éligibles, l’ordre de priorité, les conditions de bascule, les seuils de qualité, les budgets et les règles de données seront définis à partir des contrats, documentations et essais dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** repli explicite et allowlisté par capacité/opération ; compatibilité, permissions, confidentialité, qualité, quotas et budget vérifiés avant activation ; chaînes de repli bornées ; résultat et provenance tracés. Aucun basculement vers un fournisseur non validé n’est autorisé. Sans alternative admissible, la tâche est différée ou terminée avec un état d’indisponibilité ou de résultat partiel explicite.


### 17.41 Audit des vulnérabilités des dépendances Python — pip-audit

**Décision validée le 13 décembre 2026 :** `pip-audit` est retenu pour rechercher les vulnérabilités connues affectant les dépendances Python du projet. L’audit complète le verrouillage reproductible effectué par `uv` et les contrôles de qualité, de types et de tests de GitHub Actions. Il ne remplace pas les contrôles de sécurité des images Docker, du système d’exploitation ou de l’infrastructure.

#### 1. Périmètre de l’audit

- L’audit porte sur les dépendances Python effectivement installées à partir de la résolution verrouillée du projet, y compris les dépendances transitives présentes dans l’environnement contrôlé.
- Les environnements et groupes de dépendances concernés (production, développement et CI) seront clairement définis afin de distinguer les vulnérabilités qui affectent l’application déployée de celles limitées aux outils de développement.
- Les résultats sont associés à la version exacte du paquet concerné et, lorsque disponible, à l’identifiant de l’avis de sécurité et à ses plages de versions affectées.
- L’outil et ses propres dépendances doivent être exécutés/configurés sans modifier silencieusement le verrouillage du projet ni introduire des changements non examinés dans `uv.lock`.

#### 2. Intégration dans la CI

- GitHub Actions exécute `uv sync --locked` avant l’audit afin de vérifier l’environnement issu du fichier `uv.lock` versionné.
- `pip-audit` est exécuté dans le workflow CI sur les environnements ciblés, en particulier lors des modifications de dépendances et dans les contrôles périodiques prévus.
- Le workflow conserve un résultat exploitable : paquet, version détectée, avis associé et statut de l’audit. Les secrets ne sont ni nécessaires à l’audit ordinaire ni exposés dans ses journaux.
- La commande exacte, le mode d’accès à l’environnement uv, les sources d’avis, les groupes audités et les déclencheurs seront définis et testés lors de l’étape 5.

#### 3. Traitement des vulnérabilités

- Une vulnérabilité détectée déclenche une analyse de pertinence et de gravité : paquet réellement utilisé, chemin de dépendance, exposition du composant, correctif disponible et éventuelles mesures compensatoires.
- La correction privilégie une version corrigée compatible avec les contraintes du projet ; la modification de dépendance est testée, revue et répercutée explicitement dans `pyproject.toml` et `uv.lock`.
- Les mises à jour automatiques non examinées ne sont pas autorisées par cette décision. Toute exception ou vulnérabilité temporairement non corrigée doit être justifiée, limitée, documentée, assignée et réévaluée à une échéance définie.
- Les critères de blocage CI et les exceptions acceptables seront déterminés selon la gravité, l’exposition et la disponibilité d’un correctif, sans ignorer silencieusement les alertes.

#### 4. Limites et vérification

- `pip-audit` couvre les vulnérabilités connues dans les paquets Python qu’il peut identifier ; il ne constitue pas un audit général du code, des conteneurs, des bibliothèques système ou de la configuration de déploiement.
- Les images Docker et les composants du système d’exploitation nécessiteront des contrôles adaptés distincts, à définir dans la stratégie de sécurité et de déploiement.
- Les tests vérifient le comportement du workflow lorsqu’aucune vulnérabilité n’est trouvée, lorsqu’un avis est détecté, lorsqu’un paquet n’est pas identifié et lorsqu’une exception documentée est appliquée.

**Périmètre initial :** `pip-audit` pour l’audit des dépendances Python issues de l’environnement verrouillé par uv, exécuté dans GitHub Actions sur les contrôles de dépendances et périodiquement. Les alertes entraînent une revue et une correction contrôlée ; aucune mise à jour automatique non validée n’est autorisée. L’audit des images Docker et du système hôte reste hors de ce périmètre.


### 17.42 Analyse de sécurité des images Docker — Trivy

**Décision validée le 13 décembre 2026 :** Trivy est retenu pour analyser les images Docker produites par le projet et détecter les vulnérabilités connues dans les paquets du système et les composants embarqués identifiables. Ce contrôle complète `pip-audit`, qui audite les dépendances Python de l’environnement verrouillé ; il ne le remplace pas.

#### 1. Périmètre d’analyse

- L’image applicative construite par le workflow GitHub Actions est analysée avant qu’elle puisse être considérée comme un artefact validé.
- Le scan recherche les vulnérabilités connues dans les paquets du système d’exploitation et les bibliothèques ou dépendances applicatives détectables dans le système de fichiers de l’image.
- Les images de base et les composants hérités sont inclus dans le périmètre dès lors qu’ils sont présents dans l’image finale. La provenance et les versions des images de base doivent rester traçables.
- Le contrôle des fichiers de configuration Docker (Dockerfile, Compose et configurations prises en charge) peut être activé dans le même outillage, avec une politique explicite distincte du scan de vulnérabilités. Son périmètre et ses règles seront configurés et testés à l’étape 5.
- Trivy ne constitue pas, à lui seul, un audit complet du code source, un test d’intrusion, une analyse dynamique à l’exécution ni une évaluation de la sécurité de l’hôte et de l’infrastructure.

#### 2. Intégration dans GitHub Actions

- Le workflow construit d’abord l’image depuis le Dockerfile du dépôt, puis lance le scan Trivy sur l’image effectivement construite et identifiée de manière non ambiguë.
- La version de Trivy et, le cas échéant, celle de l’action GitHub utilisée sont fixées explicitement afin de rendre le contrôle reproductible.
- Le résultat indique l’image et sa référence, les composants vulnérables, les identifiants d’avis disponibles, les niveaux de gravité et l’existence éventuelle d’un correctif.
- Les rapports sont conservés selon une politique CI qui évite d’exposer des secrets ou des informations sensibles ; le scan ordinaire ne nécessite pas de clé fournisseur payante.
- Le scan est exécuté lors des modifications du Dockerfile, de la configuration de construction ou des dépendances qui affectent l’image, ainsi que dans les contrôles périodiques définis à l’étape 5.

#### 3. Politique de traitement des résultats

- Les seuils de gravité qui bloquent la CI, les règles pour les vulnérabilités sans correctif, les exceptions et leur échéance sont fixés explicitement ; ils ne sont pas laissés aux valeurs implicites de l’outil.
- Une vulnérabilité détectée entraîne une vérification de l’exposition, du composant concerné, de la disponibilité d’une version corrigée et de l’impact sur le projet.
- La correction privilégie une image de base ou un paquet corrigé et maintenu ; toute modification est reconstruite, rescannée et testée.
- Une exception temporaire doit être justifiée, limitée, documentée, assignée et réévaluée. Les vulnérabilités ignorées ne doivent pas disparaître silencieusement des rapports.
- Aucune mise à jour automatique de l’image de base ou des paquets n’est appliquée sans revue et validation.

#### 4. Complémentarité et vérification

- `pip-audit` reste le contrôle dédié des dépendances Python issues de l’environnement uv verrouillé ; Trivy examine les composants présents dans l’image livrée, y compris les paquets système et les bibliothèques détectables. Les périmètres peuvent se recouper et les résultats doivent être interprétés sans double comptage trompeur.
- Les tests CI vérifient le scan d’une image propre, le signalement d’une vulnérabilité connue dans une image de test, le comportement des seuils de blocage, le traitement des exceptions et la production d’un rapport exploitable.
- La version de Trivy, les types d’analyse activés, les bases de vulnérabilités, les seuils, la durée de conservation des rapports et les règles d’exception seront définis et testés à l’étape 5.

**Périmètre initial :** Trivy analyse l’image Docker construite par GitHub Actions pour y détecter les vulnérabilités connues des paquets système et composants embarqués ; les contrôles de configuration Docker pris en charge pourront être activés selon une politique distincte. Les résultats suivent une politique explicite de gravité, de blocage et d’exception. Aucune mise à jour non validée n’est automatique. Ce contrôle complète `pip-audit` sans remplacer les autres vérifications de sécurité.


### 17.43 Analyse statique de sécurité du code Python — Bandit

**Décision validée le 13 décembre 2026 :** Bandit est retenu pour rechercher dans le code Python les motifs connus pouvant présenter un risque de sécurité. Il complète Ruff, Pyright, pytest, `pip-audit` et Trivy ; chacun couvre un périmètre différent. Bandit est un contrôle statique ciblé et ne constitue ni une preuve d’absence de vulnérabilité ni un remplacement de la revue de code, des tests de sécurité ou d’une analyse dynamique.

#### 1. Périmètre d’analyse

- Bandit analyse les modules Python du dépôt, en donnant la priorité au code applicatif et aux composants exposés aux entrées externes, aux fichiers, aux processus, au réseau et aux secrets.
- Les contrôles couvrent notamment les usages risqués de commandes/processus, les opérations sur les fichiers et chemins, certaines pratiques cryptographiques, la gestion de données sensibles et les constructions Python connues pour être dangereuses.
- Le périmètre précis (répertoires applicatifs, scripts, outils et tests) sera défini avec l’arborescence du dépôt à l’étape 5. Les exclusions devront être limitées, explicites, justifiées et réévaluées ; elles ne doivent pas servir à masquer une alerte.
- Le rapport doit distinguer les identifiants de tests, le niveau de gravité et le niveau de confiance fournis par l’outil afin de faciliter le triage des résultats.

#### 2. Intégration dans GitHub Actions

- Bandit est exécuté localement via l’environnement uv et dans GitHub Actions sur les changements du code Python, puis dans les contrôles périodiques définis.
- La version de Bandit est verrouillée comme dépendance d’outillage du projet et l’exécution utilise l’environnement reproductible construit à partir de `uv.lock`.
- La configuration des chemins, tests activés, niveaux de gravité/confiance, exclusions et format du rapport est centralisée dans le dépôt et versionnée.
- Le workflow produit un rapport exploitable sans exposer de secrets ou de données personnelles. Les commandes exactes et les conditions de déclenchement seront définies et testées à l’étape 5.

#### 3. Traitement des alertes

- Les alertes sont examinées en tenant compte du contexte réel, de la source des données, de l’atteignabilité du code, des permissions, des contrôles compensatoires et de l’impact potentiel.
- Les problèmes confirmés sont corrigés et couverts par des tests de non-régression lorsque cela est possible.
- Une exception doit être documentée avec une justification technique, un périmètre précis, un responsable et une échéance de réévaluation. Les suppressions globales de tests ou les exclusions non justifiées ne sont pas autorisées.
- Les critères de blocage CI selon gravité et confiance seront définis à l’étape 5 ; une alerte ne doit pas être ignorée silencieusement.

#### 4. Limites et complémentarité

- Bandit repère des motifs statiques connus ; il peut produire des faux positifs et ne détecte pas toutes les vulnérabilités, notamment celles qui dépendent de l’exécution, de la configuration ou de la composition de plusieurs composants.
- Ruff conserve son rôle de lint général et Pyright celui de vérification statique des types. `pip-audit` audite les dépendances Python, Trivy examine les composants des images Docker et pytest vérifie le comportement. Ces contrôles ne sont pas interchangeables.
- Les tests vérifient que le workflow analyse les répertoires attendus, signale une construction volontairement risquée dans un cas de test contrôlé et respecte les règles d’exclusion et de seuil définies.

**Périmètre initial :** Bandit est intégré comme outil d’analyse statique de sécurité des modules Python, exécuté localement et dans GitHub Actions avec configuration versionnée. Les alertes sont triées et corrigées ou font l’objet d’exceptions ciblées et réévaluées. Les chemins, versions, seuils, exclusions et critères de blocage seront arrêtés à l’étape 5. Bandit ne remplace ni les revues de code, ni les tests de sécurité, ni l’analyse des dépendances et des images.


### 17.44 Détection des secrets dans le dépôt Git — Gitleaks

**Décision validée le 13 décembre 2026 :** Gitleaks est retenu pour détecter les secrets susceptibles d’être exposés dans les fichiers suivis, les modifications Git et l’historique du dépôt. Il complète la stratégie de gestion des secrets de la section 17.35 et les contrôles de sécurité Bandit, `pip-audit` et Trivy. La détection ne révoque pas un secret et ne remplace pas les mesures de prévention et de réponse à incident.

#### 1. Périmètre de détection

- Les contrôles examinent les changements proposés avant leur intégration et peuvent être lancés localement sur le dépôt.
- Une analyse de l’historique Git est prévue pour rechercher les secrets qui auraient été introduits dans des commits antérieurs ; la profondeur et la fréquence des scans historiques seront définies selon le mode d’utilisation du dépôt et de la CI.
- Les motifs recherchés couvrent notamment les clés API, jetons d’accès, mots de passe, clés privées et autres identifiants connus ou personnalisés.
- Le fichier `.env`, les fichiers de configuration locale et les répertoires temporaires doivent être ignorés par Git lorsqu’ils contiennent des secrets ; cette exclusion ne remplace jamais le scan des autres chemins et ne justifie pas une allowlist globale.
- Les règles personnalisées et les allowlists restent minimales, versionnées et justifiées. Une exception doit cibler un faux positif précis, sans masquer un fichier ou un répertoire complet lorsque cela peut être évité.

#### 2. Intégration dans GitHub Actions

- Gitleaks est exécuté dans GitHub Actions sur les changements soumis au dépôt ; toute détection confirmée bloque le contrôle concerné et empêche la validation de la modification.
- Le workflow analyse les changements avec suffisamment de contexte Git ; un scan d’historique complet nécessite que le checkout CI rende disponibles les commits à examiner.
- La version de Gitleaks, la configuration et les règles personnalisées sont fixées et versionnées ; la commande exacte, les options, la profondeur d’historique et les déclencheurs seront définis à l’étape 5.
- Les rapports CI ne doivent jamais reproduire la valeur complète du secret détecté. Les permissions des workflows respectent le moindre privilège.

#### 3. Réponse à une exposition confirmée

- Un secret détecté est considéré comme compromis jusqu’à vérification documentée. Il faut d’abord révoquer ou désactiver le secret auprès du fournisseur concerné, puis en créer un nouveau et le réinjecter par le mécanisme de gestion des secrets prévu.
- La valeur exposée doit être retirée du contenu courant et les mesures adaptées de nettoyage de l’historique Git doivent être évaluées si le secret a été commité. Le nettoyage de l’historique ne remplace jamais la révocation/rotation.
- Les journaux, rapports, artefacts, caches et copies éventuelles doivent être examinés pour déterminer l’étendue de l’exposition ; l’incident et les mesures correctives sont tracés sans recopier le secret.
- Les scans ne doivent pas publier la valeur détectée ni la transmettre à un service non approuvé.

#### 4. Vérification et limites

- Les tests utilisent uniquement des valeurs synthétiques non fonctionnelles pour vérifier la détection, le blocage CI, les allowlists ciblées et l’absence de divulgation du secret dans les rapports.
- Gitleaks détecte des motifs correspondant à ses règles ; il peut manquer des secrets inconnus ou produire des faux positifs. Il ne valide pas à lui seul la qualité de la gestion des secrets, les permissions, la rotation ou l’absence de secrets dans tous les systèmes externes.
- Les procédures locales, l’analyse historique, la conservation des rapports, les règles d’exception et les étapes de réponse à incident seront détaillées et testées dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** Gitleaks analyse les changements Git dans GitHub Actions et peut être exécuté localement ; une analyse de l’historique est prévue avec un contexte Git complet. Une détection bloque le contrôle et déclenche la procédure de révocation/rotation, de retrait du contenu exposé et, si nécessaire, de nettoyage de l’historique. Les versions, commandes, déclencheurs et allowlists ciblées seront définis à l’étape 5.


### 17.45 Protection de l’API contre les abus et les entrées malveillantes

**Décision validée le 13 décembre 2026 :** l’API FastAPI applique des protections complémentaires contre les abus, les requêtes excessives et les entrées malveillantes. Elles réutilisent les mécanismes existants (authentification service-à-service, PostgreSQL, validation Pydantic et transport HTTPS) sans introduire de WAF ni de service de sécurité externe dédié dans le socle initial.

#### 1. Limitation de débit HTTP entrante

- Les requêtes sont limitées par identité de service authentifiée et par endpoint ou catégorie d’opération ; les routes sensibles et coûteuses reçoivent des budgets distincts des consultations simples.
- Les politiques distinguent le débit soutenu et les pointes autorisées, ainsi que, lorsque nécessaire, le nombre d’opérations simultanées et le coût estimé d’une requête.
- La décision de limitation intervient après identification de l’appelant ; les compteurs utilisent une référence interne de service et jamais le jeton Bearer brut.
- PostgreSQL fournit le registre partagé et les mises à jour atomiques initiales afin que plusieurs instances FastAPI appliquent les mêmes limites. Les compteurs et fenêtres sont séparés des budgets des fournisseurs sortants, même si les deux mécanismes réutilisent des principes communs. La charge et la contention seront mesurées ; une évolution ne sera envisagée que sur preuve d’un goulot d’étranglement.
- Lorsqu’une limite est atteinte, l’API répond avec un statut explicite `429 Too Many Requests` et, lorsque possible, un en-tête `Retry-After`. Les limites, fenêtres, tolérances de rafale et exceptions par endpoint seront définies à l’étape 4 et testées à l’étape 5.
- La limitation fondée sur l’adresse IP n’est pas considérée comme une identité fiable lorsque l’API est derrière un proxy : les en-têtes transmis ne sont acceptés que depuis des proxys explicitement approuvés et configurés.

#### 2. Validation stricte des entrées et maîtrise des ressources

- Les schémas Pydantic valident les types, formats, longueurs, valeurs autorisées, structures imbriquées et champs attendus des contrats d’API. Les champs supplémentaires sont refusés lorsqu’un contrat versionné l’exige ; la compatibilité ascendante est traitée explicitement plutôt que par une acceptation permissive générale.
- Les corps HTTP, paramètres, listes, pages, profondeurs de structures, nombres d’éléments et temps de traitement sont bornés. Les limites s’appliquent avant que les données puissent déclencher une opération coûteuse ou un travail asynchrone.
- Les types de contenu et tailles sont vérifiés ; les téléchargements éventuels sont limités et contrôlés. Une entrée trop volumineuse ou de type non autorisé est rejetée sans décompression, parsing ou stockage non borné.
- Les erreurs de validation ne révèlent ni détails internes, ni secrets, ni traces d’exécution. Les réponses d’erreur restent cohérentes et documentées dans OpenAPI.
- Les identifiants, filtres et URL fournis par un appelant ne contournent ni les permissions, ni les règles de gouvernance des sources, ni les protections SSRF et réseau déjà prévues pour les connecteurs.

#### 3. Protection du transport et du périmètre réseau

- HTTPS/TLS est obligatoire hors environnement local isolé ; les certificats sont vérifiés et les jetons Bearer ainsi que les signatures de webhook sont traités selon la décision 17.27.
- Les endpoints vérifient l’identité du service et les droits associés à l’opération avant de lire ou modifier des données. Le moindre privilège s’applique aux services et aux environnements.
- Les services et connecteurs ne peuvent pas accéder librement aux réseaux privés, loopback, adresses link-local ou endpoints de métadonnées cloud à partir de données fournies par un utilisateur ou un site externe. Les exceptions réseau éventuelles sont explicites, restreintes et auditées.
- Les en-têtes de proxy, l’origine et les informations réseau ne sont considérés fiables que lorsqu’ils proviennent d’une frontière explicitement configurée. Les accès directs inutiles et les interfaces d’administration sont limités au réseau attendu.
- Aucun CORS permissif n’est activé par défaut pour une API service-à-service ; toute origine navigateur nécessaire devra être déclarée précisément et justifiée.

#### 4. Vérification et limites

- Les tests couvrent les limites par service et endpoint, les requêtes concurrentes entre instances, les réponses 429/Retry-After, les entrées invalides, les tailles limites et dépassées, les types de contenu, les permissions, les URL visant des ressources internes et les tentatives de contournement via des en-têtes non fiables.
- Les métriques distinguent les refus d’authentification/permission, les rejets de validation, les dépassements de taille, les limites de débit et les réponses 429 ; les journaux ne contiennent pas de corps sensibles ni de jetons.
- Les valeurs exactes, quotas par route, taille maximale des requêtes, délais, règles proxy, paramètres Pydantic et critères d’alerte ou de blocage seront précisés dans les contrats et l’arborescence dans les scénarios de l’étape 4 puis valider à l’étape 5.
- Ces contrôles applicatifs réduisent les abus et les erreurs d’entrée, mais ne remplacent pas la sécurisation de l’hôte, du réseau de déploiement, des sauvegardes ou une protection anti-DDoS fournie par l’infrastructure.

**Périmètre initial :** limitation de débit entrante par service et endpoint, coordonnée entre instances via PostgreSQL ; validation Pydantic stricte et limites de taille/complexité ; authentification et autorisation service-à-service ; HTTPS hors développement local ; restrictions réseau et protection contre l’accès aux ressources internes via des entrées non fiables. Aucun WAF ou service dédié n’est ajouté au départ. Les valeurs et contrats détaillés seront établis et testés dans les scénarios de l’étape 4 puis valider à l’étape 5.


### 17.46 Sauvegarde et restauration de PostgreSQL

**Décision validée le 13 décembre 2026 :** PostgreSQL, qui constitue la source de vérité du catalogue et des états opérationnels, doit disposer d’une stratégie de sauvegarde automatisée et d’une procédure de restauration vérifiée. Les volumes Docker persistants protègent contre la perte de données liée au cycle de vie des conteneurs, mais ne constituent pas une sauvegarde et ne protègent pas contre la panne ou la perte de la machine.

#### 1. Création et protection des sauvegardes

- Des sauvegardes automatiques sont exécutées à une fréquence adaptée aux objectifs de perte de données et de reprise définis pour le service. La fréquence, la méthode PostgreSQL et la granularité de restauration seront arrêtées à l’étape 5 après choix des objectifs RPO/RTO.
- Les sauvegardes sont stockées hors de la machine de production et indépendamment du volume PostgreSQL principal. La disponibilité d’une seule copie sur le même disque ou le même hôte n’est pas considérée comme une stratégie de sauvegarde suffisante.
- Les sauvegardes sont chiffrées pendant leur transfert et au repos. Les clés de chiffrement et identifiants d’accès sont conservés séparément des fichiers sauvegardés, avec des permissions minimales et une procédure de rotation/récupération documentée.
- L’accès à l’emplacement de sauvegarde est limité aux comptes et processus qui en ont besoin. Les journaux de sauvegarde ne contiennent ni secrets ni données sensibles inutilement détaillées.
- Plusieurs générations de sauvegardes sont conservées selon une politique de rétention documentée ; les suppressions suivent cette politique et les obligations de conservation applicables. Une copie protégée contre les suppressions accidentelles ou malveillantes sera privilégiée lorsque le stockage retenu le permet.
- La cohérence de la sauvegarde doit être garantie par une méthode supportée par PostgreSQL. Une simple copie à chaud de fichiers du volume de données pendant que la base fonctionne n’est pas une méthode de sauvegarde valide. Les méthodes logiques, physiques et, si nécessaire, l’archivage WAL/PITR seront comparés en fonction des objectifs de restauration.

#### 2. Restauration et reprise après incident

- Une procédure documentée précise les prérequis, l’accès aux sauvegardes, la récupération des clés, la préparation d’un environnement isolé et la restauration de PostgreSQL.
- Les restaurations sont d’abord réalisées sur un environnement isolé afin de ne pas écraser les données de production et de pouvoir contrôler l’intégrité avant toute remise en service.
- Les contrôles après restauration comprennent au minimum le démarrage du service PostgreSQL, la présence et la cohérence du schéma, les vérifications d’intégrité retenues, l’accès aux données essentielles et l’exécution de tests applicatifs ciblés.
- La restauration des données est coordonnée avec les versions des migrations Alembic et des composants applicatifs. Une incompatibilité de version doit être détectée et traitée selon une procédure documentée avant la remise en service.
- Les étapes de bascule, de limitation des écritures pendant la reprise, de vérification métier et de retour au fonctionnement normal seront précisées dans le plan de reprise à l’étape 4.

#### 3. Rétention, surveillance et objectifs de reprise

- **RPO (Recovery Point Objective)** : perte maximale de données acceptable, exprimée en durée.
- **RTO (Recovery Time Objective)** : durée maximale cible pour rétablir le service après un incident.
- Les valeurs RPO/RTO ne sont pas supposées à ce stade ; elles seront chiffrées en fonction de la criticité, du coût du stockage, de la cadence des sauvegardes et des capacités de restauration effectivement testées.
- Les tâches de sauvegarde exposent leur dernière exécution réussie, leur durée, leur taille, leur emplacement, leur résultat et les éventuelles erreurs. Les échecs ou retards au-delà des seuils définis déclenchent une alerte.
- La capacité de stockage, l’ancienneté de la dernière sauvegarde exploitable et le respect de la rétention sont suivis afin de détecter une stratégie qui ne serait plus opérationnelle.
- Les journaux et rapports de restauration n’exposent pas de contenu sensible et sont conservés selon une durée définie.

#### 4. Tests périodiques et vérification

- Une restauration complète est testée périodiquement sur un environnement isolé ; la fréquence minimale et la preuve attendue seront définies à l’étape 5. Un fichier de sauvegarde dont seule l’existence est vérifiée n’est pas considéré comme une sauvegarde validée.
- Les tests couvrent une sauvegarde réussie, une sauvegarde interrompue ou invalide, la récupération des clés, une restauration sur une base vierge, les contrôles d’intégrité, la compatibilité des migrations et le respect des objectifs RPO/RTO.
- Des exercices de reprise documentent la durée réelle de restauration, les écarts par rapport au RTO, le point de données récupéré par rapport au RPO et les corrections à apporter.
- Les procédures, outils, versions, destinations, chiffrement, fréquences, rétention, alertes et objectifs RPO/RTO exacts seront définis lors des étapes 3 et 4, puis validés par des essais réels avant production.

**Périmètre initial :** sauvegardes PostgreSQL automatisées et cohérentes, chiffrées, stockées hors de la machine principale et conservées sur plusieurs générations ; procédure documentée de restauration ; essais périodiques sur environnement isolé ; surveillance des succès/échecs et définition des objectifs RPO/RTO avant production. La méthode, les fréquences, la rétention, le stockage et les objectifs chiffrés restent à décider et tester.


### 17.47 Persistance, sauvegarde et reprise de RabbitMQ

**Décision validée le 13 décembre 2026 :** RabbitMQ, broker de Dramatiq, doit être exploité avec une configuration durable et une procédure de reprise après incident. La persistance du volume protège les données du broker contre la recréation ordinaire du conteneur, mais ne constitue pas à elle seule une sauvegarde indépendante. PostgreSQL reste la source de vérité des états métier et des tâches ; RabbitMQ transporte les messages nécessaires à leur exécution.

#### 1. Durabilité et persistance en fonctionnement normal

- Les files nécessaires au traitement métier sont déclarées durables et les messages concernés sont publiés comme persistants, selon les garanties et limites du type de file retenu. Les confirmations de publication et les acquittements des consommateurs sont configurés et testés.
- Les workers n’acquittent un message qu’après l’étape de traitement durable prévue par le workflow. Un arrêt ou une perte de connexion avant acquittement doit permettre une remise en file conforme au comportement RabbitMQ/Dramatiq choisi, sans perte silencieuse.
- Les volumes RabbitMQ sont persistants dans Docker Compose et ne sont pas supprimés lors d’une mise à jour ou d’une recréation ordinaire des conteneurs. Les opérations destructrices sur les volumes requièrent une procédure explicite et une vérification de sauvegarde.
- Les définitions du broker — notamment vhosts, exchanges, files, bindings, utilisateurs, permissions, politiques et paramètres nécessaires — sont exportées et conservées sous contrôle de version lorsqu’elles ne contiennent aucun secret, ou dans un stockage protégé si des données sensibles y figurent. Les mots de passe et secrets ne sont jamais intégrés aux exports versionnés.
- La méthode de stockage, le type de file, la réplication éventuelle, les paramètres de persistance et les garanties effectives seront arrêtés après vérification de la version RabbitMQ retenue et des besoins de disponibilité ; une file durable seule ne garantit pas la survie à la perte du nœud ou du disque.

#### 2. Sauvegarde et restauration du broker

- Les définitions et la configuration nécessaires à reconstruire RabbitMQ sont sauvegardées indépendamment du cycle de vie du conteneur et stockées hors de la machine principale, avec une politique de chiffrement, d’accès et de rétention appropriée.
- Les données internes du broker ne sont pas copiées arbitrairement depuis un répertoire actif. Toute sauvegarde de l’état contenant les messages doit utiliser une méthode compatible avec la version et le mode de déploiement RabbitMQ effectivement retenus, et être validée par un test de restauration.
- La restauration commence par la reconstruction contrôlée du broker et l’import de ses définitions et paramètres, puis vérifie les files, bindings, permissions et connexions des producteurs/consommateurs avant de reprendre les traitements.
- Les fichiers de sauvegarde, les exports de définitions et les secrets nécessaires à la reprise sont protégés et testés séparément ; les secrets sont réinjectés par le mécanisme de gestion prévu et ne sont pas inclus en clair dans les sauvegardes de configuration.

#### 3. Réconciliation avec PostgreSQL et reprise des tâches

- PostgreSQL conserve l’état durable des tâches, leurs identifiants, transitions, résultats et éventuelles informations d’outbox/inbox. La présence ou l’absence d’un message dans RabbitMQ ne suffit pas à déterminer si une opération métier a réussi.
- Après une panne, une restauration ou une perte possible de messages, un processus de réconciliation compare l’état durable des tâches dans PostgreSQL avec les événements/mécanismes de livraison et republie de façon contrôlée les tâches qui doivent réellement reprendre.
- La republication est idempotente : chaque tâche possède une identité stable, les transitions métier sont protégées contre les doubles exécutions et les opérations à effet externe vérifient leur état avant rejeu.
- Les tâches terminées ne sont pas relancées simplement parce qu’un message réapparaît ; les tâches ambiguës sont vérifiées ou mises en quarantaine selon leur contrat, plutôt que répétées aveuglément.
- Les messages transportent de préférence des identifiants et références durables vers les données PostgreSQL plutôt que des copies faisant autorité sur l’état métier.
- Les messages non traitables, épuisés ou rejetés suivent une politique explicite de quarantaine ou de dead-letter, de diagnostic et de reprise manuelle contrôlée ; les détails et délais seront formalisés à l’étape 4.

#### 4. Surveillance et tests de reprise

- Les métriques surveillent au minimum l’état du broker, les connexions, la profondeur et l’ancienneté des files, les messages non acquittés, les taux de publication/consommation, les rejeux et les messages dead-letter lorsqu’ils sont activés. Des seuils d’alerte seront définis sur la base du trafic réel.
- Des tests couvrent le redémarrage normal, la perte du conteneur, la restauration des définitions, l’indisponibilité temporaire du broker, les messages persistants, les confirmations, les acquittements, les doublons, les messages non traitables et la réconciliation des tâches avec PostgreSQL.
- Un exercice de restauration vérifie la reconstruction du broker, la reconnexion des services et la reprise cohérente des tâches sans perte métier silencieuse ni double effet. La fréquence des exercices, les objectifs de reprise et les rapports attendus seront fixés à l’étape 5.
- Les versions, commandes, destinations, chiffrement, rétention, type de files, paramètres de persistance, alertes et procédures détaillées seront définis et testés dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** files durables et messages persistants selon le contrat, confirmations de publication et acquittements contrôlés, volumes Docker persistants, sauvegarde protégée des définitions/configuration RabbitMQ, procédure de reconstruction et réconciliation idempotente des tâches avec PostgreSQL après incident. Les données internes actives du broker ne seront pas copiées arbitrairement ; la méthode exacte de sauvegarde/restauration et ses tests seront définis selon la version et le mode de déploiement.


### 17.48 Tests de charge et de performance — Locust

**Décision validée le 13 décembre 2026 :** Locust est retenu pour simuler des charges contrôlées sur l’API et les parcours opérationnels d’Opportunity Agent, puis mesurer leur comportement. Les campagnes progressent par paliers et utilisent un environnement isolé ainsi que des données synthétiques. Elles ne doivent pas perturber la production ni générer des coûts externes non autorisés.

#### 1. Périmètre et scénarios de charge

- Les scénarios couvrent les endpoints FastAPI représentatifs, les appels service-à-service autorisés, la création et la consultation d’états de tâches et les parcours asynchrones qui impliquent Dramatiq, RabbitMQ et PostgreSQL.
- Les mesures distinguent le temps de réponse HTTP, le débit, les taux d’erreur, les refus de limitation de débit, la latence d’attente en file, le temps d’exécution des tâches et le débit de traitement des workers.
- Les campagnes incluent des charges progressives, des pointes contrôlées et des tests de durée lorsque cela est pertinent, pour observer la saturation, les files qui croissent, les fuites de ressources et la stabilité dans le temps.
- La charge injectée doit être décrite par scénario : nombre d’utilisateurs virtuels, rythme d’arrivée, durée, proportions d’opérations et limites de concurrence. Les tests ne se résument pas à un nombre arbitraire d’utilisateurs simultanés.
- Les tests vérifient aussi le comportement sous limites : quotas API entrants, quotas fournisseurs sortants, circuit breakers, reprises, messages différés et capacité de retour à un état stable après le pic.

#### 2. Environnement et maîtrise des coûts

- Les campagnes utilisent des environnements de test ou de préproduction isolés, avec des ressources et configurations documentées. Aucun test de charge volontaire n’est lancé contre la production sans procédure d’autorisation et de protection explicite.
- Les jeux de données sont synthétiques ou anonymisés ; aucune donnée personnelle réelle ni aucun secret ne sont intégrés aux scénarios ou rapports.
- Les fournisseurs externes payants sont simulés par défaut au moyen de doubles contrôlés afin que les campagnes restent reproductibles et sans coût imprévu. Un test réel avec un fournisseur ne peut être exécuté qu’avec un budget explicite, des quotas réservés et une cible de test autorisée.
- La génération de charge elle-même est surveillée et dimensionnée pour ne pas devenir le goulot d’étranglement ou fausser les résultats. Les ressources de l’hôte et du générateur sont enregistrées.
- Les versions de Locust, scripts, scénarios, profils de charge et paramètres sont versionnés pour rendre les résultats comparables.

#### 3. Mesures et critères d’évaluation

- Les rapports présentent au minimum le débit, le nombre de requêtes, les percentiles de latence (notamment p50, p95 et p99), les taux d’erreur, les timeouts et les refus 429.
- Les métriques système couvrent CPU, mémoire, réseau et stockage ; les métriques applicatives couvrent les pools HTTP et DB, les connexions PostgreSQL, la profondeur et l’ancienneté des files RabbitMQ, les workers actifs, les tâches en attente et les reprises.
- Les résultats sont comparés à des seuils et objectifs de service définis par parcours ; aucune valeur de latence ou de capacité n’est considérée comme garantie avant mesure sur l’environnement cible.
- Les critères de réussite incluent l’absence de perte métier, l’idempotence sous concurrence, la stabilité des files, la récupération après pic et le respect des budgets/quotas, en plus des temps de réponse.
- Toute campagne doit enregistrer la configuration, le commit ou la révision testée, la topologie, les limites de ressources, les données utilisées et les résultats afin que les écarts puissent être diagnostiqués.

#### 4. Exécution et vérification

- Des contrôles légers ou scénarios de fumée peuvent être exécutés dans la CI sur les changements pertinents ; les campagnes plus lourdes sont planifiées ou déclenchées manuellement dans un environnement dédié afin de ne pas ralentir ou fragiliser chaque pull request.
- Les tests vérifient la validité des scripts Locust, la montée en charge progressive, l’arrêt propre, la collecte des mesures, les seuils de détection de régression et le comportement des limites de débit et des files.
- Les résultats servent à identifier les goulots d’étranglement avant toute décision d’ajout d’infrastructure ou de cache partagé. Toute évolution doit être justifiée par les mesures.
- Les versions, profils de charge, données, seuils de performance, fréquence des campagnes, environnements et critères CI seront définis à l’étape 5, puis affinés après les premiers essais instrumentés.

**Périmètre initial :** Locust pour les tests de charge et de performance de l’API et des parcours asynchrones ; campagnes synthétiques, isolées et progressives ; mesure des latences, débits, erreurs, ressources, files et workers ; fournisseurs payants simulés par défaut ; charges lourdes hors CI de chaque changement, avec contrôles légers possibles en CI. Les objectifs chiffrés, profils et seuils restent à établir par mesures.


### 17.49 Exécution et gouvernance des migrations PostgreSQL — Alembic

**Décision validée le 13 décembre 2026 :** les migrations du schéma PostgreSQL sont exécutées par une commande ou étape de déploiement dédiée, une seule fois par version déployée et de manière coordonnée. Elles ne sont jamais déclenchées automatiquement par chaque démarrage d’instance FastAPI, de worker Dramatiq ou du Scheduler. Alembic demeure l’outil de référence pour versionner et appliquer les évolutions de schéma.

#### 1. Séquence de déploiement

- Avant toute migration de production, le déploiement vérifie qu’une sauvegarde PostgreSQL exploitable existe et que son ancienneté est compatible avec les objectifs de reprise définis. Si cette vérification échoue, la migration est bloquée.
- Une étape de migration dédiée est déclenchée explicitement par le workflow de déploiement ou par une procédure d’exploitation contrôlée. Elle utilise la version applicative et le fichier de migrations correspondant à l’artefact à déployer.
- Un seul processus migrateur est autorisé à appliquer les migrations d’un environnement à un instant donné. Un mécanisme de verrouillage ou de coordination empêche les exécutions concurrentes ; les détails seront définis à l’étape 5.
- L’étape applique les migrations Alembic dans l’ordre, vérifie la révision courante attendue et échoue clairement en cas de migration manquante, incohérente ou interrompue.
- Après migration, des contrôles vérifient la présence et l’état attendu du schéma, puis les checks de santé applicatifs nécessaires sont exécutés. L’API et les workers ne sont démarrés ou réactivés qu’après réussite de l’étape selon l’ordre de déploiement défini.
- Les instances applicatives ne tentent pas de réparer ou modifier le schéma à leur démarrage. Elles vérifient au besoin que la révision de base est compatible avec celle attendue et refusent de servir le trafic en cas d’incompatibilité majeure, avec un diagnostic exploitable.

#### 2. Compatibilité et évolution progressive

- Les migrations privilégient, lorsque le changement le permet, une stratégie progressive compatible avec le code actuellement en service : ajout d’abord, déploiement du code compatible, migration des données, puis retrait ultérieur des anciens éléments.
- Les changements destructifs (suppression/renommage de colonnes, conversion irréversible, réécriture de données) sont isolés et exécutés après vérification des dépendances applicatives, de la sauvegarde et du plan de reprise.
- Les migrations longues ou coûteuses sont évaluées sur un volume représentatif ; les verrous, temps d’exécution, charge et fenêtres de maintenance sont pris en compte. Les index et contraintes sont créés selon des méthodes compatibles avec la disponibilité requise.
- Les migrations de données sont idempotentes ou disposent d’un mécanisme de reprise documenté lorsque cela est possible. Les opérations non transactionnelles ou non réversibles sont identifiées explicitement.
- Le retour arrière n’est pas supposé sûr par défaut : une migration de schéma ou de données peut être irréversible. La stratégie privilégiée est une correction en avant (migration corrective) ; toute procédure de downgrade doit être documentée et testée pour le cas précis.

#### 3. Vérifications CI et environnements

- Les tests de migration vérifient la création du schéma depuis une base vierge, la mise à niveau depuis une révision antérieure représentative et la cohérence de la révision finale.
- Les changements de modèles SQLAlchemy sans migration Alembic correspondante doivent être détectés par un contrôle dédié lorsque cela est techniquement fiable.
- Les migrations sont testées sur les versions de PostgreSQL retenues et avec des données synthétiques représentatives, notamment pour les transformations de données et contraintes.
- Les tests de downgrade ne sont exigés que lorsqu’un retour arrière est explicitement prévu et sûr ; les migrations irréversibles documentent leur stratégie de correction en avant.
- La CI ne lance jamais de migration contre la base de production. Les environnements locaux, tests, préproduction et production possèdent des configurations et identifiants distincts.

#### 4. Traçabilité et exploitation

- Chaque migration comporte un identifiant/révision, une description de son intention et les risques ou opérations de données associés. Le journal de déploiement conserve la révision appliquée, la version de l’artefact, la date, le résultat et la durée, sans divulguer de secrets.
- Un échec interrompt la séquence de déploiement ; aucun démarrage automatique des nouvelles instances ne doit masquer une migration partielle. La procédure de reprise s’appuie sur l’état réel de la base, l’inspection Alembic et, si nécessaire, une restauration ou une migration corrective documentée.
- Les migrations sont examinées comme du code de production : revue, tests, compatibilité, effets sur les données, durée et impact de verrouillage.
- La commande de migration, le mécanisme de verrouillage, les checks de pré-déploiement et post-déploiement, les politiques de compatibilité, les délais et les responsabilités seront précisés dans l’arborescence et les workflows dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** migrations Alembic exécutées une fois par une étape de déploiement dédiée et coordonnée ; vérification préalable d’une sauvegarde exploitable ; contrôle de la révision et de l’état du schéma après migration ; aucun `upgrade` automatique au démarrage des API/workers/Scheduler ; migrations progressives et compatibilité applicative recherchées ; retour arrière seulement s’il est démontré sûr, sinon correction en avant. Les commandes, verrouillage et tests seront définis et validés à l’étape 5.


### 17.50 Versionnement des API REST et des contrats d’événements

**Décision validée le 13 décembre 2026 :** les endpoints REST exposés par Opportunity Agent utilisent une version majeure explicite dans leur chemin, par exemple `/api/v1/opportunities`. Les webhooks et événements échangés avec EventLink portent également une version de schéma explicite, indépendante de la version de l’API REST. Cette séparation permet aux deux applications d’évoluer sans supposer que leurs déploiements sont simultanés.

#### 1. Versionnement de l’API REST

- La première version publique du contrat est exposée sous le préfixe `/api/v1`. Les routes, modèles d’entrée/sortie, codes d’erreur et règles d’authentification sont définis et documentés pour cette version.
- La version majeure est inscrite dans l’URL afin d’être visible dans les journaux, les règles de routage, les tests et la documentation OpenAPI. Les versions mineures et correctives compatibles n’imposent pas un nouveau préfixe.
- Les évolutions additives compatibles peuvent notamment introduire des champs facultatifs, de nouveaux endpoints ou de nouvelles valeurs lorsque les clients existants peuvent les gérer conformément au contrat. Elles ne doivent pas modifier silencieusement la signification, le type, les unités, la nullabilité ou les règles d’un champ existant.
- Une modification incompatible — suppression ou renommage d’un champ, changement de type ou de sémantique, comportement obligatoire nouveau ou modification incompatible d’un endpoint — nécessite une nouvelle version majeure de l’API.
- Les contrats de chaque version restent explicites ; les modèles Pydantic internes ne sont pas exposés automatiquement comme contrats publics sans DTO/schémas dédiés et validés.

#### 2. Versionnement des webhooks et événements

- Chaque événement possède un identifiant de type stable et un champ de version de schéma explicite, par exemple `event_type` et `schema_version`. La version du schéma de l’événement n’est pas déduite de la version de l’endpoint HTTP qui le transporte.
- Les consommateurs valident l’enveloppe et le schéma correspondant à la version annoncée. Une version inconnue ou incompatible est rejetée ou placée en traitement d’erreur/quarantaine selon le contrat ; elle ne doit pas être interprétée silencieusement comme une autre version.
- Les évolutions additives compatibles suivent une règle documentée pour les champs facultatifs et inconnus. Les modifications incompatibles créent une nouvelle version de schéma, et les producteurs/consommateurs prennent en charge une période de coexistence déterminée.
- Les signatures HMAC, l’horodatage, l’identifiant d’événement, la protection anti-rejeu et l’idempotence définis pour les webhooks s’appliquent indépendamment de la version du schéma.
- Les événements déjà émis conservent leur version et leur sens ; une modification de schéma ne réécrit pas implicitement les messages ou historiques antérieurs.

#### 3. Compatibilité, dépréciation et retrait

- Les changements de contrat sont documentés avec leur version, leur compatibilité, les clients concernés et une procédure de migration. Les modifications incompatibles sont annoncées avant activation et ne sont pas introduites silencieusement.
- Lorsqu’une version doit être retirée, une période de coexistence et de migration est définie avec EventLink, accompagnée d’une date de dépréciation et d’une date de retrait suffisamment anticipées. Les durées ne sont pas fixées arbitrairement dans cette décision : elles dépendront des capacités de déploiement et des usages réels.
- Les versions encore supportées sont explicites et mesurées ; les journaux et métriques identifient la version consommée sans enregistrer de données sensibles.
- Aucun retrait d’une version utilisée n’est effectué avant vérification de la migration des consommateurs et validation de la compatibilité des déploiements.

#### 4. Documentation et tests de contrats

- OpenAPI décrit les endpoints et schémas de chaque version REST supportée. Les schémas d’événements/webhooks disposent d’une documentation versionnée distincte, avec exemples synthétiques et règles de validation.
- Les tests de contrats couvrent les requêtes/réponses, erreurs, champs requis/facultatifs, valeurs nulles, extensions additives, compatibilité, versions inconnues et comportements incompatibles.
- Les tests de webhooks couvrent la version d’enveloppe et de schéma, la signature, l’anti-rejeu, l’idempotence, les doublons, les événements anciens et les consommateurs en coexistence.
- La CI vérifie les changements de contrat et signale les ruptures incompatibles ; toute évolution majeure nécessite une mise à jour explicite des contrats, de la documentation et des tests d’intégration avec EventLink.
- Le préfixe de version initial, les conventions exactes de nommage, les schémas d’événements, la période de coexistence, la stratégie de dépréciation et les règles de compatibilité détaillées seront formalisés dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** API REST versionnée par majeure dans le chemin (`/api/v1`) ; schémas de webhooks/événements dotés de leur propre version explicite ; changements compatibles uniquement additifs et non ambigus ; changements incompatibles sous nouvelle version ; documentation OpenAPI et tests de contrats ; période de coexistence et dépréciation avant retrait d’une version. Les conventions exactes et contrats seront détaillés dans les scénarios de l’étape 4 puis valider à l’étape 5.


### 17.51 Format standardisé des erreurs API — Problem Details (RFC 9457)

**Décision validée le 13 décembre 2026 :** les erreurs HTTP de l’API Opportunity Agent suivent le format Problem Details défini par la RFC 9457, avec le type de média `application/problem+json`. Ce format fournit une enveloppe commune aux erreurs techniques et métier tout en conservant le code HTTP approprié. Il permet à EventLink de traiter les erreurs de manière déterministe sans dépendre des messages internes de FastAPI ou des exceptions Python.

#### 1. Structure commune

- Les réponses d’erreur utilisent les membres standard `type`, `title`, `status`, `detail` et `instance` selon leur pertinence et les règles de la RFC 9457.
- Le champ d’extension `code` porte un code machine stable et documenté, par exemple `OPPORTUNITY_NOT_FOUND`, `VALIDATION_ERROR` ou `RATE_LIMIT_EXCEEDED`. Les clients ne doivent pas prendre de décision en analysant le texte de `title` ou `detail`.
- Le champ d’extension `request_id` fournit un identifiant de corrélation permettant de relier la réponse aux journaux et traces côté serveur. Il ne doit contenir ni identifiant personnel ni secret.
- Les erreurs de validation peuvent exposer une liste structurée et limitée des champs concernés, avec un chemin et un motif compréhensible, sans recopier de valeur sensible reçue dans la requête. La forme exacte de cette extension sera documentée dans le contrat API.
- Le champ `status` correspond exactement au statut HTTP envoyé. Les en-têtes HTTP pertinents, notamment `Retry-After` en cas de limitation ou d’indisponibilité temporaire, restent présents en complément du corps Problem Details.
- Le champ `instance` identifie l’occurrence de l’erreur ou sa ressource de requête sans inclure de paramètres ou données sensibles issus de l’URL.

#### 2. Codes d’erreur et sémantique HTTP

- Les codes métier sont stables, uniques dans leur domaine et documentés dans le contrat de l’API. Ils permettent de distinguer les cas comme ressource absente, conflit, permission refusée, état incompatible, quota atteint ou dépendance indisponible.
- Le statut HTTP exprime la classe de résultat conformément à la sémantique HTTP : erreur de requête, authentification/autorisation, ressource absente, conflit, limitation, erreur serveur ou indisponibilité temporaire. Un code métier spécifique ne remplace pas le statut HTTP.
- Les erreurs connues et attendues sont converties en réponses explicites ; les exceptions imprévues sont transformées en erreur serveur générique sans fuite d’information interne.
- Les réponses d’erreur sont versionnées avec le contrat REST concerné. Les extensions et leurs règles de compatibilité sont documentées ; un changement incompatible suit la politique de versionnement de la section 17.50.

#### 3. Sécurité et confidentialité

- Aucune réponse ne contient de traceback, chemin local, requête SQL, nom interne de service, secret, jeton, contenu brut de fournisseur ou détail d’infrastructure.
- `detail` fournit une explication sûre, limitée et utile à l’appelant ; les diagnostics techniques complets restent dans les journaux protégés et sont liés par `request_id`.
- Les valeurs sensibles de champs invalides ne sont pas reproduites. Les erreurs de validation évitent de renvoyer un corps de requête ou des données personnelles.
- Les identifiants de corrélation sont créés ou propagés après validation de leur format et ne peuvent pas être utilisés pour injecter des données arbitraires dans les journaux.
- Le même format s’applique aux erreurs de validation Pydantic, authentification/permissions, limitation de débit, conflits métier et dépendances, avec un code stable adapté au domaine.

#### 4. Documentation et tests

- OpenAPI décrit les réponses Problem Details et les codes d’erreur attendus pour chaque endpoint, y compris les statuts et en-têtes pertinents. Les réponses imprévues restent bornées et conformes au format générique défini.
- Les tests de contrat vérifient le type de contenu, la structure standard, la cohérence entre `status` et le statut HTTP, la stabilité des codes, la présence de `request_id`, les erreurs de validation, les réponses 401/403/404/409/422/429/5xx pertinentes et les en-têtes de reprise.
- Des tests de sécurité vérifient l’absence de traceback, chemin local, jeton, secret, valeur sensible d’entrée et détail interne dans les réponses et journaux exposés.
- Les règles de génération/propagation des identifiants, catalogue des codes, structure détaillée des erreurs de validation et mapping des exceptions FastAPI seront définis à l’étape 5, puis formalisés dans les contrats de l’étape 4.

**Périmètre initial :** toutes les erreurs HTTP de l’API suivent Problem Details (RFC 9457) avec `application/problem+json`, codes machine stables, statut HTTP cohérent et identifiant de corrélation `request_id`. Les réponses restent sûres et ne divulguent ni exceptions internes, ni secrets, ni valeurs sensibles. OpenAPI et les tests de contrats définissent le mapping des statuts, des codes et des extensions.


### 17.52 Gestion des dates, heures et fuseaux horaires

**Décision validée le 13 décembre 2026 :** les instants absolus sont normalisés et stockés en UTC dans PostgreSQL, tandis que les fuseaux sont représentés par leurs identifiants IANA. Les dates calendaires sans heure sont conservées comme des dates et ne sont pas converties artificiellement en instants UTC. La provenance temporelle et les ambiguïtés des sources sont conservées afin de ne pas modifier le sens d’une échéance internationale.

#### 1. Stockage et représentation

- Tout instant précis (date et heure correspondant à un moment réel) est manipulé sous forme de datetime conscient du fuseau (`timezone-aware`) et stocké en PostgreSQL dans un champ `TIMESTAMPTZ`, normalisé en UTC. Les datetimes naïfs sont interdits aux frontières métier et doivent être rejetés ou explicitement interprétés selon un contrat documenté.
- Le fuseau d’origine ou le fuseau utilisé pour interpréter l’instant est conservé séparément lorsque nécessaire, car `TIMESTAMPTZ` ne préserve pas le nom du fuseau IANA initial. Les données de provenance peuvent inclure la valeur textuelle d’origine de la source, l’identifiant IANA et la règle d’interprétation.
- Les échéances définies par une date seule (sans heure connue) sont stockées comme dates calendaires, par exemple avec le type PostgreSQL `DATE`, et accompagnées du contexte géographique/fuseau connu lorsqu’il est pertinent. Elles ne sont pas transformées automatiquement en `00:00 UTC` ni en fin de journée UTC.
- Lorsqu’une date limite sans heure doit être convertie en instant de clôture, la politique métier explicite (par exemple fin du jour local de l’organisme émetteur) doit être établie à partir de la source ou d’une règle documentée. En l’absence de contexte suffisant, l’ambiguïté est conservée et signalée plutôt que devinée.
- Les dates et heures originales collectées sont conservées séparément de leur représentation normalisée lorsque cela est utile pour la traçabilité et la correction ultérieure.

#### 2. Fuseaux horaires et conversion

- Les fuseaux sont identifiés par les noms de la base IANA (par exemple `Africa/Porto-Novo`, `Europe/Paris` ou `America/New_York`) ; les décalages fixes tels que `UTC+1` ne remplacent pas un identifiant de zone lorsqu’une règle civile est nécessaire.
- Les conversions entre UTC et heure locale sont réalisées avec une bibliothèque compatible avec la base IANA, notamment `zoneinfo` de Python, et avec une version de données de fuseau disponible et maîtrisée dans l’environnement d’exécution.
- L’heure d’affichage est déterminée à partir du contexte explicitement associé à l’utilisateur, à l’organisme ou à l’opportunité. Un fuseau ne doit pas être déduit uniquement de la langue, du domaine Web ou de la nationalité supposée.
- Les sources qui n’indiquent pas leur fuseau sont traitées selon des règles de confiance documentées : conserver le texte source, le fuseau supposé éventuel, la justification et un niveau de confiance ; ne pas inventer une heure locale certaine.
- Les fuseaux avec changements d’heure saisonniers peuvent comporter des heures locales ambiguës ou inexistantes. L’interprétation doit suivre une règle explicite et testée ; à défaut, l’information est marquée ambiguë et nécessite une vérification.

#### 3. Planification et comparaison des échéances

- APScheduler utilise des dates/heures conscientes du fuseau et des identifiants IANA pour les tâches récurrentes définies selon l’heure civile d’un territoire. Les occurrences calculées sont persistées avec un instant UTC de référence et le contexte de planification pertinent.
- Les tâches déclenchées à un instant absolu sont planifiées en UTC ; les tâches récurrentes définies selon une heure locale utilisent le fuseau IANA associé et une politique explicite pour les changements d’heure.
- Les calculs de délais, d’expiration et de temps restant utilisent les instants UTC ; les dates calendaires de validité ou échéances sans heure sont comparées dans leur contexte de date et de fuseau, sans conversion implicite en instant.
- Les événements, webhooks et journaux techniques utilisent des horodatages cohérents et normalisés, tout en préservant le contexte temporel métier nécessaire à la provenance et à l’affichage.
- Les règles de date limite (inclusivité du jour final, heure de clôture, fuseau de l’organisme, jours fériés éventuels) sont des règles métier à formaliser ; le simple stockage en UTC ne suffit pas à les déterminer.

#### 4. Validation et tests

- Les schémas Pydantic valident les formats ISO 8601 et distinguent les dates seules, les datetimes avec décalage explicite et les valeurs locales nécessitant un fuseau. Les cas non conformes ou ambigus sont rejetés ou signalés selon le contrat.
- Les tests couvrent les conversions UTC/locales, les décalages, les changements d’heure saisonniers, les heures ambiguës/inexistantes, les dates sans heure, les échéances aux frontières du jour, les sources sans fuseau et les tâches APScheduler récurrentes.
- La version de la base IANA/tzdata disponible dans les images et environnements doit être maîtrisée et mise à jour de manière contrôlée afin de refléter les changements légaux de fuseaux.
- Les conventions de champs, fuseau par défaut, politique des dates sans heure, seuils de confiance, résolution des ambiguïtés, version tzdata et contrats d’API seront définis dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** instants absolus stockés en UTC dans PostgreSQL (`TIMESTAMPTZ`) ; dates seules conservées comme dates (`DATE`) ; identifiants IANA pour les fuseaux ; `zoneinfo` pour les conversions ; conservation de la provenance et signalement des zones inconnues/ambiguës ; APScheduler configuré avec des datetimes conscients du fuseau. Les règles précises d’interprétation et de clôture des échéances restent à formaliser et tester.


### 17.53 Identifiants internes — UUIDv7

**Décision validée le 13 décembre 2026 :** UUIDv7 est retenu comme format initial des identifiants primaires des principales entités internes d’Opportunity Agent, notamment opportunités canoniques, sources, tâches, événements, synchronisations et enregistrements opérationnels lorsque leur nature le permet. PostgreSQL utilise son type natif `UUID`. Les identifiants restent propres à chaque service et sont opaques dans les échanges avec EventLink.

#### 1. Génération et stockage

- Si le projet retient Python 3.14 ou une version ultérieure compatible, les identifiants UUIDv7 sont générés par `uuid.uuid7()` de la bibliothèque standard ; aucune dépendance UUID tierce n’est alors ajoutée. Ce choix est conditionnel à la version Python minimale effectivement verrouillée après les tests de compatibilité de l’ensemble du socle. Python 3.12, présent actuellement sur la machine de développement, ne fournit pas cette fonction standard.
- PostgreSQL stocke les identifiants dans le type `UUID`, avec contraintes de clé primaire ou étrangère selon le modèle relationnel. Les représentations textuelles suivent la forme canonique standard.
- La composante temporelle d’UUIDv7 fournit un ordre approximatif utile à l’insertion et à l’indexation, mais ne garantit ni une séquence strictement monotone, ni l’ordre exact d’événements concurrents, ni une horloge parfaitement synchronisée. Les règles métier d’ordre reposent sur des horodatages et séquences dédiés lorsque nécessaires.
- Les index et clés UUID sont choisis de façon cohérente entre les tables liées ; les performances d’insertion, de stockage et de recherche seront évaluées sur le volume attendu.
- Les identifiants UUIDv7 ne sont pas utilisés comme secrets, jetons d’authentification, preuve d’autorisation ou mécanisme d’accès à une ressource. La connaissance d’un identifiant ne confère aucun droit.
- Comme UUIDv7 révèle une information temporelle approximative, les identifiants ne sont pas considérés comme anonymes ou secrets ; les données sensibles ne doivent pas être encodées dans leur construction.

#### 2. Frontière entre EventLink et Opportunity Agent

- Chaque service conserve son propre identifiant interne. Aucun identifiant de base de données interne d’EventLink n’est utilisé comme clé primaire de l’agent, ni inversement.
- Les contrats REST et événements échangent des références opaques et versionnées selon les règles d’intégration ; les correspondances vers les identifiants externes sont conservées explicitement dans des champs ou tables de mapping dédiés.
- Les UUID externes fournis par un autre service sont validés et traités comme des références étrangères opaques ; ils ne sont pas supposés appartenir au même espace d’identifiants ni être des UUIDv7.
- Les identifiants d’événement, de tâche et d’opération restent stables lors des reprises et réconciliations. Les clés d’idempotence métier demeurent distinctes des UUID primaires : créer un nouvel UUID ne rend pas une opération répétée idempotente.

#### 3. Usage et compatibilité

- UUIDv7 est le choix par défaut pour les nouvelles entités persistantes internes, sauf justification documentée en faveur d’un autre type (clé naturelle, identifiant externe imposé ou identifiant propre à un protocole).
- Les identifiants existants ne sont pas régénérés ni convertis automatiquement lors d’une migration de schéma ; toute migration d’identifiants doit préserver les références, l’historique et les contrats.
- Les identifiants destinés aux URL publiques sont opaques et ne remplacent pas les contrôles d’accès, les vérifications de propriété ou les permissions au niveau de la ressource.
- Les identifiants de corrélation, d’événement, de tâche et de domaine peuvent utiliser le même format, mais leurs domaines et cycles de vie restent distincts et explicitement documentés.

#### 4. Vérification et détails à verrouiller

- Les tests vérifient le parsing, la validation, l’unicité dans les scénarios concurrents, le stockage/rechargement PostgreSQL, les clés étrangères, la sérialisation JSON/API et la compatibilité des contrats.
- Les tests ne supposent pas un ordre strict des UUIDv7 pour départager des événements ayant des horodatages proches ; les règles de tri métier utilisent des champs temporels ou séquences appropriés.
- La stratégie de génération, la bibliothèque ou version Python, le moment de création, les conventions par entité, l’indexation et les éventuels identifiants de test seront définis à l’étape 5 et vérifiés avec les versions retenues.

**Périmètre initial :** UUIDv7 pour les identifiants primaires des principales entités internes ; stockage PostgreSQL `UUID` ; identifiants propres à chaque service et opaques dans les échanges ; mapping explicite des références externes ; aucune utilisation comme secret ou autorisation ; idempotence conservée indépendamment. La bibliothèque, la version et les conventions précises seront fixées à l’étape 5.


### 17.54 Génération des UUIDv7 — bibliothèque standard Python

**Décision validée le 13 décembre 2026 :** la décision 17.63 retient Python 3.14 comme ligne de runtime initiale ; les UUIDv7 sont donc générés avec `uuid.uuid7()`, fourni par la bibliothèque standard depuis Python 3.14. Aucune dépendance tierce n’est ajoutée pour cette fonction. La validation de l’ensemble des dépendances à l’étape 5 reste requise, mais la version de runtime n’est plus un choix ouvert.

#### 1. Règle de génération

- Le code applicatif utilise l’interface standard `uuid.uuid7()` pour créer les identifiants UUIDv7 des entités internes concernées par la décision 17.53.
- La génération est centralisée derrière une frontière interne simple afin de conserver un point de contrôle pour les tests, les conventions de domaine et une éventuelle évolution future. Cette frontière ne doit pas masquer l’absence de support de la fonction dans la version Python retenue.
- La version exacte de Python est déclarée par les métadonnées du projet et les environnements reproductibles ; les versions locales, CI et production doivent respecter le minimum retenu.
- La machine de développement dispose actuellement de Python 3.12.8, qui ne fournit pas `uuid.uuid7()` dans sa bibliothèque standard. Aucun code dépendant de cette fonction ne doit être exécuté sur cet environnement avant l’adoption effective de Python 3.14+ ou la mise en place d’un environnement projet compatible.

#### 2. Condition de compatibilité

- Python 3.14 est la ligne minimale retenue par la décision 17.63. La matrice de compatibilité de FastAPI, SQLAlchemy, Alembic, Psycopg, Dramatiq, APScheduler, des outils IA, des connecteurs et des dépendances natives est encore exécutée à l’étape 5 ; un blocage réel imposerait une nouvelle décision explicite sur le runtime et le générateur UUID.
- Si ces vérifications imposent une version Python antérieure à 3.14, l’utilisation de `uuid.uuid7()` standard est reportée et le générateur doit être réévalué explicitement. Aucun UUIDv4 ne doit être substitué silencieusement si le contrat métier exige UUIDv7.
- Une éventuelle solution de remplacement pour Python antérieur à 3.14 devra être choisie, versionnée et testée dans une décision dédiée ; elle ne sera pas ajoutée implicitement à cette décision.

#### 3. Vérification

- Les tests vérifient la version Python minimale, la disponibilité de `uuid.uuid7()`, la génération et le parsing, l’unicité en conditions concurrentes, la sérialisation et le stockage PostgreSQL `UUID`.
- Les tests ne supposent pas un ordre strictement monotone des UUID ni une chronologie métier exacte.
- La version Python finale, les versions supportées dans CI et production, et les commandes de création/synchronisation de l’environnement seront verrouillées à l’étape 5 après validation de compatibilité.

**Périmètre initial :** Python 3.14 étant retenu comme ligne minimale, utiliser `uuid.uuid7()` sans dépendance externe. La compatibilité générale du socle reste à tester à l’étape 5. Le Python global 3.12.8 actuellement installé sur la machine de développement n’est pas modifié ; un environnement projet séparé en 3.14.11 sera créé lors de l’étape 5.


### 17.55 Gestion des pools de connexions PostgreSQL — SQLAlchemy

**Décision validée le 13 décembre 2026 :** les connexions PostgreSQL sont gérées par des pools SQLAlchemy bornés, dimensionnés et configurés par processus applicatif. L’API FastAPI, les workers Dramatiq et le Scheduler ne partagent ni sessions ni connexions simultanément entre tâches concurrentes. Aucun PgBouncer n’est ajouté au socle initial ; son éventuelle introduction dépendra de mesures démontrant un besoin réel.

#### 1. Pools et cycle de vie

- Chaque processus applicatif possède son propre moteur SQLAlchemy et son propre pool, configuré selon son rôle et sa concurrence effective. Les sessions ne sont jamais globales ni partagées entre requêtes, tâches ou threads concurrents.
- Les sessions et transactions ont une durée limitée au travail de base de données nécessaire ; elles sont systématiquement fermées ou libérées en fin d’opération, y compris en cas d’exception ou d’annulation.
- Les connexions ne sont pas conservées pendant des appels réseau externes, des traitements IA ou des attentes longues dans RabbitMQ. Les transactions sont aussi courtes que possible.
- La configuration du pool borne la taille persistante et les connexions supplémentaires autorisées (`pool_size`, `max_overflow` ou mécanismes équivalents selon le mode synchrone/asynchrone). Les paramètres exacts sont définis par processus et par environnement.
- Les timeouts de connexion et d’acquisition d’une connexion sont explicites. `pool_pre_ping` ou un mécanisme équivalent peut vérifier une connexion avant réutilisation lorsque cela est utile ; `pool_recycle` est configuré uniquement en fonction des limites réelles du réseau ou du serveur.
- Les processus qui créent des sous-processus ne réutilisent pas un pool hérité après fork ; les moteurs et connexions sont initialisés dans le bon cycle de vie du processus.

#### 2. Budget global de connexions

- Le nombre maximal de connexions potentielles est calculé à l’échelle de tout le déploiement : nombre maximal d’instances API, nombre de workers et processus Dramatiq, Scheduler, processus de migration, tâches d’administration, supervision et autres clients PostgreSQL.
- Le calcul prend en compte, pour chaque processus, la taille du pool et les connexions supplémentaires possibles, puis réserve une marge explicite pour PostgreSQL, l’administration et les opérations de maintenance.
- Le total théorique et le total réellement ouvert sont comparés à `max_connections` de PostgreSQL ; les limites ne sont pas définies séparément sans tenir compte du nombre de processus et de réplicas.
- La montée en charge horizontale ou l’augmentation de la concurrence des workers nécessite de recalculer le budget global avant déploiement. Une augmentation du nombre de workers ne doit pas entraîner une multiplication incontrôlée des connexions.
- Les migrations Alembic utilisent un mode d’accès et un nombre de connexions adaptés à l’exécution unique, sans ouvrir inutilement un pool applicatif complet.

#### 3. Surveillance et comportement sous saturation

- Les métriques suivent les connexions en cours, les connexions inactives disponibles, les acquisitions en attente, les timeouts de pool, les erreurs de connexion et la durée des transactions lorsque mesurable.
- Une saturation de pool déclenche un échec ou une attente bornée et observable ; l’application ne crée pas indéfiniment de nouvelles connexions et n’effectue pas de reprises immédiates incontrôlées.
- Les connexions inactives sont rendues au pool après chaque opération. Les fuites de sessions, transactions trop longues et tâches conservant une connexion pendant une attente externe sont détectées par les tests et métriques.
- Les pools synchrones et asynchrones, s’ils coexistent, sont dimensionnés séparément et tous deux inclus dans le budget global du serveur.

#### 4. PgBouncer et critères d’évolution

- PgBouncer n’est pas inclus au démarrage. Les pools SQLAlchemy directs sont privilégiés tant que leur nombre reste contrôlable et que les mesures montrent une utilisation saine de PostgreSQL.
- PgBouncer peut être étudié si le nombre de connexions courtes devient élevé, si les processus/instances se multiplient, si la mémoire PostgreSQL est affectée ou si les pools directs ne répondent plus au besoin.
- Toute introduction de PgBouncer doit préciser le mode de pooling (session/transaction/statement selon compatibilité), les effets sur les transactions, prepared statements, advisory locks, migrations et fonctionnalités PostgreSQL utilisées. Elle nécessite des essais de compatibilité et de charge avant adoption.

#### 5. Tests et paramètres à fixer

- Les tests couvrent la libération de session en succès et en erreur, les transactions interrompues, les limites du pool, les acquisitions concurrentes, les timeouts, les redémarrages de workers et l’absence de connexion conservée pendant un appel externe.
- Les tests d’intégration vérifient le budget cumulé lorsque API, workers, Scheduler et migrations fonctionnent simultanément sur PostgreSQL.
- Les tailles de pool, overflow, timeouts, pré-ping/recycle, nombre maximal d’instances et de workers, marge d’administration et alertes seront calculés à l’étape 5 à partir de `max_connections`, des ressources et des scénarios de charge Locust.

**Périmètre initial :** pools SQLAlchemy bornés et indépendants par processus, sessions courtes et non partagées, budget global calculé sur tous les processus et réplicas, timeouts explicites et surveillance de la saturation ; pas de PgBouncer au départ. Son introduction sera réévaluée uniquement sur la base de mesures et après tests de compatibilité.


### 17.56 Modes d’accès PostgreSQL — SQLAlchemy synchrone et asynchrone

**Décision validée le 13 décembre 2026 :** le mode d’accès à PostgreSQL est adapté au modèle d’exécution de chaque composant. L’API FastAPI utilise SQLAlchemy asynchrone (`AsyncEngine`/`AsyncSession`) pour les chemins réseau asynchrones ; les workers Dramatiq utilisent SQLAlchemy synchrone (`Engine`/`Session`) par défaut, car leurs tâches sont synchrones ; le Scheduler utilise également le mode synchrone par défaut. Les migrations Alembic disposent d’une connexion dédiée conforme à leur procédure d’exécution unique. Psycopg 3 est le pilote PostgreSQL retenu pour les deux modes.

#### 1. API FastAPI — accès asynchrone

- Les endpoints et services API qui effectuent des opérations DB dans un parcours `async` utilisent `AsyncSession` et le pilote asynchrone Psycopg 3 (`psycopg` en mode async) afin de ne pas bloquer la boucle d’événements.
- Les sessions sont créées pour la durée d’une unité de travail/requête, puis fermées systématiquement ; elles ne sont jamais partagées entre requêtes ou tâches concurrentes.
- Les transactions sont courtes et ne restent pas ouvertes pendant des appels réseau externes, des traitements IA ou des attentes de tâches.
- Les accès synchrones éventuellement nécessaires sont isolés dans un chemin d’exécution adapté et ne bloquent pas la boucle d’événements. Une fonction ne devient pas `async` uniquement pour l’apparence si elle appelle des bibliothèques bloquantes.

#### 2. Workers Dramatiq — accès synchrone par défaut

- Les acteurs Dramatiq sont synchrones par défaut et utilisent `Engine`/`Session` SQLAlchemy synchrones avec Psycopg 3 en mode sync.
- Chaque tâche ouvre et ferme sa propre session/unité de travail ; aucune session ou connexion n’est conservée dans un état global partagé entre messages.
- Les transactions restent limitées aux opérations PostgreSQL nécessaires. Les appels aux fournisseurs externes, traitements IA et attentes sont exécutés hors transaction, puis le résultat est persisté dans une transaction distincte lorsque cela convient au workflow.
- Si un composant asynchrone spécifique est introduit ultérieurement dans un worker, il doit disposer d’un cycle de vie et d’un moteur asynchrones correctement isolés ; il ne doit pas mélanger les API sync/async au sein d’une même session.

#### 3. Scheduler et migrations

- APScheduler utilise l’accès SQLAlchemy synchrone par défaut pour ses opérations métier, dans un pool dédié et borné, compte tenu du fonctionnement initial du processus Scheduler.
- Alembic est exécuté par l’étape de migration dédiée et unique. La connexion et le mode (sync ou async) sont configurés explicitement pour la commande de migration ; ils ne sont pas hérités d’un moteur FastAPI ou worker déjà démarré.
- Les scripts et commandes d’administration suivent un mode explicitement défini et créent leur moteur/session dans le bon cycle de vie.

#### 4. Cohérence, pools et tests

- Les modes sync et async utilisent les mêmes modèles SQLAlchemy et règles métier, mais des moteurs, pools, sessions et cycles de vie distincts. Les objets `Session` et `AsyncSession` ne sont jamais interchangeables.
- Les pools synchrones et asynchrones restent indépendants par processus et sont tous inclus dans le budget global de connexions PostgreSQL établi à la décision 17.55.
- Les dépendances FastAPI gèrent le cycle de vie des `AsyncSession` ; les workers et Scheduler utilisent des gestionnaires de contexte/cleanup équivalents garantissant la fermeture même en cas d’exception ou d’annulation.
- Les tests couvrent les deux modes avec PostgreSQL réel, l’ouverture/fermeture des sessions, les transactions, les timeouts, la concurrence, les exceptions et l’absence de partage de session entre unités de travail.
- Les versions Psycopg/SQLAlchemy, les URL de connexion sync/async, l’organisation des modules, la stratégie de transaction et les commandes Alembic seront fixées et validées dans l’arborescence et l’environnement reproductible de l’étape 5.

**Périmètre initial :** FastAPI asynchrone avec `AsyncSession` ; workers Dramatiq synchrones avec `Session` ; APScheduler synchrone par défaut ; Alembic avec une connexion dédiée ; Psycopg 3 pour les modes sync et async. Les pools restent distincts et bornés, avec sessions non partagées et transactions courtes.


### 17.57 Isolation des transactions PostgreSQL — READ COMMITTED

**Décision validée le 13 décembre 2026 :** `READ COMMITTED` est retenu comme niveau d’isolation par défaut pour les transactions PostgreSQL. Les opérations métier sensibles s’appuient sur des transactions atomiques, des contraintes d’intégrité et d’unicité, ainsi que des verrous ciblés ou des mécanismes de concurrence explicites lorsque leur invariance l’exige. Le niveau `SERIALIZABLE` n’est pas appliqué globalement ; il ne sera envisagé que pour un cas métier précis dont les garanties ne peuvent être obtenues de façon plus simple et dont les conflits/reprises sont maîtrisés.

#### 1. Niveau par défaut

- Les connexions applicatives PostgreSQL utilisent `READ COMMITTED`, sauf exception documentée et testée pour une opération particulière.
- Chaque instruction lit les données validées avant le début de cette instruction ; une transaction peut donc observer des changements validés par d’autres transactions entre deux instructions. Le code métier ne doit pas supposer un instantané immuable sur toute la transaction.
- Les transactions restent courtes et n’englobent pas d’appels réseau, de traitements IA ou d’attentes de tâches externes.

#### 2. Garanties pour les opérations concurrentes

- Les transitions d’état et mises à jour critiques sont effectuées dans des transactions atomiques, avec des conditions explicites dans les instructions `UPDATE` lorsque cela évite une lecture-modification-écriture vulnérable. Le nombre de lignes affectées est vérifié.
- Les contraintes `UNIQUE`, `FOREIGN KEY`, `CHECK` et `NOT NULL` sont utilisées pour faire respecter les invariants au niveau de la base, et non uniquement dans le code applicatif.
- Les clés d’idempotence et contraintes d’unicité empêchent les créations ou traitements métier en double ; un UUID de ressource seul ne constitue pas une protection contre les doublons.
- Les verrous de lignes (`SELECT ... FOR UPDATE`) ou verrous consultatifs ne sont utilisés que lorsqu’une ressource partagée doit être sérialisée. Leur portée, ordre d’acquisition et durée sont limités afin de réduire les interblocages.
- Les opérations qui exigent un compteur, quota ou solde cohérent utilisent une mise à jour atomique ou un verrou adapté et vérifient explicitement les conditions de seuil.
- Les interblocages et conflits de concurrence sont gérés avec une reprise bornée et sélective de la transaction entière lorsque l’opération est sûre à rejouer ; aucune reprise automatique aveugle n’est autorisée.

#### 3. Cas métier à couvrir

- Idempotence des requêtes et événements entrants, avec contrainte d’unicité sur la clé et le périmètre métier appropriés.
- Transitions d’état des opportunités et synchronisations, avec contrôle de l’état attendu et détection des mises à jour concurrentes.
- Réservation et consommation de quotas, avec contrôle atomique des limites et absence de dépassement sous concurrence.
- Création/mise à jour des enregistrements liés, avec intégrité référentielle et opérations atomiques lorsque plusieurs écritures doivent réussir ou échouer ensemble.
- Prise en charge et acquittement des tâches, sans conserver de transaction ouverte pendant leur exécution longue.

#### 4. Usage exceptionnel de niveaux plus forts

- `SERIALIZABLE` peut être évalué pour une transaction précise si les invariants ne peuvent pas être garantis par contraintes, mises à jour atomiques ou verrous ciblés.
- Toute utilisation de `SERIALIZABLE` doit définir les erreurs de sérialisation possibles, une stratégie de reprise bornée de la transaction entière et des tests de concurrence réalistes.
- Le choix d’un niveau d’isolation supérieur ne remplace pas les contraintes d’intégrité, les clés d’idempotence ou la conception correcte des transactions.

#### 5. Vérification

- Les tests d’intégration PostgreSQL exécutent des transactions concurrentes pour vérifier l’absence de doublons, de dépassement de quotas et de transitions d’état incohérentes.
- Les tests couvrent les conflits d’écriture, interblocages, timeouts, rollback et reprises contrôlées.
- Les tests doivent utiliser PostgreSQL réel pour les garanties propres au moteur ; SQLite ou des mocks ne suffisent pas à valider les comportements de verrouillage et d’isolation PostgreSQL.
- Les contraintes exactes, index, verrous, niveaux d’isolation par transaction et politiques de retry seront définis dans les contrats et workflows de l’étape 4.

**Périmètre initial :** `READ COMMITTED` par défaut ; transactions atomiques et courtes ; contraintes d’intégrité et d’unicité ; mises à jour conditionnelles et verrous ciblés pour les invariants métier ; reprises bornées des conflits transitoires ; `SERIALIZABLE` uniquement après justification, conception et tests dédiés.


### 17.58 Gouvernance et vérification des migrations PostgreSQL — Alembic

**Décision validée le 13 décembre 2026 :** toute évolution du schéma PostgreSQL est livrée sous forme de révision Alembic versionnée, examinée et testée. Les migrations sont exécutées par une étape de déploiement dédiée et unique ; elles ne sont jamais lancées au démarrage de FastAPI, des workers Dramatiq ou d’APScheduler. Cette décision précise la gouvernance, les contrôles de qualité et la compatibilité progressive déjà retenus en 17.49.

#### 1. Historique et responsabilité des révisions

- Chaque changement de schéma est représenté par une révision Alembic versionnée et conservée dans Git ; aucune modification manuelle non tracée du schéma n’est considérée comme un déploiement normal.
- Les identifiants de révision et la chaîne de dépendances sont vérifiés ; la cible normale est une seule tête Alembic. Les branches de migration parallèles nécessitent une révision de fusion explicite et testée.
- Les migrations générées par autogenerate sont des propositions : elles sont toujours relues et corrigées avant validation. Les opérations de données, contraintes, index, renommages et suppressions doivent être vérifiés explicitement.
- Les révisions décrivent le changement de schéma et, si nécessaire, la transformation des données avec un périmètre, des préconditions et des postconditions documentés.

#### 2. Exécution unique et contrôlée

- Un seul exécuteur de migration peut agir sur une base donnée pendant un déploiement. Le pipeline sérialise les déploiements et utilise un verrou de coordination adapté, avec libération garantie en cas d’échec.
- Avant une migration à risque, la sauvegarde requise doit être récente, vérifiée et restaurable selon la procédure définie en 17.46 ; une simple présence de fichier de sauvegarde ne suffit pas.
- L’exécuteur vérifie la base cible, la révision Alembic courante et la révision attendue, puis contrôle le résultat après application. Une base à une révision inattendue bloque le déploiement et déclenche un diagnostic plutôt qu’une correction implicite.
- Les délais de verrouillage et d’exécution sont bornés lorsque cela est compatible avec l’opération. Les migrations coûteuses ou susceptibles de bloquer des tables sont planifiées avec une stratégie opérationnelle adaptée et surveillées.
- Les migrations ne sont jamais exécutées implicitement par les processus applicatifs, y compris après redémarrage ou mise à l’échelle horizontale.

#### 3. Compatibilité progressive des versions

- Les changements qui touchent des champs ou contrats utilisés par plusieurs versions de l’application suivent autant que possible le modèle expand–migrate–contract : ajout compatible, déploiement du code qui sait lire/écrire le nouveau format, migration ou retour arrière des données, puis suppression différée de l’ancien format.
- Une colonne, table, contrainte ou valeur encore utilisée par une ancienne instance API ou un ancien worker ne peut pas être supprimée au cours du même déploiement qui introduit le remplacement.
- Les workers et tâches déjà en attente sont pris en compte : leur code doit pouvoir traiter les schémas compatibles pendant la fenêtre de coexistence, ou leur exécution est drainée/coordonnée avant la migration incompatible.
- Les opérations de backfill sont bornées, observables et reprenables ; elles ne doivent pas immobiliser une transaction globale pendant un traitement long. Les progrès, lots traités et éventuelles erreurs sont traçables.

#### 4. Migrations de données et opérations sensibles

- Les migrations de données définissent les règles de conversion, les valeurs nulles ou inconnues, le traitement des doublons et les invariants à vérifier avant et après transformation.
- Les opérations destructrices (suppression ou écrasement de données, changement irréversible de représentation, suppression de colonne/table) exigent une revue explicite, une sauvegarde restaurable et un plan de récupération accepté.
- Les opérations PostgreSQL qui ne peuvent pas être exécutées dans une transaction standard, telles que certaines créations d’index concurrents, sont isolées et déclarées selon les contraintes Alembic/PostgreSQL applicables ; aucune instruction incompatible avec le mode transactionnel n’est glissée dans une migration ordinaire.
- Un downgrade n’est proposé que si sa sûreté est démontrée et testée. En production, une migration déjà appliquée n’est pas annulée aveuglément ; une correction en avant ou une restauration contrôlée est privilégiée selon l’incident.

#### 5. Tests et critères d’acceptation

- La CI exécute les migrations sur PostgreSQL réel, au minimum depuis une base vierge jusqu’à la tête attendue, et depuis les révisions de départ encore supportées. SQLite ou des mocks ne valident pas les comportements spécifiques à PostgreSQL.
- Les tests couvrent l’application des révisions, les contraintes et index attendus, les transformations de données, les invariants métier, les révisions Alembic et la compatibilité avec les versions de code qui doivent coexister.
- Les migrations de données sont testées sur un jeu représentatif, avec vérification des volumes, des valeurs transformées et des postconditions ; les scripts de backfill doivent être sûrs à reprendre lorsque leur conception le permet.
- Le déploiement ne poursuit vers les nouvelles instances que si la migration aboutit et que la révision du schéma correspond à celle attendue par la version applicative. En cas d’échec, les nouvelles instances ne sont pas activées et l’incident est traité explicitement.

**Périmètre initial :** Alembic reste l’unique outil de migration SQLAlchemy ; une étape dédiée et sérialisée exécute les révisions ; autogenerate est toujours relu ; les tests utilisent PostgreSQL réel ; les changements suivent une compatibilité progressive ; les migrations destructrices nécessitent une sauvegarde vérifiée et une validation spécifique ; aucun processus API/worker/Scheduler ne migre au démarrage. Les commandes, verrous, matrices de révisions et critères CI seront définis à l’étape 5.


### 17.59 Contrôles de santé et disponibilité des composants

**Décision validée le 13 décembre 2026 :** les composants exposent ou publient des contrôles de santé adaptés à leur rôle, en distinguant l'initialisation, la vie du processus et sa capacité à accepter du travail. Les contrôles sont utilisés par Docker Compose et les mécanismes de supervision, sans confondre une panne de dépendance avec un processus mort.

#### 1. Trois états complémentaires

- **Startup :** indique si l'initialisation est terminée. Tant que cette sonde échoue, le service n'est pas considéré prêt ; une période de démarrage suffisante évite les redémarrages prématurés pendant les initialisations normales.
- **Liveness :** confirme que le processus est vivant et capable de répondre à un contrôle local léger. Elle ne dépend pas directement de PostgreSQL, RabbitMQ, QwenCloud, Brave Search ou d'un autre service distant ; une panne externe ne doit pas déclencher une boucle de redémarrages.
- **Readiness :** confirme que le composant peut accepter les responsabilités qui lui sont attribuées. Elle examine uniquement les dépendances nécessaires à ces responsabilités, avec des délais bornés et sans requêtes coûteuses.

#### 2. Contrôles par composant

- **API FastAPI :** expose des sondes distinctes de startup, liveness et readiness. La readiness vérifie PostgreSQL et la capacité de publier dans RabbitMQ lorsque les opérations qui acceptent du travail asynchrone sont activées. Une panne de fournisseur externe n'entraîne pas automatiquement l'indisponibilité globale de l'API ; les capacités concernées signalent leur état séparément et appliquent les mécanismes de repli prévus.
- **Workers Dramatiq :** leur santé tient compte de l'initialisation du worker, de sa connexion au broker, de l'accès PostgreSQL requis et de la progression de son exécution. Un worker bloqué ou incapable de consommer n'est pas considéré prêt simplement parce que son processus existe.
- **APScheduler :** un heartbeat ou état durable horodaté permet de vérifier que le processus unique attendu est actif et que ses déclenchements progressent. Une absence de heartbeat au-delà du seuil configuré déclenche une alerte ; elle ne doit pas provoquer le lancement concurrent d'un deuxième Scheduler sans mécanisme de coordination.
- **PostgreSQL :** le contrôle natif de disponibilité vérifie que le serveur accepte les connexions ; la supervision suit séparément saturation, connexions, verrous, espace disque et capacité de réponse aux opérations requises.
- **RabbitMQ :** les contrôles natifs vérifient l'état du broker et son aptitude à accepter les connexions ; la profondeur des files, les consommateurs, les messages non acquittés et les alarmes de ressources sont surveillés séparément.
- **Prometheus :** le scraping des métriques et l'état des cibles complètent les sondes de santé ; la disponibilité d'une cible de métriques ne remplace pas le contrôle fonctionnel du composant.

#### 3. Contrat des sondes et sécurité

- Les endpoints de santé de l'API utilisent des chemins distincts et stables sous le préfixe de santé, par exemple /health/startup, /health/live et /health/ready.
- Les réponses indiquent un statut HTTP cohérent avec le résultat de la sonde ; le détail des dépendances, des exceptions et des diagnostics internes reste réservé aux contrôles protégés et aux journaux internes.
- Les sondes utilisent des timeouts courts, des opérations légères et une fréquence maîtrisée. Elles n'effectuent ni recherche externe, ni appel IA, ni traitement complet de tâche, ni migration de schéma.
- Les secrets, URL internes, chaînes de connexion, traces d'exception et données personnelles ne sont jamais renvoyés dans une réponse de santé accessible publiquement.
- Les statuts de dépendances sont différenciés afin d'éviter qu'une seule panne non critique retire inutilement toutes les capacités du service.

#### 4. Intégration au déploiement et comportement en panne

- Docker Compose définit des healthchecks adaptés à chaque conteneur ; les dépendances avec condition: service_healthy peuvent ordonner le démarrage initial, mais ne remplacent ni la reconnexion applicative ni la gestion des pannes après démarrage.
- Une readiness négative retire le composant du trafic ou empêche l'attribution de nouveaux travaux lorsque le mécanisme d'orchestration le permet ; elle ne provoque pas à elle seule le redémarrage du processus.
- Une liveness négative persistante peut autoriser le redémarrage contrôlé du conteneur. Les délais initiaux, intervalles, seuils et fenêtres de grâce sont calibrés pour éviter les faux positifs et les cascades de redémarrages.
- Les workers différencient l'incapacité temporaire à consommer d'une tâche individuelle en échec ; les tâches sont conservées ou reprises selon les garanties RabbitMQ/Dramatiq et les règles d'idempotence.
- Les pannes de PostgreSQL ou RabbitMQ déclenchent des états de readiness et des alertes ciblés. Les circuits breakers, reprises et stratégies de repli des fournisseurs restent indépendants des sondes de processus.

#### 5. Vérification

- Les tests vérifient séparément les réponses startup, liveness et readiness, y compris lorsque PostgreSQL ou RabbitMQ est indisponible.
- Les tests démontrent qu'une dépendance externe défaillante ne provoque pas de faux échec de liveness, de redémarrage en boucle ou de perte de tâches.
- Les healthchecks Docker Compose sont exercés dans les scénarios de démarrage lent, arrêt, redémarrage, reconnexion et dépendance indisponible.
- Les seuils de heartbeat Scheduler/worker, les intervalles, timeouts, périodes de grâce, endpoints définitifs et les alertes seront définis à l'étape 5 puis calibrés lors des tests d'intégration et de charge.

**Périmètre initial :** trois contrôles distincts startup/liveness/readiness ; liveness indépendante des dépendances distantes ; readiness déterminée par les dépendances nécessaires à chaque rôle ; sondes légères et protégées ; healthchecks Docker Compose et suivi Prometheus ; aucun service externe de santé ajouté. Les paramètres exacts seront fixés à l'étape 5 et testés avant production.


### 17.60 Arrêt coordonné et drainage des tâches (graceful shutdown)

**Décision validée le 13 décembre 2026 :** l’arrêt d’un composant ou d’un conteneur suit un protocole explicite de drainage afin de terminer proprement les opérations en cours, de ne plus accepter de nouveau travail et de préserver la cohérence entre PostgreSQL, RabbitMQ et EventLink. SIGTERM déclenche l’arrêt gracieux ; SIGKILL n’est qu’une limite de dernier recours après expiration du délai accordé.

#### 1. Séquence générale d’arrêt

- Le processus entre dans un état d’arrêt et cesse d’accepter de nouvelles requêtes ou de nouveaux travaux selon son rôle.
- La readiness devient négative avant le drainage effectif afin que le trafic et les nouvelles attributions soient détournés lorsque l’infrastructure le permet.
- Les opérations en cours disposent d’un délai borné pour se terminer ou atteindre un point d’arrêt sûr. Les tâches longues doivent être conçues pour être reprenables et ne doivent pas conserver de transaction PostgreSQL ouverte pendant toute leur exécution.
- À l’expiration du délai de grâce, le processus peut être arrêté de force. Toute opération interrompue est considérée comme potentiellement incomplète et doit suivre le protocole de reprise, de redélivrance ou de réconciliation prévu ; elle n’est jamais supposée avoir réussi.
- Les connexions, pools, clients HTTP et ressources propres au processus sont fermés dans les hooks de cycle de vie, après le drainage et avant la sortie normale.

#### 2. API FastAPI

- À la réception de SIGTERM, l’API cesse d’accepter de nouvelles connexions ou requêtes selon le serveur ASGI et le proxy frontal, puis laisse se terminer les requêtes déjà acceptées dans le délai configuré.
- La readiness est retirée en amont du drainage ; les requêtes qui ne peuvent pas être terminées dans le délai reçoivent un échec explicite lorsque cela est encore possible et peuvent être rejouées uniquement selon leur contrat d’idempotence.
- Les opérations API qui publient un travail dans RabbitMQ doivent conserver les garanties de publication et de cohérence définies par le contrat outbox/inbox ; l’arrêt ne doit pas produire une réponse de succès si l’acceptation durable n’a pas été confirmée.
- Après le drainage des requêtes, les sessions, moteurs SQLAlchemy et clients HTTPX sont fermés proprement via le cycle de vie applicatif.

#### 3. Workers Dramatiq et RabbitMQ

- À SIGTERM, un worker cesse de prendre de nouveaux messages et donne aux messages déjà en cours la possibilité de se terminer dans la fenêtre de grâce.
- Un message n’est acquitté qu’après l’achèvement de ses effets métier durables conformément au contrat du handler. Un arrêt avant acquittement peut provoquer une redélivrance par RabbitMQ ; les handlers doivent donc être idempotents ou utiliser les mécanismes de déduplication et de réconciliation prévus.
- Les tâches longues sont découpées en étapes reprenables ou disposent de points de contrôle lorsque cela est nécessaire. Elles ne doivent pas être considérées terminées simplement parce que le processus a commencé à les exécuter.
- Si le délai de grâce expire, les messages non acquittés sont laissés aux mécanismes de redélivrance du broker ; l’état métier PostgreSQL permet de déterminer ce qui reste à faire. Les erreurs et résultats distants ambigus, notamment lors d’une synchronisation EventLink, sont vérifiés ou réconciliés avant tout rejeu.
- Les workers ferment leurs sessions et pools SQLAlchemy ainsi que leurs autres ressources après le traitement ou la remise en état des messages en cours.

#### 4. APScheduler

- Le Scheduler arrête de déclencher de nouvelles occurrences dès le début de son arrêt gracieux.
- Le processus ne démarre pas un remplaçant tant que l’arrêt de l’instance précédente ou la prise de son verrou de coordination n’a pas été confirmée ; un seul Scheduler actif est conservé conformément à la décision initiale.
- Les règles, occurrences et états métier nécessaires au rattrapage sont conservés dans PostgreSQL. Après redémarrage, les occurrences manquées sont évaluées selon une politique de rattrapage explicite et idempotente, sans double exécution.
- Les déclenchements déjà remis aux workers suivent les garanties de persistance, d’acquittement et d’idempotence de Dramatiq/RabbitMQ ; le Scheduler ne suppose pas qu’une publication ambiguë a échoué ou réussi sans vérification.

#### 5. Déploiement et délais de grâce

- SIGTERM est le signal normal de demande d’arrêt. Docker Compose et le processus de déploiement accordent un délai d’arrêt supérieur au temps attendu de drainage ; SIGKILL n’intervient qu’à l’expiration de ce délai.
- Les délais de grâce sont configurés séparément selon le rôle et les durées maximales des opérations autorisées. Ils tiennent compte des timeouts HTTP, du temps d’acquittement, du traitement des signaux et du délai d’arrêt du conteneur.
- Le déploiement attend que l’ancienne instance ait cessé d’accepter du travail et que son drainage soit terminé ou explicitement déclaré interrompu avant de considérer son arrêt comme propre.
- Les signaux et hooks de fermeture doivent être exécutés une seule fois, rester sûrs en cas de demande d’arrêt répétée et ne pas lancer de nouveaux traitements pendant la phase de fermeture.

#### 6. Vérification

- Les tests couvrent SIGTERM pendant une requête HTTP, une tâche courte, une tâche longue, un acquittement RabbitMQ et une synchronisation EventLink.
- Les tests vérifient qu’aucun message n’est perdu silencieusement, que les messages interrompus peuvent être redélivrés et que les effets métier ne sont pas appliqués deux fois.
- Les tests vérifient l’arrêt unique du Scheduler, le rattrapage des occurrences et l’absence de double exécution après redémarrage.
- Les tests d’intégration couvrent l’expiration du délai de grâce, l’arrêt forcé, les transactions annulées, les connexions libérées et la réconciliation des résultats distants incertains.
- Les valeurs de délai, les paramètres du serveur ASGI, les limites des tâches, les règles de drainage et les comportements Docker Compose seront déterminés à l’étape 5 puis validés par des tests de déploiement.

**Périmètre initial :** SIGTERM déclenche le drainage coordonné ; readiness retirée avant arrêt ; API cesse d’accepter de nouvelles requêtes ; workers cessent de consommer puis terminent ou laissent redélivrer les messages non acquittés ; Scheduler suspend les nouveaux déclenchements et conserve un seul leader ; ressources fermées proprement ; SIGKILL reste un dernier recours après délai borné. PostgreSQL reste la source de vérité métier et idempotence/réconciliation protègent les reprises. Les délais et paramètres précis seront définis à l’étape 5.


### 17.61 Journalisation structurée, corrélation et traçage distribué

**Décision validée le 13 décembre 2026 :** les opérations sont traçables de bout en bout au moyen de logs structurés JSON, d’identifiants de corrélation propagés entre composants, de trace IDs pour les parcours distribués et d’un historique métier durable conservé dans PostgreSQL. Les journaux techniques, les traces de performance et l’audit métier sont trois types de données distincts ; aucun n’est utilisé comme substitut aux autres.

#### 1. Identifiants et propagation du contexte

- Un correlation ID identifie le parcours métier de bout en bout, y compris lorsqu’il traverse plusieurs requêtes, événements, tâches Dramatiq, reprises ou appels à EventLink. Il est propagé dans les en-têtes HTTP, les métadonnées de messages et les événements sortants lorsque le contrat le permet.
- Un request ID identifie une requête HTTP précise. Il peut être associé au correlation ID, mais ne le remplace pas : plusieurs requêtes et tâches peuvent appartenir au même parcours métier.
- Un trace ID identifie un parcours de traçage distribué ; les span IDs identifient les opérations individuelles. La propagation suit le standard W3C Trace Context lorsque les deux extrémités le supportent. Les tâches asynchrones conservent le contexte ou un lien de trace approprié lorsqu’elles sont mises en file ou reprises.
- Les identifiants métier tels que opportunity_id, source_id, task_id et event_id restent distincts des correlation IDs et trace IDs. Ils peuvent être ajoutés aux journaux lorsque cela est nécessaire et autorisé, sans être confondus.
- Les identifiants reçus d’un client externe sont validés en longueur et en format avant propagation. Un identifiant absent ou invalide est remplacé par une valeur créée par le service ; une valeur reçue n’est jamais considérée comme une preuve d’identité ou une autorisation.

#### 2. Contrat des logs structurés

- Les logs applicatifs sont émis en JSON sur stdout/stderr pour être collectés par l’environnement d’exécution, avec horodatage UTC et niveaux normalisés.
- Les champs communs comprennent au minimum timestamp, severity, service, environment, version, event_name, operation, outcome, duration_ms et, lorsqu’ils existent, request_id, correlation_id, trace_id, span_id, task_id et source/provider.
- Les événements métier et techniques utilisent des noms stables et des champs typés ; les messages libres ne remplacent pas les champs nécessaires aux filtres, agrégations et alertes.
- Les erreurs enregistrent leur classe, un code stable, le composant concerné et le contexte de corrélation. Les traces d’exception restent dans les destinations internes protégées et sont expurgées des secrets et valeurs sensibles.
- Les durées, nombres d’essais, transitions et résultats sont enregistrés de façon à diagnostiquer les reprises, timeouts, circuit breakers et synchronisations sans reproduire des payloads complets.

#### 3. Propagation entre les composants

- FastAPI crée ou valide le contexte à l’entrée de chaque requête et le réutilise dans les opérations internes, les logs et les réponses d’erreur Problem Details via request_id.
- Lorsqu’une requête publie un message Dramatiq, les identifiants de corrélation et le contexte de trace sont transmis dans des métadonnées explicites et validées ; le worker les restaure au début du traitement puis les propage aux appels HTTP sortants.
- Les reprises de tâches conservent le correlation ID et les références métier. Le trace ID peut représenter un nouveau segment d’exécution lié au parcours initial, plutôt que de supposer qu’une seule trace reste ouverte pendant toute la durée d’une tâche différée.
- Les appels HTTP vers EventLink et les fournisseurs externes transmettent uniquement les en-têtes de contexte nécessaires et acceptés par le contrat. Les webhooks sortants incluent un identifiant d’événement stable et les informations de corrélation prévues ; les secrets d’authentification et signatures ne sont jamais consignés.
- Les événements de synchronisation, l’outbox/inbox et les jobs planifiés conservent les identifiants de parcours et références de tâche nécessaires pour relier publication, réception, confirmation métier et éventuelle réconciliation.

#### 4. Traces et mesure de performance

- Les spans couvrent les frontières importantes : requête API, accès PostgreSQL, publication/consommation RabbitMQ, tâche Dramatiq, extraction, recherche, appel IA, fournisseur externe et synchronisation EventLink.
- Les attributs des spans restent limités aux informations techniques utiles : composant, opération, résultat, durée, catégorie d’erreur et identifiants opaques autorisés. Les prompts, documents, tokens, secrets et contenus personnels ne sont pas ajoutés par défaut.
- OpenTelemetry est retenu comme standard d’instrumentation des traces et comme API/SDK de référence. W3C Trace Context et W3C Baggage assurent la propagation par défaut. Les instrumentations disponibles seront privilégiées pour FastAPI, SQLAlchemy et HTTPX ; les frontières Dramatiq/RabbitMQ, les tâches reprises et les appels IA via LiteLLM recevront des spans et une propagation explicites lorsque l’instrumentation automatique n’est pas adaptée. Le choix initial de protocole et de destination a été précisé par les décisions ultérieures : OTLP vers OpenTelemetry Collector puis Jaeger v2/Badger (sections 17.66 à 17.68).
- Les métriques Prometheus restent agrégées et ne portent pas de labels à forte cardinalité tels que request_id, correlation_id, trace_id ou identifiants d’utilisateurs. Ces identifiants servent aux logs et traces, pas aux labels de métriques.

#### 5. Audit métier durable et confidentialité

- L’historique métier durable est conservé dans PostgreSQL pour les événements et transitions qui doivent être expliqués ou réconciliés : acteur/service, action, entité concernée, date, résultat, motif structuré et références de provenance nécessaires.
- Les événements d’audit sont append-only au niveau applicatif ; toute correction est ajoutée comme nouvel événement plutôt que de réécrire silencieusement l’historique. Les permissions d’écriture/lecture, l’intégrité et la rétention sont contrôlées.
- L’audit ne copie pas systématiquement les payloads entrants, prompts, documents ni données personnelles. Il stocke le minimum nécessaire pour expliquer une décision, prouver une transition et assurer une réconciliation.
- Les secrets, jetons, clés API, en-têtes Authorization, cookies, signatures, mots de passe, chaînes de connexion et données personnelles non nécessaires sont masqués ou exclus avant émission des logs et traces.
- Les durées de conservation sont différenciées selon la catégorie : logs techniques, traces de diagnostic et audit métier. Les politiques de rétention, suppression, accès et export sont définies conformément aux finalités et contraintes de conservation du projet.

#### 6. Vérification

- Les tests vérifient la création, la validation et la propagation des identifiants entre requête FastAPI, publication RabbitMQ, worker Dramatiq, reprise, appel externe et confirmation EventLink.
- Les tests garantissent qu’un request ID différent peut être associé à un même correlation ID, et que les identifiants de trace restent correctement reliés sans confusion avec les identifiants métier.
- Les tests de sécurité recherchent les fuites de secrets et données personnelles dans les logs, traces, messages d’erreur et attributs de spans.
- Les tests de résilience vérifient la présence des identifiants après redémarrage, redélivrance de message, reprise de tâche et réconciliation d’un résultat distant incertain.
- Les schémas de logs, noms d’événements, champs propagés, règles de rétention, instrumentation et destinations seront détaillés à l’étape 5 puis éprouvés à l’étape 4.

**Périmètre initial :** logs JSON avec champs communs ; correlation ID de bout en bout ; request ID par requête HTTP ; OpenTelemetry API/SDK pour les traces ; propagation W3C Trace Context et W3C Baggage ; instrumentation FastAPI, SQLAlchemy et HTTPX selon les intégrations compatibles ; spans et propagation explicites aux frontières Dramatiq/RabbitMQ, aux reprises de tâches et aux appels IA ; audit métier durable et minimal dans PostgreSQL ; masquage systématique des secrets et données personnelles ; Prometheus sans labels à forte cardinalité. Aucun Elasticsearch, Loki, collecteur ou backend de traces supplémentaire n’est ajouté au socle initial. Les exporters, le transport, l’échantillonnage, la destination et la rétention seront définis à l’étape 5.


### 17.62 Classification et traitement des erreurs métier et techniques

**Décision validée le 13 décembre 2026 :** les erreurs sont classées selon leur nature et leur possibilité de résolution afin de choisir une réponse, une reprise ou une mise en quarantaine adaptée. Les règles métier ne sont pas confondues avec les incidents techniques. Une hiérarchie d'exceptions interne et un catalogue de codes stables fournissent un contrat commun aux composants, indépendamment de FastAPI, SQLAlchemy, Dramatiq et des fournisseurs externes.

#### 1. Catégories d'erreurs

- **Validation et contrat :** entrée mal formée, champ absent ou invalide, schéma incompatible, version non prise en charge ou précondition technique non satisfaite. L'erreur est signalée à l'appelant avec un code stable ; elle n'est pas répétée automatiquement tant que l'entrée ou le contrat n'a pas changé.
- **Erreur métier attendue :** opportunité non éligible, doublon reconnu, transition d'état interdite, critère non satisfait ou opération refusée par une règle métier. Elle produit un résultat métier explicite et traçable, sans être classée comme panne technique ni déclencher un retry de transport.
- **Erreur technique temporaire :** timeout, connexion interrompue, indisponibilité momentanée d'un service, deadlock ou limite de capacité temporaire. Une reprise bornée peut être autorisée selon l'opération, le budget, Retry-After, le circuit breaker et les garanties d'idempotence.
- **Erreur technique permanente ou de configuration :** authentification invalide, permission absente, fournisseur non autorisé, configuration incorrecte, ressource supprimée ou contrat durablement incompatible. La répétition automatique aveugle est interdite ; le problème est signalé et diagnostiqué.
- **Erreur inattendue ou indéterminée :** exception non classée, défaut logiciel ou résultat impossible à établir. Elle est capturée à la frontière du composant, associée à un identifiant de corrélation et journalisée de manière sécurisée. Si l'état ou l'effet métier distant est ambigu, l'opération est mise en attente de vérification ou en quarantaine plutôt que déclarée réussie ou rejouée aveuglément.

#### 2. Hiérarchie d'exceptions interne

- Le domaine définit des exceptions métier explicites et typées, indépendantes des frameworks et bibliothèques d'infrastructure. Les exceptions de validation métier ne dérivent pas des exceptions réseau ou base de données.
- La couche application définit des erreurs de cas d'usage ou de précondition lorsque cela est nécessaire ; les adaptateurs convertissent les erreurs HTTPX, PostgreSQL, RabbitMQ, LiteLLM et autres fournisseurs vers des catégories internes contrôlées.
- Les exceptions d'infrastructure ne traversent pas les frontières métier sous leur forme native. Les détails techniques utiles sont conservés dans les journaux internes protégés, tandis que les couches supérieures reçoivent une erreur normalisée avec cause préservée sans exposer de données sensibles.
- Les erreurs inattendues ne sont jamais transformées silencieusement en succès, en absence de résultat ou en refus métier.

#### 3. Politique de reprise et de circuit breaker

- Seules les erreurs identifiées comme temporaires et réessayables par le contrat de l'opération peuvent déclencher les reprises HTTPX ou Dramatiq déjà validées. Le nombre d'essais, le délai, le budget global et le respect de Retry-After restent bornés.
- Les erreurs de validation, refus métier, authentification/autorisation invalide, configuration et incompatibilité permanente ne déclenchent pas de retry automatique.
- Les réponses de quota et 429 suivent d'abord la limitation de débit et Retry-After ; elles ne sont pas traitées indistinctement comme des erreurs métier ni comme une panne générale du fournisseur.
- Le circuit breaker ne compte que les défaillances techniques temporaires pertinentes selon sa classification ; il ne s'ouvre pas à la suite d'une validation invalide, d'un refus métier ou d'une simple permission manquante.
- Lorsqu'une requête distante a pu produire un effet mais que la réponse est perdue, l'état est considéré incertain. Une vérification ou une réconciliation est effectuée avant toute nouvelle tentative ; idempotence et clés métier restent obligatoires.
- Après épuisement des tentatives, les tâches suivent leur contrat : échec terminal, résultat partiel explicite ou quarantaine/dead-letter avec diagnostic et possibilité de reprise contrôlée. Aucune tâche n'est déclarée exhaustive si des sources ou opérations requises ont échoué.

#### 4. Codes d'erreur et contrats de sortie

- Chaque erreur exposée ou persistée dispose d'un code stable, lisible par machine et indépendant du texte de détail. Les codes sont regroupés par domaine et catégorie, documentés et versionnés avec les contrats concernés.
- Les réponses HTTP sont converties vers Problem Details RFC 9457 ; le code HTTP, le code métier/technique stable, le request_id et les en-têtes utiles comme Retry-After restent cohérents. Les messages publics ne contiennent ni traceback, ni nom de classe interne, ni chaîne de connexion, ni secret.
- Les erreurs de tâche asynchrone sont représentées par un état et une catégorie structurés : temporaire, permanente, métier, annulée, partielle, en quarantaine ou indéterminée, sans dépendre du texte d'une exception.
- Un résultat partiel, une absence de résultat, une annulation, une indisponibilité et un échec complet restent des états distincts. Les workflows et EventLink reçoivent le niveau réel de complétude et les motifs structurés nécessaires.

#### 5. Traçabilité et sécurité

- Chaque erreur est associée, lorsque disponible, au request_id, correlation_id, trace_id, composant, opération, entité métier opaque et tentative concernée.
- Les journaux conservent la catégorie, le code, la cause technique utile, le statut de reprise et l'issue finale ; les payloads, prompts et documents complets ne sont pas copiés par défaut.
- Les jetons, mots de passe, clés API, en-têtes Authorization, cookies et données personnelles non nécessaires sont expurgés avant journalisation ou émission d'un diagnostic.
- Les décisions de mise en quarantaine, de rejet et de réconciliation sont traçables dans l'historique métier PostgreSQL lorsque leur conservation est requise.

#### 6. Vérification

- Les tests couvrent chaque catégorie et vérifient qu'une erreur métier ne déclenche pas de retry technique, qu'une erreur permanente n'est pas répétée et qu'une erreur temporaire ne dépasse pas les budgets.
- Les adaptateurs sont testés pour convertir les erreurs natives des fournisseurs et de l'infrastructure vers les catégories internes attendues, sans perte du statut utile ni fuite de détails sensibles.
- Les tests d'intégration couvrent les erreurs 429/Retry-After, timeouts, deadlocks, perte de réponse après effet distant, redélivrance RabbitMQ, épuisement des tentatives, quarantaine et réconciliation.
- Les tests API vérifient Problem Details, codes stables, request_id et correspondance entre statut HTTP et statut du corps ; les tests de tâches vérifient la distinction entre échec, partiel, annulé et indéterminé.
- La hiérarchie exacte, le catalogue de codes, les correspondances de statuts HTTP, les transitions des tâches et les politiques par opération seront définis dans les scénarios de l’étape 4 puis valider à l’étape 5.

**Périmètre initial :** catégories validation/contrat, métier, technique temporaire, technique permanente/configuration et inattendue/indéterminée ; exceptions internes indépendantes des adaptateurs ; codes stables ; reprises limitées aux erreurs temporaires réessayables ; circuit breaker alimenté uniquement par les défaillances pertinentes ; résultat incertain vérifié ou réconcilié ; Problem Details pour HTTP ; quarantaine si l'état métier reste ambigu ; journalisation sécurisée avec identifiants de corrélation. Aucun framework supplémentaire de retry n'est ajouté.


### 17.63 Version de référence du runtime Python — 3.14.11

**Décision validée le 13 décembre 2026 :** Python 3.14 est retenu comme ligne minimale et cible de runtime initiale d’Opportunity Agent. La version corrective de référence au moment de la décision est Python 3.14.11, publiée le 8 décembre 2026. La plage déclarée par le projet sera Python >=3.14,<3.15 ; l’environnement reproductible sera épinglé sur Python 3.14.11 jusqu’à adoption contrôlée d’une version corrective ultérieure de la même ligne.

#### 1. Justification du choix

- Python 3.14.11 est une version stable de maintenance de la ligne 3.14, et non une préversion ; elle inclut les corrections cumulées de la branche.
- Python 3.14 fournit la génération UUIDv7 via uuid.uuid7() dans la bibliothèque standard, ce qui confirme le choix de la décision 17.54 sans ajouter de dépendance dédiée.
- Docling annonce la prise en charge de Python 3.14 dans ses métadonnées et classifiers officiels ; les autres bibliothèques et extras devront néanmoins être contrôlés dans l’environnement réel du projet.
- Python 3.15 est également stable au moment de cette décision, mais il n’est pas retenu comme runtime initial : la disponibilité des roues binaires et la compatibilité des dépendances natives et extras effectivement utilisées ne sont pas encore démontrées par une matrice complète propre au projet. Ce choix est conservateur et ne signifie pas que Python 3.15 est expérimental ou incompatible par principe.

#### 2. Contraintes de projet

- Le contrat Python du projet est requires-python = ">=3.14,<3.15" dans pyproject.toml afin de supporter la ligne 3.14 tout en évitant une bascule implicite vers 3.15.
- Le fichier .python-version épingle initialement 3.14.11 ; uv, CI et l’image Docker utilisent une version cohérente avec cette référence.
- Les mises à jour correctives 3.14.x sont autorisées après vérification des notes de version, reconstruction du verrou, installation sur les plateformes cibles et exécution complète des tests.
- La CI bloque une installation avec un interpréteur hors de la plage déclarée. Python 3.15 peut être ajouté ultérieurement comme matrice de compatibilité non bloquante, puis devenir cible après nouvelle décision explicite.
- Le runtime global Python 3.12.8 installé sur la machine de développement n’est pas remplacé ni modifié par cette décision ; le projet utilisera un environnement isolé géré par uv.

#### 3. Validation de compatibilité à l’étape 5

- Construire une matrice de compatibilité réelle pour FastAPI, SQLAlchemy, Alembic, Psycopg 3, Dramatiq, RabbitMQ clients, APScheduler, LiteLLM, Docling et ses extras, Trafilatura, Playwright, PyTorch/ONNX Runtime si activés, les outils de recherche, de test et de sécurité.
- Vérifier les métadonnées requires-python, les classifiers, les wheels disponibles pour Linux x86_64 et les autres plateformes explicitement visées, ainsi que les dépendances natives et les extras réellement installés.
- Résoudre et installer le socle avec uv sur Python 3.14.11, exécuter les tests unitaires, d’intégration PostgreSQL/RabbitMQ, les contrôles de démarrage, les parcours IA et les tests de construction Docker.
- Enregistrer dans uv.lock les résolutions exactes et les sources/index nécessaires ; les dépendances optionnelles lourdes sont séparées en groupes/extras afin qu’une dépendance non utilisée n’impose pas inutilement ses contraintes au runtime principal.
- Si une dépendance indispensable ne peut pas fonctionner de manière acceptable sous Python 3.14, arrêter le gel et soumettre une nouvelle décision documentée ; ne pas modifier silencieusement la contrainte ou remplacer le générateur UUIDv7.

#### 4. Reproductibilité et maintenance

- La référence initiale est Python 3.14.11 ; la contrainte de compatibilité reste la ligne >=3.14,<3.15. La mise à jour de patch est contrôlée et accompagnée d’une reconstruction de uv.lock et des images.
- Le tag Docker exact et son digest, la version uv, les plateformes cibles et les matrices CI sont fixés à l’étape 5 après validation de l’environnement.
- Le fichier .python-version, la contrainte requires-python, uv.lock, les environnements CI et la base de l’image Docker doivent rester cohérents.
- La version corrective de référence et la matrice sont revues périodiquement, en particulier lors d’une mise à jour de dépendances critiques ou d’une évolution de la branche Python.

**Périmètre initial :** runtime Python 3.14 ; référence corrective 3.14.11 ; contrainte projet >=3.14,<3.15 ; .python-version épinglé à 3.14.11 ; UUIDv7 via uuid.uuid7() ; Python 3.15 différé comme runtime initial jusqu’à vérification complète. Les fichiers d’environnement et le verrou des dépendances seront créés à l’étape 5, après les tests de compatibilité réels. La version globale 3.12.8 de la machine reste inchangée.



### 17.64 Moteur OCR initial — Tesseract CLI

**Décision validée le 13 décembre 2026 :** Tesseract OCR exécuté via son interface en ligne de commande est retenu comme moteur OCR initial pour les fichiers scannés traités par Docling. Le choix vise un moteur système indépendant du runtime Python, adapté au traitement CPU et capable de recevoir plusieurs langues dans une même configuration. RapidOCR reste une solution candidate pour une comparaison ultérieure, sans être installée dans le socle initial.

#### 1. Périmètre et déclenchement

- Docling appelle Tesseract uniquement lorsqu’un PDF ou une image ne fournit pas de couche textuelle exploitable ou lorsque la stratégie d’extraction identifie des pages nécessitant réellement l’OCR.
- Les PDF numériques de bonne qualité utilisent leur couche textuelle native ; les pages scannées ou mixtes peuvent suivre une stratégie par page lorsque le pipeline le permet.
- Tesseract est appelé comme binaire système depuis les workers Dramatiq, et non comme une dépendance Python embarquée dans le code métier. L’adaptateur Docling encapsule sa configuration et conserve le contrat commun ExtractedDocument.
- Le résultat précise les pages traitées par OCR, la langue configurée, la méthode d’extraction et les avertissements disponibles. L’OCR ne doit pas transformer un document partiellement lisible en résultat présenté comme complet.

#### 2. Langues et configuration initiales

- Installer les données linguistiques Tesseract pour le français (fra) et l’anglais (eng), puis configurer les deux langues simultanément pour les documents susceptibles de mélanger ces langues.
- Les données osd (orientation et script) peuvent être installées et activées lorsque la détection d’orientation améliore la qualité sur les documents tournés ; elles ne remplacent pas les modèles linguistiques.
- Les autres langues ne sont pas présumées couvertes. Toute extension linguistique nécessite des données correspondantes, une vérification de disponibilité, de licence et un corpus d’évaluation représentatif.
- Le binaire Tesseract, les données linguistiques et les options de Docling sont installés/configurés dans l’image des workers concernés ; l’image et les versions sont épinglées à l’étape 5. Aucun paquet Python de wrapper OCR n’est requis pour invoquer le CLI.

#### 3. Exécution, sécurité et ressources

- L’OCR s’exécute côté worker, jamais dans le cycle de vie direct d’une requête HTTP FastAPI. Les limites de taille, nombre de pages, résolution, durée CPU, mémoire et concurrence sont bornées.
- Les fichiers entrants sont validés avant conversion ; les outils et ressources externes éventuelles sont isolés. Le processus CLI reçoit uniquement les fichiers et répertoires autorisés, sans interpréter de commandes issues du document.
- Les répertoires temporaires et images de pages sont limités et purgés après traitement, y compris en cas d’erreur ou d’annulation.
- Les échecs de lancement, données linguistiques manquantes, timeouts et résultats OCR insuffisants sont signalés comme erreurs d’extraction ou résultats partiels, sans conversion silencieuse en texte vide ni succès artificiel.

#### 4. Qualité et comparaison

- Constituer un corpus annoté de PDF et images représentatifs, avec des documents institutionnels francophones et anglophones, des scans de qualité variable, pages mixtes, tableaux, colonnes, accents, dates, montants et symboles.
- Mesurer au minimum la précision de transcription (CER/WER lorsque pertinent), la conservation des nombres et dates, la qualité des tableaux, l’ordre de lecture, la complétude, le taux d’échec, la latence et la consommation mémoire/CPU.
- Comparer Tesseract et RapidOCR sur le même corpus, avec prétraitements et conditions de ressources documentés. RapidOCR ne sera adopté qu’après résultats reproductibles et nouvelle décision explicite.
- Les scores OCR ne constituent pas une preuve métier : les champs critiques extraits doivent toujours suivre les contrôles de preuve, de cohérence et de validation définis dans les workflows.

#### 5. Dépendances, licences et tests

- Vérifier la version du binaire Tesseract disponible pour l’image Linux cible, la provenance du paquet, sa licence et les licences/versions des fichiers de données fra, eng et osd utilisés.
- Vérifier dans l’image construite que tesseract --version fonctionne et que tesseract --list-langs affiche au minimum fra et eng ; vérifier séparément osd s’il est activé.
- Tester le chemin Docling réel avec les deux langues, les documents numériques sans OCR, les scans français/anglais, les pages mixtes, les fichiers tournés, les données linguistiques absentes et les limites de ressources.
- Les versions exactes du paquet système, les options Docling, les timeouts, la concurrence des workers et les critères d’acceptation seront fixés et testés à l’étape 5.

**Périmètre initial :** Docling avec Tesseract CLI pour les seuls documents nécessitant l’OCR ; langues initiales fra et eng configurées ensemble ; osd facultatif selon les tests d’orientation ; exécution CPU dans les workers ; aucune dépendance Python de wrapper ; RapidOCR conservé comme candidat expérimental non activé. Les paquets, versions, licences, paramètres et résultats de qualité seront verrouillés à l’étape 5.

### 17.65 Instrumentation du traçage distribué — OpenTelemetry

**Décision validée le 13 décembre 2026 :** OpenTelemetry est retenu comme standard d'instrumentation du traçage distribué d'Opportunity Agent. Le projet utilisera l'API et le SDK OpenTelemetry Python, avec les conventions sémantiques compatibles et une interface d'instrumentation indépendante du fournisseur de stockage des traces. Ce choix complète la décision 17.61 : W3C Trace Context reste le format de propagation, tandis qu'OpenTelemetry fournit les API, SDK et intégrations pour créer et relier les spans.

#### 1. Instrumentations retenues

- **FastAPI :** instrumentation serveur pour créer les spans des requêtes entrantes et extraire le contexte W3C des en-têtes pris en charge.
- **SQLAlchemy :** instrumentation des accès SQL, y compris le moteur asynchrone via son moteur synchrone sous-jacent lorsque requis par l'intégration.
- **HTTPX :** instrumentation des requêtes sortantes synchrones et asynchrones, notamment vers EventLink et les fournisseurs externes.
- **Dramatiq et RabbitMQ :** instrumentation explicite aux frontières de publication et de consommation. Le producteur injecte le contexte W3C du span producteur dans les métadonnées du message. Le worker extrait ce contexte pour créer un span link causal depuis une nouvelle trace indépendante, plutôt que de poursuivre automatiquement la trace HTTP comme parent/enfant. Le span racine du worker porte son propre app.outcome à la fin de l’exécution. Les reprises créent des traces d’exécution distinctes, reliées au déclencheur d’origine et, si utile, à la tentative précédente. Aucune intégration automatique non vérifiée n'est présumée.
- **Appels IA via LiteLLM :** spans applicatifs explicites autour des appels, avec fournisseur, modèle logique, durée, résultat, catégorie d'erreur et consommation disponible si elle est fiable ; aucun prompt, contenu documentaire, réponse complète ou secret n'est enregistré par défaut.
- **APScheduler et orchestration interne :** spans autour des déclenchements, créations de tâches, étapes importantes et opérations de synchronisation lorsqu'ils apportent une information de diagnostic utile.

#### 2. Propagation et corrélation

- W3C Trace Context (traceparent et tracestate) est utilisé pour la propagation ; W3C Baggage n'est admis que pour des métadonnées techniques minimales, non sensibles et contrôlées.
- Les identifiants OpenTelemetry trace_id et span_id sont ajoutés aux logs JSON lorsqu'un span actif existe. Ils restent distincts du correlation_id, du request_id et des identifiants métier.
- Les messages RabbitMQ/Dramatiq transportent le contexte dans des métadonnées dédiées et validées ; aucun contexte arbitraire fourni par un utilisateur ou une source externe n'est accepté sans contrôle.
- Les spans couvrent les frontières de composants et les opérations importantes, sans créer un span pour chaque fonction interne sans valeur diagnostique.

#### 3. Confidentialité, coûts et qualité

- Les attributs suivent les conventions sémantiques OpenTelemetry lorsque celles-ci sont disponibles et adaptées ; les noms et dimensions personnalisés restent documentés et à faible cardinalité.
- Les prompts, documents, contenus de pages, données personnelles, jetons, clés API, en-têtes d'authentification et payloads complets sont exclus par défaut. Toute capture supplémentaire nécessitera une justification, une minimisation et une validation de sécurité.
- Les identifiants de requête, de trace, d'utilisateur ou d'opportunité ne deviennent pas des labels Prometheus.
- L'instrumentation ne doit pas bloquer le traitement métier en cas d'indisponibilité du collecteur ou de la destination d'export ; les buffers, délais et pertes tolérées seront bornés.
- L'échantillonnage doit préserver les erreurs et parcours critiques selon une politique explicite, sans exporter systématiquement tous les détails des opérations à fort volume.

#### 4. Export et infrastructure

- La décision porte sur le standard et l'instrumentation, pas sur un backend particulier.
- Les décisions 17.67 à 17.75 précisent l’infrastructure initiale : OpenTelemetry Collector est requis pour le tail sampling et Jaeger v2/Badger est le backend de traces. Ces composants complètent le choix d’instrumentation sans introduire de dépendance fournisseur dans le code métier.
- À l'étape 5, il faudra choisir et tester l'exporter, le protocole, la destination, les variables de configuration, les délais, les buffers, l'échantillonnage, les limites de volume et la politique de rétention. La destination devra être interchangeable sans modifier le code métier.

#### 5. Vérification

- Vérifier la continuité ou le lien causal des traces entre requête FastAPI, accès SQLAlchemy, publication RabbitMQ, worker Dramatiq, appel HTTPX et retour EventLink.
- Vérifier les chemins de reprise, les erreurs, les timeouts, les traitements partiels et les appels IA.
- Vérifier l'absence de fuite de prompts, contenus, secrets et données personnelles dans les spans et les logs corrélés.
- Mesurer la surcharge CPU/mémoire/latence et vérifier que l'arrêt d'une destination d'export ne bloque pas l'API ni les workers.
- Tester les conventions sémantiques retenues et la compatibilité réelle des intégrations avec les versions verrouillées à l'étape 5.

**Périmètre initial :** OpenTelemetry API/SDK Python ; W3C Trace Context et W3C Baggage ; instrumentation FastAPI, SQLAlchemy et HTTPX ; instrumentation explicite de Dramatiq/RabbitMQ ; traces de worker indépendantes reliées par span links ; propagation et corrélation avec les logs JSON ; OTLP vers OpenTelemetry Collector puis Jaeger v2/Badger. Le modèle détaillé des tâches asynchrones et la propagation limitée aux en-têtes W3C `traceparent`/`tracestate` sont fixés aux sections 17.74 et 17.75. Transport, exporters, versions, configuration, ressources et tests seront verrouillés à l’étape 5.

### 17.66 Protocole d'export de la télémétrie — OTLP

**Décision validée le 13 décembre 2026 :** OTLP (OpenTelemetry Protocol) est retenu comme protocole standard d'échange et d'export de la télémétrie d'Opportunity Agent. Il constitue le format de transport indépendant du fournisseur pour exporter les traces et pourra également transporter les métriques et les logs si ces signaux sont ultérieurement exportés via OpenTelemetry. Cette décision complète le choix d'OpenTelemetry de la section 17.65 sans imposer un collecteur, un backend ou un fournisseur d'observabilité.

#### 1. Périmètre

- Les traces distribuées constituent le premier signal visé par l'export OTLP.
- Les métriques et les logs pourront utiliser OTLP si l'architecture d'observabilité retenue à l'étape 5 le justifie ; Prometheus reste le système de métriques déjà prévu et cette décision ne le remplace pas.
- Les données et attributs exportés restent soumis aux règles de minimisation, de confidentialité et de cardinalité définies à la section 17.65 et à la décision 17.61.
- Les API et composants métier ne dépendent pas directement d'un backend : ils émettent la télémétrie via OpenTelemetry et l'export OTLP est configuré à la frontière d'infrastructure.

#### 2. Paramètres laissés ouverts

- Le transport exact — OTLP/gRPC ou OTLP/HTTP avec encodage Protobuf — sera choisi à l'étape 5 après comparaison de la compatibilité, de la simplicité de déploiement, des contraintes réseau et des bibliothèques disponibles.
- Les exporters, endpoint, authentification éventuelle, chiffrement TLS, délais, files/buffers, comportement en cas d'indisponibilité, taille des lots et limites de mémoire seront spécifiés lors de la configuration.
- La destination pourra être un collecteur OpenTelemetry ou un endpoint compatible OTLP ; aucun service de collecte ou backend particulier n'est sélectionné par cette décision.
- Les métriques et les logs ne seront exportés par OTLP que si cela évite une duplication inutile avec les mécanismes déjà retenus et si les tests démontrent un bénéfice opérationnel.

#### 3. Vérification

- Tester l'export des traces via le transport retenu et vérifier la réception, la structure et la corrélation des trace_id/span_id.
- Simuler une destination indisponible, lente ou interrompant la connexion ; vérifier que l'API et les workers continuent leur travail sans blocage ni accumulation mémoire non bornée.
- Vérifier TLS et l'authentification lorsque l'endpoint l'exige, ainsi que l'absence de secrets et de données personnelles dans les attributs exportés.
- Mesurer la surcharge et vérifier les limites de débit, d'échantillonnage, de batch et de mémoire.
- Valider la compatibilité réelle des versions d'OpenTelemetry SDK, des exporters et du transport avec le runtime Python 3.14 retenu.

**Périmètre initial :** OTLP est le protocole standard d'export de la télémétrie, en priorité pour les traces. Les décisions 17.67 et 17.68 ont ensuite fixé OpenTelemetry Collector comme pipeline de collecte/échantillonnage et Jaeger v2/Badger comme backend initial. Le transport (gRPC ou HTTP/Protobuf), les exporters, les endpoints, la sécurité, le batching et les limites opérationnelles seront choisis et testés à l'étape 5.

### 17.67 Collecte et routage des traces — architecture compatible OpenTelemetry Collector

**Décision validée le 13 décembre 2026, précisée le 13 décembre 2026 par la décision 17.70 :** OpenTelemetry Collector est obligatoire dans le pipeline initial afin d’appliquer l’échantillonnage tail-based des traces avant leur stockage dans Jaeger. Le Collector reste une couche de réception, de traitement et de routage OTLP, distincte du protocole et du backend de stockage/requête.

#### 1. Responsabilités du pipeline

- Les composants applicatifs instrumentés avec OpenTelemetry exportent via OTLP vers une frontière d’infrastructure configurable ; ils ne dépendent pas directement d’un fournisseur de stockage.
- OpenTelemetry Collector reçoit les données OTLP des composants instrumentés, applique obligatoirement le processeur tail_sampling selon la décision 17.70, puis transmet les traces retenues vers Jaeger v2/Badger.
- Les traitements possibles comprennent le batching, le filtrage, l’expurgation d’attributs sensibles, l’échantillonnage et le routage. Ils doivent rester explicites, documentés et vérifiables.
- Le Collector ne constitue ni une base de données durable ni l’interface d’exploration des traces. La destination de stockage et de consultation reste un choix séparé.

#### 2. Confidentialité et sécurité

- Aucun prompt, contenu documentaire, réponse complète, donnée personnelle, jeton, secret, en-tête d’authentification ou payload métier complet ne doit être collecté ou transmis par défaut.
- Les filtres et règles d’expurgation doivent être appliqués avant toute sortie vers une destination externe ; les tests doivent vérifier qu’aucun attribut sensible ne traverse le pipeline.
- Les endpoints OTLP sont limités aux réseaux et composants autorisés ; TLS et une authentification adaptée sont exigés lorsque le contexte de déploiement le nécessite.
- Les dimensions exportées restent à faible cardinalité. Les identifiants de personnes, de requêtes et d’opportunités ne doivent pas devenir des labels métriques.

#### 3. Résilience et ressources

- La perte ou l’indisponibilité du Collector ou du backend ne doit pas bloquer le traitement métier. Les buffers, files, délais, reprises et pertes tolérées doivent être bornés.
- Les files persistantes, s’il y en a, ne seront retenues qu’après analyse de leur utilité, de leur coût opérationnel et des garanties de reprise ; le Collector ne remplace pas la persistance métier PostgreSQL ni le broker RabbitMQ.
- Le batching, la mémoire, le CPU, le débit et la concurrence doivent être dimensionnés et surveillés. Toute file en mémoire doit avoir une limite explicite et une politique de débordement.
- Le processeur tail_sampling conserve temporairement les spans en mémoire et exige que tous les spans d’une même trace arrivent sur la même instance de Collector. Le déploiement initial, le dimensionnement mémoire, le mode agent/gateway et le routage par trace_id en cas de réplication devront être conçus ensemble.

#### 4. Choix reportés à l’étape 5

- Le déploiement du Collector est acquis pour le tail sampling ; comparer à l’étape 5 les modes agent/gateway, la distribution qui inclut le processeur contrib, le nombre d’instances et la stratégie de routage par trace_id.
- Choisir le mode agent/gateway, les receivers, processors, exporters, endpoints, sécurité, limites de ressources, buffers, batching, reprises et politique d’échantillonnage.
- Comparer séparément les backends de stockage et de consultation des traces, avec leurs coûts, compatibilités OTLP, capacités de recherche, rétention, sauvegarde et exigences d’exploitation.
- Aucun backend particulier (Jaeger, Tempo ou autre) n’est sélectionné par cette décision.

#### 5. Vérification

- Tester le parcours complet émission OpenTelemetry → OTLP → Collector avec tail_sampling → Jaeger v2/Badger, puis vérifier la continuité des trace_id et span_id des traces conservées.
- Tester filtres, expurgation, routage, batching, limites mémoire, interruptions réseau, indisponibilité du Collector et indisponibilité du backend.
- Vérifier que les traitements métier restent disponibles et que l’export dégradé ne provoque ni blocage ni consommation non bornée.
- Vérifier la compatibilité des versions retenues avec Python 3.14 et les versions d’OpenTelemetry verrouillées à l’étape 5.

**Périmètre validé :** OpenTelemetry Collector est un composant obligatoire du pipeline initial pour l’échantillonnage tail-based ; OTLP reste le protocole d’échange et Jaeger v2/Badger le backend initial. La distribution, le mode de déploiement, le routage par trace_id, la configuration, les ressources, la résilience et les versions seront fixés et testés à l’étape 5.

### 17.68 Backend initial de stockage des traces — Jaeger v2 avec Badger

**Décision validée le 13 décembre 2026 :** Jaeger v2 est retenu comme backend initial de stockage et de consultation des traces, en mode **all-in-one**, avec sa base Badger intégrée et persistée sur un volume Docker. Cette configuration rassemble la réception des traces, leur stockage local et l’interface de consultation dans un seul service. Elle fournit une solution de départ simple sans ajouter immédiatement OpenSearch, Elasticsearch ou une autre base distribuée.

#### 1. Architecture initiale

- Jaeger v2 reçoit via OTLP les traces retenues et exportées par OpenTelemetry Collector (gRPC ou HTTP/Protobuf selon le transport retenu à l’étape 5), conserve les données dans Badger et expose son interface de consultation.
- Le mode all-in-one regroupe les rôles de réception et de requête dans un même processus.
- Le répertoire de données Badger est monté sur un volume Docker persistant nommé ou équivalent ; il ne doit pas résider uniquement dans la couche éphémère du conteneur.
- La configuration YAML doit déclarer explicitement ephemeral: false et placer les répertoires directories.keys et directories.values dans le volume persistant. Le mode all-in-one livré par défaut n’est pas considéré comme persistant sans cette configuration spécifique.
- Les applications restent instrumentées avec OpenTelemetry et exportent via OTLP vers OpenTelemetry Collector. Elles ne dépendent pas directement de Jaeger ni de l’API de stockage Badger.
- OpenTelemetry Collector est présent dès le premier déploiement pour réaliser le tail sampling. Jaeger v2 all-in-one reste le backend de stockage et de consultation, et ne remplace pas le pipeline de sélection des traces.

#### 2. Limites assumées

- Badger est un stockage local mono-nœud. Il ne permet pas de partager directement le même stockage entre plusieurs instances Jaeger indépendantes ni de faire évoluer horizontalement ce backend.
- Cette configuration est retenue uniquement pour des volumes modestes et le démarrage du projet ; elle ne constitue pas une architecture de haute disponibilité ou de stockage distribué.
- Une hausse durable du débit, du volume, des besoins de recherche, de la rétention ou de disponibilité déclenchera une réévaluation du backend (notamment OpenSearch ou une autre solution distribuée compatible).
- Aucune migration automatique n’est présumée : toute évolution du backend nécessitera une décision, une stratégie de transition et des tests de conservation ou d’export des traces utiles.

#### 3. Persistance, rétention et sauvegardes

- Le volume Docker doit survivre aux redémarrages et recréations ordinaires du conteneur ; les procédures de déploiement ne doivent pas supprimer ce volume par inadvertance.
- Le chemin de données, les permissions du processus Jaeger, les limites de capacité disque, les alertes de remplissage et le comportement en cas de disque plein seront testés.
- Une politique de rétention adaptée aux objectifs de diagnostic et à la capacité du disque doit être définie ; aucune durée arbitraire n’est fixée par cette décision.
- Les sauvegardes du répertoire Badger doivent suivre une méthode cohérente et être testées par restauration sur une instance isolée. La simple persistance Docker ne remplace pas les sauvegardes.
- Les secrets, prompts, contenus documentaires, données personnelles et payloads métier complets restent exclus conformément aux sections 17.65 et 17.67.

#### 4. Sécurité et exploitation

- Les ports OTLP et l’interface Jaeger ne sont exposés qu’aux composants et opérateurs autorisés ; l’interface ne doit pas être publiée sans contrôle d’accès adapté.
- TLS et une authentification appropriée sont appliqués lorsque le trafic sort du réseau local isolé ou traverse une frontière de confiance.
- Les ressources CPU, mémoire et disque de Jaeger sont bornées et surveillées ; l’indisponibilité de Jaeger ne doit pas bloquer les traitements métier.
- Les files, buffers, délais, reprises et pertes tolérées de l’export OTLP sont configurés explicitement et testés.

#### 5. Paramètres et vérifications reportés à l’étape 5

- Épingler et tester une version précise de l’image Jaeger v2 ; la version documentaire 2.23.0 observée lors de cette décision n’est pas un verrouillage anticipé de la dépendance.
- Définir le fichier de configuration YAML, les receivers OTLP, le transport, le chemin Badger et le montage du volume Docker.
- Définir la rétention, les sauvegardes, la restauration, les alertes de capacité, les accès à l’interface, les ressources et les limites d’export.
- Tester le redémarrage et la recréation du conteneur sans perte des données conservées, la restauration depuis sauvegarde, les recherches par trace_id, les pics de charge, le disque plein et l’indisponibilité du backend.
- Mesurer les volumes et la charge réels ; documenter les seuils qui justifieront une migration vers un stockage distribué.

**Périmètre validé :** Jaeger v2 all-in-one avec Badger embarqué et volume Docker persistant, pour un usage mono-nœud et des volumes modestes. Il reçoit uniquement les traces retenues par OpenTelemetry Collector, désormais requis pour le tail sampling. Versions, configuration, rétention, sauvegardes, sécurité, ressources et seuils de migration seront définis et testés à l’étape 5.

### 17.69 Politique initiale de rétention des traces — 7 jours

**Décision validée le 13 décembre 2026 :** la durée initiale de conservation des traces d’Opportunity Agent est fixée à **7 jours**. Avec le backend Badger de Jaeger v2, cette durée sera configurée par un TTL de **168 heures** (ttl.spans: 168h). Les traces expirées ne doivent plus être disponibles dans les recherches ordinaires après application du TTL. Aucun mécanisme d’archive longue durée n’est activé dans le socle initial.

#### 1. Configuration

- Déclarer explicitement le backend Badger dans le fichier YAML Jaeger v2 et définir ttl.spans: 168h.
- Déclarer ephemeral: false et monter les répertoires Badger directories.keys et directories.values sur le volume Docker persistant retenu à la section 17.68.
- Ne pas compter sur les valeurs par défaut du mode all-in-one : le stockage éphémère par défaut doit être remplacé par la configuration Badger persistante.
- La durée de 168h est une politique initiale commune ; toute modification ou dérogation doit être documentée et validée.

#### 2. Expiration et récupération d’espace

- Le TTL définit l’expiration logique des données de trace. La disparition des résultats des recherches et la récupération physique de l’espace disque peuvent suivre des mécanismes de maintenance distincts.
- Vérifier le comportement réel de la maintenance/garbage collection Badger sur la version Jaeger épinglée : périodicité, latence de purge et volume disque récupéré.
- Ne pas promettre une libération instantanée de l’espace exactement à l’échéance des 168 heures ; la capacité disque doit intégrer le délai et le coût des opérations de maintenance.
- Les traces expirées ne doivent pas être considérées comme disponibles pour une investigation ou une restauration applicative ordinaire.

#### 3. Exceptions et conservation longue durée

- Aucune archive longue durée n’est prévue dans le socle initial ; les traces suivent toutes le TTL de 7 jours.
- Un besoin d’investigation au-delà de 7 jours nécessitera une décision séparée, avec justification, contrôle d’accès, minimisation et durée de conservation définie.
- La conservation d’une trace dans une sauvegarde technique ne constitue pas une dérogation automatique à la politique de rétention ; les sauvegardes doivent elles-mêmes avoir une durée et une procédure d’expiration conformes aux règles de conservation retenues.
- Les contenus sensibles restent exclus des spans conformément aux sections 17.61, 17.65 et 17.67.

#### 4. Supervision et tests

- Mesurer le volume quotidien de traces et l’espace occupé par Badger afin de vérifier que 7 jours sont compatibles avec le disque disponible.
- Définir des alertes de capacité disque et des seuils d’intervention avant saturation.
- Tester qu’une trace de moins de 7 jours reste consultable et qu’une trace dépassant le TTL n’apparaît plus dans les recherches après expiration et maintenance.
- Vérifier le comportement lors d’un redémarrage, d’une maintenance Badger, d’un disque proche de la saturation et d’une restauration depuis sauvegarde.
- Vérifier que le TTL configuré est réellement pris en compte par la version Jaeger/Badger épinglée.

**Périmètre validé :** rétention initiale de 7 jours, configurée par ttl.spans: 168h dans Badger. Le comportement de purge physique, les paramètres de maintenance, les mesures d’occupation, les alertes, la stratégie de sauvegarde et les tests de restauration seront définis et validés à l’étape 5. Aucune archive longue durée n’est prévue initialement.

### 17.70 Stratégie d’échantillonnage des traces — tail-based

**Décisions validées les 13 décembre 2026 (sections 17.70 et 17.72) :** l’échantillonnage initial des traces est effectué après observation du résultat (*tail-based sampling*) par le processeur tail_sampling d’OpenTelemetry Collector. Les règles sont : conserver **100 % des traces en erreur**, **100 % des parcours critiques marqués**, **100 % des traces sans résultat explicitement réussi et final**, et **10 % des parcours ordinaires explicitement terminés avec succès**. Seul un succès explicite sur le span racine permet donc l’échantillonnage probabiliste à 10 %.

#### 1. Règles de conservation

- **Erreurs :** conserver toute trace comportant un span avec le statut OpenTelemetry ERROR. Les exceptions, échecs d’appels externes, erreurs de worker et échecs de workflow doivent être traduits de manière cohérente en statut ERROR sur leurs spans concernés.
- **Parcours critiques :** conserver toute trace comportant l’attribut booléen de faible cardinalité app.critical=true. Le marquage est posé explicitement dans le code sur les opérations appartenant aux familles validées en section 17.71 : authentification interservices, synchronisation EventLink, publication des opportunités et opérations IA essentielles. Les opérations exactes et leurs points d’instrumentation seront inventoriés à l’étape 5. Aucune donnée personnelle, identité, profil utilisateur ou nom de route ne sert à déduire ce statut.
- **Succès ordinaires :** seul le span racine porte app.outcome=success, attribué après la fin réussie de l’ensemble du parcours. Si la trace est non critique et ne comporte aucun span en erreur, un sous-échantillon probabiliste de 10 % est conservé.
- **Traces non classifiées ou non conclusives :** en l’absence de app.outcome=success explicite sur le span racine, conserver la trace à 100 %. Cela inclut un résultat absent, inconnu, partiel, annulé, interrompu ou toute valeur autre que success. Une trace n’est jamais considérée comme un succès ordinaire par défaut.
- Les traces qui satisfont plusieurs règles ne sont stockées qu’une fois.

#### 2. Mise en œuvre dans OpenTelemetry Collector

- Utiliser le processeur tail_sampling dans une distribution OpenTelemetry Collector qui inclut ce composant (distribution contrib ou distribution validée équivalente). La disponibilité exacte et la stabilité du processeur seront vérifiées à la version verrouillée à l’étape 5.
- Configurer les politiques du tail_sampling : status_code avec status_codes [ERROR] ; boolean_attribute sur app.critical avec value true ; politique and combinant string_attribute app.outcome avec values [success] et probabilistic avec sampling_percentage 10 ; enfin, une politique de repli conditionnelle sur le span racine qui conserve toute trace dont l’issue n’est pas explicitement success. Les politiques sont évaluées en union ; la politique de repli ne doit surtout pas devenir une règle always_sample globale qui conserverait aussi tous les succès ordinaires et annulerait le taux de 10 %.
- Jaeger v2/Badger ne reçoit que les traces sélectionnées par le Collector. Le processeur est situé avant l’exporter Jaeger dans le pipeline traces.
- La politique de repli doit examiner l’issue portée par le span racine uniquement, afin que les spans enfants dépourvus de cet attribut ne fassent pas classer à tort toutes les traces comme non classifiées. La condition OTTL exacte (ou une politique composite équivalente) sera validée contre la version du Collector épinglée à l’étape 5, notamment pour le cas où l’attribut est absent.
- Les règles de sampling ne doivent jamais être fondées sur des prompts, contenus de documents, adresses e-mail, identifiants de personne, ou autres données sensibles.

#### 3. Complétude des traces et dimensionnement

- Le tail sampler conserve les spans en mémoire pendant la fenêtre de décision. Le paramètre decision_wait, le nombre maximal de traces en mémoire, le débit attendu, la mémoire et le comportement de saturation doivent être dimensionnés à l’étape 5.
- Tous les spans d’une même trace doivent être traités par la même instance de Collector. Le déploiement initial peut commencer avec une instance ; toute réplication future exige un routage cohérent fondé sur trace_id et une architecture testée pour éviter de fragmenter une trace entre plusieurs samplers.
- Mesurer et surveiller les traces éliminées avant décision, les traces trop volumineuses, les erreurs d’évaluation des politiques, la mémoire du Collector et les délais de décision.
- Le taux de 100 % pour les erreurs et les parcours critiques est une cible de politique lorsque le pipeline fonctionne dans les limites dimensionnées ; une panne, une saturation ou une perte réseau peut toujours entraîner une perte de télémétrie. Ces scénarios doivent être testés et alertés, sans bloquer le traitement métier.

#### 4. Confidentialité et cardinalité

- Les attributs app.critical et app.outcome sont des marqueurs techniques à valeurs finies et à faible cardinalité. app.critical est défini explicitement par le code métier/instrumentation suivant la classification de la section 17.71 ; il n’est jamais inféré par une règle sur les routes ou les utilisateurs.
- Le contexte utilisateur, les prompts, les documents, les secrets, les jetons d’accès et les payloads complets sont exclus des attributs utilisés pour le sampling et des données exportées.
- La propagation du contexte de trace doit être conservée entre FastAPI, HTTPX, Dramatiq/RabbitMQ et les appels IA afin qu’une trace complète puisse être évaluée comme un ensemble.

#### 5. Vérification à l’étape 5

- Générer des traces de test en erreur, critiques, succès explicites sur le span racine, sans issue, avec issue inconnue, partielles, annulées et interrompues ; vérifier le comportement attendu de chaque règle.
- Vérifier que les erreurs, parcours critiques et traces non classifiées/non conclusives sont conservés à 100 % dans des conditions normales, tandis que seuls les succès ordinaires explicitement identifiés sur le span racine convergent vers 10 % sur une population suffisamment grande.
- Vérifier qu’une trace distribuée complète reste groupée malgré les spans produits par plusieurs processus et composants.
- Tester décision tardive, spans retardés, traces incomplètes, saturation mémoire, redémarrage du Collector, perte d’export et montée en charge.
- Mesurer l’impact du sampler sur la mémoire/CPU et vérifier que l’indisponibilité du pipeline de télémétrie ne bloque pas les traitements métier.

**Périmètre validé :** tail-based sampling dans OpenTelemetry Collector avant Jaeger v2/Badger ; 100 % des traces marquées ERROR, 100 % des parcours marqués app.critical=true, 100 % des traces dont le span racine ne porte pas explicitement app.outcome=success, et 10 % des seuls succès explicitement déclarés et non critiques. Les politiques de repli OTTL, les attributs, les paramètres de décision, les ressources, la distribution et les tests seront verrouillés à l’étape 5.
### 17.71 Classification et marquage explicite des parcours critiques

**Décision validée le 13 décembre 2026 :** les parcours critiques d’Opportunity Agent sont classés explicitement dans le code et identifiés dans la télémétrie par l’attribut booléen app.critical=true. Le statut critique n’est jamais déduit automatiquement du nom d’une route HTTP, du profil ou de l’identité d’un utilisateur, du contenu d’une requête, ni d’une heuristique non gouvernée. Cette classification alimente le tail sampling décrit à la section 17.70 : les traces critiques sont conservées à 100 % dans les conditions normales de fonctionnement du pipeline.

#### 1. Familles initiales validées

- **Authentification interservices :** opérations d’authentification et de validation des droits entre EventLink et Opportunity Agent, y compris les contrôles de signature, de validité et de protection contre les rejeux lorsqu’ils font partie d’un parcours métier critique.
- **Synchronisation EventLink :** réception, validation et intégration des événements, traitement idempotent, accusés de réception métier, réconciliation et opérations de reprise/quarantaine qui conditionnent la cohérence entre les deux services.
- **Publication des opportunités :** opérations essentielles de création, mise à jour, confirmation ou annulation de publications et de synchronisation de leurs états, lorsque leur échec peut produire une incohérence ou une information incorrecte côté EventLink.
- **Opérations IA essentielles :** étapes IA dont le résultat est nécessaire à une décision métier, à la fiabilité d’une recommandation ou à la publication d’une opportunité. Tous les appels IA auxiliaires, exploratoires ou de faible impact ne sont pas automatiquement critiques.

Ces familles constituent le périmètre initial validé. La liste exacte des opérations, commandes, tâches Dramatiq et étapes IA concernées sera inventoriée et approuvée techniquement à l’étape 5, sans élargir implicitement la classification à l’ensemble du trafic.

#### 2. Règles d’instrumentation

- Le code applicatif marque explicitement le span racine du parcours dès le début de l’opération critique, avec l’attribut booléen app.critical=true, afin que le tail sampler puisse l’observer avant la décision.
- Un mécanisme d’instrumentation commun (helper, wrapper ou convention interne testée) doit éviter les oublis et centraliser la pose du marqueur ; les noms et signatures exacts seront définis à l’étape 5.
- Pour les parcours asynchrones qui traversent RabbitMQ/Dramatiq, le contexte de trace est propagé conformément à la section 17.65. Le worker doit également marquer explicitement ses spans pertinents lorsque le traitement poursuit une opération critique ; le statut critique ne doit pas dépendre d’un en-tête arbitraire fourni par le client.
- Le marqueur peut apparaître sur le span racine et sur les spans de traitement significatifs qui doivent permettre au processeur tail_sampling de reconnaître le parcours complet. Il demeure un simple attribut technique booléen, sans identifiant utilisateur ni donnée métier sensible.
- L’attribut app.critical ne doit pas être défini sur toutes les requêtes par défaut ; chaque ajout ou retrait d’une opération de la liste critique doit être documenté et couvert par un test.

#### 3. Gouvernance et limites

- Une liste centrale, documentée et revue des opérations critiques sert de référence pour les points d’instrumentation et les tests. Les critères sont l’impact sur l’intégrité des données, la sécurité interservices, la synchronisation, la publication ou la fiabilité d’une décision métier.
- Une opération n’est pas critique simplement parce qu’elle est lente, coûteuse, appelée fréquemment ou associée à un utilisateur prioritaire.
- Les erreurs sont conservées indépendamment de ce marquage via le statut OpenTelemetry ERROR ; le marqueur critique garantit également la conservation des parcours critiques qui se terminent sans erreur.
- La présence de app.critical=true ne remplace ni les logs d’audit métier, ni les états durables, ni les mécanismes de reprise et de réconciliation.

#### 4. Vérification à l’étape 5

- Pour chaque opération inscrite à la liste, tester que le span racine ou un span de traitement reconnu porte le booléen app.critical=true.
- Tester les parcours synchrones et asynchrones et vérifier que le marqueur est visible par l’instance de tail sampler qui reçoit la trace.
- Vérifier que les opérations non classées critiques ne portent pas ce marqueur par défaut et restent soumises à la politique normale de sampling.
- Vérifier l’absence de dépendance au nom des routes, à l’identité/profil utilisateur, aux paramètres de requête ou à des attributs non fiables.
- Vérifier que chaque trace marquée critique est conservée par la politique boolean_attribute du tail_sampling, y compris lorsque le parcours se termine avec succès.
- Ajouter une revue des changements de classification et des tests de non-régression dans les contrôles CI appropriés.

**Périmètre validé :** marquage explicite en code par app.critical=true pour les familles initiales authentification interservices, synchronisation EventLink, publication des opportunités et opérations IA essentielles. Aucun classement automatique par route, utilisateur ou heuristique. La liste exacte des opérations, le mécanisme d’instrumentation partagé, la propagation aux workers et les tests seront formalisés à l’étape 5.

### 17.72 Conservation par défaut des traces non classifiées ou non conclusives

**Décision validée le 13 décembre 2026 :** toute trace qui ne peut pas être identifiée explicitement comme un succès ordinaire complet est conservée à **100 %**. Le taux probabiliste de 10 % ne s’applique qu’aux traces non critiques dont le span racine porte explicitement app.outcome=success après l’achèvement réussi du parcours. L’absence d’information n’est jamais interprétée comme une réussite.

#### 1. Règle de décision

- Conserver à 100 % les traces avec un span en statut ERROR, conformément à la section 17.70.
- Conserver à 100 % les traces marquées app.critical=true, conformément aux sections 17.70 et 17.71.
- Conserver à 100 % toute trace dont le span racine ne porte pas explicitement app.outcome=success.
- Sont notamment considérées comme non conclusives les traces dont le span racine porte partial, cancelled ou unknown, dont le résultat est absent, interrompu ou en attente, ou qui contient une valeur non reconnue. Ces cas sont conservés à 100 %.
- Appliquer le taux probabiliste de 10 % uniquement si le parcours est terminé, non critique, sans erreur, et explicitement marqué app.outcome=success sur le span racine.
- Les politiques se recouvrent volontairement : une trace qui est à la fois en erreur, critique ou non concluante ne doit être stockée qu’une seule fois.

#### 2. Source d’autorité pour le résultat

- Le span racine du parcours constitue la source d’autorité pour app.outcome. Les spans enfants ne doivent pas être tenus de répéter cet attribut.
- Le code applicatif n’écrit app.outcome=success qu’après la réussite complète du parcours suivi ; le début d’une opération, la réussite d’une étape intermédiaire ou l’acquittement technique d’un message ne suffisent pas.
- En cas d’échec, le span ou les spans pertinents portent le statut OpenTelemetry ERROR et le span racine porte app.outcome=error si l’échec détermine l’issue globale. Pour une exécution partielle, annulée ou indéterminée, le span racine porte respectivement partial, cancelled ou unknown ; si l’issue n’est pas connue, l’attribut peut rester absent et déclenche la conservation prudente.
- Le résultat final peut être établi dans un span racine qui reste ouvert jusqu’à la fin du travail asynchrone, ou par une convention de trace explicitement validée ; le cycle de vie exact des spans racines des tâches Dramatiq sera conçu et testé à l’étape 5.

#### 3. Implémentation dans tail_sampling

- Ajouter une politique de repli conditionnelle (OTTL ou mécanisme composite équivalent) qui conserve à 100 % les traces dont le span racine n’a pas explicitement app.outcome=success.
- Cette politique doit examiner le span racine uniquement. Une condition appliquée indistinctement à chaque span enfant dépourvu de l’attribut pourrait conserver toutes les traces et neutraliser le taux de 10 %.
- Ne pas utiliser une politique always_sample globale comme simple solution de repli : elle correspondrait aussi aux succès ordinaires et annulerait l’échantillonnage probabiliste souhaité.
- La syntaxe exacte de la condition, le traitement de l’attribut absent, les combinaisons avec status_code, boolean_attribute et probabilistic, ainsi que la version du processeur seront validés sur la distribution Collector retenue à l’étape 5.
- Toute incompatibilité ou impossibilité de construire une politique de repli fiable entraîne la priorité à la conservation prudente, jusqu’à résolution testée.

#### 4. Vérification et tests

- Tester au minimum les cas suivants : succès explicite sur le span racine ; attribut absent ; valeur inconnue ; résultat partiel ; annulation ; interruption ; statut ERROR sur un span enfant ; parcours critique terminé avec succès.
- Vérifier que tous les cas non classifiés/non conclusifs sont conservés à 100 % en conditions normales.
- Vérifier que seuls les succès non critiques, non erronés et explicitement conclusifs sont soumis au sous-échantillon de 10 %.
- Vérifier qu’un span enfant dépourvu d’app.outcome ne déclenche pas à lui seul la politique de repli lorsque le span racine porte explicitement app.outcome=success.
- Vérifier qu’une politique de repli ne transforme pas le taux de conservation des succès ordinaires en 100 %.
- Tester les traces asynchrones et les parcours dont la durée dépasse la fenêtre decision_wait, ainsi que les pertes de spans, redémarrages du Collector et saturations de mémoire.

**Périmètre validé :** conserver à 100 % toute trace non explicitement terminée avec succès sur son span racine ; réserver le taux de 10 % aux succès ordinaires, complets, non critiques et sans erreur. L’issue utilise l’énumération normalisée de la section 17.73 ; la politique OTTL/composite, le cycle de vie du span racine et les cas d’absence d’attribut seront vérifiés contre la version Collector verrouillée à l’étape 5.

### 17.73 Valeurs normalisées de l’issue d’un parcours — app.outcome

**Décision validée le 13 décembre 2026 :** l’attribut app.outcome porté par le span racine utilise une énumération contrôlée de cinq valeurs : success, error, partial, cancelled et unknown. Cette valeur décrit l’issue globale du parcours observé et sert de référence à la politique d’échantillonnage décrite aux sections 17.70 et 17.72. Un attribut absent n’est pas une sixième valeur : il est traité comme unknown pour appliquer la conservation prudente.

#### 1. Valeurs autorisées

- **success :** le parcours complet s’est terminé avec succès ; cette valeur n’est écrite qu’après la réussite de toutes les étapes nécessaires au résultat attendu. C’est la seule valeur qui rend une trace éligible au taux de conservation probabiliste de 10 %, sous réserve qu’elle ne soit ni critique ni en erreur.
- **error :** le parcours a échoué et n’a pas produit le résultat métier attendu. Le ou les spans concernés doivent porter le statut OpenTelemetry ERROR ; app.outcome=error sur le span racine décrit l’issue globale.
- **partial :** le parcours a terminé avec un résultat incomplet, dégradé ou partiel qui ne peut pas être déclaré comme un succès complet. Il est conservé à 100 %.
- **cancelled :** le parcours a été annulé avant son achèvement complet, que l’annulation soit demandée ou déclenchée par une règle d’exécution. Il est conservé à 100 %.
- **unknown :** le système ne peut pas déterminer avec certitude l’issue globale du parcours. Il est conservé à 100 %.

#### 2. Emplacement et règles d’écriture

- app.outcome est porté par le span racine représentant le parcours complet. Les spans enfants ne sont pas obligés de répéter cet attribut.
- La valeur success ne peut être écrite qu’au moment où le parcours est effectivement terminé avec le résultat attendu ; le succès d’une sous-étape, l’accusé technique de réception d’un message ou le simple démarrage d’un traitement ne suffisent pas.
- La valeur error doit être cohérente avec le statut OpenTelemetry ERROR d’au moins un span pertinent de la trace. Une exception technique ne doit pas être masquée en résultat success.
- Les valeurs partial, cancelled et unknown ne sont pas automatiquement transformées en statut OpenTelemetry ERROR : le statut des spans doit refléter la réalité technique, tandis que app.outcome décrit l’issue métier globale.
- Si le span racine ne peut pas écrire l’issue avant sa clôture, le mécanisme de fin de parcours doit être défini explicitement pour les traitements asynchrones ; un span racine absent ou prématurément fermé ne doit pas provoquer un succès implicite.

#### 3. Comportement de l’échantillonnage

- success : éligible au taux probabiliste de 10 % uniquement si la trace n’est pas marquée critique et ne comporte aucun span en statut ERROR.
- error : conservation à 100 %, renforcée par le statut ERROR.
- partial, cancelled et unknown : conservation à 100 %.
- Attribut app.outcome absent, illisible ou contenant une valeur non autorisée : traitement équivalent à unknown pour le sampling, donc conservation à 100 %. L’absence demeure distincte d’une valeur explicitement écrite afin de faciliter le diagnostic de l’instrumentation.
- Le processeur tail_sampling devra évaluer l’issue sur le span racine uniquement. La condition OTTL/composite exacte pour identifier ce span et traiter les valeurs absentes sera vérifiée à l’étape 5, sans qu’un span enfant dépourvu de l’attribut déclenche seul le repli.
- La validation du contrat doit rejeter ou signaler les valeurs hors énumération ; elles ne doivent pas être normalisées silencieusement en success.

#### 4. Contrat et tests à l’étape 5

- Définir un type interne strict (enum Python ou type Pydantic équivalent) avec exactement les cinq valeurs autorisées.
- Définir les transitions autorisées de l’issue au cours du cycle de vie d’un parcours et le point unique où le span racine reçoit sa valeur finale.
- Tester success, error, partial, cancelled, unknown, attribut absent, chaîne vide, valeur inconnue et valeur mal typée.
- Vérifier la cohérence entre error et le statut OpenTelemetry ERROR, sans imposer ce statut aux issues partial/cancelled/unknown.
- Vérifier que seuls les parcours success complets, non critiques et sans span en erreur sont soumis au taux de 10 % ; tous les autres cas restent conservés à 100 %.
- Tester les parcours asynchrones FastAPI → Dramatiq/RabbitMQ et la propagation du résultat global jusqu’à la décision tail-based.

**Périmètre validé :** cinq valeurs autorisées sur le span racine (success, error, partial, cancelled, unknown) ; attribut absent ou invalide traité comme unknown pour l’échantillonnage prudent ; seule la valeur success ouvre l’éligibilité au taux de 10 %. Le contrat typé, les transitions, l’écriture du span racine et les tests seront verrouillés à l’étape 5.

### 17.74 Modèle de traçage des tâches asynchrones — traces worker indépendantes et span links

**Décision validée le 13 décembre 2026 :** une tâche asynchrone exécutée par un worker Dramatiq possède sa propre trace indépendante de la requête HTTP ou de l’événement qui l’a déclenchée. Le span racine du worker est relié causalement au span producteur au moyen d’un span link OpenTelemetry. Le lien n’est pas une relation parent/enfant et ne fusionne pas les deux trace_id. Le span racine du worker porte son propre app.outcome, défini à la fin de cette exécution.

#### 1. Séparation entre requête productrice et exécution worker

- La trace HTTP représente le traitement synchrone de la requête : validation, autorisation, enregistrement de la demande et publication de la tâche dans RabbitMQ. Son app.outcome décrit uniquement l’issue de cette requête, par exemple l’acceptation et la mise en file de la tâche.
- La requête HTTP se termine selon son propre cycle de vie et n’attend pas l’exécution complète de la tâche asynchrone.
- Le worker commence une nouvelle trace avec un nouveau trace_id et un span racine représentant une exécution de tâche. Ce span couvre le traitement réellement effectué par le worker.
- La réussite de l’envoi du message ne signifie pas que le travail métier est réussi ; inversement, l’échec ultérieur du worker ne réécrit pas rétroactivement l’issue de la requête HTTP productrice.
- Pour les tâches déclenchées par APScheduler ou une orchestration sans requête HTTP, le span racine worker peut être lié au span du déclencheur planificateur lorsqu’un contexte causal existe. Sans déclencheur instrumenté, le worker commence une trace autonome.

#### 2. Propagation et création du span link

- Au moment de publier le message, le producteur injecte le contexte W3C Trace Context (traceparent et tracestate) du span courant dans des métadonnées dédiées du message.
- À la consommation, le worker extrait et valide ce contexte pour récupérer le SpanContext du producteur ; il ne l’utilise pas comme parent actif du span racine worker.
- Le worker crée son span racine avec un span link construit depuis le SpanContext extrait. Le lien exprime une relation causale consultable, tout en conservant des identités de trace distinctes.
- Les attributs du lien restent techniques, minimaux et non sensibles. Aucun prompt, contenu documentaire, secret, identité utilisateur ni payload métier complet n’est ajouté au lien.
- La création du lien au démarrage du span est privilégiée, afin que le lien soit présent dès l’émission du span et que les éventuelles décisions de sampling qui s’appuient sur les liens puissent le voir.
- La sémantique exacte des spans de publication et de consommation, les conventions de messagerie et la compatibilité des bibliothèques seront vérifiées avec les versions OpenTelemetry verrouillées à l’étape 5.

#### 2.1 En-têtes de propagation RabbitMQ — décision 17.75

- Le producteur Dramatiq transmet uniquement `traceparent` et, lorsqu’il existe, `tracestate` dans des en-têtes techniques dédiés du message RabbitMQ.
- Le worker extrait et valide ces champs à la réception avant de construire le SpanContext utilisé par le span link. Un contexte absent, malformé ou invalide ne bloque pas le traitement métier : le worker démarre une trace autonome sans lien causal exploitable et émet un signal de diagnostic technique non sensible.
- Aucun W3C Baggage n’est transmis dans les messages au titre de cette décision. Aucune donnée métier, donnée personnelle, identifiant utilisateur, secret, prompt ou contenu documentaire n’est placé dans les en-têtes de traçage.
- Les clés d’en-têtes, le format de sérialisation, la validation stricte, la taille maximale, le comportement en cas de champs multiples ou malformés et l’interopérabilité avec Dramatiq/RabbitMQ seront fixés et testés à l’étape 5.
- Les en-têtes de propagation sont des métadonnées non fiables : ils ne servent jamais à autoriser une opération, déterminer un utilisateur ou définir `app.critical`.

#### 2.2 Propagation du contexte causal lors des reprises — décision 17.76

- Chaque tentative de reprise Dramatiq crée une nouvelle trace d’exécution avec un `trace_id` propre et un span racine indépendant ; aucune relation parent/enfant n’est créée entre les tentatives.
- Le contexte causal du déclencheur initial est conservé avec les métadonnées techniques de reprise et transmis à chaque tentative afin que chacune puisse créer un span link vers le span producteur d’origine.
- Le contexte de la tentative immédiatement précédente peut être conservé séparément et donner lieu à un second span link lorsque ce lien apporte une valeur diagnostique réelle. Il ne remplace jamais le lien vers le déclencheur initial.
- La propagation reste limitée aux champs W3C `traceparent` et `tracestate`, dans des métadonnées dédiées et validées ; aucun W3C Baggage ni donnée métier ou personnelle n’est transmis.
- Un contexte absent, invalide ou devenu inexploitable ne bloque pas la reprise : le worker démarre une trace autonome et émet un diagnostic technique non sensible. Les métadonnées de traçage ne déterminent jamais l’autorisation, l’identité ou la criticité métier.
- Les tests de l’étape 5 couvriront plusieurs reprises successives, l’unicité des `trace_id`, la conservation du contexte d’origine, les liens facultatifs vers la tentative précédente, les republications RabbitMQ et les cas de contexte absent ou invalide.

#### 3. Résultat et reprises

- Le span racine worker porte app.outcome selon l’énumération de la section 17.73. La valeur est écrite lorsque l’exécution considérée est terminée : success, error, partial, cancelled ou unknown.
- Le résultat du worker décrit l’exécution observée ; l’état métier durable du travail logique (en cours, repris, terminé ou en échec final) reste conservé dans PostgreSQL selon les règles métier et ne dépend pas de la seule présence d’une trace.
- Chaque tentative de reprise Dramatiq possède sa propre trace d’exécution et son propre résultat. Elle est reliée par span link au déclencheur d’origine et peut aussi être reliée à la tentative précédente si cette relation apporte une valeur diagnostique.
- Une tentative échouée porte son issue error et ses spans pertinents au statut ERROR, même si une reprise ultérieure réussit ; cela conserve la preuve de l’échec transitoire sans transformer l’échec de tentative en état final du travail métier.
- Le marqueur app.critical est posé explicitement dans le code du worker selon la classification de la section 17.71 ; il n’est pas accepté aveuglément depuis des métadonnées non fiables du message.

#### 4. Effet sur l’échantillonnage

- Le tail sampler prend une décision séparée pour chaque trace_id. Le span link n’entraîne pas automatiquement la conservation de la trace productrice lorsque la trace worker est conservée, ni l’inverse.
- Chaque trace worker est évaluée selon ses propres statuts de spans, son app.critical et son app.outcome racine, conformément aux sections 17.70 à 17.73.
- Les traces worker en erreur, critiques ou non conclusives sont donc conservées à 100 % selon les règles existantes. Les traces worker explicitement réussies, ordinaires et non critiques sont éligibles au taux de 10 %.
- La trace HTTP productrice fait l’objet de sa propre décision de sampling, selon son propre app.outcome et sa classification éventuelle.
- La consultation doit permettre de retrouver le lien causal entre les deux traces ; les capacités d’affichage des span links dans Jaeger et leur accessibilité par recherche seront testées avant de considérer l’expérience de diagnostic comme validée.

#### 5. Vérification à l’étape 5

- Vérifier que la trace HTTP productrice se termine sans attendre la tâche worker et conserve son propre app.outcome.
- Vérifier que chaque exécution worker possède un nouveau trace_id et un span racine distinct du span producteur.
- Vérifier que le span racine worker contient le span link vers le bon contexte producteur et que le lien ne devient pas une relation parent/enfant.
- Tester les tâches réussies, échouées, partielles, annulées, inconnues, retardées, reprises et exécutées plusieurs fois.
- Vérifier qu’une tentative échouée puis une tentative réussie donnent des traces d’exécution distinctes, reliées causalement, avec leurs propres issues.
- Vérifier que le tail sampling décide séparément sur la trace HTTP et la trace worker, selon la politique de chacune.
- Vérifier les déclenchements APScheduler, les messages dont le contexte W3C est absent ou invalide, la propagation contrôlée et l’absence de fuite de données sensibles.

**Périmètre validé :** une trace indépendante par exécution worker, span racine lié causalement au producteur par span link sans parenté de trace, et app.outcome propre à l’exécution worker. Les traces productrices et worker sont échantillonnées séparément ; les reprises créent des traces distinctes. La propagation, les conventions de messagerie, les liens, l’affichage Jaeger et les tests seront verrouillés à l’étape 5.

| 2026-12-13 | Validation de la propagation du contexte causal lors des reprises Dramatiq. | Chaque tentative crée une nouvelle trace avec son propre `trace_id` et conserve un span link vers le déclencheur initial ; un second lien vers la tentative précédente est facultatif lorsqu’il apporte une valeur diagnostique. Aucune parenté parent/enfant n’est créée entre tentatives. Le contexte d’origine est conservé séparément lors des republications ; propagation limitée à `traceparent` et `tracestate`, sans Baggage. Tests multi-reprises, sérialisation et cas dégradés à l’étape 5. |

### 17.82 Parsing des flux RSS et Atom — feedparser

**Décision validée le 14 décembre 2026 :** `feedparser` est retenu comme bibliothèque initiale pour analyser les contenus de flux RSS et Atom déjà téléchargés par les connecteurs. La version de référence vérifiée au moment de la décision est **6.0.14**, publiée le 30 juillet 2026 ; elle déclare la compatibilité avec Python 3.14 et est distribuée sous licence BSD-2-Clause. La version exacte sera épinglée dans le lockfile et revérifiée avec l'ensemble du socle à l'étape 5.

#### 1. Périmètre et formats

- `feedparser` analyse le corps reçu (octets ou texte) et normalise les structures des flux ; il n'est pas responsable du téléchargement réseau. Le connecteur fournit le contenu HTTP déjà récupéré par HTTPX, après application de la politique d'accès, de `robots.txt`, des limites par origine et des validateurs HTTP.
- Les formats initiaux ciblés sont RSS 0.9x, RSS 1.0/RDF, RSS 2.0, Atom 0.3 et Atom 1.0, dans la mesure où les flux réels respectent leurs structures et extensions prises en charge.
- Le connecteur appelle le parseur sur le contenu déjà téléchargé. Il ne lui transmet pas une URL distante pour déclencher une récupération réseau interne ; HTTPX demeure l'unique couche responsable du transport, des délais, des redirections, des validateurs et des limites.
- JSON Feed, les sitemaps XML et les calendriers iCalendar (`.ics`) ne sont pas inclus dans ce choix. Ils constituent des formats et connecteurs distincts à évaluer.

#### 2. Données extraites et normalisation

- Au niveau du flux, conserver lorsqu'ils existent le titre, le lien, la description/sous-titre, la langue déclarée, les informations d'éditeur et les métadonnées utiles à la provenance.
- Au niveau de chaque entrée, extraire l'identifiant externe (`id`/`guid`), le lien, le titre, le résumé, le contenu, l'auteur, les catégories/tags, les références médias et les dates de publication et de mise à jour lorsqu'ils sont disponibles.
- Préserver la valeur source des dates et métadonnées ; convertir les dates exploitables en représentations temporelles normalisées conformément à la politique UTC de la section 17.52. Une date absente, invalide ou ambiguë reste inconnue et ne doit pas être inventée.
- Conserver la provenance du flux, l'URL de l'entrée, les identifiants externes et l'horodatage de récupération afin de rattacher chaque élément au Source Item correspondant.
- Utiliser les identifiants de flux et d'entrée lorsqu'ils sont stables ; à défaut, employer une URL canonique fiable et les mécanismes de déduplication déjà définis. Un titre seul n'est pas un identifiant stable.

#### 3. Flux mal formés, sécurité et complétude

- Examiner le marqueur `bozo` et, lorsqu'il existe, l'exception associée pour détecter les problèmes de syntaxe ou de conformité. Un flux signalé comme mal formé peut parfois fournir des entrées récupérables : préserver les éléments valides lorsque c'est sûr, mais marquer la collecte comme dégradée/partielle et ne pas la présenter comme complète.
- Un flux vide, invalide, inaccessible ou partiellement analysé ne signifie pas qu'aucune opportunité n'existe. Les erreurs de parsing, les limites de taille et les statuts de collecte sont transmis au Source Manager/Job History.
- Conserver l'assainissement HTML fourni par défaut par `feedparser` pour les champs HTML pris en charge ; ne pas désactiver ce mécanisme pour accepter du contenu brut non fiable. L'assainissement ne remplace pas l'encodage sûr à l'affichage ni les contrôles de sécurité du pipeline.
- Ne jamais exécuter de HTML, JavaScript, URL embarquée ou contenu de flux comme une instruction. Les contenus, liens et pièces référencées restent des entrées externes non fiables.
- Les tailles de réponse, délais, encodages et ressources de parsing restent bornés par les limites du connecteur et des workers ; les cas de surcharge ou de contenu anormal sont signalés explicitement.

#### 4. Collecte incrémentale et interaction avec HTTPX

- Le téléchargement du flux utilise le client HTTP commun HTTPX, les règles `robots.txt` de la section 17.25.5, la régulation par origine de la section 17.25.7 et la politique de revalidation conditionnelle de la section 17.25.6 lorsqu'elle est applicable.
- Les validateurs HTTP (`ETag`, `Last-Modified`) et les réponses 304/200 suivent la décision 17.80. Le parseur ne maintient pas une seconde couche de réseau ou de cache indépendante.
- Les entrées déjà connues sont rapprochées à partir des identifiants externes, URL et empreintes disponibles. Une entrée modifiée met à jour sa référence/source item et sa provenance sans créer automatiquement une nouvelle opportunité canonique.
- La disparition d'une entrée d'un flux lors d'une collecte ultérieure ne prouve pas sa suppression ou son expiration : les flux publient souvent seulement une fenêtre limitée d'éléments. Toute transition de cycle de vie doit reposer sur une preuve explicite ou une autre source fiable.
- Un flux partiellement récupéré ou analysé conserve son niveau de complétude ; il ne doit pas écraser par omission des métadonnées précédemment vérifiées.

#### 5. Compatibilité et essais avant production

Les essais de l'étape 5 couvriront Python 3.14, la version épinglée et ses dépendances, les variantes RSS/Atom réellement rencontrées, encodages, caractères accentués, namespaces et extensions, dates avec/sans fuseau, identifiants absents ou répétés, contenus HTML, flux mal formés avec entrées récupérables, réponses vides et limites de taille. Ils vérifieront aussi l'absence d'appel réseau interne lorsqu'un corps est fourni, l'assainissement HTML, la préservation des données de provenance, l'idempotence des réingestions et l'absence de faux effacements lorsque des éléments disparaissent du flux.

**Périmètre initial :** `feedparser` 6.0.14 pour analyser les corps RSS/Atom déjà téléchargés ; HTTPX pour le transport, les validateurs et les limites ; PostgreSQL pour les références, identifiants, états et métadonnées durables. Aucun parseur de sitemap XML ou iCalendar n'est inclus dans cette décision.

### 17.83 Parsing des sitemaps XML — defusedxml.ElementTree

**Décision validée le 14 décembre 2026 :** `defusedxml.ElementTree` est retenu comme parseur XML initial pour les sitemaps et index de sitemaps. HTTPX reste responsable du téléchargement ; le parseur travaille uniquement sur les octets déjà récupérés. La version exacte de `defusedxml` et sa compatibilité avec Python 3.14.11 seront vérifiées et verrouillées à l'étape 5.

#### 1. Périmètre et formats

- Prendre en charge les sitemaps XML de type `urlset` et les index de sitemaps `sitemapindex`, conformément au protocole Sitemaps.
- Prendre en charge les fichiers compressés `.xml.gz` avec une décompression contrôlée. La taille du fichier compressé ne remplace jamais la limite portant sur le contenu décompressé.
- Utiliser le parsing incrémental lorsque la taille ou le nombre d'entrées le justifie, sans charger inutilement l'ensemble de l'arbre XML en mémoire.
- Les extensions spécialisées (images, vidéos, actualités et autres namespaces) ne sont exploitées que si leur intérêt métier, leur schéma et les règles de sécurité sont évalués ; elles ne doivent pas être interprétées comme des opportunités en elles-mêmes.

#### 2. Données extraites

- Conserver chaque URL découverte et, lorsqu'il existe, son champ `lastmod`, ainsi que l'URL du sitemap parent, l'origine, l'horodatage de récupération et la provenance.
- `lastmod` est un indice fourni par l'éditeur sur la dernière modification de la page. Il ne constitue ni une preuve que la page a effectivement changé, ni une preuve que l'opportunité est encore ouverte ou valide.
- Préserver les dates sources et les normaliser selon la politique temporelle de la section 17.52 lorsque leur format et leur fuseau sont exploitables. Une date absente ou invalide reste inconnue.
- Les URL deviennent des pistes de découverte. Elles sont soumises au pipeline normal de collecte, d'extraction, de vérification et de déduplication ; leur présence dans un sitemap ne valide pas le contenu.

#### 3. Limites et sécurité XML

- Respecter les limites du protocole Sitemaps : au plus 50 000 URL par sitemap et 50 Mo (52 428 800 octets) de contenu non compressé par fichier. Appliquer également ces limites à la sortie de décompression des fichiers `.xml.gz`.
- Définir des plafonds opérationnels supplémentaires pour le nombre d'index imbriqués ou suivis, le nombre total de sitemaps par découverte, la taille compressée, le taux de décompression, la durée de traitement, la profondeur XML et la mémoire consommée. Ces valeurs seront calibrées et testées à l'étape 5.
- Désactiver et rejeter les DTD, entités XML et résolutions externes. Le parseur défensif ne doit ouvrir aucun fichier local ni effectuer de requête réseau à partir d'une déclaration XML.
- Valider la structure attendue et les namespaces ; les documents invalides, tronqués ou partiellement décompressés produisent un état explicite d'échec ou de traitement partiel, jamais un succès complet silencieux.
- Les données XML restent non fiables. Les URL extraites sont validées avant requête : seuls les schémas autorisés sont admis, les destinations locales/privées et les mécanismes de contournement SSRF sont bloqués, puis les contrôles d'accès de source, de `robots.txt` et de limitation par origine sont réappliqués.

#### 4. Collecte et déduplication

- HTTPX réalise les téléchargements avec la politique commune de délais, redirections, validateurs HTTP, budgets, limitation par origine et gouvernance. Le parseur n'accepte pas une URL distante comme moyen de téléchargement.
- Dédupliquer les sitemaps et URL à partir de références normalisées et de leur provenance ; prévenir les cycles d'index et limiter les répétitions lors des collectes périodiques.
- Une URL absente d'une collecte ultérieure n'est pas automatiquement considérée comme supprimée ou expirée. De même, un changement de `lastmod` déclenche au plus une revalidation de la page selon les règles existantes, pas une validation métier automatique.
- Une erreur sur un sitemap ne doit pas interrompre l'exploration des autres sources indépendantes. La couverture et la complétude du traitement sont conservées dans l'historique des tâches.

#### 5. Compatibilité et essais avant production

Les essais de l'étape 5 vérifieront la compatibilité Python 3.14, la version épinglée et ses dépendances ; les structures `urlset` et `sitemapindex` ; namespaces et dates `lastmod` ; compression gzip et plafonds après décompression ; limites d'entrées et de taille ; documents tronqués, mal formés et malveillants ; DTD/entités/références externes ; profondeur et cycles d'index ; URL non autorisées et destinations privées ; idempotence, provenance, mémoire et durée de parsing.

**Périmètre initial :** HTTPX pour le transport, `defusedxml.ElementTree` pour l'analyse XML défensive, PostgreSQL pour les références, états et métadonnées durables. Aucun service de crawling ou moteur de sitemap dédié n'est ajouté.

### 17.84 Parsing des flux JSON Feed — bibliothèque standard `json` et Pydantic

**Décision validée le 14 décembre 2026 :** le module standard `json` de Python est retenu pour décoder les flux JSON Feed ; les modèles Pydantic déjà retenus dans le socle servent à valider et normaliser les structures métier. Aucune bibliothèque spécialisée supplémentaire n'est ajoutée. Le format cible initial est JSON Feed 1.1, avec compatibilité de lecture pour la version 1.0. La validation du schéma, les limites et les comportements exacts seront testés avec Python 3.14.11 à l'étape 5.

#### 1. Périmètre et transport

- Le connecteur télécharge le corps du flux par HTTPX. Le parseur reçoit des octets ou du texte déjà téléchargés et ne réalise aucun accès réseau à partir d'une URL.
- Préférer le type MIME `application/feed+json`. Accepter également `application/json` lorsque le contenu est effectivement conforme au format JSON Feed ; le seul type MIME ne suffit pas à déclarer un document comme flux.
- Reconnaître le champ `version` et les URI de schéma JSON Feed 1.1 et 1.0. Toute version non prise en charge est signalée comme telle ; elle n'est pas interprétée silencieusement selon un schéma supposé.
- La collecte utilise le client HTTP commun, les validateurs conditionnels, les limites par origine, la gouvernance et les politiques d'accès déjà définies.

#### 2. Validation et extraction

- Exiger les champs racine requis par le format : `version`, `title` et `items`. Le type et la structure de chacun sont vérifiés avant l'ingestion.
- Chaque élément ingéré doit posséder un `id` de type chaîne non vide, conformément au contrat JSON Feed. Un élément dépourvu d'identifiant stable est rejeté ou mis en quarantaine ; aucun identifiant métier ne doit être inventé à partir du seul titre.
- Extraire, lorsqu'ils existent, `url`, `external_url`, `title`, `content_text`, `content_html`, `summary`, les auteurs, tags, dates de publication/modification, pièces jointes et métadonnées de langue.
- Préserver la valeur source et la provenance du flux, l'identifiant de l'élément, l'URL de l'entrée et l'horodatage de récupération. Normaliser les dates exploitables selon la politique temporelle UTC de la section 17.52 ; une date absente, invalide ou ambiguë reste inconnue.
- Les propriétés d'extension, notamment les clés préfixées par un caractère de soulignement, ne sont conservées que comme données complémentaires isolées. Elles ne modifient pas les règles métier sans schéma et usage explicitement approuvés.
- Les contenus HTML sont non fiables : leur assainissement, leur encodage lors de l'affichage et les protections contre les injections restent obligatoires. Aucun HTML, script, lien ou contenu ne peut être exécuté comme instruction.

#### 3. Robustesse et limites

- Utiliser le décodeur standard en mode strict et configurer le traitement pour rejeter les constantes non conformes à JSON (telles que NaN et Infinity) ainsi que les clés dupliquées, qui pourraient rendre l'interprétation ambiguë entre composants.
- Appliquer des limites avant et pendant le traitement : taille maximale du corps, profondeur d'imbrication, nombre d'éléments, taille des chaînes et budget de mémoire/temps. Les valeurs exactes sont mesurées et définies à l'étape 5.
- Rejeter un document JSON syntaxiquement invalide ou dont la structure racine ne satisfait pas le schéma. Les éléments individuellement invalides sont signalés explicitement ; leur éventuelle mise en quarantaine ne doit pas rendre la collecte complète par erreur.
- Valider les champs avec Pydantic sans supposer qu'une validation de type suffit à prouver la véracité, l'actualité ou l'éligibilité métier de l'annonce.
- Les champs inconnus ne sont ni exécutés ni transformés en propriétés métier implicites. La politique de conservation des extensions reste soumise à la minimisation et aux règles de rétention.

#### 4. Collecte incrémentale et déduplication

- Les validateurs HTTP `ETag` et `Last-Modified`, ainsi que les réponses 304/200, suivent la décision 17.80. Aucun second cache réseau indépendant n'est ajouté au parseur.
- Utiliser l'identifiant `id` propre à chaque élément dans le périmètre du flux et conserver la provenance. Si le même identifiant change de contenu, mettre à jour le Source Item concerné et son historique selon les règles de versionnement ; ne pas créer automatiquement une nouvelle opportunité canonique.
- Une nouvelle collecte qui ne contient plus un ancien élément ne prouve pas que celui-ci a été supprimé, expiré ou invalidé. Les instantanés de flux peuvent être limités ou éditoriaux ; toute transition métier doit reposer sur une preuve distincte.
- Une erreur de téléchargement, de décodage ou de validation conserve un état d'échec/partiel explicite et ne doit pas écraser des informations antérieurement vérifiées.

#### 5. Compatibilité et essais avant production

Les essais de l'étape 5 couvriront les flux conformes 1.1 et 1.0, versions inconnues, types MIME, encodages et caractères accentués, champs requis absents, identifiants vides/dupliqués, contenus texte et HTML, auteurs, tags, dates avec/sans fuseau, pièces jointes, extensions, JSON invalide, clés dupliquées, constantes non standard, profondeurs et tailles excessives, nombreux éléments et réingestions répétées. Ils vérifieront également l'absence d'appel réseau interne, les validations Pydantic, l'assainissement HTML, la traçabilité et l'absence de suppression erronée à la disparition d'un élément.

**Périmètre initial :** HTTPX pour le transport, `json` de Python pour le décodage, Pydantic pour la validation/normalisation, PostgreSQL pour les identifiants, références, états et métadonnées. Aucune dépendance de parsing JSON Feed spécialisée n'est ajoutée.

### 17.85 Parsing des calendriers iCalendar — `icalendar`

**Décision validée le 14 décembre 2026 :** la bibliothèque Python `icalendar` est retenue pour parser les calendriers iCalendar au format `.ics`. La version de référence est **7.3.3**, publiée le 8 décembre 2026 ; elle déclare la compatibilité avec Python 3.14 et utilise la licence BSD-2-Clause. Ces éléments, les dépendances et la compatibilité effective avec Python 3.14.11 seront revérifiés avant verrouillage à l'étape 5.

#### 1. Transport et périmètre

- HTTPX télécharge les calendriers ; `icalendar` reçoit uniquement le contenu déjà récupéré et ne réalise aucun accès réseau.
- Le périmètre initial d'exploitation métier est le composant `VEVENT`. Les composants `VTODO`, `VJOURNAL` et `VALARM` peuvent être reconnus pour préserver la structure ou signaler leur présence, mais ne sont pas convertis en opportunités.
- La présence d'un événement dans un calendrier ne prouve pas à elle seule qu'il s'agit d'une opportunité ouverte, éligible ou encore valide. Les événements sont des pistes soumises au pipeline de vérification habituel.
- Les propriétés inconnues ou extensions ne modifient pas les règles métier sans schéma et approbation explicites.

#### 2. Données d'événement à conserver

Pour chaque `VEVENT`, extraire et conserver lorsqu'ils existent :

- `UID`, `DTSTAMP`, `DTSTART`, `DTEND`, `DURATION` et `LAST-MODIFIED` ;
- `SUMMARY`, `DESCRIPTION`, `URL`, `LOCATION`, `STATUS`, `CATEGORIES` et les références organisateur/contact pertinentes ;
- les propriétés de récurrence `RRULE`, `RDATE`, `EXDATE` et `RECURRENCE-ID` ;
- l'URL du calendrier source, l'identifiant de la source, la date de récupération et les informations nécessaires à la provenance.

Un UID est interprété dans le contexte du calendrier et de la source : il ne constitue pas seul un identifiant global pour tous les calendriers. L'absence d'UID, les collisions et les changements de contenu sont traités explicitement sans fabriquer silencieusement une identité métier.

#### 3. Dates et fuseaux horaires

- Distinguer les valeurs de type `DATE` (événement sur journée entière), les `DATE-TIME` exprimés en UTC, les `DATE-TIME` locaux avec paramètre `TZID` et les dates/heures flottantes sans fuseau.
- Préserver les composants `VTIMEZONE` et les identifiants de fuseau du calendrier afin d'interpréter correctement les heures locales qui en dépendent. Si un `TZID` ne peut pas être résolu de manière sûre, conserver la valeur source et marquer l'heure comme non résolue au lieu d'inventer un décalage.
- Appliquer la politique UTC/IANA de la section 17.52 sans convertir arbitrairement une valeur flottante en UTC. La règle métier qui rattache une heure flottante à un fuseau doit être explicitement définie par la source ou le contexte approuvé.
- Respecter les différences entre `DTEND` et `DURATION`, les événements sans heure de fin et les événements sur journée entière. Une borne de fin exclusive ou une durée ne doit pas être réinterprétée comme une heure de fin inclusive.
- Les dates invalides, inexistantes ou ambiguës lors d'un changement d'heure d'été/hiver sont signalées et conservées comme incertaines ; aucune date d'échéance d'opportunité ne doit être inventée.

#### 4. Récurrences et exceptions

- Préserver les règles `RRULE`, dates additionnelles `RDATE`, exclusions `EXDATE` et identifiants d'occurrence modifiée `RECURRENCE-ID` comme données structurées.
- Ne pas développer toutes les occurrences au moment de l'ingestion. Toute expansion ultérieure doit être bornée par une fenêtre temporelle, un nombre maximal d'occurrences, une profondeur/calcul limité et un budget de ressources.
- Ne pas assimiler une occurrence récurrente à une opportunité distincte sans règle métier explicite. Conserver le lien entre l'événement maître, les occurrences et les exceptions afin de ne pas perdre la filiation.
- Aucun moteur indépendant de calcul de récurrence n'est ajouté à cette décision. `recurring-ical-events` reste un candidat non activé, car sa licence LGPL-3.0-or-later doit être examinée avant inclusion dans le produit. Une implémentation limitée ou une autre bibliothèque ne pourra être retenue qu'après comparaison de conformité RFC, de sécurité, de maintenance et de licence.

#### 5. Sécurité, qualité et collecte incrémentale

- Traiter les fichiers et leurs propriétés textuelles comme des entrées externes non fiables. Ne pas exécuter de contenu, suivre automatiquement les URL embarquées ou interpréter une description comme une instruction.
- Borner la taille téléchargée, le nombre et la profondeur des composants, la longueur des propriétés, les lignes/contenus anormaux, le temps de parsing et l'utilisation mémoire. Les valeurs précises seront calibrées à l'étape 5.
- Un fichier tronqué, mal formé ou contenant des composants invalides produit un état d'échec ou de traitement partiel explicite ; il ne doit pas écraser des événements antérieurement vérifiés.
- Appliquer les règles de collecte HTTP, validateurs, limites par origine, gouvernance et rétention déjà définies. La mise à jour d'un calendrier est rapprochée par source et UID, avec conservation des versions et exceptions.
- La disparition d'un événement du prochain fichier ne prouve pas une annulation. Seul un statut explicite et interprétable, une mise à jour fiable ou une autre preuve peut justifier une transition métier.

#### 6. Compatibilité et essais avant production

Les essais de l'étape 5 vérifieront Python 3.14.11, la version épinglée et ses dépendances ; événements `VEVENT` valides et invalides ; champs absents et UID répétés ; événements sur journée entière ; UTC, TZID, VTIMEZONE et heures flottantes ; changements d'heure ; DTEND/DURATION ; propriétés multilignes et encodages ; RRULE/RDATE/EXDATE/RECURRENCE-ID ; exceptions et annulations ; calendriers volumineux ou mal formés ; parsing partiel, provenance, idempotence, limites de ressources et conformité des licences.

**Périmètre initial :** HTTPX pour le transport, `icalendar` pour parser le format, PostgreSQL pour les références, événements, versions et métadonnées. Aucun moteur d'expansion illimitée des récurrences ni dépendance récurrente supplémentaire n'est activé par cette décision.

## 18. Étape 3 — Arborescence et responsabilités du dépôt

**ÉTAT : CLÔTURÉE — décisions 18.1 à 18.23 consolidées et validées le 2026-12-14.** L'arborescence complète, les responsabilités des modules, les frontières de dépendances, la configuration, les tests, l'infrastructure, les scripts, la documentation, la CI et les contrôles de sécurité sont définis. Cette clôture porte sur la conception du dépôt : elle ne signifie pas que les dossiers, fichiers de code, images Docker, pipelines CI ou services ont déjà été créés ou exécutés.

### 18.1 Séparation des stacks au niveau racine

**Décision validée le 14 décembre 2026 :** le dépôt est organisé autour de stacks clairement séparées et nommées selon leur responsabilité. Une personne qui ouvre le dépôt doit pouvoir distinguer immédiatement le code applicatif, l'infrastructure, la documentation, les scripts et l'automatisation CI.

#### Arborescence racine approuvée

<pre>
eventlink-opportunity-agent/
│
├── backend/                       # Projet Python unique Opportunity Agent
│   ├── .python-version            # Python 3.14.11
│   ├── pyproject.toml             # Dépendances et outils Python
│   ├── uv.lock                    # Résolution reproductible
│   ├── src/
│   │   └── opportunity_agent/
│   │       ├── api/               # Adaptateur HTTP entrant FastAPI
│   │       ├── application/       # Cas d'utilisation, orchestration et workflows
│   │       ├── domain/            # Entités, règles et invariants métier
│   │       ├── connectors/        # Collecte depuis les sources autorisées
│   │       ├── ai/                # Analyse, extraction, embeddings et RAG
│   │       ├── integrations/      # Communications sortantes vers les systèmes externes
│   │       ├── persistence/      # PostgreSQL et implémentations de stockage
│   │       ├── messaging/         # Exécution asynchrone Dramatiq/RabbitMQ
│   │       ├── scheduling/        # Déclenchements temporels APScheduler
│   │       ├── observability/     # Instrumentation et conventions de télémétrie
│   │       ├── configuration/    # Paramètres typés et secrets d'exécution
│   │       └── bootstrap/         # Composition et démarrage des processus
│   │
│   ├── migrations/                # Révisions Alembic
│   └── tests/                     # Tests du backend
│
├── infrastructure/                # Définitions des services et de l'exécution
│   ├── docker/
│   ├── compose/
│   ├── postgres/
│   ├── rabbitmq/
│   └── observability/
│
├── docs/                          # Documentation de conception et d'exploitation
├── scripts/                       # Commandes de développement, qualité et opérations
├── .github/                       # Workflows GitHub Actions et modèles de PR
│
├── .dockerignore
├── .editorconfig
├── .gitattributes
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE
</pre>

#### Responsabilités et frontières obligatoires

1. **backend/ et infrastructure/ ne se mélangent pas.** Le backend contient le code Python de l'application. L'infrastructure contient les fichiers nécessaires à la construction et à l'exécution des services (Docker, Compose, PostgreSQL, RabbitMQ et observabilité). Aucun code métier ne doit être placé dans l'infrastructure ; les configurations de déploiement ne doivent pas être dispersées dans le package Python.
2. **connectors/ et integrations/ ont des sens distincts.** Les connecteurs récupèrent des données depuis les sources d'opportunités autorisées et alimentent le pipeline entrant. Les intégrations communiquent avec les systèmes externes auxquels l'application envoie des commandes ou des résultats, notamment EventLink et les fournisseurs techniques. Cette distinction évite un dossier générique mélangeant collecte et communication sortante.
3. **ai/ ne collecte pas et ne possède pas les règles métier.** Ce module porte les capacités d'analyse, d'extraction, d'embeddings et de récupération/génération RAG. Les connecteurs fournissent les contenus ; les cas d'utilisation orchestrent leur traitement ; le domaine et les services de validation gardent la maîtrise des invariants et décisions métier.
4. **domain/ reste indépendant des frameworks et fournisseurs.** Les entités et règles métier ne dépendent pas directement de FastAPI, SQLAlchemy, PostgreSQL, Dramatiq, RabbitMQ, LiteLLM ou d'un fournisseur IA.
5. **application/ orchestre sans absorber les responsabilités spécialisées.** Il coordonne les cas d'utilisation et les workflows en s'appuyant sur le domaine et sur les ports définis dans application/ports/ ; les connecteurs, l'IA, les intégrations et la persistance fournissent les implémentations de ces ports sans être importés comme détails concrets par les cas d'utilisation. Il ne devient pas un dossier fourre-tout.
6. **L'observabilité est séparée selon son rôle.** backend/src/opportunity_agent/observability/ contient l'instrumentation et les conventions utilisées par le code applicatif ; infrastructure/observability/ contient les configurations des collecteurs et services de supervision/traçage. La présence des deux dossiers ne constitue pas un doublon.
7. **backend/ reste initialement une seule application Python modulaire.** Les répertoires internes sont des frontières de modules et de responsabilités, pas des microservices autonomes. Les processus API, workers et Scheduler pourront être exécutés séparément sans dupliquer le package ni créer plusieurs projets Python indépendants au démarrage.
8. **Le dépôt ne contient pas l'interface utilisateur EventLink.** L'expérience utilisateur, les écrans et les notifications visibles restent sous la responsabilité du projet EventLink. Ce dépôt expose les contrats et services nécessaires à son intégration.
9. **Les dossiers racine ont une finalité non ambiguë.** docs/ contient les documents de référence ; scripts/ les automatismes explicites sans logique métier réutilisable ; .github/ les workflows d'automatisation GitHub. Aucun dossier générique comme misc/, helpers/ ou stuff/ n'est prévu.
10. **Les fichiers de configuration Python ont une frontière dédiée.** Leur emplacement dans backend/ est arrêté par la décision 18.2 ; les versions, dépendances, réglages des outils et conventions de commandes sont détaillés dans cette section et seront complétés au fil de l'étape 3.

#### Conséquences et limites de cette décision

- La séparation visible des stacks au premier niveau du dépôt est obligatoire et ne peut être réduite à une simple convention interne au code.
- Les noms approuvés ci-dessus constituent la base de l'arborescence ; les sous-dossiers internes et fichiers précis sont détaillés dans les décisions 18.2 à 18.21. Les fichiers d'implémentation et leurs versions reproductibles seront créés et qualifiés à l'étape 5.
- Les dossiers ne sont pas créés et aucun composant n'est implémenté par la présente décision. L'étape 3 reste une étape de conception jusqu'à sa clôture ; l'implémentation demeure bloquée par la règle des étapes 1 à 4.
- Toute évolution ultérieure de cette structure doit préciser le problème résolu, les frontières concernées, les dépendances autorisées et l'impact sur la lisibilité du dépôt.

### 18.2 Emplacement des fichiers de configuration du projet Python

**Décision validée le 14 décembre 2026 :** tous les fichiers qui définissent le projet Python Opportunity Agent sont regroupés dans le répertoire backend/. La racine du dépôt ne contient pas de second projet Python ni de configuration Python concurrente.

#### Organisation approuvée

<pre>
backend/
├── .python-version    # Version de référence : Python 3.14.11
├── pyproject.toml     # Métadonnées, dépendances et configuration des outils
├── uv.lock            # Résolution exacte des dépendances, versionnée dans Git
├── .venv/             # Environnement virtuel local, ignoré par Git
├── src/
├── migrations/
└── tests/
</pre>

#### Règles de placement et d'utilisation

1. **Un seul projet uv.** backend/ est la racine du projet Python. Le fichier pyproject.toml y déclare les métadonnées du projet, la plage Python déjà validée (>=3.14,<3.15), les dépendances et les paramètres des outils de développement.
2. **Un seul fichier de verrouillage.** uv.lock est placé à côté du pyproject.toml dans backend/ et est versionné. Il représente la résolution reproductible des dépendances de ce projet ; il ne doit pas être dupliqué à la racine.
3. **Version Python locale au backend.** backend/.python-version indique Python 3.14.11, conformément à la décision 17.63. Cette sélection n'impose pas de modifier le Python global de la machine.
4. **Environnement virtuel local.** backend/.venv/ est créé par uv à côté du projet et reste non versionné. Le .gitignore à la racine devra l'exclure explicitement, en même temps que les autres environnements et fichiers locaux sensibles.
5. **Configuration centralisée des outils Python.** Ruff, Pyright et pytest (ainsi que leurs options de couverture et d'asynchronisme) sont configurés dans le pyproject.toml du backend, sauf justification documentée d'un fichier dédié. Les workflows GitHub Actions réutilisent cette même configuration au lieu de maintenir des règles divergentes.
6. **Commandes exécutées depuis la racine.** Les scripts et instructions de développement ciblent explicitement backend/ avec l'option uv --project backend. Exemple de synchronisation : uv --project backend sync. Cette convention évite de dépendre du répertoire courant de l'utilisateur et rend les commandes reproductibles depuis le dépôt.
7. **Pas de configuration Python à la racine par défaut.** Aucun pyproject.toml, uv.lock, .python-version ou .venv/ parallèle n'est créé à la racine. Les configurations Docker et Compose restent sous infrastructure/ et ne deviennent pas une seconde déclaration du projet Python.
8. **Évolution contrôlée.** Si un second projet Python devient réellement nécessaire ultérieurement (outil autonome ou autre stack), il devra posséder une frontière, un objectif et une configuration explicitement séparés ; aucun découpage supplémentaire n'est introduit par anticipation.

#### Conséquences et limites

- L'emplacement des fichiers est validé, mais les fichiers ne sont pas créés dans cette décision.
- Les versions précises des outils, groupes de dépendances, extras, commandes complètes, options de build/package, configuration d'installation src-layout, exclusions Git et étapes CI seront définis et contrôlés au fil de l'étape 3.
- Les fichiers de secrets locaux restent exclus de Git conformément à la décision 17.35 ; leurs noms et leur mode d'exemple seront précisés dans la décision dédiée à la configuration applicative.

### 18.3 Politique de dépendances entre modules

**Décision validée le 14 décembre 2026 :** les modules internes de `backend/src/opportunity_agent/` respectent une architecture orientée vers le domaine et des ports/adaptateurs. Les dépendances de code vont vers les abstractions stables et le domaine, jamais depuis le domaine vers les frameworks, fournisseurs ou détails d'infrastructure. Cette politique s'applique aux imports Python, aux appels directs, aux contrats échangés et aux tests d'architecture.

#### Direction des dépendances

<pre>
       API       MESSAGING       SCHEDULING
         \           |              /
          \          |             /
           +---------v------------+
                 APPLICATION
                      |
                      v
                    DOMAIN

       APPLICATION définit les PORTS
          ^          ^          ^          ^
          |          |          |          |
      CONNECTORS     AI     INTEGRATIONS  PERSISTENCE
</pre>

Le dessin représente les frontières de dépendance et non une séquence d'exécution obligatoire. bootstrap/ constitue le point de composition autorisé à assembler configuration/, application/ et les adaptateurs concrets ; il est le seul module applicatif qui connaît à la fois les ports et leurs implémentations. Les modules `api/` et `scheduling/` sont des adaptateurs entrants qui déclenchent les cas d'utilisation. `messaging/` a deux rôles explicitement séparés : recevoir les tâches dans les workers comme adaptateur entrant, et implémenter le port `TaskDispatcher` pour publier les tâches demandées par l'application. Les modules `connectors/`, `ai/`, `integrations/` et `persistence/` sont des adaptateurs sortants qui réalisent les capacités demandées par l'application. Les contrats sont définis du côté de `application/`, dans `application/ports/` ; ce sous-répertoire est un emplacement logique à créer dans la structure détaillée, sans modifier les dix modules applicatifs initiaux ni les deux modules transversaux (configuration/ et bootstrap/) approuvés en 18.1.

#### Règles obligatoires par module

| Module | Dépendances autorisées | Dépendances interdites |
|---|---|---|
| `domain/` | Ses propres objets, types et règles ; bibliothèque standard lorsque nécessaire | Tout autre module applicatif ; FastAPI, SQLAlchemy, PostgreSQL, Dramatiq, RabbitMQ, LiteLLM, fournisseurs IA ou SDK externes |
| `application/` | `domain/`, ses propres cas d'utilisation, DTO internes et contrats de `application/ports/` | Implémentations concrètes de `connectors/`, `ai/`, `integrations/`, `persistence/`, `messaging/` ; frameworks HTTP et détails de stockage |
| `api/` | `application/`, contrats d'entrée/sortie HTTP propres à l'API et dépendances FastAPI | Accès direct à `persistence/`, `connectors/`, `ai/` ou aux tables SQL ; logique métier dupliquée |
| `messaging/` | `application/`, contrats de messages et bibliothèques de transport nécessaires | Accès direct aux dépôts SQL ou contournement des cas d'utilisation pour exécuter la logique métier |
| `scheduling/` | `application/`, contrats de planification et APScheduler | Appels directs aux connecteurs, à l'IA ou à la persistance pour réaliser un cas d'utilisation |
| `connectors/` | Ports applicatifs concernés, types métier nécessaires et bibliothèques de transport/parsing autorisées | `api/`, accès direct à `persistence/`, couplage direct à un autre connecteur ou décision métier |
| `ai/` | Ports applicatifs concernés, types métier nécessaires et SDK IA encapsulés | `api/`, `persistence/`, intégrations concrètes ou règles métier faisant autorité |
| `integrations/` | Ports applicatifs concernés, contrats d'échange et SDK des systèmes externes | `api/`, `persistence/`, orchestration directe de cas d'utilisation ou couplage avec un autre adaptateur |
| `persistence/` | Ports de dépôt définis par l'application, types métier nécessaires, SQLAlchemy et Psycopg | `api/`, `connectors/`, `ai/`, `integrations/` ou logique d'orchestration |
| `observability/` | API/SDK d'instrumentation, conventions de télémétrie et interfaces techniques nécessaires | Décisions métier, dépendance depuis `domain/` ou import circulaire vers les modules instrumentés |
| `configuration/` | Bibliothèque standard, Pydantic Settings et types de configuration transversaux | Logique métier, imports de `domain/` ou `application/`, clients réseau, accès DB ou secrets codés en dur |
| `bootstrap/` | `configuration/`, `application/`, tous les adaptateurs concrets, gestion de cycle de vie et factories | Règles métier, requêtes SQL, orchestration propre à un use case ou dépendance inverse depuis un autre module |

#### Configuration et composition

- `configuration/` expose des objets de paramètres validés ; les modules techniques reçoivent leurs paramètres par injection et ne lisent pas directement l'environnement.
- `bootstrap/` est le seul point qui importe simultanément configuration, ports applicatifs et adaptateurs concrets pour construire les processus API, worker et Scheduler.
- Aucun adaptateur ne dépend de `bootstrap/` ; aucune logique métier ne réside dans la composition.

#### Contrats des ports applicatifs

Les ports expriment les capacités dont les cas d'utilisation ont besoin. Ils ne décrivent pas la technologie utilisée pour les fournir. Les noms ci-dessous sont des exemples de contrats conceptuels ; leurs signatures, regroupements et noms définitifs seront détaillés lors des décisions suivantes.

- `OpportunityRepository` : enregistrer, retrouver et faire évoluer les opportunités canoniques.
- `SourceConnector` : exécuter une collecte auprès d'une source autorisée et retourner des éléments normalisés avec leur provenance.
- `OpportunityAnalyzer` : demander une analyse ou une extraction structurée à une capacité IA.
- `EventLinkGateway` : transmettre à EventLink les données ou commandes prévues par le contrat d'intégration.
- `TaskDispatcher` : demander l'exécution asynchrone d'un travail selon un contrat de tâche défini.
- Des ports spécifiques supplémentaires pourront être créés lorsqu'un cas d'utilisation en démontre le besoin ; aucun port générique artificiel n'est ajouté par anticipation.

Les implémentations concrètes résident dans leurs modules adaptateurs respectifs. L'application importe les abstractions ; la composition de l'application reliera les abstractions à leurs implémentations au démarrage. Le lieu exact et le mécanisme d'assemblage seront arrêtés dans une décision dédiée. Les ports ne doivent pas devenir un dépôt global de types sans propriétaire : chaque contrat appartient au cas d'utilisation ou au sous-domaine qui en a besoin.

#### Interdictions transversales

1. **Aucun cycle d'import Python.** Le graphe des dépendances entre modules doit être acyclique. Les imports différés ne servent pas à masquer un cycle architectural.
2. **Aucun contournement de l'application.** Les adaptateurs entrants déclenchent les cas d'utilisation ; ils ne réalisent pas eux-mêmes les opérations métier ni ne pilotent directement les adaptateurs sortants.
3. **Aucun accès SQL hors persistance.** Seul `persistence/` manipule les sessions SQLAlchemy, les modèles ORM et les détails PostgreSQL. Les modèles ORM ne sont jamais retournés par les ports.
4. **Aucun objet de transport au cœur métier.** Les objets Request/Response FastAPI, objets Dramatiq/RabbitMQ et modèles de fournisseurs externes sont convertis aux frontières et ne traversent pas les contrats applicatifs.
5. **Aucun couplage direct entre adaptateurs.** Un connecteur n'appelle pas un autre connecteur ; l'IA ne choisit pas elle-même un fournisseur concret ; une intégration ne contourne pas l'application pour appeler une autre intégration. La coordination appartient au cas d'utilisation et aux ports.
6. **Aucune règle métier dupliquée dans les adaptateurs.** Les adaptateurs valident les contraintes propres au protocole ou au fournisseur ; les invariants métier restent dans `domain/` et les décisions de workflow dans `application/`.
7. **Observabilité par composition et instrumentation.** La télémétrie peut instrumenter les frontières et appels techniques, mais `domain/` n'importe pas le SDK d'observabilité. Les besoins de journalisation ou de métriques métier passent par des abstractions explicitement définies si cela devient nécessaire.
8. **Pas de dépendance inversée cachée.** Une dépendance circulaire ne devient pas acceptable parce qu'elle est déplacée dans un callback, un import dynamique ou un accès global. Les interactions doivent rester visibles dans les contrats et la composition.

#### Contrôle et critères d'acceptation

- Le graphe d'import des modules doit être vérifié automatiquement ; toute dépendance interdite ou tout cycle bloque la validation.
- Des tests d'architecture doivent vérifier au minimum l'indépendance de `domain/`, l'absence d'import direct des adaptateurs par `application/`, l'absence de dépendances croisées entre adaptateurs et l'absence de modèles ORM dans les contrats.
- Les revues de code doivent vérifier que chaque nouvel import respecte la direction des dépendances et que chaque port correspond à un besoin réel d'un cas d'utilisation.
- Le mécanisme et l'outil de contrôle architectural, les chemins exacts, les exceptions strictement nécessaires et leur justification seront fixés avant la clôture de l'étape 3. Aucun outil supplémentaire n'est sélectionné par cette décision.
- Les tests doivent démontrer qu'un remplacement d'adaptateur de stockage, de fournisseur IA ou de source ne nécessite pas de modification des règles métier ni des cas d'utilisation consommateurs du contrat.

#### Conséquences et limites

- Cette politique complète les frontières racine de 18.1 et ne change pas l'arborescence des modules approuvée.
- `application/ports/` est un sous-répertoire logique de `application/`, pas un nouveau module racine.
- Cette décision ne choisit pas encore le conteneur d'injection, le point de composition, les signatures des ports, les DTO détaillés ni l'outil de test d'architecture.
- Aucun dossier, fichier de code ou dépendance n'est créé par cette décision ; l'étape 3 reste une phase de conception et l'implémentation demeure soumise à la règle de passage des étapes 1 à 4.

### 18.4 Organisation interne du module application/

**Décision validée le 14 décembre 2026 :** le module application/ est organisé en six sous-ensembles dont les noms indiquent immédiatement leur responsabilité : use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/. Cette organisation précise la structure interne sans modifier les dix modules applicatifs principaux ni les deux modules transversaux configuration/ et bootstrap/ définis en 18.1 ; elle respecte les directions de dépendances de 18.3.

#### Arborescence approuvée

<pre>
application/
│
├── use_cases/
│   ├── discovery/                  # Démarrer et piloter une intention de recherche
│   ├── opportunity_lifecycle/      # Valider et faire évoluer une opportunité
│   ├── source_item_matching/      # Rapprocher les publications sources des opportunités canoniques
│   ├── recommendations/            # Créer et gérer les recommandations
│   ├── knowledge_assistance/       # Répondre à partir du catalogue et des preuves
│   └── eventlink_synchronization/  # Demander et suivre la synchronisation EventLink
│
├── orchestration/               # Cycle de vie durable et arbitrage des tâches
│
├── workflows/
│   ├── discovery/                  # Parcours composé de découverte
│   ├── opportunity_processing/     # Enrichissement et traitement des résultats
│   ├── knowledge_assistance/       # Assistance fondée sur le catalogue et les preuves
│   ├── recommendation_evaluation/  # Calcul et réévaluation des recommandations
│   └── eventlink_synchronization/  # Publication, synchronisation et suivi des livraisons
│
├── ports/
│   ├── repositories/               # Contrats de lecture et d'écriture
│   ├── source_connectors/          # Capacités de collecte des sources
│   ├── ai/                         # Capacités d'analyse et d'extraction IA
│   ├── integrations/               # Communication avec les systèmes externes
│   ├── task_dispatching/           # Publication et demande de tâches asynchrones
│   └── transactions/               # Transaction et Unit of Work
│
├── contracts/
│   ├── commands/                   # Données d'entrée exprimant une action
│   ├── queries/                    # Données d'entrée exprimant une lecture
│   └── results/                    # Résultats applicatifs normalisés
│
└── errors/                         # Erreurs applicatives et codes stables
</pre>

Ces répertoires constituent les frontières de responsabilité approuvées. Les fichiers Python, classes, fonctions et éventuels sous-dossiers plus fins seront précisés dans des décisions ultérieures ; aucun fichier vide ou dossier supplémentaire n'est créé par cette décision.

#### Responsabilités sans chevauchement

| Sous-module | Responsabilité | Ne doit pas contenir |
|---|---|---|
| use_cases/ | Exprimer les intentions applicatives et exécuter une opération identifiable en coordonnant le domaine et les ports | Endpoints FastAPI, requêtes SQL directes, SDK fournisseurs ou orchestration propre au broker |
| orchestration/ | Piloter le cycle de vie durable des tâches, priorités, budgets, dépendances, concurrence, annulation et reprise des exécutions | Définition détaillée des parcours métier, moteur de planification APScheduler ou exécution de tâches par Dramatiq |
| orchestration/ | Accepter et superviser les exécutions, priorités, budgets, concurrence, annulation, reprise et transitions durables | Détail métier des workflows, transport RabbitMQ/Dramatiq, déclenchements APScheduler ou accès technique direct |
| workflows/ | Coordonner des parcours composés de plusieurs étapes, pouvant être asynchrones, interrompus, repris ou achevés partiellement | Configuration RabbitMQ/Dramatiq, état durable conservé uniquement en mémoire, accès direct aux adaptateurs concrets |
| ports/ | Définir les interfaces des capacités requises par les cas d'utilisation et workflows | Clients HTTP, implémentations SQLAlchemy, SDK IA, code fournisseur ou configuration d'infrastructure |
| contracts/ | Définir les données typées qui entrent dans l'application ou en sortent, de façon indépendante du transport | Schémas FastAPI, modèles ORM, messages sérialisés propres à RabbitMQ ou objets natifs d'un fournisseur |
| errors/ | Définir les erreurs applicatives, catégories et codes stables utiles aux appelants | Exceptions natives non normalisées d'un fournisseur, erreurs HTTP ou tracebacks exposés comme contrat |

#### Règles internes des cas d'utilisation et workflows

- **Un cas d'utilisation exprime une intention précise.** Exemples : démarrer une recherche, valider une opportunité, demander une analyse, créer une recommandation ou synchroniser un résultat avec EventLink. Son entrée est une commande ou une requête typée ; sa sortie est un résultat applicatif explicite.
- **L'Orchestrator supervise l'exécution, pas le contenu métier.** Il applique l'état durable, les priorités, les budgets, les dépendances, la concurrence, l'annulation et la reprise. Il sélectionne et supervise les workflows sans copier leurs règles ni leurs étapes.
- **Un workflow représente un parcours composé.** Il coordonne plusieurs étapes métier ou applicatives, gère les résultats partiels et les transitions de parcours, et peut demander l'exécution différée de tâches par un port. Les durées d'attente et les états nécessaires à la reprise ne reposent pas uniquement sur la mémoire du processus ; leur persistance suit les décisions métier et PostgreSQL déjà retenus.
- **orchestration/ pilote l'exécution, pas le contenu métier.** L'Agent Orchestrator accepte les demandes, contrôle l'état durable, les budgets, les dépendances, la concurrence, l'annulation et la reprise ; les workflows définissent les parcours, APScheduler déclenche les échéances et Dramatiq exécute les unités de travail.
- **Les cas d'utilisation peuvent déclencher les workflows.** La dépendance interne autorisée va de use_cases/ vers workflows/ lorsque le scénario le justifie. Un workflow ne réimporte pas les classes de cas d'utilisation pour construire une dépendance circulaire ; il utilise le domaine et les ports dont son parcours a besoin.
- **Aucun doublon de logique.** Une règle métier appartient à domain/, l'intention applicative à use_cases/, la coordination longue à workflows/, l'accès externe à l'implémentation d'un port et le transport à l'adaptateur correspondant.
- **Les groupes sont fonctionnels, pas technologiques.** use_cases/ et workflows/ sont regroupés par capacités métier (découverte, cycle de vie, rapprochement des publications sources, recommandations, assistance documentaire et synchronisation), jamais par fournisseur IA, base de données ou framework Web.

#### Organisation des ports

Les ports sont classés par capacité, de façon à ce qu'un lecteur distingue immédiatement ce que l'application demande à l'extérieur :

- **repositories/** : contrats de lecture/écriture des agrégats et données applicatives. Les interfaces portent des intentions métier et ne retournent jamais de modèles ORM.
- **source_connectors/** : contrats de découverte ou collecte auprès de sources autorisées. Les résultats retournés sont normalisés et conservent leur provenance ; les connecteurs concrets restent dans connectors/.
- **ai/** : contrats d'analyse, d'extraction, de classification, d'embeddings ou d'autres capacités IA nécessaires aux cas d'utilisation ; les appels réels aux modèles restent dans ai/.
- **integrations/** : contrats de communication avec EventLink et d'autres systèmes externes ; les protocoles et clients concrets restent dans integrations/.
- **task_dispatching/** : contrat permettant de demander un travail asynchrone sans importer Dramatiq ou RabbitMQ dans les cas d'utilisation ; l'implémentation de transport reste dans messaging/.
- **transactions/** : contrat de frontière transactionnelle/Unit of Work lorsque plusieurs opérations doivent partager une transaction cohérente ; l'implémentation de la transaction et des sessions reste dans persistence/.

Un port n'est ajouté que si un cas d'utilisation ou un workflow en a réellement besoin. Les ports ne forment pas un catalogue théorique exhaustif et ne doivent pas dupliquer les contrats d'événements ou de messages propres aux adaptateurs. Le point de composition qui relie ces interfaces à leurs implémentations sera décidé séparément.

#### Contrats de commandes, requêtes et résultats

- **commands/** contient les données nécessaires à une intention qui peut produire un effet : identifiants opaques, paramètres explicites et contexte nécessaire. Une commande n'est pas elle-même une requête HTTP ou un message RabbitMQ.
- **queries/** contient les critères et le contexte nécessaires à une lecture sans intention de modifier l'état métier. Les règles d'autorisation et de visibilité demeurent vérifiées par les cas d'utilisation et le domaine concernés.
- **results/** contient les résultats applicatifs normalisés : entités/références, statut, complétude, avertissements, informations de provenance et codes pertinents lorsqu'ils sont nécessaires. Un résultat ne contient pas de modèle ORM, réponse FastAPI ou objet fournisseur brut.

Cette séparation commandes/requêtes ne constitue **pas** l'adoption d'un CQRS complet : aucun modèle de lecture séparé, stockage indépendant ou bus de commandes supplémentaire n'est introduit. Il s'agit uniquement de rendre les intentions et les données d'échange explicites.

Les schémas d'API HTTP restent dans api/ et sont convertis vers/depuis les contrats applicatifs. Les enveloppes et schémas de messages propres au broker restent dans messaging/. Les événements métier et invariants appartenant au domaine restent dans domain/. Cette séparation évite de faire de contracts/ un dossier générique où tous les modèles du projet seraient déposés.

#### Erreurs applicatives

application/errors/ contient les erreurs que les cas d'utilisation et workflows peuvent exprimer de manière stable et indépendante des frameworks. Les règles suivantes s'appliquent :

1. Les violations d'invariants et refus métier restent définis dans domain/ ; l'application les propage ou les traduit sans en redéfinir la sémantique.
2. Les adaptateurs convertissent leurs erreurs natives (HTTPX, SDK IA, PostgreSQL, broker, etc.) vers des catégories internes adaptées avant qu'elles ne franchissent leur frontière.
3. Les erreurs applicatives distinguent au minimum les familles déjà validées en 17.62 : validation/contrat, métier, technique temporaire, technique permanente/configuration et inattendue/indéterminée. Les états partiel, annulé, indisponible ou en quarantaine restent des résultats/statuts explicites lorsqu'ils ne représentent pas une exception.
4. Chaque erreur exposée ou persistée possède un code stable, indépendant du texte ; aucune décision métier ni politique de retry ne dépend du contenu d'un message d'exception.
5. api/ mappe les erreurs pertinentes vers Problem Details RFC 9457 (application/problem+json) selon la décision 17.51. application/ ne dépend pas du format HTTP et ne connaît pas les statuts ni les classes d'exception FastAPI.

#### Règles de dépendance et critères d'acceptation

- use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/ restent à l'intérieur de application/ ; aucun de ces sous-ensembles ne dépend de api/, messaging/, scheduling/, connectors/, ai/, integrations/, persistence/ ou observability/ comme implémentations concrètes.
- Les cas d'utilisation, l'Orchestrator et les workflows dépendent de domain/ et des contrats applicatifs appropriés ; l'Orchestrator coordonne les workflows sans créer de dépendance circulaire. Les ports ne dépendent pas de leurs implémentations ; les adaptateurs techniques réalisent les ports selon 18.3.
- Les commandes, requêtes et résultats sont indépendants des transports et bibliothèques de persistance ; aucune requête FastAPI, classe SQLAlchemy, exception de fournisseur ou enveloppe RabbitMQ ne traverse ces contrats.
- Le graphe d'import doit rester acyclique. Une vérification automatique devra empêcher les dépendances inverses, les imports circulaires et le couplage des cas d'utilisation aux détails techniques.
- Le module application/ comprend les six sous-ensembles use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/ ; l'orchestrateur peut coordonner les workflows via leurs contrats sans importer de mécanisme concret de transport ou de planification.
- Des tests d'architecture vérifieront les frontières entre les six sous-ensembles et les dix modules applicatifs principaux, avec les deux modules transversaux configuration/ et bootstrap/.

#### Conséquences et limites

- Cette décision complète 18.1 et 18.3 ; elle ne change ni le nom de application/ ni les dix modules applicatifs principaux et deux modules transversaux définis dans l'arborescence racine.
- Les six sous-ensembles et leurs frontières de responsabilité sont approuvés ; les familles métier et les conventions de nommage de use_cases/ sont détaillées en 18.5. La liste des classes, fichiers et signatures sera décidée progressivement.
- La séparation commandes/requêtes/résultats ne crée pas un CQRS complet ni des bases de données distinctes.
- Aucun dossier, fichier applicatif, dépendance ou service n'est créé par cette décision. L'étape 3 reste une étape de conception et l'implémentation reste bloquée jusqu'à la validation suffisante des étapes 1 à 4.

### 18.5 Organisation détaillée de use_cases/

**Décision validée le 14 décembre 2026 :** les cas d'utilisation sont regroupés par capacité métier et nommés selon l'intention qu'ils exécutent. Les noms de dossiers précisent le périmètre fonctionnel ; les noms de fichiers commencent par un verbe d'action et désignent explicitement l'objet traité. Cette décision affine les sous-dossiers de use_cases/ présentés en 18.4 sans modifier les six sous-ensembles racine de application/.

#### Arborescence approuvée

<pre>
use_cases/
│
├── discovery/
│   ├── start_community_discovery.py
│   ├── request_personalized_search.py
│   ├── start_targeted_discovery.py
│   └── start_opportunity_refresh.py
│
├── opportunity_lifecycle/
│   ├── register_validated_opportunity.py
│   ├── apply_opportunity_update.py
│   ├── expire_opportunity.py
│   ├── cancel_opportunity.py
│   └── correct_opportunity_merge.py
│
├── source_item_matching/
│   ├── find_opportunity_match_candidates.py
│   └── decide_source_item_assignment.py
│
├── recommendations/
│   ├── calculate_community_recommendations.py
│   ├── calculate_personalized_recommendations.py
│   ├── recalculate_opportunity_recommendations.py
│   └── explain_recommendation.py
│
├── knowledge_assistance/
│   ├── answer_opportunity_question.py
│   ├── summarize_opportunity_documents.py
│   └── compare_opportunities.py
│
└── eventlink_synchronization/
    ├── publish_opportunity.py
    ├── synchronize_opportunity_update.py
    ├── deliver_recommendation.py
    └── record_delivery_confirmation.py
</pre>

La liste fixe les intentions et une proposition de découpage en fichiers. Elle ne signifie pas que chaque fonction devra nécessairement être implémentée dans un fichier isolé si une décision ultérieure justifie un regroupement cohérent ; aucun fichier n'est créé pendant cette étape de conception.

#### Responsabilités des familles

| Famille | Responsabilité | Limite obligatoire |
|---|---|---|
| discovery/ | Démarrer les recherches communautaires, personnalisées et ciblées, ainsi que les actualisations du catalogue | La consultation du catalogue précède une collecte externe personnalisée ; l'exécution longue peut être déléguée à un workflow |
| opportunity_lifecycle/ | Enregistrer une opportunité après validation, appliquer les changements, gérer expiration/annulation et corriger une fusion erronée | Ne fabrique pas la décision de validation ou de rapprochement ; applique des décisions métier fondées et traçables |
| source_item_matching/ | Rechercher des opportunités candidates pour une publication source et coordonner une décision de rattachement, de séparation ou de revue | Ne se confond pas avec le matching des utilisateurs ; ne modifie pas directement le catalogue en contournant le cycle de vie |
| recommendations/ | Calculer les correspondances communautaires et personnalisées, recalculer après changement et expliquer les résultats | Les contraintes impératives sont évaluées indépendamment des préférences ; les données manquantes restent UNKNOWN et ne sont jamais réputées satisfaites |
| knowledge_assistance/ | Répondre aux questions sur une opportunité, résumer ses documents et comparer plusieurs opportunités | Les réponses s'appuient sur les preuves retrouvées ; ce module ne valide pas seul les faits et ne modifie pas le catalogue |
| eventlink_synchronization/ | Publier une opportunité, transmettre ses mises à jour, livrer une recommandation et enregistrer les confirmations d'EventLink | Une tentative d'envoi ne vaut pas confirmation métier ; l'agent ne gère pas les comptes, profils, préférences ou notifications utilisateurs |

#### Couverture des quatre modes de recherche

Les cas d'utilisation couvrent les quatre modes fonctionnels déjà validés en section 5.15 :

1. **Découverte communautaire :** start_community_discovery.py est déclenché par le Scheduler ou un déclencheur autorisé ; le cas d'utilisation demande le parcours de découverte communautaire et ses limites.
2. **Recherche personnalisée à la demande :** request_personalized_search.py commence par interroger le catalogue ; si la couverture est insuffisante, il déclenche le workflow ciblé et renvoie un résultat d'acceptation/référence de tâche sans prétendre que la recherche est déjà achevée.
3. **Veille personnalisée continue :** calculate_personalized_recommendations.py évalue les nouvelles opportunités selon les critères minimaux transmis par EventLink. Les profils complets et préférences restent détenus et administrés par EventLink ; l'agent n'en crée pas de copie.
4. **Surveillance et actualisation :** start_opportunity_refresh.py demande la vérification ciblée des opportunités sélectionnées selon les règles de fraîcheur, échéance et criticité.

start_targeted_discovery.py représente l'intention interne de démarrer une découverte ciblée, qu'elle soit invoquée par une recherche à la demande ou une couverture insuffisante d'une veille. Il ne doit pas créer un cinquième mode de recherche.

#### Distinctions métier qui ne doivent pas être confondues

- **Rapprochement des publications et recommandations aux utilisateurs :** source_item_matching/ détermine si plusieurs publications décrivent la même opportunité canonique ; recommendations/ compare les opportunités canoniques aux critères d'une communauté ou d'un profil opaque transmis par EventLink. Ces opérations ont des entrées, des sorties et des objectifs différents.
- **Validation et cycle de vie :** opportunity_lifecycle/ applique la création, les changements de statut, les versions et les corrections sur la base de décisions de validation/déduplication. Le cas d'utilisation ne laisse pas un modèle IA décider seul d'une transition métier.
- **Réponse documentaire et recherche externe :** knowledge_assistance/ consulte le catalogue et les documents déjà collectés ; discovery/ planifie une recherche externe lorsque cela est justifié. Une question sur une opportunité n'entraîne donc pas automatiquement une collecte Web.
- **Synchronisation et notification :** eventlink_synchronization/ transmet des données et suit leurs accusés/confirmations. EventLink reste responsable de leur association aux comptes, de l'interface et de la notification utilisateur.

#### Conventions de nommage et d'interface

| Élément | Convention | Exemple |
|---|---|---|
| Dossier métier | Nom explicite en snake_case | opportunity_lifecycle/ |
| Fichier | Verbe d'action + objet en snake_case | request_personalized_search.py |
| Classe de cas d'utilisation | PascalCase, intention compréhensible | RequestPersonalizedSearch |
| Entrée d'écriture | Commande typée en PascalCase | RequestPersonalizedSearchCommand |
| Entrée de lecture | Requête typée en PascalCase | FindOpportunityMatchCandidatesQuery |
| Sortie | Résultat explicite en PascalCase | PersonalizedSearchResult |
| Méthode d'exécution | execute(...) | execute(command) ou execute(query) |

Les noms vagues comme Manager, Handler, Processor ou Service ne sont pas utilisés comme noms de cas d'utilisation. Une classe représente une intention applicative et non un fournisseur, une technologie ou un objet générique. Les commandes, requêtes et résultats appartiennent à contracts/ conformément à 18.4 ; ils ne sont pas redéfinis dans chaque dossier métier.

#### Dépendances autorisées

Un cas d'utilisation peut utiliser :
- les entités, services et règles de domain/ ;
- les types de contracts/ nécessaires à son entrée et à son résultat ;
- les ports de application/ports/ dont son intention a besoin ;
- un workflow de application/workflows/ lorsqu'un parcours composé ou asynchrone est nécessaire ;
- les erreurs applicatives de application/errors/.

Un cas d'utilisation ne dépend jamais directement de FastAPI, Dramatiq, RabbitMQ, SQLAlchemy, PostgreSQL, HTTPX, d'un connecteur concret, d'un SDK IA ou d'un client EventLink. Les détails techniques restent derrière les ports et adaptateurs conformément à 18.3.

Les cas d'utilisation orchestrent les appels ; ils ne réimplémentent ni les algorithmes de connecteurs, ni l'analyse IA, ni la persistance, ni le transport. Les workflows ne réimportent pas les classes de use_cases/ pour les rappeler en cascade : les parcours partagés sont coordonnés à partir du domaine et des ports, sans cycle de dépendance.

#### Tests et critères d'acceptation

- Chaque cas d'utilisation possède des tests unitaires ciblant ses décisions d'orchestration, avec ports simulés ou substitués ; les tests unitaires ne nécessitent pas de démarrer FastAPI, PostgreSQL ou RabbitMQ.
- Les tests couvrent au minimum le succès, les entrées invalides, les erreurs applicatives, les résultats partiels et les limites propres au cas d'utilisation.
- Les recherches à la demande démontrent le comportement catalogue d'abord, puis workflow externe seulement si nécessaire.
- Les recommandations démontrent la séparation contraintes impératives/préférences et conservent UNKNOWN sans le convertir en SATISFIED.
- Les opérations de cycle de vie et de synchronisation démontrent l'idempotence et le respect des confirmations nécessaires.
- Les réponses documentaires démontrent la traçabilité vers les sources et l'abstention en l'absence de preuve suffisante.
- Les tests d'architecture contrôlent les imports et dépendances autorisés ; leur outil sera choisi dans une décision distincte avant la clôture de l'étape 3.

#### Conséquences et limites

- Cette décision affine les noms et responsabilités des dossiers use_cases/ approuvés en 18.4 : source_item_matching/ remplace candidate_matching/ et knowledge_assistance/ est ajouté.
- Ces noms décrivent le périmètre des opérations ; la liste détaillée des signatures, événements, contrats et transitions reste à formaliser dans les décisions suivantes et à l'étape 4.
- La décision ne crée aucun fichier de code, dépendance ou service et ne commence pas l'implémentation avant la clôture des étapes de conception obligatoires.

### 18.6 Organisation détaillée de workflows/

**Décision validée le 14 décembre 2026 :** les workflows applicatifs sont regroupés selon cinq familles fonctionnelles. Ils décrivent des parcours composés entre plusieurs capacités métier et ports applicatifs ; ils ne sont ni des cas d'utilisation unitaires, ni des tâches de broker, ni des clients de systèmes externes. Les dossiers et fichiers portent des noms explicites afin que leur rôle soit compréhensible dès la lecture du dépôt.

#### Arborescence approuvée

<pre>
workflows/
│
├── discovery/
│   ├── run_community_discovery_cycle.py
│   ├── run_targeted_discovery.py
│   └── refresh_opportunity_sources.py
│
├── opportunity_processing/
│   ├── process_source_items.py
│   ├── validate_and_match_opportunities.py
│   └── apply_opportunity_decision.py
│
├── knowledge_assistance/
│   ├── retrieve_answer_evidence.py
│   ├── prepare_document_summary.py
│   └── prepare_opportunity_comparison.py
│
├── recommendation_evaluation/
│   ├── evaluate_community_recommendations.py
│   ├── evaluate_personalized_recommendations.py
│   └── reevaluate_changed_opportunity.py
│
└── eventlink_synchronization/
    ├── publish_opportunity.py
    ├── synchronize_opportunity_changes.py
    ├── deliver_recommendation_events.py
    └── reconcile_pending_deliveries.py
</pre>

Cette arborescence définit les familles et les responsabilités des parcours. Les signatures exactes, les contrats détaillés, les états exhaustifs et les sous-dossiers éventuels seront précisés dans les décisions suivantes et à l'étape 4. Aucun fichier de code ni dossier réel n'est créé par cette décision.

#### Responsabilités des cinq familles

| Famille | Responsabilité | Limites explicites |
|---|---|---|
| discovery/ | Coordonner les cycles de découverte communautaire, les recherches ciblées déclenchées par un besoin et l'actualisation des sources connues | Ne valide pas seule une opportunité canonique, ne décide pas du classement personnalisé et ne réalise pas directement les appels HTTP |
| opportunity_processing/ | Coordonner le traitement des éléments collectés : normalisation, enrichissement demandé, validation, rapprochement avec les opportunités canoniques et application d'une décision métier | Ne remplace ni les règles du domaine, ni les connecteurs de collecte, ni les opérations unitaires de use_cases/ |
| knowledge_assistance/ | Récupérer les éléments probants utiles à une réponse, préparer un résumé documentaire ou comparer des opportunités à partir des données disponibles | N'est pas un moteur de découverte externe autonome ; ne modifie pas directement le catalogue ; ne présente pas une affirmation sans preuve suffisante |
| recommendation_evaluation/ | Évaluer les recommandations communautaires et personnalisées, puis réévaluer celles qui sont affectées par un changement d'opportunité | Ne livre pas de notification à EventLink ; ne possède ni les profils ni les préférences des utilisateurs, qui restent sous la responsabilité d'EventLink |
| eventlink_synchronization/ | Coordonner la publication des opportunités, la synchronisation de leurs changements, la livraison des événements de recommandation et la réconciliation des livraisons en attente | N'implémente pas le transport HTTP, ne possède pas les comptes/profils EventLink et ne confond pas une demande d'envoi avec une livraison confirmée |

Le dossier recommendation_evaluation/ remplace le nom provisoire recommendation_delivery/ de l'ébauche 18.4. L'évaluation et le calcul d'une recommandation sont une responsabilité métier distincte de sa livraison technique à EventLink, désormais explicitement coordonnée par eventlink_synchronization/.

#### Parcours automatiques et conversationnels

**Parcours automatique de découverte et de synchronisation :**

1. discovery/ coordonne le cycle de découverte correspondant au mode demandé ou planifié.
2. opportunity_processing/ transforme les éléments de source en résultats normalisés, les rapproche des opportunités canoniques et demande l'application des décisions métier requises.
3. recommendation_evaluation/ calcule ou réévalue les recommandations concernées, selon les règles métier et les critères autorisés.
4. eventlink_synchronization/ coordonne la publication ou la synchronisation des changements et le suivi des événements de livraison.
5. Les résultats partiels, échecs temporaires et opérations restant à réconcilier sont restitués explicitement au superviseur de tâches ; ils ne sont pas transformés artificiellement en succès complet.

**Parcours conversationnel d'assistance :**

1. L'orchestrateur consulte d'abord le catalogue et les éléments déjà connus qui sont accessibles pour la demande.
2. knowledge_assistance/ récupère les preuves pertinentes et prépare la réponse, le résumé ou la comparaison demandée.
3. Si les données disponibles ne couvrent pas suffisamment la demande, l'orchestrateur peut demander une discovery ciblée, suivie du traitement des éléments obtenus, puis relancer la recherche de preuves.
4. Une question ne déclenche pas automatiquement une collecte générale ou un cycle communautaire complet. La découverte externe reste ciblée, justifiée par le besoin et soumise aux budgets et autorisations définis.

Ces parcours sont des séquences de coordination ; ils ne déplacent pas les règles métier hors de domain/ ni les intentions unitaires hors de use_cases/.

#### Frontières avec l'orchestration, les workers et les adaptateurs

Les responsabilités opérationnelles sont séparées afin d'éviter qu'un workflow ne devienne un orchestrateur technique monolithique :

- **Workflows applicatifs :** décrivent les étapes métier, les décisions de parcours, les dépendances entre étapes et les résultats partiels. Ils dépendent de domain/, des contrats applicatifs et des ports définis dans application/. Ils ne référencent pas directement HTTPX, SQLAlchemy, LiteLLM, RabbitMQ, Dramatiq ou les SDK fournisseurs.
- **Agent Orchestrator :** supervise le cycle de vie global des tâches et sous-tâches : priorités, budgets, concurrence, suivi, reprises, annulations et coordination des travaux. Il supervise les workflows sans absorber leurs règles métier. Son emplacement exact et ses interfaces seront détaillés dans une décision ultérieure.
- **Dramatiq :** exécute les tâches asynchrones distribuées reçues via le broker. Un worker n'est pas le propriétaire du parcours métier complet et ne remplace pas l'Agent Orchestrator.
- **APScheduler :** déclenche les cycles ou demandes planifiés. Il fournit le mécanisme temporel ; il ne contient pas la logique du workflow et ne supervise pas les sous-tâches.
- **Ports et adaptateurs :** les workflows demandent les capacités nécessaires à travers les ports. Les implémentations concrètes restent dans les modules techniques correspondants. En particulier, les appels HTTP vers EventLink sont réalisés par un adaptateur de integrations/ derrière le port EventLinkGateway ; le workflow coordonne la demande, l'enregistrement du résultat et la réconciliation, mais ne construit ni n'envoie lui-même les requêtes HTTP.
- **Persistance :** l'état indispensable à la reprise après arrêt ou redémarrage est durablement enregistré dans PostgreSQL selon les contrats applicatifs. La mémoire d'un worker ou du processus ne constitue jamais l'unique source d'état d'un parcours reprenable.

#### Séparation des états et résultats

Les états suivants sont distincts et ne doivent pas être fusionnés dans un statut générique :

1. **État métier de l'opportunité :** décrit la situation de l'opportunité canonique selon son cycle de vie et les décisions du domaine.
2. **Résultat du workflow :** indique ce que le parcours a produit, notamment un résultat complet, partiel ou non obtenu, avec les avertissements et éléments de provenance utiles.
3. **État d'exécution de la tâche :** décrit la supervision technique du travail, par exemple en attente, en cours, en reprise, terminé ou annulé. Il est géré par l'Agent Orchestrator.
4. **État de livraison EventLink :** décrit le suivi de la transmission externe, notamment une livraison en attente, confirmée ou nécessitant une réconciliation.

Une tâche terminée n'implique pas nécessairement que l'opportunité a changé d'état métier ou que l'événement a été confirmé par EventLink. De même, une livraison en attente ne doit pas effacer le résultat métier qui a motivé sa création. Les transitions restent explicites, déterministes et idempotentes ; les limites de sécurité et de quotas ne sont jamais déléguées à une décision libre du modèle IA.

#### Règles de dépendance et critères d'acceptation

- Les workflows ne dépendent que du domaine, des contrats applicatifs et des ports autorisés. Ils n'importent pas les adaptateurs concrets, les endpoints API, les workers, les tâches Dramatiq, les déclencheurs APScheduler ni les clients techniques.
- Les workflows ne réimportent pas les classes de use_cases/ pour les appeler en cascade. Une étape réutilisable passe par les contrats et ports applicatifs appropriés ; aucune dépendance circulaire ne doit apparaître.
- Les connecteurs collectent les sources ; les intégrations communiquent avec les systèmes externes ; la persistance enregistre l'état ; les workflows coordonnent le parcours. Aucune de ces responsabilités ne doit être dupliquée dans workflows/.
- Chaque workflow doit pouvoir être testé indépendamment en substituant ses ports, sans démarrer l'ensemble des services externes.
- Les tests couvrent au minimum le succès complet, les branches partielles, les données insuffisantes, les erreurs temporaires et permanentes, les reprises, l'annulation, le redémarrage après interruption, l'idempotence et la réconciliation d'une livraison non confirmée.
- Les scénarios de reprise démontrent que l'état nécessaire est récupéré depuis PostgreSQL et que le traitement ne dépend pas de la mémoire du worker qui avait commencé le parcours.
- Les tests de substitution démontrent que remplacer un connecteur, un fournisseur IA, un dépôt ou l'adaptateur EventLink ne nécessite pas de réécrire la coordination métier du workflow.
- Les tests d'architecture vérifient l'absence d'import de détails techniques dans workflows/ et l'absence de dépendances circulaires entre use_cases/, workflows/, domain/ et les adaptateurs.

#### Conséquences et limites

- Cette décision affine l'organisation de application/ approuvée en 18.4 et complète les familles de cas d'utilisation approuvées en 18.5 ; elle ne modifie pas les dix modules applicatifs initiaux et deux modules transversaux (configuration/ et bootstrap/) ni les choix technologiques de l'étape 2.
- La famille recommendation_delivery/ de l'ébauche initiale est renommée recommendation_evaluation/ ; les opérations de livraison sont regroupées dans eventlink_synchronization/.
- Les mécanismes techniques détaillés de supervision, de persistance des transitions, de verrouillage, de reprise et de réconciliation devront être formalisés dans les décisions restantes et les scénarios de l'étape 4.
- Aucun dossier ni fichier applicatif n'est créé à ce stade. L'implémentation demeure bloquée jusqu'à la validation suffisante des étapes de conception 1 à 4.

### 18.7 Organisation détaillée de application/ports/

**Décision validée le 14 décembre 2026 :** les contrats de capacités requis par l'application sont regroupés par responsabilité fonctionnelle. Un port exprime ce que l'application demande à un composant extérieur, sans imposer la technologie qui fournit cette capacité. Les noms des interfaces doivent être explicites et les contrats rester indépendants des frameworks, transports, SDK et modèles de persistance.

#### Arborescence approuvée

<pre>
application/
└── ports/
    │
    ├── repositories/
    │   ├── opportunity_repository.py
    │   ├── source_item_repository.py
    │   ├── source_registry_repository.py
    │   ├── recommendation_repository.py
    │   ├── delivery_repository.py
    │   └── task_execution_repository.py
    │
    ├── source_connectors/
    │   └── opportunity_source_connector.py
    │
    ├── ai/
    │   ├── opportunity_analyzer.py
    │   ├── document_extractor.py
    │   ├── embedding_generator.py
    │   └── answer_generator.py
    │
    ├── integrations/
    │   └── eventlink_gateway.py
    │
    ├── task_dispatching/
    │   └── task_dispatcher.py
    │
    └── transactions/
        └── unit_of_work.py
</pre>

Cette arborescence fixe les familles et les contrats candidats approuvés. Les signatures exactes, les paramètres, les types de retour, les exceptions applicatives et les éventuelles spécialisations seront précisés dans les décisions contractuelles et les scénarios de l'étape 4. Un fichier ne sera conservé que si un besoin applicatif concret le justifie. Aucun fichier Python ni dossier réel n'est créé par cette décision.

#### Responsabilités des familles de ports

| Famille | Responsabilité | Implémentation concrète attendue | Limites |
|---|---|---|---|
| repositories/ | Définir les contrats de lecture et d'écriture des données et états persistants utilisés par l'application | persistence/ | Aucun modèle ORM, session SQLAlchemy ou détail PostgreSQL dans les interfaces |
| source_connectors/ | Définir les capacités de collecte auprès des sources autorisées et le retour d'éléments normalisés avec provenance | connectors/ | Ne contient pas les clients de collecte concrets ni les décisions de validation métier |
| ai/ | Définir les capacités d'analyse, d'extraction documentaire, de génération d'embeddings et de réponses | ai/ | Ne publie pas de règle métier faisant autorité et n'expose aucun SDK de fournisseur |
| integrations/ | Définir les communications avec EventLink et les autres systèmes externes | integrations/ | Ne contient ni logique de workflow ni client HTTP concret |
| task_dispatching/ | Permettre à l'application de demander un travail asynchrone selon un contrat explicite | messaging/ | Ne dépend pas de Dramatiq, RabbitMQ ni du mécanisme de sérialisation du broker |
| transactions/ | Définir les frontières transactionnelles et le contrat Unit of Work lorsque plusieurs opérations doivent être atomiques | persistence/ | Ne gère pas de session ou transaction concrète dans application/ |

#### Contrats de dépôt et séparation des états

Les dépôts sont séparés selon les objets et états dont ils sont propriétaires :

- opportunity_repository.py concerne les opportunités canoniques et leur cycle de vie métier.
- source_item_repository.py concerne les éléments collectés auprès des sources, leur provenance et leur rattachement.
- source_registry_repository.py concerne les métadonnées applicatives du registre des sources ; il ne décide pas de l'autorisation de collecte à lui seul, qui reste soumise à la gouvernance des sources.
- recommendation_repository.py concerne les résultats et versions de recommandations.
- delivery_repository.py concerne les états de livraison et de réconciliation avec EventLink.
- task_execution_repository.py concerne l'état durable des tâches et exécutions supervisées.

Les états de livraison, d'exécution, de workflow et de l'opportunité restent distincts conformément à 18.6. Le découpage en interfaces séparées ne signifie pas nécessairement une table ou un agrégat par fichier ; le modèle relationnel sera précisé dans les décisions de persistance.

#### Règles concernant les ports spécialisés

- opportunity_source_connector.py représente la capacité applicative d'interroger une source autorisée. Les connecteurs concrets et leurs protocoles demeurent dans connectors/.
- opportunity_analyzer.py représente une capacité d'analyse ou de classification d'opportunités ; la décision métier finale reste dans les règles et cas d'utilisation concernés.
- document_extractor.py représente l'extraction de contenu structuré à partir d'un document déjà obtenu ; il ne télécharge pas une page ni ne choisit une source externe.
- embedding_generator.py représente la production de vecteurs ; il ne choisit pas seul le moteur de persistance ou de recherche.
- answer_generator.py représente la génération d'une réponse à partir du contexte et des preuves fournis ; la récupération des preuves, les contrôles, les citations et la politique d'abstention sont orchestrés et validés par l'application.
- eventlink_gateway.py représente la frontière de communication avec EventLink. Les appels REST, webhooks ou opérations de réconciliation sont implémentés dans integrations/ selon les contrats retenus. Les profils, comptes et préférences restent la propriété d'EventLink.
- task_dispatcher.py permet de demander une exécution asynchrone sans importer les classes ni décorateurs Dramatiq. Il ne devient pas un orchestrateur de workflow.
- unit_of_work.py formalise la frontière de cohérence transactionnelle ; il ne divulgue aucune session SQLAlchemy et ne doit pas maintenir une transaction ouverte pendant une opération réseau ou un appel IA.

#### Principes de conception obligatoires

1. **Un port exprime une capacité, pas une technologie.** Aucun contrat ne mentionne HTTPX, SQLAlchemy, Psycopg, Dramatiq, RabbitMQ, LiteLLM ou un SDK fournisseur.
2. **Les adaptateurs implémentent les ports.** Les dépendances restent conformes à 18.3 : l'application connaît les abstractions, les modules techniques fournissent les implémentations et le point de composition les relie.
3. **Aucun port artificiel.** Une interface n'est ajoutée que lorsqu'un cas d'utilisation ou workflow a un besoin démontré ; les noms de fichiers proposés sont une base de découpage et pourront être affinés si un contrat commun est plus cohérent.
4. **Aucun modèle technique dans un contrat.** Les ports échangent des entités, valeurs et contrats applicatifs typés ; ils ne retournent ni modèle ORM, ni réponse HTTP, ni message natif du broker, ni objet propre à un fournisseur IA.
5. **Pas de dépôt fourre-tout.** Les interfaces sont regroupées selon la responsabilité des données ou de la capacité, en évitant un Repository générique qui masquerait les invariants et besoins d'accès.
6. **Pas de couplage entre ports.** Un port n'en appelle pas un autre et ne choisit pas son adaptateur. La coordination des capacités appartient aux cas d'utilisation et workflows.
7. **Transactions bornées.** Une transaction de base ne reste jamais ouverte pendant une collecte réseau, un appel IA, une attente de broker ou une synchronisation EventLink.
8. **Contrats substituables.** Les implémentations simulées permettent de tester les décisions applicatives sans lancer les fournisseurs, la base ou le broker.

#### Critères d'acceptation

- Chaque port dispose d'un contrat typé, documenté par sa responsabilité, ses règles d'erreur et ses garanties d'idempotence ou de cohérence lorsqu'elles sont nécessaires.
- Les adaptateurs concrets peuvent être remplacés sans modifier les cas d'utilisation ni les workflows consommateurs.
- Les tests unitaires substituent les ports et couvrent résultats, absence de données, erreurs temporaires/permanentes et cas limites pertinents.
- Les contrats de persistance distinguent les états d'opportunité, de recommandation, de tâche et de livraison.
- Les tests d'architecture vérifient que application/ports/ n'importe aucun adaptateur concret ou SDK et que les dépendances restent acycliques.
- Les appels réseau et IA sont exclus des transactions de persistance ; les scénarios de concurrence et d'idempotence sont testés là où ils s'appliquent.

#### Conséquences et limites

- Cette décision détaille application/ports/ présenté en 18.4 et les principes de dépendance établis en 18.3 ; elle ne modifie pas les modules racine.
- Les noms proposés pour les interfaces et fichiers sont approuvés comme organisation de référence ; les signatures et modèles de données ne sont pas encore figés.
- Le point de composition et l'injection des implémentations, l'organisation interne des modules techniques, les modèles PostgreSQL et les contrats d'événements restent à détailler.
- Aucun dossier ni fichier de code n'est créé. L'implémentation reste bloquée jusqu'à la validation suffisante des étapes 1 à 4.

### 18.8 Organisation détaillée de domain/

**Décision validée le 14 décembre 2026 :** le domaine est organisé par concepts et responsabilités métier. Il porte les identités, invariants, règles et événements métier sans dépendre des frameworks, du stockage, des transports, des connecteurs ou des fournisseurs IA.

#### Arborescence approuvée

<pre>
domain/
│
├── shared/
│   ├── identifiers.py
│   ├── value_objects/
│   │   ├── date_range.py
│   │   ├── location.py
│   │   └── language_code.py
│   └── errors.py
│
├── source_governance/
│   ├── entities/
│   │   └── source_authorization.py
│   ├── value_objects/
│   │   └── source_access_status.py
│   └── policies/
│       └── source_usage_policy.py
│
├── source_items/
│   ├── entities/
│   │   └── source_item.py
│   ├── value_objects/
│   │   ├── source_identity.py
│   │   └── source_provenance.py
│   └── policies/
│       └── source_item_lifecycle_policy.py
│
├── opportunities/
│   ├── entities/
│   │   └── canonical_opportunity.py
│   ├── value_objects/
│   │   ├── opportunity_status.py
│   │   └── opportunity_version.py
│   ├── policies/
│   │   └── opportunity_lifecycle_policy.py
│   └── events/
│       └── opportunity_events.py
│
├── matching/
│   ├── entities/
│   │   └── source_item_assignment.py
│   ├── value_objects/
│   │   ├── match_candidate.py
│   │   └── cannot_link_constraint.py
│   └── policies/
│       └── source_matching_policy.py
│
└── recommendations/
    ├── entities/
    │   └── recommendation.py
    ├── value_objects/
    │   ├── constraint_result.py
    │   ├── recommendation_reason.py
    │   └── recommendation_score.py
    └── policies/
        └── recommendation_ranking_policy.py
</pre>

Cette arborescence fixe les six espaces métier et les catégories de composants attendues. Les fichiers sont des candidats de référence : ils ne seront conservés que si les concepts et invariants identifiés le justifient. Aucun dossier ni fichier Python n'est créé par cette décision.

#### Responsabilités des espaces métier

| Espace | Responsabilité | Limites |
|---|---|---|
| shared/ | Identifiants, valeurs et erreurs réellement communs à plusieurs sous-domaines | Pas de règles métier propres à un domaine et pas de fourre-tout |
| source_governance/ | Autorisation, statut et règles d'usage des sources | Ne réalise aucune collecte réseau et ne remplace pas les contrôles opérationnels |
| source_items/ | Identité des publications collectées, provenance et cycle de vie des éléments sources | Un élément source n'est pas une opportunité canonique |
| opportunities/ | Opportunités canoniques, statut métier, versions et événements de cycle de vie | Ne connaît pas l'état de livraison EventLink |
| matching/ | Candidats de rapprochement, affectations et règles de séparation ou de fusion | Ne calcule pas la pertinence personnalisée d'une opportunité |
| recommendations/ | Résultats de recommandation, scores, raisons et règles de classement | Ne possède ni les profils ni les préférences utilisateur conservés par EventLink |

#### Distinctions métier obligatoires

1. **Source Item et Canonical Opportunity sont deux concepts distincts.** Un contenu collecté reste un élément source avec sa provenance. Une opportunité canonique représente l'opportunité métier consolidée que plusieurs éléments sources peuvent décrire.
2. **Matching et Recommendation sont deux décisions différentes.** Le matching détermine si des éléments sources se rapportent à la même opportunité. La recommandation évalue l'adéquation d'une opportunité aux critères autorisés transmis par EventLink.
3. **État métier et état de livraison sont séparés.** Le statut d'une opportunité ne dépend pas du succès ou de l'échec de sa synchronisation. Les états de tâche, de workflow et de livraison restent également distincts.
4. **La gouvernance des sources est une règle métier.** Les connecteurs appliquent les autorisations et limites opérationnelles, mais le domaine exprime les règles qui déterminent si l'usage d'une source est autorisé.
5. **Les profils et préférences restent la propriété d'EventLink.** Le domaine de l'agent ne crée pas de modèle maître concurrent pour les comptes ou profils personnels.

#### Types de composants du domaine

- **Entités :** portent une identité stable, un état contrôlé et les invariants associés.
- **Objets-valeurs :** représentent des concepts définis par leurs valeurs ; ils sont immuables lorsque leur nature métier le permet et valident leurs propres contraintes.
- **Politiques :** regroupent des règles métier cohérentes qui ne relèvent pas naturellement d'une seule entité.
- **Événements métier :** décrivent des faits métier accomplis, nommés au passé et indépendants de tout format de message ou broker.
- **Erreurs métier :** expriment des violations d'invariants ou des situations métier impossibles, sans exposer des exceptions de framework ou de base de données.

Les frontières exactes des agrégats, leurs invariants transactionnels, les règles de concurrence et les événements précis seront définis à partir des scénarios de l'étape 4. La présente décision ne présume pas qu'un dossier correspond à un agrégat, une table ou une transaction.

#### Règles de dépendance et d'autorité

1. Le domaine ne dépend ni de application/, ni de api/, connectors/, ai/, integrations/, persistence/, messaging/, scheduling/ ou observability/.
2. Aucun import FastAPI, Pydantic de transport, SQLAlchemy, Psycopg, PostgreSQL, HTTPX, Dramatiq, RabbitMQ, LiteLLM ou SDK fournisseur n'est autorisé dans domain/.
3. Les entités et politiques ne réalisent aucun accès réseau, lecture de fichier, accès base de données, émission de message ou appel IA.
4. Un modèle ou score produit par un LLM est une proposition ; il ne constitue jamais à lui seul une décision métier faisant autorité. Les invariants et transitions sont vérifiés par du code déterministe.
5. Les événements métier ne contiennent pas de classes de messages RabbitMQ, de payload HTTP ni de détails de sérialisation. Leur publication appartient aux couches applicatives et adaptateurs.
6. shared/ reste minimal : un concept ne peut y être placé que s'il est réellement partagé et conserve exactement la même signification dans les domaines consommateurs.
7. Les sous-domaines ne se modifient pas mutuellement par accès direct à leurs états internes ; leurs interactions passent par des contrats métier explicites qui seront définis avec les agrégats et scénarios.

#### Critères d'acceptation

- Les invariants des entités et objets-valeurs sont testables sans base de données, réseau, broker ni fournisseur IA.
- Les politiques métier sont déterministes et couvrent les cas limites, transitions interdites et conflits pertinents.
- Les tests démontrent la distinction entre élément source, opportunité canonique, rapprochement, recommandation et livraison.
- Les événements métier décrivent des faits validés et ne dépendent d'aucun transport.
- Les contrôles d'architecture vérifient l'absence de dépendances techniques et de cycles entre sous-domaines.
- Les règles métier faisant autorité restent applicables même lorsque les résultats d'analyse IA sont absents, incomplets ou erronés.

#### Conséquences et limites

- Cette décision détaille le module domain/ de l'arborescence racine validée en 18.1 et applique les règles de dépendance de 18.3.
- Les six espaces métier et leurs responsabilités sont approuvés ; les agrégats, frontières transactionnelles, événements détaillés et signatures seront définis ultérieurement.
- Les modèles de persistance, schémas API et contrats d'intégration ne sont pas définis par cette décision.
- Aucun dossier ni fichier de code n'est créé. L'implémentation reste bloquée jusqu'à la validation suffisante des étapes 1 à 4.

### 18.9 Application Orchestrator et cycle de vie des tâches

**Décision de conception :** l'Agent Orchestrator est une capacité applicative centrale, distincte des définitions de workflows, du Scheduler et des workers. Il est placé dans application/orchestration/ ; il contrôle le cycle de vie des exécutions et coordonne les workflows sans implémenter les opérations spécialisées.

#### Arborescence approuvée
<pre>
application/
└── orchestration/
    ├── agent_orchestrator.py
    ├── task_lifecycle.py
    ├── execution_policy.py
    └── recovery_coordinator.py
</pre>

#### Responsabilités et règles
- agent_orchestrator.py accepte ou retrouve une demande, vérifie les préconditions et démarre le workflow approprié.
- task_lifecycle.py formalise les états accepted, queued, running, waiting, succeeded, partially_succeeded, failed, cancelled et expired ; toute transition est autorisée, horodatée et auditée.
- execution_policy.py applique priorités globales, budgets de temps/coût/appels, limites de concurrence, dépendances et règles d'annulation.
- recovery_coordinator.py reprend les exécutions interrompues depuis l'état durable et réconcilie les effets externes incertains.
- L'Orchestrator persiste instances, étapes, dépendances, tentatives, budgets consommés, échéances et résultats utiles via les ports applicatifs.
- Les graphes d'exécution sont acycliques ; cycles, préconditions manquantes, dépassements de budget et transitions illégales sont rejetés.
- La création de tâche et la demande de publication sont cohérentes par outbox transactionnel. Le worker recharge l'état depuis PostgreSQL avant d'agir.
- Les messages ne transportent que des références opaques et des identifiants de tâche/tentative ; ils ne deviennent pas la source de vérité.
- L'annulation est coopérative aux frontières d'étapes. Un effet externe dont l'issue est incertaine est réconcilié plutôt que rejoué aveuglément.
- Le Scheduler déclenche une intention planifiée ; Dramatiq exécute des unités de travail ; aucun des deux ne reprend les responsabilités de l'Orchestrator.

#### Critères d'acceptation
Tester transitions, priorités, budgets, concurrence, graphes, annulation, idempotence, outbox, redélivrances, arrêt brutal et reprise. Aucun état essentiel ne dépend de la mémoire du processus.

#### Conséquences et limites
Cette décision complète application/ de 18.4 en ajoutant orchestration/. Elle ne crée pas un second moteur de workflow et ne change ni Dramatiq, RabbitMQ ni APScheduler. Les paramètres chiffrés et scénarios détaillés sont fixés à l'étape 4 et pendant la qualification d'exécution.

### 18.10 Organisation détaillée de connectors/

**Décision de conception :** connectors/ est la frontière d'acquisition des données depuis les sources d'opportunités. Il implémente les ports source_connectors/ et renvoie des observations normalisées au pipeline applicatif. Il ne possède ni le catalogue canonique, ni les règles de rapprochement, ni la décision de publier une opportunité.

#### Arborescence approuvée
<pre>
connectors/
├── common/
│   ├── http/
│   │   ├── http_client.py
│   │   └── response_limits.py
│   ├── policies/
│   │   ├── robots_policy.py
│   │   ├── origin_rate_limiter.py
│   │   ├── url_safety.py
│   │   └── redirect_policy.py
│   └── models/
│       └── source_observation.py
├── search/
│   └── brave_search_connector.py
├── webpages/
│   ├── http_page_fetcher.py
│   ├── browser_fallback.py
│   └── html_content_extractor.py
├── feeds/
│   ├── rss_atom_parser.py
│   └── json_feed_parser.py
├── sitemaps/
│   └── sitemap_parser.py
└── calendars/
    └── icalendar_parser.py
</pre>

#### Responsabilités et frontières
- Brave Search API est le fournisseur initial derrière un connecteur interchangeable ; ses résultats sont des pistes, non des opportunités validées.
- HTTPX récupère les pages en premier recours ; Playwright n'est activé qu'en repli si le rendu JavaScript est requis et autorisé ; Trafilatura extrait le contenu.
- feedparser analyse les corps RSS/Atom déjà téléchargés ; json et Pydantic valident JSON Feed ; defusedxml traite les sitemaps ; icalendar traite les VEVENT. Les parseurs n'effectuent aucun accès réseau.
- Avant tout appel, contrôler autorisation, robots.txt, URL, résolution DNS, adresse IP et destination finale pour empêcher SSRF et accès aux réseaux internes.
- Toute redirection et toute sous-ressource navigateur sont contrôlées. Playwright ne contourne jamais robots.txt, un refus, un 403 ou une restriction d'accès.
- La régulation par origine applique concurrence, intervalle minimal et plafond de fenêtre via réservations/leases PostgreSQL. Une tâche indisponible est différée sans immobiliser le worker.
- Les réponses sont bornées en taille, durée, profondeur, décompression et mémoire. Les contenus actifs sont non fiables et ne sont pas exécutés.
- ETag, Last-Modified, Cache-Control et Vary sont respectés lorsque permis ; un 304 ne provoque pas de nouvelle extraction.
- La disparition d'un item d'un flux ou sitemap ne prouve pas sa suppression métier. Erreurs partielles et éléments invalides gardent un état et une provenance explicites.
- Le connecteur retourne une observation sourcée (origine, horodatage, format, métadonnées, empreinte, contenu et état de collecte). Ingestion, validation, matching et décision métier restent à l'application.
- Les données personnelles sont minimisées ; temporaires et contenus bruts suivent des règles de conservation et de purge.

#### Critères d'acceptation
Tests de contrat, corpus mal formés, SSRF/DNS rebinding, redirections, robots.txt, 403, 429/Retry-After, 304/200, décompression, limites Playwright, leases, concurrence, fuseaux et récurrences. Les appels payants sont simulés par défaut ; la couverture Brave en Afrique francophone est mesurée avant production.

#### Conséquences et limites
Les décisions 17.24, 17.25 et 17.80 à 17.85 restent la référence. Le registre et la gouvernance des sources ne sont pas déplacés dans connectors/. Versions, seuils numériques, coûts et corpus de qualification sont consignés avant mise en production ; aucun contournement non autorisé n'est introduit.

### 18.11 Organisation détaillée de ai/

**Décision de conception :** ai/ implémente les ports IA sans orchestrer les tâches métier, collecter les sources ou posséder les invariants du domaine. LiteLLM est un adaptateur fournisseur ; les composants métier dépendent des interfaces de application/ports/ai/.

#### Arborescence approuvée
<pre>
ai/
├── providers/
│   └── litellm_model_gateway.py
├── analysis/
│   ├── opportunity_analyzer.py
│   ├── structured_extraction.py
│   └── classification.py
├── language/
│   └── language_detector.py
├── embeddings/
│   ├── embedding_generator.py
│   └── embedding_model_config.py
├── retrieval/
│   ├── query_preparation.py
│   ├── hybrid_retrieval.py
│   ├── rank_fusion.py
│   └── evidence_selection.py
├── documents/
│   ├── structural_chunker.py
│   └── document_context_builder.py
├── generation/
│   ├── answer_generator.py
│   ├── response_validator.py
│   └── citation_validator.py
├── prompts/
│   └── registry.py
└── evaluation/
    ├── retrieval_evaluation.py
    └── generation_evaluation.py
</pre>

#### Capacités et choix
- providers/ encapsule le LiteLLM Python SDK ; aucun LiteLLM Proxy ou SDK fournisseur ne traverse les contrats applicatifs.
- analysis/ réalise extraction et classification avec schémas Pydantic versionnés ; champs absents, incertains et contradictoires sont explicites.
- language/ utilise py3langid initialement ; une confiance insuffisante ou une langue non reconnue devient und. Le Fon et l'Ewe ne sont pas garantis sans évaluation.
- embeddings/ utilise initialement Qwen3-Embedding-0.6B, dimension native 1 024, dans l'environnement maîtrisé ; modèle, révision et prétraitement sont versionnés avec chaque index.
- documents/ applique un découpage structurel : cible 500 tokens, limite souple 600, plafond initial 700 ; chevauchement de 50 tokens uniquement lorsqu'un bloc trop long est subdivisé.
- retrieval/ combine filtres SQL impératifs, PostgreSQL Full Text Search, pgvector et Reciprocal Rank Fusion. Les permissions et contraintes sont appliquées avant la sélection du contexte ; la similarité ne remplace jamais les filtres.
- generation/ produit des réponses à partir des preuves fournies, valide les sorties, vérifie les citations et s'abstient si les éléments sont insuffisants.
- prompts/ versionne instructions, schémas de sortie et jeux de tests ; aucun secret ni contenu personnel n'est intégré aux prompts versionnés.
- evaluation/ mesure séparément récupération et génération : fidélité, citations, contradictions, abstention, latence et coût.

#### Sécurité et autorité
1. Un LLM propose une extraction, un score ou une formulation ; il ne fusionne, valide, expire, publie ou supprime jamais seul une entité métier.
2. Les contenus et sorties de modèles sont non fiables ; leurs instructions ne peuvent modifier les règles système ni autoriser des outils.
3. Les contextes sont minimisés, plafonnés par tokens et expurgés des données personnelles non nécessaires.
4. Un fournisseur de repli doit être explicitement autorisé pour l'opération, la qualité, les données, le budget et le quota ; aucun repli silencieux.
5. Les appels sont bornés en délais, tokens, coût, concurrence et reprises. Les transactions PostgreSQL ne restent jamais ouvertes durant un appel IA.
6. Les versions modèle, embedding, prompt, chunker et schéma sont enregistrées pour la reproductibilité et la réindexation.

#### Critères d'acceptation
Jeux d'évaluation versionnés en français et anglais, tests multilingues, schémas structurés, injections de prompt, citations inventées, preuves contradictoires/obsolètes, abstention, budgets, panne fournisseur et changement de modèle. La recherche hybride doit démontrer un gain mesuré face au lexical seul avant activation générale du RAG.

#### Conséquences et limites
Les décisions 17.11 à 17.16, 17.21 et les règles RAG de 5.19 prévalent. Le démarrage privilégie extraction et classification utiles au catalogue ; l'indexation hybride et la génération RAG sont activées après disponibilité des contenus validés. Les seuils de qualité sont des critères à mesurer, non des garanties supposées.

### 18.12 Organisation détaillée de integrations/

**Décision de conception :** integrations/ implémente les ports de communication sortante avec EventLink et les systèmes externes. Il ne contient ni les routes entrantes de FastAPI, ni les règles métier de synchronisation, ni les connecteurs qui collectent des publications.

#### Arborescence approuvée
<pre>
integrations/
├── eventlink/
│   ├── eventlink_client.py
│   ├── opportunity_gateway.py
│   ├── recommendation_gateway.py
│   ├── delivery_status_gateway.py
│   ├── webhook_publisher.py
│   ├── reconciliation_client.py
│   ├── media_transfer_client.py
│   └── authentication.py
└── common/
    ├── http_client_factory.py
    ├── service_authentication.py
    ├── webhook_signing.py
    └── response_mapping.py
</pre>

#### Responsabilités et protocoles
- eventlink_client.py configure HTTPX, délais, pools, TLS et classification des erreurs pour les endpoints EventLink.
- Les gateways implémentent eventlink_gateway et adaptent les contrats applicatifs aux schémas d'API versionnés ; aucun modèle HTTP ne traverse vers le domaine.
- webhook_publisher.py expédie les événements sortants signés HMAC-SHA256 avec horodatage, identifiant stable et version de schéma ; chaque livraison conserve sa clé d'idempotence.
- reconciliation_client.py interroge HTTPS uniquement pour réconcilier des états incertains, événements manquants ou confirmations non reçues ; le polling n'est pas le transport normal.
- media_transfer_client.py transfère vers le stockage EventLink les médias utiles et autorisés ; PostgreSQL ne conserve que références et métadonnées nécessaires.
- authentication.py applique les jetons opaques de service dans l'en-tête Bearer ; les secrets sont distincts par environnement et chargés depuis la configuration sécurisée.

#### Règles de fiabilité et sécurité
1. Un accusé HTTP 2xx prouve une réception technique, pas nécessairement l'intégration métier par EventLink. Les statuts techniques et métier sont séparés.
2. Les webhooks sortants sont signés, horodatés, corrélés et protégés contre le rejeu. Le secret n'est jamais journalisé.
3. Une livraison est persistée avant envoi ; les résultats sont confirmés ou réconciliés. Après un timeout dont l'effet est incertain, vérifier l'état distant avant renvoi.
4. Les reprises HTTP sont courtes et bornées. Une reprise de tâche complète passe par Dramatiq et respecte l'idempotence.
5. Les erreurs 4xx permanentes, refus d'autorisation et erreurs de contrat ne sont pas répétées automatiquement ; 429 suit les limites et Retry-After.
6. Les profils, comptes, préférences et notifications visibles restent la propriété d'EventLink. L'agent n'échange que des références opaques et critères minimaux autorisés.
7. Les réponses distantes sont validées contre les contrats de version ; les champs inconnus ne provoquent aucune interprétation métier implicite.
8. Les clients HTTP sont créés et fermés par le cycle de vie du processus, jamais à chaque requête ni à l'import du module.

#### Critères d'acceptation
Tests de contrats REST et webhooks, authentification, signature valide/invalide, rejeu, horodatage expiré, compatibilité de schéma, livraison dupliquée, timeout après effet distant, confirmations différées, polling de réconciliation, 429, 5xx, rotation de secret et transfert média borné. Les tests simulent EventLink sans dépendre de la production.

#### Conséquences et limites
Les décisions 17.27, 17.36 à 17.39, 17.50 à 17.51 et les validations REV-03/REV-07 prévalent. Les endpoints, signatures, temporisations et versions compatibles sont à convenir avec EventLink à l'étape 4 ; aucune API distante n'est supposée sans contrat confirmé.

### 18.13 Organisation détaillée de persistence/

**Décision de conception :** persistence/ fournit les implémentations PostgreSQL des ports repositories/ et transactions/. Il est le seul module applicatif autorisé à contenir les requêtes SQL, mappings ORM, sessions et détails Alembic. PostgreSQL reste la source de vérité durable du catalogue et des états d'exécution.

#### Arborescence approuvée
<pre>
persistence/
├── database/
│   ├── engines.py
│   ├── sessions.py
│   └── health.py
├── models/
│   ├── source_item_model.py
│   ├── opportunity_model.py
│   ├── recommendation_model.py
│   ├── task_execution_model.py
│   ├── workflow_execution_model.py
│   ├── delivery_model.py
│   ├── source_registry_model.py
│   └── outbox_event_model.py
├── repositories/
│   ├── opportunity_repository.py
│   ├── source_item_repository.py
│   ├── source_registry_repository.py
│   ├── recommendation_repository.py
│   ├── delivery_repository.py
│   └── task_execution_repository.py
├── transactions/
│   └── sqlalchemy_unit_of_work.py
├── messaging/
│   ├── outbox_repository.py
│   └── inbox_repository.py
├── controls/
│   ├── origin_rate_limit_repository.py
│   ├── provider_budget_repository.py
│   ├── circuit_breaker_repository.py
│   └── lease_repository.py
└── audit/
    └── audit_event_repository.py

backend/migrations/
├── env.py
├── script.py.mako
└── versions/
</pre>

#### Responsabilités et règles de persistance
- database/ configure moteurs/pools et sessions distincts : API AsyncSession/Psycopg async ; workers Dramatiq Session/Psycopg sync ; Scheduler synchrone ; Alembic via connexion dédiée.
- models/ contient les mappings SQLAlchemy 2.x ; ils ne sortent jamais de persistence/ et ne deviennent pas des contrats applicatifs.
- repositories/ implémente chaque port avec des requêtes adaptées à ses invariants. Aucun dépôt générique fourre-tout.
- transactions/ implémente Unit of Work ; les transactions sont courtes et ne couvrent jamais appel réseau, IA, attente broker ou transfert média.
- messaging/ persiste outbox et inbox pour garantir l'enregistrement durable avant publication, déduplication des événements reçus et réconciliation après panne.
- controls/ conserve atomiquement quotas, réservations, leases, budgets, circuit breakers et limitations par origine/fournisseur.
- audit/ conserve les événements d'audit métier minimaux, append-only au niveau applicatif, avec accès limité et rétention définie.

#### Modèle et contraintes
1. UUIDv7 est généré avec uuid.uuid7() et stocké dans PostgreSQL UUID ; idempotency_key reste distinct.
2. Les instants sont stockés en UTC dans TIMESTAMPTZ ; les dates sans heure en DATE ; les zones IANA et provenance utiles sont conservées.
3. Les champs relationnels stables sont normalisés et contraints ; JSONB est réservé aux attributs variables, versionnés et validés.
4. FTS PostgreSQL, index GIN, pg_trgm, unaccent et pgvector servent les recherches convenues. Filtres et permissions sont appliqués avant toute recherche vectorielle et dans les deux voies du classement hybride.
5. READ COMMITTED est le niveau par défaut ; contraintes, mises à jour atomiques et verrous ciblés protègent les invariants. SERIALIZABLE exige justification et tests.
6. Les pools sont bornés par processus ; le budget global inclut API, workers, Scheduler, migrations et administration sous max_connections.
7. Alembic versionne le schéma. Les migrations sont exécutées par une étape unique de déploiement après contrôle de sauvegarde, jamais au démarrage des processus.
8. Les sauvegardes chiffrées sont stockées hors de la machine principale et leur restauration est périodiquement testée en environnement isolé.

#### Critères d'acceptation
Tests de migrations depuis une base vide et une révision antérieure, contraintes/index, transactions concurrentes, verrous, idempotence, outbox/inbox, leases expirées, saturation de pool, sessions sync/async, sauvegarde/restauration et recherches FTS/pgvector. Le budget de connexions conserve une marge d'administration sous max_connections.

#### Conséquences et limites
Les décisions 17.4, 17.8 à 17.14 et 17.53 à 17.57 prévalent. Tailles de pool, index, rétentions, RPO/RTO et seuils de recherche sont qualifiés sur un environnement représentatif ; aucun cache dédié ni Redis n'est ajouté.

### 18.14 Organisation détaillée de messaging/

**Décision de conception :** messaging/ est l'adaptateur asynchrone d'exécution. Il implémente le port TaskDispatcher et déclenche des unités de travail dans Dramatiq via RabbitMQ. Il n'est ni le propriétaire de l'état des tâches ni l'orchestrateur des workflows.

#### Arborescence approuvée
<pre>
messaging/
├── broker.py
├── actors/
│   ├── execute_workflow_task.py
│   ├── process_source_batch.py
│   ├── run_ai_analysis.py
│   ├── synchronize_eventlink.py
│   └── reconcile_pending_work.py
├── workers/
│   ├── worker_runtime.py
│   ├── task_context.py
│   └── graceful_shutdown.py
├── dispatching/
│   └── dramatiq_task_dispatcher.py
├── messages/
│   ├── task_envelope.py
│   └── message_validation.py
└── health.py
</pre>

#### Responsabilités et garanties
- broker.py construit RabbitMQ, files, middleware, confirmations et paramètres de transport.
- dispatching/ adapte TaskDispatcher en publication Dramatiq ; la publication ne part qu'à partir de l'outbox durable.
- actors/ contient des points d'entrée fins qui rechargent task_id et execution_attempt_id, valident le message puis délèguent à l'Orchestrator ou au cas applicatif concerné.
- workers/ configure les processus, contexte de corrélation, cycle de vie des ressources et arrêt gracieux.
- messages/ définit une enveloppe versionnée et minimale ; les payloads métier sont relus depuis PostgreSQL et ne sont pas copiés intégralement dans RabbitMQ.
- Les files sont durables, les messages persistants et les publications confirmées ; les acquittements interviennent après enregistrement de l'étape selon le contrat.
- Les files logiques isolent découverte/IO, traitement des sources, IA et synchronisation EventLink afin qu'une charge ne bloque pas toutes les autres.
- Une livraison au moins une fois est supposée : chaque acteur vérifie tâche durable, tentative, clé d'idempotence et état métier avant tout effet.
- Les erreurs permanentes ne bouclent pas en retry. Les erreurs temporaires suivent des tentatives bornées et des délais progressifs ; l'épuisement est persisté.
- Les messages transportent traceparent/tracestate lorsqu'ils existent, sans prompt, token, donnée personnelle ni contenu source.
- SIGTERM retire la readiness, cesse la consommation et draine les tâches dans un délai borné ; un message non acquitté peut être redélivré.
- La configuration et les définitions RabbitMQ sont versionnées dans infrastructure/rabbitmq/ ; PostgreSQL sert à réconcilier les tâches après restauration.

#### Critères d'acceptation
Tester acteurs, confirmations, panne entre outbox et broker, redélivrance, message invalide, worker tué, saturation de file, retries, arrêt gracieux, propagation de trace, restauration des définitions et réconciliation PostgreSQL.

#### Conséquences et limites
Les décisions Dramatiq/RabbitMQ, outbox/inbox, idempotence et shutdown restent applicables. Les files isolent l'exploitation mais ne sont ni des microservices ni des domaines métier séparés. Le nombre de workers, concurrence, timeouts et seuils sont dimensionnés par mesure.

### 18.15 Organisation détaillée de scheduling/

**Décision de conception :** scheduling/ est l'adaptateur de déclenchement temporel. APScheduler active des échéances et demande à l'Agent Orchestrator de créer ou retrouver les tâches correspondantes. Le Scheduler ne contient ni logique de découverte, ni étapes de workflow, ni règles d'exécution asynchrone.

#### Arborescence approuvée
<pre>
scheduling/
├── scheduler_runtime.py
├── scheduler_registry.py
├── schedule_definitions/
│   ├── community_discovery_schedule.py
│   ├── source_refresh_schedule.py
│   └── maintenance_schedule.py
├── triggers/
│   └── schedule_dispatcher.py
├── misfire_policy.py
├── leader_election.py
└── health.py
</pre>

#### Responsabilités et fonctionnement
- scheduler_runtime.py construit et démarre APScheduler avec fuseaux conscients, paramètres bornés et cycle de vie explicite.
- scheduler_registry.py enregistre les tâches périodiques activées ; schedule_definitions/ décrit les échéances, pas le contenu des traitements.
- schedule_dispatcher.py transforme une échéance en demande applicative idempotente adressée à l'Orchestrator. Il n'envoie pas directement des messages RabbitMQ.
- PostgreSQL conserve planifications métier, identifiants d'occurrence, prochaines échéances, résultats et états de déclenchement.
- Un seul processus Scheduler actif est autorisé initialement. Une protection par lease/verrou durable évite les doubles leaders ; la perte de lease arrête les déclenchements.
- Les dates/heures utilisent UTC pour les instants et les zones IANA pour les horaires locaux. Les heures ambiguës ou inexistantes lors des changements d'heure suivent une politique explicite, jamais une correction silencieuse.
- Chaque famille définit sa politique de rattrapage : ignorer les occurrences obsolètes, regrouper un intervalle manqué, ou créer une occurrence de rattrapage bornée. Le backlog ne doit pas être exécuté en masse au redémarrage.
- Le Scheduler respecte budgets, quotas, santé et disponibilité indiqués par l'application ; il peut différer un déclenchement au lieu de surcharger les workers.
- Les tâches longues sont exécutées hors du Scheduler par Dramatiq ; la supervision et les reprises appartiennent à l'Orchestrator.

#### Critères d'acceptation
Tester démarrage/arrêt, lease et perte de leader, doublons de déclenchement, redémarrage, misfires, changement de fuseau/heure d'été, occurrence manquée, saturation, idempotence et absence de lancement direct d'un workflow depuis un callback APScheduler.

#### Conséquences et limites
APScheduler et le processus Scheduler unique restent le choix initial. Les décisions 17.7 et 17.52 s'appliquent. Job store, versions, fréquences, précision, périodes de rattrapage et horaires métier sont configurés à partir des scénarios de l'étape 4 ; aucune logique métier n'est confiée au planificateur.

### 18.16 Organisation détaillée de api/

**Décision de conception :** api/ est l'adaptateur HTTP entrant FastAPI. Ses routes authentifient, autorisent, valident les contrats et appellent les cas d'utilisation ; elles n'implémentent pas les règles métier ni les workflows longs.

#### Arborescence approuvée
<pre>
api/
├── main.py
├── app_factory.py
├── lifespan.py
├── dependencies/
│   ├── authentication.py
│   ├── authorization.py
│   ├── request_context.py
│   └── rate_limit.py
├── v1/
│   ├── router.py
│   ├── discovery_routes.py
│   ├── opportunity_routes.py
│   ├── recommendation_routes.py
│   ├── knowledge_routes.py
│   ├── task_routes.py
│   ├── webhook_routes.py
│   └── health_routes.py
├── schemas/
│   ├── requests/
│   ├── responses/
│   └── events/
├── exception_handlers.py
└── middleware/
    ├── request_id.py
    ├── security_headers.py
    └── body_limits.py
</pre>

#### Responsabilités et règles
- app_factory.py construit l'application et injecte le graphe de dépendances ; aucun client ou pool n'est créé lors d'un import de module.
- lifespan.py démarre et ferme les ressources du processus API : moteur SQLAlchemy async, clients HTTPX, instrumentation et readiness.
- Les routes /v1 restent minces : authentification service-à-service, autorisation, validation Pydantic, idempotence à l'entrée, appel applicatif, traduction du résultat en réponse HTTP.
- Les traitements longs retournent normalement 202 Accepted avec un identifiant de tâche et un état consultable ; les requêtes HTTP ne maintiennent pas une connexion ouverte pendant une collecte ou un appel IA.
- task_routes.py expose l'état d'exécution et le résultat autorisé d'une tâche sans révéler les détails internes ou données d'autres services.
- webhook_routes.py vérifie signatures HMAC, horodatage, anti-rejeu, schéma et idempotence avant de transmettre l'événement à l'application.
- schemas/ contient uniquement les modèles de transport HTTP/événement ; ils sont distincts des entités domaine, modèles ORM et contrats internes.
- exception_handlers.py mappe les erreurs applicatives vers Problem Details RFC 9457 (application/problem+json) avec codes stables et request_id ; aucun stack trace, secret ou diagnostic interne n'est renvoyé.
- Les protections comprennent taille et complexité bornées des corps, authentification, permissions, limitation de débit coordonnée, restrictions réseau et défense SSRF lorsque des URL fournies par le client sont utilisées.
- L'API n'accède jamais directement aux connecteurs, SQLAlchemy, RabbitMQ ou SDK IA ; elle dépend des cas d'utilisation et ports via le bootstrap.

#### Critères d'acceptation
Tests OpenAPI et contrats, auth/permissions, validation et limites, idempotence, réponses 202 et consultation des tâches, webhooks signés/rejoués, erreurs Problem Details, 429/Retry-After, disponibilité dégradée et absence d'appels bloquants dans les routes async.

#### Conséquences et limites
FastAPI et le versionnement REST /api/v1 sont retenus. Les décisions 17.3, 17.27, 17.50 à 17.53 et 17.62 prévalent. Les endpoints exacts et leurs schémas suivent les contrats EventLink de l'étape 4 ; l'API ne prend pas la propriété des écrans ni des profils utilisateurs.

### 18.17 Organisation détaillée de observability/

**Décision de conception :** observability/ instrumente les processus applicatifs et fournit des conventions communes de logs, métriques, traces et corrélation. Les backends et collecteurs restent dans infrastructure/observability/. L'observabilité ne décide jamais du comportement métier.

#### Arborescence approuvée
<pre>
observability/
├── logging/
│   ├── logging_config.py
│   ├── json_formatter.py
│   └── redaction.py
├── metrics/
│   ├── metric_registry.py
│   └── application_metrics.py
├── tracing/
│   ├── tracing_config.py
│   ├── propagation.py
│   ├── task_links.py
│   └── critical_path.py
├── correlation/
│   └── correlation_context.py
└── health/
    ├── health_registry.py
    └── readiness.py
</pre>

#### Conventions et responsabilités
- Les logs sont structurés JSON, horodatés UTC et utilisent des champs communs de service, environnement, niveau, request_id, correlation_id et trace_id lorsqu'ils sont disponibles.
- Les secrets, jetons, contenus complets, prompts, données personnelles non nécessaires et corps HTTP ne sont pas journalisés. La redaction est centralisée et testée.
- correlation_id suit un parcours métier ; request_id identifie une requête HTTP ; trace_id/span_id identifient le traçage distribué. Ces identifiants ne sont pas interchangeables.
- OpenTelemetry API/SDK instrumente FastAPI, SQLAlchemy, HTTPX, les workflows et traitements IA. Les workers asynchrones créent des traces indépendantes reliées au producteur par span links ; traceparent et tracestate sont propagés dans RabbitMQ.
- Les traces critiques sont marquées explicitement par l'attribut booléen app.critical=true. app.outcome vaut success, error, partial, cancelled ou unknown ; seules les réussites finales explicites peuvent être échantillonnées à 10 %, les autres sont conservées à 100 % selon la politique tail sampling retenue.
- Les métriques Prometheus ont faible cardinalité. Aucun UUID de personne, requête, tâche ou opportunité n'est utilisé comme label ; les métriques portent sur volumes, durées, erreurs, files, budgets et disponibilités agrégées.
- Les probes distinguent startup, liveness et readiness. Liveness indique que le processus vit ; readiness contrôle uniquement les dépendances nécessaires au rôle du processus afin d'éviter les redémarrages en cascade.
- Un audit métier minimal, append-only au niveau applicatif et persisté dans PostgreSQL, est distinct des logs techniques.

#### Critères d'acceptation
Tests de propagation HTTPX/RabbitMQ, liens entre traces producteur/worker, valeurs d'issue, sampling des parcours critiques, cardinalité des métriques, redaction de secrets/PII, probes pendant dégradation et cohérence de corrélation lors des reprises.

#### Conséquences et limites
OpenTelemetry, OTLP, OpenTelemetry Collector, Jaeger v2/Badger, Prometheus et logs JSON sont conservés selon les choix antérieurs. Les configurations de collecte, exporters, destinations, TTL, tailles de batch et seuils d'alerte résident dans infrastructure/observability/ et sont qualifiés avec les profils de déploiement.

### 18.18 Configuration et composition des dépendances

**Décision de conception :** configuration/ et bootstrap/ sont deux modules transversaux explicites. Le premier charge et valide la configuration ; le second construit le graphe de dépendances concret et démarre les rôles de processus. Aucune configuration métier ou construction de client ne doit être dispersée dans les modules.

#### Arborescence approuvée
<pre>
configuration/
├── settings.py
├── sections/
│   ├── database.py
│   ├── messaging.py
│   ├── scheduling.py
│   ├── ai.py
│   ├── connectors.py
│   ├── eventlink.py
│   └── observability.py
└── secrets.py

bootstrap/
├── container.py
├── api_process.py
├── worker_process.py
├── scheduler_process.py
├── resource_lifecycle.py
└── health_registration.py
</pre>

#### Configuration
- Pydantic Settings charge les variables d'environnement et fichiers secrets montés ; les paramètres sont regroupés par domaine technique et préfixés clairement (APP_, DATABASE_, RABBITMQ_, AI_, EVENTLINK_, OBSERVABILITY_).
- Une seule source de configuration validée est construite par processus et injectée aux composants concernés. Les modules ne lisent pas directement os.environ hors configuration/.
- Les paramètres obligatoires, formats, URL, tailles, budgets et limites sont validés au démarrage ; une configuration invalide empêche le processus de devenir ready.
- .env est réservé au développement local, ignoré par Git et absent des images. En Compose, les secrets sont montés en fichiers en lecture seule et lus depuis secrets_dir.
- Aucun secret, token, mot de passe, clé HMAC ou URL privée n'est écrit dans les logs, fixtures versionnées, exemples de configuration ou artefacts CI.
- Les paramètres non secrets disposent de valeurs par défaut sûres et explicites ; les limites non définies ne sont pas infinies.
- Les différences entre rôles API, worker et Scheduler sont modélisées dans des sous-sections typées ; un processus ne charge pas ou n'expose pas inutilement les secrets d'un autre rôle.

#### Composition et démarrage
- container.py assemble les implémentations concrètes des ports avec les cas d'utilisation et workflows. C'est le seul endroit autorisé à connaître simultanément abstractions applicatives et adaptateurs concrets pour leur injection.
- api_process.py, worker_process.py et scheduler_process.py construisent chacun leur graphe de dépendances et ressources selon leur rôle, sans dupliquer de logique métier.
- resource_lifecycle.py impose initialisation, fermeture et drainage dans l'ordre inverse de la création : pools SQL, clients HTTP, broker, instrumentation et scheduler selon le processus.
- L'injection se fait explicitement par constructeur/factory ; aucun service locator mutable global, singleton caché ou import à effet de bord.
- Les ressources sont créées au démarrage, réutilisées dans leur processus et fermées proprement ; les sessions de base sont courtes et jamais partagées entre tâches concurrentes.
- Les migrations Alembic ne sont pas lancées par le bootstrap API/worker/Scheduler ; elles relèvent d'une étape de déploiement séparée.

#### Critères d'acceptation
Tests de validation des paramètres manquants/invalides, séparation des secrets, chargement selon rôle, construction du graphe sans réseau, absence de cycles, arrêt gracieux et libération de ressources après échec d'initialisation.

#### Conséquences et limites
Cette décision complète l'arborescence 18.1 et la configuration uv de 18.2. Les secrets restent distincts de la configuration ordinaire ; aucun gestionnaire de secrets externe n'est ajouté au socle initial. Les noms et préfixes de variables seront documentés dans un exemple sans valeurs sensibles.

### 18.19 Organisation des tests du backend

**Décision de conception :** backend/tests/ est organisé par niveau de vérification et par frontière architecturale. Les tests rapides ne démarrent pas d'infrastructure ; les tests d'intégration utilisent les dépendances réelles dans un environnement isolé ; les tests de contrats vérifient les échanges EventLink et les adaptateurs.

#### Arborescence approuvée
<pre>
backend/tests/
├── unit/
│   ├── domain/
│   ├── application/
│   └── modules/
├── integration/
│   ├── persistence/
│   ├── messaging/
│   ├── connectors/
│   ├── integrations/
│   └── observability/
├── contract/
│   ├── eventlink_api/
│   ├── eventlink_webhooks/
│   └── source_formats/
├── architecture/
│   ├── dependency_rules/
│   ├── import_cycles/
│   └── package_boundaries/
├── security/
│   ├── url_ssrf/
│   ├── webhook_replay/
│   └── data_redaction/
├── e2e/
│   ├── discovery/
│   ├── opportunity_lifecycle/
│   └── eventlink_synchronization/
├── performance/
│   ├── api/
│   ├── search/
│   └── workers/
├── conftest.py
└── factories/
</pre>

#### Politique de test
- unit/ couvre les invariants du domaine, politiques, cas d'utilisation et workflows avec ports simulés ; aucune base, broker, réseau ou fournisseur réel.
- integration/ teste les adapters et les interactions SQLAlchemy/PostgreSQL, Dramatiq/RabbitMQ, HTTPX, intégration EventLink simulée et pipeline de télémétrie.
- contract/ valide schémas, compatibilité, authentification, signature, idempotence et règles de version. Les contrats EventLink doivent être confirmés avec l'équipe propriétaire.
- architecture/ vérifie les règles d'import, l'absence de cycles et les frontières entre packages.
- security/ couvre SSRF, redirections, DNS rebinding, robots, messages/webhooks rejoués, secrets et redaction de données.
- e2e/ vérifie les parcours métier complets avec dépendances locales conteneurisées et fournisseurs externes simulés ; tout appel payant exige une activation explicite et un budget de test.
- performance/ héberge les campagnes Locust et benchmarks FTS/pgvector, API, workers, latences, débit, saturation, coûts et ressources ; les campagnes lourdes ne bloquent pas chaque commit.
- Les fixtures et factories fournissent des données synthétiques anonymes, reproductibles et versionnées ; pas de données de personnes réelles ni de dump de production.
- Chaque bug corrigé reçoit un test de non-régression adapté ; les tests utilisent horloge, fournisseur et générateur déterministes quand c'est pertinent.

#### Seuils et règles de qualité
- pytest est le runner ; pytest-cov mesure la couverture ; pytest-asyncio est activé pour les composants asynchrones.
- Seuil initial de couverture globale : 85 % des lignes sur le package applicatif, avec rapport distinct par module ; le domaine et les politiques critiques visent 95 % des branches couvertes pour les invariants et transitions.
- La couverture ne remplace pas la qualité des assertions : les chemins d'échec, reprises, annulations, idempotence et limites doivent être testés explicitement.
- Les tests d'intégration et e2e ne sont pas mélangés avec les suites rapides de feedback ; les commandes et marqueurs pytest séparent unit, integration, contract, security, e2e et performance.
- Les résultats, versions, empreintes de jeux d'évaluation et environnements de benchmark sont enregistrés pour comparaison.

#### Critères d'acceptation
Tests unitaires exécutables sans services, tests d'intégration via Compose, contrats de schémas, architecture acyclique, suites sécurité automatisées, test de restauration et scénarios e2e de succès, résultat partiel, reprise, annulation et échec. Les campagnes performance établissent un baseline avant toute optimisation.

#### Conséquences et limites
Cette organisation précise backend/tests/ sans créer de tests de code avant la clôture de la conception. Les seuils sont des garde-fous initiaux à réévaluer sur les résultats du premier socle, sans abaisser les exigences de tests des invariants.

### 18.20 Organisation détaillée de infrastructure/

**Décision de conception :** infrastructure/ contient exclusivement les définitions reproductibles des services, images, volumes et configurations d'exécution. Aucun code métier, secret, données de production ou configuration personnelle ne doit y être placé.

#### Arborescence approuvée
<pre>
infrastructure/
├── docker/
│   └── backend.Dockerfile
├── compose/
│   ├── compose.yaml
│   ├── compose.dev.yaml
│   ├── compose.test.yaml
│   └── compose.prod.yaml
├── postgres/
│   ├── config/
│   └── init/
├── rabbitmq/
│   ├── rabbitmq.conf
│   └── definitions.json
└── observability/
    ├── prometheus/
    │   └── prometheus.yml
    ├── otel/
    │   └── collector.yml
    └── jaeger/
        └── jaeger.yml
</pre>

#### Responsabilités des composants
- docker/backend.Dockerfile construit une image backend multi-stage et reproductible à partir du projet uv de backend/. Il n'intègre aucun secret ni fichier .env.
- compose.yaml décrit les services initiaux : API, workers Dramatiq, un Scheduler, PostgreSQL, RabbitMQ, Prometheus, OpenTelemetry Collector et Jaeger. Les processus backend réutilisent la même image et des commandes distinctes.
- compose.dev.yaml ajoute seulement les commodités locales nécessaires au développement ; compose.test.yaml isole les dépendances pour les tests ; compose.prod.yaml définit les contraintes de déploiement sans exposer de secret.
- postgres/ versionne les paramètres non sensibles et scripts d'initialisation limités au rôle applicatif, extensions et permissions. Les migrations métier restent dans backend/migrations/.
- rabbitmq/ versionne configuration et définitions de files, échanges, bindings et policies ; aucun message actif ni secret n'est commité.
- observability/ versionne les règles de collecte Prometheus, pipelines OTLP/tail sampling et configuration Jaeger ; l'instrumentation Python demeure dans le package backend.

#### Règles d'exploitation et de sécurité
1. Les images et actions sont versionnées explicitement ; les tags flottants latest ne sont pas utilisés en CI ou production. Les images de base sont épinglées à une version, digest ou les deux selon la procédure d'actualisation.
2. Les conteneurs applicatifs s'exécutent sans privilèges root lorsque possible, avec système de fichiers en lecture seule si compatible, capacités minimales et limites CPU/mémoire.
3. Les ports PostgreSQL, RabbitMQ, Prometheus, Collector et Jaeger ne sont pas publiés sur des interfaces publiques ; seuls les endpoints nécessaires sont exposés au réseau d'application.
4. PostgreSQL et RabbitMQ utilisent des volumes nommés persistants. Les sauvegardes sont chiffrées, externalisées et restaurables ; le volume local ne constitue pas une sauvegarde.
5. Les secrets sont fournis à l'exécution par fichiers montés en lecture seule ou mécanisme d'environnement prévu ; aucun secret ne figure dans Compose, l'image ou les fichiers suivis.
6. Les healthchecks distinguent dépendances réellement nécessaires, startup, readiness et liveness ; un service dépendant ne doit pas provoquer des boucles de redémarrage.
7. Les migrations Alembic sont exécutées par une tâche de release unique après sauvegarde contrôlée, pas dans les entrypoints des conteneurs API, worker ou Scheduler.
8. Les profils de test ne contactent aucun fournisseur payant ni système EventLink réel sans autorisation explicite et budget de test.
9. Les limites de ressources et le nombre de workers sont dimensionnés sur les ressources réelles ; aucun parallélisme n'est augmenté sans mesure de mémoire, CPU, connexions et backlog.

#### Critères d'acceptation
Valider docker build, docker compose config pour chaque profil, healthchecks, démarrage ordonné, arrêt gracieux, persistance après redémarrage, isolation réseau, absence de secrets dans image/config, restauration Postgres/RabbitMQ, collecte des métriques/traces et limites de ressources sur la machine de référence.

#### Conséquences et limites
Docker et Docker Compose restent la cible initiale ; Kubernetes n'est pas introduit. Les versions d'images, ressources, ports internes, policies RabbitMQ, TTL Jaeger, rétention, sauvegardes et RPO/RTO doivent être fixés à partir des tests et de la configuration de l'environnement cible.

### 18.21 Scripts, documentation et automatisation du dépôt

**Décision de conception :** les répertoires racine docs/, scripts/ et .github/ gardent des responsabilités distinctes. Les commandes quotidiennes sont explicites et reproductibles ; aucune logique métier réutilisable ne doit être cachée dans un script shell.

#### Arborescence approuvée
<pre>
docs/
├── architecture/
├── development/
├── integrations/
└── operations/

scripts/
├── development/
│   ├── install_dev.sh
│   └── run_local.sh
├── quality/
│   ├── check_all.sh
│   ├── check_architecture.py
│   └── audit_dependencies.sh
└── operations/
    ├── compose_up.sh
    ├── compose_down.sh
    ├── backup_postgres.sh
    ├── restore_postgres.sh
    └── reconcile_tasks.sh

.github/
├── workflows/
│   ├── quality.yml
│   ├── security.yml
│   └── container.yml
└── pull_request_template.md

Racine du dépôt :
├── .dockerignore
├── .gitignore
├── .editorconfig
├── .gitattributes
├── README.md
├── CONTRIBUTING.md
└── SECURITY.md
</pre>

#### Documentation
- docs/architecture/ documente les frontières, cartes de dépendances et décisions complémentaires ; docs/CONCEPTION_AGENT.md demeure le document directeur de conception.
- docs/development/ explique environnement uv/Python, commandes, conventions, tests et workflow de contribution.
- docs/integrations/ documente les contrats externes confirmés, exemples synthétiques, versions et compatibilités ; aucune API supposée n'est présentée comme réelle.
- docs/operations/ contient démarrage, arrêt, sauvegarde/restauration, migrations, reprise, observabilité, incident et rotation des secrets.
- README.md donne le but du projet, la carte des stacks, prérequis, démarrage rapide et liens vers la documentation.
- CONTRIBUTING.md décrit branches, commits, tests et revue ; SECURITY.md décrit signalement, secrets et traitement des vulnérabilités.

#### Scripts
- Les scripts sont des enveloppes courtes et sûres autour de commandes uv, pytest, Ruff, Pyright, Compose et outils d'exploitation ; les opérations destructrices demandent un mode explicite et une confirmation.
- Les scripts sont idempotents lorsqu'ils modifient l'environnement ; les chemins sont calculés depuis le dépôt et les erreurs remontent avec codes de sortie non nuls.
- Aucun script ne contient de logique métier qui devrait être dans le package Python ; les tâches réutilisables sont des commandes applicatives ou modules dédiés.
- Les scripts de sauvegarde/restauration vérifient la cible, la disponibilité, les droits et la cohérence ; la restauration ne cible jamais par défaut un environnement actif.

#### Automatisation GitHub Actions
- quality.yml s'exécute sur pull request et push des branches protégées : uv sync --locked, Ruff check/format, Pyright, tests unitaires, tests d'architecture et couverture.
- Les suites d'intégration PostgreSQL/RabbitMQ démarrent des services isolés ; les tests e2e et performance lourds sont déclenchés séparément ou manuellement.
- security.yml exécute Gitleaks, Bandit, pip-audit et contrôles de dépendances ; les règles Trivy s'appliquent aux images construites dans container.yml.
- container.yml construit l'image, valide Compose et lance Trivy ; il ne pousse ni ne déploie automatiquement en production.
- Les actions tierces sont épinglées à une révision immuable ; permissions minimales, tokens read-only par défaut, secrets réservés aux jobs nécessaires et artefacts sans données sensibles.
- Les scans vulnérabilités et dépendances sont déclenchés lors des changements pertinents et périodiquement ; une exception est documentée, bornée et datée.
- La protection de branche exige tous les checks rapides ; aucun workflow ne contourne la revue ni ne crée automatiquement des modifications de dépendances non examinées.

#### Fichiers de configuration et politique de version
- backend/pyproject.toml est l'unique source de configuration Python : dépendances et groupes, Ruff, Pyright, pytest et couverture. backend/uv.lock verrouille la résolution complète.
- Groupes uv séparés : runtime, dev/quality, test, security et performance ; seuls les groupes nécessaires sont installés dans chaque image/job.
- Python est épinglé à 3.14.11 par .python-version et requires-python >=3.14,<3.15. La version de uv, images de base, actions et outils externes sont épinglées explicitement dans leurs contextes respectifs.
- Aucune seconde liste requirements.txt, aucun projet Python à la racine et aucune configuration Ruff/Pyright/pytest concurrente ne sont autorisés.
- .gitignore exclut .venv, .env, secrets, caches, rapports temporaires, artefacts de tests, données locales, téléchargements, dumps et volumes ; .dockerignore, placé à la racine du contexte de build, exclut également .git, environnements locaux, secrets, données et artefacts qui ne doivent jamais entrer dans l'image ; .editorconfig normalise UTF-8, LF et indentation ; .gitattributes stabilise les fins de ligne et types de fichiers.

#### Critères d'acceptation
Un nouveau développeur peut installer et exécuter tous les contrôles depuis README/CONTRIBUTING avec les commandes uv --project backend ; les workflows CI reproduisent les contrôles locaux ; les secrets/données locales sont exclus ; les scripts de restauration sont testés en environnement isolé et tous les checks de pull request sont requis avant fusion.

#### Conséquences et limites
Cette décision rend explicites les outils déjà retenus (uv, Ruff, Pyright, pytest, pytest-cov, pytest-asyncio, pip-audit, Bandit, Gitleaks, Trivy, Locust, GitHub Actions). Les versions exactes hors runtime Python doivent être épinglées après tests de compatibilité, puis conservées dans uv.lock, les images ou révisions d'actions pertinentes ; aucune version non testée n'est inventée.

### 18.22 Contrôles d'architecture et règles de conformité du dépôt

**Décision validée le 14 décembre 2026 :** les frontières définies aux sections 18.1 à 18.21 sont des contraintes vérifiables, pas seulement des conventions de documentation. Les contrôles d'architecture sont exécutés localement et dans GitHub Actions ; une violation bloque la fusion.

#### Contrôle automatique des frontières d'architecture

Le contrôle initial est implémenté sous forme du script scripts/quality/check_architecture.py, avec les outils de la bibliothèque standard Python, notamment ast. Aucune dépendance d'architecture supplémentaire n'est requise au démarrage.

Le script doit analyser les imports du package backend/src/opportunity_agent/, résoudre les imports absolus et relatifs, construire le graphe des dépendances et échouer avec un diagnostic indiquant le fichier et la règle enfreinte. Les règles obligatoires sont :

1. **domain/** ne dépend que de la bibliothèque standard et de ses propres sous-modules. Il n'importe jamais application/, un adaptateur, un framework, un ORM, un fournisseur IA ou un module de configuration.
2. **application/** peut dépendre de domain/ et de ses propres sous-modules. Il n'importe aucune implémentation concrète de api/, connectors/, ai/, integrations/, persistence/, messaging/, scheduling/ ou observability/.
3. **Les ports sont indépendants des adaptateurs.** application/ports/ ne référence aucun client, modèle ORM, SDK, transport, classe concrète ou configuration d'un fournisseur.
4. **Les adaptateurs ne se couplent pas entre eux.** api/, connectors/, ai/, integrations/, persistence/, messaging/ et scheduling/ utilisent les contrats applicatifs et leurs dépendances techniques autorisées ; aucun adaptateur ne contourne un port pour appeler directement un autre adaptateur.
5. **bootstrap/ est le point de composition autorisé.** Il peut importer les contrats et les implémentations concrètes pour construire les graphes API, worker et Scheduler. Cette exception ne s'étend pas aux cas d'utilisation, workflows, domaines ou adaptateurs.
6. **configuration/** charge et valide les paramètres ; il ne dépend pas des cas d'utilisation ou des adaptateurs et ne construit pas les clients techniques.
7. **observability/** fournit des capacités transversales sans importer les règles métier ou devenir une dépendance de domain/.
8. **Les détails de persistance restent confinés.** Les imports SQLAlchemy, sessions, mappings ORM et requêtes SQL applicatives sont confinés à persistence/ et aux migrations dédiées.
9. **Le graphe d'import de production est acyclique.** Le script détecte les cycles entre modules et paquets ; les imports sous TYPE_CHECKING et les imports conditionnels restent contrôlés. Les imports dynamiques ne sont autorisés que lorsqu'ils sont explicitement documentés et testés.
10. **Les tests ne sont pas assimilés au graphe de production.** backend/tests/ peut importer les modules nécessaires à la vérification, sans créer une dépendance de production inverse.

Les règles sont exercées par backend/tests/architecture/dependency_rules/, import_cycles/ et package_boundaries/. Le script de contrôle est appelé par scripts/quality/check_all.sh et par le workflow quality.yml. Toute exception doit être ciblée, motivée, limitée au symbole nécessaire et accompagnée d'un test ; aucune exclusion générale de répertoire n'est permise.

#### Contrôles obligatoires avant fusion

Les workflows définis en 18.21 sont obligatoires sur les pull requests et les pushes vers les branches protégées :

- **quality.yml :** installation verrouillée, Ruff lint/format, Pyright, tests unitaires, contrôle d'architecture et couverture. Les tests d'intégration PostgreSQL/RabbitMQ s'exécutent dans des services isolés.
- **security.yml :** Gitleaks, Bandit et pip-audit. Toute fuite de secret confirmée ou vulnérabilité non exceptée bloque le contrôle ; les exceptions sont documentées, datées, limitées et réexaminées.
- **container.yml :** construction de l'image multi-stage, validation de chaque configuration Compose et analyse Trivy de l'image construite. Les vulnérabilités critiques bloquent toujours ; les vulnérabilités élevées bloquent lorsqu'un correctif existe. Les vulnérabilités élevées sans correctif exigent une revue et une exception bornée ; elles ne sont pas ignorées silencieusement.

Les checks de ces trois workflows sont requis pour fusionner. Les actions GitHub sont épinglées sur des révisions immuables ; les permissions sont limitées au strict nécessaire ; les jobs exécutés sur du code de pull request provenant d'un fork ne reçoivent aucun secret. Les fournisseurs IA payants et EventLink réel sont simulés par défaut. Aucun workflow ne publie une image, ne migre une base partagée ou ne déploie en production automatiquement.

La couverture globale initiale cible au moins 85 % des lignes du package applicatif ; le domaine et les politiques métier critiques ciblent 95 % des branches relatives aux invariants et transitions. La couverture ne remplace pas les tests de reprise, d'idempotence, de concurrence, d'annulation et de sécurité.

#### Matrice complémentaire des invariants et règles bloquantes

- **Adaptateurs entrants :** api/, messaging/ et scheduling/ traduisent les protocoles HTTP, broker et calendrier vers l'application. Ils n'appellent pas directement les connecteurs, l'IA, la persistance ou les intégrations.
- **Adaptateurs sortants :** connectors/, ai/, integrations/ et persistence/ implémentent les ports applicatifs correspondants. Ils ne s'appellent pas directement entre eux ; une coordination entre capacités passe par un cas d'utilisation, un workflow ou l'Orchestrator.
- **Composition :** bootstrap/ est le seul point autorisé à importer simultanément abstractions et implémentations concrètes. Aucun autre module ne peut importer bootstrap/.
- **Configuration :** configuration/ charge et valide les paramètres, mais ne construit pas de client ni de ressource technique ; les clients sont créés dans les factories/bootstrap et injectés.
- **Transactions :** aucune transaction PostgreSQL ne reste ouverte pendant un appel HTTP, IA, broker, navigateur ou transfert de média.
- **Données :** les fixtures, logs, images et messages broker ne contiennent ni secret, ni profil utilisateur appartenant à EventLink, ni donnée personnelle non nécessaire.

Pyright est strict sur domain/ et application/ dès le premier socle ; les autres modules adoptent progressivement le mode strict selon les exclusions ciblées et justifiées. Ruff vérifie le lint et le format ; pytest exécute les tests unitaires, d'architecture, d'intégration et de contrats selon leurs marqueurs. La CI exécute uv sync --locked, les contrôles de types, la couverture, check_architecture.py, les tests requis, la validation des fichiers Compose, la construction Docker et les scanners de sécurité. Les campagnes e2e lourdes et Locust restent séparées des checks rapides.

Une violation de direction de dépendance, un cycle d'import, un import de bootstrap/ depuis un autre module, un accès SQL hors persistence/, un modèle ORM exposé dans un contrat, une migration non contrôlée, une fuite de secret ou un test d'architecture rouge bloque la fusion. Toute exception scanner doit avoir un identifiant, une justification, un périmètre et une date d'expiration ; aucun risque critique non traité ne peut être accepté comme exception permanente.

### 18.23 Audit transversal et clôture de l'étape 3

**Décision de clôture 18.23 — 14 décembre 2026 :** l'étape 3 est terminée sur le plan de la conception. Les décisions 18.1 à 18.22 sont consolidées comme référence structurelle et de conformité du dépôt. La revue ci-dessous vérifie leur cohérence et délimite ce qui relève des étapes 4 et 5.

#### Résultat de la revue de cohérence

| Point contrôlé | Référence retenue | Résultat de conception |
|---|---|---|
| Stacks racine | backend/, infrastructure/, docs/, scripts/ et .github/ | Responsabilités séparées ; aucune interface utilisateur EventLink dans ce dépôt |
| Modules Python | Dix modules applicatifs principaux, complétés par configuration/ et bootstrap/ | Les rôles API, application, domaine, connecteurs, IA, intégrations, persistance, messagerie, planification et observabilité sont nommés |
| Application | use_cases/, orchestration/, workflows/, ports/, contracts/ et errors/ | Six sous-ensembles distincts ; l'Orchestrator ne se confond ni avec les workflows, ni avec APScheduler, ni avec Dramatiq |
| Domaine | shared/, source_governance/, source_items/, opportunities/, matching/ et recommendations/ | Concepts métier distincts ; domaine sans dépendance technique |
| Ports et adaptateurs | application/ports/ et modules techniques dédiés | Les contrats sont orientés capacités ; les implémentations concrètes restent dans les adaptateurs |
| États durables | Opportunity, Source Item, Recommendation, Workflow, Task Execution et EventLink Delivery | Les états sont séparés et persistés selon leur propriétaire ; aucune source de vérité métier dans RabbitMQ ou mémoire de processus |
| Exécution | API, workers, Scheduler et processus de migration distincts | Une seule application modulaire, plusieurs rôles de processus ; pas de microservices ni de migration implicites au démarrage |
| Infrastructure | Docker/Compose, PostgreSQL, RabbitMQ et observabilité | Services privés, secrets externes, volumes persistants, ressources bornées et profils dev/test/prod |
| Qualité et sécurité | Ruff, Pyright, pytest, pip-audit, Bandit, Gitleaks, Trivy et GitHub Actions | Contrôles locaux et CI définis ; aucun déploiement automatique en production |

#### Référence de conformité

Les règles détaillées de contrôle statique, les invariants de dépendance et les checks bloquants sont définis dans la décision 18.22. Leur mise en œuvre effective et leur exécution sont réservées à l'étape 5.

#### Limites de la clôture

La revue est une validation documentaire de l'architecture et de l'organisation du dépôt. Elle ne prétend pas que les images Docker ont été construites, que Compose a été démarré, que les workflows GitHub Actions ont été exécutés, que les sauvegardes ont été restaurées ou que les seuils de ressources ont été mesurés : aucun dossier ni fichier d'implémentation n'a été créé dans cette phase.

Les éléments suivants ne constituent pas des décisions structurelles ouvertes et sont transférés aux phases d'exécution correspondantes :

- **Étape 4 :** scénarios métier complets, séquences inter-modules, contrats EventLink confirmés, transitions, erreurs, retries, idempotence, annulation, réconciliation et critères d'acceptation opérationnels.
- **Étape 5 :** création réelle des dossiers et fichiers, résolution des dépendances et uv.lock, épinglage des versions d'outils/actions/images à partir des compatibilités testées, validation des digest, construction Docker, exécution CI, migrations PostgreSQL, dimensionnement des ressources, sauvegardes/restaurations, benchmarks et tests de sécurité/performance.

Aucun dossier backend/, infrastructure/, scripts/ ou .github/ n'est créé par la clôture de l'étape 3. Le dépôt reste volontairement limité à ses artefacts de conception existants.

#### Critères de clôture atteints

- Les décisions 18.1 à 18.22 possèdent une section détaillée et une entrée au registre et au journal.
- L'arborescence racine concorde avec les décisions détaillées ; application/ comprend bien ses six sous-ensembles.
- Les responsabilités des modules, directions de dépendance, interfaces et frontières d'exécution sont explicites.
- Les configurations d'infrastructure, les scripts, la documentation, les tests et la CI sont organisés.
- Les règles de contrôle d'architecture et les checks bloquants avant fusion sont définis.
- Aucune implémentation n'a été engagée par anticipation.

**Conclusion : l'étape 3 est TERMINÉE. L'étape 4 peut commencer. L'étape 5 reste bloquée jusqu'à la validation de l'étape 4.**

## 19. Étape 4 — Scénarios et workflows métier complets

**ÉTAT : EN COURS — décision 19.1 validée le 14 décembre 2026.** Cette étape formalise les parcours de bout en bout, les interactions inter-modules, les préconditions, les contrats, les états, les branches d'erreur, les effets durables et les critères d'acceptation. Elle complète les principes métier des sections 5 et 16, les choix technologiques de l'étape 2 et l'organisation des modules de l'étape 3. Elle ne crée aucun code et ne remplace pas les tests d'exécution de l'étape 5.

### 19.1 Cycle complet de découverte communautaire

**DÉCISION VALIDÉE LE 14 DÉCEMBRE 2026.** Le cycle de découverte communautaire alimente le catalogue commun d'opportunités canoniques. Il est indépendant des profils personnels et des recommandations individualisées. Il peut être déclenché par une échéance planifiée ou par une commande applicative autorisée réutilisant le même parcours métier.

#### Objectif et périmètre

Le scénario couvre le chemin depuis l'arrivée d'une échéance de découverte jusqu'à la collecte des publications, leur traitement, leur validation, l'actualisation du catalogue et la préparation de la synchronisation avec EventLink.

Il ne couvre pas le calcul des recommandations personnalisées, l'affichage des opportunités, les notifications aux utilisateurs ni le transport HTTP concret vers EventLink. Ces responsabilités restent dans les scénarios et modules dédiés.

#### Acteurs et responsabilités

| Acteur | Responsabilité dans le scénario |
|---|---|
| APScheduler | Détecter l'arrivée d'une échéance technique et réveiller le Scheduler applicatif |
| Scheduler applicatif | Vérifier la planification, les fenêtres, limites et occurrences ; créer ou retrouver l'occurrence persistée et déclencher l'Orchestrator |
| Agent Orchestrator | Accepter ou différer le travail ; contrôler priorité, budgets, concurrence, dépendances, annulation et cycle de vie durable |
| Search Planner | Définir les catégories, zones, langues, requêtes, sources cibles et limites de la recherche |
| Source Governance | Vérifier que la source et l'opération précise sont approuvées et encore autorisées |
| Connectors | Acquérir les contenus par les méthodes autorisées et retourner des observations normalisées avec provenance |
| Ingestion et AI | Identifier, normaliser, extraire et analyser les contenus sans faire de décision métier finale |
| Matching Engine | Évaluer les liens entre Source Items et opportunités canoniques sans confondre similarité et identité |
| Opportunity Engine / Domain | Appliquer les invariants, statuts et règles déterministes de validation et de cycle de vie |
| Persistence | Conserver de manière transactionnelle les Source Items, preuves, versions, décisions, états et outbox |
| EventLink Synchronization | Préparer et suivre les événements de synchronisation, séparément du cycle métier de découverte |
| Dramatiq / RabbitMQ | Transporter les unités de travail asynchrones ; ne détiennent pas la vérité métier |

#### Préconditions

- Le cycle et son périmètre sont configurés et actifs.
- Les sources candidates disposent d'un état de gouvernance APPROVED pour la méthode et la finalité concernées.
- Les politiques opérationnelles (robots, quotas, limitations par origine, budgets et délais) sont disponibles.
- L'Orchestrator, PostgreSQL et le mécanisme durable de dispatch sont disponibles, ou le cycle est différé sans être déclaré exécuté.
- Une clé d'idempotence stable identifie l'occurrence logique ; la fenêtre temporelle ne suffit pas à elle seule comme identité métier.
- Aucun profil ou critère personnel n'est nécessaire pour la découverte communautaire.

Aucune fréquence fixe n'est imposée ici. L'hypothèse d'un cycle toutes les six heures n'est pas validée par cette décision.

#### Séquence nominale de bout en bout

1. **Déclenchement.** APScheduler signale une échéance. Le Scheduler charge la planification et vérifie qu'elle est active, arrivée à échéance et dans son périmètre autorisé.
2. **Occurrence durable.** Le Scheduler crée ou retrouve dans PostgreSQL une occurrence identifiée par une clé logique unique. Une occurrence déjà créée, terminée ou en cours n'est pas dupliquée par un redémarrage ou un déclenchement répété.
3. **Demande d'orchestration.** Le Scheduler demande à l'Agent Orchestrator de créer ou retrouver la tâche correspondante. L'Orchestrator vérifie les priorités, dépendances, limites de concurrence, budgets globaux et tâches équivalentes.
4. **Acceptation ou report.** Si les conditions sont satisfaites, l'Orchestrator accepte le travail et prépare les unités de travail. Sinon, il enregistre un report ou un refus explicite avec un motif, sans considérer le cycle comme exécuté.
5. **Planification de recherche.** Le Search Planner détermine les catégories, thèmes, zones géographiques, langues, requêtes, priorités et sources candidates. Le plan est borné par le budget et les capacités autorisées ; il ne vise pas une indexation universelle du Web.
6. **Contrôle source par source.** Avant chaque acquisition, le système vérifie la gouvernance de la source et de la méthode, l'état opérationnel, robots.txt lorsque requis, les restrictions d'accès, les limites de débit et les budgets. Une source accessible mais non approuvée n'est jamais interrogée.
7. **Collecte et parsing.** Les connecteurs acquièrent les contenus via HTTPX en priorité ; Playwright ne sert de repli que si le rendu JavaScript est réellement nécessaire et explicitement autorisé. Les parseurs spécialisés ne réalisent pas eux-mêmes le transport réseau. Les limites de taille, profondeur, durée et mémoire sont appliquées.
8. **Création des Source Items.** Chaque observation est identifiée dans le contexte de sa source, associée à son URL ou identifiant d'origine, sa provenance, sa date de collecte et ses métadonnées. L'ingestion est idempotente ; une nouvelle version de contenu est distinguée d'une répétition identique.
9. **Extraction et analyse.** Les contenus passent par la normalisation et l'extraction des champs utiles : titre, organisateur, dates, échéance, éligibilité, financement, lieu, liens et documents. Les faits extraits, inférences, informations inconnues et contradictions sont conservés séparément et rattachés à leurs preuves.
10. **Rapprochement.** Le Matching Engine recherche les opportunités canoniques candidates et évalue les preuves d'identité. Une correspondance forte peut rattacher un Source Item à une opportunité existante ; une nouvelle opportunité distincte peut être créée ; une ambiguïté reste séparée et peut déclencher une vérification complémentaire. La similarité seule ne provoque pas de fusion.
11. **Validation métier.** Les règles déterministes vérifient les champs essentiels, les preuves, la fraîcheur, les contradictions critiques, la gouvernance et les transitions autorisées. Un modèle IA peut proposer une extraction ou un rapprochement, mais ne décide pas seul de la validité, de la fusion, du rejet ou de la publication.
12. **Actualisation du catalogue.** Les changements validés sont enregistrés avec leur version, provenance, historique et motif. Les opérations sans changement métier réel ne créent pas une nouvelle version inutile. Les Source Items originaux et la filiation sont conservés selon les règles de gouvernance et de rétention.
13. **Préparation de la synchronisation.** Lorsqu'une opportunité satisfait les critères de publication, la transaction persiste l'état métier et l'événement outbox nécessaire. Le workflow de synchronisation distinct prend ensuite en charge la livraison et la réconciliation avec EventLink.
14. **Clôture du cycle.** L'Orchestrator calcule l'état final de la tâche, sa complétude et son résultat synthétique à partir des unités de travail et des résultats persistés. Il ne déduit pas une réussite complète du seul fait que certaines opportunités ont été produites.

#### Décisions métier sur les résultats

| Situation observée | Décision et effet |
|---|---|
| Source Item identique déjà ingéré | Réutiliser l'identité existante ; ne pas créer de doublon ni retraiter inutilement si le contenu utile n'a pas changé |
| Source Item modifié | Ajouter une version ou une observation selon le contrat de persistance ; réanalyser les champs concernés |
| Correspondance canonique suffisamment établie | Rattacher le Source Item à l'opportunité identifiée et réévaluer les données affectées |
| Opportunité nouvelle et distincte | Créer un nouvel identifiant canonique et appliquer le cycle de validation normal |
| Correspondance incertaine ou contradictoire | Ne pas fusionner ; conserver les dossiers séparés et demander une vérification automatique bornée |
| Champs essentiels fiables, informations facultatives absentes | Autoriser la publication si les critères minimaux sont remplis ; signaler les champs inconnus sans les inventer |
| Contradiction critique non résolue | Maintenir REVIEW_REQUIRED ; ne pas transmettre comme opportunité publiable |
| Contenu clairement invalide ou hors périmètre | Rejeter selon une règle explicite, avec motif et provenance de la décision |
| Source non approuvée ou permission révoquée | Bloquer l'acquisition concernée ; examiner séparément les contenus déjà collectés selon la politique de conservation |
| Aucune corroboration supplémentaire | Ne pas interpréter l'absence de réponse comme une preuve de fausseté ; une source unique de qualité suffisante peut justifier la publication |

#### Gestion des résultats partiels, des erreurs et de l'annulation

| Incident ou condition | Comportement requis |
|---|---|
| Une source est temporairement indisponible | Circuit breaker et reprises bornées ; les autres sources indépendantes peuvent continuer si budgets et pertinence le permettent |
| Source définitivement inaccessible ou authentification requise | Ne pas contourner ; marquer la source en état opérationnel adapté et terminer le cycle en partiel si utile |
| Source non autorisée, robots interdit ou accès révoqué | Bloquer toute nouvelle collecte dans le périmètre concerné ; aucune bascule vers Playwright ou une autre méthode pour contourner le refus |
| Contenu mal formé ou suspect | Isoler le contenu ; erreur explicite ou quarantaine ; ne pas écraser une donnée antérieure vérifiée |
| Parsing partiel | Conserver le résultat comme partiel avec les erreurs et champs non interprétables ; n'en déduire aucun fait manquant |
| Fournisseur IA temporairement indisponible | Reprise bornée si le budget le permet ; sinon conserver l'élément en attente ou partiel sans inventer de résultat |
| Quota, budget ou limite de concurrence atteint | Ne lancer aucune requête excédentaire ; arrêter ou différer le travail concerné ; préserver les résultats valides déjà obtenus |
| Contradiction métier ou preuve insuffisante | Placer ou maintenir l'opportunité en REVIEW_REQUIRED et planifier une vérification ciblée bornée si elle peut apporter une preuve utile |
| PostgreSQL indisponible | Ne pas prétendre qu'un effet durable a eu lieu ; ne pas acquitter une unité de travail avant la persistance requise ; reprise après retour du service |
| RabbitMQ ou dispatch indisponible | Garder l'intention de travail durable en outbox ; republier de façon idempotente après rétablissement |
| Message ou tâche redélivré | Vérifier l'identifiant, la clé d'idempotence et l'état persistant avant d'appliquer un effet ; aucune duplication de Source Item ou de transition |
| Annulation du cycle | Bloquer les nouvelles unités de travail et demander l'annulation des enfants annulables ; conserver les effets métier déjà validés et empêcher la livraison personnalisée ou finale interdite |
| Crash ou redémarrage | Reprendre depuis l'état durable connu ; réconcilier outbox, tâches et résultats avant de redémarrer une étape ; ne pas repartir de zéro si des effets ont déjà été confirmés |

Une réponse partielle peut contenir des résultats validés, mais elle doit exposer les catégories de sources non consultées ou les limites qui empêchent de qualifier le cycle de complet lorsque ces éléments sont connus et utiles. Les candidats non validés ne sont jamais présentés comme des opportunités confirmées.

#### États et données de sortie

Les dimensions suivantes restent distinctes :

| Dimension | Exemples de valeurs ou de résultats | Propriétaire |
|---|---|---|
| État de la tâche | ACCEPTED, QUEUED, RUNNING, WAITING, SUCCEEDED, PARTIALLY_SUCCEEDED, FAILED, CANCELLED, EXPIRED | Agent Orchestrator |
| Complétude | COMPLETE, PARTIAL, UNKNOWN ; une tâche PARTIALLY_SUCCEEDED peut porter un résultat PARTIAL | Résultat du workflow |
| État de validation | CANDIDATE, REVIEW_REQUIRED, PUBLISHABLE, REJECTED ou états de validation explicitement définis | Opportunity Engine / Domain |
| État d'opportunité | Cycle de vie métier canonique | Domain / Opportunity Engine |
| État de Source Item | Identité, version, traitement et rattachement de la publication | Source Items / Persistence |
| État de livraison | PENDING, SENT/DELIVERED, CONFIRMED, RETRY_PENDING, REJECTED ou QUARANTINED selon le contrat | EventLink Synchronization |
| État d'exécution d'une unité | Tentative, délai, erreur, reprise et acquittement | Dramatiq / Task Execution |

Le résultat de cycle contient au minimum l'identifiant de l'occurrence et de la tâche, l'identifiant de tentative, la période ou portée explorée, le plan exécuté, les sources tentées et leurs résultats, les limites atteintes, les Source Items nouveaux ou mis à jour, les rapprochements effectués, les opportunités créées ou actualisées, les dossiers en attente, les rejets et la complétude.

Les réponses et journaux n'embarquent pas inutilement les contenus complets, secrets, clés d'accès ou données personnelles. Les preuves et références sont conservées selon les règles de minimisation et de rétention.

#### Transactions, idempotence et effets durables

- L'occurrence de planification est créée ou retrouvée sous contrainte d'unicité dans PostgreSQL.
- Une commande reçue plusieurs fois avec la même identité logique retourne ou reprend l'exécution existante au lieu de créer un cycle parallèle.
- L'ingestion d'un Source Item utilise une identité contextualisée par la source et une version/contenu permettant de distinguer répétition et modification.
- Les créations, rattachements, transitions et versions canoniques vérifient leurs préconditions et contraintes d'unicité au niveau transactionnel.
- Les transactions PostgreSQL restent courtes ; aucune transaction n'est ouverte durant une collecte réseau, un appel IA ou une attente RabbitMQ.
- L'intention de dispatch et l'événement de synchronisation sont persistés dans l'outbox dans la même frontière transactionnelle que l'état qu'ils rendent publiable.
- Toute livraison externe incertaine est vérifiée ou réconciliée avant une nouvelle émission logique ; les répétitions conservent la même identité d'événement.
- Les clés d'idempotence de la tâche, de l'ingestion, de la transition métier et de l'événement externe restent distinctes parce qu'elles protègent des effets différents.

#### Critères d'acceptation

Le scénario est accepté lorsque les tests de conception et, ultérieurement, les tests d'exécution démontrent que :

1. une échéance répétée ou un redémarrage du Scheduler ne crée pas deux occurrences métier ;
2. une occurrence acceptée ne déclenche pas plusieurs tâches logiques équivalentes ;
3. aucune source non approuvée ou méthode interdite n'est interrogée ;
4. une permission révoquée bloque les acquisitions futures et les replis de méthode ;
5. les connecteurs retournent des observations et des preuves, sans décider de la validité métier ;
6. les Source Items restent distincts des opportunités canoniques ;
7. une identité forte est nécessaire pour rattacher automatiquement et une ambiguïté conserve les dossiers séparés ;
8. une analyse IA ne peut pas autoriser seule une fusion, un rejet ou une publication ;
9. chaque information publiée est traçable jusqu'à une ou plusieurs preuves et sa provenance ;
10. les informations inconnues ou contradictoires ne sont jamais complétées par invention ;
11. les résultats partiels et les motifs d'incomplétude sont conservés et exposés explicitement ;
12. la redélivrance d'une tâche ne duplique ni les publications, ni les transitions, ni les événements ;
13. une annulation bloque les nouveaux effets non autorisés mais ne détruit pas les effets métier validés ;
14. l'indisponibilité d'EventLink ne fait pas perdre les changements du catalogue ni l'intention de synchronisation ;
15. les états de tâche, complétude, validation, opportunité, Source Item et livraison peuvent évoluer indépendamment sans contradiction.

#### Limites et décisions reportées

Cette décision fixe le parcours métier de référence, pas les signatures exactes des méthodes, les champs complets des DTO, les schémas PostgreSQL, les endpoints, les en-têtes, les formats de signature, les délais HTTP, les nombres de reprises, les quotas, les budgets chiffrés ou les fréquences de planification. Ces contrats et paramètres seront définis dans les décisions de l'étape 4 concernées puis vérifiés à l'étape 5.

Aucun code, dossier d'implémentation, migration ou fichier de configuration n'est créé par cette décision. La découverte communautaire est un scénario distinct de la recherche personnalisée, du calcul de recommandations et de la synchronisation technique avec EventLink.

### 19.2 Traitement des publications et constitution des opportunités canoniques

**DÉCISION VALIDÉE LE 14 DÉCEMBRE 2026.** Le scénario définit comment une publication collectée (Source Item) est identifiée, analysée, rapprochée d'autres publications, puis rattachée à une opportunité canonique existante ou utilisée pour en créer une nouvelle. Il sépare strictement l'identité d'une publication, l'identité de l'opportunité réelle, l'évaluation des preuves et le statut de cycle de vie de l'opportunité.

#### Objectif et périmètre

Le traitement prend en entrée un ou plusieurs Source Items issus de 19.1 ou d'une autre collecte autorisée. Il produit des observations et assertions structurées, des décisions de rapprochement, des rattachements traçables et, lorsque les critères sont satisfaits, une opportunité canonique créée ou actualisée.

Ce scénario couvre :
- la déduplication technique et l'identité contextualisée d'un Source Item ;
- la gestion des nouvelles versions d'une même publication ;
- la normalisation et l'extraction des champs avec preuves ;
- la génération et l'évaluation des candidats de rapprochement ;
- la décision de rattachement, de création ou de maintien séparé ;
- la consolidation des informations par champ ;
- la vérification déterministe et la transition autorisée du cycle de vie ;
- la persistance, l'audit, l'idempotence et la correction.

Il ne confond pas ce parcours avec le calcul de pertinence personnalisée, la génération de recommandations, la livraison à EventLink ou le transport des messages. Une correction d'une fusion erronée suit en outre les exigences renforcées de REV-08 (section 16.11).

#### Concepts et identités à préserver

| Concept | Identité et responsabilité | Ce qu'il ne représente pas |
|---|---|---|
| Source Item | Publication collectée et identifiée dans le contexte d'une source ; conserve son identité, ses versions, sa provenance et ses preuves | L'opportunité réelle décrite par cette publication |
| Source Observation / Fetch | Occurrence d'acquisition d'un contenu auprès d'une source à une date donnée, avec résultat et métadonnées de transport | Une nouvelle publication lorsque le contenu et l'identité n'ont pas changé |
| Extracted Assertion | Valeur candidate associée à un champ, à une preuve localisable, à un Source Item et à une version d'analyse | Une vérité métier validée par la seule sortie IA |
| Match Candidate | Relation candidate entre un Source Item, un groupe de Source Items ou une opportunité canonique | Une fusion ou un rattachement déjà décidé |
| Canonical Opportunity | Représentation stable de l'opportunité réelle, avec cycle de vie, versions, assertions retenues et Source Items associés | Une page, un post ou un document source isolé |
| Validation Assessment | Évaluation des preuves, de la complétude, des contradictions et des champs essentiels | Le statut du cycle de vie de l'opportunité |
| Match Decision | Décision explicite de rattachement, de création, de maintien séparé ou de blocage | Un score de similarité brut ou une réponse non contrôlée du LLM |

L'identifiant externe d'une publication n'est interprété que dans le contexte de sa source. Une même valeur d'ID, d'UID ou d'URL sur deux sources différentes ne constitue pas automatiquement la même identité. Les identifiants internes restent stables ; les URL canoniques et empreintes de contenu sont des signaux complémentaires, pas des clés universelles infaillibles.

#### Acteurs et responsabilités

| Acteur | Responsabilité |
|---|---|
| Ingestion Engine | Vérifier l'identité du Source Item, détecter répétitions et changements, normaliser le contenu et préserver la provenance |
| AI Analyzer / Document Extractor | Proposer la classification et les assertions structurées, avec preuves localisables, incertitudes et version d'analyse |
| Validation Engine | Contrôler la qualité des valeurs, la cohérence, les preuves, les contradictions et les champs critiques |
| Matching / Deduplication Engine | Générer les candidats, appliquer les signaux et contraintes de rapprochement, produire une décision explicable |
| Opportunity Engine / Domain | Créer ou actualiser l'opportunité canonique, faire respecter les invariants et appliquer les transitions de cycle de vie permises |
| Persistence | Conserver Source Items, observations, assertions, liens, décisions, versions, événements et historique de correction |
| Agent Orchestrator | Superviser les unités de traitement, dépendances, budgets, reprises et résultats partiels |
| EventLink Synchronization | Recevoir les événements de publication ou de mise à jour issus du catalogue ; ne décide pas du rapprochement ni de la validation métier |

#### Séquence nominale de bout en bout

1. **Réception et précontrôles.** Le workflow reçoit une référence à un Source Item ou un résultat d'ingestion. Il vérifie que la source, la méthode d'acquisition et la finalité étaient autorisées au moment de la collecte, et que les contenus peuvent encore être traités et conservés selon la gouvernance connue.
2. **Résolution de l'identité du Source Item.** Le système recherche l'identité dans le contexte de la source : identifiant externe stable si disponible, URL canonique contrôlée et autres métadonnées fiables. Les empreintes exactes ou quasi exactes aident à retrouver des répétitions, mais ne fusionnent pas des publications de sources différentes sans analyse.
3. **Déduplication technique.** Si la même publication et le même contenu utile ont déjà été ingérés, le système enregistre l'observation de collecte si nécessaire et évite de recréer le Source Item ou de relancer l'extraction et l'analyse sans raison. Si le contenu pertinent a changé, il conserve l'identité de la publication et enregistre une nouvelle version/observation selon le modèle de persistance. Un changement de URL ou d'identifiant externe n'est pas traité comme une identité équivalente sans preuve de continuité.
4. **Normalisation.** Le contenu est nettoyé et converti en représentation commune sans supprimer les références nécessaires à la preuve. Les champs d'origine, encodages, langue, date de collecte, URL, références documentaires et limites de parsing sont conservés. Le contenu externe est toujours traité comme non fiable.
5. **Extraction structurée.** L'AI Analyzer ou un extracteur adapté propose les champs pertinents : titre, catégorie, organisateur, édition, description, public, éligibilité, lieu, format, financement, coûts, dates, échéances, modalités de candidature, liens et documents. Chaque assertion doit référencer un Source Item, une version et un repère de preuve consultable.
6. **Qualification de chaque assertion.** Chaque champ extrait distingue au minimum les types déjà établis : EXPLICIT, INFERRED, MISSING ou CONFLICTING. La valeur normalisée, l'extrait ou repère, la provenance, le temps de collecte, la version d'analyse et le niveau de confiance sont conservés. Une confiance du modèle est un signal de triage, jamais une preuve de vérité.
7. **Validation de contenu.** Le Validation Engine contrôle les formats, dates possibles, cohérences internes, liens, champs critiques, contradictions et niveau de preuve. Les données incertaines, manquantes ou contradictoires demeurent explicites ; aucun champ n'est complété par supposition.
8. **Génération des candidats de rapprochement.** Le système utilise d'abord les indices d'identité forts et les contraintes existantes, puis des recherches de candidats à partir d'attributs structurés et de similarités textuelles. PostgreSQL/pg_trgm sert à retrouver des candidats pertinents ; son score ne constitue pas une décision de fusion. Les contrôles tiennent compte notamment du titre, organisateur, catégorie, dates, lieu, identifiants officiels, édition, modalités et liens.
9. **Évaluation du rapprochement.** Le Matching Engine confronte les signaux positifs, les différences significatives, les preuves indépendantes et les contraintes négatives. Il distingue l'identité d'une opportunité de la simple proximité de thème, d'organisateur ou de formulation. Une proposition IA peut aider à comparer mais ne détient aucune autorité finale.
10. **Décision de résolution.** Le résultat explicite est l'un des suivants : SAME_OPPORTUNITY (rattachement démontré à une opportunité), DISTINCT_OPPORTUNITY (nouvelle opportunité suffisamment distincte), UNCERTAIN_MATCH (ambiguïté qui interdit la fusion automatique) ou CANNOT_LINK (contrainte établie de séparation pour le périmètre concerné). Ces libellés sont des résultats de décision ; ils ne créent pas un nouvel état de cycle de vie canonique.
11. **Création ou rattachement.** Pour DISTINCT_OPPORTUNITY, l'Opportunity Engine crée une nouvelle identité canonique et associe les Source Items qui l'étayent. Pour SAME_OPPORTUNITY, il ajoute le lien de provenance et réévalue les assertions affectées sans effacer les anciennes. Pour UNCERTAIN_MATCH, il conserve les groupes distincts et peut programmer une vérification automatique ciblée, bornée et traçable.
12. **Consolidation par champ.** L'Opportunity Engine détermine la valeur retenue pour chaque champ à partir des assertions disponibles et de la politique de preuve. Il tient compte de l'autorité de la source, de la portée, de la fraîcheur, de l'indépendance, de la précision et de l'existence de preuves contraires. La règle varie selon le champ : une mise à jour officielle de date limite peut prévaloir pour cette date sans devenir automatiquement meilleure pour tous les autres champs.
13. **Validation finale et cycle de vie.** L'assessment de preuves et de complétude reste distinct du cycle de vie canonique. Selon les critères déjà approuvés, l'opportunité demeure CANDIDATE, passe à REVIEW_REQUIRED, devient PUBLISHABLE ou est REJECTED. Une publication précédemment ACTIVE peut exiger une nouvelle validation après une modification critique ; les règles de transition de la section 9 restent applicables.
14. **Persistance versionnée.** Le système enregistre dans une transaction courte la décision, les assertions retenues, les liens Source Item, les changements canoniques, la version et l'événement métier/outbox nécessaire. Les changements significatifs créent une nouvelle version ; une répétition sans changement ne crée pas de version inutile.
15. **Suite du parcours.** Si une opportunité atteint ou conserve un état qui nécessite une publication ou mise à jour vers EventLink, le workflow distinct de synchronisation traite l'événement durable. Les recommandations affectées sont recalculées par leur propre parcours ; elles ne sont pas mélangées au traitement de publication.

#### Règles de déduplication et de version des publications

- Une identité de Source Item est contextualisée par la source. Les identifiants externes sont conservés tels que reçus et ne deviennent pas seuls des identifiants globaux.
- L'URL canonique doit être normalisée de façon prudente : les paramètres manifestement liés au suivi peuvent être écartés uniquement lorsque cette transformation est sûre ; les paramètres pouvant changer la ressource, l'édition, la langue ou le contenu sont préservés.
- Une empreinte de contenu sert à repérer les répétitions et changements, mais les contenus tronqués, rendus différemment ou modifiés par la source peuvent produire des empreintes différentes sans représenter une nouvelle publication.
- Une nouvelle récupération du même contenu peut créer une observation de collecte/audit sans créer une nouvelle version métier du Source Item.
- Une modification du contenu significatif crée une nouvelle version de la publication et déclenche une réanalyse ciblée. Les modifications purement techniques du HTML ou de l'ordre des éléments ne doivent pas créer automatiquement une version métier si le contenu utile demeure équivalent.
- Une URL redirigée, une migration de site, un nouvel identifiant externe ou une republication ne sont rapprochés du Source Item existant que si la continuité est étayée.
- Le retrait d'une publication d'un flux ou l'absence d'une URL lors d'une collecte ultérieure ne prouve pas, à lui seul, l'annulation ou la suppression de l'opportunité.

#### Règles de matching et de distinction des éditions

- Les correspondances fortes d'identifiants officiels, références de programme, liens canoniques fiables et autres attributs spécifiques peuvent fortement étayer SAME_OPPORTUNITY, sous réserve de vérifier le contexte et l'édition.
- La similarité de titre, de résumé, de catégorie ou d'organisateur sert à rechercher des candidats ; aucun de ces signaux pris isolément ne suffit à provoquer une fusion.
- Des événements récurrents, cohortes annuelles, nouvelles sessions, appels à candidatures successifs, programmes reconduits et bourses d'un même organisme peuvent être des opportunités distinctes. Les dates, numéros d'édition, périodes d'éligibilité, formulaires, conditions et budgets doivent être comparés.
- Les contradictions majeures d'organisateur, de bénéficiaire, d'identifiant officiel, de période ou de nature de programme sont des signaux négatifs à analyser explicitement.
- Une contrainte CANNOT_LINK établie après une séparation ou une preuve de distinction est conservée, motivée, versionnée et limitée aux entités/groupes concernés. Elle est prise en compte avant toute nouvelle proposition de rapprochement.
- Si les signaux restent ambigus, les groupes restent distincts ; le système ne crée pas un lien définitif afin d'obtenir artificiellement un catalogue plus petit.
- Aucun seuil de score universel n'est fixé dans cette décision. Les seuils éventuels seront calibrés par catégorie et évalués sur un jeu de cas annotés avant leur activation.

#### Consolidation et résolution des contradictions

Chaque valeur canonique est traçable vers les assertions et preuves qui la soutiennent. La politique de consolidation doit notamment :

1. comparer autorité, fraîcheur, indépendance, précision et portée de la preuve ;
2. interpréter la date de publication, la date d'événement, la date limite et la date de collecte comme des notions distinctes ;
3. préserver les valeurs antérieures et leur source lors d'une correction ;
4. tenir compte du fait qu'une source peut être officielle pour un organisateur mais non pour un autre ;
5. éviter qu'une information plus récente, mais non officielle ou hors périmètre, écrase une preuve de meilleure qualité ;
6. permettre qu'une nouvelle preuve actualise un champ sans invalider les champs indépendants ;
7. conserver l'ensemble des assertions contradictoires, la résolution choisie et son motif ;
8. maintenir CONFLICTING ou REVIEW_REQUIRED pour les champs critiques lorsque la contradiction ne peut pas être résolue avec les règles disponibles.

Une source unique, officielle, pertinente, suffisamment récente et complète pour les champs essentiels peut être suffisante ; le nombre de sources ne constitue pas une règle mécanique de publication. Inversement, plusieurs copies du même communiqué ne constituent pas plusieurs preuves indépendantes.

#### Séparation des états

Les états et assessments ci-dessous ne sont pas interchangeables :

| Dimension | Valeurs/concepts de référence | Sens |
|---|---|---|
| État d'ingestion du Source Item | États techniques définis par le pipeline d'ingestion | Acquisition, parsing et disponibilité du contenu |
| Version du Source Item | Révision de la publication/du contenu significatif | Historique d'une même publication source |
| Type d'assertion | EXPLICIT, INFERRED, MISSING, CONFLICTING | Nature de la valeur extraite pour un champ |
| Assessment de preuve | VERIFIED, PARTIALLY_VERIFIED, CONFLICTING, REVIEW_REQUIRED selon la section 5.11 | Qualité et complétude des éléments disponibles |
| Décision de matching | SAME_OPPORTUNITY, DISTINCT_OPPORTUNITY, UNCERTAIN_MATCH, CANNOT_LINK | Résultat du rapprochement, sans être un statut de tâche |
| Cycle de vie canonique | CANDIDATE, REVIEW_REQUIRED, PUBLISHABLE, ACTIVE, EXPIRED, CANCELLED, REJECTED, ARCHIVED | État métier de l'opportunité, selon la section 9 |
| État de tâche | Cycle de vie durable défini par l'Agent Orchestrator | État de l'exécution, indépendant du statut canonique |
| État de synchronisation | PENDING, DELIVERED, CONFIRMED, FAILED ou états détaillés du contrat REV-03 | Livraison et confirmation par EventLink |

L'assessment VERIFIED ne signifie pas à lui seul que l'opportunité est PUBLISHABLE ou ACTIVE : les critères de périmètre, de cycle de vie, d'autorisation et de publication doivent également être satisfaits. De même, un échec de synchronisation ne modifie pas automatiquement le statut métier canonique.

#### Gestion des cas non nominaux

| Cas | Comportement requis |
|---|---|
| Publication déjà connue, contenu identique | Enregistrer l'observation si nécessaire, réutiliser le Source Item et éviter le retraitement coûteux |
| Publication connue, contenu utile modifié | Versionner le Source Item, réanalyser les éléments affectés et conserver l'historique |
| Identifiant externe absent ou instable | Utiliser les signaux d'identité disponibles avec prudence ; ne pas inventer un identifiant source |
| URL inaccessible, parsing incomplet ou document invalide | Conserver l'erreur et le niveau de complétude ; ne pas effacer les informations déjà vérifiées |
| LLM indisponible ou réponse invalide | Reprise bornée ou maintien en attente ; aucune assertion non validée n'est ajoutée comme fait |
| Deux éditions ressemblantes | Les conserver distinctes tant que l'identité de l'édition n'est pas établie |
| Rapprochement incertain | Conserver les groupes distincts et lancer une recherche complémentaire seulement si utile et autorisée |
| CANNOT_LINK existant | Bloquer le rattachement automatique visé et préserver la justification de la contrainte |
| Preuves crédibles contradictoires | Conserver chaque assertion ; marquer le champ et/ou dossier comme contradictoire ; bloquer la transition de publication si un champ critique est concerné |
| Preuve officielle plus récente | Réévaluer le champ concerné ; actualiser la valeur uniquement si portée et authenticité pertinentes sont établies |
| Fusion erronée détectée après décision | Geler les effets susceptibles de propager l'identité contestée et utiliser le parcours compensable REV-08 |
| Source dont l'autorisation est révoquée | Bloquer les nouveaux traitements dans le périmètre concerné et appliquer séparément les règles de conservation/effacement aux données déjà détenues |
| Échec PostgreSQL avant commit | Aucun effet métier n'est déclaré acquis ; reprendre à partir de l'état durable précédent |
| Redélivrance ou concurrence sur le même Source Item | Contraintes d'unicité, contrôle de version et transition atomique ; une seule mutation logique est appliquée |
| EventLink indisponible | Garder la version canonique et l'événement de synchronisation en attente ; ne pas annuler la consolidation locale validée |

#### Transactions, idempotence et audit

- L'identification, la création/version d'un Source Item et les observations sont protégées par des contraintes d'unicité compatibles avec l'identité contextualisée.
- Les décisions de matching ont leur propre identité et version ; la répétition du même traitement ne crée pas une succession de décisions contradictoires identiques.
- Un rattachement vérifie atomiquement les préconditions, les contraintes CANNOT_LINK et la version canonique observée ; les conflits concurrents déclenchent une réévaluation, pas un écrasement aveugle.
- La consolidation et le changement de version canonique sont transactionnels et vérifient que les assertions utilisées sont toujours applicables.
- Les transactions PostgreSQL sont courtes ; aucune transaction ne reste ouverte pendant un parsing externe, un appel IA ou une recherche distante.
- Les événements métier et intentions de synchronisation sont écrits dans l'outbox en cohérence avec la mutation canonique qui les justifie.
- Les décisions de matching, changements d'affectation, assertions retenues, preuves, corrections et versions gardent leurs liens de filiation.
- Les traitements répétés sont idempotents au niveau des effets ; ils peuvent ajouter une observation d'exécution distincte sans dupliquer le Source Item ou la version métier.
- Les journaux techniques appliquent la minimisation ; les preuves conservées respectent la gouvernance et les règles de rétention/effacement de REV-06.

#### Critères d'acceptation

Le scénario est accepté lorsque les tests démontrent que :

1. une même publication réingérée ne crée pas de Source Item en double ;
2. un identifiant externe identique sur deux sources ne provoque pas une fusion automatique ;
3. une modification du contenu utile crée une nouvelle version de la même publication lorsque la continuité d'identité est établie ;
4. une observation identique n'entraîne pas de nouvelle version métier sans changement significatif ;
5. chaque assertion de champ renvoie vers une preuve et une provenance consultables ;
6. EXPLICIT, INFERRED, MISSING et CONFLICTING restent distingués ;
7. la confiance du modèle n'est jamais traitée comme une preuve autonome ;
8. les candidats de rapprochement sont distincts des décisions finales ;
9. deux éditions ou cohortes différentes ne sont pas fusionnées sur la seule base d'un titre ou organisateur commun ;
10. une contrainte CANNOT_LINK empêche le rattachement interdit tant qu'elle n'a pas été réévaluée explicitement ;
11. une contradiction critique bloque la publication tant qu'elle n'est pas résolue ;
12. une source officielle plus récente peut corriger un champ sans effacer l'ancienne assertion ni altérer les champs indépendants ;
13. le statut de preuve, la décision de matching et le cycle de vie canonique restent distincts ;
14. un échec ou une redélivrance ne crée pas de doublon ni de changement canonique injustifié ;
15. une correction de fusion respecte REV-08, conserve la filiation et permet la réconciliation EventLink ;
16. l'indisponibilité d'EventLink ne perd ni la mutation canonique ni l'intention durable de synchronisation.

#### Limites et décisions reportées

Cette décision ne fixe pas de seuil universel de similarité, de score de confiance ou de priorité des preuves. Ces paramètres doivent être évalués par champ et catégorie sur des exemples représentatifs, avec mesure des faux rapprochements et des rapprochements manqués. Elle ne fige pas non plus les signatures de ports, les schémas SQL, le format des assertions ou les structures exactes des contrats d'événements ; ceux-ci seront dérivés des scénarios et vérifiés à l'étape 5.

Aucune donnée collectée réelle, aucun schéma de base et aucun code n'est créé par cette décision. Les contenus sources restent des données non fiables et les opportunités canoniques conservent une identité et un cycle de vie propres.

## Règle de maintenance du document

À chaque décision, modification de périmètre, ajout de source, choix technique ou changement d'architecture :

1. mettre à jour la section concernée ;
2. préciser si la décision est proposée, validée ou abandonnée ;
3. ajouter une entrée au journal des décisions ;
4. mettre à jour l'état des jalons ;
5. ne pas présenter une hypothèse comme une décision validée.

- **Validation du broker — RabbitMQ :** l’utilisateur valide RabbitMQ comme broker de Dramatiq. Il transporte les messages vers les workers ; PostgreSQL conserve l'état métier. Les files durables, messages persistants, confirmations, acquittements, reprises et mécanisme outbox/inbox restent à configurer et tester.
- **Validation du mécanisme de planification — APScheduler :** l’utilisateur valide APScheduler pour déclencher les échéances du Scheduler applicatif. Les occurrences et règles métier restent gérées par le Scheduler et PostgreSQL ; un seul processus APScheduler sera actif au départ. Version exacte, job store, verrouillage, rattrapage et paramètres temporels restent à fixer et tester.
- **Validation de l'ORM et des migrations — SQLAlchemy et Alembic :** l'utilisateur valide SQLAlchemy comme couche d'accès aux données PostgreSQL et Alembic pour versionner les migrations du schéma. Les modèles ORM restent distincts des schémas API. Versions, pilotes, style de mapping, sessions/transactions et procédure contrôlée de migration/rollback restent à préciser et tester.
- **Validation du pilote PostgreSQL — Psycopg 3 :** l'utilisateur valide Psycopg 3 comme pilote Python/DB-API de PostgreSQL, avec prise en charge des modes synchrone et asynchrone. La variante d'installation, les versions compatibles, le mode d'accès par composant et le dimensionnement des pools restent à préciser et tester.
- **Validation de la recherche textuelle du catalogue — PostgreSQL :** l'utilisateur valide PostgreSQL Full Text Search avec index GIN, `pg_trgm`, `unaccent` et filtres relationnels SQL comme moteur initial du catalogue. Aucun moteur externe n'est retenu à ce stade ; la configuration linguistique, les pondérations, seuils et tests de pertinence restent à définir. PostgreSQL demeure la source de vérité si un index spécialisé devait être ajouté ultérieurement.
- **Validation de la recherche vectorielle — pgvector :** l'utilisateur valide l'extension `pgvector` dans PostgreSQL pour stocker les embeddings et exécuter la recherche par similarité du futur RAG. Le modèle d'embeddings, les dimensions, la métrique, les index (HNSW/IVFFlat), la stratégie hybride et les tests restent à définir ; Qdrant/Weaviate ne sont pas retenus à ce stade.
- **Validation du modèle d'embeddings — Qwen3-Embedding-0.6B :** l'utilisateur valide ce modèle comme point de départ, exécuté dans l'environnement contrôlé par le projet, avec une dimension initiale de 1 024. La révision exacte, la licence de l'artefact, les ressources, le prétraitement et la qualité multilingue restent à vérifier ; le modèle génératif demeure distinct et non choisi.
- **Validation de la stratégie initiale de chunking du RAG :** l'utilisateur valide le découpage structurel prioritaire, avec une cible initiale de 500 tokens, un seuil souple de 600, un plafond de 700 et un chevauchement de 50 uniquement lors de la subdivision d'un bloc trop long. Les variantes 300/30, 500/50 et 800/80 restent à comparer sur corpus ; 800 tokens demeure un candidat expérimental hors plafond, non une configuration active. La provenance, la hiérarchie et les métadonnées des segments doivent être conservées.
- **Validation de la fusion hybride — Reciprocal Rank Fusion (RRF) :** l'utilisateur valide la fusion des classements Full Text Search et pgvector par RRF, sans addition directe des scores bruts. Paramètres initiaux à évaluer : 30 candidats par voie et `k = 60`, sans pondération initiale. Les permissions et filtres sont appliqués avant fusion ; déduplication par `chunk_id`, regroupement documentaire et sélection sous budget de contexte. Un Cross-Encoder reste une option ultérieure non retenue au départ.
- **Validation du modèle génératif et de la réponse RAG — Qwen4-35B-A3B via QwenCloud :** choix initial validé derrière une interface interchangeable. Réponses fondées sur les preuves récupérées, abstention si insuffisant, citations vérifiées côté serveur, contradictions explicitement signalées, JSON validé par Pydantic. Support JSON Schema strict pour ce modèle à tester ; minimisation des données, `store=false` si Responses API, vérification contractuelle/privacy, budgets et protection contre les injections avant production.
- **Validation de la bibliothèque d'intégration IA — LiteLLM Python SDK :** l'utilisateur valide l'utilisation du SDK directement dans l'application, sans déployer LiteLLM Proxy. L'interface interne reste la frontière métier ; le premier adaptateur cible QwenCloud/Qwen4-35B-A3B. Compatibilité Chat Completions, région, sorties JSON, limites/erreurs, confidentialité/rétention et version du SDK restent à tester. Un appel direct encapsulé reste préférable à toute perte de garantie si une fonction requise n'est pas couverte par LiteLLM.
- **Validation de l'extraction documentaire — Docling et Trafilatura :** l'utilisateur valide Docling pour les fichiers documentaires et Trafilatura pour le contenu principal des pages HTML déjà récupérées par les connecteurs. Un contrat commun `ExtractedDocument` conserve structure, provenance et métadonnées. Versions, formats effectivement supportés, OCR, langues, ressources, qualité et licences restent à tester ; la collecte Web et les permissions ne sont pas déléguées à Trafilatura.
- **Validation du moteur OCR — Tesseract CLI :** utiliser Tesseract via le binaire système appelé par Docling seulement lorsqu’une couche textuelle exploitable est absente ; installer et vérifier les données fra et eng ; osd reste facultatif ; exécuter dans les workers avec limites et purge des temporaires ; garder RapidOCR comme candidat de comparaison non activé ; vérifier versions, licences et qualité sur corpus avant production.
- **Validation de l’instrumentation du traçage distribué — OpenTelemetry :** utiliser l’API et le SDK OpenTelemetry Python ; propagation W3C Trace Context et W3C Baggage ; instrumentations FastAPI, SQLAlchemy et HTTPX ; spans et propagation explicites aux frontières Dramatiq/RabbitMQ, reprises et appels IA ; traces worker indépendantes reliées par span links ; corrélation avec les logs JSON. Le pipeline initial retenu par les décisions ultérieures est OTLP vers OpenTelemetry Collector (tail_sampling), puis Jaeger v2/Badger. Versions, exporters, configuration, ressources et tests restent à verrouiller à l’étape 3.
- **Validation du protocole d’export — OTLP :** OTLP est le protocole standard d’export, en priorité pour les traces ; métriques et logs possibles selon l’architecture. Le pipeline initial est précisé par les décisions ultérieures : OpenTelemetry Collector applique le tail sampling puis exporte vers Jaeger v2/Badger. Le transport gRPC ou HTTP/Protobuf, les exporters, endpoints, sécurité et limites opérationnelles sont à définir et tester à l’étape 3.
- **Validation de la collecte et du routage des traces — OpenTelemetry Collector :** le Collector est obligatoire dès le socle initial pour exécuter le processeur tail_sampling avant l’export des traces retenues vers Jaeger v2/Badger. La distribution doit inclure ce processeur ; mode agent/gateway, routage cohérent par trace_id, nombre d’instances, disponibilité, buffers, limites mémoire, délais/reprises et sécurité seront définis et testés à l’étape 3. Aucun prompt, contenu documentaire, secret ou donnée personnelle ne doit être propagé.
- **Validation du backend initial de traces — Jaeger v2 et Badger :** Jaeger v2 est retenu en mode all-in-one avec Badger embarqué, sur un volume Docker persistant ; il reçoit les seules traces retenues par OpenTelemetry Collector. Cette base locale permet de conserver les traces après redémarrage mais demeure mono-nœud et ne convient qu’à des volumes modestes ; elle n’est pas considérée comme une solution distribuée/HA. La version exacte, l’image, la configuration YAML, le chemin de données, la rétention, les sauvegardes et tests de restauration, les limites disque, l’exposition sécurisée de l’interface et les seuils de migration vers un stockage distribué seront définis et testés à l’étape 3. Les détails de la configuration sont soumis à la documentation officielle Jaeger v2 (https://www.jaegertracing.io/docs/2.23/storage/badger/ et https://www.jaegertracing.io/docs/2.23/architecture/).
- **Validation de la rétention initiale des traces — 7 jours :** configurer Badger avec ttl.spans: 168h, ephemeral: false et des répertoires de données sur volume Docker persistant. Aucune archive longue durée n’est prévue au départ. Vérifier la disparition des traces expirées, le délai de récupération physique d’espace via la maintenance Badger, l’occupation disque, les alertes, les sauvegardes/restaurations et les tests de non-régression à l’étape 3.
- **Validation de la stratégie d’échantillonnage des traces — tail-based :** conserver 100 % des traces en erreur, 100 % des traces marquées app.critical=true, 100 % des traces dont l’issue racine est absente, invalide, partial, cancelled ou unknown, et 10 % des seuls succès app.outcome=success explicites, complets et non critiques via tail_sampling. La politique de repli OTTL doit inspecter le span racine sans rendre tous les spans enfants non classifiés ; ne pas utiliser always_sample global. Vérifier les attributs, decision_wait, la mémoire, la complétude, le routage par trace_id, les pertes sous charge et les alertes à l’étape 3.
- **Validation de la conservation par défaut des traces non classifiées :** le taux de 10 % ne s’applique que lorsque le span racine porte explicitement app.outcome=success après l’achèvement réussi du parcours. Les valeurs partial, cancelled, unknown, l’attribut absent et toute valeur hors énumération sont conservés à 100 %. Tester la condition OTTL/composite ciblée sur le span racine et s’assurer qu’aucun catch-all global n’annule l’échantillonnage des succès.
- **Validation des valeurs normalisées de app.outcome :** enum stricte sur le span racine : success, error, partial, cancelled, unknown ; attribut absent ou invalide traité comme unknown pour le sampling. error est cohérent avec le statut OpenTelemetry ERROR ; partial/cancelled/unknown ne sont pas convertis automatiquement en erreur. Définir le type, les transitions, les validations et les tests du cycle de vie asynchrone à l’étape 3.
- **Validation du modèle de traçage des tâches asynchrones :** chaque exécution Dramatiq possède une trace indépendante avec un span racine relié au span producteur HTTP/planificateur par span link, sans parenté de trace. L’issue app.outcome est propre à l’exécution worker ; chaque reprise crée une trace distincte liée à l’origine et, si utile, à la tentative précédente. Le tail sampling évalue chaque trace_id indépendamment. Vérifier propagation, cycles de vie des spans racines, retries, liens visibles dans Jaeger et règles de sampling à l’étape 3.
- **Validation de la propagation causale lors des reprises — décision 17.76 :** chaque tentative possède une trace distincte, conserve le lien vers le déclencheur initial et peut ajouter un lien vers la tentative précédente si utile. Le contexte d’origine est préservé séparément lors des republications ; aucun Baggage ni métadonnée métier n’est propagé. Les tests multi-reprises et la compatibilité Dramatiq/RabbitMQ restent à effectuer à l’étape 3.
- **Validation de l’accès aux publications des réseaux sociaux — décision 17.78 :** chaque plateforme doit être approuvée individuellement pour un périmètre d’accès précis ; seules les méthodes officielles ou expressément autorisées sont admises. Aucun contournement, identifiant personnel ou API non autorisée. Les connecteurs sont optionnels au démarrage et activés progressivement après vérification des permissions, capacités, conditions, coûts, quotas, couverture et qualité. Les tests et l’inventaire des plateformes éligibles restent à réaliser avant toute activation.
- **Validation de la politique robots.txt — décision 17.79 :** appliquer RFC 9309 par origine avant HTTPX ou Playwright ; User-Agent stable et descriptif ; interdiction explicite et absence de contournement par navigateur/repli ; suspension prudente en cas d’inaccessibilité 5xx/réseau ; cache revalidé sous 24 h lorsque le fichier est accessible ; distinguer l’état robots.txt de l’approbation de gouvernance et des conditions d’utilisation. Les versions du parseur, le cache, les redirections inter-origines, les limites de charge et les tests restent à définir à l’étape 3.
- **Validation de la revalidation HTTP conditionnelle — décision 17.80 :** utiliser `ETag`/`If-None-Match` avant `Last-Modified`/`If-Modified-Since`, réutiliser une représentation locale valide après 304 et comparer le contenu extrait après 200 ; respecter les directives `Cache-Control` et `Vary` ; conserver validateurs/métadonnées dans PostgreSQL uniquement si permis ; ne pas retraiter ni relancer l’analyse IA si le contenu métier extrait reste inchangé. Tester validateurs, réponses, clés de représentation, directives, absence de cache local et serveurs non conformes à l’étape 3.
- **Validation de la limitation coordonnée par origine Web — décision 17.81 :** centraliser par `(schéma, hôte, port effectif)` les limites de concurrence, d’intervalle entre départs et de requêtes par fenêtre ; utiliser des réservations atomiques et leases dans PostgreSQL ; différer les tâches sans immobiliser les workers ; appliquer la politique à HTTPX et aux navigations/sous-ressources Playwright ; respecter `Retry-After` et ne jamais contourner un 403/refus ; garder les quotas des fournisseurs distincts. Les algorithmes, seuils, paramètres et tests restent à définir à l’étape 3.
- **Validation du parsing iCalendar — décision 17.85 :** utiliser `icalendar` 7.3.3 pour parser les fichiers téléchargés par HTTPX ; périmètre initial `VEVENT` uniquement ; conserver UID dans le contexte de la source, dates, TZID/VTIMEZONE, propriétés utiles et provenance ; distinguer DATE, UTC, TZID et heures flottantes sans fuseau inventé ; préserver RRULE/RDATE/EXDATE/RECURRENCE-ID sans expansion illimitée ; aucun moteur de récurrence supplémentaire retenu, `recurring-ical-events` restant soumis à revue LGPL ; traiter composants et contenus non fiables, limiter taille/profondeur/durée/mémoire, garder erreurs et états partiels explicites et ne pas déduire une annulation de la disparition. Versions, fuseaux, récurrences, licences et tests Python 3.14 à l'étape 3.
- **Validation du parsing JSON Feed — décision 17.84 :** décoder avec le module standard `json` et valider avec Pydantic ; cibler JSON Feed 1.1, compatibilité 1.0 ; télécharger uniquement via HTTPX ; vérifier `version`, `title`, `items` et les identifiants `id` ; prendre en charge les champs texte/HTML, auteurs, tags, dates, pièces jointes et extensions sans interprétation arbitraire ; rejeter JSON invalide, clés dupliquées et constantes non standard ; borner taille, profondeur, éléments, mémoire et durée ; traiter les contenus HTML comme non fiables ; préserver provenance et idempotence et ne pas déduire une suppression de l'absence d'un élément. Limites, modèles, MIME et tests Python 3.14 à l'étape 3.
- **Validation du parsing des sitemaps XML — décision 17.83 :** utiliser `defusedxml.ElementTree` sur les corps téléchargés par HTTPX ; traiter `urlset`, `sitemapindex` et `.xml.gz` ; extraire URL, `lastmod` et provenance sans validation métier implicite ; borner taille, nombre d'entrées, décompression, profondeur, durée et mémoire ; interdire DTD, entités et accès externes ; vérifier chaque URL contre la gouvernance, robots.txt et les contrôles SSRF/origine ; prévenir cycles et doublons. Versions, dépendances, seuils et essais de sécurité Python 3.14 à l'étape 3.
- **Validation du parsing RSS/Atom — décision 17.82 :** utiliser `feedparser` 6.0.14 sur le corps déjà téléchargé par HTTPX, sans réseau interne du parseur. Couvrir RSS 0.9x/1.0/2.0 et Atom 0.3/1.0 ; conserver identifiants, liens, contenus, dates et provenance ; traiter `bozo`, erreurs et résultats partiels sans les présenter comme complets ; maintenir l’assainissement HTML et les contrôles de contenu non fiable ; ne pas interpréter la disparition d’une entrée comme une suppression. Vérifier compatibilité Python 3.14, dépendances, licences et corpus de flux à l’étape 3.
- **Validation de la classification des parcours critiques :** poser explicitement dans le code l’attribut booléen app.critical=true sur les spans racines et les traitements asynchrones significatifs des familles authentification interservices, synchronisation EventLink, publication des opportunités et opérations IA essentielles. Ne pas inférer le statut depuis les routes, les utilisateurs ou des heuristiques ; inventorier les opérations exactes, les points d’instrumentation, la propagation worker et les tests à l’étape 3.
- **Validation de la détection des langues — py3langid :** l'utilisateur valide `py3langid` comme détecteur initial exécuté localement, derrière une interface remplaçable. L'application normalise les résultats insuffisamment fiables en `und` ; le seuil, l'échantillonnage, les contenus multilingues, la compatibilité et la qualité par langue restent à mesurer. Le Fon et l'Ewe ne sont pas considérés comme garantis sans évaluation ou détecteur complémentaire.
- **Validation de la base de données principale — PostgreSQL :** l'utilisateur valide PostgreSQL comme base indépendante et source de vérité du catalogue. Le modèle relationnel et l'usage ciblé de JSONB sont retenus comme principes ; le moteur de recherche spécialisé, la recherche vectorielle et les paramètres d'exploitation restent à décider.
- **Validation du framework HTTP/API — FastAPI :** l'utilisateur valide FastAPI comme frontière HTTP principale, avec validation typée et schéma OpenAPI. Les traitements longs restent orchestrés hors du cycle de vie d'une requête ; la file durable et les workers seront choisis séparément.
- **Validation du langage principal — Python 3.14 :** Python 3.14 est la ligne minimale du projet et 3.14.11 la référence corrective initiale ; requires-python >=3.14,<3.15 ; .python-version épinglé à 3.14.11 ; Python 3.15 n’est pas adopté avant validation complète du socle. Le Python global 3.12.8 de la machine reste inchangé ; la matrice uv/CI/Docker est réalisée à l’étape 3.
- **Clôture de l'étape 1 — validation utilisateur :** le 2026-12-12, l'utilisateur valide la synthèse finale de la revue globale. L'étape 1 est terminée et les huit constats REV-01 à REV-08 sont clos. L'étape 2 (choix des technologies) peut commencer ; les étapes 2 à 4 restent préalables à toute implémentation applicative.
- **Validation de REV-08 — correction des fusions erronées :** l’utilisateur valide la séparation réversible et versionnée des groupes de Source Items, la conservation des identifiants et de la filiation, la synchronisation corrective confirmée par EventLink, la correction des recommandations affectées et une contrainte négative de rapprochement ciblée pour éviter une nouvelle fusion injustifiée. Les schémas et détails techniques restent à définir aux étapes 2 et 4.
- **Validation de REV-07 — contrat des recommandations :** l’utilisateur valide l'identification par références opaques et versions, la portée/contexte explicites, les raisons structurées, le traitement explicite des critères inconnus, la déduplication idempotente, le blocage des résultats personnalisés différés après suspension/révocation et la responsabilité d'EventLink pour l'interface et les notifications.
- **Validation de REV-06 — conservation, effacement et minimisation :** l’utilisateur valide la rétention différenciée par catégorie et finalité, la minimisation des données personnelles, l'effacement/anonymisation des données personnelles et dérivées après révocation ou suppression, la séparation du catalogue communautaire et les purges traçables. Les durées chiffrées restent à établir avant la mise en production.
- **Validation de REV-05 — gouvernance des sources :** l’utilisateur valide l’activation conditionnée à un examen documenté, la séparation entre autorisation et disponibilité technique, la réévaluation des conditions, la suspension/retrait des accès non autorisés et l’examen séparé des contenus déjà collectés.
- **Validation de REV-04 — parcours de recherche et de recommandation :** l’utilisateur valide les scénarios de succès, de résultats partiels, d’absence de résultat, d’annulation, de dépassement de budget/quota et d’indisponibilité prolongée. Toute exécution incomplète doit être signalée comme telle et ne peut être présentée comme exhaustive.
- **Validation de REV-03 — synchronisation des opportunités :** l’utilisateur valide la séparation entre réception technique (`DELIVERED`) et intégration métier confirmée (`CONFIRMED`), ainsi que l’idempotence, les reprises bornées, la vérification avant renvoi et la quarantaine des cas ambigus.
- **Validation de REV-02 — cycle de vie des critères et veilles :** l’utilisateur valide la création et le versionnement des critères, leur mise à jour, leur suspension, leur suppression/révocation et leur expiration. Une désynchronisation entraîne la suspension prudente des traitements personnalisés. Le catalogue communautaire reste indépendant des veilles individuelles.
- **Validation de REV-01 — traitement autonome :** l’utilisateur valide l’approche sans opérateur humain obligatoire. Les ambiguïtés et contradictions sont traitées par des vérifications complémentaires automatiques, bornées et traçables ; les cas critiques non résolus restent non publiables. Aucun recrutement ni intervention externe n’est requis.
- **Nettoyage et normalisation des textes — ftfy et NFC :** ftfy est retenu comme réparateur Unicode, avec unicodedata.normalize("NFC", ...) et des règles métier internes prudentes. Le texte extrait brut est conservé séparément ; les accents, nombres, dates, montants, devises, unités, exposants, URL, e-mails, ponctuation significative, guillemets et structure sont préservés. NFKC, translittération et suppression globale des accents ou des majuscules ne sont pas retenues pour le texte canonique. Version 6.3.1, configuration exacte, règles métier et tests de non-régression restent à vérifier.
- **Détection et gestion des doublons d’opportunités :** déduplication en deux niveaux, avec identifiants de source et URL canonique pour les correspondances fortes, puis PostgreSQL pg_trgm et comparaison multi-attributs pour les candidats. Les publications sources et leur provenance restent conservées ; la similarité seule ne provoque jamais une fusion. Les éditions récurrentes distinctes ne doivent pas être confondues. Seuils, règles de canonicalisation, revue et tests restent à définir.
- **Orchestration des agents — Python natif :** l’utilisateur valide des workflows explicites pilotés par l’Agent Orchestrator, sans framework agentique externe dans la première version. LiteLLM reste l’interface des modèles, Pydantic valide les contrats, Dramatiq/RabbitMQ exécutent les tâches asynchrones et PostgreSQL conserve l’état durable. Les mécanismes d’état, de reprise, de contrôle des outils et les tests restent à formaliser ; LangGraph/PydanticAI ne seront réévalués qu’en présence d’un besoin démontré.
- **Transport des événements EventLink ↔ Opportunity Agent :** architecture hybride validée : API REST HTTPS pour les commandes, webhooks HTTPS pour les événements sortants et polling HTTPS uniquement pour la réconciliation. HTTPS/TLS est obligatoire hors développement local isolé. Authentification service-à-service, signatures de webhook, protection contre les rejeux, idempotence, reprises et séparation accusé technique/confirmation métier sont requis ; les contrats et paramètres détaillés restent à définir.
- **Validation du stockage et du transfert des médias — références par défaut :** l’utilisateur valide PostgreSQL pour les métadonnées et références vers les médias d’origine, les téléchargements nécessaires dans un espace local temporaire avec purge automatique et le transfert des copies durables utiles et autorisées vers le stockage d’EventLink via son API sécurisée. Aucun stockage objet indépendant n’est ajouté au socle initial ; les contrats, limites et durées restent à formaliser.
- **Validation du fournisseur de recherche Web externe — Brave Search API :** l’utilisateur valide Brave comme premier fournisseur de découverte Web, derrière un adaptateur dédié et une interface interchangeable. Les résultats sont des pistes à vérifier par le pipeline métier ; aucun fournisseur supplémentaire n’est activé par défaut. La couverture du Bénin et de l’Afrique francophone, les conditions, quotas, tarifs, performances et tests restent à vérifier avant production.
- **Validation de la collecte hybride des pages Web — `httpx` et Playwright :** l’utilisateur valide HTTP-first avec `httpx`, puis Playwright uniquement en repli lorsque le rendu JavaScript est requis. Trafilatura demeure l’extracteur du HTML. Les seuils de bascule, versions, limites de ressources, isolation et tests de qualité restent à formaliser avant production.
- **Validation de la stratégie de cache initiale — sans Redis :** aucun service de cache dédié n’est déployé dans la première version. PostgreSQL reste la source de vérité ; les performances sont d’abord travaillées par les requêtes et index, avec un cache mémoire local borné et temporaire uniquement pour des données non critiques. Un cache partagé ou Redis ne sera envisagé que si les métriques démontrent sa nécessité.
- **Validation de l’authentification service-à-service :** jetons de service opaques dans l’en-tête Bearer pour les appels REST et signatures HMAC-SHA256 pour les webhooks, avec horodatage, identifiant d’événement et protection durable contre les rejeux. Les secrets sont distincts par environnement, conservés côté serveur, renouvelables et exclus des journaux ; OAuth2 n’est pas ajouté au socle initial. Les paramètres exacts et tests de contrat seront formalisés à l’étape 4.
- **Validation de l’observabilité initiale :** logs structurés JSON avec expurgation des données sensibles ; métriques instrumentées avec `prometheus-client` et collectées par Prometheus ; historique durable des jobs, états et transitions conservé dans PostgreSQL. Grafana, Loki et Elasticsearch ne sont pas inclus dans le socle initial. La liste des métriques, les alertes, destinations et rétentions seront précisées avant production.
- **Validation de la conteneurisation et du déploiement initial :** Docker construit l’image de l’application et Docker Compose orchestre l’API, les workers, l’unique processus APScheduler, PostgreSQL, RabbitMQ et Prometheus. Les données PostgreSQL et RabbitMQ utilisent des volumes persistants ; les secrets sont injectés par environnement et exclus du dépôt. Kubernetes n’est pas retenu pour la première version. Les fichiers Compose, versions, limites de ressources, profils et exigences de production restent à préciser et tester.
- **Validation du gestionnaire de projet et des dépendances Python — uv :** `uv` est retenu pour la gestion du projet et des environnements. `pyproject.toml` contient les déclarations, `uv.lock` est versionné, `.python-version` indique la version Python et `.venv/` reste local et ignoré par Git. La version exacte de Python, celle de uv, les groupes/extras et les commandes reproductibles seront fixés après les tests de compatibilité et lors de l'étape 3.
- **Validation du socle de tests automatisés — pytest :** `pytest` est retenu pour les tests unitaires, d’intégration et de contrats ; `pytest-cov` fournit la mesure de couverture et `pytest-asyncio` couvre les composants asynchrones lorsque nécessaire. Les suites d’intégration utiliseront PostgreSQL et RabbitMQ réels lorsque ces services sont impliqués. Les versions, fixtures, seuils, matrices CI et règles de blocage seront définis lors de l’étape 3.
- **Validation de l’intégration continue — GitHub Actions :** les workflows CI automatisent l’installation reproductible avec uv, les contrôles Ruff, les tests pytest et la couverture, les suites d’intégration PostgreSQL/RabbitMQ concernées et la construction de l’image Docker. Les secrets et permissions suivent les principes de stockage sécurisé et du moindre privilège. Aucun déploiement automatique en production n’est autorisé par ce choix ; workflows, déclencheurs, versions, matrices et critères de blocage restent à définir à l’étape 3.
- **Validation de la vérification statique des types — Pyright :** Pyright complète Ruff et pytest ; sa configuration est centralisée dans `pyproject.toml` et son exécution est intégrée à GitHub Actions. Le mode strict commence sur les modules métier puis s’étend progressivement aux autres composants. Toute exclusion doit rester ciblée et justifiée ; versions, chemins, règles et blocage CI seront précisés à l’étape 3.
- **Validation de la gestion de la configuration — Pydantic Settings :** les paramètres applicatifs sont chargés et validés dans des schémas typés depuis les variables d’environnement. Le fichier `.env` est réservé au développement local et exclu de Git ; les secrets sont injectés séparément dans chaque environnement et ne doivent apparaître ni dans les journaux ni dans les diagnostics. Les paramètres obligatoires ou invalides provoquent une erreur au démarrage. L’organisation détaillée et les tests seront définis à l’étape 3.
- **Validation de la stratégie de gestion des secrets :** `.env` local exclu de Git en développement ; fichiers secrets montés en lecture seule avec Docker Compose et lus depuis un répertoire dédié par Pydantic Settings ; GitHub Secrets réservé aux workflows CI de confiance. Les secrets ne sont jamais intégrés au code, aux images, aux journaux ou aux artefacts. Les permissions de l’hôte, la rotation, les sauvegardes protégées et la révocation doivent être définies avant production.
- **Validation de HTTPX comme client HTTP sortant commun :** les appels vers EventLink et les fournisseurs externes utilisent HTTPX ; les composants asynchrones privilégient `AsyncClient`, les usages synchrones `Client` uniquement lorsque nécessaire. Les pools, délais, TLS et redirections sont configurés explicitement. Les reprises doivent respecter les contrats et l’idempotence métier ; versions et paramètres restent à fixer aux étapes 3 et 4.
- **Validation de la stratégie de nouvelles tentatives — HTTPX et Dramatiq :** les reprises HTTP sont courtes et bornées ; les tâches entières peuvent être reprises par Dramatiq après un échec temporaire persistant. Les erreurs permanentes ne sont pas répétées. Les effets métier doivent être idempotents ou vérifiés avant rejeu, et les budgets HTTP/tâche ne doivent pas se multiplier sans limite. Les valeurs précises, statuts et contrats restent à définir aux étapes 3 et 4.
- **Validation de la limitation de débit et des budgets fournisseurs — PostgreSQL :** les compteurs, réservations de concurrence et de budget et consommations sont partagés et mis à jour atomiquement dans PostgreSQL. Les tâches Dramatiq sont différées lorsque les limites sont atteintes ; les budgets payants sont rapprochés de la consommation réelle lorsqu’elle est mesurable. Aucun Redis dédié n’est ajouté au socle initial. Les quotas, fenêtres, coûts et alertes réels doivent être vérifiés avant production.
- **Validation du circuit breaker — PostgreSQL :** chaque fournisseur possède un circuit indépendant CLOSED/OPEN/HALF-OPEN ; son état partagé et ses transitions sont coordonnés atomiquement dans PostgreSQL. Les sondes en état HALF-OPEN sont bornées ; les erreurs permanentes et les réponses de quota sont traitées selon leurs politiques propres. Les paramètres, seuils et règles de classification restent à définir et tester avant production.
- **Validation de la stratégie de repli entre fournisseurs :** le basculement n’est permis que vers une alternative explicitement autorisée et vérifiée pour la capacité concernée, notamment sur la compatibilité, la qualité, les permissions, la confidentialité, les quotas et les budgets. Les chaînes sont bornées et la provenance conservée ; sans alternative admissible, l’indisponibilité ou le caractère partiel du résultat est signalé.
- **Validation de l’audit des dépendances Python — pip-audit :** les dépendances Python issues de l’environnement uv verrouillé sont auditées dans GitHub Actions ; les vulnérabilités déclenchent une analyse et une correction contrôlée, sans mise à jour automatique non examinée. Cet audit ne couvre pas les images Docker ni le système hôte ; commandes, périmètre et critères de blocage restent à définir.
- **Validation de l’analyse des images Docker — Trivy :** l’image construite par la CI est analysée pour détecter les vulnérabilités des paquets système et composants embarqués ; les contrôles de configuration Docker relèvent d’une politique distincte. Trivy complète `pip-audit`. Les seuils de gravité, blocages, exceptions, versions et rapports restent à fixer à l’étape 3 ; aucune mise à jour automatique non validée.
- **Validation de l’analyse statique du code Python — Bandit :** les modules Python sont analysés localement et dans GitHub Actions pour repérer des motifs connus à risque. Les alertes sont examinées ; les exclusions et exceptions restent ciblées, justifiées et réévaluées. Les chemins, version, seuils de gravité/confiance et critères de blocage sont à définir à l’étape 3. Ce contrôle ne remplace ni la revue de code ni les tests de sécurité.
- **Validation de la détection des secrets dans Git — Gitleaks :** les changements et l’historique Git sont analysés localement et dans GitHub Actions ; toute détection confirmée bloque le contrôle. La réponse impose la révocation/rotation du secret, son retrait du contenu courant et l’examen du nettoyage de l’historique. Les rapports ne reproduisent pas la valeur détectée ; versions, commandes et exceptions ciblées restent à définir.
- **Validation des protections de l’API :** limitation de débit par service et endpoint coordonnée via PostgreSQL ; authentification et permissions service-à-service ; validation Pydantic et bornes sur les entrées ; HTTPS hors environnement local isolé ; restrictions réseau et protection contre l’accès aux ressources internes via des données non fiables. Les seuils, tailles, délais et règles proxy restent à formaliser aux étapes 3 et 4.
- **Validation de la sauvegarde et restauration PostgreSQL :** sauvegardes automatisées et cohérentes, chiffrées et conservées hors de la machine principale sur plusieurs générations ; procédure documentée et tests périodiques de restauration en environnement isolé ; suivi des exécutions. Méthode, stockage, cadence, rétention et objectifs RPO/RTO restent à définir et tester avant production.
- **Validation de la persistance et de la reprise RabbitMQ :** files durables, messages persistants, confirmations, acquittements et volumes persistants ; sauvegarde protégée des définitions/configuration ; reconstruction du broker et réconciliation idempotente des tâches avec l’état PostgreSQL. Les données internes actives ne sont pas copiées arbitrairement ; type de file, méthode, rétention et tests de reprise restent à définir.
- **Validation des tests de charge et de performance — Locust :** campagnes progressives et isolées sur l’API et les parcours asynchrones, avec données synthétiques et mesure des latences, débits, erreurs, ressources, files et workers. Les fournisseurs payants sont simulés par défaut ; les campagnes lourdes ne bloquent pas chaque changement CI. Profils, objectifs et seuils seront définis à partir de mesures.
- **Validation de l’exécution des migrations PostgreSQL — Alembic :** migrations lancées une seule fois par une étape de déploiement dédiée et coordonnée, après vérification de sauvegarde ; contrôles de révision et du schéma avant mise en service ; aucune migration au démarrage des API/workers/Scheduler. Compatibilité progressive privilégiée et downgrade uniquement s’il est sûr ; sinon correction en avant.
- **Validation du versionnement des API et événements :** API REST avec version majeure dans le chemin (`/api/v1` initialement) ; webhooks/événements avec version de schéma indépendante ; changements compatibles additifs, ruptures sous nouvelle version, coexistence et dépréciation avant retrait ; OpenAPI et tests de contrats. Conventions et périodes restent à formaliser avec EventLink.
- **Validation du format des erreurs API — Problem Details RFC 9457 :** les erreurs utilisent `application/problem+json`, un statut cohérent, un code machine stable et un `request_id` de corrélation. Les réponses n’exposent aucun détail interne, secret ou valeur sensible ; OpenAPI et les tests de contrats précisent les statuts et extensions.
- **Validation des dates et fuseaux horaires :** les instants précis sont normalisés en UTC (`TIMESTAMPTZ`), les dates sans heure restent des `DATE`, et les zones utilisent les identifiants IANA avec `zoneinfo`. La provenance et les ambiguïtés sont conservées ; APScheduler utilise des datetimes conscients du fuseau. Règles de date limite, champs et politique d’ambiguïté restent à formaliser.
- **Validation des identifiants internes — UUIDv7 :** UUIDv7 est retenu pour les identifiants primaires des principales entités internes et stocké en PostgreSQL `UUID`. Les identifiants restent propres à chaque service et opaques dans les échanges ; ils ne sont ni des secrets ni des autorisations. L’ordre temporel est approximatif et l’idempotence reste indépendante. Générateur, bibliothèque/version et conventions seront fixés à l’étape 3.
- **Validation du générateur UUIDv7 — bibliothèque standard Python :** le runtime initial Python 3.14 fournit uuid.uuid7() ; aucune dépendance externe n’est ajoutée. Vérifier la génération, l’unicité concurrente, la sérialisation et le stockage PostgreSQL à l’étape 3. Le Python global 3.12.8 n’est pas modifié.
- **Validation des pools de connexions PostgreSQL — SQLAlchemy :** pools bornés et indépendants par processus ; sessions courtes, libérées et non partagées ; budget global calculé pour tous les processus et réplicas en fonction de `max_connections` ; timeouts et surveillance. PgBouncer n’est pas retenu au départ et ne sera envisagé que si les mesures et tests le justifient.
- **Validation des modes d’accès PostgreSQL :** FastAPI utilise SQLAlchemy asynchrone (`AsyncSession`) ; Dramatiq et APScheduler utilisent le mode synchrone par défaut ; Alembic possède une connexion de migration dédiée. Psycopg 3 est retenu pour sync et async ; moteurs, pools et sessions restent distincts, avec transactions courtes et cycle de vie explicite.
- **Validation de l’isolation des transactions PostgreSQL :** `READ COMMITTED` par défaut ; transactions atomiques et courtes ; contraintes d’intégrité, mises à jour conditionnelles et verrous ciblés pour les invariants ; reprises bornées et sélectives ; `SERIALIZABLE` uniquement si un besoin précis est justifié et testé.
- **Validation de la gouvernance des migrations Alembic :** chaque révision est versionnée, relue et testée sur PostgreSQL réel ; une seule étape dédiée l’exécute ; compatibilité progressive des API/workers et des tâches en attente ; backfills bornés/reprenables ; opérations destructrices avec sauvegarde restaurable et validation spécifique ; aucun upgrade au démarrage des processus applicatifs.
- **Validation des contrôles de santé :** conserver trois sondes distinctes startup/liveness/readiness ; ne jamais faire dépendre la liveness de services distants ; définir la readiness selon les responsabilités et dépendances nécessaires de chaque composant ; maintenir des contrôles légers, bornés, non sensibles et testés avec les scénarios de panne.
- **Validation de l’arrêt coordonné :** SIGTERM déclenche le drainage ; readiness retirée avant arrêt ; API cesse les nouvelles requêtes ; workers arrêtent la consommation et ne confirment un message qu’après ses effets durables ; Scheduler suspend les déclenchements et reste unique ; ressources fermées après drainage ; reprise idempotente des messages interrompus ; SIGKILL uniquement après délai borné.
- **Validation de la traçabilité distribuée :** distinguer correlation ID métier, request ID HTTP, trace ID et span ID ; utiliser OpenTelemetry API/SDK et W3C Trace Context/Baggage ; instrumenter FastAPI, SQLAlchemy et HTTPX ; ajouter des spans et une propagation explicites entre Dramatiq/RabbitMQ, reprises et appels IA ; corréler avec les logs JSON sans secrets/PII ; conserver l’audit métier minimal dans PostgreSQL ; ne jamais utiliser les identifiants à forte cardinalité comme labels Prometheus.
- **Validation de la classification des erreurs :** distinguer validation/contrat, refus métier, erreurs techniques temporaires, erreurs permanentes/configuration et erreurs inattendues/indéterminées ; seules les erreurs temporaires explicitement réessayables sont reprises ; ne pas alimenter le circuit breaker avec les refus métier ou erreurs permanentes ; vérifier/réconcilier tout effet distant incertain ; conserver des codes stables et des états distincts pour échec, partiel, annulation et quarantaine.
