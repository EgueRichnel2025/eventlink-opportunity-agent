# Contrat EventLink ↔ Opportunity Agent — état observé

**Date de l'audit : 27 décembre 2026**  
**Périmètre :** lecture et mise à jour des deux dépôts locaux, de la configuration Compose de l'Opportunity Agent et des deux consommateurs HTTP EventLink. Les changements applicatifs EventLink sont limités à la configuration du Bearer, à un helper partagé et aux tests associés ; les autres modifications locales préexistantes sont conservées.

## 1. Intégration déjà opérationnelle en local : lecture du catalogue

```text
Flutter EventLink (JWT)
    ↓ GET /opportunities
EventLink API (authentifie l'utilisateur)
    ↓ GET interne /api/v1/opportunities
Opportunity Agent (gouvernance REDISTRIBUTE_CONTENT)
    ↓
Catalogue mis en cache, classification et provenance
```

### Contrat EventLink → mobile

- Route : `GET /opportunities`.
- Authentification : JWT EventLink, contrôlé par `get_current_user_id`.
- Paramètres : `limit` (défaut 20, 1–50), `offset` (défaut 0, 0–10 000), `q` (facultatif, 120 caractères maximum).
- Réponse : `OpportunityCatalogPagePublic`, avec `items`, `limit`, `offset` et `has_more`.
- Une réponse 403 du catalogue devient une 503 indiquant que le catalogue est en attente d'autorisation. Les autres erreurs internes sont aussi présentées comme une indisponibilité temporaire.

### Contrat EventLink → Agent

- Route appelée : `GET /api/v1/opportunities`.
- Paramètres transmis : `limit`, `offset`, `q`.
- En-têtes envoyés : `Accept: application/json` et, lorsque le secret est configuré, `Authorization: Bearer <secret>` construit par `opportunity_agent_headers()`.
- Variable EventLink : `OPPORTUNITY_AGENT_SERVICE_TOKEN`.
- Timeout EventLink : 8 secondes par défaut.
- Le client HTTP EventLink désactive les redirections et les proxies d'environnement (`follow_redirects=False`, `trust_env=False`).
- L'Agent renvoie `OpportunityCatalogPageResponse`. La lecture est conditionnée par la présence du service de catalogue et l'autorisation source `REDISTRIBUTE_CONTENT`.
- Le contrat HTTP reste identique lorsque plusieurs sources officielles sont configurées. L'Agent agrège les fiches dans un ordre global stable et vérifie le droit de diffusion séparément pour chaque source ; une source non autorisée est exclue sans bloquer les autres sources autorisées.
- L'avis `attribution` est celui de la source de chaque fiche (`required_attribution` dans ses métadonnées), jamais un texte Grants.gov réutilisé pour un autre fournisseur.

Akin utilise également ce catalogue dans ses outils déterministes `opportunity_catalog.list` et `opportunity_catalog.filter`. Le flux est donc déjà consommé par le backend EventLink, pas seulement documenté.

## 2. Forme actuelle de la réponse

La page contient `items`, `limit`, `offset` et `has_more`.

Chaque fiche contient :

| Champ | Type / sens |
| --- | --- |
| `source_item_id` | Identifiant interne stable de la publication source |
| `source_id` | Identifiant du connecteur/source |
| `external_id` | Identifiant externe, nullable |
| `title` | Titre, nullable |
| `agency` | Organisme éditeur, nullable |
| `publication_url` | URL canonique publique, nullable |
| `published_at` | Date de publication ISO, nullable |
| `source_updated_at` | Date de mise à jour source ISO, nullable |
| `retrieved_at` | Horodatage de collecte ISO |
| `metadata` | Objet JSON issu des métadonnées conservées |
| `classification` | Classification déterministe versionnée et expliquée |
| `attribution` | Attribution requise à la source |

La classification actuelle comprend `classifier_version`, `opportunity_type`, `target_audience`, `audience_segments`, `student_relevance`, `student_relevance_score`, `international_individual_eligibility`, `international_organization_eligibility`, `foreign_components_allowed`, `funding_coverage`, `confidence` et `evidence`. Chaque élément de preuve de classification contient `field` et `explanation`.

Les schémas de réponse côté Agent et les modèles publics correspondants côté EventLink interdisent les propriétés JSON supplémentaires (`extra="forbid"`). Les tests du producteur vérifient aussi que les références de provenance internes ne débordent pas dans les objets de preuve publics. Toute évolution de ce contrat doit donc être coordonnée et testée des deux côtés, avec une politique de compatibilité explicite.

## 3. Limites constatées

Le chemin courant est une **lecture synchrone d'un catalogue paginé**. Il ne réalise pas toute l'intégration décrite à la section 5.13 de `docs/CONCEPTION_AGENT.md`.

Éléments non trouvés dans le code de l'Agent lors de l'audit :

- adaptateur d'entrée pour les demandes EventLink de recherche personnalisée, création/modification de veille et annulation ;
- adaptateur de sortie pour pousser opportunités, recommandations, expirations et états d'exécution vers EventLink ;
- outbox de livraison inter-systèmes, tentatives de transmission, accusés de réception et réconciliation ;
- contrat de tâche asynchrone partagé, identifiant de corrélation et statut consultable ;
- contrat versionné de recommandations ou de veilles persistantes.

La table `match_resolution_evidence_changes` est une outbox interne à l'Agent : elle réveille les dossiers de rapprochement après l'arrivée de preuves. Elle n'est pas une outbox EventLink et ne doit pas être réutilisée comme telle.

## 4. Authentification service-à-service : code prêt, activation différée

Le code des deux côtés prend maintenant en charge une authentification Bearer partagée. Cette intégration est **prête au niveau du code et des tests**, mais le secret reste volontairement vide dans les environnements actifs : l'authentification n'est donc pas encore imposée au runtime.

### Côté Opportunity Agent

- Variable : `OPPORTUNITY_CATALOG_SERVICE_TOKEN`, lue uniquement par le conteneur API.
- Valeur non vide : 32–512 caractères ASCII sans espace, conservée en `SecretStr`.
- Comparaison du Bearer avec `secrets.compare_digest`.
- Secret configuré : en-tête `Authorization: Bearer <secret>` obligatoire ; absence ou valeur incorrecte → HTTP 401 avant l'accès au catalogue.
- Bootstrap de sécurité absent : HTTP 503 (fail-closed).
- Valeur vide explicitement initialisée : mode de compatibilité sans Bearer.
- Compose transmet la variable uniquement au service `api` ; le fichier `.env.example` reste vide.

### Côté EventLink

- Variable : `OPPORTUNITY_AGENT_SERVICE_TOKEN`, lue dans la configuration backend.
- Le helper partagé `backend/app/services/opportunity_agent_client.py` construit `Accept: application/json` et ajoute `Authorization: Bearer <secret>` seulement lorsque la variable est non vide.
- Les deux consommateurs utilisent ce helper : le proxy `GET /opportunities` et l'outil Akin `opportunity_catalog.list`.
- Le secret n'est jamais codé en dur ; les tests utilisent uniquement des valeurs factices.
- Le fichier `backend/.env.example` documente la variable, vide par défaut.

### État opérationnel observé

Les deux paramètres actifs ont été contrôlés sans afficher leur contenu : la variable Agent et la variable EventLink sont toutes deux non configurées (longueur 0). Le service Agent accepte donc encore les appels sans Bearer ; EventLink n'envoie pas d'en-tête Authorization tant que sa variable reste vide.

Les tests EventLink vérifient le helper en mode sans secret et avec secret, ainsi que la propagation du Bearer dans les deux consommateurs. Les suites ciblées exécutées initialement dans un environnement Python temporaire hors ligne ont réussi : 21 tests. La validation a ensuite été complétée dans l'environnement Linux normal du backend, qui dispose de `edge_tts` : la suite complète `backend/tests` termine avec **30 tests réussis et 40 avertissements de dépréciation**, sans échec. Ruff ciblé, formatage des nouveaux modules, compilation Python et `git diff --check` ont également réussi.

**Activation non réalisée :** aucun secret réel n'a été généré ou écrit, aucun fichier d'environnement privé n'a été modifié et aucune API n'a été redémarrée pour cette activation.

Lorsqu'une activation sera décidée, générer un secret aléatoire de 48 octets avec `secrets.token_urlsafe(48)`, le stocker dans les deux environnements privés sous les variables respectives ci-dessus, vérifier sans afficher la valeur que les deux côtés sont configurés, puis recréer uniquement les deux API de façon coordonnée. Vérifier ensuite qu'un appel authentifié passe et qu'un appel sans Bearer ou avec une valeur incorrecte reçoit HTTP 401. Ne jamais placer le secret dans Git, les URLs, les journaux, les captures ou les messages.

Le Bearer ne remplace pas TLS ni une frontière réseau privée. Avant un déploiement sur plusieurs hôtes, conserver le service Agent sur un réseau privé, utiliser TLS, limiter les accès réseau et prévoir la rotation coordonnée du secret.

## 5. Vérification runtime après durcissement du contrat — 27 décembre 2026

Après reconstruction de l'image applicative et recréation du seul service `api` avec `docker compose up -d --no-deps --force-recreate api`, les vérifications suivantes ont réussi :

- `GET /health/ready` : HTTP 200, statut `ready`.
- `GET /api/v1/opportunities?limit=2&offset=0` : HTTP 200 et deux fiches.
- La page renvoie exactement `items`, `limit`, `offset`, `has_more`.
- Les fiches renvoient les douze champs du contrat répertorié ci-dessus.
- Chaque entrée de `classification.evidence` ne contient que `field` et `explanation`, sans identifiants internes d'assertion ou de preuve.
- Le conteneur API est redevenu `healthy`. Les IDs et heures de démarrage confirment que PostgreSQL, RabbitMQ, worker et scheduler n'ont pas été recréés. Aucune migration n'a été lancée.

Cette validation exerce la route Agent en HTTP sur les données locales réelles, en mode de compatibilité sans Bearer. Elle ne vaut pas encore test de bout en bout de la route proxy EventLink avec un JWT utilisateur ni validation runtime de l'échange Bearer : le code des deux consommateurs existe, mais le secret partagé n'est pas activé.

## 6. Contrats à décider ensemble avant les flux asynchrones

La conception 5.13 laisse explicitement ouverts : webhooks ou polling, endpoints/payloads exacts, authentification et signature, versions et compatibilité, outbox/broker, reprises et quarantaine, format des erreurs, conservation et réconciliation.

Le contrat commun devra au minimum définir :

1. **Entrée de recherche :** référence utilisateur opaque, critères autorisés, langue/fuseau, identifiant de requête, version de contrat et clé d'idempotence.
2. **Accusé de tâche :** identifiant de tâche/corrélation, état `ACCEPTED` ou `QUEUED`, méthode documentée de consultation.
3. **Résultat sortant :** opportunité canonique/version, source/provenance, statut publiable, classification et preuves partageables, date d'émission et identifiant d'événement stable.
4. **Accusé de livraison :** identifiant d'événement, résultat de validation, version consommée et date d'acceptation.
5. **Réconciliation :** reprise par curseur, comparaison des versions, événements manquants, doublons et conflits, sans écrasement silencieux.
6. **Sécurité :** services appelant/appelé, audience, scopes, signature ou jeton, nonce/horodatage si nécessaire, rotation et audit.

Ne pas figer les noms de routes, champs obligatoires ou protocole avant validation par le backend EventLink. Le dépôt EventLink était déjà modifié localement pendant cet audit ; ses changements préexistants ont été laissés intacts.

## 7. Prochain jalon

Le catalogue lu par EventLink et Akin constitue le jalon de lecture locale déjà réalisé. Le jalon de sécurisation du code est réalisé : le Bearer est pris en charge par l'Agent et propagé par les deux consommateurs EventLink, avec tests ciblés. Le sous-jalon opérationnel restant est l'activation coordonnée du secret et le test HTTP de bout en bout, après décision explicite. Ensuite seulement, implémenter le flux asynchrone : outbox transactionnelle, adaptateur, accusés, reprises et réconciliation. Les demandes utilisateur et recommandations doivent respecter le fait qu'EventLink demeure propriétaire des comptes, profils et préférences.

## 8. Références de code auditées

- Agent : `backend/src/opportunity_agent/api/v1/opportunities.py`, `backend/src/opportunity_agent/api/schemas/responses/opportunity_catalog.py`, `backend/src/opportunity_agent/bootstrap/opportunity_catalog.py`.
- EventLink : `backend/app/routes/opportunity_routes.py`, `backend/app/schemas/opportunity_schemas.py`, `backend/app/config/settings.py`, `backend/app/services/agent_service.py`, `docs/agent-execution.md`.
- Conception : `docs/CONCEPTION_AGENT.md`, section 5.13.


## 9. Déploiement du garde-fou service en mode désactivé — 27 décembre 2026

L'image API active contient désormais le garde-fou Bearer optionnel décrit en section 4. La vérification effective dans le conteneur confirme `service_token_configured=false` (longueur 0). Le jeton n'a donc pas été activé.

Après recréation du seul conteneur `api` :

- `GET /health/ready` : HTTP 200.
- `GET /api/v1/opportunities?limit=1&offset=0` sans en-tête Authorization : HTTP 200, une fiche retournée.
- Le document OpenAPI expose le schéma `OpportunityCatalogServiceBearer`.
- Aucun job de migration n'a été exécuté ; PostgreSQL, RabbitMQ, worker et scheduler n'ont pas été recréés.

L'Agent peut désormais exiger le Bearer dès que la variable sera renseignée, mais le secret reste vide jusqu'à la mise à jour des deux appels sortants EventLink. Cette validation prouve la compatibilité du mode désactivé, pas encore l'échange authentifié entre les deux backends.


### Redéploiement après ajout du fail-closed — 27 décembre 2026

Une seconde reconstruction de l'image API a intégré le dernier garde-fou (bootstrap de sécurité absent → HTTP 503). Le seul conteneur `api` a été recréé ; aucun job Alembic n'a été lancé.

- Configuration dans Compose et dans le conteneur : jeton toujours non configuré, longueur 0.
- `GET /health/ready` : HTTP 200 ; API `healthy`.
- `GET /api/v1/opportunities?limit=1&offset=0` sans Bearer : HTTP 200, une fiche.
- OpenAPI expose toujours `OpportunityCatalogServiceBearer`.
- IDs et heures de démarrage de PostgreSQL, RabbitMQ, worker et scheduler inchangés.

Cette validation confirme le mode de compatibilité déployé. Le test du chemin 503 lorsqu'un bootstrap de sécurité manque est couvert par la suite de routes isolée ; l'API live démarre bien avec son bootstrap configuré.


## 10. Intégration Bearer côté EventLink — 27 décembre 2026

Le dépôt EventLink a été mis à jour après l'ajout du garde-fou dans l'Agent :

- `backend/app/config/settings.py` lit `OPPORTUNITY_AGENT_SERVICE_TOKEN`.
- `backend/app/services/opportunity_agent_client.py` centralise les en-têtes HTTP et n'ajoute jamais de Bearer si la variable est vide.
- `backend/app/routes/opportunity_routes.py` utilise le helper pour le proxy public authentifié par JWT EventLink.
- `backend/app/services/agent_service.py` utilise le même helper pour l'appel du catalogue par Akin.
- Les tests vérifient la présence exacte de `Authorization: Bearer ...` dans les deux appels et le maintien du mode sans Authorization quand aucun secret n'est configuré.

Validation ciblée EventLink : **21 tests réussis** dans l'environnement temporaire hors ligne. Validation complète ensuite dans l'environnement Python Linux du backend : **30 tests réussis, 40 avertissements de dépréciation, aucun échec**. Ruff ciblé, formatage des nouveaux fichiers, compilation et vérification des espaces Git réussis.

Commits EventLink : `4df9707` (configuration et helper commun), `67ffa86` (propagation dans les deux consommateurs), `ccdf91b` (tests de propagation). Aucun push ni PR.

Le dépôt EventLink conserve neuf fichiers modifiés localement qui n'appartiennent pas à cette intégration ; ils n'ont été ni modifiés, ni indexés, ni commités dans cette tranche. Les deux dépôts restent locaux, sans push. Le secret partagé demeure désactivé côté Agent et côté EventLink.
