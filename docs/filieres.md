# Les filières

Une filière est un fichier `filieres/<nom>.toml`. Il décrit quatre choses, sans une ligne de code :

| Clé | Rôle |
|---|---|
| `dossiers` | l'arborescence créée par `cartable init` |
| `mots_cles_evaluations` | les mots de ton emploi du temps qui veulent dire « évaluation » |
| `consignes` | deux ou trois phrases données à Claude quand il écrit une fiche |
| `[gabarits.*]` | les rubriques de tes fiches |

Choisis la filière dans `config.toml` : `filiere = "droit"`.

## Les modèles fournis

| Fichier | Pour qui | Arborescence | Gabarits en plus |
|---|---|---|---|
| `generique` | tout le monde | un dossier par matière | `cours`, `exercices` |
| `bts-btsa` | BTS, BTSA, alternance | matières, CCF, stage | |
| `droit` | licence de droit | semestre › matière › CM / TD / Arrêts | `arret` (fiche d'arrêt) |
| `medecine-pass-las` | PASS, L.AS | UE, tutorat, annales | quiz en vrai / faux |
| `medecine-externat` | DFASM (R2C) | disciplines, LCA, ECOS, EDN | `item` (rang A / B), `ecos` |
| `licence` | licences générales | semestre › UE › CM / TD / TP | |
| `but` | BUT en IUT | ressources, SAÉ, portfolio | |
| `prepa` | CPGE | cours, TD, DM-DS, colles | |
| `vierge` | à copier | vide | |

Ces modèles donnent une structure de départ. Ils n'ont pas tous été relus par un étudiant de la filière : les noms
d'UE, de disciplines et de matières sont des exemples à remplacer par les tiens.

## Comment marchent quelques filières

### Droit
Les cours magistraux (CM) se font en amphi ; les travaux dirigés (TD) suivent une plaquette par séance, avec
des arrêts à ficher et un exercice à préparer : commentaire d'arrêt, cas pratique ou dissertation. Les galops d'essai
sont des épreuves blanches en cours de semestre. Le gabarit `arret` reprend les rubriques classiques de la fiche
d'arrêt : faits, procédure, prétentions, problème de droit, solution, portée.

### Médecine, deuxième cycle
Depuis la réforme du deuxième cycle (R2C), le programme national est une liste d'items.
Chaque connaissance est de rang A (à maîtriser par tous) ou de rang B (plus spécialisée). Les épreuves nationales sont
les EDN pour les connaissances et les ECOS pour la clinique. Le gabarit `item` sépare rang A et rang B, mais seulement
quand le document le dit. Le gabarit `ecos` sert pour une station ou une grille.

### PASS / L.AS
Des UE denses, évaluées surtout par QCM. La consigne de la filière demande à Claude d'écrire le quiz
sous forme d'affirmations vraies ou fausses.

### Prépa
En plus des cours : devoirs maison, devoirs surveillés et colles hebdomadaires, annoncées par un programme de
colle.

### BUT
Le programme est découpé en ressources (R1.01…) et en SAÉ, des projets évalués.

## Partir d'un modèle et l'adapter

1. Copie le plus proche à côté de ton `config.toml` : `cp filieres/droit.toml ma-filiere.toml`. Les fichiers `ma-*.toml`
   sont ignorés par git : ta version reste chez toi tant que tu ne la proposes pas dans `filieres/`.
2. Change `dossiers` pour coller à ton semestre. Les sous-dossiers s'écrivent avec `/`.
3. Dans `config.toml` : `filiere = "ma-filiere.toml"`.
4. `cartable init` crée les dossiers qui manquent. Il ne supprime jamais rien.
5. Dis où va chaque matière avec des règles `[[matieres]]` dans `config.toml`.

`herite = "generique"` en tête du fichier te donne les gabarits `cours` et `exercices` sans les recopier.

## Écrire un gabarit de fiche

Un gabarit est une liste de sections, dans l'ordre où elles apparaissent dans la fiche :

```toml
[gabarits.arret]
quand = "une décision de justice à ficher"     # dit à Claude quand le choisir
quiz_min = 3
quiz_max = 6
sections = [
  { cle = "faits", titre = "Faits", type = "points", obligatoire = true, aide = "qualifiés juridiquement" },
  { cle = "solution", titre = "Solution", type = "renvois", obligatoire = true },
]
```

| `type` | Contenu | Vérification |
|---|---|---|
| `points` | une liste de phrases | aucune |
| `definitions` | des couples terme / définition | aucune |
| `renvois` | page + citation + texte | la citation doit se trouver à cette page |
| `exercices` | texte, avec ou sans page | vérifié seulement s'il y a une page |

Options d'une section : `obligatoire` (la fiche est refusée si elle est vide), `vide` (texte affiché quand elle est
vide ; sans lui, une section vide n'apparaît pas), `niveau = 2` (sous-partie), `intro`, `aide` (indication pour Claude).

Options d'un gabarit : `quiz_min`, `quiz_max`, `titre_quiz`, et `ou_relire = "classeur"` pour que le corrigé renvoie au
classeur papier plutôt qu'à une page du fichier (feuilles d'exercices).

Le quiz reste toujours la dernière partie, et son corrigé un fichier à part : c'est ce qui permet à « quiz » et à
`00-A-REVOIR` de marcher.

Vérifie ton gabarit avec `cartable consignes` : il doit apparaître avec ses sections. Puis fais une fiche d'essai :
`cartable fiche ma-fiche.json --apercu essai/`.

## Proposer ta filière

Ouvre une demande « Nouvelle filière », ou envoie directement ton fichier dans `filieres/`. Le test
`tests/test_parcours.py` vérifie tout seul que chaque fichier de ce dossier se charge.
