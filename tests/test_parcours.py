"""Le parcours complet sur des données factices : collecte, fiche, clôture, relance, quiz. Rien n'est jamais écrasé."""
import hashlib
import json
import shutil
from pathlib import Path

import docx
import pytest

from cartable import collecte, fiche, quiz
from cartable.cli import main
from tests.conftest import RACINE, faux_pdf

CONFIG = '''
[[matieres]]
si = "biologie"
dossier = "Sciences/Biologie"
[[connecteurs]]
type = "ical"
source = "edt.ics"
[[connecteurs]]
type = "dossier"
depot = "depot"
[[connecteurs]]
type = "dossier"
actif = false
depot = "jamais-lu"
'''
PAGES = [["La photosynthèse a lieu dans les chloroplastes.", "Le pigment s'appelle la chlorophylle."],
         ["Phase claire : dans les thylakoïdes.", "Exercice 1 : légender le schéma."]]


def question(n, page, citation, type_="cours"):
    return {"q": f"Question {n} ?", "type": type_, "reponse": f"Réponse {n}.", "pourquoi": "Voir le cours.", "page": page, "citation": citation}


def fiche_json(tmp, source, **change):
    c = {"gabarit": "cours", "titre": "La photosynthèse", "matiere": "Sciences/Biologie", "date": "2026-01-12", "source": source,
         "sections": {"essentiel": ["Elle a lieu dans les *chloroplastes*."],
                      "a_relire": [{"page": 1, "citation": "dans les chloroplastes", "texte": "Où elle a lieu."}],
                      "a_refaire": [{"texte": "Dans ton classeur de Biologie : le schéma (exercice 1)."}],
                      "points_a_revoir": ["Chloroplastes et chlorophylle."]},
         "quiz": [question(1, 1, "dans les chloroplastes"), question(2, 1, "s'appelle la chlorophylle", "vocabulaire"),
                  question(3, 2, "dans les thylakoïdes"), question(4, 2, "Phase claire"), question(5, 1, "La photosynthèse a lieu")]} | change
    f = tmp / "fiche.json"
    f.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    return f


def empreintes(dossier):
    return {p.relative_to(dossier).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in dossier.rglob("*") if p.is_file()}


@pytest.fixture
def cfg(faire_cfg, tmp_path):
    shutil.copy(RACINE / "exemples" / "emploi-du-temps-factice.ics", tmp_path / "edt.ics")
    faux_pdf(tmp_path / "depot" / "Biologie" / "2026-01-12 La photosynthèse.pdf", PAGES)
    (tmp_path / "depot" / "vide.pdf").write_bytes(b"")
    return faire_cfg(CONFIG)


def test_parcours_complet(cfg, tmp_path, sans_reseau):
    cours = "Sciences/Biologie/2026-01-12_la-photosynthese.pdf"
    r = collecte.collecter(cfg)
    assert r["ranges"] == [cours] and r["fiches_a_faire"] == 1
    assert any("vide.pdf" in p and "vide" in p for p in r["problemes"])            # fichier vide refusé, les autres passent
    s = collecte.lire_semaine(cfg, cfg.semaine())
    assert any("Biologie - CM" in e for e in s["edt_suivante"]) and any("Contrôle de Biologie" in a for a in s["a_faire"])

    # relancer ne recrée rien
    avant = empreintes(cfg.dossier)
    assert collecte.collecter(cfg)["ranges"] == []
    assert len(list((cfg.dossier / "Sciences/Biologie").glob("*.pdf"))) == 1

    # fiche : la mauvaise page et le calcul sont refusés, la bonne passe
    assert collecte.a_ficher(cfg)["a_faire_maintenant"][0]["cours"] == cours
    mauvaise = fiche_json(tmp_path, cours, quiz=[question(i, 2, "dans les chloroplastes") for i in range(1, 6)])
    code, msg = fiche.creer(cfg, mauvaise)
    assert code == 1 and "citation introuvable page 2" in msg
    code, msg = fiche.creer(cfg, fiche_json(tmp_path, cours, quiz=[question(i, 1, "dans les chloroplastes", "calcul") for i in range(1, 6)]))
    assert code == 1 and "pas de question de calcul" in msg
    assert not (cfg.dossier / "Sciences/Biologie/Fiches").exists()               # rien n'a été créé par les refus
    code, msg = fiche.creer(cfg, fiche_json(tmp_path, cours))
    assert code == 0 and json.loads(msg)["relecture"]["problemes"] == []
    f = docx.Document(cfg.dossier / "Sciences/Biologie/Fiches/2026-01-12_la-photosynthese.docx")
    assert [p.text for p in f.paragraphs if p.style.name == "Heading 1"] == ["L'essentiel", "À relire", "À refaire", "Points à revoir", "Quiz"]
    assert not any("Réponse" in p.text for p in f.paragraphs)                    # le corrigé est ailleurs
    assert any(r.italic and r.text == "chloroplastes" for p in f.paragraphs for r in p.runs)
    assert fiche.creer(cfg, fiche_json(tmp_path, cours))[0] == 1                 # refaire la fiche : refusé, pas d'écrasement
    assert collecte.a_ficher(cfg)["total"] == 0

    # clôture : récap, notification sans détail, semaine marquée ; la relance s'arrête
    c = collecte.cloturer(cfg)
    assert (c["cours"], c["fiches"]) == (1, 1) and Path(c["recap"]).exists()
    messages = [m for sujet, m in sans_reseau if sujet == ""]
    assert messages == ["1 cours récupérés, 1 fiches prêtes. Réponds 'quiz' quand tu as lu. Des points sont à vérifier dans le récap."]
    assert ("-etat", f"fait {cfg.semaine()}") in sans_reseau
    assert "déjà fait" in collecte.collecter(cfg)["etat"] and "déjà" in collecte.cloturer(cfg)["etat"]
    journal = (cfg.suivi / "journal.md").read_text(encoding="utf-8")
    assert "RÉUSSITE" in journal and "ARRÊT (déjà fait)" in journal

    # rien de ce qui existait avant n'a changé (hors fichiers de suivi qui s'allongent)
    apres = empreintes(cfg.dossier)
    assert {k: v for k, v in avant.items() if not k.startswith("_suivi/")} == {k: apres[k] for k in avant if not k.startswith("_suivi/")}

    # quiz : 2 erreurs -> 00-A-REVOIR, gardées d'une session à l'autre, retirées une fois réussies
    qs = quiz.preparer(cfg)
    assert len(qs) == 5 and not any(q["rappel"] for q in qs)
    rep = tmp_path / "r.json"
    rep.write_text(json.dumps({"reponses": [{"id": q["id"], "juste": i not in (1, 3), "donnee": "?"} for i, q in enumerate(qs)], "bilan": "test"}))
    assert quiz.enregistrer(cfg, rep) | {"a_revoir": ""} == {"score": "3/5", "questions_a_revoir": 2, "a_revoir": ""}
    texte = "\n".join(p.text for p in docx.Document(cfg.dossier / "00-A-REVOIR.docx").paragraphs)
    assert "Question 2 ?" in texte and "Question 4 ?" in texte and "Question 1 ?" not in texte
    assert f"p. 2 de {cours}" in texte and "Dans ton classeur de Biologie" in texte
    assert [q["rappel"] for q in quiz.preparer(cfg)] == [True, True]


def test_meme_nom_contenu_different_refuse_sans_ecraser(cfg, tmp_path):
    collecte.collecter(cfg)
    faux_pdf(tmp_path / "depot" / "Biologie" / "2026-01-12 La photosynthèse.pdf", [["Autre contenu, même nom."]])
    (cfg.suivi / "deja-telecharges.csv").write_text("nom,matiere,date,taille,sha256,chemin\n", encoding="utf-8")  # mémoire perdue
    avant = empreintes(cfg.dossier / "Sciences")
    r = collecte.collecter(cfg, force=True)
    assert any("rien n'a été écrasé" in p for p in r["problemes"]) and empreintes(cfg.dossier / "Sciences") == avant


def test_feuille_d_exercices_renvoie_au_classeur(cfg, tmp_path):
    collecte.collecter(cfg)
    cours = "Sciences/Biologie/2026-01-12_la-photosynthese.pdf"
    j = fiche_json(tmp_path, cours, gabarit="exercices", quiz=[question(i, 1, "dans les chloroplastes", "vocabulaire") for i in range(1, 4)])
    assert fiche.creer(cfg, j)[0] == 0
    k = docx.Document(cfg.dossier / "Sciences/Biologie/Fiches/Corriges/2026-01-12_la-photosynthese-corrige.docx")
    assert any("feuille du 12/01/2026 dans ton classeur de Sciences/Biologie" in p.text for p in k.paragraphs)


@pytest.mark.parametrize("filiere", sorted(p.stem for p in (RACINE / "filieres").glob("*.toml")))
def test_chaque_filiere_se_charge_et_s_installe(faire_cfg, filiere, capsys):
    cfg = faire_cfg(filiere=filiere)
    main(["--config", str(cfg.chemin), "init"])
    main(["--config", str(cfg.chemin), "consignes"])
    assert all((cfg.dossier / d).is_dir() for d in cfg.filiere.get("dossiers", []))
    for g in cfg.filiere["gabarits"].values():
        assert g["sections"] and all(s["type"] in ("points", "definitions", "renvois", "exercices") for s in g["sections"])
    assert "Squelette" in capsys.readouterr().out


def test_gabarit_de_filiere_sans_toucher_au_code(faire_cfg, tmp_path):
    cfg = faire_cfg(filiere="droit")
    faux_pdf(cfg.dossier / "Arrets" / "2026-01-12_arret.pdf", [["La Cour casse et annule l'arrêt rendu."]])
    j = {"gabarit": "arret", "titre": "Arrêt factice", "matiere": "Arrets", "date": "2026-01-12", "source": "Arrets/2026-01-12_arret.pdf",
         "sections": {"essentiel": ["Cour de cassation."], "faits": ["Un fait."], "procedure": ["Une procédure."],
                      "probleme": ["Une question ?"], "solution": [{"page": 1, "citation": "casse et annule", "texte": "Cassation."}],
                      "points_a_revoir": ["La solution."]},
         "quiz": [question(i, 1, "casse et annule") for i in range(1, 4)]}
    f = tmp_path / "a.json"
    f.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    code, msg = fiche.creer(cfg, f)
    assert code == 0 and "Problème de droit" in json.loads(msg)["relecture"]["titres"]


def test_exemple_du_depot(tmp_path, monkeypatch, capsys):
    """La config d'exemple marche telle quelle, comme dans le README."""
    for x in ("config.exemple.toml", "exemples", "filieres"):
        (shutil.copytree if (RACINE / x).is_dir() else shutil.copy)(RACINE / x, tmp_path / x)
    shutil.copy(tmp_path / "config.exemple.toml", tmp_path / "config.toml")
    monkeypatch.chdir(tmp_path)
    for commande in (["init"], ["collecte"], ["fiche", "exemples/fiche-exemple.json"]):
        try:
            main(commande)
        except SystemExit as e:
            assert e.code == 0, capsys.readouterr().out
    main(["cloture"])
    assert (tmp_path / "demo-cours/Biologie/Fiches/2026-01-12_la-photosynthese.docx").exists()
    assert list((tmp_path / "demo-cours/_Recap").glob("*.docx"))
    with pytest.raises(SystemExit) as e:
        main(["verifier"])
    assert e.value.code == 0


def test_source_en_panne_pas_de_cloture_et_relance_possible(faire_cfg, tmp_path, sans_reseau, capsys):
    cfg = faire_cfg('[[connecteurs]]\ntype = "ical"\nsource = "absent.ics"\n')
    main(["--config", str(cfg.chemin), "hebdo"])
    assert "non clôturée" in capsys.readouterr().out and not cfg.deja_fait(cfg.semaine())
    assert ("-etat", f"echec {cfg.semaine()}") in sans_reseau and "ÉCHEC" in (cfg.suivi / "journal.md").read_text(encoding="utf-8")
    (tmp_path / "absent.ics").write_text("BEGIN:VCALENDAR\nEND:VCALENDAR\n", encoding="utf-8")  # la source revient
    main(["--config", str(cfg.chemin), "hebdo"])
    assert cfg.deja_fait(cfg.semaine())


def test_quiz_rates_matiere_revu_et_markdown(faire_cfg, tmp_path):
    shutil.copy(RACINE / "exemples" / "emploi-du-temps-factice.ics", tmp_path / "edt.ics")
    faux_pdf(tmp_path / "depot" / "Biologie" / "2026-01-12 La photosynthèse.pdf", PAGES)
    cfg = faire_cfg(CONFIG + "[regles]\nfiches_markdown = true\n")
    collecte.collecter(cfg)
    cours = "Sciences/Biologie/2026-01-12_la-photosynthese.pdf"
    code, msg = fiche.creer(cfg, fiche_json(tmp_path, cours))
    assert code == 0, msg
    md = (cfg.dossier / "Sciences/Biologie/Fiches/2026-01-12_la-photosynthese.md").read_text(encoding="utf-8")
    titres = [l[3:] for l in md.splitlines() if l.startswith("## ")]
    assert titres == ["L'essentiel", "À relire", "À refaire", "Points à revoir", "Quiz"] and "Réponse" not in md
    k = (cfg.dossier / "Sciences/Biologie/Fiches/Corriges/2026-01-12_la-photosynthese-corrige.md").read_text(encoding="utf-8")
    assert k.count("Réponse : ") == 5

    qs = quiz.preparer(cfg)
    assert quiz.preparer(cfg, matiere="maths") == [] and len(quiz.preparer(cfg, matiere="biolo")) == 5
    rep = tmp_path / "r.json"
    rep.write_text(json.dumps({"reponses": [{"id": q["id"], "juste": i not in (1, 3)} for i, q in enumerate(qs)]}))
    quiz.enregistrer(cfg, rep)
    rates = quiz.preparer(cfg, rates=True)
    assert [q["id"] for q in rates] == [qs[1]["id"], qs[3]["id"]] and all(q["rappel"] for q in rates)
    assert quiz.marquer_revu(cfg, [qs[1]["id"]])["questions_a_revoir"] == 1
    assert [q["id"] for q in quiz.preparer(cfg, rates=True)] == [qs[3]["id"]]
    assert qs[3]["id"] in "\n".join(p.text for p in docx.Document(cfg.dossier / "00-A-REVOIR.docx").paragraphs)
    with pytest.raises(SystemExit):
        quiz.marquer_revu(cfg, ["inconnu#1"])
