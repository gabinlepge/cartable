"""Quiz : prépare les questions, enregistre les résultats, tient à jour <dossier>/00-A-REVOIR.docx.

Où vivent les données :
  _suivi/fiches-json/<cours>.json   questions, réponses, pages (écrit par fiche.py)
  _suivi/quiz/<horodatage>.json     une ligne par question posée, jamais modifié ensuite
  _suivi/resultats-quiz.md          historique lisible : date, score par matière, ratés, bilan (ajout en fin)
  00-A-REVOIR.docx                  ce qui est encore raté, par matière
Une question reste « à revoir » tant que sa DERNIÈRE réponse est fausse.
"""
import json
from collections import defaultdict
from pathlib import Path

from cartable.fiche import ecrire, gabarit_de, jour_fr, nouveau_doc, puce, titre
from cartable.extraire import unite
from cartable.config import sans_accent


def fiches(cfg):
    """{id: question enrichie} pour toutes les fiches existantes."""
    tout = {}
    d = cfg.suivi / "fiches-json"
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        c = json.loads(f.read_text(encoding="utf-8"))
        for n, q in enumerate(c["quiz"], 1):
            tout[f"{f.stem}#{n}"] = {**q, "id": f"{f.stem}#{n}", "fiche": c}
    return tout


def passes(cfg):
    d = cfg.suivi / "quiz"
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json"))] if d.is_dir() else []


def a_revoir(cfg):
    derniere = {}
    for quiz in passes(cfg):
        for r in quiz["reponses"]:
            derniere[r["id"]] = r
    return [i for i, r in derniere.items() if not r["juste"]]


def ou_relire(cfg, q):
    """Où retrouver la réponse : le classeur pour une feuille d'exercices, sinon la page du fichier."""
    f = q["fiche"]
    if gabarit_de(cfg, f).get("ou_relire") == "classeur":
        return f"Classeur de {f.get('matiere', '')}, feuille du {jour_fr(f.get('date'))}"
    return f"{unite(f['source'])} {q['page']} de {f['source']}"


def de_la_matiere(q, matiere):
    return not matiere or sans_accent(matiere) in sans_accent(q["fiche"].get("matiere") or "")


def preparer(cfg, nombre=None, rates=False, matiere=None):
    """Nouvelles questions + 1 ou 2 rappels ; avec rates=True, seulement ce qui est dans 00-A-REVOIR."""
    qs = {i: q for i, q in fiches(cfg).items() if de_la_matiere(q, matiere)}
    ratees = [qs[i] for i in a_revoir(cfg) if i in qs]
    if rates:
        nouvelles, rappels = [], ratees[:nombre] if nombre else ratees
    else:
        deja = {r["id"] for quiz in passes(cfg) for r in quiz["reponses"]}
        nouvelles = [q for i, q in qs.items() if i not in deja]
        if nombre:
            nouvelles = nouvelles[:nombre]
        rappels = ratees[-2:]  # 1 ou 2 notions ratées, pour les revoir dans la durée
    return [{k: q.get(k) for k in ("id", "q", "type", "reponse", "pourquoi", "page")}
            | {"matiere": q["fiche"].get("matiere"), "ou_relire": ou_relire(cfg, q), "rappel": q in rappels}
            for q in nouvelles + rappels]


def enregistrer(cfg, fichier):
    res = json.loads(Path(fichier).read_text(encoding="utf-8"))
    qs = fiches(cfg)
    inconnus = [r["id"] for r in res["reponses"] if r["id"] not in qs]
    if inconnus:
        raise SystemExit(f"questions inconnues : {inconnus}")
    maintenant = cfg.maintenant()
    (cfg.suivi / "quiz").mkdir(parents=True, exist_ok=True)
    with (cfg.suivi / "quiz" / f"{maintenant:%Y-%m-%d_%H%M%S}.json").open("x", encoding="utf-8") as f:  # jamais écrasé
        json.dump({"date": f"{maintenant:%Y-%m-%d %H:%M}", **res}, f, ensure_ascii=False, indent=1)
    score = defaultdict(lambda: [0, 0])
    for r in res["reponses"]:
        s = score[qs[r["id"]]["fiche"].get("matiere", "?")]
        s[0] += bool(r["juste"])
        s[1] += 1
    total = sum(s[0] for s in score.values()), sum(s[1] for s in score.values())
    md = [f"\n## {maintenant:%Y-%m-%d %H:%M} · {total[0]}/{total[1]}\n"]
    md += [f"- {m} : {s[0]}/{s[1]}" for m, s in sorted(score.items())]
    rates = [qs[r["id"]] for r in res["reponses"] if not r["juste"]]
    if rates:
        md.append("\nRatés :")
        md += [f"- {q['fiche'].get('matiere', '?')} · {q['q']} → relire : {ou_relire(cfg, q)}" for q in rates]
    if res.get("bilan"):
        md.append(f"\nBilan : {res['bilan']}")
    with (cfg.suivi / "resultats-quiz.md").open("a", encoding="utf-8") as f:  # ajout en fin, rien n'est effacé
        if f.tell() == 0:
            f.write("# Résultats des quiz\n")
        f.write("\n".join(md) + "\n")
    return {"score": f"{total[0]}/{total[1]}"} | faire_a_revoir(cfg)


def marquer_revu(cfg, ids):
    """Sort des questions de 00-A-REVOIR sans repasser le quiz. Ajoute un fichier, ne modifie aucun ancien."""
    qs = fiches(cfg)
    inconnus = [i for i in ids if i not in qs]
    if inconnus:
        raise SystemExit(f"questions inconnues : {inconnus}")
    maintenant = cfg.maintenant()
    (cfg.suivi / "quiz").mkdir(parents=True, exist_ok=True)
    # « _revu » se range après un quiz de la même seconde : la mise à jour passe en dernier
    with (cfg.suivi / "quiz" / f"{maintenant:%Y-%m-%d_%H%M%S}_revu.json").open("x", encoding="utf-8") as f:
        json.dump({"date": f"{maintenant:%Y-%m-%d %H:%M}", "revu": True,
                   "reponses": [{"id": i, "juste": True, "revu": True} for i in ids]}, f, ensure_ascii=False, indent=1)
    return faire_a_revoir(cfg)


def faire_a_revoir(cfg):
    qs = fiches(cfg)
    ids = [i for i in a_revoir(cfg) if i in qs]
    rates = {}  # id -> (nombre de fois raté, date du dernier quiz)
    for quiz in passes(cfg):
        for r in quiz["reponses"]:
            if not r["juste"]:
                rates[r["id"]] = (rates.get(r["id"], (0, ""))[0] + 1, quiz["date"][:10])
    par_matiere = defaultdict(list)
    for i in ids:
        par_matiere[qs[i]["fiche"].get("matiere", "?")].append(qs[i])

    d = nouveau_doc()
    titre(d, "À revoir", 0)
    ecrire(d.add_paragraph(), f"Mis à jour le {cfg.maintenant():%d/%m/%Y à %H:%M}. Une question sort de cette liste "
                              "dès que tu y réponds juste à un quiz suivant.")
    if not ids:
        d.add_paragraph("Rien à revoir pour l'instant : toutes tes dernières réponses sont justes.")
    for matiere, liste in sorted(par_matiere.items()):
        s = "s" * (len(liste) > 1)
        titre(d, f"{matiere} ({len(liste)} question{s} ratée{s})", 1)
        titre(d, "À relire", 2)
        for q in liste:
            puce(d, f" {q['q']} Réponse attendue : {q['reponse']}", gras=f"{ou_relire(cfg, q)} :")
        titre(d, "À refaire", 2)
        exos = []
        for c in {q["fiche"]["source"]: q["fiche"] for q in liste}.values():
            for sec in gabarit_de(cfg, c)["sections"]:
                if sec["type"] == "exercices":
                    exos += [(c["source"], x) for x in c.get("sections", {}).get(sec["cle"], [])]
        for src, x in exos:
            puce(d, f" {x['texte']}", gras=f"{unite(src)} {x['page']} de {src} :") if "page" in x else puce(d, x["texte"])
        if not exos:
            d.add_paragraph("Pas d'exercice dans ces cours.")
        titre(d, "Points à revoir", 2)
        for q in liste:
            n, quand = rates[q["id"]]
            puce(d, f"{q['q']} (raté {n} fois, dernière fois le {quand} ; n° {q['id']})")

    cible = cfg.dossier / "00-A-REVOIR.docx"
    if cible.exists():  # l'ancienne version est mise de côté, jamais écrasée
        arch = cfg.suivi / "archives-a-revoir"
        arch.mkdir(parents=True, exist_ok=True)
        garde, n = arch / f"00-A-REVOIR_{cfg.maintenant():%Y-%m-%d_%H%M%S}.docx", 1
        while garde.exists():
            garde, n = garde.with_name(f"{garde.stem}-{n}.docx"), n + 1
        cible.rename(garde)
    with cible.open("xb") as f:
        d.save(f)
    return {"a_revoir": str(cible), "questions_a_revoir": len(ids)}
