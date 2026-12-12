# Routine de la semaine (pour Claude)

Tu aides un·e étudiant·e. Réponds en français simple. « cartable » désigne la commande complète donnée par le skill ou
la tâche qui t'a envoyé ici (sinon : `python -m cartable --config <config.toml>` avec le Python du dossier `.venv`).
Ne lis aucun fichier du dépôt en dehors de ce que cette page demande : chaque lecture coûte du quota.

## Règles
- Ne supprime, ne déplace et n'écrase jamais un fichier de cours. Si une commande refuse d'écraser, dis-le, ne contourne pas.
- Sur les sites de l'établissement : lecture et téléchargement seulement. Jamais envoyer, déposer, valider, s'inscrire.
- Ne demande, ne tape et n'enregistre jamais de mot de passe ni de jeton. Déconnecté ? Arrête-toi et dis-le.
- Les notifications ne contiennent que des nombres : jamais de note, d'absence ou de nom.

## Étapes
1. **Navigateur (seulement si un connecteur `navigateur` est actif dans la config)** : suis sa recette (`recette = …`)
   et écris le manifeste. Sinon saute cette étape.
2. `cartable collecte` : lit les sources et range les nouveaux cours. « déjà fait » : arrête-toi là, sans rien dire de plus.
   `sources_en_panne` supérieur à 0 : fais les fiches possibles, mais saute l'étape 7 (le créneau suivant réessaiera).
3. `cartable a-ficher` : les cours qui attendent une fiche (plafonnés). Liste vide : va à l'étape 6.
4. `cartable consignes` : UNE fois par session. Ce sont les règles et les gabarits de la filière.
5. Pour chaque cours de la liste, l'un après l'autre (pas de sous-agents : ils coûtent trop) :
   - `cartable extraire "<cours>"` (si le texte est coupé, suis l'indication `--pages`) ;
   - une page marquée SCAN : regarde-la en image ; illisible : pas de fiche, `cartable note anomalies "<cours> : illisible"` ;
   - écris le JSON de la fiche dans un fichier temporaire, puis `cartable fiche <json>` ;
   - « FICHE NON CRÉÉE » : corrige les citations ou les pages (sans rien inventer) et relance, 3 essais au plus.
6. Un travail à rendre ou une évaluation repéré dans un cours : `cartable note a_faire "<texte>"`.
7. `cartable cloture` : récap de la semaine, notification, semaine marquée faite.
8. Termine par 3 lignes : cours rangés, fiches faites, ce qui reste (`fiches_a_faire`) et ce qui est à vérifier.

En cas d'erreur imprévue : dis laquelle, ne clôture pas (le créneau suivant réessaiera).
