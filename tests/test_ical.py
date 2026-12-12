from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from cartable.connecteurs.ical import analyser

PARIS = ZoneInfo("Europe/Paris")
ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART;TZID=Europe/Paris:20260112T081500
DTEND;TZID=Europe/Paris:20260112T101500
SUMMARY:Droit civil - CM\\, amphi
LOCATION:Amphi B
END:VEVENT
BEGIN:VEVENT
DTSTART:20260114T130000Z
DTEND:20260114T150000Z
SUMMARY:Anglais
 TD groupe 2
END:VEVENT
BEGIN:VEVENT
DTSTART;TZID=Europe/Paris:20260105T100000
DTEND;TZID=Europe/Paris:20260105T110000
RRULE:FREQ=WEEKLY;INTERVAL=2;COUNT=3
EXDATE;TZID=Europe/Paris:20260119T100000
SUMMARY:Colle
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:20260118
SUMMARY:Dimanche hors semaine
END:VEVENT
END:VCALENDAR
"""


def semaine(jour, mois=1):
    lundi = datetime(2026, mois, jour, tzinfo=PARIS)
    return analyser(ICS, PARIS, lundi, lundi + timedelta(days=6, hours=23, minutes=59))


def test_heure_locale_utc_et_lignes_repliees():
    evts = {e.titre: e for e in semaine(12)}
    assert evts["Droit civil - CM, amphi"].debut.hour == 8 and evts["Droit civil - CM, amphi"].lieu == "Amphi B"
    assert evts["AnglaisTD groupe 2"].debut.hour == 14  # 13:00 UTC = 14:00 à Paris en hiver


def test_bornes_de_la_semaine():
    titres = [e.titre for e in semaine(12)]
    assert "Dimanche hors semaine" in titres  # le dimanche 18 appartient à la semaine du 12
    assert "Dimanche hors semaine" not in [e.titre for e in semaine(19)]


def test_repetition_hebdomadaire_intervalle_compte_et_exclusion():
    colles = lambda j: [e.debut.day for e in semaine(j) if e.titre == "Colle"]
    assert colles(5) == [5]
    assert colles(12) == []          # une semaine sur deux
    assert colles(19) == []          # exclue par EXDATE
    assert colles(26) == []
    assert [e.debut.day for e in semaine(2, 2) if e.titre == "Colle"] == [2]   # COUNT=3 : 5, 19 (exclue), 2 février
    assert [e.debut.day for e in semaine(16, 2) if e.titre == "Colle"] == []   # après la 3e, plus rien


def test_repetition_en_utc_suit_le_changement_d_heure():
    ics = "BEGIN:VEVENT\nDTSTART:20250903T120000Z\nDTEND:20250903T140000Z\nRRULE:FREQ=WEEKLY\nSUMMARY:TD\nEND:VEVENT\n"
    ete = analyser(ics, PARIS, datetime(2025, 9, 8, tzinfo=PARIS), datetime(2025, 9, 14, tzinfo=PARIS))
    hiver = analyser(ics, PARIS, datetime(2025, 12, 8, tzinfo=PARIS), datetime(2025, 12, 14, tzinfo=PARIS))
    assert (ete[0].debut.hour, hiver[0].debut.hour) == (14, 13)
