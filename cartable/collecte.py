"""La routine de la semaine, sans Claude : lire les sources, ranger les nouveaux cours, préparer puis clore le récap."""
import json
import tempfile
from collections import Counter
from datetime import timedelta
from pathlib import Path

from cartable import notifier, quiz
from cartable.config import sans_accent
from cartable.connecteurs import charger
from cartable.fiche import chemins, nouveau_doc, puce, titre
from cartable.ranger import DOUBLON, Registre

ABREGES = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
LISIBLES = (".pdf", ".pptx", ".docx", ".txt", ".md")


def fichier_semaine(cfg, semaine):
    return cfg.suivi / "semaines" / f"{semaine}.json"


def lire_semaine(cfg, semaine):
    f = fichier_semaine(cfg, semaine)
    vide = {"semaine": semaine, "nouveaux_cours": [], "a_faire": [], "edt_suivante": [], "anomalies": []}
    return vide | json.loads(f.read_text(encoding="utf-8")) if f.exists() else vide


def ecrire_semaine(cfg, s):
    f = fichier_semaine(cfg, s["semaine"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")  # fichier de travail, refait à chaque collecte


def ligne(e):
    return f"{ABREGES[e.debut.weekday()]} {e.debut:%d/%m %H:%M}-{e.fin:%H:%M} · {e.titre}" + (f" · {e.lieu}" if e.lieu else "")


def ajouter(liste, elements):
    liste += [x for x in elements if x not in liste]


def collecter(cfg, force=False):
    semaine = cfg.semaine()
    if cfg.deja_fait(semaine) and not force:
        cfg.journal("ARRÊT (déjà fait)")
        return {"semaine": semaine, "etat": "déjà fait cette semaine : rien à faire"}
    notifier.etat(cfg, "en-cours", semaine)
    maintenant = cfg.maintenant()
    lundi = (maintenant - timedelta(days=maintenant.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    limite = f"{maintenant - timedelta(days=cfg.regles['anciennete_max_jours']):%Y-%m-%d}"
    s, registre, problemes = lire_semaine(cfg, semaine), Registre(cfg), []
    ranges, doublons, anciens, passes, a_venir, devoirs, pannes = [], 0, 0, [], [], [], 0

    with tempfile.TemporaryDirectory() as tmp:
        for c in charger(cfg):
            try:
                for doc in c.documents():
                    if registre.connu(doc):
                        continue
                    if doc.url and doc.date < limite:  # un fichier déposé à la main n'est jamais « trop ancien »
                        anciens += 1
                        continue
                    try:
                        rel = registre.ranger(c.telecharger(doc, Path(tmp)), doc)
                    except Exception as e:  # un fichier raté ne bloque pas les autres
                        problemes.append(f"{doc.nom} : {e}")
                        continue
                    if rel:
                        ranges.append({"matiere": Path(rel).parent.as_posix(), "titre": Path(doc.nom).stem, "chemin": rel})
                    else:
                        doublons += 1
                passes += c.evenements(lundi, maintenant)
                a_venir += c.evenements(maintenant, maintenant + timedelta(days=14))
                devoirs += c.devoirs()
                if hasattr(c, "a_faire"):
                    ajouter(s["a_faire"], c.a_faire())
            except Exception as e:  # un connecteur en panne ne bloque pas les autres
                pannes += 1
                problemes.append(f"connecteur {c.nom} : {e}")

    ajouter(s["nouveaux_cours"], ranges)
    suivante = [e for e in a_venir if lundi + timedelta(days=7) <= e.debut < lundi + timedelta(days=14)]
    s["edt_suivante"] = [ligne(e) for e in suivante]
    mots = [sans_accent(m) for m in cfg.filiere.get("mots_cles_evaluations", [])]
    ajouter(s["a_faire"], [f"{d.echeance:%d/%m} · à rendre · {d.matiere} · {d.titre}" for d in devoirs
                           if maintenant <= d.echeance <= maintenant + timedelta(days=14)])
    ajouter(s["a_faire"], [f"Évaluation · {ligne(e)}" for e in a_venir if any(m in sans_accent(e.titre) for m in mots)])

    # Écarts cours / documents, seulement pour les matières reconnues par une règle [[matieres]]
    avec_cours = {d for d, ok in (cfg.dossier_pour(e.titre) for e in passes if e.fin <= maintenant) if ok}
    avec_docs = {c["matiere"] for c in s["nouveaux_cours"]}
    regles = {r["dossier"] for r in cfg.d.get("matieres", [])}
    ecarts = [f"{m} : cours cette semaine, mais aucun nouveau document" for m in sorted(avec_cours - avec_docs)]
    if passes:
        ecarts += [f"{m} : nouveau document, mais aucun cours trouvé à l'emploi du temps cette semaine"
                   for m in sorted((avec_docs & regles) - avec_cours)]
    s["anomalies"] = [a for a in s["anomalies"] if " : cours cette semaine" not in a and " : nouveau document, mais" not in a]
    ajouter(s["anomalies"], ecarts + problemes)
    ecrire_semaine(cfg, s)

    if pannes:  # une source n'a pas répondu : on ne clôturera pas, le créneau suivant réessaiera
        notifier.etat(cfg, "echec", semaine)
    cfg.journal("ÉCHEC (source en panne, à réessayer)" if pannes else "COLLECTE" + (" avec problèmes" if problemes else ""),
                [f"{len(ranges)} cours rangé(s), {doublons} doublon(s), {anciens} ignoré(s) car trop anciens"]
                + [f"rangé : {c['chemin']}" for c in ranges] + [f"problème : {p}" for p in problemes])
    return {"semaine": semaine, "ranges": [c["chemin"] for c in ranges], "doublons": doublons,
            "ignores_trop_anciens": anciens, "problemes": problemes, "sources_en_panne": pannes, "fiches_a_faire": a_ficher(cfg)["total"]}


def a_ficher(cfg):
    """Les cours rangés qui n'ont pas encore de fiche, les plus récents d'abord, plafonnés pour ménager le quota."""
    attente = []
    for r in Registre(cfg).lire():
        cours = cfg.dossier / r["chemin"]
        if r["chemin"] != DOUBLON and cours.suffix.lower() in LISIBLES and cours.is_file() and not chemins(cfg, cours)[0].exists():
            attente.append({"cours": r["chemin"], "matiere": Path(r["chemin"]).parent.as_posix(), "date": r["date"]})
    attente.sort(key=lambda x: x["date"], reverse=True)
    maxi = cfg.regles["max_fiches_par_session"]
    return {"a_faire_maintenant": attente[:maxi], "total": len(attente), "plafond_par_session": maxi}


def noter(cfg, genre, texte):
    s = lire_semaine(cfg, cfg.semaine())
    ajouter(s[genre], [texte])
    ecrire_semaine(cfg, s)


def recap(cfg, s):
    """Écrit _Recap/AAAA-Sxx.docx (jamais écrasé). Rend son chemin, ou None s'il existe déjà."""
    sortie = cfg.dossier / "_Recap" / f"{s['semaine']}.docx"
    if sortie.exists():
        return None
    d = nouveau_doc()
    titre(d, f"Récap de la semaine {s['semaine']}", 0)
    titre(d, "Nouveaux cours", 1)
    for c in s["nouveaux_cours"]:
        f = chemins(cfg, cfg.dossier / c["chemin"])[0]
        suite = f" Fiche : {f.relative_to(cfg.dossier).as_posix()}" if f.exists() else " Fiche pas encore faite."
        puce(d, f" {c['titre']} ({c['chemin']}).{suite}", gras=f"{c['matiere']} :")
    if not s["nouveaux_cours"]:
        d.add_paragraph("Aucun nouveau cours cette semaine.")
    titre(d, "À faire", 1)
    for t in s["a_faire"] or ["Rien de noté."]:
        puce(d, t)
    titre(d, "Emploi du temps de la semaine prochaine", 1)
    for t in s["edt_suivante"] or ["Rien à l'emploi du temps (ou pas de connecteur d'agenda actif)."]:
        puce(d, t)
    titre(d, "Tes points faibles en ce moment", 1)
    qs = quiz.fiches(cfg)
    rates = Counter(qs[i]["fiche"].get("matiere", "?") for i in quiz.a_revoir(cfg) if i in qs)
    for m, n in rates.most_common():
        puce(d, f" {n} question{'s' * (n > 1)} encore ratée{'s' * (n > 1)}", gras=f"{m} :")
    d.add_paragraph("Le détail, avec les pages à relire, est dans 00-A-REVOIR." if rates
                    else "Aucun pour l'instant (pas encore de quiz raté).")
    if s["anomalies"]:
        titre(d, "À vérifier", 1)
        for t in s["anomalies"]:
            puce(d, t)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with sortie.open("xb") as f:
        d.save(f)
    return sortie


def cloturer(cfg):
    """Fin de la semaine : récap, marque « fait », notification. Sans effet si c'est déjà fait."""
    semaine = cfg.semaine()
    if cfg.deja_fait(semaine):
        return {"semaine": semaine, "etat": "déjà clôturée : rien à faire"}
    s = lire_semaine(cfg, semaine)
    x = len(s["nouveaux_cours"])
    y = sum(chemins(cfg, cfg.dossier / c["chemin"])[0].exists() for c in s["nouveaux_cours"])
    sortie = recap(cfg, s)
    with (cfg.suivi / "derniere-recup.txt").open("a", encoding="utf-8") as f:
        f.write(f"{semaine} OK {cfg.maintenant():%Y-%m-%d %H:%M} · {x} cours · {y} fiches\n")
    message = f"{x} cours récupérés, {y} fiches prêtes. Réponds 'quiz' quand tu as lu."
    if s["anomalies"]:
        message += " Des points sont à vérifier dans le récap."  # jamais le détail : le serveur ntfy est public
    envoye = notifier.envoyer(cfg, message)
    notifier.etat(cfg, "fait", semaine)
    cfg.journal("RÉUSSITE", [f"{x} cours, {y} fiches", f"récap : {sortie or 'existait déjà, non écrasé'}",
                             f"notification {'envoyée' if envoye else 'non envoyée'}"])
    return {"semaine": semaine, "cours": x, "fiches": y, "recap": str(sortie) if sortie else "existait déjà",
            "notification": envoye}
