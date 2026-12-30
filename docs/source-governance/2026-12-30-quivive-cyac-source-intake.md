# QuiVive Global — revue d'admission de la source CYAC

**Date de revue :** 30 décembre 2026  
**Source candidate :** Continental Youth AI Challenge 2026–2027 (CYAC)  
**État :** **BLOQUÉ — autorisation écrite requise avant toute utilisation publique ou commerciale dans EventLink/Akin**  
**Enregistrement dans le registre opérationnel :** aucun  
**Connecteur :** aucun  
**Scope approuvé :** aucun

## 1. Objet de la revue

EventLink a préparé un raccord Flutter strictement limité au domaine de la campagne CYAC et garde son verrou de publication fermé. Cette revue détermine si la source peut être admise dans le réseau de découverte et, séparément, si des informations de cette source peuvent être présentées dans le produit public EventLink.

Les pages officielles du concours permettent de confirmer certains faits de l'appel. Leur accessibilité ne constitue pas une permission de les extraire, de les stocker, de les analyser automatiquement, de les afficher dans une application tierce ou d'établir des liens profonds.

## 2. Faits publics relevés — sans droit de réutilisation implicite

La page officielle CYAC présente un concours d'innovation IA portant sur les problèmes et marchés africains. Elle annonce notamment :

- les candidatures ouvertes aux personnes de moins de 40 ans, quelle que soit leur nationalité ;
- les candidatures individuelles ou en équipe, sous réserve de la condition d'âge pour chaque membre ;
- une participation annoncée gratuite et une candidature par candidat ;
- une date de clôture au **28 février 2027 à 23 h 59 GMT+1** ;
- neuf catégories thématiques.

Ces éléments ont été consultés pour vérifier la pertinence de la piste. Ils ne doivent pas être propagés comme une fiche publique EventLink tant que les droits de réutilisation n'ont pas été clarifiés et approuvés.

## 3. Conditions d'utilisation repérées

### 3.1 Conditions générales du site QuiVive Global

La page « Terms of Use » publiée sur le site de QuiVive indique que les contenus du site appartiennent à QuiVive ou à des tiers et sont protégés. Elle autorise le téléchargement ou l'impression de pages individuelles sous réserve de conserver les mentions de propriété, mais indique aussi qu'une autorisation écrite préalable est requise pour reproduire, transmettre, modifier, « link into » ou utiliser le site à des fins publiques ou commerciales.

**Référence vérifiée :** https://www.quiviveglobal.com/termsofuse  
**Limite d'interprétation :** la page identifie le site opéré par QuiVive Global Advisory LLC, mais ne précise pas explicitement dans le texte consulté si les restrictions s'étendent contractuellement au sous-domaine de campagne cyaclive.quiviveglobal.org. Il ne faut ni présumer qu'elles ne s'appliquent pas, ni prétendre avoir établi leur portée juridique. Une confirmation écrite de QuiVive est nécessaire.

### 3.2 Conditions spécifiques du concours CYAC

La FAQ CYAC indique que les conditions du concours gouvernent notamment la propriété intellectuelle, les licences et la commercialisation des soumissions. La page « Eligibility & rules » indique que la copie des conditions peut être demandée à l'équipe du concours à l'adresse cyacsupport@quiviveglobal.org.

Ces dispositions concernent en premier lieu les droits des participants sur leurs projets soumis. Elles ne constituent pas une licence pour EventLink de réutiliser les pages du concours, ses textes, ses images, son identité graphique ou ses données dans son propre service.

**Références consultées :**
- https://cyaclive.quiviveglobal.org/faq/
- https://cyaclive.quiviveglobal.org/rules/
- https://cyaclive.quiviveglobal.org/guidelines/

### 3.3 Distinction obligatoire

Trois questions ne doivent pas être confondues :

1. les faits de l'annonce sont-ils vérifiables et pertinents pour un candidat ?
2. EventLink possède-t-il les droits permettant l'accès automatisé, le traitement et la conservation des données concernées ?
3. EventLink possède-t-il les droits permettant l'affichage public/commercial de ces informations, leur attribution et le lien vers la campagne ?

La vérification du premier point ne répond pas aux deux suivants. La licence du modèle d'image utilisé pour produire l'illustration V3 ne répond pas davantage aux questions relatives aux droits sur la source CYAC ou sur les éléments de marque de QuiVive.

## 4. Décision opérationnelle

**Ne pas activer cette source à ce stade.** En attendant une clarification écrite et une revue propriétaire :

- ne pas créer d'enregistrement APPROVED ni de grant de source ;
- ne pas configurer de connecteur RSS, API, crawler ou collecte persistante ;
- ne pas utiliser Tavily ou un autre fournisseur de recherche comme contournement des conditions du site cible pour intégrer les contenus de la source au produit ;
- ne pas persister de fiche CYAC dans le catalogue EventLink ;
- ne pas afficher publiquement la fiche, ses métadonnées dérivées, ses textes, son lien de campagne, ses images ou son identité graphique ;
- ne pas ouvrir le verrou cyacPublicationApproved de l'application Flutter.

L'illustration V3 reste un candidat technique non publié. Elle n'est pas incluse dans les assets Flutter ni dans le binaire mobile. La recherche du catalogue EventLink effectuée le 30 décembre 2026 n'avait retourné aucune fiche CYAC ; aucune entrée manuelle ne doit être créée pour contourner les autorisations.

## 5. Preuves écrites nécessaires avant une nouvelle décision

Demander à QuiVive/CYAC :

1. une copie des conditions générales complètes du concours et de toute politique de confidentialité/usage applicable au site de candidature ;
2. la confirmation explicite que les conditions générales du site quiviveglobal.com s'appliquent ou non au sous-domaine cyaclive.quiviveglobal.org ;
3. une autorisation écrite couvrant précisément EventLink/Akin et son usage public/commercial, notamment la découverte, l'extraction automatisée, le traitement assisté par IA, le stockage des champs approuvés, l'affichage des titres et métadonnées, la conservation des dates/prix, l'attribution, les liens vers les pages de campagne et l'usage d'une illustration éditoriale générée ;
4. les éventuelles restrictions sur la marque, le logo, les captures, images, textes et liens profonds ;
5. les règles d'accès automatisé, les quotas, la fréquence, les obligations d'attribution, de correction/suppression et la durée de l'autorisation ;
6. le nom de l'entité juridique qui accorde la permission et la personne autorisée à l'engager.

Aucun courriel, formulaire ou autre contact externe n'a été envoyé par cette revue. L'adresse de support ci-dessus est un point de contact publié par l'organisateur, pas une autorisation ni une preuve qu'une demande a été reçue.

## 6. Conditions de reprise technique

Après réception et examen des documents :

1. consigner la preuve de permission et son périmètre exact ;
2. enregistrer la source via le workflow authentifié de gouvernance, initialement en REVIEW_REQUIRED ;
3. obtenir une décision d'approbation couvrant exactement les méthodes, opérations, types MIME, finalités, hôtes et champs autorisés ;
4. ne développer ou configurer un connecteur que si le mode d'accès est explicitement autorisé et techniquement supporté ;
5. obtenir une fiche canonique dans le catalogue, sans injection manuelle ;
6. effectuer les revues humaine, factuelle, visuelle et de droits de l'asset ;
7. ouvrir le verrou de publication dans un changement versionné distinct, puis tester le rendu mobile.

Une permission d'afficher des métadonnées ne vaut pas automatiquement permission d'extraire tout le site, d'utiliser des logos ou de publier des images. Chaque scope doit correspondre à la preuve écrite reçue.

## 7. Références officielles consultées le 30 décembre 2026

- QuiVive Global — Terms of Use : https://www.quiviveglobal.com/termsofuse
- QuiVive Global — Contact : https://www.quiviveglobal.com/contact
- CYAC — page officielle : https://cyaclive.quiviveglobal.org/
- CYAC — FAQ : https://cyaclive.quiviveglobal.org/faq/
- CYAC — Eligibility & rules : https://cyaclive.quiviveglobal.org/rules/
- CYAC — How to enter : https://cyaclive.quiviveglobal.org/guidelines/

---

**Conclusion :** CYAC est une opportunité réelle et potentiellement pertinente à signaler aux utilisateurs, mais la source n'est pas autorisée pour une intégration publique EventLink sur la base des éléments actuellement disponibles. La prochaine étape est l'obtention d'une permission écrite claire, pas un changement de code qui contournerait ce blocage.
