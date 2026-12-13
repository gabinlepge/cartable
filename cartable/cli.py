"""Les commandes : « cartable <commande> ». Tout ce qui est ici tourne sans Claude, sauf le contenu des fiches."""
import argparse
import getpass
import json
import os
import re
import secrets
import sys
from pathlib import Path

from cartable import collecte, extraire, fiche, quiz
from cartable.config import JOURS, RACINE, Config
from cartable.connecteurs import charger


def montrer(x):
    print(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1))


def init(cfg, a):
    crees = []
    depots = [cfg.chemin_de(c["depot"]) for c in cfg.d.get("connecteurs", []) if c.get("type") == "dossier"]
    for d in [cfg.dossier, cfg.suivi, cfg.dossier / "_Recap", *depots, *(cfg.dossier / x for x in cfg.filiere.get("dossiers", []))]:
        if not d.exists():
            d.mkdir(parents=True)
            crees.append(str(d))
    s = cfg.base / "secrets.toml"
    if not s.exists() and cfg.d.get("notification", {}).get("type", "ntfy") == "ntfy":
        s.write_text(f'# Jamais dans Git (voir .gitignore).\nntfy_canal = "cartable-{secrets.token_hex(8)}"\n', encoding="utf-8")
        os.chmod(s, 0o600)
        crees.append(f"{s} (avec un canal ntfy tiré au hasard : abonne-toi à ce canal dans l'appli ntfy)")
    montrer({"filiere": cfg.filiere.get("nom"), "dossier": str(cfg.dossier), "crees": crees or "tout existait déjà"})


def verifier(cfg, a):
    ok = True
    print(f"Dossier des cours : {cfg.dossier} ({'existe' if cfg.dossier.is_dir() else 'ABSENT : lance « cartable init »'})")
    print(f"Filière : {cfg.filiere.get('nom')} · gabarits : {', '.join(cfg.filiere.get('gabarits', {}))}")
    print(f"Notifications : {'canal ntfy trouvé' if cfg.secret('ntfy_canal') else 'pas de canal ntfy (aucune notification)'}")
    for c in charger(cfg):
        try:
            print(f"Connecteur {c.nom} : OK, {c.verifier()}")
        except Exception as e:
            ok = False
            print(f"Connecteur {c.nom} : ÉCHEC, {e}")
    sys.exit(0 if ok else 1)


def consignes(cfg, a):
    """Tout ce que Claude doit savoir pour écrire une fiche, en une page. Chargé à la demande, pas avant."""
    r, f = cfg.regles, cfg.filiere
    print(f"# Consignes de fiche · filière : {f.get('nom')}\n")
    print("- Seulement le contenu du cours, vocabulaire exact. Ce qui est douteux ou incomplet dans le document va dans la "
          "section prévue, avec une citation, au lieu d'être complété de tête.")
    print("- Chaque renvoi et chaque question du quiz porte « page » (n° de page ou de diapo) et « citation » : "
          "quelques mots copiés EXACTEMENT de cette page.")
    print("- *Mot entre astérisques* = italique.")
    print("- Quiz : " + ("questions de calcul autorisées." if r["calculs_dans_quiz"] else "JAMAIS de question de calcul."))
    print("- Exercices sur papier : " + ("recopie l'énoncé avec sa page." if r["exercices_papier"] == "recopier" else
          "ne les recopie pas et ne les résous pas ; dans la section des exercices, une ligne sans page qui renvoie "
          "au classeur (« Dans ton classeur de <matière> : l'exercice 2 de ce cours. »). "
          "N'invente ni titre de feuille ni date : seulement ce que le document dit."))
    if f.get("consignes"):
        print(f"\n## Propre à la filière\n{f['consignes'].strip()}")
    print("\n## Gabarits (champ \"gabarit\" du JSON)")
    for nom, g in f.get("gabarits", {}).items():
        print(f"\n### {nom} : {g.get('quand', '')} (quiz : {g.get('quiz_min', 5)} à {g.get('quiz_max', 10)} questions)")
        for s in g["sections"]:
            forme = {"points": '["texte", …]', "definitions": '[["terme", "définition"], …]',
                     "renvois": '[{"page": 3, "citation": "…", "texte": "…"}, …]',
                     "exercices": '[{"texte": "…"} ou {"page": 3, "citation": "…", "texte": "…"}, …]'}[s["type"]]
            print(f"- sections.{s['cle']} ({s['titre']}{', obligatoire' if s.get('obligatoire') else ''}) : {forme}"
                  + (f" — {s['aide']}" if s.get("aide") else ""))
    print("\n« date » et « source » : ceux donnés par a-ficher. « prof » : vide s'il n'est pas dans le document.")
    print('\n## Squelette\n{"gabarit": "cours", "titre": "…", "matiere": "<dossier de la matière>", "prof": "", "date": "AAAA-MM-JJ",\n'
          ' "source": "<chemin donné par a-ficher>", "sections": {…},\n'
          ' "quiz": [{"q": "…", "type": "cours|vocabulaire", "reponse": "…", "pourquoi": "…", "page": 3, "citation": "…"}]}')
    print("\nPuis : cartable fiche <fichier.json>. S'il répond « FICHE NON CRÉÉE », corrige (sans inventer) et relance.")


def planification(cfg, a):
    p = cfg.d.get("planification", {})
    jour, heure, relances = p.get("jour", "vendredi"), p.get("heure", "13:00"), p.get("relances", [])
    if jour not in JOURS:
        sys.exit(f"[planification] jour = « {jour} » : attendu l'un de {', '.join(JOURS)}")
    creneaux = [heure, *relances]
    heures = ",".join(str(int(c.split(":")[0])) for c in creneaux)
    cron_jour = (JOURS.index(jour) + 1) % 7
    py, conf = sys.executable, cfg.chemin
    print(f"Rendez-vous : chaque {jour} à {heure}" + (f", relances à {', '.join(relances)}" if relances else "") + "\n")
    print("1) Sans Claude (0 quota) : collecte + récap. macOS / Linux, ajoute cette ligne avec « crontab -e » :")
    par_minute = {}
    for c in creneaux:  # une ligne cron par minute différente (13:00 et 15:30 ne tiennent pas sur une seule ligne)
        par_minute.setdefault(int(c.split(":")[1]), []).append(str(int(c.split(":")[0])))
    for minute, hs in par_minute.items():
        print(f"   {minute} {','.join(hs)} * * {cron_jour} {py} -m cartable --config {conf} hebdo")
    print()
    print("   Windows (PowerShell), une tâche par créneau :")
    for c in creneaux:
        print(f'   schtasks /Create /SC WEEKLY /D {["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][JOURS.index(jour)]} /ST {c} '
              f'/TN "cartable {c.replace(":", "h")}" /TR "{py} -m cartable --config {conf} hebdo"\n')
    print("2) Avec Claude (fiches comprises) : crée une tâche programmée dans l'appli Claude avec cet horaire")
    print("   cron : " + "  et  ".join(f"{minute} {','.join(hs)} * * {cron_jour}" for minute, hs in par_minute.items()))
    print(f"   texte : Lis {RACINE / 'claude' / 'PROCEDURE.md'} et suis-le à la lettre. "
          f'La commande cartable est : "{py}" -m cartable --config "{conf}"\n')
    print("3) Rappel si l'ordinateur est éteint (GitHub Actions de ton fork, voir README) :")
    print(f"   variables : CARTABLE_RAPPEL=oui  CARTABLE_JOUR={jour}  CARTABLE_HEURES={heures}  CARTABLE_FUSEAU={cfg.fuseau.key}")
    print("   secret    : CARTABLE_NTFY_CANAL = le canal de secrets.toml")


def hebdo(cfg, a):
    """Collecte puis clôture, pour un planificateur sans Claude. Les fiches se font ensuite, à la demande."""
    res = collecte.collecter(cfg)
    montrer(res)
    if res.get("sources_en_panne"):
        print("Une source n'a pas répondu : semaine non clôturée, le prochain créneau réessaiera.")
    elif "ranges" in res:
        montrer(collecte.cloturer(cfg))


def moodle_jeton(cfg, a):
    from cartable.connecteurs import moodle
    conn = next((c for c in cfg.d.get("connecteurs", []) if c.get("type") == "moodle"), None)
    if not conn:
        sys.exit("Ajoute d'abord un connecteur moodle (avec son url) dans config.toml.")
    base = conn["url"].rstrip("/")
    if a.direct:
        print(f"Connexion directe à {base} (comptes sans CAS/SSO). Le mot de passe n'est ni affiché ni enregistré.")
        jeton = moodle.jeton_direct(base, input("Identifiant Moodle : "), getpass.getpass("Mot de passe Moodle : "))
    else:
        passeport = secrets.token_hex(8)
        print("1. Connecte-toi à ton Moodle dans ton navigateur (CAS / SSO compris).")
        print(f"2. Ouvre cette adresse dans le même navigateur :\n   {moodle.adresse_sso(base, passeport)}")
        print("3. Le navigateur essaie d'ouvrir un lien « moodlemobile://token=… » et n'y arrive pas : c'est normal.\n"
              "   Copie ce lien (barre d'adresse, ou touche F12 > onglet Console) et colle-le ici.")
        jeton, sur = moodle.decoder(input("Lien moodlemobile://… : "), base, passeport)
        if not sur:
            print("Attention : la signature ne correspond pas exactement à cette adresse de Moodle (http/https, www ?). Je continue.")
    s = cfg.base / "secrets.toml"
    texte = s.read_text(encoding="utf-8") if s.exists() else "# Jamais dans Git (voir .gitignore).\n"
    ligne = f'moodle_jeton = "{jeton}"'
    texte = re.sub(r'(?m)^moodle_jeton\s*=.*$', ligne, texte) if re.search(r"(?m)^moodle_jeton\s*=", texte) else texte.rstrip("\n") + f"\n{ligne}\n"
    s.write_text(texte, encoding="utf-8")
    os.chmod(s, 0o600)
    print(f"Jeton enregistré dans {s} (il n'est pas affiché). Vérifie avec : cartable verifier")


def installer_skills(cfg, a):
    cible = Path(a.vers).expanduser()
    for src in sorted((RACINE / "claude" / "skills").glob("*/SKILL.md")):
        dest = cible / src.parent.name / "SKILL.md"
        if dest.exists():
            print(f"déjà là, non écrasé : {dest}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(src.read_text(encoding="utf-8").replace("{DEPOT}", str(RACINE))
                        .replace("{CARTABLE}", f'"{sys.executable}" -m cartable --config "{cfg.chemin}"'),
                        encoding="utf-8")
        print(f"installé : {dest}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="cartable", description="Tes cours récupérés, rangés, fichés et révisés chaque semaine.")
    p.add_argument("--config", help="chemin de config.toml (défaut : ./config.toml ou $CARTABLE_CONFIG)")
    sp = p.add_subparsers(dest="commande", required=True)

    def cmd(nom, fonction, aide, *args):
        s = sp.add_parser(nom, help=aide)
        for noms, kw in args:
            s.add_argument(*noms, **kw)
        s.set_defaults(f=fonction)

    cmd("init", init, "crée le dossier des cours, l'arborescence de la filière et secrets.toml")
    cmd("verifier", verifier, "teste la config et chaque connecteur")
    cmd("collecte", lambda c, a: montrer(collecte.collecter(c, a.force)), "lit les sources et range les nouveaux cours",
        (["--force"], {"action": "store_true", "help": "même si la semaine est déjà faite"}))
    cmd("a-ficher", lambda c, a: montrer(collecte.a_ficher(c)), "cours rangés qui attendent leur fiche")
    cmd("extraire", lambda c, a: print(extraire.afficher(c.dossier / a.cours, c.regles["max_caracteres_par_cours"], a.pages)),
        "texte d'un cours, page par page", (["cours"], {}), (["--pages"], {"help": "ex. 1-12"}))
    cmd("consignes", consignes, "règles et gabarits pour écrire une fiche (pour Claude)")
    cmd("fiche", lambda c, a: (lambda r: (print(r[1]), sys.exit(r[0])))(fiche.creer(c, a.json, a.apercu)),
        "fabrique la fiche Word et son corrigé", (["json"], {}), (["--apercu"], {"help": "écrit dans ce dossier, pour essayer"}))
    cmd("note", lambda c, a: collecte.noter(c, a.genre, a.texte), "ajoute une ligne au récap de la semaine",
        (["genre"], {"choices": ["a_faire", "anomalies"]}), (["texte"], {}))
    cmd("cloture", lambda c, a: montrer(collecte.cloturer(c)), "récap de la semaine, marque « fait », notification")
    cmd("hebdo", hebdo, "collecte + cloture (pour cron ou le planificateur Windows)")
    cmd("quiz-preparer", lambda c, a: montrer(quiz.preparer(c, a.nombre, a.rates, a.matiere)), "questions à poser (JSON)",
        (["--nombre"], {"type": int, "help": "limite le nombre de nouvelles questions"}),
        (["--rates"], {"action": "store_true", "help": "seulement les questions de 00-A-REVOIR"}),
        (["--matiere"], {"help": "seulement cette matière (un bout du nom suffit)"}))
    cmd("quiz-enregistrer", lambda c, a: montrer(quiz.enregistrer(c, a.json)), "enregistre un quiz terminé", (["json"], {}))
    cmd("quiz-revu", lambda c, a: montrer(quiz.marquer_revu(c, a.ids)), "sort des questions de 00-A-REVOIR sans quiz",
        (["ids"], {"nargs": "+", "help": "n° indiqués dans 00-A-REVOIR, ex. 2026-01-12_cours#3"}))
    cmd("a-revoir", lambda c, a: montrer(quiz.faire_a_revoir(c)), "refait 00-A-REVOIR.docx")
    cmd("planification", planification, "lignes à copier pour programmer le rendez-vous de la semaine")
    cmd("moodle-jeton", moodle_jeton, "obtient ton jeton Moodle (à lancer toi-même, dans ton terminal)",
        (["--direct"], {"action": "store_true", "help": "Moodle sans CAS/SSO : identifiant + mot de passe"}))
    cmd("installer-skills", installer_skills, "installe les skills « quiz » et « fiches » pour Claude Code",
        (["--vers"], {"default": "~/.claude/skills"}))
    a = p.parse_args(argv)
    a.f(Config(a.config), a)


if __name__ == "__main__":
    main()
