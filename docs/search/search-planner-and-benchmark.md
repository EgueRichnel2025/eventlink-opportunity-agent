# Search Planner et benchmark bilingue — 30 décembre 2026

## État de cette tranche

Le Search Planner déterministe côté Opportunity Agent est disponible derrière un endpoint interne authentifié : `POST /api/v1/search/plan`. Il construit un plan borné et reproductible. Il ne contacte aucun moteur, ne choisit aucun fournisseur et ne transforme pas une piste en opportunité vérifiée.

Le planificateur préserve la requête originale, ajoute des formulations contrôlées FR/EN à partir d'un vocabulaire de catégories, conserve la provenance des critères, déduplique les requêtes et applique un plafond strict de 1 à 12 requêtes (8 par défaut). Le budget est réparti entre les langues catégorie par catégorie ; si le plafond empêche de couvrir toutes les catégories ou langues, la réponse le signale dans `unexpanded_categories`, `unexpanded_category_languages` et `languages_without_expansion` plutôt que de masquer l'omission. Chaque requête limite également le nombre de résultats demandé au connecteur (1 à 20). Le plafond de requêtes est un budget maximal d'appels potentiels ; il ne constitue pas une estimation monétaire. Le coût réel dépend du fournisseur et de son mode tarifaire.

Les catégories normalisées actuellement prises en charge sont : `scholarship`, `internship`, `training`, `hackathon`, `funding`, `event`, `professional_opportunity` et `learning_resource`.

## Séparation des critères

`geographic_scope` exprime la portée géographique recherchée. `geographic_terms_by_language` contient les termes de localisation que l'appelant souhaite effectivement inclure dans les requêtes. Les critères obligatoires (`hard_constraints`) sont conservés dans chaque expansion. Les préférences (`soft_preferences`) restent des métadonnées de plan et ne sont pas transformées en contraintes.

Les thèmes (`topics_by_language`), mots-clés (`keywords_by_language`) et termes géographiques (`geographic_terms_by_language`) peuvent recevoir des variantes par langue. Les termes localisés fournis par l'appelant restent explicites : le planificateur ne traduit pas automatiquement les critères de nationalité, de résidence, d'inscription ou d'éligibilité. Une recherche mondiale ouverte aux candidats africains ne doit donc pas devenir une recherche limitée aux programmes organisés en Afrique. La langue primaire doit appartenir aux langues sélectionnées ; seules les langues `fr` et `en` sont actuellement prises en charge.

## Exemple d'appel

```http
POST /api/v1/search/plan
Authorization: Bearer <service-token>
Content-Type: application/json
```

```json
{
  "intent": "Trouver des bourses en intelligence artificielle accessibles aux étudiants béninois",
  "categories": ["scholarship"],
  "topics": ["intelligence artificielle"],
  "geographic_scope": ["Bénin", "opportunités internationales accessibles aux candidats béninois"],
  "topics_by_language": {"fr": ["intelligence artificielle"], "en": ["artificial intelligence"]},
  "geographic_terms_by_language": {
    "fr": ["Bénin", "candidats béninois"],
    "en": ["Benin", "Beninese applicants"]
  },
  "hard_constraints": ["candidature individuelle"],
  "soft_preferences": ["financement complet préféré"],
  "primary_language": "fr",
  "languages": ["fr", "en"],
  "max_queries": 6,
  "max_results_per_query": 10
}
```

La réponse inclut `plan_version`, les critères repris, chaque requête (`query_id`, langue, famille, catégorie, justification et `criteria_refs`), les catégories, couples catégorie/langue et langues non planifiés ainsi que `max_provider_calls`. `provider_calls_executed` vaut toujours `0` : cet endpoint ne déclenche pas de recherche externe. Le même contenu d'entrée produit les mêmes requêtes et identifiants.

## Benchmark hors ligne du planificateur

Le corpus versionné `backend/tests/fixtures/search_benchmark/search_planner_cases.json` comprend 16 cas bilingues : deux formulations par catégorie, réparties entre le Bénin, l'Afrique francophone, l'Afrique de l'Ouest et les opportunités internationales accessibles aux candidats/apprenants africains.

Exécuter depuis `backend/` :

```bash
uv run --no-sync python scripts/validation/audit_search_planner_corpus.py
```

État de référence de cette tranche : 16/16 cas réussis, 32 requêtes générées, 36 termes attendus vérifiés, 8 catégories présentes, français et anglais présents, aucun appel fournisseur. Le résultat est reproductible et hors ligne.

**Limite importante :** ce corpus évalue le contrat et la couverture des requêtes générées par le planificateur. Il ne mesure pas la couverture réelle d'un moteur. Un deuxième outil hors ligne, documenté dans `docs/search/search-coverage-benchmark.md`, calcule maintenant le rappel des opportunités connues, la précision annotée, la couverture catégorie/géographie, la diversité des domaines, la fraîcheur, les doublons, la latence et le coût par résultat utile. Ses exemples sont synthétiques. Une mesure fournisseur réelle nécessite toujours un corpus distinct d'opportunités connues, des exécutions fournisseur autorisées et des réponses conservables selon les conditions applicables.

Le répertoire des sites concrets ciblés par Akin, leur domaine, le type d'opportunités et les restrictions d'accès est maintenu dans `docs/source-governance/2026-12-30-priority-opportunity-sites.md`. Il distingue les portails officiels, les agrégateurs secondaires et les modes d'accès autorisés.

## Gouvernance des fournisseurs — inchangée

- Grants.gov reste un connecteur structuré officiel dont les opérations sont limitées aux scopes déjà accordés.
- Tavily reste limité à `DISCOVER` pour `opportunity_discovery` ; les réponses Web sont des pistes transitoires et non vérifiées. Aucun résultat Tavily n'est persisté par cet endpoint.
- EU Funding & Tenders ne doit pas être publié dans le catalogue tant que `REDISTRIBUTE_CONTENT` n'est pas explicitement accordé.
- Brave Search et l'API X restent inactifs. Aucun appel payant ni activation de fournisseur tiers n'est déclenché par le Search Planner.

## Suite nécessaire avant d'achever le chantier 4

1. L'intégration Akin vers ce endpoint est développée localement dans le dépôt EventLink, branche `feat/akin-agent-search-planner-2026-12-30` : conversion des catégories/critères, appel service authentifié, repli historique uniquement sur HTTP 404, cinq familles de découverte conservées et limite de cinq appels Tavily inchangée. Tests simulés : 68 tests du service Akin et 79 tests backend ciblés passent ; la suite Flutter complète passe avec 39 tests. La suite unitaire complète de l'Agent passe avec 1 658 tests après ajout du calculateur et de ses tests dédiés. Cette branche n'est ni poussée ni déployée, et aucune requête Tavily live n'a été exécutée.
2. Construire un corpus distinct de publications/opportunités connues avec URL d'origine, catégorie, zone, langue, dates observées, statut et preuve de vérification. Le format est documenté dans `docs/search/search-coverage-benchmark.md` ; les exemples inclus sont synthétiques.
3. Déployer et vérifier le contrat de service Agent↔EventLink dans un environnement autorisé, puis exécuter le benchmark de couverture uniquement contre un fournisseur dont l'accès, le budget et les droits applicables sont vérifiés ; le nouvel évaluateur calcule déjà pertinence annotée, rappel connu, couverture locale/régionale, diversité, fraîcheur, doublons, latence et coût par résultat utile.
4. Fixer les seuils d'acceptation après analyse du corpus et des vraies exécutions, pas avant.

Le moteur de calcul du benchmark hors ligne est aussi livré : il lit un corpus de références et des journaux d'exécution, et produit les mesures documentées dans `docs/search/search-coverage-benchmark.md`. Les tests utilisent uniquement des URLs synthétiques example.org/example.net ; ils ne sont pas une mesure de fournisseur. Le chantier 4 reste donc **partiellement terminé**. La base Agent, le raccordement Akin local et le calculateur d'évaluation sont développés, mais il reste le corpus de références réelles, la validation d'intégration déployée et la preuve de couverture fournisseur.
