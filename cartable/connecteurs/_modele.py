"""Modèle de connecteur : copie ce fichier, renomme-le (ex. univ_maville.py) et remplis ce que ta plateforme sait faire.

Config :  type = "univ_maville"   (le nom du fichier, sans .py)   + les réglages que tu veux, lus dans self.r
Règles : lecture seule ; aucun mot de passe dans le code ni dans config.toml (utilise "secret:nom") ;
ne mets jamais une adresse contenant un jeton dans un message d'erreur.
Teste-le avec « cartable verifier », puis ajoute un test dans tests/ avec de fausses réponses (voir tests/test_moodle.py).
"""
from pathlib import Path

from cartable.connecteurs import Base, Devoir, Document, Evenement, http  # noqa: F401


class Connecteur(Base):
    def documents(self):
        # Rends la liste de TOUS les documents visibles : cartable écarte seul ceux déjà rangés.
        # ex. : return [Document("cours1.pdf", "Histoire", "2026-01-12", url="https://…/cours1.pdf")]
        return []

    def evenements(self, debut, fin):
        # ex. : return [Evenement(debut_du_cours, fin_du_cours, "Histoire - CM", "Amphi A")]
        return []

    def devoirs(self):
        return []

    def telecharger(self, doc, dossier):
        # Écris le fichier dans `dossier` et rends son chemin. Un Document créé avec chemin=… est déjà sur le disque.
        if doc.chemin:
            return Path(doc.chemin)
        cible = dossier / doc.nom
        cible.write_bytes(http(doc.url))
        return cible

    def verifier(self):
        return "rien à vérifier"
