"""Range un fichier de cours dans <dossier>/<Matière>/AAAA-MM-JJ_titre.ext, sans jamais écraser ni supprimer."""
import csv
import hashlib
import html
import re
import shutil
from pathlib import Path

from cartable.config import sans_accent

COLONNES = ["nom", "matiere", "date", "taille", "sha256", "chemin"]
DOUBLON = "(doublon, non copié)"


def slug(texte):
    return re.sub(r"[^a-z0-9]+", "-", sans_accent(html.unescape(texte))).strip("-")


def empreinte(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verifier(p):
    """Lève une erreur si le fichier est vide ou ne s'ouvre pas."""
    if p.stat().st_size == 0:
        raise ValueError("fichier vide")
    ext = p.suffix.lower()
    if ext in (".pdf", ".jpg", ".jpeg", ".png"):
        import pymupdf
        with pymupdf.open(p) as d:
            if d.page_count == 0:
                raise ValueError("document sans page")
    elif ext == ".pptx":
        import pptx
        if len(pptx.Presentation(p).slides) == 0:
            raise ValueError("présentation sans diapo")
    elif ext == ".docx":
        import docx
        docx.Document(p)


class Registre:
    """La mémoire de ce qui est déjà là : deja-telecharges.csv + l'empreinte de tous les fichiers du dossier."""

    def __init__(self, cfg):
        self.cfg, self.csv = cfg, cfg.suivi / "deja-telecharges.csv"
        cfg.suivi.mkdir(parents=True, exist_ok=True)
        if not self.csv.exists():
            self.csv.write_text(",".join(COLONNES) + "\n", encoding="utf-8")
        self.lignes = self.lire()
        self.cles = {(r["nom"], r["matiere"], r["date"]) for r in self.lignes}
        self._empreintes = None

    def lire(self):
        with self.csv.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def connu(self, doc):
        return (html.unescape(doc.nom), doc.matiere, doc.date) in self.cles

    def empreintes(self):
        if self._empreintes is None:  # tout ce qui est déjà dans le dossier compte comme doublon
            self._empreintes = {r["sha256"] for r in self.lignes}
            for p in self.cfg.dossier.rglob("*"):
                if p.is_file() and not p.name.startswith(".") and "_suivi" not in p.parts:
                    self._empreintes.add(empreinte(p))
        return self._empreintes

    def noter(self, doc, taille, h, chemin):
        with self.csv.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([html.unescape(doc.nom), doc.matiere, doc.date, taille, h, chemin])
        self.cles.add((html.unescape(doc.nom), doc.matiere, doc.date))
        self.empreintes().add(h)

    def ranger(self, fichier, doc):
        """Rend le chemin relatif du cours rangé, ou None si c'est un doublon. Lève ValueError si le fichier est mauvais."""
        src = Path(fichier).expanduser()
        if not src.is_file():
            raise ValueError(f"introuvable : {src}")
        h, taille = empreinte(src), src.stat().st_size
        if h in self.empreintes():
            self.noter(doc, taille, h, DOUBLON)  # noté pour ne pas le retélécharger chaque semaine
            return None
        verifier(src)
        dossier, _ = self.cfg.dossier_pour(doc.matiere, doc.prof, doc.nom)
        titre = slug(Path(html.unescape(doc.nom)).stem) or "sans-titre"
        dest = self.cfg.dossier / dossier / f"{doc.date}_{titre}{src.suffix.lower()}"
        if dest.exists():
            raise ValueError(f"un autre fichier porte déjà ce nom : {dest} (rien n'a été écrasé)")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as fi, dest.open("xb") as fo:  # "x" : refuse d'écraser
            shutil.copyfileobj(fi, fo)
        rel = dest.relative_to(self.cfg.dossier).as_posix()
        self.noter(doc, taille, h, rel)
        return rel
