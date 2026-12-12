"""Rappel « allume ton ordinateur » : tourne ailleurs que sur ta machine (GitHub Actions du fork, serveur, Raspberry…).

N'utilise que la bibliothèque standard et des variables d'environnement :
  CARTABLE_NTFY_CANAL (secret), CARTABLE_JOUR=vendredi, CARTABLE_HEURES=13,15,17,19,21,
  CARTABLE_FUSEAU=Europe/Paris, CARTABLE_SERVEUR=https://ntfy.sh, CARTABLE_MESSAGE (optionnel)
Lancé chaque heure : n'envoie le rappel que le bon jour, aux bonnes heures, si la récup de la semaine n'est pas faite.
Limite : ntfy garde les messages 12 h ; une récup faite plus de 11 h avant un créneau n'est plus vue.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MESSAGE = "Allume ton ordinateur, ouvre Claude et ton navigateur pour récupérer tes cours"


def decider(maintenant, jour, heures, etats):
    """etats : [(horodatage, message)] du canal d'état. Rend (envoyer ?, raison)."""
    creneau = maintenant - timedelta(minutes=50)  # lancé à hh:50 ; GitHub a souvent du retard, on tolère jusqu'à hh+1:49
    if JOURS[creneau.weekday()] != jour or creneau.hour not in heures:
        return False, "pas un créneau de rappel"
    a, s, _ = maintenant.isocalendar()
    semaine = f"{a}-S{s:02d}"
    if any(m == f"fait {semaine}" for _, m in etats):
        return False, f"récup {semaine} déjà faite"
    recents = [t for t, m in etats if m in (f"en-cours {semaine}", f"echec {semaine}")]
    if recents and maintenant.timestamp() - max(recents) < 3600:
        return False, "l'ordinateur travaille ou vient de signaler un problème"
    return True, f"rappel pour {semaine}"


def main(env=os.environ):
    canal = env.get("CARTABLE_NTFY_CANAL")
    if not canal:
        print("CARTABLE_NTFY_CANAL absent : rien à faire")
        return
    # « or » : une variable GitHub non créée arrive vide, pas absente
    serveur = (env.get("CARTABLE_SERVEUR") or "https://ntfy.sh").rstrip("/")
    maintenant = datetime.now(ZoneInfo(env.get("CARTABLE_FUSEAU") or "Europe/Paris"))
    heures = [int(h) for h in (env.get("CARTABLE_HEURES") or "13,15,17,19,21").split(",")]
    with urllib.request.urlopen(f"{serveur}/{canal}-etat/json?poll=1&since=11h", timeout=20) as r:
        lignes = [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]
    etats = [(l["time"], l.get("message", "")) for l in lignes if l.get("event") == "message"]
    oui, raison = decider(maintenant, env.get("CARTABLE_JOUR") or "vendredi", heures, etats)
    if oui:
        req = urllib.request.Request(f"{serveur}/{canal}", data=(env.get("CARTABLE_MESSAGE") or MESSAGE).encode(),
                                     headers={"Title": "Cartable", "Tags": "computer"})
        urllib.request.urlopen(req, timeout=20).close()
    print(raison if oui else f"pas de rappel : {raison}")  # jamais le nom du canal dans les journaux


if __name__ == "__main__":
    main()
