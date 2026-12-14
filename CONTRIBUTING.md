# Contribuer au projet

Merci de contribuer à EventLink Opportunity Agent. Le dépôt est développé progressivement à partir du document de conception [`docs/CONCEPTION_AGENT.md`](docs/CONCEPTION_AGENT.md). Les changements doivent respecter les responsabilités des stacks et les frontières de dépendances approuvées.

## Avant de commencer

1. Lire le [README](README.md) et les décisions de conception correspondant au changement.
2. Vérifier que la branche `main` est à jour et que l'arbre de travail est propre.
3. Créer une branche de travail explicite à partir de `main` pour une évolution indépendante.
4. Vérifier les critères d'acceptation et les dépendances réellement concernées avant de modifier le code.

## Organisation du code

- `backend/` contient le projet Python et les tests du backend.
- `infrastructure/` contient les définitions reproductibles des services et de leur exécution.
- `docs/` contient les décisions et la documentation du projet.
- `scripts/` contient des commandes d'automatisation courtes, sans logique métier réutilisable.
- `.github/` contient les workflows et modèles GitHub.

Les stacks ne doivent pas être mélangées. Le domaine ne dépend pas des frameworks ou adaptateurs. Les cas d'utilisation dépendent du domaine et de ports applicatifs ; les adaptateurs concrets sont assemblés au point de composition prévu. Consulter les sections 18.1 à 18.23 du document de conception avant d'ajouter un module ou une dépendance.

## Commits

Utiliser des messages courts et explicites, avec un type conventionnel :

- `feat:` nouvelle capacité fonctionnelle ;
- `fix:` correction de comportement ;
- `test:` ajout ou amélioration de tests ;
- `docs:` documentation ;
- `refactor:` restructuration sans changement fonctionnel voulu ;
- `build:` dépendances, packaging ou construction ;
- `ci:` automatisation et intégration continue ;
- `chore:` maintenance non fonctionnelle.

Un commit doit représenter une unité cohérente et vérifiable. Préférer plusieurs commits atomiques lorsque les changements peuvent être validés indépendamment, mais ne pas fractionner artificiellement une seule modification. Ne jamais commiter un état volontairement cassé, des secrets, des caches, des environnements virtuels ou des données locales.

## Vérifications avant publication

Pour chaque changement :

1. relire le diff et vérifier qu'il ne contient que les fichiers concernés ;
2. exécuter les tests et contrôles pertinents disponibles ;
3. exécuter `git diff --check` ;
4. vérifier `git status` et le contenu exact du commit ;
5. publier la branche et vérifier que la référence distante correspond au commit attendu.

Les commandes exécutables du backend et de l'infrastructure seront documentées ici au fur et à mesure que ces outils seront installés et validés. Ne pas présenter une commande non testée comme procédure opérationnelle.

## Tests et données

Les tests doivent être déterministes autant que possible et utiliser des données synthétiques. Les appels aux fournisseurs payants et à EventLink réel sont simulés par défaut. Toute campagne réelle nécessite une autorisation, des identifiants fournis hors dépôt et un budget explicite. Toute correction de bug doit inclure un test de non-régression adapté.

## Intégrations externes

Ne pas inventer d'endpoints, de schémas ou de comportements distants d'EventLink. Les contrats réels doivent être confirmés par le projet propriétaire. Les connecteurs de sources ne sont activés qu'après validation de leur gouvernance, méthode d'accès, permissions, conditions, quotas et limites.

## Revue

Une évolution est prête à être intégrée lorsque son objectif est clair, que ses responsabilités sont respectées, que les contrôles appropriés passent et que les limites restantes sont signalées. Les changements d'architecture ou de contrat doivent mettre à jour le document de conception avant de devenir la nouvelle référence.
