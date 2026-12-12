from datetime import datetime
from zoneinfo import ZoneInfo

from cartable.rappel import decider

PARIS = ZoneInfo("Europe/Paris")
VENDREDI_13H50 = datetime(2026, 12, 18, 13, 50, tzinfo=PARIS)  # semaine 2026-S51
HEURES = [13, 15, 17, 19, 21]


def test_rappel_seulement_au_bon_moment_et_si_pas_fait():
    t = VENDREDI_13H50.timestamp()
    assert decider(VENDREDI_13H50, "vendredi", HEURES, [])[0] is True
    assert decider(VENDREDI_13H50, "samedi", HEURES, [])[0] is False
    assert decider(VENDREDI_13H50.replace(hour=14, minute=40), "vendredi", HEURES, [])[0] is True   # GitHub en retard
    assert decider(VENDREDI_13H50.replace(hour=14, minute=50), "vendredi", HEURES, [])[0] is False  # créneau de 14 h : aucun
    assert decider(VENDREDI_13H50, "vendredi", HEURES, [(t - 600, "fait 2026-S51")])[0] is False
    assert decider(VENDREDI_13H50, "vendredi", HEURES, [(t - 600, "fait 2026-S50")])[0] is True    # semaine d'avant
    assert decider(VENDREDI_13H50, "vendredi", HEURES, [(t - 600, "en-cours 2026-S51")])[0] is False  # l'ordinateur travaille
    assert decider(VENDREDI_13H50, "vendredi", HEURES, [(t - 7200, "en-cours 2026-S51")])[0] is True  # bloqué depuis 2 h
