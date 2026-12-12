# Les connecteurs

Un connecteur lit une source et rend trois choses possibles : des documents, des séances d'emploi du temps, des
devoirs à rendre. Il ne fait que lire. Chaque connecteur est un fichier de `cartable/connecteurs/`, activé par un bloc
`[[connecteurs]]` dans `config.toml`. Après chaque réglage : `cartable verifier`.

## Lequel choisir ?

1. Ta fac a Moodle : connecteur `moodle`.
2. Ton emploi du temps a un export iCal (c'est très fréquent) : connecteur `ical`, en plus.
3. Ni l'un ni l'autre : connecteur `dossier` (tu télécharges toi-même, cartable range).
4. Tu veux quand même tout automatiser sur un ENT sans export : connecteur `navigateur`, qui coûte du quota Claude.

## `ical` : l'emploi du temps

```toml
[[connecteurs]]
type = "ical"
source = "secret:ical_url"
```
et dans `secrets.toml` : `ical_url = "https://…"`. L'adresse est personnelle : qui la connaît voit ton emploi du temps.

Où la trouver :
- ADE (ADE Campus, ADEweb) : ouvre ton planning, bouton « Export agenda » ou icône de calendrier, souvent en bas à
  gauche ; choisis les dates de l'année entière, puis « Générer URL ».
- Hyperplanning : en haut de ton emploi du temps, icône « Exporter au format iCal », puis copie le lien proposé.
- Celcat : selon les facs, un lien « iCal » ou « S'abonner » sur le calendrier ; sinon demande l'adresse au support.
- Google Agenda, Outlook : paramètres de l'agenda, « adresse secrète au format iCal ».

Certaines facs limitent l'export à quelques semaines ou le désactivent. Dans ce cas, télécharge un fichier `.ics` et
mets son chemin dans `source`.

Ce que cartable en tire : l'emploi du temps de la semaine suivante, les évaluations des 14 prochains jours (repérées par
les mots de ta filière : « partiel », « galop », « colle »…) et la liste des matières qui ont eu cours cette semaine.
Les répétitions hebdomadaires sont comprises ; les autres types de répétition ne sont lus qu'à leur première date.

## `moodle` : les cours et les devoirs

```toml
[[connecteurs]]
type = "moodle"
url = "https://moodle.ton-universite.fr"
jeton = "secret:moodle_jeton"
cours = ["Droit civil", "Droit constitutionnel"]   # facultatif : ne garder que ceux-là
ignorer = ["Forum"]                                # facultatif
```

cartable utilise l'API officielle de Moodle, celle de l'appli mobile. Il lui faut un jeton : une longue suite de
lettres et de chiffres qui prouve que c'est toi, sans ton mot de passe. Trois façons de l'obtenir, de la plus simple à
la plus technique. Lance la commande toi-même dans ton terminal, pas dans Claude.

**a) Ta fac passe par un CAS ou un autre SSO** (tu te connectes sur la page de l'université, pas sur Moodle) :
```bash
cartable moodle-jeton
```
La commande affiche une adresse à ouvrir dans le navigateur où tu es déjà connecté à Moodle. Le navigateur essaie alors
d'ouvrir un lien `moodlemobile://token=…` et affiche une erreur : c'est normal. Copie ce lien (barre d'adresse, ou
touche F12 puis onglet « Console ») et colle-le dans le terminal. Le jeton est rangé dans `secrets.toml`.

**b) Tu as un identifiant propre à Moodle** (pas de CAS) :
```bash
cartable moodle-jeton --direct
```
Ton mot de passe est envoyé à ton Moodle seulement, en https, et n'est enregistré nulle part.

**c) Ton Moodle affiche tes clés** : menu de ton profil › Préférences › « Clés de sécurité ». Copie la clé du service
« Moodle mobile web service » et écris dans `secrets.toml` : `moodle_jeton = "…"`.

Si `cartable verifier` répond que le service mobile ou les services web sont désactivés, l'administrateur de ton Moodle
ne les a pas ouverts : passe au connecteur `dossier` ou `navigateur`.

Ce que cartable en tire : les fichiers PDF, PowerPoint et Word de tes cours (les 30 derniers jours par défaut, réglage
`anciennete_max_jours`) et les devoirs à rendre dans les 14 jours.

## `dossier` : l'import manuel

```toml
[[connecteurs]]
type = "dossier"
depot = "~/Cours/A-RANGER"
```
Tu déposes les fichiers dans ce dossier, cartable les range au prochain passage :
- `A-RANGER/Biologie/cours3.pdf` : la matière est le nom du sous-dossier ;
- `A-RANGER/Biologie - cours3.pdf` : la matière est ce qui précède « - » ;
- `2026-01-12 cours3.pdf` : la date de la séance est dans le nom ; sinon c'est la date du fichier.

Rien n'est effacé du dépôt. Un fichier déjà rangé est reconnu à son contenu : tu peux vider le dossier quand tu veux.

## `navigateur` : l'ENT sans export

```toml
[[connecteurs]]
type = "navigateur"
url = "https://ton-cfa.exemple.fr"
recette = "claude/recettes/net-ypareo.md"
```
Avec l'extension Claude in Chrome, Claude ouvre le site dans ton navigateur, où tu es déjà connecté, et suit une
recette : un court texte qui dit quelles pages lire et quels liens télécharger. Une recette est fournie pour
Net-YParéo. Pour un autre site, écris la tienne sur le même modèle (5 étapes, lecture seule) et propose-la.

C'est le seul connecteur qui dépense du quota Claude, et il ne peut pas tourner sans Claude. Garde-le en dernier recours.

## Et le CAS ?

cartable ne se connecte jamais à un CAS avec ton identifiant et ton mot de passe. C'est voulu : la double
authentification casse ce genre de script, et un mot de passe d'université ne doit pas traîner dans un fichier.
À la place : un jeton Moodle (obtenu une fois, dans ton navigateur), une adresse iCal personnelle, ou le connecteur
`navigateur` qui réutilise ta session ouverte.

## Écrire le connecteur de ta fac

1. Copie `cartable/connecteurs/_modele.py` en `cartable/connecteurs/univ_maville.py`.
2. Remplis ce que ta plateforme sait donner. Tout est facultatif :
   - `documents()` rend la liste de tous les documents visibles : `Document(nom, matiere, date, url=…)`, ou
     `chemin=…` si le fichier est déjà sur ton disque.
     cartable écarte seul ceux qu'il a déjà.
   - `evenements(debut, fin)` rend les séances : `Evenement(debut, fin, titre, lieu)`.
   - `devoirs()` rend les travaux à rendre : `Devoir(titre, matiere, echeance)`.
   - `telecharger(doc, dossier)` écrit le fichier et rend son chemin.
   - `verifier()` rend une phrase qui prouve que la connexion marche. Fais-lui faire un vrai appel : tant qu'elle
     ne teste rien, `cartable verifier` dira « OK » à tort.
3. Tes réglages arrivent dans `self.r` (le bloc `[[connecteurs]]`), les secrets par `"secret:nom"`.
4. Dans `config.toml` : `type = "univ_maville"`. Puis `cartable verifier` et `cartable collecte --force`
   (`--force` relance la collecte même si la semaine est déjà faite).
5. Ajoute un test avec de fausses réponses, comme `tests/test_moodle.py`, puis propose-le (voir CONTRIBUTING).

Trois règles : lecture seule ; aucun mot de passe dans le code ni dans la config ; ne mets jamais une adresse qui
contient un jeton dans un message d'erreur (la fonction `http()` fournie s'en charge).

Si ta plateforme est déjà un Moodle, n'écris rien : le connecteur `moodle` suffit, il ne dépend pas de ta fac.
