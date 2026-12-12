"""ENT sans API ni export (Net-YParéo, Pronote, portail maison…) : Claude lit le site dans TON navigateur.

Config :  type = "navigateur"   recette = "claude/recettes/net-ypareo.md"   url = "https://…"
Claude in Chrome suit la recette (lecture et téléchargement seulement) dans ta session déjà ouverte, sans mot de passe,
puis écrit ce qu'il a trouvé dans <dossier>/_suivi/manifestes/AAAA-Sxx.json :
  {"documents": [{"fichier": "~/Downloads/cours.pdf", "nom": "cours.pdf", "matiere": "…", "date": "AAAA-MM-JJ", "prof": "…"}],
   "evenements": [{"debut": "2026-01-12T08:15", "fin": "2026-01-12T10:15", "titre": "…", "lieu": "…"}],
   "a_faire": ["…"]}
Ce connecteur ne fait que relire ces fichiers. C'est le seul qui consomme du quota Claude : garde-le en dernier recours.
"""
import json
from datetime import datetime

from cartable.connecteurs import Base, Document, Evenement


class Connecteur(Base):
    def _manifestes(self):
        d = self.cfg.suivi / "manifestes"
        return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json"))] if d.is_dir() else []

    def documents(self):
        return [Document(x["nom"], x["matiere"], x["date"], x.get("prof", ""), chemin=x["fichier"])
                for m in self._manifestes() for x in m.get("documents", [])]

    def evenements(self, debut, fin):
        evts = [Evenement(datetime.fromisoformat(x["debut"]).replace(tzinfo=self.cfg.fuseau),
                          datetime.fromisoformat(x["fin"]).replace(tzinfo=self.cfg.fuseau), x["titre"], x.get("lieu", ""))
                for m in self._manifestes() for x in m.get("evenements", [])]
        return sorted((e for e in evts if e.fin >= debut and e.debut <= fin), key=lambda e: e.debut)

    def a_faire(self):
        m = self.cfg.suivi / "manifestes" / f"{self.cfg.semaine()}.json"
        return json.loads(m.read_text(encoding="utf-8")).get("a_faire", []) if m.exists() else []

    def verifier(self):
        recette = self.cfg.chemin_de(self.r["recette"])
        if not recette.exists():
            raise RuntimeError(f"recette introuvable : {recette}")
        return f"recette {recette.name} trouvée ; la lecture du site se fait dans Claude (voir claude/PROCEDURE.md)"
