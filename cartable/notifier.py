"""Notifications sur le téléphone (ntfy). Elles passent par un serveur public : jamais de note, d'absence ni de nom."""
import urllib.request


def _poster(cfg, sujet, message, titre=None):
    n = cfg.d.get("notification", {})
    canal = cfg.secret("ntfy_canal")
    if n.get("type", "ntfy") != "ntfy" or not canal:
        return False

    req = urllib.request.Request(f"{n.get('serveur', 'https://ntfy.sh').rstrip('/')}/{canal}{sujet}",
                                 data=message.encode(), headers={"Title": titre} if titre else {})
    try:
        urllib.request.urlopen(req, timeout=20).close()
        return True
    except OSError as e:
        print(f"(notification non envoyée : {getattr(e, 'reason', e)})")
        return False


def envoyer(cfg, message):
    return _poster(cfg, "", message, titre=cfg.d.get("notification", {}).get("titre", "Cartable"))


def etat(cfg, etat, semaine):
    """Signal muet lu par le rappel « ordinateur éteint » : en-cours, fait ou echec."""
    return _poster(cfg, "-etat", f"{etat} {semaine}")
