# EventLink / Akin — audit du registre d'autorisations des sources

**Date de vérification :** 28 décembre 2026
**Méthode :** lecture directe des tables PostgreSQL `source_authorizations`, `source_authorization_versions` et `source_operational_states`, puis comparaison aux dossiers de gouvernance et connecteurs présents dans le dépôt.
**Périmètre :** état enregistré et état technique. Cet audit ne crée aucun grant, n'active aucune source et ne remplace pas l'examen contractuel des conditions fournisseur.

## État réel du registre

| Source | Révision / gouvernance | Scope enregistré | État opérationnel | Conclusion |
|---|---|---|---|---|
| Grants.gov Public Opportunities API | v3 `APPROVED` | `DISCOVER`, `FETCH_DETAILS`, `ANALYZE_CONTENT`, `STORE_CONTENT`, `REDISTRIBUTE_CONTENT` ; `OFFICIAL_API`, JSON, `opportunity_discovery` | `ENABLED` | Source intégrée et autorisée dans les limites du scope et des conditions référencées. Revue due le 20 mars 2027. |
| European Commission Funding & Tenders Portal — public Search API | v2 `APPROVED` | `DISCOVER`, `ANALYZE_CONTENT`, `STORE_CONTENT` ; `OFFICIAL_API`, JSON, `opportunity_discovery` | `ENABLED` | Collecte et stockage de métadonnées limités approuvés ; redistribution du contenu absent du scope. Ne pas publier les fiches source dans le catalogue public sur ce seul grant. Revue due le 27 mars 2027. |
| Tavily Search API | v2 `APPROVED` | `DISCOVER` seulement ; `SEARCH_PROVIDER`, JSON, `opportunity_discovery` | `ENABLED` | Recherche Web transitoire ; aucune autorisation de stockage durable, analyse de contenu, redistribution ou dérivation ajoutée par le registre. Le endpoint Agent a été appelé réellement le 28 décembre avec une requête FR, HTTP 200 et 5 résultats ; la réponse indique `persisted=false` et `results_are_verified_opportunities=false`. Le contrat client et l'orchestration Akin sont testés hors ligne ; le service API EventLink n'était pas lancé pour un test live Akin→Agent complet lors de cette session. |
| Brave Search API | v2 `APPROVED` | `DISCOVER` seulement ; `SEARCH_PROVIDER`, JSON, `opportunity_discovery` | Aucun état opérationnel | Enregistrement de gouvernance ne vaut ni contrat fournisseur, ni autorisation de stockage/redistribution, ni connecteur. Reste inactif : pas d'adaptateur configuré, et les termes/conditions de facturation et d'affichage nécessitent encore une décision. |
| X API — Recent Search | v2 `APPROVED` | `DISCOVER` seulement ; `SEARCH_PROVIDER`, JSON, `opportunity_discovery` | Aucun état opérationnel | Ne pas activer : scope de découverte seul, aucune autorisation de conservation/redistribution, pas de connecteur opérationnel démontré et coût à contrôler. |
| zitadel-auth-check | v1 `REVIEW_REQUIRED` | Aucun scope approuvé | Aucun état opérationnel | Source de diagnostic d'authentification ; ne doit pas être utilisée comme source d'opportunités. |

## Règles d'application confirmées dans le code

- `SourceUsagePolicy.evaluate` refuse une source sans autorisation, non approuvée, dont la revue est échue, non opérationnelle pour une opération nécessitant l'accès, ou dont le scope exact ne couvre pas méthode, opération, type MIME et finalité.
- La présence d'un connecteur ou l'accessibilité HTTP ne crée pas de grant.
- L'enregistrement `APPROVED` de Brave/X/Tavily ne permet que le scope précis indiqué ; il n'autorise pas automatiquement l'analyse, le stockage, la réutilisation dérivée ou la redistribution des résultats.
- Les grants d'autorité par champ, nécessaires pour traiter les valeurs d'une source comme preuves faisant autorité, sont distincts du scope d'utilisation. Aucun des six enregistrements courants n'a de grant de champ (`authoritative_fields=[]`).
- Les grants fictifs du test Stage C sont limités à la base et aux fixtures de test ; ils n'ont pas été enregistrés dans le registre opérationnel.

## Sources candidates non autorisées / à traiter séparément

- **DBAU Bénin :** revue existante identifie une restriction explicite de reproduction/redistribution et conclut qu'un accord écrit doit précéder l'ingestion, le stockage, l'analyse IA ou l'affichage. Aucun contact n'a été envoyé.
- **EURAXESS :** aucun endpoint public de lecture ou flux ouvert identifié dans la revue ; le mécanisme XML documenté est un flux entrant de publication, pas une API de lecture. Pas de scraping durable ni reverse engineering.
- **Opportunity Desk / Opportunities for Africans :** flux RSS techniquement accessibles mais droits de stockage, analyse et redistribution non établis. Pas d'activation.
- **Union africaine Careers / UNESCO :** accès automatisé persistant à examiner ; les conditions et restrictions décrites dans la revue ne permettent pas de présumer un droit de collecte.
- **Brave / Exa / Serper :** les revues existantes identifient des restrictions de rétention, de présentation ou de service B2C et/ou des conditions de paiement. Aucun nouvel adaptateur ni appel fournisseur n'a été réalisé dans cet audit.

## Décisions et prochaines actions

1. Garder le worker Stage C opérationnel non configuré pour l'enforcement et ne pas élargir le catalogue public.
2. Compléter un test live Akin API→Agent→Tavily lorsque l'API EventLink est disponible, en mode transitoire et sans persistance ; vérifier que la réponse reste liée aux URLs originales et que l'échec fournisseur est proprement géré. Le test Agent direct a déjà réussi ; les tests Akin de contrat/orchestration sont hors ligne.
3. Si un futur usage de Tavily nécessite une opération plus large que `DISCOVER`, arrêter et demander une nouvelle décision de gouvernance, sans étendre le scope automatiquement.
4. Pour toute nouvelle source (DBAU, EURAXESS, RSS tiers, Brave, X, Exa, Serper), documenter d'abord les conditions d'accès, de stockage, d'analyse, de conservation, d'attribution et de redistribution ; ne créer ou modifier les grants qu'après preuve suffisante et décision explicite.
5. Ne pas envoyer de demande, email ou formulaire externe sans instruction explicite de l'utilisateur.

## Preuve d'exécution

L'état des six sources a été lu directement dans PostgreSQL `eventlink` le 28 décembre 2026. Cette note est un relevé d'audit documentaire : elle n'a effectué aucune écriture SQL, modification `.env`, activation de connecteur, mise en file de tâche, requête vers fournisseur externe, ni déploiement.
