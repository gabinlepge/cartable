"""Outils communs : un dossier de cours jetable, un faux cours PDF, et aucune notification réelle pendant les tests."""
from pathlib import Path

import pymupdf
import pytest

from cartable import notifier
from cartable.config import Config

RACINE = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def sans_reseau(monkeypatch):
    envoyes = []
    monkeypatch.setattr(notifier, "_poster", lambda cfg, sujet, message, titre=None: envoyes.append((sujet, message)) or True)
    return envoyes


def faux_pdf(chemin, pages):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    d = pymupdf.open()
    for lignes in pages:
        p = d.new_page()
        for i, l in enumerate(lignes):
            p.insert_text((60, 80 + 24 * i), l, fontsize=12)
    d.save(chemin)
    return chemin


@pytest.fixture
def faire_cfg(tmp_path):
    """faire_cfg(texte_toml_en_plus) -> Config dont le dossier de cours est dans tmp_path."""
    def fabrique(extra="", filiere="generique"):
        (tmp_path / "config.toml").write_text(f'dossier = "cours"\nfiliere = "{filiere}"\n{extra}', encoding="utf-8")
        (tmp_path / "secrets.toml").write_text('ntfy_canal = "canal-de-test"\n', encoding="utf-8")
        return Config(tmp_path / "config.toml")
    return fabrique
