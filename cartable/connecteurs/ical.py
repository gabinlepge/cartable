"""Emploi du temps au format iCal (.ics) : ADE, Hyperplanning, Celcat, Google Agenda…

Config :  type = "ical"   source = "secret:ical_url"   (ou un fichier .ics)
L'adresse d'export est personnelle : garde-la dans secrets.toml, jamais dans config.toml.
"""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from cartable.connecteurs import Base, Evenement, http

CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def date_de(params, val, fuseau):
    if len(val) == 8:  # journée entière
        return datetime.strptime(val, "%Y%m%d").replace(tzinfo=fuseau)
    d = datetime.strptime(val.rstrip("Z"), "%Y%m%dT%H%M%S")
    if val.endswith("Z"):
        return d.replace(tzinfo=timezone.utc)  # reste en UTC : une répétition en UTC se déplie en UTC
    try:
        tz = ZoneInfo(params["TZID"]) if "TZID" in params else fuseau
    except Exception:  # TZID maison (« Romance Standard Time »…) : on suppose le fuseau de la config
        tz = fuseau
    return d.replace(tzinfo=tz)


def texte_de(val):
    return re.sub(r"\\([,;\\])", r"\1", val.replace("\\n", " ").replace("\\N", " ")).strip()


def occurrences(d0, f0, rrule, exclues, debut, fin):
    """Dates de l'événement entre debut et fin. shortcut: seul FREQ=WEEKLY est déplié, ajouter les autres si un ENT s'en sert."""
    r = dict(kv.split("=", 1) for kv in rrule.split(";") if "=" in kv) if rrule else {}
    if r.get("FREQ") != "WEEKLY":
        if f0 >= debut and d0 <= fin:
            yield d0, f0
        return
    pas = int(r.get("INTERVAL", 1))
    jours = sorted(CODES.index(j[-2:]) for j in r["BYDAY"].split(",")) if r.get("BYDAY") else [d0.weekday()]
    jusqua = date_de({}, r["UNTIL"], d0.tzinfo) if r.get("UNTIL") else None
    reste = int(r["COUNT"]) if r.get("COUNT") else None
    lundi, n = d0 - timedelta(days=d0.weekday()), 0
    while True:
        for j in jours:
            d = lundi + timedelta(weeks=n * pas, days=j)
            if d < d0:
                continue
            if d > fin or (jusqua and d > jusqua) or reste == 0:
                return
            reste = reste - 1 if reste else reste
            if d + (f0 - d0) >= debut and d not in exclues:
                yield d, d + (f0 - d0)
        n += 1


def analyser(texte, fuseau, debut, fin):
    evts, cur = [], None
    for ligne in re.sub(r"\r?\n[ \t]", "", texte).splitlines():  # les lignes longues sont repliées
        if ligne == "BEGIN:VEVENT":
            cur = {}
        elif ligne == "END:VEVENT" and cur is not None:
            if "DTSTART" in cur:
                p, v = cur["DTSTART"][0]
                d0 = date_de(p, v, fuseau)
                f0 = date_de(*cur["DTEND"][0], fuseau) if "DTEND" in cur else d0 + timedelta(hours=1)
                exclues = {date_de(p, x, fuseau) for p, v in cur.get("EXDATE", []) for x in v.split(",")}
                rrule = cur["RRULE"][0][1] if "RRULE" in cur else ""
                for d, f in occurrences(d0, f0, rrule, exclues, debut, fin):
                    evts.append(Evenement(d.astimezone(fuseau), f.astimezone(fuseau), texte_de(cur.get("SUMMARY", [({}, "")])[0][1]),
                                          texte_de(cur.get("LOCATION", [({}, "")])[0][1])))
            cur = None
        elif cur is not None and ":" in ligne:
            cle, val = ligne.split(":", 1)
            nom, *params = cle.split(";")
            cur.setdefault(nom.upper(), []).append((dict(x.split("=", 1) for x in params if "=" in x), val))
    return sorted(evts, key=lambda e: e.debut)


class Connecteur(Base):
    def _texte(self):
        src = str(self.r["source"]).replace("webcal://", "https://")
        if src.startswith(("http://", "https://")):
            return http(src).decode("utf-8", "replace")
        return self.cfg.chemin_de(src).read_text(encoding="utf-8")

    def evenements(self, debut, fin):
        return analyser(self._texte(), self.cfg.fuseau, debut, fin)

    def verifier(self):
        t = self._texte()
        if "BEGIN:VCALENDAR" not in t:
            raise RuntimeError("la source ne ressemble pas à un calendrier iCal (pas de BEGIN:VCALENDAR)")
        return f"calendrier lu, {t.count('BEGIN:VEVENT')} événement(s)"
