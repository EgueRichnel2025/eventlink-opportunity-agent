# Identité des commits Git

Dans ce dépôt, chaque nouveau commit doit utiliser exactement l'identité suivante pour
son auteur **et** son committer :

```text
Richnel EGUE <richnelegue@gmail.com>
```

Configurer le dépôt local (sans modifier la configuration Git globale) :

```bash
git config --local user.name "Richnel EGUE"
git config --local user.email "richnelegue@gmail.com"
git config --local user.useConfigOnly true
git config --local core.hooksPath .githooks
```

Le hook `.githooks/pre-commit` appelle
`scripts/development/verify_git_identity.sh`. Il vérifie les identités effectives
renvoyées par `git var GIT_AUTHOR_IDENT` et `git var GIT_COMMITTER_IDENT`, y compris
les éventuelles surcharges par variables d'environnement. Un commit est bloqué si
l'une des deux identités diffère. Le script peut aussi être lancé manuellement.

Cette règle protège les nouveaux commits sur ce clone. Elle ne réécrit pas l'historique
existant et ne modifie pas les identités des commits déjà créés.
