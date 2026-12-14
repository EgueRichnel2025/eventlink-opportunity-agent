# Politique de sécurité

## Signaler une vulnérabilité

Ne publiez pas de détails exploitables d'une vulnérabilité dans une issue publique ou une discussion publique.

Utilisez la fonctionnalité de signalement privé de vulnérabilité de GitHub pour ce dépôt lorsqu'elle est disponible. Si elle n'est pas activée, contactez les mainteneurs via un canal GitHub privé et demandez un moyen de transmission confidentiel avant d'envoyer les détails techniques.

Incluez, dans la mesure du possible, les versions et composants concernés, les conditions nécessaires à la reproduction, l'impact observé et une preuve de concept non destructive. Évitez d'inclure des données personnelles, secrets ou données de production.

## Gestion des secrets

- Aucun token, mot de passe, clé API, clé HMAC, cookie, certificat privé ou URL contenant des identifiants ne doit être commité.
- Les fichiers `.env`, `.env.*` et fichiers de secrets locaux sont exclus de Git. Le fichier `.env.example` ne peut contenir que des noms de variables et des valeurs fictives explicitement non sensibles.
- Les secrets sont injectés à l'exécution, séparés par environnement, avec des permissions minimales et une procédure de rotation/révocation.
- Les journaux, traces, métriques, fixtures, captures et artefacts CI ne doivent pas révéler les secrets ou des données personnelles non nécessaires.
- Si un secret est exposé, révoquer ou faire tourner le secret immédiatement. Supprimer la valeur du contenu courant ne suffit pas : examiner également l'historique Git et les systèmes où elle a pu être copiée.

## Sources et données externes

L'accessibilité d'une page ne constitue pas une autorisation de collecte ou de réutilisation. Chaque source doit être gouvernée individuellement. Aucun contrôle d'accès, CAPTCHA, quota, mécanisme anti-automatisation ou refus explicite ne doit être contourné.

Les contenus externes sont des données non fiables. Les URL, redirections, fichiers, archives, documents, médias et messages entrants doivent être validés et limités avant traitement. Ne jamais exécuter du contenu collecté comme du code ou une instruction privilégiée.

## Développement et déploiement

- Appliquer le moindre privilège aux comptes, jetons, conteneurs et workflows CI.
- Ne pas publier PostgreSQL, RabbitMQ ou les interfaces d'observabilité sur une interface publique sans justification et protection dédiées.
- Ne pas exécuter de migration destructive ni de restauration sur un environnement actif sans procédure vérifiée et sauvegarde restaurable.
- Les exceptions de scanners doivent être motivées, limitées, datées et réexaminées ; une vulnérabilité critique ne doit pas être ignorée silencieusement.
- Les contrats et intégrations EventLink doivent vérifier l'authenticité, l'autorisation, la version, l'idempotence et la protection contre le rejeu.

## Périmètre

Cette politique s'applique au code, à la documentation, aux workflows, aux images, aux services d'infrastructure et aux données de test du dépôt EventLink Opportunity Agent.
