"""Connecteurs : chaque source de cours est un fichier de ce dossier, activable dans config.toml.

Pour en écrire un : copie _modele.py, renomme-le (ex. univ_maville.py) et mets type = "univ_maville" dans la config.
Un connecteur ne fait que LIRE : il ne dépose, ne valide et n'envoie jamais rien sur la plateforme.
"""
import importlib
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class Document:
    nom: str                    # nom du fichier tel que le prof l'a déposé
    matiere: str                # matière ou cours, telle que la plateforme l'appelle
    date: str                   # AAAA-MM-JJ (séance, ou dernière modification)
    prof: str = ""
    url: str | None = None      # à télécharger…
    chemin: str | None = None   # …ou déjà sur le disque
    taille: int | None = None


@dataclass
class Evenement:
    debut: datetime
    fin: datetime
    titre: str
    lieu: str = ""


@dataclass
class Devoir:
    titre: str
    matiere: str
    echeance: datetime


class Base:
    """Hérite de cette classe et ne redéfinis que ce que ta plateforme sait fournir."""

    def __init__(self, cfg, reglages):
        self.cfg, self.r = cfg, reglages
        self.nom = reglages["type"]

    def documents(self) -> list[Document]:
        return []

    def evenements(self, debut: datetime, fin: datetime) -> list[Evenement]:
        return []

    def devoirs(self) -> list[Devoir]:
        return []

    def telecharger(self, doc: Document, dossier: Path) -> Path:
        return Path(doc.chemin)

    def verifier(self) -> str:
        """Une phrase qui prouve que la connexion marche (affichée par « cartable verifier »)."""
        return "rien à vérifier"


def http(url, donnees=None, delai=30):
    """GET (ou POST si donnees). Les erreurs ne citent que le serveur : une adresse peut contenir un jeton."""
    hote = urllib.parse.urlsplit(url).netloc
    req = urllib.request.Request(url, data=urllib.parse.urlencode(donnees).encode() if donnees else None,
                                 headers={"User-Agent": "cartable"})
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{hote} a répondu {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"{hote} injoignable ({getattr(e, 'reason', e)})") from None


def charger(cfg):
    """Les connecteurs actifs de config.toml, dans l'ordre."""
    actifs = []
    for r in cfg.d.get("connecteurs", []):
        if not r.get("actif", True):
            continue
        if not re.fullmatch(r"[a-z][a-z0-9_]*", r.get("type", "")):
            raise SystemExit(f"Connecteur : type invalide « {r.get('type')} » (minuscules, chiffres, _)")
        try:
            module = importlib.import_module(f"cartable.connecteurs.{r['type']}")
        except ModuleNotFoundError:
            raise SystemExit(f"Connecteur inconnu : {r['type']} (pas de fichier cartable/connecteurs/{r['type']}.py)") from None
        actifs.append(module.Connecteur(cfg, {k: cfg.valeur(v) for k, v in r.items()}))
    return actifs
