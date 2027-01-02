# Déploiement Render de l'API Opportunity Agent

## État de préparation — 1er janvier 2027

L'API Opportunity Agent n'est pas encore déployée dans l'espace Render inspecté.
Aucune instance PostgreSQL Render n'y est disponible. Le déploiement de l'API
n'est donc pas possible avant de provisionner et configurer sa base PostgreSQL.
L'API locale Docker répond actuellement `{"status":"ready"}` sur
`/health/ready`.

## Architecture minimale pour EventLink

Pour exposer uniquement les endpoints de catalogue et d'inspection officielle
à EventLink, le premier déploiement peut se limiter à :

1. Une base PostgreSQL dédiée à Opportunity Agent, version 18, dans la région
   Ohio. Ne pas réutiliser la base MongoDB d'EventLink : les stockages et les
   modèles sont différents.
2. Un service Render Web pour l'API FastAPI, relié à cette base PostgreSQL.
3. Un job de migration Alembic exécuté avant la première mise en service et à
   chaque déploiement nécessitant un changement de schéma.

Le worker Dramatiq, RabbitMQ et le scheduler de découverte du dépôt Agent ne
sont pas nécessaires au premier raccordement des endpoints de lecture. Ils
pourront être déployés séparément si l'automatisation complète du catalogue est
ensuite décidée.

## Configuration du service API

| Paramètre | Valeur |
| --- | --- |
| Type | Web Service |
| Dépôt | `https://github.com/EgueRichnel2025/eventlink-opportunity-agent` |
| Branche | `main`, après intégration explicite des commits requis |
| Root Directory | `backend` |
| Runtime | Docker |
| Dockerfile Path | `Dockerfile` |
| Docker Build Context | `.` (relatif à `backend`) |
| Docker Start Command | `uvicorn --factory opportunity_agent.api.app:create_app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/health/ready` |
| Région | Ohio |
| Instances initiales | Une |

Le Dockerfile existant contient par défaut la commande du scheduler. Il faut
impérativement surcharger la commande de démarrage pour le service Web API avec
la commande Uvicorn ci-dessus. Le chemin du Dockerfile et son contexte doivent
être configurés en cohérence avec le `Root Directory`.

## Variables et secrets

Variables API minimales :

- `EVENTLINK_DATABASE_URL` : URL PostgreSQL Render avec driver Psycopg 3
  (`postgresql+psycopg://...`). Utiliser l'adresse privée de la base dans la
  même région, si disponible.
- `OPPORTUNITY_CATALOG_SERVICE_TOKEN` : secret aléatoire partagé avec
  `OPPORTUNITY_AGENT_SERVICE_TOKEN` côté EventLink. Au moins 32 caractères ASCII,
  sans espaces ; générer un nouveau jeton pour la production.
- `OFFICIAL_OPPORTUNITY_PROVIDERS` : JSON de bindings explicites source-ID /
  hostname exact. Laisser vide tant que chaque fournisseur n'a pas été approuvé
  et vérifié. Ne jamais utiliser de wildcard.
- `OBSERVABILITY_DEPLOYMENT_ENVIRONMENT=production`.

Les paramètres OIDC/JWKS, d'identité propriétaire et les autres connecteurs
peuvent être configurés séparément selon les endpoints utilisés. Ne pas ajouter
les secrets de développement ni les fichiers `.env` dans Git. Le service API
ne doit pas exposer publiquement les endpoints administratifs sans configuration
d'authentification et de gouvernance adéquate.

## Migrations et contrôles

Avant d'exposer le service :

1. Créer la base et sauvegarder ses identifiants dans Render Environment.
2. Exécuter `alembic upgrade head` depuis le même build Docker, avec
   `EVENTLINK_DATABASE_URL` configurée. Ne pas lancer deux migrations
   concurrentes.
3. Démarrer l'API avec Uvicorn et vérifier `/health/live` puis `/health/ready`.
4. Tester les endpoints de catalogue avec un Bearer token invalide (attendu :
   refus) puis avec le jeton de service prévu (attendu : réponse autorisée).
5. Tester l'inspection officielle uniquement sur des sources préenregistrées
   dont le hostname exact figure dans `OFFICIAL_OPPORTUNITY_PROVIDERS`.
6. Configurer EventLink avec l'URL HTTPS publique de l'API et le même secret.
7. Faire un test de bout en bout sur une opportunité explicitement autorisée,
   sans activer encore le worker de surveillance.

## Coûts et autorisations

La création d'une base PostgreSQL Render et d'un service Web peut entraîner des
frais selon les plans et la durée d'utilisation. Aucun service ni base ne doit
être créé et aucun déploiement ne doit être lancé sans validation explicite du
plan, du coût et de l'action par le propriétaire du projet.
