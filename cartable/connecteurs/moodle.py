"""Moodle, par son API officielle (celle de l'appli mobile), avec un jeton personnel.

Config :  type = "moodle"   url = "https://moodle.ton-universite.fr"   jeton = "secret:moodle_jeton"
Options : cours = ["Droit civil"]  (ne garder que ces cours)   ignorer = ["Forum"]   extensions = [".pdf", ".pptx", ".docx"]
Obtenir le jeton : « cartable moodle-jeton » (marche aussi derrière CAS / SSO, sans donner ton mot de passe à Claude).
Lecture seule : aucune fonction d'écriture de l'API n'est appelée.
"""
import base64
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from cartable.connecteurs import Base, Devoir, Document, http

AIDE = {
    "invalidtoken": "jeton refusé ou expiré : relance « cartable moodle-jeton »",
    "accessexception": "ton Moodle n'autorise pas cette fonction avec ce jeton",
    "servicenotavailable": "le service mobile n'est pas activé sur ce Moodle : utilise le connecteur navigateur ou dossier",
    "enablewsdescription": "les services web sont désactivés sur ce Moodle : utilise le connecteur navigateur ou dossier",
}


def adresse_sso(base, passeport):
    """Page à ouvrir dans ton navigateur, connecté à Moodle : elle rend un lien moodlemobile://token=…"""
    return f"{base.rstrip('/')}/admin/tool/mobile/launch.php?service=moodle_mobile_app&passport={passeport}&urlscheme=moodlemobile"


def decoder(lien, base, passeport):
    """(jeton, sûr ?) à partir du lien moodlemobile://token=… ; sûr = la signature correspond bien à ce site."""
    m = re.search(r"token=([A-Za-z0-9+/=_-]+)", lien)
    if not m:
        raise ValueError("je ne trouve pas « token=… » dans ce que tu as collé")
    morceaux = base64.b64decode(m.group(1) + "==").decode("utf-8", "replace").split(":::")
    if len(morceaux) < 2 or not re.fullmatch(r"[0-9a-f]{20,}", morceaux[1]):
        raise ValueError("ce lien ne contient pas de jeton Moodle")
    return morceaux[1], morceaux[0] == hashlib.md5((base.rstrip("/") + passeport).encode()).hexdigest()


def jeton_direct(base, identifiant, mot_de_passe):
    """Moodle sans SSO : le mot de passe part seulement vers ton Moodle (https) et n'est écrit nulle part."""
    rep = json.loads(http(f"{base.rstrip('/')}/login/token.php",
                          {"username": identifiant, "password": mot_de_passe, "service": "moodle_mobile_app"}))
    if "token" not in rep:
        raise ValueError(rep.get("error", "Moodle n'a pas donné de jeton"))
    return rep["token"]


class Connecteur(Base):
    def __init__(self, cfg, reglages):
        super().__init__(cfg, reglages)
        self.base = reglages["url"].rstrip("/")
        self._cours = None

    def api(self, fonction, **params):
        rep = json.loads(http(f"{self.base}/webservice/rest/server.php", {  # POST : le jeton ne passe pas dans l'adresse
            "wstoken": self.r["jeton"], "wsfunction": fonction, "moodlewsrestformat": "json", **params}))
        if isinstance(rep, dict) and rep.get("exception"):
            code = rep.get("errorcode", "")
            raise RuntimeError(f"Moodle : {AIDE.get(code, rep.get('message', code))}")
        return rep

    def cours(self):
        if self._cours is None:
            moi = self.api("core_webservice_get_site_info")["userid"]
            tous = self.api("core_enrol_get_users_courses", userid=moi)
            garder = [x.lower() for x in self.r.get("cours", [])]
            ignorer = [x.lower() for x in self.r.get("ignorer", [])]
            self._cours = [c for c in tous
                           if (not garder or any(g in c["fullname"].lower() for g in garder))
                           and not any(i in c["fullname"].lower() for i in ignorer)]
        return self._cours

    def documents(self):
        ext = tuple(self.r.get("extensions", [".pdf", ".pptx", ".docx"]))
        docs = []
        for c in self.cours():
            for section in self.api("core_course_get_contents", courseid=c["id"]):
                for module in section.get("modules", []):
                    for f in module.get("contents", []):
                        if f.get("type") == "file" and f["filename"].lower().endswith(ext):
                            jour = datetime.fromtimestamp(f.get("timemodified") or 0, self.cfg.fuseau)
                            docs.append(Document(f["filename"], c["fullname"], f"{jour:%Y-%m-%d}",
                                                 url=f["fileurl"], taille=f.get("filesize")))
        return docs

    def devoirs(self):
        ids = {f"courseids[{i}]": c["id"] for i, c in enumerate(self.cours())}
        if not ids:
            return []
        rep = self.api("mod_assign_get_assignments", **ids)
        return [Devoir(a["name"], c["fullname"], datetime.fromtimestamp(a["duedate"], self.cfg.fuseau))
                for c in rep.get("courses", []) for a in c.get("assignments", []) if a.get("duedate")]

    def telecharger(self, doc, dossier):
        sep = "&" if "?" in doc.url else "?"
        cible = Path(dossier) / doc.nom
        cible.write_bytes(http(f"{doc.url}{sep}token={self.r['jeton']}", delai=120))
        return cible

    def verifier(self):
        info = self.api("core_webservice_get_site_info")
        return f"connecté à « {info.get('sitename', self.base)} », {len(self.cours())} cours suivis"
