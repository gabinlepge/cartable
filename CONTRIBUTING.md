# Contribuer

Merci. Le projet est fait par des étudiants, pour des étudiants. Envoie de préférence une petite contribution qui marche.

## Le plus utile
- Ta fac : dire si un connecteur marche chez toi (issue « Nouvelle fac »), ou écrire le sien ([docs/connecteurs.md](docs/connecteurs.md)).
- Ta filière : proposer un fichier `filieres/<nom>.toml` ([docs/filieres.md](docs/filieres.md)).
- Un bug : la commande lancée, ce que tu attendais, ce que tu as eu. Jamais de secret ni de document de cours.

## Pour proposer du code
```bash
pip install -e ".[dev]"
pytest -q
```
- Les tests doivent passer, et tout nouveau connecteur vient avec un test sur de fausses réponses (voir `tests/test_moodle.py`).
- Écris les messages et la doc en français simple. Un commentaire sert à dire pourquoi.
- Écris le moins de code possible. N'ajoute ni dépendance pour quelques lignes, ni option « pour plus tard ».

## Les règles qui ne se discutent pas
1. Rien n'écrase ni ne supprime un fichier de l'étudiant.
2. Lecture seule sur les sites des établissements.
3. Aucun mot de passe demandé par Claude, écrit dans un fichier ou dans un journal.
4. Aucune donnée personnelle dans le dépôt : ni nom, ni adresse d'ENT personnelle, ni cours d'un enseignant, ni jeton.
   Les exemples sont inventés.
