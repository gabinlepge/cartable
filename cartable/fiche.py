"""Fabrique la fiche Word et son corrigé à partir d'un JSON. Le format vient du gabarit de la filière, pas du code.

Garanties :
- chaque renvoi (« À relire », réponses du quiz…) porte une citation exacte, retrouvée à la page indiquée, sinon rien n'est créé ;
- le corrigé est un fichier à part (Fiches/Corriges/<cours>-corrige.docx), même numérotation que le quiz ;
- aucun fichier existant n'est écrasé ; les deux fichiers sont relus sur disque après écriture.
Dans les textes, *mot entre astérisques* = italique (noms latins, titres d'arrêts ou d'ouvrages).
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import docx
from docx.shared import Pt, RGBColor

from cartable.extraire import pages_de, unite


def norm(t):
    t = unicodedata.normalize("NFKC", t).replace("’", "'").lower()
    return re.sub(r"\s+", " ", t).strip()


def gabarit_de(cfg, c):
    nom = c.get("gabarit", "cours")
    gabarits = cfg.filiere.get("gabarits", {})
    if nom not in gabarits:
        raise SystemExit(f"Gabarit inconnu : {nom}. Gabarits de la filière : {', '.join(gabarits)}")
    return gabarits[nom]


def verifier(cfg, c, gab, source):
    """Liste des erreurs qui empêchent de créer la fiche."""
    pages, erreurs = pages_de(source), []
    if pages is None:
        return ["source non vérifiable automatiquement (image) : pages à contrôler à la main"]

    def renvoi(ou, x, obligatoire):
        n, cit = x.get("page"), x.get("citation")
        if n is None:
            if obligatoire:
                erreurs.append(f"{ou} : page manquante")
        elif not isinstance(n, int) or not 1 <= n <= len(pages):
            erreurs.append(f"{ou} : page {n} hors du document ({len(pages)} pages)")
        elif not cit:
            erreurs.append(f"{ou} : pas de citation pour prouver la page {n}")
        elif norm(cit) not in norm(pages[n - 1]):
            erreurs.append(f"{ou} : citation introuvable page {n} : « {cit} »")

    cles = {s["cle"] for s in gab["sections"]}
    for cle in set(c.get("sections", {})) - cles:
        erreurs.append(f"section « {cle} » absente du gabarit (sections possibles : {', '.join(sorted(cles))})")
    for s in gab["sections"]:
        items = c.get("sections", {}).get(s["cle"], [])
        if s.get("obligatoire") and not items:
            erreurs.append(f"section « {s['titre']} » vide")
        if s["type"] in ("renvois", "exercices"):
            for x in items:
                renvoi(s["titre"], x, s["type"] == "renvois")
    quiz = c.get("quiz", [])
    mini, maxi = gab.get("quiz_min", 5), gab.get("quiz_max", 10)
    if not mini <= len(quiz) <= maxi:
        erreurs.append(f"le quiz doit avoir {mini} à {maxi} questions (il en a {len(quiz)})")
    for i, q in enumerate(quiz, 1):
        manque = [k for k in ("q", "type", "reponse", "pourquoi") if not q.get(k)]
        if manque:
            erreurs.append(f"quiz {i} : champ(s) manquant(s) {manque}")
        elif not cfg.regles["calculs_dans_quiz"] and "calcul" in q["type"].lower():
            erreurs.append(f"quiz {i} : pas de question de calcul (règle calculs_dans_quiz = false)")
        renvoi(f"quiz {i}", q, True)
    return erreurs


def titre(d, texte, niveau):
    h = ecrire(d.add_heading("", level=niveau), texte)
    for r in h.runs:
        r.font.color.rgb = RGBColor(0x2E, 0x5E, 0x2E)


def ecrire(p, texte):
    # seul *Mot…* (qui commence par une lettre) passe en italique : « (*.pptx) » reste tel quel
    for i, bout in enumerate(re.split(r"\*([^\W\d_][^*]*?)\*", texte)):
        if bout:
            p.add_run(bout).italic = i % 2 == 1
    return p


def puce(d, texte, gras=None):
    p = d.add_paragraph(style="List Bullet")
    if gras:
        ecrire(p, gras).runs[-1].bold = True
    ecrire(p, texte)


def nouveau_doc():
    d = docx.Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    return d


def jour_fr(iso):
    try:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return iso or ""


def entete(d, c, sous_titre):
    titre(d, c["titre"], 0)
    ecrire(d.add_paragraph(), " · ".join(x for x in (c.get("matiere"), c.get("prof"), f"séance du {jour_fr(c.get('date'))}") if x))
    d.add_paragraph(f"Cours : {c['source']}").runs[0].italic = True
    d.add_paragraph(sous_titre).runs[0].bold = True


def construire(c, gab, P):
    d = nouveau_doc()
    entete(d, c, "Fiche de révision")
    for s in gab["sections"]:
        items = c.get("sections", {}).get(s["cle"], [])
        if not items and "vide" not in s:
            continue  # section facultative et vide : on ne l'affiche pas
        titre(d, s["titre"], s.get("niveau", 1))
        if s.get("intro"):
            d.add_paragraph(s["intro"])
        if not items:
            d.add_paragraph(s["vide"])
        for x in items:
            if s["type"] == "points":
                puce(d, x)
            elif s["type"] == "definitions":
                puce(d, f" : {x[1]}", gras=x[0])
            elif "page" in x:
                puce(d, f" {x['texte']}", gras=f"{P} {x['page']} :")
            else:
                puce(d, x["texte"])
    titre(d, gab.get("titre_quiz", "Quiz"), 1)
    d.add_paragraph("Réponds sans regarder le cours. Le corrigé est dans Fiches/Corriges/.")
    for i, q in enumerate(c["quiz"], 1):
        ecrire(d.add_paragraph(), f"{i}. {q['q']}  ({q['type']})")
    return d


def ou_relire(c, gab, q, P):
    if gab.get("ou_relire") == "classeur":
        return f"feuille du {jour_fr(c.get('date'))} dans ton classeur de {c.get('matiere', '')}".strip()
    return f"cours {P} {q['page']}"


def construire_corrige(c, gab, P):
    d = nouveau_doc()
    entete(d, c, "Corrigé du quiz")
    for i, q in enumerate(c["quiz"], 1):
        for r in ecrire(d.add_paragraph(), f"{i}. {q['q']}").runs:
            r.bold = True
        ecrire(d.add_paragraph(), f"Réponse : {q['reponse']}")
        ecrire(d.add_paragraph(), f"Pourquoi : {q['pourquoi']} ({ou_relire(c, gab, q, P)})")
    return d


def en_tete_md(c, sous_titre):
    infos = " · ".join(x for x in (c.get("matiere"), c.get("prof"), f"séance du {jour_fr(c.get('date'))}") if x)
    return [f"# {c['titre']}", "", infos, "", f"*Cours : {c['source']}*", "", f"**{sous_titre}**", ""]


def fiche_md(c, gab, P):
    """Même contenu que construire(), en Markdown (les *italiques* du JSON sont déjà du Markdown)."""
    l = en_tete_md(c, "Fiche de révision")
    for s in gab["sections"]:
        items = c.get("sections", {}).get(s["cle"], [])
        if not items and "vide" not in s:
            continue
        l += ["#" * (s.get("niveau", 1) + 1) + " " + s["titre"], ""]
        l += [s["intro"], ""] if s.get("intro") else []
        l += [s["vide"]] if not items else []
        for x in items:
            if s["type"] == "points":
                l.append(f"- {x}")
            elif s["type"] == "definitions":
                l.append(f"- **{x[0]}** : {x[1]}")
            else:
                l.append(f"- **{P} {x['page']} :** {x['texte']}" if "page" in x else f"- {x['texte']}")
        l.append("")
    l += [f"## {gab.get('titre_quiz', 'Quiz')}", "", "Réponds sans regarder le cours. Le corrigé est dans Fiches/Corriges/.", ""]
    l += [f"{i}. {q['q']}  ({q['type']})" for i, q in enumerate(c["quiz"], 1)]
    return "\n".join(l) + "\n"


def corrige_md(c, gab, P):
    l = en_tete_md(c, "Corrigé du quiz")
    for i, q in enumerate(c["quiz"], 1):
        l += [f"**{i}. {q['q']}**", "", f"Réponse : {q['reponse']}", "", f"Pourquoi : {q['pourquoi']} ({ou_relire(c, gab, q, P)})", ""]
    return "\n".join(l)


def sauver(doc, chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("xb") as f:  # refuse d'écraser
        doc.save(f)


def controler(fiche, corrige, c, gab):
    """Relit les deux fichiers sur disque : titres du gabarit dans l'ordre, autant de réponses que de questions."""
    f, k = docx.Document(fiche), docx.Document(corrige)
    attendus = [s["titre"] for s in gab["sections"] if s.get("niveau", 1) == 1
                and (c.get("sections", {}).get(s["cle"]) or "vide" in s)] + [gab.get("titre_quiz", "Quiz")]
    titres = [p.text for p in f.paragraphs if p.style.name == "Heading 1"]
    textes = [p.text for p in f.paragraphs]
    questions = [t for t in textes[textes.index(attendus[-1]):] if re.match(r"\d+\. ", t)]
    reponses = [p.text for p in k.paragraphs if p.text.startswith("Réponse : ")]
    num_k = [int(p.text.split(".")[0]) for p in k.paragraphs if re.match(r"\d+\. ", p.text) and p.runs and p.runs[0].bold]
    n, pb = len(c["quiz"]), []
    if titres != attendus:
        pb.append(f"titres trouvés {titres} au lieu de {attendus}")
    if not (len(questions) == len(reponses) == n and num_k == list(range(1, n + 1))):
        pb.append(f"{len(questions)} questions, {len(reponses)} réponses, numéros du corrigé {num_k}")
    return {"titres": titres, "questions": len(questions), "reponses": len(reponses), "problemes": pb}


def chemins(cfg, source, apercu=None):
    base = Path(source).stem
    racine = Path(apercu) if apercu else Path(source).parent / "Fiches"
    return (racine / f"{base}.docx", racine / "Corriges" / f"{base}-corrige.docx",
            (Path(apercu) if apercu else cfg.suivi / "fiches-json") / f"{base}.json")


def creer(cfg, fichier_json, apercu=None):
    """Rend (code de sortie, résultat affichable)."""
    c = json.loads(Path(fichier_json).read_text(encoding="utf-8"))
    gab = gabarit_de(cfg, c)
    source = cfg.dossier / c["source"]
    if not source.is_file():
        return 1, f"FICHE NON CRÉÉE : cours introuvable ({source})"
    erreurs = verifier(cfg, c, gab, source)
    bloquantes = [e for e in erreurs if not e.startswith("source non vérifiable")]
    if bloquantes:
        return 1, "FICHE NON CRÉÉE, à corriger :\n- " + "\n- ".join(bloquantes)
    fiche, corrige, copie = chemins(cfg, source, apercu)
    md = [fiche.with_suffix(".md"), corrige.with_suffix(".md")] if cfg.regles["fiches_markdown"] else []
    for p in (fiche, corrige, copie, *md):
        if p.exists():
            return 1, f"FICHE NON CRÉÉE : {p} existe déjà (rien n'a été écrasé)"
    P = unite(source)
    sauver(construire(c, gab, P), fiche)
    sauver(construire_corrige(c, gab, P), corrige)
    for chemin, texte in zip(md, (fiche_md(c, gab, P), corrige_md(c, gab, P))):
        with chemin.open("x", encoding="utf-8") as f:  # refuse d'écraser
            f.write(texte)
    copie.parent.mkdir(parents=True, exist_ok=True)
    with copie.open("x", encoding="utf-8") as f:  # le quiz relit ce fichier
        json.dump(c, f, ensure_ascii=False, indent=1)
    relecture = controler(fiche, corrige, c, gab)
    return (1 if relecture["problemes"] else 0), json.dumps(
        {"fiche": str(fiche), "corrige": str(corrige), **({"markdown": [str(m) for m in md]} if md else {}), "relecture": relecture, "avertissements": erreurs,
         "note": "« titres » ne liste que les grandes parties ; les sous-parties (vocabulaire…) sont dans la fiche."},
        ensure_ascii=False, indent=1)
