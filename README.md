# cartable

Chaque semaine, cartable récupère les cours déposés par tes profs, les range dans tes dossiers, en fait des fiches de
révision avec un quiz, et te prévient sur ton téléphone. Il est pensé pour les étudiants qui ont Claude Pro : tout
ce qui peut se faire sans IA se fait sans IA, pour garder ton quota pour les fiches et les quiz.

```
 Moodle, ENT, emploi du temps iCal, dossier de dépôt
        │  (Python, 0 quota)
        ▼
 collecte ──► rangement ──► fiches + corrigés ──► récap de la semaine ──► notification
              Matière/AAAA-MM-JJ_titre.pdf   (Claude)                       « 3 cours récupérés, 3 fiches prêtes »
                                                  │
                                                  ▼
                                    « quiz » dans Claude ──► 00-A-REVOIR
```

## Ce que tu obtiens

- Tes cours rangés tout seuls : `Matière/2026-01-12_titre-du-cours.pdf`. Un fichier déjà récupéré n'est jamais repris,
  et rien n'est jamais écrasé ni supprimé.
- Une fiche Word par cours : L'essentiel, À relire, À refaire, Points à revoir, Quiz. Le corrigé est dans un fichier
  à part. Chaque numéro de page cité est vérifié : la phrase citée doit se trouver à cette page, sinon la fiche est refusée.
- Un récap par semaine : nouveaux cours, travail à faire, évaluations qui arrivent, emploi du temps de la semaine
  suivante, tes points faibles.
- Un quiz dans Claude : tu écris « quiz », il t'interroge. Ce que tu rates va dans `00-A-REVOIR.docx` et revient
  aux quiz suivants.
- Des modèles par filière : BTS/BTSA, droit, médecine (PASS/L.AS et externat), licence, BUT, prépa, et un modèle vierge.

## Ce qu'il te faut

- Un ordinateur avec Python 3.11 ou plus (`python3 --version` pour vérifier) et git.
- Claude Code (inclus dans Claude Pro) pour les fiches et les quiz. Sans Claude, la collecte, le rangement et le récap
  marchent quand même.
- Facultatif : l'appli gratuite ntfy sur ton téléphone pour les notifications.

Testé sur macOS. Les tests automatiques tournent aussi sur Linux et Windows, mais personne n'a encore utilisé cartable
au quotidien sur Windows : dis-nous ce qui coince.

## Installation pas à pas

Ouvre un terminal (sur Mac : l'application « Terminal »).

```bash
git clone https://github.com/gabinlepge/cartable.git
cd cartable
python3 -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -e .
```

Tu dois maintenant pouvoir taper `cartable --help` et voir la liste des commandes. À chaque nouveau terminal, refais
`cd cartable` puis `source .venv/bin/activate`.

### Essai en 2 minutes, avec des données factices

```bash
cp config.exemple.toml config.toml     # Windows : copy config.exemple.toml config.toml
cartable init                          # crée le dossier demo-cours
cartable verifier                      # chaque connecteur actif doit répondre « OK »
cartable collecte                      # range le faux cours de biologie
cartable fiche exemples/fiche-exemple.json
cartable cloture                       # écrit le récap et marque la semaine comme faite
```

Regarde le dossier `demo-cours` : tu y trouves `Biologie/2026-01-12_la-photosynthese.pdf`, sa fiche dans
`Biologie/Fiches/`, le corrigé dans `Biologie/Fiches/Corriges/` et le récap dans `_Recap/`. Relance `cartable collecte` :
il répond « déjà fait cette semaine : rien à faire » et ne touche à rien.

Ici la fiche vient d'un exemple tout prêt. Avec tes vrais cours, c'est Claude qui l'écrit (voir « Avec Claude »).

## Configuration

Tout se règle dans `config.toml`, un fichier texte commenté ligne par ligne. Les points à changer en premier :

| Réglage | Ce que c'est | Exemple |
|---|---|---|
| `dossier` | où vivent tes cours | `"~/Cours"` |
| `filiere` | le modèle le plus proche de tes études | `"droit"` |
| `[planification]` | le rendez-vous de la semaine | `jour = "vendredi"`, `heure = "13:00"` |
| `[[matieres]]` | dans quel dossier va quelle matière | `si = "civil"`, `dossier = "S1/Droit civil/CM"` |
| `[[connecteurs]]` | d'où viennent tes cours | voir ci-dessous |
| `[regles]` | calculs dans les quiz, nombre de fiches par session, fiches en Markdown pour Obsidian ou Notion… | `fiches_markdown = true` |

Après chaque changement : `cartable init` (crée les dossiers qui manquent, ne supprime rien) puis `cartable verifier`.

Tes secrets (canal ntfy, jeton Moodle, adresse iCal) vont dans `secrets.toml`, jamais dans `config.toml`. Ces deux
fichiers sont ignorés par git : ils ne partent pas sur GitHub.

### Notifications sur ton téléphone

1. Installe l'appli ntfy (App Store ou Play Store), sans créer de compte.
2. Dans `config.toml`, mets `type = "ntfy"` sous `[notification]`, puis relance `cartable init`. Il crée `secrets.toml`
   avec un canal tiré au hasard, par exemple `cartable-3f9a…`.
3. Dans ntfy, touche **+**, tape ce nom de canal, puis **Subscribe**.

Le canal passe par un serveur public : cartable n'y envoie que des nombres (« 3 cours récupérés, 2 fiches prêtes »),
jamais de note ni de nom. Pour ne rien recevoir : `type = "aucune"` (c'est le réglage de l'essai).

## Brancher tes sources

Chaque source est un connecteur, que tu allumes avec `actif = true`. Tu peux en avoir plusieurs à la fois.

| Connecteur | Pour quoi | Ce qu'il apporte | Quota Claude |
|---|---|---|---|
| `ical` | emploi du temps ADE, Hyperplanning, Celcat, Google Agenda | semaine suivante, évaluations | 0 |
| `moodle` | Moodle, même derrière le CAS de ta fac | cours, devoirs à rendre | 0 |
| `dossier` | n'importe quoi : tu déposes les fichiers à la main | cours | 0 |
| `navigateur` | ENT sans export (Net-YParéo…) : Claude lit le site dans ton navigateur | cours, emploi du temps | oui |

Le détail de chacun, et comment trouver ton adresse iCal ou ton jeton Moodle : [docs/connecteurs.md](docs/connecteurs.md).

Ton mot de passe n'est jamais demandé par Claude ni écrit dans un fichier. Derrière un CAS, cartable utilise un jeton
Moodle ou une adresse iCal personnelle, que tu récupères toi-même une fois.

## Avec Claude

```bash
cartable installer-skills
```

Cette commande installe deux « skills » (des modes d'emploi que Claude Code lit quand il en a besoin). Ensuite, dans
Claude Code, depuis n'importe quel dossier :

- « fiches » : Claude écrit les fiches des cours déjà rangés (3 par session par défaut).
- « récupère mes cours » : la routine complète, collecte comprise.
- « quiz » : il t'interroge sur tes fiches, une question à la fois.
- « quiz sur mes ratés » ou « quiz de biologie » : seulement ce que tu as raté, ou une seule matière.
- « j'ai revu la question 3 de la photosynthèse » : elle sort de `00-A-REVOIR` sans repasser le quiz.
- « à revoir » : il te montre ce que tu as raté.

Claude suit [claude/PROCEDURE.md](claude/PROCEDURE.md), une page courte. Tu peux la lire pour savoir exactement ce qu'il fait.

## Programmer le rendez-vous de la semaine

```bash
cartable planification
```

La commande lit le jour et l'heure de ta config et affiche les lignes à copier :

1. Sans Claude (cron sur Mac et Linux, planificateur de tâches sur Windows) : `cartable hebdo` fait la collecte et
   le récap, sans dépenser de quota. Tu écris « fiches » dans Claude quand tu veux.
2. Avec Claude : si ton appli Claude propose les tâches programmées, crée-en une avec l'horaire et le texte affichés.
   Elle fait aussi les fiches, et dépense donc du quota à chaque passage.
3. Si ton ordinateur est éteint : un rappel « allume ton ordinateur » peut partir de ton fork GitHub. Dans ton fork,
   onglet *Settings › Secrets and variables › Actions* : crée le secret `CARTABLE_NTFY_CANAL` et les variables affichées
   par la commande (`CARTABLE_RAPPEL = oui`, etc.), puis active les workflows dans l'onglet *Actions*.

Si la semaine est déjà faite, tout s'arrête sans rien refaire : les relances ne créent jamais de doublon.

## Économiser ton quota Claude Pro

Sur Pro, l'usage est limité par tranche de 5 heures et par semaine, et Claude Code puise dans le même quota que
claude.ai. Lire un cours de 60 pages pour en faire une fiche est ce qui coûte le plus. Ce que cartable fait déjà :

- la collecte, le rangement, le récap et les notifications sont en Python : zéro quota ;
- Claude ne charge les consignes de fiche qu'au moment d'écrire (`cartable consignes`, une page) ;
- un cours est lu une seule fois, par morceaux de `max_caracteres_par_cours` s'il est long ;
- `max_fiches_par_session` plafonne le nombre de fiches d'un coup ;
- les pages citées sont vérifiées par un programme, pas par une relecture de Claude.

Ce que tu peux faire :

- Un sujet par conversation. Tape `/clear` avant « quiz » si tu viens de faire des fiches : l'historique est renvoyé
  à chaque message.
- Un modèle plus léger pour les fiches et les quiz : `/model sonnet`. Garde le plus gros modèle pour ce qui est dur.
- Vérifie ton quota avec `/usage` avant une grosse session.
- Fais les fiches utiles d'abord. Baisse `max_fiches_par_session` à 1 ou 2 en fin de semaine chargée.
- Limite les sources : sur Moodle, `cours = [...]` pour ne suivre que tes vraies matières.
- Évite le connecteur `navigateur` si un export iCal ou Moodle existe : piloter un site coûte bien plus que lire un fichier.
- Quiz courts : le skill demande 10 nouvelles questions par séance.
- Pas de PDF scannés si tu as le choix : une page en image coûte plus cher que du texte.

## Adapter à ta fac ou à ta filière

- Ajouter un connecteur pour ton ENT : copie `cartable/connecteurs/_modele.py`, remplis les fonctions utiles, teste avec
  `cartable verifier`. Guide : [docs/connecteurs.md](docs/connecteurs.md#écrire-le-connecteur-de-ta-fac).
- Ajouter une filière : copie `filieres/vierge.toml`, décris tes dossiers et tes rubriques de fiche. Aucun code à
  écrire. Guide : [docs/filieres.md](docs/filieres.md).
- Pas le temps de le faire toi-même ? Ouvre une demande : *Issues › New issue › Nouvelle fac* ou *Nouvelle filière*.

## Ce que cartable ne fera jamais

- Supprimer, déplacer ou écraser un de tes fichiers. Si un nom existe déjà, il s'arrête et le dit.
- Envoyer, déposer ou valider quoi que ce soit sur le site de ton établissement : lecture et téléchargement seulement.
- Demander ou enregistrer ton mot de passe.

Vérifie que le règlement de ton établissement autorise l'accès automatisé à ton propre compte. Les supports de cours
appartiennent à tes enseignants : garde-les pour toi, ne les publie pas.

## Limites connues

- Le connecteur Moodle a été testé sur un faux serveur, pas encore sur un vrai Moodle d'université.
- La recette Net-YParéo vient d'un seul CFA.
- Les fiches sont écrites par une IA à partir du seul document du prof. Elles signalent ce qui leur paraît douteux,
  mais elles peuvent se tromper : en cas de doute, c'est le cours qui a raison.
- Les fiches sont en Word (.docx). Pages, LibreOffice et Google Docs les ouvrent.

## Responsabilité

cartable est fourni tel quel, sans garantie (voir la [licence](LICENSE)). Chacun l'utilise sur ses propres comptes et
reste responsable de respecter le règlement de son établissement et les conditions d'utilisation de ses plateformes.
Relis toujours une fiche avant de t'en servir pour réviser : elle peut contenir des erreurs.

## Licence

[MIT](LICENSE). Tu peux forker, modifier et redistribuer. Pour contribuer : [CONTRIBUTING.md](CONTRIBUTING.md).
