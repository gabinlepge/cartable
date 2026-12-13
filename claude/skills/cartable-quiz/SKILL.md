---
name: cartable-quiz
description: Quiz de révision sur les fiches de cours (cartable). À utiliser quand l'utilisateur écrit « quiz », « interroge-moi », « fais-moi réviser », « quiz sur mes ratés », « quiz de <matière> », « j'ai revu … », ou demande ce qu'il doit revoir (« à revoir », « mes points faibles »).
---

# Quiz

Français simple. Partout ci-dessous, « cartable » veut dire cette commande complète :
`{CARTABLE}`
Ne lis aucun autre fichier : tout ce qu'il faut est dans la sortie des commandes.

## Il demande seulement ce qu'il doit revoir
`cartable a-revoir`, puis ouvre le fichier `00-A-REVOIR.docx` indiqué et résume-le en 3 lignes.

## Il dit qu'il a revu un point
Retrouve son n° (`…#3`) dans `00-A-REVOIR.docx`, demande-lui de confirmer, puis `cartable quiz-revu <n°>`.

## Il écrit « quiz »
Sur ses ratés seulement : ajoute `--rates`. Sur une matière : ajoute `--matiere <nom>`.
1. `cartable quiz-preparer --nombre 10 > "$(mktemp)"`, puis lis ce fichier : les questions (nouvelles fiches + 1 ou 2 « rappel »
   d'anciennes questions ratées). Liste vide : dis-le et propose « à revoir ».
2. Pose les questions **une par une**. Ne montre jamais la réponse avant la sienne.
3. Après chaque réponse : juste, faux ou incomplet ; pourquoi (champs `reponse` et `pourquoi`, rien de tête) ; où relire (`ou_relire`).
4. Réponse fausse : repose la question **reformulée** plus tard dans la séance. La note gardée est celle de la première réponse.
5. À la fin : bilan (acquis, ce qui pèche, sur quoi se concentrer). Écris dans un fichier temporaire
   `{"reponses": [{"id": "…", "juste": true, "donnee": "sa réponse"}], "bilan": "…"}` puis `cartable quiz-enregistrer <fichier>`.
6. Termine toujours par : « Tes points à revoir sont dans 00-A-REVOIR, le premier fichier de ton dossier de cours. »
