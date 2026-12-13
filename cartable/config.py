"""Charge config.toml, la filière et les secrets. Tout ce qui est personnel passe par ici."""
import os
import re
import tomllib
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent  # le dépôt
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
REGLES = {
    "calculs_dans_quiz": False,        # False : aucune question de calcul
    "exercices_papier": "classeur",    # "classeur" : on renvoie au classeur ; "recopier" : on recopie l'énoncé
    "max_fiches_par_session": 3,       # pour ménager le quota Claude
    "max_caracteres_par_cours": 40000, # au-delà, extraire coupe et le dit
    "anciennete_max_jours": 30,        # on ignore les documents plus vieux (évite d'aspirer tout un semestre)
    "fiches_markdown": False,          # True : écrit aussi chaque fiche et son corrigé en .md (Obsidian, Notion…)
}


def sans_accent(texte):
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()


def lire_toml(chemin):
    return tomllib.loads(Path(chemin).read_text(encoding="utf-8"))


def charger_filiere(nom, base):
    chemin = (base / nom) if str(nom).endswith(".toml") else RACINE / "filieres" / f"{nom}.toml"
    if not chemin.exists():
        dispo = sorted(p.stem for p in (RACINE / "filieres").glob("*.toml"))
        raise SystemExit(f"Filière introuvable : {chemin}. Filières fournies : {', '.join(dispo)}")
    f = lire_toml(chemin)
    if f.get("herite"):
        parent = charger_filiere(f["herite"], base)
        f = parent | f | {k: parent.get(k, {}) | f.get(k, {}) for k in ("gabarits", "quiz")}
    return f


class Config:
    def __init__(self, chemin=None):
        chemin = Path(chemin or os.environ.get("CARTABLE_CONFIG") or "config.toml").expanduser()
        if not chemin.exists():
            raise SystemExit(f"Pas de configuration ({chemin}). Copie config.exemple.toml en config.toml, puis adapte-le.")
        self.chemin = chemin.resolve()
        self.base = self.chemin.parent
        self.d = lire_toml(self.chemin)
        s = self.base / "secrets.toml"
        self.secrets = lire_toml(s) if s.exists() else {}
        self.dossier = self.chemin_de(self.d.get("dossier", "~/Cours"))
        self.suivi = self.dossier / "_suivi"
        self.fuseau = ZoneInfo(self.d.get("fuseau", "Europe/Paris"))
        inconnues = set(self.d.get("regles", {})) - set(REGLES)
        if inconnues:
            raise SystemExit(f"Règle(s) inconnue(s) dans [regles] : {', '.join(sorted(inconnues))}")
        self.regles = REGLES | self.d.get("regles", {})
        self.filiere = charger_filiere(self.d.get("filiere", "generique"), self.base)

    def chemin_de(self, p):
        p = Path(str(p)).expanduser()
        return p if p.is_absolute() else self.base / p

    def secret(self, cle):
        return os.environ.get(f"CARTABLE_{cle.upper()}") or self.secrets.get(cle)

    def valeur(self, v):
        """« secret:nom » est remplacé par le secret du même nom (secrets.toml ou variable CARTABLE_NOM)."""
        if isinstance(v, str) and v.startswith("secret:"):
            s = self.secret(v[7:])
            if not s:
                raise SystemExit(f"Secret manquant : ajoute {v[7:]} = \"…\" dans secrets.toml")
            return s
        return v

    def maintenant(self):
        return datetime.now(self.fuseau)

    def semaine(self, d=None):
        a, s, _ = (d or self.maintenant()).isocalendar()
        return f"{a}-S{s:02d}"

    def deja_fait(self, semaine):
        f = self.suivi / "derniere-recup.txt"
        return f.exists() and any(l.startswith(f"{semaine} OK") for l in f.read_text(encoding="utf-8").splitlines())

    def dossier_pour(self, *textes):
        """(dossier, explicite) : la première règle [[matieres]] dont « si » apparaît dans les textes gagne."""
        t = sans_accent(" ".join(x for x in textes if x))
        for r in self.d.get("matieres", []):
            if sans_accent(r["si"]) in t:
                return r["dossier"], True
        propre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", textes[0] or "")
        return re.sub(r"\s+", " ", propre).strip(" .")[:60] or "Divers", False

    def journal(self, etat, details=()):
        self.suivi.mkdir(parents=True, exist_ok=True)
        with (self.suivi / "journal.md").open("a", encoding="utf-8") as f:  # ajout en fin, jamais d'effacement
            f.write(f"\n## {self.maintenant():%Y-%m-%d %H:%M} · {self.semaine()} · {etat}\n")
            f.writelines(f"- {d}\n" for d in details)
