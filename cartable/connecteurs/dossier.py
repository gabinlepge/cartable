"""Import manuel : tu déposes les fichiers dans un dossier, cartable les range. Marche partout, sans connexion.

Config :  type = "dossier"   depot = "~/Cours/A-RANGER"
- un fichier dans un sous-dossier : la matière est le nom du sous-dossier (A-RANGER/Biologie/cours3.pdf) ;
- un fichier à la racine nommé « Matière - titre.pdf » : la matière est ce qui précède « - » ;
- sinon : matière « Divers ».
Un nom qui commence par une date (« 2026-01-12 titre.pdf ») donne la date de la séance ; sinon c'est la date du fichier.
Rien n'est supprimé du dépôt : un fichier déjà rangé est reconnu et ignoré, tu peux vider le dossier quand tu veux.
"""
import re
from datetime import datetime

from cartable.connecteurs import Base, Document


class Connecteur(Base):
    def documents(self):
        depot = self.cfg.chemin_de(self.r["depot"])
        docs = []
        for f in sorted(depot.rglob("*")) if depot.is_dir() else []:
            if not f.is_file() or f.name.startswith("."):
                continue
            rel = f.relative_to(depot)
            nom = f.name
            if len(rel.parts) > 1:
                matiere = rel.parts[0]
            elif " - " in f.stem:
                matiere, titre = f.stem.split(" - ", 1)
                nom = titre + f.suffix
            else:
                matiere = "Divers"
            m = re.match(r"(\d{4}-\d{2}-\d{2})[ _](.+)", nom)  # « 2026-01-12 titre.pdf » : c'est la date de la séance
            if m:
                jour, nom = m.groups()
            else:
                jour = f"{datetime.fromtimestamp(f.stat().st_mtime, self.cfg.fuseau):%Y-%m-%d}"
            docs.append(Document(nom, matiere.strip(), jour, chemin=str(f), taille=f.stat().st_size))
        return docs

    def verifier(self):
        depot = self.cfg.chemin_de(self.r["depot"])
        if not depot.is_dir():
            raise RuntimeError(f"le dossier de dépôt n'existe pas : {depot} (lance « cartable init »)")
        return f"dépôt {depot} : {len(self.documents())} fichier(s)"
