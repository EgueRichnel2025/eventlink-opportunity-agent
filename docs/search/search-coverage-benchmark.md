# Évaluation de couverture des recherches — 30 décembre 2026

## Objectif et limite

Le script backend/scripts/validation/evaluate_search_coverage.py compare une exécution de recherche à un corpus d'opportunités connues et annotées manuellement. Il est entièrement hors ligne : il ne contacte aucun fournisseur, ne suit aucune redirection et ne transforme pas une piste en annonce vérifiée.

Le corpus d'exemple et l'exécution d'exemple dans backend/tests/fixtures/search_benchmark/ sont explicitement synthétiques (example.org). Ils servent uniquement à valider le format et le calcul. Ils ne sont pas des références de couverture Bénin/Afrique.

## Schéma du corpus de référence

Fichier JSON avec schema_version = search-reference-corpus-v1, corpus_id et une liste non vide opportunities. Chaque opportunité doit contenir :
- id : identifiant stable et unique ;
- canonical_url : URL officielle de publication HTTP(S), sans doublon dans le corpus ;
- title : titre de référence ;
- categories : un ou plusieurs identifiants normalisés (par exemple scholarship, internship, training, hackathon, funding, event, professional_opportunity, learning_resource) ;
- geographic_scopes : portées d'admissibilité documentées, par exemple benin, francophone_africa, west_africa ou international_open_to_africans.

Le corpus réel doit conserver une preuve de provenance par opportunité dans le processus éditorial : URL officielle, organisme, date de vérification, langue, pays/nationalités explicitement admis, statut et personne/relecteur ayant confirmé les champs. Les données ci-dessus suffisent au rapprochement technique ; elles ne remplacent pas ces notes de preuve.

## Schéma d'une exécution fournisseur

Le fichier d'exécution utilise schema_version = search-provider-run-v1, run_id, provider_id, executed_at (ISO-8601), queries et, si connu, total_cost et currency.

Chaque entrée de queries contient query_id, latency_ms et results. Chaque résultat utilise :
- url (obligatoire pour le rapprochement) ;
- title ;
- published_at (date ISO-8601 si le fournisseur la retourne) ;
- relevance_judgement : relevant, not_relevant ou unreviewed.

La pertinence est une annotation humaine après inspection de la source, pas le score de classement du moteur. Une valeur omise devient unreviewed et n'entre pas dans le calcul de précision. Le coût total doit correspondre à la facture/unité de facturation observée pour cette exécution, pas à une estimation.

## Exécution

Depuis backend/ :

    uv run --no-sync python scripts/validation/evaluate_search_coverage.py \
      --corpus tests/fixtures/search_benchmark/reference_corpus.example.json \
      --run tests/fixtures/search_benchmark/provider_run.example.json \
      --freshness-window-days 90 \
      --json

Pour une vraie mesure, remplacer les exemples synthétiques par un corpus de références approuvé et une exécution fournisseur conservée selon les règles de rétention applicables. Lancer ensuite le script avec ces deux fichiers. Le rapport JSON est déterministe pour des entrées identiques.

## Mesures calculées

- Rappel des opportunités connues : références trouvées par URL canonique exacte / références du corpus ; les références manquées sont énumérées.
- Couverture catégorie et géographie : même rappel, segmenté par chaque catégorie et portée géographique du corpus.
- Précision annotée : résultats uniques manuellement marqués relevant / résultats uniques annotés (relevant + not_relevant). Les résultats non examinés sont exclus.
- Doublons : répétitions d'URL parmi les résultats ayant une URL valide, après retrait des paramètres de suivi connus, fragments et préfixe www.
- Diversité des sources : nombre de domaines uniques et entropie de Shannon sur la distribution des domaines ; cela ne prouve pas l'autorité d'un domaine.
- Fraîcheur : résultats uniques avec date de publication dans la fenêtre en jours par rapport à executed_at, parmi les résultats datés. Les dates manquantes et dates futures sont comptabilisées séparément.
- Latence : p50, p95, minimum et maximum des temps latency_ms par requête.
- Coût par résultat utile : total_cost / résultats annotés relevant, uniquement si coût total, devise et annotations sont présents.

Le rapprochement par URL exacte ne découvre pas les miroirs, redirections ou rééditions. Les alias devront être traités dans le corpus de référence ou par une annotation explicite. Aucune mesure ne confirme l'éligibilité d'un candidat : cette dernière doit toujours être vérifiée auprès de la source officielle.

## État au 30 décembre 2026

Le moteur d'évaluation et ses tests sont livrés. Le corpus et l'exécution fournis sont synthétiques ; aucune couverture réelle de fournisseur n'a encore été mesurée. La phase live reste conditionnée à un corpus d'opportunités connu, à un accès fournisseur autorisé et à un budget explicitement vérifié. Tavily reste DISCOVER seulement ; Brave et X restent inactifs ; EU Funding & Tenders reste non publiable sans REDISTRIBUTE_CONTENT.
